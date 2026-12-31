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


"""CSS variables for GTK before 4.16, which does not have them.

The stylesheets give a variable a value in the rule for the window, which every widget gets,
or in a rule for one class, which that widget and the widgets in it get. expand() writes the
values into the rules that use them. A rule that uses a variable of a class is copied for
each such class. The selector of a copy has one more class, which would let the copy win over a
rule that wins over the original. Thus each other rule also gets one more class: it repeats one
that it has.
"""

import re

_COMMENT = re.compile(r'/\*.*?\*/', re.DOTALL)
_RULE = re.compile(r'([^{}]+)\{([^{}]*)\}')
_VARIABLE = re.compile(r'(--[\w-]+)\s*:\s*([^;]+);')
_USE = re.compile(r'var\((--[\w-]+)\)')
_CLASS = re.compile(r'\.[\w-]+$')
_FIRST_CLASS = re.compile(r'\.[A-Za-z_][\w-]*')


def expand(css: str, window: str = 'window.es1') -> str:
    """The stylesheet with its variables replaced by their values. The rule for `window` gives
    the values that apply everywhere."""
    everywhere: dict[str, str] = {}
    by_class: dict[str, dict[str, str]] = {}  # {variable: {class: value}}
    rules = []
    for selectors, body in _RULE.findall(_COMMENT.sub('', css)):
        selectors = selectors.strip()
        for name, value in _VARIABLE.findall(body):
            if selectors == window:
                everywhere[name] = value.strip()
            else:
                found = _CLASS.search(selectors)
                if not found:
                    raise ValueError('%s is set by %s, which does not end in a class' % (name, selectors))
                by_class.setdefault(name, {})[found[0]] = value.strip()
        body = _VARIABLE.sub('', body).strip()
        if body:
            rules.append((selectors, body))

    def fill(text: str, values: dict[str, str]) -> str:
        return _USE.sub(lambda use: values[use[1]], text)

    out = []
    for selectors, body in rules:
        heavier = ', '.join(_repeat_class(selector.strip()) for selector in selectors.split(','))
        out.append('%s { %s }' % (heavier, fill(body, everywhere)))
        # only the declarations that use the variable, so that the copy changes nothing else
        for name, values in by_class.items():
            uses = [d.strip() for d in body.split(';') if 'var(%s)' % name in d]
            if not uses:
                continue
            # From the outermost widget to the innermost. The copies are equally specific, so
            # the last one wins, which is the one for the nearest widget that has a class.
            for selector in selectors.split(','):
                for place in range(len(selector.split()) + 1):
                    for css_class, value in values.items():
                        copy = _with_class(selector.split(), place, css_class)
                        if copy:
                            out.append('%s { %s; }' % (copy, fill('; '.join(uses), everywhere | {name: value})))
    return '\n'.join(out) + '\n'


def _repeat_class(selector: str) -> str:
    """The selector with its first class written two times. It matches the same widgets, and is
    as specific as the copies."""
    heavier, count = _FIRST_CLASS.subn(lambda found: found[0] * 2, selector, count=1)
    if not count:
        raise ValueError('%s has no class' % selector)
    return heavier


def _with_class(parts: list[str], place: int, css_class: str) -> str | None:
    """The selector for when the class is on the widget of one of its parts, counted from 1, or
    with 0 on a widget around them all. None if that part is not a widget."""
    if place == 0:
        return ' '.join([css_class, *parts])
    part = parts[place - 1]
    if part == '>':
        return None
    # the class goes before a state, as in button:hover
    name, colon, state = part.partition(':')
    return ' '.join([*parts[: place - 1], name + css_class + colon + state, *parts[place:]])
