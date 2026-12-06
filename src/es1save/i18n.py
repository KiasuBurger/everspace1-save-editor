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

"""The translations of the editor's own text.

The translations are gettext .po files in the po folder beside this module, one for each
language, with the game's name of the language as the file name (de.po, zh-Hans.po).
po/es1save.pot is the template for a new translation. scripts/translations.py makes the
template from the code and adds new texts to the .po files.

Mark each text that the editor shows:

    _('Open a save…')                          a text
    ngettext('%d item', '%d items', n) % n     a text that has a plural
    pgettext('menu', 'Open')                   a text that has a context
    N_('Saves')                                a text that is translated where it is used

The editor selects the language when it starts, before it makes its widgets, and again when
the settings change it. After a change, the window draws its text again. Thus translate a text
where the editor shows it, and do not keep the result.
"""

import ast
import gettext
import io
import os
import struct

DOMAIN = 'es1save'
PO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'po')

_translations: gettext.NullTranslations = gettext.NullTranslations()
_language = 'en'

# GLib's names of the languages whose game name is not one that GLib knows
_GLIB_LANGUAGES = {'zh-Hans': 'zh_CN', 'zh-Hant': 'zh_TW', 'zh-CN': 'zh_CN', 'zh-TW': 'zh_TW', 'pt': 'pt_BR'}


def _(message: str) -> str:
    """The translation of a text."""
    return _translations.gettext(message)


def ngettext(singular: str, plural: str, n: int) -> str:
    """The translation of a text that has a plural, in the form for the number n."""
    return _translations.ngettext(singular, plural, n)


def pgettext(context: str, message: str) -> str:
    """The translation of a text that has more than one meaning. The context tells which."""
    return _translations.pgettext(context, message)


def N_(message: str) -> str:
    """Marks a text for translation, and gives it back unchanged. Use _() on the text where
    the editor shows it."""
    return message


def language() -> str:
    """The language of the editor's own text."""
    return _language


def languages() -> list[str]:
    """The languages that have a translation of the editor's own text."""
    try:
        names = os.listdir(PO_DIR)
    except OSError:
        return []
    return sorted(name[:-3] for name in names if name.endswith('.po'))


def set_language(code: str) -> None:
    """Selects the language of the editor's own text. A language without a translation, or
    with a damaged one, gives English. Call this before the editor makes its widgets."""
    global _translations, _language
    _translations, _language = gettext.NullTranslations(), 'en'
    try:
        with open(os.path.join(PO_DIR, code + '.po'), encoding='utf-8') as f:
            catalogue = parse_po(f.read())
    except OSError, ValueError:
        catalogue = None
    if catalogue:
        _translations = gettext.GNUTranslations(io.BytesIO(compile_mo(catalogue)))
        _language = code
    # GTK's own text, such as the buttons of the file dialog, follows the LANGUAGE variable
    os.environ['LANGUAGE'] = _GLIB_LANGUAGES.get(code, code.replace('-', '_'))


# ---------------------------------------------------------------- .po and .mo files

# a message is (context or None, msgid, msgid_plural or None); its translation is a list of
# texts, one for each plural form
Message = tuple[str | None, str, str | None]


def parse_po(text: str, fuzzy: bool = False) -> dict[Message, list[str]]:
    """The messages of a .po file, with their translations. The header is the message with an
    empty msgid. A fuzzy message is left out unless `fuzzy` is true, and so is an obsolete
    message (#~). Raises ValueError if the file is damaged."""
    out: dict[Message, list[str]] = {}
    entry: dict[str, str] = {}
    flags: set[str] = set()
    field = ''

    def finish() -> None:
        nonlocal entry, flags
        if 'msgid' in entry and (fuzzy or 'fuzzy' not in flags or not entry['msgid']):
            forms = sorted((k for k in entry if k.startswith('msgstr')), key=lambda k: (len(k), k))
            out[(entry.get('msgctxt'), entry['msgid'], entry.get('msgid_plural'))] = [entry[k] for k in forms]
        entry, flags = {}, set()

    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if line.startswith('#,'):
            if 'msgid' in entry:
                finish()
            flags |= {flag.strip() for flag in line[2:].split(',')}
        elif not line or line.startswith('#'):
            continue
        elif line.startswith('"'):
            if not field:
                raise ValueError('line %d: a string with no keyword' % number)
            entry[field] += _string(line, number)
        else:
            keyword, _space, rest = line.partition(' ')
            if keyword in ('msgctxt', 'msgid') and ('msgid' in entry and keyword == 'msgctxt' or keyword in entry):
                finish()
            if keyword not in ('msgctxt', 'msgid', 'msgid_plural', 'msgstr') and not keyword.startswith('msgstr['):
                raise ValueError('line %d: an unknown keyword %s' % (number, keyword))
            field = keyword.replace('[', '').replace(']', '')
            entry[field] = _string(rest.strip(), number)
    finish()
    return out


def _string(text: str, number: int) -> str:
    if len(text) < 2 or text[0] != '"' or text[-1] != '"':
        raise ValueError('line %d: a string with no quotes' % number)
    try:
        value = ast.literal_eval(text)
    except (SyntaxError, ValueError) as e:
        raise ValueError('line %d: %s' % (number, e)) from None
    return str(value)


def compile_mo(catalogue: dict[Message, list[str]]) -> bytes:
    """The .mo file of the messages that have a translation, which gettext.GNUTranslations
    reads. The file has the header, so that it is UTF-8 and has the language's plural forms."""
    pairs = []
    for (context, msgid, plural), forms in catalogue.items():
        if not msgid:
            key = ''
        elif not any(forms):
            continue  # no translation: gettext then gives the English text
        else:
            key = msgid if plural is None else msgid + '\0' + plural
            if context is not None:
                key = context + '\x04' + key
        pairs.append((key.encode('utf-8'), '\0'.join(forms).encode('utf-8')))
    pairs.sort()
    count = len(pairs)
    keys_at = 28
    values_at = keys_at + 8 * count
    data_at = values_at + 8 * count
    table, data = [], b''
    for text in [k for k, _v in pairs] + [v for _k, v in pairs]:
        table.append((len(text), data_at + len(data)))
        data += text + b'\0'
    head = struct.pack('<7I', 0x950412DE, 0, count, keys_at, values_at, 0, 0)
    return head + b''.join(struct.pack('<2I', *entry) for entry in table) + data
