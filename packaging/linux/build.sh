#!/bin/sh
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


# Builds dist/es1save-VERSION-x86_64.AppImage: the editor with Python, GTK 4 and libadwaita.
#
# An AppImage does not start on a system with an older glibc than the system that built it.
# Thus build it on Ubuntu 24.04, which is the oldest Ubuntu with a new enough GTK. The editor
# needs 4.12.
# It needs uv, and these packages:
#
#   apt install git curl gcc pkg-config binutils file desktop-file-utils libcairo2-dev \
#     libgirepository-2.0-dev gir1.2-girepository-3.0 gir1.2-gtk-4.0 gir1.2-adw-1 adwaita-icon-theme librsvg2-common \
#     $(printf 'language-pack-gnome-%s-base ' de es fr it ja ko pl pt ru zh-hans zh-hant)

set -eu
cd "$(dirname "$0")/../.."

APP_ID=de.rockfishgames.es1save.editor
PYINSTALLER=6.22.3
APPIMAGETOOL=https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage
APPIMAGETOOL_SHA256=ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
# the start of the AppImage, which mounts the rest; appimagetool gets the newest if not given one
RUNTIME=https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64
RUNTIME_SHA256=2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d

build=$PWD/build/linux
appdir=$build/AppDir
mkdir -p "$build" dist

fetch() { # url sha256 file
    echo "$2  $3" | sha256sum --check --status 2> /dev/null || curl -fsSL "$1" -o "$3"
    echo "$2  $3" | sha256sum --check --quiet
}
fetch "$APPIMAGETOOL" "$APPIMAGETOOL_SHA256" "$build/appimagetool"
fetch "$RUNTIME" "$RUNTIME_SHA256" "$build/runtime"
chmod +x "$build/appimagetool"

# an environment of its own, on uv's Python, which runs on older systems than the build's;
# installing the package in it writes the version
export UV_PROJECT_ENVIRONMENT="$build/venv"
uv sync --locked --managed-python --python 3.14 --no-dev --extra gui --reinstall-package es1save
uv pip install --python "$build/venv/bin/python" "pyinstaller==$PYINSTALLER"
version=$("$build/venv/bin/python" -c 'import es1save; print(es1save.__version__)')

"$build/venv/bin/pyinstaller" --noconfirm --workpath "$build/work" --distpath "$build/dist" packaging/linux/es1save.spec

rm -rf "$appdir"
mkdir -p "$appdir/usr/lib"
mv "$build/dist/es1save" "$appdir/usr/lib/es1save"
cp LICENSE "$appdir/usr/lib/es1save/"
ln -s usr/lib/es1save/es1save-editor "$appdir/AppRun"
cp "packaging/linux/$APP_ID.desktop" "packaging/linux/$APP_ID.svg" "$appdir/"

out="dist/es1save-$version-x86_64.AppImage"
ARCH=x86_64 "$build/appimagetool" --appimage-extract-and-run --no-appstream \
    --runtime-file "$build/runtime" "$appdir" "$out"
echo "built $out"
