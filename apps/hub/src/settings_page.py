from gi.repository import Adw, Gio, Gtk

from . import appearance, crash_reports
from .bug_report import BugReportDialog
from .update_group import UpdateGroup
from .version import version


class SettingsPage(Adw.PreferencesPage):
    """Updates, light or dark, mixer in the top bar, bug reports, crash
    reports and the version."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.add(UpdateGroup())
        self.add(AppearanceGroup())

        mixer_group = Adw.PreferencesGroup(title=_('Mixer'))
        tray = Adw.SwitchRow(title=_('Mixer in the top bar'),
                             subtitle=_('An icon for quick access, starts with your login'),
                             active=Gio.Application.get_default().tray_enabled())
        tray.connect('notify::active', lambda row, _param:
                     Gio.Application.get_default().set_tray_enabled(row.get_active()))
        mixer_group.add(tray)
        self.add(mixer_group)

        help_group = Adw.PreferencesGroup(title=_('Help'))
        report = Adw.ActionRow(title=_('Report a bug'), activatable=True,
                               subtitle=_('Checks first whether it\'s already known'))
        report.add_suffix(Gtk.Image(icon_name='go-next-symbolic'))
        report.connect('activated', lambda _row: BugReportDialog().present(self))
        help_group.add(report)
        crashes = Adw.SwitchRow(title=_('Send crash reports'),
                                subtitle=_('Helps find bugs. Nothing personal, deleted after a year.'),
                                active=crash_reports.enabled())
        crashes.connect('notify::active', lambda row, _p: crash_reports.set_enabled(row.get_active()))
        help_group.add(crashes)
        self.add(help_group)

        self.footer = Adw.PreferencesGroup()
        number, build = version()
        label = Gtk.Label(label=f'SoftglowOS {number}'.strip() + (f' · Build {build}' if build else ''))
        label.add_css_class('dim-label')
        self.footer.add(label)
        self.add(self.footer)


class AppearanceGroup(Adw.PreferencesGroup):
    """Light, dark or automatic by the time of day. The same setting as in
    GNOME's settings, so a change there shows up here and the other way round."""

    def __init__(self):
        super().__init__(title=_('Appearance'))
        self.row = Adw.ComboRow(
            title=_('Style'),
            model=Gtk.StringList.new([_('Light'), _('Dark'), _('Automatic')]))  # MODES order
        self.add(self.row)
        self._show(appearance.current_mode())
        self._handler = self.row.connect('notify::selected', self._on_selected)
        self._watcher = appearance.ModeWatcher(self._on_mode_changed)

    def _show(self, mode):
        self.row.set_selected(appearance.MODES.index(mode))
        self.row.set_subtitle(self._schedule() if mode == 'auto' else '')

    @staticmethod
    def _schedule():
        settings = appearance.schedule_settings()
        if settings and not settings.get_boolean('manual-schedule'):
            return _('Light by day, dark from sunset')
        return _('Light from 7 am, dark from 7 pm')

    def _on_selected(self, row, _param):
        mode = appearance.MODES[row.get_selected()]
        appearance.set_mode(mode)
        self.row.set_subtitle(self._schedule() if mode == 'auto' else '')

    def _on_mode_changed(self, mode):
        with self.row.handler_block(self._handler):
            self._show(mode)
