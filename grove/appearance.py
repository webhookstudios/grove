"""The Appearance page: one theme for every Sedge app, and which apps follow it.

The shared look is ~/.config/webhookstudios/theme.json; each app says in
webhookstudios/apps/<app id>.json whether it follows it. Apps that follow switch
at once, open ones too. Grove flips an app's switch by writing that file."""
from gi.repository import Adw, Gtk

from .card import load_icon
from .sedge import picker


class AppearancePage(Gtk.ScrolledWindow):
    def __init__(self, window, store):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.window = window
        self.store = store
        page = Adw.PreferencesPage()
        self.set_child(page)

        look = Adw.PreferencesGroup(title='Theme for all apps',
                                    description='Every app set to follow changes at once, even open ones.')
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=['card'], margin_bottom=6)
        box.append(picker.ThemePicker(_SharedOnly(store)))
        look.add(box)
        page.add(look)

        self.apps = Adw.PreferencesGroup(title='Your apps')
        self.all_button = Gtk.Button(label='Make all follow', valign=Gtk.Align.CENTER)
        self.all_button.connect('clicked', lambda *_: self._make_all_follow())
        self.apps.set_header_suffix(self.all_button)
        page.add(self.apps)
        self.rows = []
        store.connect('follow-changed', lambda *_: self.refresh())
        self.refresh()

    def _make_all_follow(self):
        for app_id, name, follows in picker.list_apps():
            if not follows:
                picker.save_follow(app_id, name, True)
        self.refresh()

    def refresh(self):
        for row in self.rows:
            self.apps.remove(row)
        self.rows = []
        joined = picker.list_apps()
        names = {name.lower() for _id, name, _f in joined}
        by_title = {e.title.lower(): e for e in self.window.entries}
        for app_id, name, follows in joined:
            row = Adw.ActionRow(title=name)
            self._icon(row, by_title.get(name.lower()))
            tag = Gtk.Label(label='Follows' if follows else 'Own theme', valign=Gtk.Align.CENTER,
                            css_classes=['caption', 'sedge-tag'] + (['sedge-tag-on'] if follows else []))
            row.add_suffix(tag)
            switch = Gtk.Switch(active=follows, valign=Gtk.Align.CENTER,
                                tooltip_text='Follows the shared theme' if follows else 'Uses its own theme')
            switch.connect('notify::active', lambda sw, _p, app_id=app_id, name=name: self._set(app_id, name, sw))
            row.add_suffix(switch)
            row.set_activatable_widget(switch)
            self._add(row)
        # Installed apps that haven't joined yet: an older version without the shared theme.
        for e in sorted(self.window.entries, key=lambda e: e.title.lower()):
            if e.is_installed() and e.title.lower() not in names and e.title != 'Grove':
                row = Adw.ActionRow(title=e.title, subtitle='Update to join')
                self._icon(row, e)
                row.add_suffix(Gtk.Label(label='Not updated', valign=Gtk.Align.CENTER, css_classes=['caption', 'sedge-tag']))
                self._add(row)
        self.all_button.set_sensitive(any(not f for _i, _n, f in joined))
        if not self.rows:
            self._add(Adw.ActionRow(title='No Sedge apps with themes yet',
                                    subtitle='Apps you install show up here.'))

    def _add(self, row):
        self.apps.add(row)
        self.rows.append(row)

    @staticmethod
    def _icon(row, entry):
        if entry is None:
            return
        image = Gtk.Image(pixel_size=32)
        load_icon(image, entry)
        row.add_prefix(image)

    def _set(self, app_id, name, switch):
        picker.save_follow(app_id, name, switch.get_active())
        self.refresh()


class _SharedOnly:
    """A store that always edits the shared look, whatever Grove's own switch says."""

    def __init__(self, store):
        self.store = store

    def connect(self, signal, callback):
        return self.store.connect(signal, callback)

    def disconnect(self, handler):
        self.store.disconnect(handler)

    def get(self, key):
        return self.store.shared[key]

    def set(self, key, value):
        if self.store.shared.get(key) == value:
            return
        state = dict(self.store.shared, **{key: value})
        picker.save_shared(state, self.store.app_id)
        self.store.shared = picker.themes.clean(state)
        self.store.emit('changed', key)  # Grove's own look moves too when it follows
