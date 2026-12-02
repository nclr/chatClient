"""Minimal s-expression reader (KiCad netlist, footprint files).  A list is a Python list, every
atom is a ``str``; quoted atoms are instances of ``Q`` (a str subclass) so that ``"1"`` and ``1``
can be told apart if needed."""
import re

_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+')
_UNESC = re.compile(r'\\(.)')
_MAP = {'n': '\n', 't': '\t', 'r': '\r'}


class Q(str):
    __slots__ = ()


def parse(text):
    stack, cur = [], None
    for m in _TOKEN.finditer(text):
        t = m.group(0)
        if t == '(':
            new = []
            if cur is not None:
                cur.append(new)
                stack.append(cur)
            cur = new
        elif t == ')':
            if not stack:
                return cur
            cur = stack.pop()
        elif t[0] == '"':
            cur.append(Q(_UNESC.sub(lambda k: _MAP.get(k.group(1), k.group(1)), t[1:-1])))
        else:
            cur.append(t)
    raise ValueError('unbalanced s-expression')


def find(node, key):
    for c in node:
        if isinstance(c, list) and c and c[0] == key:
            return c
    return None


def find_all(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def val(node, key, default=''):
    c = find(node, key)
    if c is None or len(c) < 2:
        return default
    return c[1]
