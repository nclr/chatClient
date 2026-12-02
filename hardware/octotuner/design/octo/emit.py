"""Automatic placement and KiCad 9 schematic / project file emitter.

Drawing style: every pin gets a short wire stub ending in a net label (local, global or
hierarchical) or a power symbol; unconnected pins get a no-connect flag.  Parts are flowed
into columns inside titled blocks, blocks are shelf-packed on the page.
"""
import json
import math
import os
import sys

from .model import (NC, PAPER, PROJECT_LIBS, PWR_LIB, SHEETVAR, Drawing, ModelError, Note, Part, SheetInst,
                    natural, uid)
from .sexpr import S, Sym, dump, find, find_all, parse
from .symlib import STOCK_SYM

SCH_VERSION = 20250114
G = 2.54               # placement grid (pins of stock symbols then land on the 1.27 mm grid)
STUB = 2.54            # wire stub length
CW = 1.15              # estimated advance of one 1.27 mm character (measured 1.03-1.13)
DV = {'R': (1, 0), 'L': (-1, 0), 'U': (0, -1), 'D': (0, 1)}
VD = {v: k for k, v in DV.items()}
ANG = {'R': 0, 'U': 90, 'L': 180, 'D': 270}
JUST = {'R': 'left', 'U': 'left', 'L': 'right', 'D': 'right'}
MARGIN, TB_W, TB_H = 15.24, 115.0, 42.0          # page margin, title-block keep-out
BLOCK_PAD, BLOCK_GAP, COL_GAP, COL_HEIGHT, STRIP_WIDTH = 2.54, 5.08, 5.08, 110.0, 120.0
TITLE_MAX, COMMENT_MAX = 56, 84                   # characters that fit KiCad's default title block


def _cs(rot):
    return round(math.cos(math.radians(rot))), round(math.sin(math.radians(rot)))


def rot_lib(x, y, rot):
    """Library point (Y up) -> schematic offset (Y down) for a symbol rotated ``rot`` deg CCW."""
    c, s = _cs(rot)
    return (x * c - y * s, -(x * s + y * c))


def t_inv(X, Y, rot):
    """Displayed offset -> stored field offset (KiCad stores fields in the unrotated frame)."""
    c, s = _cs(rot)
    return (X * c - Y * s, X * s + Y * c)


def snap(v):
    return math.ceil(round(v / G, 6)) * G


def tw(text, size=1.27):
    return len(text.replace(SHEETVAR, 'T88')) * CW * size / 1.27


def effects(size=1.27, justify=None, hide=False, bold=False):
    font = S('font', S('size', size, size))
    if bold:
        font.append(S('bold', True))
    e = S('effects', font)
    if justify:
        e.append(S('justify', *[Sym(j) for j in justify.split()]))
    if hide:
        e.append(S('hide', True))
    return e


def place_field(rot, px, py, horizontal=True, ext=None):
    """Stored (x, y, angle, justify) so that a field is DISPLAYED at (px, py), horizontal or
    vertical, extending in direction ``ext`` (None = centred), for a symbol rotated ``rot``.
    KiCad stores the absolute position, but angle and justification in the symbol's frame."""
    ang = 90 if horizontal == (rot in (90, 270)) else 0
    just = None
    if ext:
        ex, ey = t_inv(*DV[ext], rot)
        just = ('left' if ex > 0 else 'right') if ang == 0 else ('left' if ey < 0 else 'right')
    return px, py, ang, just


class Ctx:
    """Collects the s-expressions and the bounding box of what is drawn on one sheet."""

    def __init__(self, em, sheet):
        self.em, self.sheet = em, sheet
        self.out = []
        self.bb = [1e9, 1e9, -1e9, -1e9]
        self.npwr = 0

    def uid(self, *key):
        return uid(self.em.design.name, self.sheet.name, *key)

    def grow(self, x0, y0, x1, y1):
        b = self.bb
        b[0], b[1] = min(b[0], x0, x1), min(b[1], y0, y1)
        b[2], b[3] = max(b[2], x0, x1), max(b[3], y0, y1)

    def grow_text(self, x, y, text, horizontal=True, ext=None, size=1.27):
        w, h = tw(text, size), size * 1.3
        if not horizontal:
            a, b = {'U': (-w, 0), 'D': (0, w), None: (-w / 2, w / 2)}[ext]
            self.grow(x - h / 2, y + a, x + h / 2, y + b)
        else:
            a, b = {'L': (-w, 0), 'R': (0, w), None: (-w / 2, w / 2)}[ext]
            self.grow(x + a, y - h / 2, x + b, y + h / 2)

    # -- primitives -----------------------------------------------------------
    def wire(self, key, x0, y0, x1, y1):
        self.out.append(S('wire', S('pts', S('xy', x0, y0), S('xy', x1, y1)),
                          S('stroke', S('width', 0), S('type', Sym('default'))), S('uuid', self.uid('wire', *key))))
        self.grow(x0, y0, x1, y1)

    def label(self, key, kind, net, x, y, d, shape='passive'):
        dx, dy = DV[d]
        if kind == 'local':
            node = S('label', net, S('at', x, y, ANG[d]), effects(justify=JUST[d] + ' bottom'),
                     S('uuid', self.uid('label', *key)))
            length = tw(net) + 0.8
        elif kind == 'global':
            node = S('global_label', net, S('shape', Sym(shape)), S('at', x, y, ANG[d]),
                     effects(justify=JUST[d]), S('uuid', self.uid('glabel', *key)),
                     S('property', 'Intersheetrefs', '${INTERSHEET_REFS}', S('at', x, y, 0),
                       effects(hide=True)))
            length = tw(net) + 3.6
        else:
            node = S('hierarchical_label', net, S('shape', Sym(shape)), S('at', x, y, ANG[d]),
                     effects(justify=JUST[d]), S('uuid', self.uid('hlabel', *key)))
            length = tw(net) + 3.2
        self.out.append(node)
        if dx:
            self.grow(x, y - 1.9, x + dx * length, y + (0.4 if kind == 'local' else 1.3))
        else:
            self.grow(x - 1.9, y, x + (0.4 if kind == 'local' else 1.3), y + dy * length)

    def power(self, key, net, x, y, d, style):
        """Power symbol whose pin sits at (x, y) and whose body points in direction ``d``."""
        sym = self.em.power_sym(net)
        pin = sym.pins[0]
        dx, dy = DV[d]
        rot = next(r for r in (0, 90, 180, 270) if rot_lib(*pin.outward, r) == (-dx, -dy))
        b = sym.body_bbox(1)
        g = max(cx * dx + cy * dy for cx, cy in (rot_lib(px, py, rot) for px in (b[0], b[2]) for py in (b[1], b[3])))
        self.grow(x - 1.3, y - 1.3, x + 1.3, y + 1.3)
        self.grow(x + dx * g, y + dy * g, x, y)
        if style == 'center' and dy:
            fx, fy, hor, ext = x, y + dy * (g + 1.3), True, None
        else:
            fx, fy, hor, ext = x + dx * (g + 0.7), y + dy * (g + 0.7), bool(dx), d
        self.grow_text(fx, fy, net, hor, ext)
        self.npwr += 1
        self.symbol(sym, 1, x, y, rot, ('pwr', *key), f'#PWR{self.npwr}', net, '', {},
                    {'Value': (fx, fy, hor, ext)}, dnp=False, numbers=['1'])

    def label_len(self, net):
        """Length along the stub that the label / power symbol of ``net`` occupies beyond the stub end."""
        kind = self.sheet.kind(net)
        return tw(net) + {'local': 0.8, 'global': 3.6, 'port': 3.2, 'power': 5.2}[kind]

    def attach(self, key, x, y, d, net, style='along', stub=STUB):
        """Stub + label / power symbol / no-connect for a pin end at (x, y) facing ``d``."""
        if net is NC:
            self.out.append(S('no_connect', S('at', x, y), S('uuid', self.uid('nc', *key))))
            self.grow(x - 1.0, y - 1.0, x + 1.0, y + 1.0)
            return
        dx, dy = DV[d]
        ex, ey = x + dx * stub, y + dy * stub
        self.wire(key, x, y, ex, ey)
        kind = self.sheet.kind(net)
        if os.environ.get('OCTO_SABOTAGE') == f'{key[0]}.{key[1]}':
            ex, ey = ex + dy * G + dx * G, ey + dx * G + dy * G      # test hook: detach the label
            print(f'*** OCTO_SABOTAGE: label of {self.sheet.name}:{key[0]} pin {key[1]} detached ***',
                  file=sys.stderr)
        if kind == 'power' and style != 'flag':
            self.power(key, net, ex, ey, d, style)
        elif kind == 'port':
            self.label(key, 'port', net, ex, ey, d, self.sheet.ports[net][0])
        else:
            self.label(key, 'global' if kind == 'power' else kind, net, ex, ey, d)

    def symbol(self, sym, unit, x, y, rot, key, ref, value, footprint, fields, places, dnp, numbers,
               datasheet=None, description=None, bom=True):
        """One symbol instance.  ``places``: field name -> (x, y, horizontal, ext) as displayed."""
        self.em.used.setdefault(self.sheet, {})[sym.lib_id] = sym
        insts = self.em.insts[self.sheet]
        props = [('Reference', insts[0].ref(ref)), ('Value', value), ('Footprint', footprint),
                 ('Datasheet', sym.props.get('Datasheet', '') if datasheet is None else datasheet),
                 ('Description', sym.props.get('Description', '') if description is None else description)]
        props += [(k, v) for k, v in fields.items()]
        node = S('symbol', S('lib_id', sym.lib_id), S('at', x, y, rot), S('unit', unit),
                 S('exclude_from_sim', False), S('in_bom', bom), S('on_board', True), S('dnp', bool(dnp)),
                 S('uuid', self.uid('sym', *key, unit)))
        for name, val in props:
            if name in places:
                px, py, hor, ext = places[name]
                fx, fy, ang, just = place_field(rot, px, py, hor, ext)
                node.append(S('property', name, val, S('at', fx, fy, ang), effects(justify=just)))
            else:
                node.append(S('property', name, val, S('at', x, y, 0), effects(hide=True)))
        for n in sorted(set(numbers), key=natural):
            node.append(S('pin', n, S('uuid', self.uid('pin', *key, unit, n))))
        node.append(S('instances', S('project', self.em.design.name,
                                     *[S('path', i.path, S('reference', i.ref(ref)), S('unit', unit))
                                       for i in insts])))
        self.out.append(node)

    def text(self, key, x, y, text, size=1.27, bold=False, justify='left'):
        """Text with its top-left / top-centre / top-right corner at (x, y)."""
        just = {'left': 'left top', 'center': 'top', 'right': 'right top'}[justify]
        self.out.append(S('text', text, S('exclude_from_sim', False), S('at', x, y, 0),
                          effects(size=size, justify=just, bold=bold), S('uuid', self.uid('text', *key))))
        lines = text.split('\n')
        w = max(tw(l, size) for l in lines)
        x0 = {'left': x, 'center': x - w / 2, 'right': x - w}[justify]
        self.grow(x0, y, x0 + w, y + len(lines) * size * 1.62)

    def rect(self, key, x0, y0, x1, y1, dash=True, width=0.0):
        self.out.append(S('rectangle', S('start', x0, y0), S('end', x1, y1),
                          S('stroke', S('width', width), S('type', Sym('dash' if dash else 'solid'))),
                          S('fill', S('type', Sym('none'))), S('uuid', self.uid('rect', *key))))
        self.grow(x0, y0, x1, y1)

    def polyline(self, key, pts, dash=False, width=0.0, fill=False):
        """Graphic line through ``pts`` (no electrical meaning); ``fill`` closes and fills it (arrow heads)."""
        self.out.append(S('polyline', S('pts', *[S('xy', round(x, 4), round(y, 4)) for x, y in pts]),
                          S('stroke', S('width', width), S('type', Sym('dash' if dash else 'solid'))),
                          S('fill', S('type', Sym('outline' if fill else 'none'))),
                          S('uuid', self.uid('poly', *key))))
        for x, y in pts:
            self.grow(x, y, x, y)


# ---------------------------------------------------------------------------------------
# placeable items: build(ctx, ox, oy) draws the item with its origin at (ox, oy)
# ---------------------------------------------------------------------------------------
def _screen_bbox(sym, unit, rot):
    b = sym.body_bbox(unit)
    pts = [rot_lib(px, py, rot) for px in (b[0], b[2]) for py in (b[1], b[3])]
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def _sym_args(part):
    e = part.entry
    return dict(dnp=part.dnp, datasheet=e.get('datasheet'), description=e.get('description'), bom=part.bom)


class PartItem:
    """Multi-pin part (one unit): labels on every side, reference/value at the top-left corner."""
    halign = False

    def __init__(self, part, unit):
        self.part, self.unit = part, unit

    def build(self, ctx, ox, oy):
        p, sym, rot = self.part, self.part.sym, self.part.rot
        x0, y0, x1, y1 = _screen_bbox(sym, self.unit, rot)
        ctx.grow(ox + x0, oy + y0, ox + x1, oy + y1)
        top_pins, numbers, ends = False, [], []
        for pins, net in p.groups(self.unit):
            pn = pins[0]
            X, Y = rot_lib(pn.x, pn.y, rot)
            d = VD[rot_lib(*pn.outward, rot)]
            top_pins |= d == 'U'
            numbers += [q.number for q in pins]
            if net is NC and all(q.hidden and q.etype == 'no_connect' for q in pins):
                continue                       # invisible NC-type pin: nothing to draw
            ends.append((pn, X, Y, d, net))
        at = {(d, round(X, 3), round(Y, 3)): net for _, X, Y, d, net in ends}
        for pn, X, Y, d, net in ends:
            # A local label is drawn ABOVE its wire (to the left of it on a vertical pin).  If the pin one
            # grid step that way carries a framed label or a power symbol, the two would overlap:
            # lengthen this stub so that the local label starts beyond the neighbour's label.
            stub = STUB
            if net is not NC and ctx.sheet.kind(net) == 'local':
                nb = at.get((d, round(X, 3), round(Y - G, 3)) if d in 'LR' else (d, round(X - G, 3), round(Y, 3)))
                if nb is not None and nb is not NC and ctx.sheet.kind(nb) != 'local':
                    stub = STUB + snap(ctx.label_len(nb) + 0.6)
            ctx.grow(ox + X, oy + Y, ox + X, oy + Y)
            ctx.attach((p.ref, pn.number), ox + X, oy + Y, d, net, stub=stub)
        fx, ext = (ox + x0 - 0.5, 'L') if top_pins else (ox + x0, 'R')
        places = {'Reference': (fx, oy + y0 - 3.4, True, ext), 'Value': (fx, oy + y0 - 1.4, True, ext)}
        ref_shown = ctx.em.insts[ctx.sheet][0].ref(p.ref) + ('A' if len(sym.units) > 1 else '')
        ctx.grow_text(fx, oy + y0 - 3.4, ref_shown, True, ext)
        ctx.grow_text(fx, oy + y0 - 1.4, p.value, True, ext)
        ctx.symbol(sym, self.unit, ox, oy, rot, (p.ref,), p.ref, p.value, p.footprint, p.fields, places,
                   numbers=numbers, **_sym_args(p))


class TwoPinItem:
    """Two-pin in-line part.  'h': NET1 -[part]- NET2 on one row; 'v': rail above, ground below."""

    def __init__(self, part, style, em):
        self.part, self.style, self.halign = part, style, style == 'h'
        ga, gb = sorted(part.groups(1), key=lambda g: natural(g[0][0].number))
        if style == 'v':
            def down(g):            # the pin that should point down: ground-style power net
                return g[1] is not NC and part.sheet.kind(g[1]) == 'power' and em.is_gnd(g[1])
            if down(ga) and not down(gb):
                ga, gb = gb, ga
        want = (-1, 0) if style == 'h' else (0, -1)
        self.rot = next(r for r in (0, 90, 180, 270) if rot_lib(*ga[0][0].outward, r) == want)
        self.groups = (ga, gb)

    def build(self, ctx, ox, oy):
        p, sym, rot = self.part, self.part.sym, self.rot
        x0, y0, x1, y1 = _screen_bbox(sym, 1, rot)
        ctx.grow(ox + x0, oy + y0, ox + x1, oy + y1)
        numbers = []
        for pins, net in self.groups:
            pn = pins[0]
            X, Y = rot_lib(pn.x, pn.y, rot)
            numbers += [q.number for q in pins]
            ctx.attach((p.ref, pn.number), ox + X, oy + Y, VD[rot_lib(*pn.outward, rot)], net,
                       'center' if self.style == 'v' else 'along')
        ref = ctx.em.insts[ctx.sheet][0].ref(p.ref)
        if self.style == 'h':
            cx = ox + (x0 + x1) / 2
            places = {'Reference': (cx, oy + y0 - 1.5, True, None), 'Value': (cx, oy + y1 + 1.5, True, None)}
        else:
            places = {'Reference': (ox + x1 + 1.0, oy - 1.2, True, 'R'), 'Value': (ox + x1 + 1.0, oy + 1.2, True, 'R')}
        for name, text in (('Reference', ref), ('Value', p.value)):
            fx, fy, hor, ext = places[name]
            ctx.grow_text(fx, fy, text, hor, ext)
        ctx.symbol(sym, 1, ox, oy, rot, (p.ref,), p.ref, p.value, p.footprint, p.fields, places,
                   numbers=numbers, **_sym_args(p))


class FlagItem:
    """PWR_FLAG with a short wire to a label of the flagged net."""
    halign = False

    def __init__(self, part):
        self.part = part

    def build(self, ctx, ox, oy):
        p = self.part
        net = p.conn['1']
        ctx.grow(ox - 4.5, oy - 4.6, ox + 4.5, oy + 1.4)
        ctx.attach((p.ref, '1'), ox, oy, 'R', net, 'flag')
        ctx.symbol(p.sym, 1, ox, oy, 0, (p.ref,), p.ref, 'PWR_FLAG', '', {},
                   {'Value': (ox, oy - 3.81, True, None)}, dnp=False, numbers=['1'])


class NoteItem:
    halign = False

    def __init__(self, note, idx):
        self.note, self.idx = note, idx

    def build(self, ctx, ox, oy):
        ctx.text(('note', self.idx), ox, oy, self.note.text, self.note.size)


class SheetItem:
    """Hierarchical sheet symbol with one pin (stub + label) per port of the child."""
    halign = False

    def __init__(self, inst, min_w=None, min_h=None):
        self.inst = inst
        self.min_w, self.min_h = inst.min_size if min_w is None else (min_w, min_h)

    def build(self, ctx, ox, oy):
        inst, child, em = self.inst, self.inst.sheet, ctx.em
        left = [n for n, (_, side) in child.ports.items() if side == 'left']
        right = [n for n in child.ports if n not in left]
        w = max(30.48, snap(max([tw(n) for n in left] + [0]) + max([tw(n) for n in right] + [0]) + 12.7),
                snap(self.min_w))
        h = max((max(len(left), len(right), 2) + 1) * G, snap(self.min_h))
        node = S('sheet', S('at', ox, oy), S('size', w, h), S('exclude_from_sim', False), S('in_bom', True),
                 S('on_board', True), S('dnp', False),
                 S('stroke', S('width', 0.1524), S('type', Sym('solid'))),
                 S('fill', S('color', 0, 0, 0, Sym('0.0000'))), S('uuid', inst.uuid),
                 S('property', 'Sheetname', inst.name, S('at', ox, oy - 0.7, 0), effects(justify='left bottom')),
                 S('property', 'Sheetfile', child.filename, S('at', ox, oy + h + 0.7, 0),
                   effects(justify='left top')))
        ctx.grow(ox, oy - 2.6, ox + max(w, tw(inst.name), tw(child.filename)), oy + h + 2.6)
        for names, px, ang, d, just in ((left, ox, 180, 'L', 'left'), (right, ox + w, 0, 'R', 'right')):
            for i, n in enumerate(names):
                py = oy + G * (i + 1)
                node.append(S('pin', n, Sym(child.ports[n][0]), S('at', px, py, ang),
                              S('uuid', ctx.uid('sheetpin', inst.name, n)), effects(justify=just)))
                ctx.attach((f'sheet:{inst.name}', n), px, py, d, inst.ports.get(n, NC))
        node.append(S('instances', S('project', em.design.name,
                                     *[S('path', pi.path, S('page', str(em.child_of[(pi, inst)].page)))
                                       for pi in em.insts[ctx.sheet]])))
        ctx.out.append(node)


class DrawingItem:
    """Explicitly positioned graphics (block diagram) with real sheet symbols inside (model.Drawing)."""
    halign = False
    HEAD_L, HEAD_W = 2.2, 0.8          # arrow head length and half width (mm)

    def __init__(self, dwg, idx):
        self.dwg, self.idx = dwg, idx

    def _head(self, ctx, key, tip, frm):
        (tx, ty), (fx, fy) = tip, frm
        n = math.hypot(tx - fx, ty - fy) or 1.0
        ux, uy = (tx - fx) / n, (ty - fy) / n
        bx, by = tx - ux * self.HEAD_L, ty - uy * self.HEAD_L
        pts = [(tx, ty), (bx - uy * self.HEAD_W, by + ux * self.HEAD_W),
               (bx + uy * self.HEAD_W, by - ux * self.HEAD_W), (tx, ty)]
        ctx.polyline(key, pts, width=0.0, fill=True)

    def build(self, ctx, ox, oy):
        d = self.dwg
        ctx.grow(ox, oy, ox + d.width, oy + d.height)
        for n, sh in enumerate(d.shapes):
            key = ('dwg', self.idx, n)
            if sh[0] == 'box':
                _, x, y, w, h, dash, width = sh
                ctx.rect(key, ox + x, oy + y, ox + x + w, oy + y + h, dash, width)
            elif sh[0] == 'line':
                _, pts, head, tail, dash, width = sh
                pts = [(ox + x, oy + y) for x, y in pts]
                ctx.polyline(key, pts, dash, width)
                if head:
                    self._head(ctx, key + ('head',), pts[-1], pts[-2])
                if tail:
                    self._head(ctx, key + ('tail',), pts[0], pts[1])
            else:
                _, x, y, text, size, bold, justify = sh
                ctx.text(key, ox + x, oy + y, text, size, bold, justify)
        for inst, x, y, w, h in d.sheets:
            SheetItem(inst, w, h).build(ctx, ox + x, oy + y)


class Strip:
    """A run of vertical two-pin parts laid out left to right (wrapping), origins on one line."""
    halign = False

    def __init__(self, items, em, sheet, width):
        self.rows, row, x = [], [], 0.0
        for it in items:
            it.bb = em.measure(sheet, it)
            w = snap(it.bb[2] - it.bb[0] + 2.0)
            if row and x + w > width:
                self.rows.append(row)
                row, x = [], 0.0
            row.append((it, x, w))
            x += w
        self.rows.append(row)

    def build(self, ctx, ox, oy):
        y = oy
        for row in self.rows:
            up = snap(max(-it.bb[1] for it, _, _ in row))
            for it, x, _ in row:
                it.build(ctx, ox + snap(x - it.bb[0]), y + up)
            y += up + snap(max(it.bb[3] for it, _, _ in row) + 1.0)


# ---------------------------------------------------------------------------------------
class Emitter:
    def __init__(self, design):
        self.design = d = design
        self.flat = d.flatten()                     # validates
        self.insts = {}
        self.child_of = {}
        for i in d.instances():
            self.insts.setdefault(i.sheet, []).append(i)
            if i.parent is not None:
                self.child_of[(i.parent, i.inst)] = i
        self.used = {}
        self.warnings = []                          # drawing remarks collected by write()
        self._write_pwr_lib()

    # -- power symbols ----------------------------------------------------------
    def _stock_power(self):
        return set(self.design.libs.symbol_names('power'))

    def _write_pwr_lib(self):
        """Generate lib/octo_pwr.kicad_sym: one power symbol per power net without a stock symbol."""
        d = self.design
        stock = self._stock_power()
        text = (STOCK_SYM / 'power.kicad_sym').read_text(encoding='utf-8')
        syms = []
        for net in sorted(n for n in d.power_nets if n not in stock):
            base = 'GND' if net.upper().startswith(('GND', 'AGND', 'DGND', 'PGND', 'VSS')) else '+3V3'
            node = parse(text[text.index(f'\t(symbol "{base}"'):])
            node[1] = net
            for sub in find_all(node, 'symbol'):
                sub[1] = net + sub[1][len(base):]
            for p in find_all(node, 'property'):
                if p[1] == 'Value':
                    p[2] = net
                elif p[1] == 'Description':
                    p[2] = f'Power symbol creates a global label with name "{net}"'
            syms.append(node)
        lib = S('kicad_symbol_lib', S('version', 20241209), S('generator', 'kicad_symbol_editor'),
                S('generator_version', '9.0'), *syms)
        d.lib_dir.mkdir(parents=True, exist_ok=True)
        write_if_changed(d.lib_dir / f'{PWR_LIB}.kicad_sym', dump(lib))
        for cache in (d.libs._text, d.libs._index):
            cache.pop(PWR_LIB, None)

    def power_sym(self, net):
        lib = 'power' if net in self._stock_power() else PWR_LIB
        return self.design.libs.symbol(f'{lib}:{net}')

    def is_gnd(self, net):
        return self.power_sym(net).pins[0].outward == (0, 1)

    # -- layout -------------------------------------------------------------------
    def measure(self, sheet, item):
        ctx = Ctx(self, sheet)
        used = dict(self.used.get(sheet, {}))
        item.build(ctx, 0.0, 0.0)
        self.used[sheet] = used
        return tuple(ctx.bb)

    def _items(self, sheet, block):
        """Model objects of a block -> placeable items (vertical two-pin runs become strips)."""
        out, run = [], []

        def flush():
            if run:
                out.append(Strip(list(run), self, sheet, block.strip_width or STRIP_WIDTH))
                run.clear()
        for n, obj in enumerate(block.items):
            if isinstance(obj, Part) and not obj.special and len(obj.sym.units) == 1 and self._inline(obj):
                kinds = [sheet.kind(net) if net is not NC else None for _, net in obj.groups(1)]
                nets = [net for _, net in obj.groups(1)]
                auto_v = kinds == ['power', 'power'] and self.is_gnd(nets[0]) != self.is_gnd(nets[1])
                style = obj.orient or ('v' if auto_v else 'h')
                it = TwoPinItem(obj, style, self)
                if style == 'v':
                    run.append(it)
                    continue
                flush()
                out.append(it)
                continue
            flush()
            if isinstance(obj, Part):
                if obj.special == 'flag':
                    out.append(FlagItem(obj))
                else:
                    out += [PartItem(obj, u) for u in obj.sym.units]
            elif isinstance(obj, Note):
                out.append(NoteItem(obj, f'{sheet.blocks.index(block)}.{n}'))
            elif isinstance(obj, SheetInst):
                out.append(SheetItem(obj))
            elif isinstance(obj, Drawing):
                out.append(DrawingItem(obj, f'{sheet.blocks.index(block)}.{n}'))
        flush()
        return out

    @staticmethod
    def _inline(part):
        """True for a two-terminal part whose pins are in line and point away from each other."""
        g = part.groups(1)
        if len(g) != 2 or part.rot:
            return False
        a, b = g[0][0][0], g[1][0][0]
        (ax, ay), (bx, by) = a.outward, b.outward
        return (ax, ay) == (-bx, -by) and ((ax == 0 and a.x == b.x) or (ay == 0 and a.y == b.y))

    def _layout_block(self, sheet, block):
        """-> (width, height, [(item, ox, oy)]) relative to the block's top-left corner."""
        items = self._items(sheet, block)
        for it in items:
            it.bb = self.measure(sheet, it)
        limit = block.col_height or COL_HEIGHT
        cols, cur, cur_h = [], [], 0.0
        for it in items:
            h = snap(it.bb[3] - it.bb[1])
            if cur and cur_h + h > limit:
                cols.append(cur)
                cur, cur_h = [], 0.0
            cur.append(it)
            cur_h += h + (0 if it.halign else G)
        if cur:
            cols.append(cur)
        top = BLOCK_PAD + (5.08 if block.title else 0)
        placed, x, bottom = [], BLOCK_PAD, top
        for col in cols:
            align = max([-it.bb[0] for it in col if it.halign] + [0])
            y, right = top, x
            for it in col:
                ox = snap(x + (align if it.halign else -it.bb[0]))
                oy = snap(y - it.bb[1])
                placed.append((it, ox, oy))
                y = oy + it.bb[3] + (0 if it.halign else G)
                right = max(right, ox + it.bb[2])
            bottom = max(bottom, y)
            x = right + COL_GAP
        w = max(x - COL_GAP + BLOCK_PAD, tw(block.title, 2.0) + 2 * BLOCK_PAD)
        return snap(w), snap(bottom + BLOCK_PAD), placed

    def _layout_sheet(self, sheet):
        """Shelf-pack the blocks; returns [(block, x, y, w, h, placed)]."""
        W, H = PAPER[sheet.paper]
        x, y, shelf_h, out = MARGIN, MARGIN, 0.0, []
        for b in sheet.blocks:
            if not b.items:
                continue
            w, h, placed = self._layout_block(sheet, b)
            def fits():
                return x + w <= W - MARGIN and y + h <= H - MARGIN and \
                    not (x + w > W - 10 - TB_W and y + h > H - 10 - TB_H)
            if x > MARGIN and (b.new_row or not fits()):
                x, y, shelf_h = MARGIN, y + shelf_h + BLOCK_GAP, 0.0
            if not fits():
                raise ModelError(
                    f'sheet "{sheet.name}": block "{b.title}" ({w:.0f} x {h:.0f} mm) does not fit on the '
                    f'{sheet.paper} page at ({x:.0f}, {y:.0f}).  Split the sheet/block, lower col_height, '
                    f'or use a larger paper (Design.sheet(..., paper="A2")).')
            out.append((b, x, y, w, h, placed))
            x, shelf_h = x + w + BLOCK_GAP, max(shelf_h, h)
        return out

    # -- files ----------------------------------------------------------------------
    def sheet_tree(self, sheet):
        d = self.design
        ctx = Ctx(self, sheet)
        self.used[sheet] = {}
        for bi, (b, bx, by, w, h, placed) in enumerate(self._layout_sheet(sheet)):
            bx, by = snap(bx), snap(by)
            if b.title:
                ctx.out.append(S('rectangle', S('start', bx, by), S('end', bx + w, by + h),
                                 S('stroke', S('width', 0), S('type', Sym('dash'))),
                                 S('fill', S('type', Sym('none'))), S('uuid', ctx.uid('block', bi))))
                ctx.text(('title', bi), bx + 1.27, by + 1.27, b.title, 2.0, bold=True)
            for it, ox, oy in placed:
                it.build(ctx, bx + ox, by + oy)
        order = ['no_connect', 'wire', 'polyline', 'rectangle', 'text', 'label', 'global_label',
                 'hierarchical_label', 'symbol', 'sheet']
        ctx.out.sort(key=lambda n: order.index(n[0]))
        libsyms = [s.tree for _, s in sorted(self.used[sheet].items())]
        root = sheet is d.root
        title = d.title if root else f'{d.title} - {sheet.title}'
        if len(title) > TITLE_MAX:
            self.warnings.append(f'sheet "{sheet.name}": title "{title}" has {len(title)} characters and '
                                 f'overflows the title block (limit about {TITLE_MAX})')
        if len(d.description) > COMMENT_MAX:
            self.warnings.append(f'design description has {len(d.description)} characters and overflows the '
                                 f'title block (limit about {COMMENT_MAX})')
        tree = S('kicad_sch', S('version', SCH_VERSION), S('generator', 'eeschema'), S('generator_version', '9.0'),
                 S('uuid', d.root_uuid if root else uid(d.name, 'file', sheet.name)), S('paper', sheet.paper),
                 S('title_block', S('title', title),
                   S('date', d.date), S('rev', d.rev), S('company', d.company),
                   S('comment', 1, f'Sheet file {sheet.filename}'),
                   S('comment', 2, 'Generated from design/ by octo.build - do not edit by hand'),
                   *([S('comment', 3, d.description)] if d.description else [])),
                 S('lib_symbols', *libsyms), *ctx.out)
        if root:
            tree.append(S('sheet_instances', S('path', '/', S('page', '1'))))
        tree.append(S('embedded_fonts', False))
        return tree

    def write(self):
        """Write project, library tables and all schematic files.  Returns list of written paths."""
        d = self.design
        d.out_dir.mkdir(parents=True, exist_ok=True)
        files = []
        for sheet in d.sheets.values():
            p = d.out_dir / sheet.filename
            write_if_changed(p, dump(self.sheet_tree(sheet)))
            files.append(p)
        files += self._write_tables()
        files.append(self._write_project())
        return files

    def _write_tables(self):
        d = self.design
        rel = os.path.relpath(d.lib_dir, d.out_dir).replace(os.sep, '/')
        sym_stock = sorted({s.lib_id.split(':')[0] for used in self.used.values() for s in used.values()
                            if not d.libs.is_project_lib(s.lib_id.split(':')[0])})
        fp_stock = sorted({p.footprint.split(':')[0] for p, _ in self.flat.comps.values()
                           if ':' in p.footprint and not (d.lib_dir / (p.footprint.split(':')[0] + '.pretty')).is_dir()})
        proj = sorted(set(PROJECT_LIBS) | {f.stem for f in d.lib_dir.glob('*.kicad_sym')})
        for nick in PROJECT_LIBS:                       # make sure the pre-registered libraries exist
            f = d.lib_dir / f'{nick}.kicad_sym'
            if not f.exists():
                f.write_text(dump(S('kicad_symbol_lib', S('version', 20241209),
                                    S('generator', 'kicad_symbol_editor'), S('generator_version', '9.0'))))
            (d.lib_dir / f'{nick}.pretty').mkdir(exist_ok=True)
        fp_proj = sorted(f.stem for f in d.lib_dir.glob('*.pretty'))

        def table(head, rows):
            lines = [f'({head}', '  (version 7)']
            lines += [f'  (lib (name "{n}")(type "KiCad")(uri "{u}")(options "")(descr "{t}"))' for n, u, t in rows]
            return '\n'.join(lines) + '\n)\n'
        sym_rows = [(n, f'${{KIPRJMOD}}/{rel}/{n}.kicad_sym', 'OctoTuner project library') for n in proj] + \
                   [(n, f'${{KICAD9_SYMBOL_DIR}}/{n}.kicad_sym', 'KiCad stock library (used by this project)')
                    for n in sym_stock]
        fp_rows = [(n, f'${{KIPRJMOD}}/{rel}/{n}.pretty', 'OctoTuner project library') for n in fp_proj] + \
                  [(n, f'${{KICAD9_FOOTPRINT_DIR}}/{n}.pretty', 'KiCad stock library (used by this project)')
                   for n in fp_stock]
        out = [d.out_dir / 'sym-lib-table', d.out_dir / 'fp-lib-table']
        write_if_changed(out[0], table('sym_lib_table', sym_rows))
        write_if_changed(out[1], table('fp_lib_table', fp_rows))
        return out

    def _write_project(self):
        """Create or update <name>.kicad_pro; settings made later in KiCad are preserved."""
        d = self.design
        path = d.out_dir / f'{d.name}.kicad_pro'
        pro = json.loads(path.read_text()) if path.exists() else {
            'meta': {'filename': path.name, 'version': 3}, 'text_variables': {}}
        pro['meta']['filename'] = path.name
        pro['sheets'] = [[d.root_uuid, 'Root']] + [[i.inst.uuid, i.inst.name] for i in d.instances()[1:]]
        write_if_changed(path, json.dumps(pro, indent=2, sort_keys=True) + '\n')
        return path


def write_if_changed(path, text):
    if not path.exists() or path.read_text(encoding='utf-8') != text:
        path.write_text(text, encoding='utf-8')
        return True
    return False
