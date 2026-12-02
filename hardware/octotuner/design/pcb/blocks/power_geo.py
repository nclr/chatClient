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
