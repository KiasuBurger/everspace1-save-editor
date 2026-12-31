# Copyright (C) 2026 KiasuBurger
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.


"""What the AppImage runs."""

import ctypes
import faulthandler
import locale
import os
import sys

from gi.repository import GLib

from es1save.editor import main


def check_graphics() -> None:
    """Makes GTK draw without OpenGL if the system does not have its libraries, which are not in
    the AppImage. GTK stops the program if it tries to use one that is not there."""
    for name in ('libEGL.so.1', 'libGLESv2.so.2'):
        try:
            ctypes.CDLL(name)
        except OSError:
            os.environ.setdefault('GSK_RENDERER', 'cairo')


def start_gtk() -> None:
    """Starts GTK with its own theme. GTK loads the theme of the desktop when it makes its
    settings, and that theme can be for a newer GTK than the one in the AppImage, which then
    reports errors in it. libadwaita replaces the theme later, but only if the variable is not
    set."""
    if 'GTK_THEME' in os.environ:
        return
    os.environ['GTK_THEME'] = 'Adwaita'
    from es1save.editor.gtk import Gtk

    Gtk.Settings.get_default()
    del os.environ['GTK_THEME']


def restore_environment() -> None:
    """Gives the environment the values it had before PyInstaller changed it to make GTK use
    the libraries and files in the AppImage. The programs that the editor starts, such as the
    file manager, get this environment, and they must use their own libraries and files."""
    with open('/proc/self/environ', 'rb') as f:  # as it was when this process started
        pairs = [os.fsdecode(entry).partition('=') for entry in f.read().split(b'\0') if entry]
    before = {name: value for name, _equals, value in pairs}
    # PyInstaller changes this one before the process starts, and keeps the old value
    before.pop('LD_LIBRARY_PATH', None)
    if before.get('LD_LIBRARY_PATH_ORIG'):
        before['LD_LIBRARY_PATH'] = before['LD_LIBRARY_PATH_ORIG']
    for name in (
        'LD_LIBRARY_PATH',
        'GDK_PIXBUF_MODULE_FILE',
        'GIO_MODULE_DIR',
        'GI_TYPELIB_PATH',
        'GTK_DATA_PREFIX',
        'GTK_EXE_PREFIX',
        'GTK_PATH',
        'PANGO_LIBDIR',
        'PANGO_SYSCONFDIR',
        'XDG_DATA_DIRS',
    ):
        if name in before:
            os.environ[name] = before[name]
        else:
            os.environ.pop(name, None)


def after_start() -> bool:
    """Runs when the window is open. GTK has then read the variables and set its own folder of
    translations, which is not the one in the AppImage."""
    from gi.repository import GdkPixbuf

    GdkPixbuf.Pixbuf.get_formats()  # reads the list of image loaders, which a variable names
    restore_environment()
    for domain in ('gtk40', 'libadwaita'):
        locale.bindtextdomain(domain, os.path.join(sys._MEIPASS, 'share', 'locale'))  # type: ignore[attr-defined]
    return False


if __name__ == '__main__':
    faulthandler.enable()
    check_graphics()
    start_gtk()
    GLib.idle_add(after_start)
    sys.exit(main())
