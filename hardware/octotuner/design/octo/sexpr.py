"""Minimal KiCad s-expression reader/writer.

Tree representation: a list is a Python list; a quoted string is ``str``; a bare
token (keyword or number) is ``Sym`` (a ``str`` subclass) so that it is written
back without quotes.  Library symbols therefore round-trip textually unchanged.
"""
import re

_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+')
_UNESC = re.compile(r'\\(.)')
_ESC_MAP = {'n': '\n', 't': '\t', 'r': '\r'}


class Sym(str):
    """Bare (unquoted) token."""
    __slots__ = ()


def _unescape(s):
    return _UNESC.sub(lambda m: _ESC_MAP.get(m.group(1), m.group(1)), s)


def parse(text):
    """Parse one s-expression; returns nested lists."""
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
            cur.append(_unescape(t[1:-1]))
        else:
            cur.append(Sym(t))
    raise ValueError('unbalanced s-expression')


def num(x):
    """Format a coordinate: at most 4 decimals, no trailing zeros, no '-0'."""
    s = f'{round(float(x), 4):.4f}'.rstrip('0').rstrip('.')
    return Sym('0' if s in ('-0', '') else s)


def S(*items):
    """Build a list: first item becomes a keyword; ints/floats become numbers."""
    out = [Sym(items[0])]
    for it in items[1:]:
        if isinstance(it, bool):
            out.append(Sym('yes' if it else 'no'))
        elif isinstance(it, (int, float)):
            out.append(num(it))
        else:
            out.append(it)
    return out


def _atom(a):
    if isinstance(a, Sym):
        return str(a)
    return '"' + a.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def dump(tree, indent=0):
    """Serialise in KiCad's layout: leaf lists on one line, others one child per line."""
    out = []
    _dump(tree, indent, out)
    return ''.join(out) + '\n'


def _dump(node, ind, out):
    pad = '\t' * ind
    if all(not isinstance(c, list) for c in node):
        out.append(pad + '(' + ' '.join(_atom(c) for c in node) + ')')
        return
    i = 0
    head = []
    while i < len(node) and not isinstance(node[i], list):
        head.append(_atom(node[i]))
        i += 1
    out.append(pad + '(' + ' '.join(head))
    for c in node[i:]:
        out.append('\n')
        if isinstance(c, list):
            _dump(c, ind + 1, out)
        else:
            out.append('\t' * (ind + 1) + _atom(c))
    out.append('\n' + pad + ')')


def find(node, key):
    """First child list whose head is ``key`` (or None)."""
    for c in node:
        if isinstance(c, list) and c and c[0] == key:
            return c
    return None


def find_all(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def top_level_chunks(text, head):
    """Yield (name, start, end) of every depth-1 ``(head "name" ...)`` list in a file,
    without building a tree (fast index for multi-megabyte symbol libraries)."""
    depth = 0
    start = None
    for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]', text):
        t = m.group(0)
        if t == '(':
            depth += 1
            if depth == 2:
                start = m.start()
        elif t == ')':
            if depth == 2 and start is not None:
                mm = re.match(r'\(\s*' + re.escape(head) + r'\s+("(?:\\.|[^"\\])*"|[^\s()]+)', text[start:start + 400])
                if mm:
                    nm = mm.group(1)
                    yield (_unescape(nm[1:-1]) if nm[0] == '"' else nm), start, m.end()
                start = None
            depth -= 1
