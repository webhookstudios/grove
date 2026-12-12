"""The Discover page: a rotating Spotlight banner, big picture cards for the apps
for every computer (grouped as in shelf.py), then a compact grid of the Linux
desktop apps. Apps that are not out yet show as "Coming later"."""
from gi.repository import Adw, Gdk, GdkPixbuf, GLib, Gtk

from . import shelf
from .card import ActionButtons, load_icon

ROTATE_SECONDS = 7


class _Later:
    """Stands in for an Entry for an app that is not out yet, so load_icon and
    the cards can treat both the same way."""

    def __init__(self, item):
        self.title = item.name
        self.info = type('Info', (), {'repo': item.repo})()


def _texture(path, wide=False):
    """The picture as a texture; `wide` keeps only the top of it at 2:1, for the banner."""
    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file(path)
    except GLib.Error:
        return None
    if wide:
        w, h = pixbuf.get_width(), pixbuf.get_height()
        pixbuf = pixbuf.new_subpixbuf(0, 0, w, min(h, w // 2))
    return Gdk.Texture.new_for_pixbuf(pixbuf)


def _picture(path, css, wide=False):
    picture = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, can_shrink=True, css_classes=[css])
    texture = _texture(path, wide) if path else None
    if texture:
        picture.set_paintable(texture)
    picture.set_overflow(Gtk.Overflow.HIDDEN)
    return picture


def _icon(entry_or_later, size):
    image = Gtk.Image(pixel_size=size)
    load_icon(image, entry_or_later)
    return image


def _later_button():
    return Gtk.Button(label='Coming later', sensitive=False, hexpand=True, css_classes=['grove-later'])


def _show_later(window, item):
    dialog = Adw.AlertDialog(heading=f'{item.name} is coming later',
                             body=f'{item.pitch}\n\nIt will be here for you to install as soon as it is out.')
    dialog.add_response('ok', 'OK')
    dialog.present(window)


def _clickable(widget, callback):
    click = Gtk.GestureClick()
    click.connect('released', lambda *_: callback())
    widget.add_controller(click)
    widget.set_cursor(Gdk.Cursor.new_from_name('pointer'))


def _arrow(icon, tip):
    return Gtk.Button(icon_name=icon, tooltip_text=tip, valign=Gtk.Align.CENTER, css_classes=['grove-arrow'])


class Spotlight(Gtk.Overlay):
    """Turns to the next app every few seconds. Clicking anything in it (a
    segment of the bar, an arrow, a button) or swiping stops the turning, so the
    chosen app stays put until the person picks another or closes Grove."""

    def __init__(self, window, slides):
        super().__init__(css_classes=['grove-spot'], height_request=250)
        self.window = window
        self._gone = False
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self.carousel = Adw.Carousel(allow_scroll_wheel=False, hexpand=True, spacing=0)
        self.set_child(self.carousel)
        for item, entry in slides:
            self.carousel.append(self._slide(window, item, entry))
        n = self.carousel.get_n_pages()

        # The bar: ‹, one segment per app (click one to jump to it), ›.
        self.bar = Gtk.Box(spacing=4, halign=Gtk.Align.START, valign=Gtk.Align.END, margin_start=24,
                           margin_bottom=8, css_classes=['grove-spot-bar'], visible=n > 1)
        prev = _arrow('go-previous-symbolic', 'Previous app')
        prev.connect('clicked', lambda *_: self.go(self.index() - 1))
        self.bar.append(prev)
        self.segments = []
        for k, (item, _entry) in enumerate(slides):
            seg = Gtk.Button(tooltip_text=item.name, css_classes=['grove-seg'], child=Gtk.Box(valign=Gtk.Align.CENTER, css_classes=['grove-seg-line']))
            seg.update_property([Gtk.AccessibleProperty.LABEL], [f'Show {item.name}'])
            seg.connect('clicked', lambda _b, k=k: self.go(k))
            self.bar.append(seg)
            self.segments.append(seg)
        nxt = _arrow('go-next-symbolic', 'Next app')
        nxt.connect('clicked', lambda *_: self.go(self.index() + 1))
        self.bar.append(nxt)
        self.add_overlay(self.bar)
        self.carousel.connect('page-changed', lambda *_: self._mark())
        self._mark()

        # Any click or swipe inside pins the current app.
        press = Gtk.GestureClick(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        press.connect('pressed', lambda *_: self.pin())
        self.add_controller(press)
        swipe = Gtk.GestureDrag(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        swipe.connect('drag-update', lambda _g, dx, _dy: self.pin() if abs(dx) > 8 else None)
        self.add_controller(swipe)

        self._hovered = False
        motion = Gtk.EventControllerMotion()
        motion.connect('enter', lambda *_: setattr(self, '_hovered', True))
        motion.connect('leave', lambda *_: setattr(self, '_hovered', False))
        self.add_controller(motion)
        self._timer = 0
        if getattr(window, 'spotlight_pinned', None) is not None:
            # Grove refreshed its list: stay on the app that was picked, once the
            # banner has a size (the carousel can't move before that).
            # Grove refreshed its list: go back to the app that was picked. The
            # carousel only moves once it has its size, so keep trying briefly.
            pinned = window.spotlight_pinned
            self._follow = True
            tries = [0]

            def restore():
                if self._gone:
                    return False
                self.go(pinned, animate=False)
                tries[0] += 1
                if round(self.carousel.get_position()) != pinned % max(1, n) and tries[0] < 40:
                    return True
                self.carousel.connect('page-changed', self._remember)
                return False
            GLib.timeout_add(50, restore)
        else:
            self._timer = GLib.timeout_add_seconds(ROTATE_SECONDS, self._next)
        self.connect('unrealize', lambda *_: self.stop())

    def index(self):
        return round(self.carousel.get_position())

    def go(self, k, animate=True):
        n = self.carousel.get_n_pages()
        if n:
            self.carousel.scroll_to(self.carousel.get_nth_page(k % n), animate)

    def pin(self):
        self.stop()
        self.window.spotlight_pinned = self.index()
        if not getattr(self, '_follow', False):
            self._follow = True
            self.carousel.connect('page-changed', self._remember)

    def _mark(self):
        k = self.index()
        for i, seg in enumerate(self.segments):
            (seg.add_css_class if i == k else seg.remove_css_class)('on')

    def _remember(self, _carousel, k):
        if not self._gone:  # a banner being replaced must not overwrite the pick
            self.window.spotlight_pinned = k

    def retire(self):
        self._gone = True
        self.stop()

    def stop(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _next(self):
        if self.carousel.get_n_pages() > 1 and not self._hovered and self.get_mapped():
            self.go(self.index() + 1)
        return True

    @staticmethod
    def _slide(window, item, entry):
        page = Gtk.Box(hexpand=True)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=True,
                       margin_top=26, margin_bottom=26, margin_start=30, margin_end=12)
        text.append(Gtk.Label(label='COMING LATER' if entry is None else 'SPOTLIGHT', xalign=0,
                              css_classes=['grove-spot-label']))
        who = Gtk.Box(spacing=14)
        who.append(_icon(entry or _Later(item), 60))
        who.append(Gtk.Label(label=item.name, xalign=0, css_classes=['grove-spot-name']))
        text.append(who)
        text.append(Gtk.Label(label=item.pitch, xalign=0, wrap=True, max_width_chars=38, width_chars=30,
                              css_classes=['grove-spot-pitch']))
        acts = Gtk.Box(spacing=8, valign=Gtk.Align.END, vexpand=True)
        if entry is None:
            acts.append(Gtk.Label(label='For Windows, Mac and Linux', css_classes=['grove-spot-soon']))
        else:
            buttons = ActionButtons(entry, window, removable=False)
            buttons.main.set_hexpand(False)
            acts.append(buttons)
            more = Gtk.Button(label="See what's inside", css_classes=['grove-spot-more'])
            more.connect('clicked', lambda *_: window.show_details(entry))
            acts.append(more)
        text.append(acts)
        page.append(text)
        if item.picture:
            pic = _picture(item.picture, 'grove-spot-pic', wide=True)
            pic.set_size_request(440, -1)
            pic.set_margin_top(34)
            pic.set_margin_end(26)
            pic.set_valign(Gtk.Align.FILL)
            page.append(pic)
        return page


class BigCard(Gtk.FlowBoxChild):
    def __init__(self, window, item, entry):
        super().__init__(css_classes=['grove-card-child'])
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['card', 'grove-big'])
        box.set_overflow(Gtk.Overflow.HIDDEN)
        self.set_child(box)
        # The picture is an overlay, so its large natural size doesn't widen the card.
        thumb = Gtk.Overlay(css_classes=['grove-thumb'], child=Gtk.Box(height_request=92, width_request=130))
        thumb.set_overflow(Gtk.Overflow.HIDDEN)
        if item.picture:
            pic = _picture(item.picture, 'grove-thumb-pic')
            pic.set_margin_top(9)
            pic.set_margin_start(9)
            pic.set_margin_end(9)
            thumb.add_overlay(pic)
        box.append(thumb)
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9, margin_top=10, margin_bottom=10,
                       margin_start=10, margin_end=10)
        who = Gtk.Box(spacing=8)
        who.append(_icon(entry or _Later(item), 34))
        names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        names.append(Gtk.Label(label=item.name, xalign=0, css_classes=['grove-name']))
        names.append(Gtk.Label(label=item.kind, xalign=0, ellipsize=3, css_classes=['dim-label', 'caption']))
        who.append(names)
        info.append(who)
        if entry is None:
            info.append(_later_button())
        else:
            # Uninstall stays in the details and on the Installed list.
            info.append(ActionButtons(entry, window, removable=False))
        box.append(info)
        open_it = (lambda: window.show_details(entry)) if entry else (lambda: _show_later(window, item))
        _clickable(thumb, open_it)
        _clickable(who, open_it)


class SmallTile(Gtk.FlowBoxChild):
    def __init__(self, window, entry):
        super().__init__(css_classes=['grove-card-child'])
        self.entry = entry
        box = Gtk.Box(spacing=9, css_classes=['card', 'grove-small'])
        self.set_child(box)
        box.append(_icon(entry, 34))
        names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True)
        names.append(Gtk.Label(label=entry.title, xalign=0, css_classes=['heading']))
        self.state = Gtk.Label(xalign=0, css_classes=['dim-label', 'caption'])
        names.append(self.state)
        box.append(names)
        _clickable(box, lambda: window.show_details(entry))
        entry.listen(self.refresh)
        self.refresh()

    def refresh(self):
        e = self.entry
        self.state.set_label(e.busy + '…' if e.busy else 'Update available' if e.has_update
                             else 'Installed' if e.is_installed else 'Extension' if e.info.is_extension else 'App')


def _section(title):
    head = Gtk.Box(margin_top=6)
    head.append(Gtk.Label(label=title, xalign=0, hexpand=True, css_classes=['grove-section']))
    return head


def _flow(min_line, max_line):
    return Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=min_line,
                       max_children_per_line=max_line, column_spacing=12, row_spacing=12, valign=Gtk.Align.START)


class DiscoverPage(Gtk.ScrolledWindow):
    def __init__(self, window):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.window = window
        self.spotlight = None
        clamp = Adw.Clamp(maximum_size=1100, tightening_threshold=900)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=18, margin_bottom=24,
                            margin_start=22, margin_end=22)
        clamp.set_child(self.body)
        self.set_child(clamp)

    def update(self, entries):
        """Builds the page from what GitHub lists now."""
        if self.spotlight:
            self.spotlight.retire()
        child = self.body.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.body.remove(child)
            child = nxt
        by_repo = {e.info.repo: e for e in entries}

        slides = [(shelf.ALL[r], by_repo[r]) for r in shelf.SPOTLIGHT if r in by_repo]
        slides += [(shelf.ALL[r], None) for r in shelf.SPOTLIGHT_LATER if r not in by_repo]
        if slides:
            self.spotlight = Spotlight(self.window, slides)
            self.body.append(self.spotlight)

        for title, items in shelf.GROUPS:
            shown = [(i, by_repo.get(i.repo)) for i in items if i.repo in by_repo or i.later]
            if not shown:
                continue
            self.body.append(_section(title))
            flow = _flow(2, 6)
            for item, entry in shown:
                flow.append(BigCard(self.window, item, entry))
            self.body.append(flow)

        linux = [e for e in entries if e.info.repo not in shelf.ALL]
        if linux:
            self.body.append(_section('For your Linux desktop'))
            flow = _flow(2, 6)
            for e in sorted(linux, key=lambda e: (e.info.repo != 'grove', e.title.lower())):
                flow.append(SmallTile(self.window, e))
            self.body.append(flow)
