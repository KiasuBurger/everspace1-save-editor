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

"""The game's own translations of the names and descriptions that the editor shows.

The game keeps its short texts in
RSG/Content/Localization/BaseGame_ShortTexts/<language>/BaseGame_ShortTexts.locres. A .locres
file maps (namespace, key) to a text. Every language has the same keys. The cache keeps all
of them (see gamedata.py).

The game's data gives each text in English. Texts.find gets the translation of such an English
text. It looks for the English text among the English texts of the game, and then takes the
text that has the same key in the other language.
"""

import os
import re
import struct
from typing import Any

from . import gamepaths

LOCALIZATION = 'RSG/Content/Localization/BaseGame_ShortTexts/'
ENGLISH = 'en'
# the name of each language of the game in that language, in the order the game lists them
LANGUAGES = {
    'en': 'English',
    'de': 'Deutsch',
    'es': 'Español',
    'fr': 'Français',
    'it': 'Italiano',
    'ja': '日本語',
    'ko': '한국어',
    'pl': 'Polski',
    'pt': 'Português',
    'ru': 'Русский',
    'zh-CN': '简体中文',
    'zh-TW': '繁體中文',
}
# Steam's names of the languages that the game has
STEAM_LANGUAGES = {
    'english': 'en',
    'german': 'de',
    'spanish': 'es',
    'latam': 'es',
    'french': 'fr',
    'italian': 'it',
    'japanese': 'ja',
    'koreana': 'ko',
    'polish': 'pl',
    'portuguese': 'pt',
    'brazilian': 'pt',
    'russian': 'ru',
    'schinese': 'zh-CN',
    'tchinese': 'zh-TW',
}

Strings = dict[str, dict[str, str]]  # {namespace: {key: text}}


def parse_locres(data: bytes) -> Strings:
    """The texts of a .locres file (version 0 or 1), as {namespace: {key: text}}."""
    p = 0

    def string() -> str:
        nonlocal p
        (n,) = struct.unpack_from('<i', data, p)
        p += 4
        if n < 0:
            text = data[p : p - 2 * n].decode('utf-16-le')
            p -= 2 * n
        else:
            text = data[p : p + n].decode('latin-1')
            p += n
        return text.rstrip('\0')

    p = 16  # the magic GUID
    version = data[p]
    p += 1
    if version > 1:
        raise ValueError('a .locres of version %d' % version)
    (strings_at,) = struct.unpack_from('<q', data, p)
    p += 8
    keys_at = p
    p = strings_at
    (count,) = struct.unpack_from('<i', data, p)
    p += 4
    strings = [string() for _ in range(count)]
    p = keys_at
    out: Strings = {}
    (namespaces,) = struct.unpack_from('<I', data, p)
    p += 4
    for _ in range(namespaces):
        namespace = string()
        (keys,) = struct.unpack_from('<I', data, p)
        p += 4
        for _ in range(keys):
            key = string()
            p += 4  # the hash of the source string
            (index,) = struct.unpack_from('<i', data, p)
            p += 4
            out.setdefault(namespace, {})[key] = strings[index]
    return out


def read(files: dict[str, bytes]) -> dict[str, Strings]:
    """The texts of the files below LOCALIZATION, {path below it: bytes}, as {language:
    {namespace: {key: text}}}. Raises ValueError if a file is damaged."""
    out = {}
    for name, data in files.items():
        if not name.endswith('.locres'):
            continue
        try:
            out[name.split('/')[0]] = parse_locres(data)
        except struct.error, IndexError, UnicodeDecodeError:
            raise ValueError('%s is damaged' % name) from None
    return out


# ---------------------------------------------------------------- the game's language


def language_code(name: str) -> str | None:
    """The language of the game that a culture name ('de-DE', 'zh-Hans', 'pt-BR') or a Steam
    language name ('german') is, or None."""
    name = name.strip()
    if name.lower() in STEAM_LANGUAGES:
        return STEAM_LANGUAGES[name.lower()]
    parts = name.replace('_', '-').split('-')
    first = parts[0].lower()
    if first == 'zh':
        rest = [p.lower() for p in parts[1:]]
        return 'zh-TW' if {'hant', 'tw', 'hk', 'mo'} & set(rest) else 'zh-CN'
    return first if first in LANGUAGES else None


def _ini_culture(path: str) -> str | None:
    """The Culture of the [Internationalization] section of an .ini file, or None."""
    section = ''
    try:
        with open(path, encoding='utf-8-sig', errors='replace') as f:
            for line in f:
                line = line.strip()
                if line.startswith('['):
                    section = line
                elif section == '[Internationalization]' and line.startswith('Culture='):
                    return line.split('=', 1)[1]
    except OSError:
        pass
    return None


def _steam_language(game: str) -> str | None:
    """The language that Steam is set to give the game, from the game's app manifest."""
    manifest = os.path.join(os.path.dirname(os.path.dirname(game)), 'appmanifest_%s.acf' % gamepaths.STEAM_APP)
    try:
        with open(manifest, encoding='utf-8', errors='replace') as f:
            for line in f:
                parts = line.split('"')
                if len(parts) >= 4 and parts[1] == 'language':
                    return parts[3]
    except OSError:
        pass
    return None


def game_language(game: str | None) -> str:
    """The language the game shows its texts in. This is the culture in the game's own
    settings, else the language that Steam gives the game, else English."""
    saves = gamepaths.find_save_dir()
    if saves:
        config = os.path.join(os.path.dirname(saves), 'Config')
        platforms = sorted(os.listdir(config)) if os.path.isdir(config) else []
        for platform in platforms:
            for name in ('GameUserSettings.ini', 'Engine.ini', 'Game.ini'):
                culture = _ini_culture(os.path.join(config, platform, name))
                code = language_code(culture) if culture else None
                if code:
                    return code
    steam = _steam_language(game) if game else None
    return (steam and language_code(steam)) or ENGLISH


# ---------------------------------------------------------------- lookups


def _normal(text: str) -> str:
    return re.sub(r'\s+', ' ', text).strip().lower()


class Texts:
    """The texts of one language, with the English texts to find them by."""

    def __init__(self, texts: dict[str, Any] | None = None, language: str = ENGLISH) -> None:
        texts = texts or {}
        self.language = language if language in texts else ENGLISH
        self.english: Strings = texts.get(ENGLISH, {})
        self.local: Strings = texts.get(self.language, {})
        self._sources: dict[str, list[tuple[str, str]]] | None = None

    def __bool__(self) -> bool:
        return self.language != ENGLISH and bool(self.local)

    def get(self, namespace: str, key: str, default: str = '') -> str:
        """The text of a key in this language, else in English, else the default. A text of
        only white space is a text that the game has no translation for."""
        for table in (self.local, self.english):
            text = table.get(namespace, {}).get(key)
            if text and text.strip():
                return text
        return default

    def find(self, english: str, namespace: str = '') -> str:
        """The text in this language that has the English text `english`, or `english` if
        there is none. A namespace prefers its own texts when the English text occurs more
        than once."""
        if not self or not english or not english.strip():
            return english
        if self._sources is None:
            self._sources = {}
            for ns in sorted(self.english):
                for key, text in self.english[ns].items():
                    self._sources.setdefault(_normal(text), []).append((ns, key))
        hits = self._sources.get(_normal(english), [])
        # the same case first, then the namespace's own texts
        for ns, key in sorted(
            hits, key=lambda hit: (self.english[hit[0]][hit[1]].strip() != english.strip(), hit[0] != namespace)
        ):
            local = self.local.get(ns, {}).get(key)
            if local and local.strip():
                return local
        return english
