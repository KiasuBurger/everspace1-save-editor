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


# PyInstaller's description of the Linux build: one folder, holding es1save-editor with Python,
# GTK 4 and libadwaita beside it. build.sh runs it and puts the folder in an AppImage.

import glob
import os
import re

root = os.path.abspath(os.path.join(SPECPATH, '..', '..'))
src = os.path.join(root, 'src')

# The editor uses the user's own copy of these libraries. The user's graphics drivers are loaded
# into the editor and need them, and can need a newer version than the one here. PyInstaller
# leaves out libGL, libdrm, libxcb and libwayland for the same reason. libmount and libblkid must
# match the system's own mount program: they watch a file that it writes, and which file that is
# depends on the version.
HOST_LIBRARIES = re.compile(
    r'lib(stdc\+\+|gcc_s|X11|X11-xcb|gbm|expat|z|fontconfig|freetype|harfbuzz|fribidi|uuid|com_err|mount|blkid)'
    r'\.so(\..*)?'
)

LANGUAGES = ['de', 'es', 'fr', 'it', 'ja', 'ko', 'pl', 'pt_BR', 'ru', 'zh_CN', 'zh_TW']

editor = Analysis(
    [os.path.join(SPECPATH, 'editor.py')],
    pathex=[src],
    # the editor reads its stylesheets and its translations from beside its modules
    datas=[
        (os.path.join(src, 'es1save', 'editor', '*.css'), os.path.join('es1save', 'editor')),
        (os.path.join(src, 'es1save', 'po', '*.po*'), os.path.join('es1save', 'po')),
    ],
    # the editor imports libadwaita only after it looks for it
    hiddenimports=['gi.repository.Adw'],
    hooksconfig={
        'gi': {
            'module-versions': {'Gtk': '4.0', 'Gdk': '4.0', 'Adw': '1'},
            'icons': ['Adwaita', 'hicolor'],
            'themes': [],
            'languages': [],
        },
    },
)

# GTK's and libadwaita's own text. Ubuntu keeps it in a folder of its own, where PyInstaller does
# not look.
for language in LANGUAGES:
    for domain in ('gtk40', 'libadwaita'):
        name = os.path.join(language, 'LC_MESSAGES', domain + '.mo')
        found = glob.glob(os.path.join('/usr/share/locale*', name))
        if not found:
            raise SystemExit('no %s: install the language packs that build.sh lists' % name)
        editor.datas.append((os.path.join('share', 'locale', name), found[0], 'DATA'))

# PyInstaller only warns if it does not find these, and the editor does not start without GTK
for typelib in ('Gtk-4.0.typelib', 'Adw-1.typelib'):
    if not any(os.path.basename(entry[0]) == typelib for entry in editor.binaries + editor.datas):
        raise SystemExit('%s is not in the build: install the packages that build.sh lists' % typelib)

editor.binaries = [b for b in editor.binaries if not HOST_LIBRARIES.fullmatch(os.path.basename(b[0]))]

exe = EXE(PYZ(editor.pure), editor.scripts, exclude_binaries=True, name='es1save-editor', upx=False)

COLLECT(exe, editor.binaries, editor.datas, name='es1save', upx=False)
