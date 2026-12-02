"""Helpers of the power block (blocks/power.py): book-keeping, rectangles, copper pours with their own
priorities, silkscreen references, via groups, and measurements DRC does not make (THT keep-away, part-to-pin
distances, hot-loop sizes)."""
import math

import pcbnew

from octopcb import geom
from octopcb.pcb import FROM_MM, TO_MM


class Ctx:
    """Book-keeping of one build: zone priorities (block-local zones need >= 10), report."""

    def __init__(self, blk):
        self.blk = blk
        self.prio = 10
        self.rep = {}
        self.vias = {}             # net -> count of vias drawn by the block's helpers

    def next_prio(self):
        self.prio += 1
        return self.prio


def snap(v, g=0.05):
    return round(round(v / g) * g, 4)


def rect(x0, y0, x1, y1):
    return [(min(x0, x1), min(y0, y1)), (max(x0, x1), min(y0, y1)), (max(x0, x1), max(y0, y1)),
            (min(x0, x1), max(y0, y1))]


def pbox(p, grow=0.0):
    """(x0, y0, x1, y1) of a PadRef (axis-aligned land), grown on all sides."""
    return (p.x - p.w / 2 - grow, p.y - p.h / 2 - grow, p.x + p.w / 2 + grow, p.y + p.h / 2 + grow)


def pour(blk, cx, net, poly, layer='F.Cu', connect='solid', clearance=None, name=None, prio=None,
         thermal_gap=None, thermal_spoke=None):
    """Block-local copper pour (zone) with a priority of its own (>= 10, never equal to another one)."""
    return blk.zone(net, layer, poly, priority=prio if prio is not None else cx.next_prio(),
                    clearance=clearance, connect=connect, name=name, thermal_gap=thermal_gap,
                    thermal_spoke=thermal_spoke)


def silk_ref(blk, ref, x, y, rot=0, size=1.0, justify='center'):
    """Reference of ``ref`` on F.SilkS at (x, y) (local), 1.0 mm / 0.15 mm (JLC minimum)."""
    fp = blk.board.fp(blk.ref(ref))
    f = fp.Reference()
    f.SetLayer(pcbnew.F_SilkS)
    f.SetVisible(True)
    f.SetTextSize(pcbnew.VECTOR2I(FROM_MM(size), FROM_MM(size)))
    f.SetTextThickness(FROM_MM(0.15))
    bx, by = blk.to_board((x, y))
    f.SetPosition(pcbnew.VECTOR2I(FROM_MM(bx), FROM_MM(by)))
    f.SetTextAngleDegrees(rot % 180)
    f.SetKeepUpright(True)
    f.SetHorizJustify({'left': pcbnew.GR_TEXT_H_ALIGN_LEFT, 'center': pcbnew.GR_TEXT_H_ALIGN_CENTER,
                       'right': pcbnew.GR_TEXT_H_ALIGN_RIGHT}[justify])
    return f


def via_grid(x0, y0, nx, ny, pitch_x, pitch_y):
    return [(snap(x0 + i * pitch_x), snap(y0 + j * pitch_y)) for j in range(ny) for i in range(nx)]


def vias(blk, cx, net, pts, power=False):
    for p in pts:
        blk.via(net, p[0], p[1], power=power)
    cx.vias[net] = cx.vias.get(net, 0) + len(pts)
    return pts


# ---------------------------------------------------------------------------- measurements
def courtyard_polys(blk, ref):
    fp = blk.board.fp(blk.ref(ref))
    fp.BuildCourtyardCaches()
    ps = fp.GetCourtyard(pcbnew.F_CrtYd)
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        out.append([(TO_MM(o.CPoint(j).x), TO_MM(o.CPoint(j).y)) for j in range(o.PointCount())])
    return out


def pad_poly(pad, layer=pcbnew.F_Cu):
    ps = pcbnew.SHAPE_POLY_SET()
    pad.TransformShapeToPolygon(ps, layer, 0, FROM_MM(0.002), pcbnew.ERROR_INSIDE)
    return ps


def poly_dist(a, b):
    """Smallest distance between two SHAPE_POLY_SETs (0 if they touch or overlap), mm."""
    c = pcbnew.SHAPE_POLY_SET(a)
    c.BooleanIntersection(b)
    if c.OutlineCount() and c.Area() > 0:
        return 0.0
    best = 1e9
    for pa in (a, b):
        pb = b if pa is a else a
        for i in range(pa.OutlineCount()):
            o = pa.Outline(i)
            for j in range(o.PointCount()):
                p = o.CPoint(j)
                for k in range(pb.OutlineCount()):
                    q = pb.Outline(k)
                    n = q.PointCount()
                    for m in range(n):
                        s0, s1 = q.CPoint(m), q.CPoint((m + 1) % n)
                        d = geom.seg_seg_dist((TO_MM(p.x), TO_MM(p.y)), (TO_MM(p.x), TO_MM(p.y)),
                                              (TO_MM(s0.x), TO_MM(s0.y)), (TO_MM(s1.x), TO_MM(s1.y)))
                        best = min(best, d)
    return best


def tht_keepaway(blk, tht_refs, smt_refs):
    """Distance from every through-hole pad of ``tht_refs`` to the lands (copper) and the courtyard of every
    SMT part of ``smt_refs`` (spec 05 4.4: keep 3 mm free of SMT parts around through-hole pads).  Returns a
    list of (tht pad, smt ref, land distance, courtyard distance), nearest first per THT pad."""
    out = []
    board = blk.board
    for tr in tht_refs:
        fp = board.fp(blk.ref(tr))
        for tp in fp.Pads():
            if tp.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
                continue
            tpoly = pad_poly(tp)
            near = []
            for sr in smt_refs:
                sfp = board.fp(blk.ref(sr))
                if sfp.GetAttributes() & pcbnew.FP_THROUGH_HOLE:
                    continue
                lands = [pad_poly(p) for p in sfp.Pads() if p.GetLayerSet().Contains(pcbnew.F_Cu)]
                if not lands:
                    continue
                dl = min(poly_dist(tpoly, lp) for lp in lands)
                sfp.BuildCourtyardCaches()
                cy = sfp.GetCourtyard(pcbnew.F_CrtYd)
                dc = poly_dist(tpoly, cy) if cy.OutlineCount() else dl
                near.append((dl, dc, sr))
            near.sort()
            for dl, dc, sr in near[:3]:
                out.append((f'{fp.GetReference()}.{tp.GetNumber()}', sr, round(dl, 3), round(dc, 3)))
    return out


def edge_dist(p, q):
    """Edge-to-edge distance of two PadRefs (axis-aligned boxes)."""
    a, b = pbox(p), pbox(q)
    dx = max(b[0] - a[2], a[0] - b[2], 0.0)
    dy = max(b[1] - a[3], a[1] - b[3], 0.0)
    return math.hypot(dx, dy)


# ---------------------------------------------------------------------------- polygons and pours
def union(rects_or_polys):
    """Outlines (list of point lists) of the union of rectangles (x0, y0, x1, y1) and polygons [(x, y), ...]."""
    ps = pcbnew.SHAPE_POLY_SET()
    for r in rects_or_polys:
        poly = rect(*r) if (len(r) == 4 and not isinstance(r[0], (tuple, list))) else r
        one = pcbnew.SHAPE_POLY_SET()
        one.NewOutline()
        for x, y in poly:
            one.Append(FROM_MM(x), FROM_MM(y))
        ps.BooleanAdd(one)
    ps.Simplify()
    out = []
    for i in range(ps.OutlineCount()):
        if ps.HoleCount(i):
            raise ValueError('union: polygon with a hole')
        o = ps.Outline(i)
        out.append([(round(TO_MM(o.CPoint(j).x), 4), round(TO_MM(o.CPoint(j).y), 4)) for j in range(o.PointCount())])
    return out


def pour_union(blk, cx, net, shapes, layer='F.Cu', connect='solid', name=None, clearance=None,
               thermal_gap=None, thermal_spoke=None):
    """One block-local zone per outline of the union of ``shapes``; each with its own priority."""
    zs = []
    for poly in union(shapes):
        zs.append(pour(blk, cx, net, poly, layer=layer, connect=connect, name=name, clearance=clearance,
                       thermal_gap=thermal_gap, thermal_spoke=thermal_spoke))
    cx.rep.setdefault('pours', []).append({'net': blk.net(net), 'layer': layer, 'name': name,
                                           'area': round(sum(_area(p) for p in union(shapes)), 2)})
    return zs


def _area(poly):
    a = 0.0
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        a += x0 * y1 - x1 * y0
    return abs(a) / 2


def track_len(pts):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))


# ---------------------------------------------------------------------------- silkscreen placement
def _bbox(item, grow=0.0):
    b = item.GetBoundingBox()
    return (TO_MM(b.GetLeft()) - grow, TO_MM(b.GetTop()) - grow, TO_MM(b.GetRight()) + grow, TO_MM(b.GetBottom()) + grow)


def _hit(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


class Silk:
    """Places silkscreen texts and references at the first candidate spot that keeps 0.15 mm from every pad
    (copper of any layer set that includes F.Cu), every other silkscreen item and the region border, and stays
    out of the keep-clear circles.  Records what it could not place."""

    def __init__(self, blk, box, circles=()):
        self.blk, self.box, self.circles = blk, box, list(circles)
        self.obst = []
        self.failed = []
        self.placed = {}
        b = blk.board.b
        for fp in b.GetFootprints():
            fp.BuildCourtyardCaches()
            cy = fp.GetCourtyard(pcbnew.F_CrtYd)
            if cy.OutlineCount():                        # text over a part body is hidden by the part
                bb = cy.BBox()
                self.obst.append((TO_MM(bb.GetLeft()), TO_MM(bb.GetTop()), TO_MM(bb.GetRight()), TO_MM(bb.GetBottom())))
            for p in fp.Pads():
                if p.GetLayerSet().Contains(pcbnew.F_Cu):
                    self.obst.append(_bbox(p, 0.15))
            for g in fp.GraphicalItems():
                if g.GetLayer() == pcbnew.F_SilkS:
                    self.obst.append(_bbox(g, 0.15))
            for f in fp.GetFields():
                if f.IsVisible() and f.GetLayer() == pcbnew.F_SilkS:
                    self.obst.append(_bbox(f, 0.15))
        for d in b.GetDrawings():
            if d.GetLayer() == pcbnew.F_SilkS:
                self.obst.append(_bbox(d, 0.15))

    def _ok(self, bb):
        x0, y0, x1, y1 = self.box
        if bb[0] < x0 or bb[1] < y0 or bb[2] > x1 or bb[3] > y1:
            return False
        for (cx_, cy_, r) in self.circles:
            nx, ny = min(max(cx_, bb[0]), bb[2]), min(max(cy_, bb[1]), bb[3])
            if math.hypot(nx - cx_, ny - cy_) < r:
                return False
        return not any(_hit(bb, o) for o in self.obst)

    @staticmethod
    def _style(t, size, rot, justify):
        t.SetTextSize(pcbnew.VECTOR2I(FROM_MM(size), FROM_MM(size)))
        t.SetTextThickness(FROM_MM(0.15))
        t.SetTextAngleDegrees(rot % 180)
        t.SetHorizJustify({'left': pcbnew.GR_TEXT_H_ALIGN_LEFT, 'center': pcbnew.GR_TEXT_H_ALIGN_CENTER,
                           'right': pcbnew.GR_TEXT_H_ALIGN_RIGHT}[justify])

    def _probe(self, txt, x, y, rot, justify, size):
        t = pcbnew.PCB_TEXT(self.blk.board.b)
        t.SetText(txt)
        t.SetLayer(pcbnew.F_SilkS)
        self._style(t, size, rot, justify)
        t.SetPosition(pcbnew.VECTOR2I(FROM_MM(x), FROM_MM(y)))
        return _bbox(t, 0.0)

    def group(self, key, items, cands, size=1.0):
        """items: list of (kind, value) with kind 'ref' (value = reference) or 'text' (value = string).
        cands: list of candidates, each a list of (x, y, rot, justify) per item.  All items of a candidate must
        fit; the first candidate that fits is applied."""
        for cand in cands:
            boxes = []
            for (kind, val), (x, y, rot, just) in zip(items, cand):
                txt = val if kind == 'text' else val
                boxes.append(self._probe(txt, x, y, rot, just, size))
            if all(self._ok(bb) for bb in boxes) and not any(_hit(a, b) for i, a in enumerate(boxes)
                                                            for b in boxes[i + 1:]):
                for (kind, val), (x, y, rot, just), bb in zip(items, cand, boxes):
                    if kind == 'text':
                        self.blk.text(val, x, y, 'F.SilkS', size=size, rot=rot, justify=just)
                    else:
                        fp = self.blk.board.fp(self.blk.ref(val))
                        f = fp.Reference()
                        f.SetLayer(pcbnew.F_SilkS)
                        f.SetVisible(True)
                        self._style(f, size, rot, just)
                        f.SetKeepUpright(True)
                        f.SetPosition(pcbnew.VECTOR2I(FROM_MM(x), FROM_MM(y)))
                    self.obst.append((bb[0] - 0.15, bb[1] - 0.15, bb[2] + 0.15, bb[3] + 0.15))
                self.placed[key] = cand[0][:2]
                return True
        self.failed.append(key)
        diag = []
        for cand in cands[:6]:
            for (kind, val), (x, y, rot, just) in zip(items, cand):
                bb = self._probe(val, x, y, rot, just, size)
                hits = [tuple(round(v, 2) for v in o) for o in self.obst if _hit(bb, o)]
                diag.append(((x, y), [round(v, 2) for v in bb], hits[:3]))
        self.diag = getattr(self, 'diag', {})
        self.diag[key] = diag
        return False


def around(box, gap=0.25, h=1.0, step=0.5, n=4):
    """Candidate anchor points for a one-line text of height h around a rectangle (x0, y0, x1, y1):
    (x, y, rot, justify) north, south (centred, sliding), west / east (justified towards the box), vertical."""
    x0, y0, x1, y1 = box
    cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2
    d = gap + h * 0.85
    out = []
    for k in range(n):
        for s in ((0,) if k == 0 else (+k * step, -k * step)):
            out += [(cx_ + s, y0 - d, 0, 'center'), (cx_ + s, y1 + d, 0, 'center'),
                    (x0 - gap - 0.1, cy_ + s, 0, 'right'), (x1 + gap + 0.1, cy_ + s, 0, 'left'),
                    (x0 - d, cy_ + s, 90, 'center'), (x1 + d, cy_ + s, 90, 'center')]
    return out


def scan(x, y, rmax=6.0, step=0.25, keep_out=None):
    """Grid points within rmax of (x, y), nearest first; ``keep_out`` (x0, y0, x1, y1) excludes a box (the part
    itself)."""
    pts = []
    n = int(rmax / step)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            px, py = x + i * step, y + j * step
            d = math.hypot(i * step, j * step)
            if d > rmax:
                continue
            if keep_out and keep_out[0] <= px <= keep_out[2] and keep_out[1] <= py <= keep_out[3]:
                continue
            pts.append((d, round(px, 3), round(py, 3)))
    pts.sort()
    return [(px, py) for _, px, py in pts]
