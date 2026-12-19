"""Light, dark or automatic, for the setup assistant and Hub -> Settings.

There is one setting, GNOME's own, so the Hub and GNOME's settings always
agree: "automatic" means the Night Theme Switcher extension is on (it
switches by the time of day), "light" and "dark" mean it is off and the
color scheme is fixed. Picking light or dark anywhere else (GNOME's settings,
the quick settings) also switches automatic off: our patch of the extension
does that (ubuntu/packages/softglowos-base/patches/), so the choice survives
the next login."""

from gi.repository import Gio, GLib

NIGHT_THEME_SWITCHER = 'nightthemeswitcher@romainvigier.fr'
NIGHT_THEME_SWITCHER_TIME = 'org.gnome.shell.extensions.nightthemeswitcher.time'
MODES = ('light', 'dark', 'auto')
# GNOME's settings call 'default' light ("Default"), so light is that, not
# 'prefer-light', which they show as neither
SCHEMES = {'light': 'default', 'dark': 'prefer-dark'}


def _interface():
    return Gio.Settings(schema_id='org.gnome.desktop.interface')


def _shell():
    return Gio.Settings(schema_id='org.gnome.shell')


def schedule_settings():
    """The extension's time settings, None when it isn't installed."""
    if Gio.SettingsSchemaSource.get_default().lookup(NIGHT_THEME_SWITCHER_TIME, True):
        return Gio.Settings(schema_id=NIGHT_THEME_SWITCHER_TIME)
    return None


def _switcher_on():
    # GNOME Shell turns an extension off by taking it out of
    # enabled-extensions and putting it into disabled-extensions, which wins
    shell = _shell()
    return (NIGHT_THEME_SWITCHER in shell.get_strv('enabled-extensions') and
            NIGHT_THEME_SWITCHER not in shell.get_strv('disabled-extensions'))


def current_mode():
    if _switcher_on():
        return 'auto'
    return 'dark' if _interface().get_string('color-scheme') == 'prefer-dark' else 'light'


def set_mode(mode):
    """Switches the extension on for automatic, else off and the scheme fixed.
    Off goes first, so the extension doesn't take the new scheme for a choice
    by hand."""
    if mode != 'auto':
        _shell_extension('DisableExtension')
        _interface().set_string('color-scheme', SCHEMES[mode])
    else:
        _shell_extension('EnableExtension')


def _shell_extension(method):
    # Through GNOME Shell, which also keeps enabled-extensions up to date; the
    # setting alone would work too, but only at the next login when the shell
    # isn't running (e.g. in a test without a session)
    try:
        Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
            'org.gnome.Shell.Extensions', '/org/gnome/Shell/Extensions',
            'org.gnome.Shell.Extensions', method,
            GLib.Variant('(s)', (NIGHT_THEME_SWITCHER,)),
            None, Gio.DBusCallFlags.NONE, 2000, None)
    except GLib.Error:
        # The same as GNOME Shell does with both lists
        shell = _shell()
        on = method == 'EnableExtension'
        for key, member in (('enabled-extensions', on), ('disabled-extensions', not on)):
            uuids = [uuid for uuid in shell.get_strv(key) if uuid != NIGHT_THEME_SWITCHER]
            if member:
                uuids.append(NIGHT_THEME_SWITCHER)
            shell.set_strv(key, uuids)


class ModeWatcher:
    """Calls back with the current mode whenever it changes, from the Hub or
    from anywhere else. Keep a reference as long as it should watch."""

    def __init__(self, callback):
        self._callback = callback
        self._mode = current_mode()
        self._shell = _shell()
        self._interface = _interface()
        self._shell.connect('changed::enabled-extensions', self._on_changed)
        self._shell.connect('changed::disabled-extensions', self._on_changed)
        self._interface.connect('changed::color-scheme', self._on_changed)

    def _on_changed(self, *_args):
        mode = current_mode()
        if mode != self._mode:
            self._mode = mode
            self._callback(mode)
