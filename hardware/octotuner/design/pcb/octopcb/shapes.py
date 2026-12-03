"""Obstacle model: every piece of copper (pads, tracks, vias, net-tied copper lines), every hole,
rule area and board edge as a simple shape, and raster "blocked" maps on a routing grid.

The maps answer one question exactly at every grid node: may the centre of a new track (or via)
of net N sit here?  A node is blocked when its distance to a foreign shape is smaller than

    half width of the new item + required separation(new item, shape) + MARGIN

The test is exact at the nodes (MARGIN = 0, exact fits such as a 0.20 mm wire between two lands
0.60 mm apart with 0.20 mm clearance are allowed).  Between two neighbouring free nodes a wire can
come closer to a convex CORNER of an obstacle by at most pitch^2 / (4 r), r = half width +
separation: 2.5 um for a 0.20 mm track on the 0.05 mm grid - inside KiCad's own DRC tolerance of
5 um, and DRC stays the arbiter.  The required separation mirrors the rule file: net-class
clearances, the track-to-track rules of RF75 / USB90, hole-to-hole, edge clearance, rule areas.
"""
import math

import numpy as np
import pcbnew

from . import geom, rules

TO_MM = pcbnew.ToMM
LAYER_ID = {'F.Cu': pcbnew.F_Cu, 'In1.Cu': pcbnew.In1_Cu, 'In2.Cu': pcbnew.In2_Cu, 'B.Cu': pcbnew.B_Cu}
LAYER_IDX = {name: i for i, name in enumerate(rules.CU)}
ID_IDX = {LAYER_ID[n]: i for n, i in LAYER_IDX.items()}

# own-net via pad to own-net SMD pad (no via in an SMD pad, spec 05 3.6; ruling V3: the tented via keeps a
# 0.10 mm mask web to the land's mask opening = land + 0.025 mm, plus 0.005 mm for KiCad's arc approximation).
# Was 0.10 mm before ruling V3 (a 0.075 mm web).
VIA_PAD_GAP = round(rules.MASK_EXPANSION + rules.VIA_MASK_WEB + 0.005, 4)    # 0.13 mm
EDGE_TRACK = 0.50           # rule "Tracks to board edge"
EDGE_COPPER = 0.30          # rule "JLC copper to routed edge"
HOLE_VIA_VIA = 0.20         # rule "JLC hole to hole, vias"
HOLE_PAD = 0.45             # rule "JLC hole to hole, pads"
NPTH_COPPER = 0.25          # rule "JLC non-plated hole to copper"


class Shape:
    """kind: pad | track | via | neck | graphic | keepout | edge | hole | npth
    (an Item - the new copper asked about - may also be an "escape": see separation())
    layer: 0..3 (L1..L4);  'hole' shapes use layer -1.
    geom:  ('circle', x, y, r) | ('capsule', x0, y0, x1, y1, r) | ('poly', [(x, y), ...])"""
    __slots__ = ('kind', 'layer', 'net', 'geom', 'cls', 'smd', 'no_tracks', 'no_vias', 'pth', 'tag', 'bbox')

    def __init__(self, kind, layer, net, geom_, cls='Default', smd=False, no_tracks=True, no_vias=True,
                 pth=False, tag=''):
        self.kind, self.layer, self.net, self.geom, self.cls = kind, layer, net, geom_, cls
        self.smd, self.no_tracks, self.no_vias, self.pth, self.tag = smd, no_tracks, no_vias, pth, tag
        g = geom_
        if g[0] == 'circle':
            self.bbox = (g[1] - g[3], g[2] - g[3], g[1] + g[3], g[2] + g[3])
        elif g[0] == 'capsule':
            r = g[5]
            self.bbox = (min(g[1], g[3]) - r, min(g[2], g[4]) - r, max(g[1], g[3]) + r, max(g[2], g[4]) + r)
        else:
            self.bbox = geom.bbox(g[1])

    def dist(self, X, Y):
        """Distance from points (numpy arrays or floats) to the shape, 0 inside."""
        g = self.geom
        if g[0] == 'circle':
            return np.maximum(np.hypot(X - g[1], Y - g[2]) - g[3], 0.0)
        if g[0] == 'capsule':
            return np.maximum(geom.np_dist_segment(X, Y, g[1], g[2], g[3], g[4]) - g[5], 0.0)
        return geom.np_dist_poly(X, Y, g[1])

    def dist_pt(self, x, y):
        """Scalar version of dist() (plain Python, fast for single points)."""
        g = self.geom
        if g[0] == 'circle':
            d = math.hypot(x - g[1], y - g[2]) - g[3]
            return d if d > 0 else 0.0
        if g[0] == 'capsule':
            d = geom.seg_point_dist((x, y), (g[1], g[2]), (g[3], g[4])) - g[5]
            return d if d > 0 else 0.0
        if geom.point_in_poly(g[1], x, y):
            return 0.0
        return geom.poly_edge_dist(g[1], x, y)

    def xform(self, f):
        """Copy with every coordinate mapped through f(x, y) -> (x, y) (a rigid transform)."""
        g = self.geom
        if g[0] == 'circle':
            x, y = f(g[1], g[2])
            ng = ('circle', x, y, g[3])
        elif g[0] == 'capsule':
            x0, y0 = f(g[1], g[2])
            x1, y1 = f(g[3], g[4])
            ng = ('capsule', x0, y0, x1, y1, g[5])
        else:
            ng = ('poly', [f(x, y) for x, y in g[1]])
        return Shape(self.kind, self.layer, self.net, ng, cls=self.cls, smd=self.smd, no_tracks=self.no_tracks,
                     no_vias=self.no_vias, pth=self.pth, tag=self.tag)

    def depth(self, X, Y):
        """How deep points are inside the shape (0 outside)."""
        g = self.geom
        if g[0] == 'circle':
            return np.maximum(g[3] - np.hypot(X - g[1], Y - g[2]), 0.0)
        if g[0] == 'capsule':
            return np.maximum(g[5] - geom.np_dist_segment(X, Y, g[1], g[2], g[3], g[4]), 0.0)
        v = g[1]
        inside = geom.np_inside_poly(X, Y, v)
        d = np.full(np.shape(X), np.inf)
        for i in range(len(v)):
            a, b = v[i], v[(i + 1) % len(v)]
            d = np.minimum(d, geom.np_dist_segment(X, Y, a[0], a[1], b[0], b[1]))
        return np.where(inside, d, 0.0)

    def __repr__(self):
        return f'Shape({self.kind}, L{self.layer + 1}, {self.net!r}, {self.geom[0]}, {self.tag})'


class Item:
    """A new item the maps are asked about."""
    __slots__ = ('kind', 'net', 'cls', 'clr', 'hw', 'drill', 'gnd')

    def __init__(self, kind, net, cls, hw, drill=0.0):
        self.kind, self.net, self.cls, self.hw, self.drill = kind, net, cls, hw, drill
        self.clr = rules.CLASS.get(cls, rules.CLASS['Default'])['clearance']
        self.gnd = net == 'GND'

    def key(self):
        return (self.kind, self.cls, round(self.hw, 4), round(self.drill, 4), self.gnd)


def separation(item, s, same_net):
    """Required copper-to-copper distance between a new item and a shape; None = no constraint.
    ``same_net`` is evaluated by the caller (net 0 / '' is never the same net)."""
    k = s.kind
    if k == 'hole':
        if item.kind != 'via':
            return None                                   # covered by the annulus + clearance (see README)
        return (HOLE_PAD if s.pth else HOLE_VIA_VIA) + 0.01
    if k == 'npth':
        return NPTH_COPPER
    if k == 'edge':
        return EDGE_TRACK if item.kind in ('track', 'neck', 'escape') else EDGE_COPPER
    if k == 'keepout':
        if item.kind == 'via':
            return 0.0 if s.no_vias else None
        return 0.0 if s.no_tracks else None
    if same_net:
        if item.kind == 'via' and k == 'pad' and s.smd:
            return VIA_PAD_GAP
        return None
    sep = max(item.clr, rules.CLASS.get(s.cls, rules.CLASS['Default'])['clearance'])
    if k in ('track', 'neck'):
        # item.kind 'escape' = an escape stub that lies entirely inside the escape zone of its IC (courtyard + 1 mm)
        # (Router._stub checks that): the rule file waives the track-to-track rules of RF75 /
        # USB90 tracks that touch that zone (rulings L3 / B1), i.e. towards the shapes tagged
        # 'escape' by mark_escapes().  Tracks and necks - ordinary tracks - keep them.
        if item.kind in ('track', 'neck') or (item.kind == 'escape' and s.tag != 'escape'):
            if s.cls == 'RF75':
                sep = max(sep, rules.RF75_GND_GAP if item.gnd else rules.RF75_OTHER_GAP)
            elif s.cls == 'USB90' and not item.gnd:
                sep = max(sep, rules.USB_OTHER_GAP)
        elif item.kind == 'via':
            sep = max(sep, rules.NO_VIA_MARGIN.get(s.cls, 0.0))
            if not item.gnd and s.cls in rules.VIA_TO_TRACK:
                # ruling B1: a via of another net counts like a track in "RF75 to other nets" / "USB90
                # to other nets" (GND exempt).  The router never uses the zone waiver for vias.
                sep = max(sep, rules.VIA_TO_TRACK[s.cls])
    return sep


def reference_plane_shadow(s):
    """Controlled-impedance tracks keep vias of other nets out of their corridor on EVERY layer
    (an anti-pad in L2 under the line is a discontinuity DRC cannot see)."""
    return s.kind in ('track', 'neck') and s.cls in rules.NO_VIA_MARGIN


# ---------------------------------------------------------------------- extraction from pcbnew
def _poly_pts(poly_set):
    out = []
    for i in range(poly_set.OutlineCount()):
        o = poly_set.Outline(i)
        out.append([(TO_MM(o.CPoint(j).x), TO_MM(o.CPoint(j).y)) for j in range(o.PointCount())])
    return out


def pad_shapes(pad, cls_of):
    """Shapes of one pad on every copper layer it has, plus its hole."""
    out = []
    net = str(pad.GetNetname())
    cls = cls_of(net) if net else 'Default'
    attr = pad.GetAttribute()
    ref = pad.GetParentFootprint().GetReference() if pad.GetParentFootprint() else '?'
    tag = f'{ref}.{pad.GetNumber()}'
    lset = pad.GetLayerSet()
    layers = [i for name, i in LAYER_IDX.items() if lset.Contains(LAYER_ID[name])]
    pos = pad.GetPosition()
    cx, cy = TO_MM(pos.x), TO_MM(pos.y)
    if attr == pcbnew.PAD_ATTRIB_NPTH:
        d = pad.GetDrillSize()
        r = max(TO_MM(d.x), TO_MM(d.y)) / 2
        for li in range(4):
            out.append(Shape('npth', li, '', ('circle', cx, cy, r), tag=tag))
        out.append(Shape('hole', -1, '', ('circle', cx, cy, r), pth=True, tag=tag))
        return out
    if not layers:
        return out                                          # paste / mask only aperture
    shp = pad.GetShape(pcbnew.F_Cu if 0 in layers else LAYER_ID[rules.CU[layers[0]]])
    size = pad.GetSize(pcbnew.F_Cu) if hasattr(pad, 'GetSize') else None
    g = None
    if shp == pcbnew.PAD_SHAPE_CIRCLE and pad.GetOffset(pcbnew.F_Cu).x == 0 and pad.GetOffset(pcbnew.F_Cu).y == 0:
        g = ('circle', cx, cy, TO_MM(size.x) / 2)
    if g is None:
        ps = pcbnew.SHAPE_POLY_SET()
        lid = LAYER_ID[rules.CU[layers[0]]]
        pad.TransformShapeToPolygon(ps, lid, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_OUTSIDE)
        polys = _poly_pts(ps)
        if not polys:
            return out
        g = ('poly', polys[0])
    smd = attr in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_CONN)
    for li in layers:
        out.append(Shape('pad', li, net, g, cls=cls, smd=smd, tag=tag))
    if attr == pcbnew.PAD_ATTRIB_PTH:
        d = pad.GetDrillSize()
        dx, dy = TO_MM(d.x), TO_MM(d.y)
        if abs(dx - dy) < 1e-6:
            hg = ('circle', cx, cy, dx / 2)
        else:                                               # slot: capsule along the long axis
            a = pad.GetOrientation().AsDegrees()
            L = abs(dx - dy) / 2
            vx, vy = geom.rot_vec(L if dx > dy else 0.0, 0.0 if dx > dy else L, a)
            hg = ('capsule', cx - vx, cy - vy, cx + vx, cy + vy, min(dx, dy) / 2)
        out.append(Shape('hole', -1, net, hg, pth=True, tag=tag))
    return out


def footprint_shapes(fp, cls_of):
    out = []
    for pad in fp.Pads():
        out += pad_shapes(pad, cls_of)
    ref = fp.GetReference()
    for gi in fp.GraphicalItems():
        lid = gi.GetLayer()
        if lid in ID_IDX and gi.GetClass() == 'PCB_SHAPE':
            ps = pcbnew.SHAPE_POLY_SET()
            gi.TransformShapeToPolygon(ps, lid, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_OUTSIDE)
            for poly in _poly_pts(ps):
                out.append(Shape('graphic', ID_IDX[lid], str(gi.GetNetname()) if hasattr(gi, 'GetNetname') else '',
                                 ('poly', poly), tag=f'{ref}.graphic'))
    for z in fp.Zones():
        out += zone_shapes(z, tag=f'{ref}.zone')
    return out


def zone_shapes(z, tag='zone'):
    """Rule areas become keep-out shapes (only the no-track / no-via ones matter for copper)."""
    out = []
    if not z.GetIsRuleArea():
        return out
    no_t, no_v = z.GetDoNotAllowTracks(), z.GetDoNotAllowVias()
    if not (no_t or no_v):
        return out
    polys = _poly_pts(z.Outline())
    for name, li in LAYER_IDX.items():
        if z.IsOnLayer(LAYER_ID[name]):
            for poly in polys:
                out.append(Shape('keepout', li, '', ('poly', poly), no_tracks=no_t, no_vias=no_v, tag=tag))
    return out


def track_shapes(t, cls_of):
    net = str(t.GetNetname())
    cls = cls_of(net) if net else 'Default'
    c = t.GetClass()
    if c == 'PCB_VIA':
        p = t.GetPosition()
        x, y = TO_MM(p.x), TO_MM(p.y)
        r = TO_MM(t.GetWidth(pcbnew.F_Cu)) / 2
        out = [Shape('via', li, net, ('circle', x, y, r), cls=cls, tag='via') for li in range(4)]
        out.append(Shape('hole', -1, net, ('circle', x, y, TO_MM(t.GetDrillValue()) / 2), pth=False, tag='via'))
        return out
    li = ID_IDX.get(t.GetLayer())
    if li is None:
        return []
    hw = TO_MM(t.GetWidth()) / 2
    # Ruling L2: Power necks are ordinary tracks on the board.  For the router they stay what they
    # were while they were net-tied copper lines: 'neck' shapes (a full-width wire never hangs on
    # one, and a pin that owns one is continued at neck width).
    kind = 'neck' if is_power_neck(cls, 2 * hw) else 'track'
    if c == 'PCB_ARC':
        pts = arc_points(_xy(t.GetStart()), _xy(t.GetMid()), _xy(t.GetEnd()))
        return [Shape(kind, li, net, ('capsule', a[0], a[1], b[0], b[1], hw), cls=cls, tag='arc')
                for a, b in zip(pts, pts[1:])]
    a, b = _xy(t.GetStart()), _xy(t.GetEnd())
    return [Shape(kind, li, net, ('capsule', a[0], a[1], b[0], b[1], hw), cls=cls, tag=kind)]


def is_power_neck(cls, width):
    """True for Power-class copper narrower than a full Power track (rules.POWER_MIN_W)."""
    return cls == 'Power' and width < rules.POWER_MIN_W - 1e-9


def _xy(v):
    return TO_MM(v.x), TO_MM(v.y)


def arc_points(start, mid, end, max_err=0.002):
    ax, ay = start
    bx, by = mid
    cx, cy = end
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return [start, end]
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    a0 = math.atan2(ay - uy, ax - ux)
    a1 = math.atan2(by - uy, bx - ux)
    a2 = math.atan2(cy - uy, cx - ux)
    two = 2 * math.pi
    sweep = (a2 - a0) % two
    if (a1 - a0) % two > sweep:
        sweep -= two
    n = max(2, int(abs(sweep) / (2 * math.acos(max(0.0, 1 - max_err / r)))) + 1)
    return [(ux + r * math.cos(a0 + sweep * i / n), uy + r * math.sin(a0 + sweep * i / n)) for i in range(n + 1)]


def drawing_shapes(d, cls_of):
    """Board-level graphics: Edge.Cuts -> edge shapes; net-tied copper graphics -> neck shapes."""
    out = []
    if d.GetClass() != 'PCB_SHAPE':
        return out
    lid = d.GetLayer()
    st = d.GetShape()
    if lid == pcbnew.Edge_Cuts:
        if st == pcbnew.SHAPE_T_SEGMENT:
            pts = [_xy(d.GetStart()), _xy(d.GetEnd())]
        elif st == pcbnew.SHAPE_T_ARC:
            pts = arc_points(_xy(d.GetStart()), _xy(d.GetArcMid()), _xy(d.GetEnd()))
        elif st == pcbnew.SHAPE_T_CIRCLE:
            c = _xy(d.GetCenter())
            r = TO_MM(d.GetRadius())
            pts = [(c[0] + r * math.cos(i * math.pi / 32), c[1] + r * math.sin(i * math.pi / 32)) for i in range(65)]
        else:
            ps = pcbnew.SHAPE_POLY_SET()
            d.TransformShapeToPolygon(ps, lid, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_OUTSIDE)
            pts = []
            for poly in _poly_pts(ps):
                pts = poly + poly[:1]
        for a, b in zip(pts, pts[1:]):
            for li in range(4):
                out.append(Shape('edge', li, '', ('capsule', a[0], a[1], b[0], b[1], 0.0), tag='edge'))
    elif lid in ID_IDX:
        net = str(d.GetNetname())
        cls = cls_of(net) if net else 'Default'
        li = ID_IDX[lid]
        if st == pcbnew.SHAPE_T_SEGMENT:
            a, b = _xy(d.GetStart()), _xy(d.GetEnd())
            out.append(Shape('neck', li, net, ('capsule', a[0], a[1], b[0], b[1], TO_MM(d.GetWidth()) / 2),
                             cls=cls, tag='neck'))
        else:
            ps = pcbnew.SHAPE_POLY_SET()
            d.TransformShapeToPolygon(ps, lid, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_OUTSIDE)
            for poly in _poly_pts(ps):
                out.append(Shape('neck', li, net, ('poly', poly), cls=cls, tag='copper graphic'))
    return out


def board_shapes(board, box=None):
    """All shapes of a pcb.Board (optionally only those whose bounding box touches ``box`` =
    (x0, y0, x1, y1) mm).  Zone FILLS are not obstacles: they are re-poured after routing."""
    b = board.b
    cls_of = board.netclass
    out = []

    def hit(bb):
        return box is None or not (bb[2] < box[0] or bb[0] > box[2] or bb[3] < box[1] or bb[1] > box[3])
    for fp in b.GetFootprints():
        bb = fp.GetBoundingBox(False)
        fb = (TO_MM(bb.GetLeft()), TO_MM(bb.GetTop()), TO_MM(bb.GetRight()), TO_MM(bb.GetBottom()))
        if hit(fb):
            out += [s for s in footprint_shapes(fp, cls_of) if hit(s.bbox)]
    for t in b.GetTracks():
        out += [s for s in track_shapes(t, cls_of) if hit(s.bbox)]
    for d in b.GetDrawings():
        out += [s for s in drawing_shapes(d, cls_of) if hit(s.bbox)]
    for z in b.Zones():
        out += [s for s in zone_shapes(z) if hit(s.bbox)]
    mark_escapes(board, out)
    return out


def mark_escapes(board, shapes_):
    """Tag 'escape' on every straight RF75 / USB90 track shape on L1 that touches a pin-escape
    zone (courtyard + 1.0 mm, pcb.Board.escape_courtyards): only towards those does an 'escape' item - a stub
    that lies entirely inside its IC's zone - keep the mere class clearance (rulings L3 / B1; the rule
    file's A.intersectsArea('ESCAPE_*') && B.enclosedByArea('ESCAPE_*'); see separation())."""
    polys = None
    for s in shapes_:
        if s.kind != 'track' or s.layer != 0 or s.cls not in rules.TRACK_TO_TRACK or s.geom[0] != 'capsule' \
                or s.tag != 'track':
            continue
        if polys is None:
            polys = []
            for ps in board.escape_courtyards().values():
                for i in range(ps.OutlineCount()):
                    o = ps.Outline(i)
                    polys.append([(TO_MM(o.CPoint(j).x), TO_MM(o.CPoint(j).y)) for j in range(o.PointCount())])
        g = s.geom
        a, c = (g[1], g[2]), (g[3], g[4])
        for poly in polys:
            if geom.point_in_poly(poly, *a) or geom.point_in_poly(poly, *c) or \
                    min(geom.seg_seg_dist(a, c, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))) < g[5]:
                s.tag = 'escape'
                break


# ---------------------------------------------------------------------- raster maps
class Grid:
    def __init__(self, box, pitch=0.05):
        self.pitch = pitch
        self.x0 = math.floor(box[0] / pitch + 1e-9) * pitch
        self.y0 = math.floor(box[1] / pitch + 1e-9) * pitch
        self.nx = int(math.ceil((box[2] - self.x0) / pitch - 1e-9)) + 1
        self.ny = int(math.ceil((box[3] - self.y0) / pitch - 1e-9)) + 1
        self.xs = self.x0 + np.arange(self.nx) * pitch
        self.ys = self.y0 + np.arange(self.ny) * pitch

    def node(self, x, y):
        return int(round((x - self.x0) / self.pitch)), int(round((y - self.y0) / self.pitch))

    def xy(self, i, j):
        return round(self.x0 + i * self.pitch, 6), round(self.y0 + j * self.pitch, 6)

    def inside(self, i, j):
        return 0 <= i < self.nx and 0 <= j < self.ny

    def on_grid(self, x, y, tol=1e-6):
        i, j = self.node(x, y)
        gx, gy = self.xy(i, j)
        return abs(gx - x) < tol and abs(gy - y) < tol

    def window(self, bb, r):
        """Index window (i0, i1, j0, j1) (exclusive ends) covering bbox grown by r, or None."""
        p = self.pitch
        i0 = max(0, int(math.floor((bb[0] - r - self.x0) / p)))
        i1 = min(self.nx, int(math.ceil((bb[2] + r - self.x0) / p)) + 1)
        j0 = max(0, int(math.floor((bb[1] - r - self.y0) / p)))
        j1 = min(self.ny, int(math.ceil((bb[3] + r - self.y0) / p)) + 1)
        if i0 >= i1 or j0 >= j1:
            return None
        return i0, i1, j0, j1


class Space:
    """Obstacle maps over a rectangular piece of the board.

    blocked(item, layer) -> bool array [ny, nx]: True where the centre of ``item`` may NOT be.
    via_blocked(item)     -> bool array: through via (all four layers + holes).
    add(shape) keeps the maps current while a primitive or the router adds copper.
    """

    def __init__(self, board, box, pitch=0.05, region=None, shapes=None):
        self.board = board
        self.grid = Grid(box, pitch)
        self.margin = 0.0                 # see the module docstring and README "Router: accuracy"
        grow = 2.0
        gb = (box[0] - grow, box[1] - grow, box[2] + grow, box[3] + grow)
        self.box = gb
        self.shapes = list(shapes) if shapes is not None else board_shapes(board, gb)
        self.by_net = {}
        for s in self.shapes:
            self.by_net.setdefault(s.net, []).append(s)
        self._count = {}                  # (item key, layer) -> int16 count of blocking shapes (all foreign)
        self._own = {}                    # (item key, layer, net) -> (bool own-as-foreign count, own-rule mask)
        self.region = region
        self._region_mask = {}
        self.X, self.Y = np.meshgrid(self.grid.xs, self.grid.ys)

    # -- rasterisation of one shape into an array
    def _stamp(self, arr, s, r, val):
        w = self.grid.window(s.bbox, r)
        if w is None:
            return
        i0, i1, j0, j1 = w
        d = s.dist(self.X[j0:j1, i0:i1], self.Y[j0:j1, i0:i1])
        arr[j0:j1, i0:i1] += (d < r - 2e-6).astype(arr.dtype) * val

    def _radius(self, item, s, same):
        sep = separation(item, s, same)
        if sep is None:
            return None
        if s.kind == 'hole':
            return item.drill / 2 + sep            # hole edge to hole edge
        return item.hw + sep + self.margin

    def _layer_shapes(self, item, layer):
        """Shapes that matter for ``item`` on ``layer`` (holes and impedance shadows included)."""
        for s in self.shapes:
            if s.layer == layer:
                yield s
            elif item.kind == 'via' and s.layer != -1 and reference_plane_shadow(s):
                yield s

    def _counts(self, item, layer):
        k = (item.key(), layer)
        c = self._count.get(k)
        if c is None:
            c = np.zeros((self.grid.ny, self.grid.nx), dtype=np.int16)
            for s in self._layer_shapes(item, layer):
                r = self._radius(item, s, False)
                if r is not None:
                    self._stamp(c, s, r, 1)
            self._count[k] = c
        return c

    def _own_maps(self, item, layer):
        k = (item.key(), layer, item.net)
        m = self._own.get(k)
        if m is None:
            own = np.zeros((self.grid.ny, self.grid.nx), dtype=np.int16)
            rule = np.zeros((self.grid.ny, self.grid.nx), dtype=np.int16)
            if item.net:
                for s in self.by_net.get(item.net, []):
                    if not (s.layer == layer or (item.kind == 'via' and s.layer != -1 and reference_plane_shadow(s))):
                        continue
                    r = self._radius(item, s, False)
                    if r is not None:
                        self._stamp(own, s, r, 1)
                    r2 = self._radius(item, s, True)
                    if r2 is not None:
                        self._stamp(rule, s, r2, 1)
            m = self._own[k] = (own, rule)
        return m

    def region_mask(self, inset):
        """True where a centre is NOT allowed because of the region polygon (outside it, or
        closer than ``inset`` to its boundary)."""
        key = round(inset, 4)
        m = self._region_mask.get(key)
        if m is None:
            if self.region is None:
                m = np.zeros((self.grid.ny, self.grid.nx), dtype=bool)
            else:
                inside = geom.np_inside_poly(self.X, self.Y, self.region)
                d = np.full(self.X.shape, np.inf)
                n = len(self.region)
                for i in range(n):
                    a, b = self.region[i], self.region[(i + 1) % n]
                    d = np.minimum(d, geom.np_dist_segment(self.X, self.Y, a[0], a[1], b[0], b[1]))
                m = ~inside | (d < inset - 1e-9)
            self._region_mask[key] = m
        return m

    def blocked(self, item, layer, region_inset=None):
        own, rule = self._own_maps(item, layer)
        blk = ((self._counts(item, layer) - own) > 0) | (rule > 0)
        if self.region is not None:
            blk = blk | self.region_mask(item.hw if region_inset is None else region_inset)
        return blk

    def hole_blocked(self, item):
        """Hole-to-hole for a new via (all nets, also its own)."""
        k = (('hole', round(item.drill, 4)), -1)
        c = self._count.get(k)
        if c is None:
            c = np.zeros((self.grid.ny, self.grid.nx), dtype=np.int16)
            for s in self.shapes:
                if s.kind == 'hole':
                    self._stamp(c, s, item.drill / 2 + (HOLE_PAD if s.pth else HOLE_VIA_VIA) + 0.011, 1)
            self._count[k] = c
        return c > 0

    def via_blocked(self, item):
        blk = self.hole_blocked(item)
        for layer in range(4):
            blk = blk | self.blocked(item, layer)
        return blk

    def add(self, s):
        """Register a new shape and update every map that already exists."""
        self.shapes.append(s)
        self.by_net.setdefault(s.net, []).append(s)
        for (ikey, layer), c in self._count.items():
            if ikey[0] == 'hole':
                if s.kind == 'hole':
                    self._stamp(c, s, ikey[1] / 2 + (HOLE_PAD if s.pth else HOLE_VIA_VIA) + 0.011, 1)
                continue
            item = _item_from_key(ikey)
            if s.layer == layer or (item.kind == 'via' and s.layer != -1 and reference_plane_shadow(s)):
                r = self._radius(item, s, False)
                if r is not None:
                    self._stamp(c, s, r, 1)
        self._own_update(s, +1)

    def _own_update(self, s, val):
        for (ikey, layer, net), (own, rule) in self._own.items():
            if net != s.net:
                continue
            item = _item_from_key(ikey)
            item.net = net
            if not (s.layer == layer or (item.kind == 'via' and s.layer != -1 and reference_plane_shadow(s))):
                continue
            r = self._radius(item, s, False)
            if r is not None:
                self._stamp(own, s, r, val)
            r2 = self._radius(item, s, True)
            if r2 is not None:
                self._stamp(rule, s, r2, val)

    def remove(self, s):
        self.shapes.remove(s)
        self.by_net[s.net].remove(s)
        for (ikey, layer), c in self._count.items():
            if ikey[0] == 'hole':
                if s.kind == 'hole':
                    self._stamp(c, s, ikey[1] / 2 + (HOLE_PAD if s.pth else HOLE_VIA_VIA) + 0.011, -1)
                continue
            item = _item_from_key(ikey)
            if s.layer == layer or (item.kind == 'via' and s.layer != -1 and reference_plane_shadow(s)):
                r = self._radius(item, s, False)
                if r is not None:
                    self._stamp(c, s, r, -1)
        self._own_update(s, -1)

    # -- point queries (snap to the nearest grid node)
    def via_ok(self, item, x, y):
        i, j = self.grid.node(x, y)
        if not self.grid.inside(i, j):
            return False
        return not bool(self.via_blocked(item)[j, i])

    def clear(self, item, layer, pts, step=0.01):
        """Exact check of a polyline of ``item`` against every shape (no grid involved): True if
        the wire keeps its separation everywhere and stays inside the region."""
        net = item.net
        for a, b in zip(pts, pts[1:]):
            n = max(1, int(math.ceil(geom.dist(a, b) / step)))
            t = np.linspace(0.0, 1.0, n + 1)
            X = a[0] + (b[0] - a[0]) * t
            Y = a[1] + (b[1] - a[1]) * t
            lo = (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
            if self.region is not None:
                if not bool(np.all(geom.np_inside_poly(X, Y, self.region))):
                    return False
            for s in self.shapes:
                if s.layer != layer:
                    continue
                same = bool(net) and s.net == net
                sep = separation(item, s, same)
                if sep is None:
                    continue
                r = item.hw + sep
                bb = s.bbox
                if bb[0] - r > lo[2] or bb[2] + r < lo[0] or bb[1] - r > lo[3] or bb[3] + r < lo[1]:
                    continue
                if bool(np.any(s.dist(X, Y) < r - 2e-6)):
                    return False
        return True

    def track_ok(self, item, layer, pts):
        """True if a polyline of ``item`` is clear (sampled every half grid step)."""
        blk = self.blocked(item, layer)
        step = self.grid.pitch / 2
        for a, b in zip(pts, pts[1:]):
            n = max(1, int(math.ceil(geom.dist(a, b) / step)))
            for q in range(n + 1):
                x = a[0] + (b[0] - a[0]) * q / n
                y = a[1] + (b[1] - a[1]) * q / n
                i, j = self.grid.node(x, y)
                if not self.grid.inside(i, j) or blk[j, i]:
                    return False
        return True


def _item_from_key(k):
    kind, cls, hw, drill, gnd = k
    it = Item(kind, 'GND' if gnd else '', cls, hw, drill)
    return it


def via_shapes(net, cls, x, y, size, drill):
    out = [Shape('via', li, net, ('circle', x, y, size / 2), cls=cls, tag='via') for li in range(4)]
    out.append(Shape('hole', -1, net, ('circle', x, y, drill / 2), pth=False, tag='via'))
    return out


def seg_shapes(net, cls, layer, pts, width, kind='track'):
    return [Shape(kind, layer, net, ('capsule', a[0], a[1], b[0], b[1], width / 2), cls=cls, tag=kind)
            for a, b in zip(pts, pts[1:])]
