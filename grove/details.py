import threading

from gi.repository import Adw, GLib, Gtk

from . import OWNER
from .card import ActionButtons, load_icon
from .github import fetch_cached
from .model import human_size


class DetailsDialog(Adw.Dialog):
    def __init__(self, entry, window):
        super().__init__(title=entry.title, content_width=560, content_height=680)
        self.entry, self.window = entry, window
        info = entry.info

        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        view.set_content(scroll)
        self.set_child(view)

        clamp = Adw.Clamp(maximum_size=520, margin_top=12, margin_bottom=24, margin_start=16, margin_end=16)
        scroll.set_child(clamp)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        clamp.set_child(page)

        head = Gtk.Box(spacing=16)
        icon = Gtk.Image(pixel_size=80)
        load_icon(icon, entry)
        head.append(icon)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        text.append(Gtk.Label(label=entry.title, xalign=0, css_classes=['title-1']))
        text.append(Gtk.Label(label=info.description, xalign=0, wrap=True, css_classes=['dim-label']))
        head.append(text)
        page.append(head)

        page.append(ActionButtons(entry, window, after=self.close, halign=Gtk.Align.FILL))

        self.shots = Adw.Carousel(allow_scroll_wheel=False, height_request=300, spacing=12)
        self.dots = Adw.CarouselIndicatorDots(carousel=self.shots, visible=False)
        # Arrows over the pictures, see-through until pointed at.
        self.gallery = Gtk.Overlay(child=self.shots, visible=False)
        self.arrows = []
        for icon, tip, align, step in (('go-previous-symbolic', 'Previous picture', Gtk.Align.START, -1),
                                       ('go-next-symbolic', 'Next picture', Gtk.Align.END, 1)):
            arrow = Gtk.Button(icon_name=icon, tooltip_text=tip, halign=align, valign=Gtk.Align.CENTER,
                               margin_start=6, margin_end=6, visible=False,
                               css_classes=['grove-arrow', 'grove-arrow-big'])
            arrow.connect('clicked', lambda *_, step=step: self._step(step))
            self.gallery.add_overlay(arrow)
            self.arrows.append(arrow)
        # They fade in only while the pointer is near their side of the picture.
        motion = Gtk.EventControllerMotion()
        motion.connect('motion', self._near)
        motion.connect('leave', lambda *_: self._near(None, -1, 0))
        self.gallery.add_controller(motion)
        page.append(self.gallery)
        page.append(self.dots)

        group = Adw.PreferencesGroup(title='Details')
        for title, value in (
            ('Latest version', info.version),
            ('Installed version', entry.installed or 'Not installed'),
            ('Released', info.published),
            ('Download size', human_size(info.deb_size)),
            ('Type', 'GNOME Shell extension, with a settings app' if info.is_extension else 'App'),
            ('Package', info.package),
        ):
            row = Adw.ActionRow(title=title, subtitle=GLib.markup_escape_text(value), subtitle_selectable=True)
            row.add_css_class('property')
            group.add(row)
        page.append(group)

        if info.notes:
            notes = Adw.PreferencesGroup(title='What is new')
            notes.add(Gtk.Label(label=notes_markup(info.notes), use_markup=True, wrap=True, xalign=0,
                                selectable=True, css_classes=['grove-notes']))
            page.append(notes)

        link = Gtk.LinkButton(uri=info.html_url, label='View on GitHub', halign=Gtk.Align.START)
        page.append(link)

        threading.Thread(target=self._load_shots, daemon=True).start()

    def _load_shots(self):
        try:
            urls = self.window.client.screenshots(self.entry.info.repo)[:6]
        except Exception:
            return
        paths = [p for i, u in enumerate(urls)
                 if (p := fetch_cached(u, f'{self.entry.info.repo}-shot{i}-{u.rsplit("/", 1)[-1]}'))]
        if paths:
            GLib.idle_add(self._show_shots, paths)

    def _show_shots(self, paths):
        for path in paths:
            picture = Gtk.Picture.new_for_filename(path)
            picture.set_can_shrink(True)
            picture.set_content_fit(Gtk.ContentFit.CONTAIN)
            self.shots.append(picture)
        self.gallery.set_visible(True)
        self.dots.set_visible(len(paths) > 1)
        for arrow in self.arrows:
            arrow.set_visible(len(paths) > 1)
        self.shots.set_allow_scroll_wheel(len(paths) > 1)
        return False

    def _near(self, _controller, x, _y):
        width = self.gallery.get_width() or 1
        edge = min(110, width * 0.25)
        for arrow, near in zip(self.arrows, (0 <= x < edge, x > width - edge)):
            (arrow.add_css_class if near else arrow.remove_css_class)('near')

    def _step(self, step):
        n = self.shots.get_n_pages()
        if n:
            k = (round(self.shots.get_position()) + step) % n
            self.shots.scroll_to(self.shots.get_nth_page(k), True)


def notes_markup(text):
    """Release notes are written in Markdown; show **bold**, `names` and
    headings as formatting instead of as symbols."""
    import re
    lines = []
    for line in text.splitlines():
        line = GLib.markup_escape_text(line)
        heading = re.match(r'#+\s*(.*)', line)
        if heading:
            line = f'<b>{heading.group(1)}</b>'
        line = re.sub(r'^(\s*)[-*] ', '\\1•  ', line)
        line = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', line)
        line = re.sub(r'`([^`]+)`', r'<tt>\1</tt>', line)
        lines.append(line)
    return '\n'.join(lines).strip()

