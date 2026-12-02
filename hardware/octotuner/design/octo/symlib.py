"""Symbol / footprint library access (stock KiCad libraries + project libraries)."""
import copy
import math
import os
import re
from pathlib import Path

from .sexpr import parse, find, find_all, top_level_chunks

STOCK_SYM = Path(os.environ.get('KICAD9_SYMBOL_DIR', '/usr/share/kicad/symbols'))
STOCK_FP = Path(os.environ.get('KICAD9_FOOTPRINT_DIR', '/usr/share/kicad/footprints'))
MIN_SYM_VERSION = 20241209          # KiCad 9 symbol library format


class LibError(Exception):
    pass


class Pin:
    __slots__ = ('number', 'name', 'etype', 'x', 'y', 'angle', 'length', 'hidden', 'unit')

    def __init__(self, node, unit):
        self.etype = str(node[1])
        at = find(node, 'at')
        self.x, self.y, self.angle = float(at[1]), float(at[2]), int(float(at[3])) % 360
        self.length = float(find(node, 'length')[1])
        self.name = find(node, 'name')[1]
        self.number = str(find(node, 'number')[1])
        hide = find(node, 'hide')
        self.hidden = (hide is not None and hide[-1] == 'yes') or 'hide' in node
        self.unit = unit

    @property
    def outward(self):
        """Unit vector (library coordinates, Y up) pointing away from the body."""
        a = math.radians(self.angle)
        return (-round(math.cos(a)), -round(math.sin(a)))


class SymbolDef:
    """A flattened library symbol plus the geometry the placer needs."""

    def __init__(self, lib_id, tree):
        self.lib_id = lib_id
        self.name = lib_id.split(':', 1)[1]
        self.tree = tree                       # ready to embed in (lib_symbols ...)
        self.power = find(tree, 'power') is not None
        self.props = {p[1]: p[2] for p in find_all(tree, 'property')}
        self.ref_prefix = self.props.get('Reference', 'U')
        self.pins = []
        self._gfx = {}                         # unit -> [(x, y), ...] extreme points
        for sub in find_all(tree, 'symbol'):
            m = re.match(r'.*_(\d+)_(\d+)$', sub[1])
            unit, style = int(m.group(1)), int(m.group(2))
            if style > 1:                      # De Morgan alternate body: not used
                continue
            pts = self._gfx.setdefault(unit, [])
            for g in sub[2:]:
                if not isinstance(g, list):
                    continue
                k = g[0]
                if k == 'pin':
                    p = Pin(g, unit)
                    self.pins.append(p)
                    a = math.radians(p.angle)
                    pts.append((p.x + p.length * math.cos(a), p.y + p.length * math.sin(a)))
                elif k == 'rectangle':
                    for kk in ('start', 'end'):
                        pts.append((float(find(g, kk)[1]), float(find(g, kk)[2])))
                elif k in ('polyline', 'bezier'):
                    pts += [(float(xy[1]), float(xy[2])) for xy in find_all(find(g, 'pts'), 'xy')]
                elif k == 'circle':
                    c, r = find(g, 'center'), float(find(g, 'radius')[1])
                    cx, cy = float(c[1]), float(c[2])
                    pts += [(cx - r, cy - r), (cx + r, cy + r)]
                elif k == 'arc':
                    for kk in ('start', 'mid', 'end'):
                        pts.append((float(find(g, kk)[1]), float(find(g, kk)[2])))
        units = sorted({p.unit for p in self.pins} | set(self._gfx))
        self.units = [u for u in units if u != 0] or [1]
        self.by_number = {}
        for p in self.pins:
            self.by_number.setdefault(p.number, []).append(p)

    def unit_pins(self, unit):
        return [p for p in self.pins if p.unit in (0, unit)]

    def body_bbox(self, unit):
        """(xmin, ymin, xmax, ymax) of the body graphics in library coordinates."""
        pts = self._gfx.get(0, []) + self._gfx.get(unit, [])
        if not pts:
            return (0.0, 0.0, 0.0, 0.0)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))


class Libs:
    """Resolves ``lib:name`` against the project library directory first, then stock."""

    def __init__(self, project_dir):
        self.project_dir = Path(project_dir)
        self._text = {}
        self._index = {}
        self._syms = {}

    # -- symbols -----------------------------------------------------------
    def is_project_lib(self, nick):
        return (self.project_dir / f'{nick}.kicad_sym').exists()

    def sym_file(self, nick):
        p = self.project_dir / f'{nick}.kicad_sym'
        if p.exists():
            return p
        p = STOCK_SYM / f'{nick}.kicad_sym'
        if p.exists():
            return p
        raise LibError(f'symbol library "{nick}" not found in {self.project_dir} or {STOCK_SYM}')

    def _load(self, nick):
        if nick not in self._text:
            path = self.sym_file(nick)
            text = path.read_text(encoding='utf-8')
            m = re.search(r'\(version\s+(\d+)\)', text[:300])
            if not m or int(m.group(1)) < MIN_SYM_VERSION:
                raise LibError(f'{path}: symbol library is in a pre-KiCad-9 format; run '
                               f'"python3 -m octo.build libfix {path.parent}" (kicad-cli sym upgrade) first')
            self._text[nick] = text
            self._index[nick] = {n: (s, e) for n, s, e in top_level_chunks(text, 'symbol')}
        return self._text[nick], self._index[nick]

    def symbol_names(self, nick):
        return list(self._load(nick)[1])

    def _tree(self, nick, name):
        text, index = self._load(nick)
        if name not in index:
            raise LibError(f'symbol "{name}" not found in library "{nick}" ({self.sym_file(nick)})')
        s, e = index[name]
        tree = parse(text[s:e])
        ext = find(tree, 'extends')
        if ext is None:
            return tree
        # derived symbol: flatten onto a copy of its parent, as KiCad does when embedding
        base = copy.deepcopy(self._tree(nick, ext[1]))
        pname = base[1]
        base[1] = name
        for sub in find_all(base, 'symbol'):
            sub[1] = name + sub[1][len(pname):]
        for key in ('exclude_from_sim', 'in_bom', 'on_board'):
            child, i = find(tree, key), [j for j, c in enumerate(base) if isinstance(c, list) and c[0] == key]
            if child is not None and i:
                base[i[0]] = child
        pos = {c[1]: j for j, c in enumerate(base) if isinstance(c, list) and c[0] == 'property'}
        last = max(pos.values())
        for p in find_all(tree, 'property'):
            if p[1] in pos:
                base[pos[p[1]]] = p
            else:
                last += 1
                base.insert(last, p)
        return base

    def symbol(self, lib_id):
        if lib_id not in self._syms:
            if ':' not in lib_id:
                raise LibError(f'symbol id "{lib_id}" must be "library:name"')
            nick, name = lib_id.split(':', 1)
            tree = copy.deepcopy(self._tree(nick, name))
            tree[1] = lib_id
            self._syms[lib_id] = SymbolDef(lib_id, tree)
        return self._syms[lib_id]

    # -- footprints --------------------------------------------------------
    def fp_file(self, lib_id):
        """Path of the .kicad_mod for ``lib:name`` or None."""
        if ':' not in lib_id:
            return None
        nick, name = lib_id.split(':', 1)
        for base in (self.project_dir, STOCK_FP):
            p = base / f'{nick}.pretty' / f'{name}.kicad_mod'
            if p.exists():
                return p
        return None

    def fp_pads(self, lib_id):
        """Set of pad numbers of a footprint (empty-named pads ignored), or None if missing."""
        p = self.fp_file(lib_id)
        if p is None:
            return None
        text = p.read_text(encoding='utf-8')
        pads = set()
        for m in re.finditer(r'\(pad\s+("(?:\\.|[^"\\])*"|[^\s()]+)\s+(\w+)', text):
            n = m.group(1).strip('"')
            if n:
                pads.add(n)
        return pads
