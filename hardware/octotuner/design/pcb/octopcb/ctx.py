"""Block context: every placement and every piece of copper of a block goes through a Block.

A block function works in its own LOCAL frame (mm, x right, y down, origin = block origin).  The
Block applies
  * a rigid transform (rotation 0/90/180/270 about the origin, then translation) to footprint
    positions and orientations and to every coordinate of tracks, arcs, vias, zones, rule areas,
    mask openings and texts,
  * a reference map (local reference -> board reference),
  * a net map (local net name -> board net name),
so the same function can be instantiated several times (the eight tuner cells).
"""
import math
import re

import pcbnew

from . import geom, rules, shapes
from .pcb import FROM_MM, TO_MM, V

LAYERS = {
    'F.Cu': pcbnew.F_Cu, 'In1.Cu': pcbnew.In1_Cu, 'In2.Cu': pcbnew.In2_Cu, 'B.Cu': pcbnew.B_Cu,
    'F.SilkS': pcbnew.F_SilkS, 'B.SilkS': pcbnew.B_SilkS, 'F.Mask': pcbnew.F_Mask, 'B.Mask': pcbnew.B_Mask,
    'F.Paste': pcbnew.F_Paste, 'F.Fab': pcbnew.F_Fab, 'B.Fab': pcbnew.B_Fab, 'F.CrtYd': pcbnew.F_CrtYd,
    'Cmts.User': pcbnew.Cmts_User, 'Dwgs.User': pcbnew.Dwgs_User, 'Edge.Cuts': pcbnew.Edge_Cuts,
}
LAYER_ALIAS = {'L1': 'F.Cu', 'L2': 'In1.Cu', 'L3': 'In2.Cu', 'L4': 'B.Cu'}

# Pin-width copper ("neck", README section 6) is an ordinary track (ruling L2): the rule file allows
# Power tracks down to 0.20 mm and "build stats" fails on more than 3 mm of Power track below
# 0.30 mm at one pad.  Pin escapes beside RF75 / USB90 pins are ordinary tracks too (ruling L3): the
# rule file waives the track-to-track rules for tracks that lie entirely inside the escape zone of
# the IC (courtyard + 1.0 mm, ruling B1; pcb.Board.escape_courtyards; _seg splits segments at that border).  The toolkit writes no
# net-tied copper lines any more; "build stats" fails on any it finds.


def lname(layer):
    return LAYER_ALIAS.get(layer, layer)


def lid(layer):
    return LAYERS[lname(layer)]


class PadRef:
    """A pad of a placed footprint, in the LOCAL frame of the block that asked for it.

    x, y        pad centre
    w, h        extent along local x / y
    net         BOARD net name ('' if none)
    layer       'F.Cu', or '*' for a through-hole pad
    side        'N' 'E' 'S' 'W' side of its footprint the pad sits on ('C' = centre pad)
    ux, uy      unit vector of the escape direction (outwards, along the pad's long axis)
    fine        True for narrow elongated pads (QFN / WSON / fine SO): escape straight out first
    """
    __slots__ = ('ref', 'num', 'x', 'y', 'w', 'h', 'net', 'layer', 'side', 'ux', 'uy', 'fine', 'smd', 'length')

    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)

    @property
    def xy(self):
        return (self.x, self.y)

    def out(self, d):
        """Point at distance d from the pad centre in the escape direction."""
        return (round(self.x + self.ux * d, 6), round(self.y + self.uy * d, 6))

    def end(self, d=0.0):
        """Point d beyond the outer end of the pad (d = 0: on the pad's outer edge)."""
        return self.out(self.length / 2 + d)

    def side_pt(self, dx_perp, d=0.0):
        """Point shifted dx_perp to the left of the escape direction and d along it."""
        return (round(self.x + self.ux * d + self.uy * dx_perp, 6),
                round(self.y + self.uy * d - self.ux * dx_perp, 6))

    def __iter__(self):
        yield self.x
        yield self.y

    def __repr__(self):
        return (f'PadRef({self.ref}.{self.num} @({self.x:.3f},{self.y:.3f}) net={self.net} side={self.side} '
                f'escape=({self.ux:+.0f},{self.uy:+.0f}) fine={self.fine})')


def _xy(p):
    if isinstance(p, PadRef):
        return (p.x, p.y)
    return (float(p[0]), float(p[1]))


class Block:
    def __init__(self, board, name, origin=(0.0, 0.0), rot=0, refmap=None, netmap=None, region=None,
                 ports=None):
        """board: pcb.Board;  origin/rot: where the local frame sits on the board;
        refmap / netmap: dict or callable local -> board (None = identity);
        region: polygon [(x, y), ...] in LOCAL coordinates;  ports: list of dicts in LOCAL
        coordinates {name, net, x, y, layer, dir}."""
        self.board = board
        self.name = name
        self.tf = geom.Transform(origin, rot)
        self._refmap = refmap
        self._netmap = netmap
        self.region = [tuple(p) for p in region] if region else None
        self.ports = {p['name']: dict(p) for p in (ports or [])}
        self.items = []                      # (kind, pcbnew item) created by this block
        self.refs = []                       # board references placed by this block
        self.reports = []                    # diff pair / router / primitive reports
        self.intent = []                     # (kind, item, board net name the block asked for)
        g = 0.05
        if any(abs(v / g - round(v / g)) > 1e-6 for v in (self.tf.ox, self.tf.oy)):
            board.log.append(f'{name}: block origin {origin} is not on the 0.05 mm grid')
        board.blocks.append(self)

    # ------------------------------------------------------------------ naming
    def ref(self, r):
        m = self._refmap
        if m is None:
            return r
        return m(r) if callable(m) else m.get(r, r)

    def net(self, n):
        if not n:
            return ''
        m = self._netmap
        if m is None:
            return n
        return m(n) if callable(m) else m.get(n, n)

    def _net(self, n):
        return self.board.net(self.net(n))

    def netclass(self, n):
        return self.board.netclass(self.net(n))

    # ------------------------------------------------------------------ transform helpers
    def to_board(self, p):
        return self.tf.pt(*_xy(p))

    def to_local(self, x, y):
        return self.tf.inv(x, y)

    def region_board(self):
        return self.tf.pts(self.region) if self.region else None

    def board_ports(self):
        """Ports with BOARD coordinates, board net names and board directions."""
        out = []
        for p in self.ports.values():
            x, y = self.tf.pt(p['x'], p['y'])
            d = p.get('dir')
            if d in geom.DIRS:
                d = geom.side_of(*self.tf.vec(*geom.DIRS[d]))
            out.append({'block': self.name, 'name': p['name'], 'net': self.net(p['net']), 'x': x, 'y': y,
                        'layer': p.get('layer', 'F.Cu'), 'dir': d})
        return out

    def port(self, name):
        p = self.ports[name]
        return (p['x'], p['y'])

    # ------------------------------------------------------------------ placement
    def place(self, ref, x, y, rot=0, ref_text='fab', _quiet=False):
        """Put footprint ``ref`` (local name) at local (x, y) with local orientation ``rot``
        (degrees, counter-clockwise on screen, any angle).  ref_text: 'fab' (reference shown on
        F.Fab at the part centre, 0.5 mm; default), 'silk' (keep the library's silkscreen
        reference), 'hide'.  All parts stay on the top side."""
        bref = self.ref(ref)
        fp = self.board.fp(bref)
        owner = self.board.placed.get(bref)
        if owner is not None:
            raise ValueError(f'{self.name}: {bref} is already placed by block "{owner}"')
        bx, by = self.tf.pt(x, y)
        fp.SetOrientationDegrees(self.tf.angle(rot))
        fp.SetPosition(V(bx, by))
        self._ref_text(fp, ref_text)
        self.board.placed[bref] = self.name
        self.refs.append(bref)
        if not _quiet and any(abs(v / 0.05 - round(v / 0.05)) > 1e-6 for v in (bx, by)):
            self.board.log.append(f'{self.name}: {bref} placed off the 0.05 mm grid at ({bx}, {by})')
        return fp

    def place_facing(self, ref, target, dist, lateral=0.0, pad='1', ref_text='fab', snap=0.05):
        """Place a part with its CENTRE ``dist`` beyond the outer end of pad ``target`` (a PadRef)
        along its escape direction (``lateral`` to the left of it), rotated in 90 degree steps so
        that the part's pad ``pad`` is the one nearest to the target.  ``dist`` is measured to the
        part centre: 1.2 mm suits an 0402, an 0805 needs about 1.9 mm.  The BOARD position is
        snapped to the ``snap`` grid (0.05 mm; None = as computed), because many lands end off
        the grid.  Returns the footprint."""
        x, y = target.side_pt(lateral, target.length / 2 + dist)
        if snap:
            bx, by = self.tf.pt(x, y)
            x, y = self.tf.inv(round(round(bx / snap) * snap, 6), round(round(by / snap) * snap, 6))
        best = None
        fp = None
        for rot in (0, 90, 180, 270):
            if fp is not None:
                self.board.placed.pop(self.ref(ref), None)
                self.refs.remove(self.ref(ref))
            fp = self.place(ref, x, y, rot, ref_text, _quiet=True)
            q = self.pad(ref, pad)
            d = geom.dist(q.xy, target.xy)
            if best is None or d < best[0] - 1e-9:
                best = (d, rot)
        self.board.placed.pop(self.ref(ref), None)
        self.refs.remove(self.ref(ref))
        return self.place(ref, x, y, best[1], ref_text)

    def _ref_text(self, fp, mode):
        f = fp.Reference()
        if mode == 'silk':
            return
        if mode == 'hide':
            f.SetVisible(False)
            return
        f.SetLayer(pcbnew.F_Fab)
        bb = fp.GetBoundingBox(False)
        h = max(0.25, min(0.8, 0.45 * min(TO_MM(bb.GetWidth()), TO_MM(bb.GetHeight()))))
        f.SetTextSize(pcbnew.VECTOR2I(FROM_MM(h), FROM_MM(h)))
        f.SetTextThickness(FROM_MM(max(0.04, h * 0.15)))
        f.SetPosition(fp.GetPosition())
        f.SetTextAngleDegrees(0)
        f.SetKeepUpright(True)
        v = fp.Value()
        v.SetVisible(False)

    def is_placed(self, ref):
        return self.ref(ref) in self.board.placed

    # ------------------------------------------------------------------ pads
    def pad(self, ref, num):
        """PadRef of pad ``num`` of footprint ``ref`` (local reference), local coordinates."""
        bref = self.ref(ref)
        fp = self.board.fp(bref)
        num = str(num)
        pads = [p for p in fp.Pads() if str(p.GetNumber()) == num]
        if not pads:
            raise KeyError(f'{bref}: no pad "{num}"')
        pad = pads[0]
        return self._padref(fp, pad, ref)

    def pads(self, ref):
        bref = self.ref(ref)
        fp = self.board.fp(bref)
        return [self._padref(fp, p, ref) for p in fp.Pads() if str(p.GetNumber()) != '']

    def _padref(self, fp, pad, ref):
        cu = [p for p in fp.Pads() if str(p.GetNumber()) != '' and
              (p.GetLayerSet().Contains(pcbnew.F_Cu) or p.GetLayerSet().Contains(pcbnew.B_Cu))]
        xs = [p.GetPosition().x for p in cu]
        ys = [p.GetPosition().y for p in cu]
        cxb, cyb = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        pos = pad.GetPosition()
        size = pad.GetSize(pcbnew.F_Cu)
        sx, sy = TO_MM(size.x), TO_MM(size.y)
        ang = pad.GetOrientation().AsDegrees()
        # long axis of the pad in board coordinates
        ax = geom.rot_vec(1.0, 0.0, ang) if sx >= sy else geom.rot_vec(0.0, 1.0, ang)
        dx, dy = TO_MM(pos.x - cxb), TO_MM(pos.y - cyb)
        long_, short_ = max(sx, sy), min(sx, sy)
        elong = long_ >= 1.3 * short_
        if abs(dx) < 1e-6 and abs(dy) < 1e-6:
            ub, side_b = (0.0, 0.0), None
        elif elong and abs(ax[0] * dx + ax[1] * dy) > 0.25 * math.hypot(dx, dy):
            s = 1.0 if ax[0] * dx + ax[1] * dy > 0 else -1.0
            ub = (ax[0] * s, ax[1] * s)
            side_b = geom.side_of(*ub)
        else:
            side_b = geom.side_of(dx, dy)
            ub = tuple(float(v) for v in geom.DIRS[side_b])
            # pad length along the escape direction
        ul = self.tf.inv_vec(*ub)
        ul = (round(ul[0], 9), round(ul[1], 9))
        x, y = self.tf.inv(TO_MM(pos.x), TO_MM(pos.y))
        # extents along local axes (pads are axis-aligned for 0/90/180/270 rotations)
        wb = abs(geom.rot_vec(sx, 0, ang)[0]) + abs(geom.rot_vec(0, sy, ang)[0])
        hb = abs(geom.rot_vec(sx, 0, ang)[1]) + abs(geom.rot_vec(0, sy, ang)[1])
        if self.tf.rot in (90, 270):
            wb, hb = hb, wb
        length = abs(ul[0]) * wb + abs(ul[1]) * hb if ub != (0.0, 0.0) else min(wb, hb)
        attr = pad.GetAttribute()
        smd = attr in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_CONN)
        return PadRef(ref=ref, num=str(pad.GetNumber()), x=x, y=y, w=round(wb, 6), h=round(hb, 6),
                      net=str(pad.GetNetname()), layer='F.Cu' if smd else '*',
                      side=(geom.side_of(*ul) if side_b else 'C'), ux=ul[0], uy=ul[1],
                      fine=bool(smd and elong and short_ <= 0.35 and ub != (0.0, 0.0)), smd=smd,
                      length=round(length, 6))

    # ------------------------------------------------------------------ copper
    def _width(self, net, width):
        if width is not None:
            return float(width)
        return self.board.track_width(self.net(net))

    def track(self, net, pts, width=None, layer='F.Cu', corner=None, radius=0.3):
        """Track polyline (local coordinates; points may be PadRef objects).  width: default =
        the net class track width.  corner: None (as given), 'chamfer' (cut every corner by
        ``radius``), 'arc' (fillet with ``radius``, real PCB_ARC objects), '45' (insert 45 degree
        doglegs so that every segment is at 0/45/90 degrees)."""
        pts = geom.dedupe([_xy(p) for p in pts])
        if len(pts) < 2:
            return []
        w = self._width(net, width)
        ni = self._net(net)
        made = []
        if corner == '45':
            pts = geom.octilinear(pts)
        elif corner == 'chamfer':
            pts = geom.chamfer(pts, radius)
        if corner == 'arc':
            for el in geom.fillet(pts, radius):
                if el[0] == 'line':
                    made += self._seg(ni, el[1], el[2], w, layer)
                else:
                    made.append(self._arc(ni, el[1], el[2], el[3], w, layer))
        else:
            for a, b in zip(pts, pts[1:]):
                made += self._seg(ni, a, b, w, layer)
        return made

    def _seg(self, ni, a, b, w, layer):
        """One straight track a-b (LOCAL mm).  On F.Cu it is cut where it crosses the border of a
        pin-escape zone (courtyard + 1.0 mm, ruling B1) shrunk by w / 2 + ESCAPE_MARGIN: the piece inside then
        lies entirely in the zone, which is what the rule file's waiver tests.  Returns the first
        list of pieces."""
        pa, pb = self.tf.pt(*a), self.tf.pt(*b)
        pts = [pa, pb]
        if lname(layer) == 'F.Cu':
            pts = self._escape_split(pa, pb, w)
        made = []
        for p, q in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.board.b)
            t.SetStart(V(*p))
            t.SetEnd(V(*q))
            t.SetWidth(FROM_MM(w))
            t.SetLayer(lid(layer))
            t.SetNet(ni)
            self.board.b.Add(t)
            self.items.append(('track', t))
            self.intent.append(('track', t, str(ni.GetNetname())))
            made.append(t)
        return made

    def _escape_split(self, pa, pb, w):
        """BOARD points of the segment pa-pb with the crossings of every escape zone border
        (shrunk by w / 2 + ESCAPE_MARGIN) inserted."""
        x0, x1 = min(pa[0], pb[0]) - 1.0, max(pa[0], pb[0]) + 1.0
        y0, y1 = min(pa[1], pb[1]) - 1.0, max(pa[1], pb[1]) + 1.0
        ts = []
        for ps in self.board.escape_courtyards(w / 2 + rules.ESCAPE_MARGIN).values():
            bb = ps.BBox()
            if TO_MM(bb.GetLeft()) > x1 or TO_MM(bb.GetRight()) < x0 or TO_MM(bb.GetTop()) > y1 \
                    or TO_MM(bb.GetBottom()) < y0:
                continue
            for i in range(ps.OutlineCount()):
                o = ps.Outline(i)
                poly = [(TO_MM(o.CPoint(j).x), TO_MM(o.CPoint(j).y)) for j in range(o.PointCount())]
                ts += geom.seg_poly_crossings(pa, pb, poly)
        out = [pa]
        L = geom.dist(pa, pb)
        for t in sorted(set(round(t, 9) for t in ts)):
            if t * L > 0.001 and (1 - t) * L > 0.001:
                out.append((round(pa[0] + (pb[0] - pa[0]) * t, 6), round(pa[1] + (pb[1] - pa[1]) * t, 6)))
        return out + [pb]

    def _arc(self, ni, a, m, b, w, layer):
        t = pcbnew.PCB_ARC(self.board.b)
        t.SetStart(V(*self.tf.pt(*a)))
        t.SetMid(V(*self.tf.pt(*m)))
        t.SetEnd(V(*self.tf.pt(*b)))
        t.SetWidth(FROM_MM(w))
        t.SetLayer(lid(layer))
        t.SetNet(ni)
        self.board.b.Add(t)
        self.items.append(('track', t))
        self.intent.append(('arc', t, str(ni.GetNetname())))
        return t

    def arc(self, net, start, mid, end, width=None, layer='F.Cu'):
        return self._arc(self._net(net), _xy(start), _xy(mid), _xy(end), self._width(net, width), layer)

    def neck(self, net, pts, width=0.2, layer='F.Cu'):
        """Pin-width track at a fine-pitch pin (local coordinates; points may be PadRef objects):
        the neck-down of a Power net (ruling L2: a 0.4 mm pitch land is 0.20 mm wide, a full
        Power track is >= 0.30 mm; the rule file's floor for Power is 0.20 mm) or the escape of a
        pin right beside an RF75 / USB90 pin (ruling L3: the track-to-track rules are waived only
        where the other track lies entirely inside the IC's escape zone, courtyard + 1.0 mm, ruling B1).  An ordinary track, visible to
        every rule.  Keep it short: "build stats" fails on more than 3 mm of Power track below
        0.30 mm at one pad.  Returns the list of tracks made."""
        if width < 0.10 - 1e-9:
            raise ValueError(f'{self.name}: neck of {net} is {width} mm wide; minimum copper width is 0.10 mm')
        pts = geom.dedupe([_xy(p) for p in pts])
        return self._necks(self._net(net), pts, width, layer)

    def _necks(self, ni, pts, width, layer):
        made = []
        for a, b in zip(pts, pts[1:]):
            made += self._seg(ni, a, b, width, layer)
        return made

    def _via(self, ni, x, y, size, drill):
        v = pcbnew.PCB_VIA(self.board.b)
        v.SetPosition(V(*self.tf.pt(x, y)))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetWidth(pcbnew.F_Cu, FROM_MM(size))
        v.SetDrill(FROM_MM(drill))
        v.SetNet(ni)
        self.board.b.Add(v)
        self.items.append(('via', v))
        self.intent.append(('via', v, str(ni.GetNetname())))
        return v

    def via(self, net, x, y=None, size=None, drill=None, power=False):
        """Through via.  Default 0.45 / 0.20 mm for every net; power=True: 0.60 / 0.30 mm;
        size=0.8: 0.80 / 0.40 mm (drill follows the size for 0.45 / 0.6 / 0.8)."""
        if y is None:
            x, y = _xy(x)
        if size is None:
            size, drill = rules.VIA_POWER if power else rules.VIA
        elif drill is None:
            drill = {0.45: 0.2, 0.6: 0.3, 0.8: 0.4}[round(size, 2)]
        return self._via(self._net(net), x, y, size, drill)

    def ep_vias(self, ref, net=None, positions=None):
        """Real GND vias (0.45 / 0.20) at the positions held in the footprint field EP_VIAS
        (ARCHITECTURE S3; text "x,y;x,y;..." in millimetres in the FOOTPRINT frame, i.e. before
        the footprint's own rotation).  ``positions``: explicit list [(x, y), ...] in the same
        frame for a footprint that has no such field (ruling S19).  The net of each via is the
        net of the copper pad under it unless ``net`` is given.  Returns the local positions."""
        bref = self.ref(ref)
        fp = self.board.fp(bref)
        if bref not in self.board.placed:
            raise ValueError(f'{self.name}: ep_vias({bref}) before the part is placed')
        if positions is None:
            if not fp.HasFieldByName('EP_VIAS'):
                raise KeyError(f'{bref}: footprint has no EP_VIAS field (pass positions=[...])')
            txt = str(fp.GetFieldByName('EP_VIAS').GetText())
            positions = [tuple(float(v) for v in item.split(',')) for item in txt.split(';') if item.strip()]
        pos = fp.GetPosition()
        ang = fp.GetOrientationDegrees()
        out = []
        for fx, fy in positions:
            dx, dy = geom.rot_vec(fx, fy, ang)
            bx, by = TO_MM(pos.x) + dx, TO_MM(pos.y) + dy
            if net is None:
                hit = [p for p in fp.Pads() if p.GetLayerSet().Contains(pcbnew.F_Cu) and
                       p.HitTest(V(bx, by))]
                if hit:
                    bnet = str(hit[0].GetNetname())
                elif any(str(p.GetNetname()) == 'GND' for p in fp.Pads()):
                    bnet = 'GND'                          # beside the lands (ruling S19): a GND via
                else:
                    raise ValueError(f'{bref}: EP_VIAS position ({fx},{fy}) is not on a copper pad and the '
                                     f'part has no GND pad: pass net=')
            else:
                bnet = self.net(net)
            v = pcbnew.PCB_VIA(self.board.b)
            v.SetPosition(V(bx, by))
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetWidth(pcbnew.F_Cu, FROM_MM(rules.VIA[0]))
            v.SetDrill(FROM_MM(rules.VIA[1]))
            v.SetNet(self.board.net(bnet))
            self.board.b.Add(v)
            self.items.append(('via', v))
            self.intent.append(('via', v, bnet))
            out.append(self.tf.inv(bx, by))
        return out

    # ------------------------------------------------------------------ differential pair
    def diffpair(self, net_p, net_n, pts, width=None, gap=None, layer='F.Cu', start=None, end=None,
                 p_side='left', neck_w=rules.USB_NECK_W, compensate=True, max_skew=0.25):
        """Edge-coupled pair from a centre-line polyline (mitred corners).

        pts         centre line, local coordinates
        width, gap  default: net class diff-pair width / gap (USB90: 0.28 / 0.20)
        start, end  optional (PadRef of net_p, PadRef of net_n): the pair is fanned into the
                    two pads with ``neck_w`` wide tracks; the centre line's first (last) point
                    must lie on the symmetry axis of the two pads, beyond their outer ends
        p_side      which side of the direction of travel net_p takes when no pads are given
        compensate  insert 45 degree bumps into the shorter track until the skew is below 0.05 mm
        Returns a report dict: lengths, skew, neck and uncoupled lengths (also kept in
        Block.reports)."""
        cls = rules.CLASS.get(self.netclass(net_p), rules.CLASS['Default'])
        w = float(width if width is not None else cls['diff_pair_width'])
        g = float(gap if gap is not None else cls['diff_pair_gap'])
        half = (w + g) / 2
        pts = geom.simplify([_xy(p) for p in pts])
        left = geom.offset_polyline(pts, +half)
        right = geom.offset_polyline(pts, -half)

        def nearer(pad, a, b):
            return geom.dist(pad.xy, a) <= geom.dist(pad.xy, b)
        if start is not None:
            p_left = nearer(start[0], left[0], right[0])
        elif end is not None:
            p_left = nearer(end[0], left[-1], right[-1])
        else:
            p_left = p_side == 'left'
        lines = {'p': left if p_left else right, 'n': right if p_left else left}
        sign = {'p': +1 if p_left else -1, 'n': -1 if p_left else +1}     # which side of the centre line
        necks = {'p': [[], []], 'n': [[], []]}
        entries = {'p': [[], []], 'n': [[], []]}             # full-width run into a pad (no neck needed)
        for which, pads in ((0, start), (1, end)):
            if pads is None:
                continue
            for key, pad in (('p', pads[0]), ('n', pads[1])):
                line = lines[key]
                tip = line[0] if which == 0 else line[-1]
                nxt = line[1] if which == 0 else line[-2]
                pts_, is_full = self._fan(pad, tip, nxt, neck_w, w)
                if is_full:
                    entries[key][which] = pts_
                else:
                    necks[key][which] = pts_
        # skew compensation on the full-width part
        full = {k: list(v) for k, v in lines.items()}

        def total(k):
            return geom.length(full[k]) + sum(geom.length(n) for n in necks[k] + entries[k] if n)
        bumps = 0
        if compensate:
            for _ in range(12):
                d = total('p') - total('n')
                if abs(d) < 0.05:
                    break
                k = 'n' if d > 0 else 'p'
                new = _add_bump(full[k], min(abs(d), 0.2), sign[k], used=bumps)
                if new is None:
                    break
                full[k] = new
                bumps += 1
        ni = {'p': net_p, 'n': net_n}
        for k in ('p', 'n'):
            self.track(ni[k], full[k], w, layer)
            for nk in necks[k]:
                if nk:
                    self.track(ni[k], nk, neck_w, layer)
            for en in entries[k]:
                if en:
                    self.track(ni[k], en, w, layer)
        lp, ln = total('p'), total('n')
        neck_len = max(sum(geom.length(n) for n in necks[k] if n) for k in ('p', 'n'))
        rep = {'kind': 'diffpair', 'block': self.name, 'net_p': self.net(net_p), 'net_n': self.net(net_n),
               'width': w, 'gap': g, 'length_p': round(lp, 4), 'length_n': round(ln, 4),
               'skew': round(abs(lp - ln), 4), 'centre_length': round(geom.length(pts), 4),
               'neck_length': round(neck_len, 4), 'bumps': bumps,
               'ok': abs(lp - ln) <= max_skew and neck_len <= 2.0}
        self.reports.append(rep)
        return rep

    def twist(self, net_p, net_n, start, direction, p_left, spread=0.55, extra_p=0.0, island=True,
              gnd_vias=True, width=None, gap=None):
        """The one P/N twist of a hub-to-hub link (ruling B3; octopcb/twist.py has the construction).
        ``start``: point on the pair centre line where the twist begins, ``direction``: travel direction
        (unit vector, LOCAL), ``p_left``: True if net_p is on the LEFT of travel before the twist (it
        ends on the right).  ``extra_p``: how much longer net_p is than net_n in the rest of the link
        (the twist's 45 degree bumps make the whole link equal).  Draws both lines on L1 / L4 with two
        through vias per line, four GND stitching vias (``gnd_vias``; ruling V4: one 0.60 - 1.00 mm from
        every signal via, four per island) and an L3 GND island (zone on In2.Cu,
        priority 12) under the whole twist (``island``).  Returns (end point on the centre line, report);
        the report (also in Block.reports) holds the line lengths inside the twist, the L4 lengths and
        the via counts.  Raises if an L4 piece would exceed rules.TWIST_L4_MAX (B3: 4 mm per line).
        Only HUBA / HUBB may change layer ("build stats" fails on any other controlled net with a via);
        place the twist within rules.TWIST_HUB_DIST (10 mm) of the leaf hub."""
        from . import twist as tw
        cls = rules.CLASS.get(self.netclass(net_p), rules.CLASS['Default'])
        w = float(width if width is not None else cls['diff_pair_width'])
        g_ = float(gap if gap is not None else cls['diff_pair_gap'])
        g = tw.geometry(_xy(start), direction, spread=spread, half_pitch=(w + g_) / 2,
                        extra_x=(extra_p if p_left else -extra_p))
        if max(g['l4_x'], g['l4_y']) > rules.TWIST_L4_MAX + 1e-9:
            raise ValueError(f'{self.name}: twist of {net_p} / {net_n}: L4 piece {max(g["l4_x"], g["l4_y"]):.2f} mm '
                             f'(ruling B3 allows {rules.TWIST_L4_MAX} mm): reduce the spread')
        nx, ny = (net_p, net_n) if p_left else (net_n, net_p)
        self.track(nx, g['x_l1_in'], w)
        self.track(nx, g['x_l4'], w, layer='B.Cu')
        self.track(nx, g['x_l1_out'], w)
        self.track(ny, g['y_l1_in'], w)
        self.track(ny, g['y_l4'], w, layer='B.Cu')
        self.track(ny, g['y_l1_out'], w)
        for v in g['vias_x']:
            self.via(nx, v)
        for v in g['vias_y']:
            self.via(ny, v)
        if gnd_vias:
            for v in g['gnd_vias']:
                self.via('GND', v)
        if island:
            self.zone('GND', 'In2.Cu', g['box'], priority=12, name=f'{self.name}:L3 GND under twist {self.net(net_p)}')
        lp, ln = (g['len_x'], g['len_y']) if p_left else (g['len_y'], g['len_x'])
        l4p, l4n = (g['l4_x'], g['l4_y']) if p_left else (g['l4_y'], g['l4_x'])
        rep = {'kind': 'twist', 'block': self.name, 'net_p': self.net(net_p), 'net_n': self.net(net_n),
               'at': [round(v, 3) for v in self.to_board(start)], 'end': [round(v, 3) for v in self.to_board(g['end'])],
               'length': round(g['length'], 4), 'len_p': round(lp, 4), 'len_n': round(ln, 4),
               'l4_p': round(l4p, 4), 'l4_n': round(l4n, 4), 'vias_p': 2, 'vias_n': 2, 'bumps': g['bumps'],
               'island': bool(island), 'ok': max(l4p, l4n) <= rules.TWIST_L4_MAX}
        self.reports.append(rep)
        return g['end'], rep

    def _fan(self, pad, tip, nxt, neck_w, full_w):
        """Connection from a pad to the start of a pair track.  tip = first point of the offset
        line, nxt = the next one (direction of travel).  Returns (points, is_full):

        * the offset line itself runs through the pad (pad pitch = pair pitch within the pad
          width, e.g. 0.5 mm pitch lands) and a full-width track keeps the class clearance to the
          neighbouring lands: the track simply continues into the pad at full width (is_full);
        * otherwise a neck: straight out of the pad along its axis at ``neck_w``, then one 45
          degree jog onto the track (0.4 mm pitch lands)."""
        ux, uy = pad.ux, pad.uy
        if (ux, uy) == (0.0, 0.0):
            raise ValueError(f'diffpair: {pad.ref}.{pad.num} has no escape direction')
        dx, dy = tip[0] - pad.x, tip[1] - pad.y
        along = dx * ux + dy * uy                        # distance of the tip beyond the pad centre
        lat = dx * uy - dy * ux                          # lateral offset (signed, left of escape)
        if along < pad.length / 2 + 0.12 + abs(lat):
            raise ValueError(f'diffpair: centre line starts {along:.3f} mm from {pad.ref}.{pad.num}; '
                             f'needs >= {pad.length / 2 + 0.12 + abs(lat):.3f} mm (pad end + 0.12 + jog)')
        short = min(pad.w, pad.h)
        if abs(lat) <= short / 2 - 0.02:
            inside = (round(tip[0] - ux * along, 6), round(tip[1] - uy * along, 6))   # on the offset line
            clr = rules.CLASS.get(self.board.netclass(pad.net), rules.CLASS['Default'])['clearance']
            ok = True
            for q in self.pads(pad.ref):
                if q.net == pad.net or q.layer != 'F.Cu' and q.layer != '*':
                    continue
                for t in range(0, 21):
                    x = inside[0] + (tip[0] - inside[0]) * t / 20
                    y = inside[1] + (tip[1] - inside[1]) * t / 20
                    ex = max(abs(x - q.x) - q.w / 2, 0.0)
                    ey = max(abs(y - q.y) - q.h / 2, 0.0)
                    if math.hypot(ex, ey) < full_w / 2 + clr + 0.005:
                        ok = False
                        break
                if not ok:
                    break
            if ok:
                return [inside, tip], True
        if abs(lat) < 1e-6:
            return [pad.xy, tip], False
        knee = (pad.x + ux * (along - abs(lat)), pad.y + uy * (along - abs(lat)))
        return [pad.xy, knee, tip], False

    # ------------------------------------------------------------------ via helpers
    def _space(self, box_local, margin=1.0, pitch=0.05):
        pts = self.tf.pts(geom.rect(box_local[0] - margin, box_local[1] - margin,
                                    box_local[2] + margin, box_local[3] + margin))
        bb = geom.bbox(pts)
        return shapes.Space(self.board, bb, pitch)

    def _via_item(self, net, size, drill):
        bnet = self.net(net)
        return shapes.Item('via', bnet, self.board.netclass(bnet), size / 2, drill)

    def _try_vias(self, net, cands, size, drill, what):
        """Place a via at every candidate (local coords) that violates nothing; returns
        (placed, skipped)."""
        if not cands:
            return [], []
        xs = [c[0] for c in cands]
        ys = [c[1] for c in cands]
        sp = self._space((min(xs), min(ys), max(xs), max(ys)))
        item = self._via_item(net, size, drill)
        bnet = self.net(net)
        placed, skipped = [], []
        region = self.region_board()
        for c in cands:
            bx, by = self.tf.pt(*c)
            if region is not None and not geom.point_in_poly(region, bx, by):
                skipped.append(c)
                continue
            if sp.via_ok(item, bx, by):
                self.via(net, c[0], c[1], size, drill)
                for s in shapes.via_shapes(bnet, item.cls, bx, by, size, drill):
                    sp.add(s)
                placed.append(c)
            else:
                skipped.append(c)
        self.reports.append({'kind': what, 'block': self.name, 'net': bnet, 'placed': len(placed),
                             'skipped': len(skipped)})
        return placed, skipped

    def fence(self, pts, pitch=2.5, offset=0.8, net='GND', sides='both', size=None, drill=None, start=None):
        """Via fence along a polyline: vias every ``pitch`` at ``offset`` from the centre line on
        'both' sides (or 'left' / 'right' of the direction of travel).  A via that would violate
        a clearance, a hole rule, a rule area or the block region is skipped (counted in the
        report).  Positions are snapped to the 0.05 mm grid."""
        size, drill = (size, drill) if size else rules.VIA
        pts = geom.simplify([_xy(p) for p in pts])
        cands = []
        for sgn in ((+1, -1) if sides == 'both' else ((+1,) if sides == 'left' else (-1,))):
            line = geom.offset_polyline(pts, sgn * offset)
            for x, y, _, _ in geom.walk(line, pitch, start=pitch / 2 if start is None else start):
                cands.append((round(x / 0.05) * 0.05, round(y / 0.05) * 0.05))
        return self._try_vias(net, cands, size, drill, 'fence')

    def stitch(self, polygon, pitch=2.5, net='GND', size=None, drill=None, margin=0.5, stagger=True):
        """Stitching vias on a grid inside a polygon (local coords); candidates that would
        violate anything are skipped."""
        size, drill = (size, drill) if size else rules.VIA
        poly = [_xy(p) for p in polygon]
        x0, y0, x1, y1 = geom.bbox(poly)
        cands = []
        row = 0
        y = y0 + margin
        while y <= y1 - margin + 1e-9:
            x = x0 + margin + (pitch / 2 if (stagger and row % 2) else 0.0)
            while x <= x1 - margin + 1e-9:
                if geom.point_in_poly(poly, x, y) and geom.poly_edge_dist(poly, x, y) >= margin - 1e-9:
                    cands.append((round(x / 0.05) * 0.05, round(y / 0.05) * 0.05))
                x += pitch
            y += pitch
            row += 1
        return self._try_vias(net, cands, size, drill, 'stitch')

    def ring(self, polygon, width=1.0, gaps=(), net='GND', mask=0.4, via_pitch=2.5, via_side='inner',
             layer='F.Cu', size=None, drill=None):
        """Stitched ground ring (ruling T9): a closed ``width`` wide copper band just inside the
        polygon (local coords, clockwise or not), interrupted at ``gaps`` = list of boxes
        (x0, y0, x1, y1): no ring copper, no mask opening and no ring via inside a box.

        mask      width of the solder-mask opening strip on the ring (0 = none); the strip runs
                  along the OUTER half of the band, the vias sit on the inner half, beside the
                  opening (spec 05 3.5: vias beside, not in, the solderable strip)
        via_pitch stitching pitch along the ring (0 = no vias)
        Returns the report dict."""
        size, drill = (size, drill) if size else rules.VIA
        poly = geom.simplify([_xy(p) for p in polygon])
        if geom.area(poly) < 0:
            poly = poly[::-1]                             # make it clockwise on screen (y down)
        closed = poly + [poly[0]]
        # centre line of the band: inset by width / 2 (polygon is clockwise on screen: inside = right)
        cl = _inset_closed(poly, width / 2)
        ni_name = net
        segs = []
        for a, b in zip(cl, cl[1:] + cl[:1]):
            parts = [(a, b)]
            for gx0, gy0, gx1, gy1 in gaps:
                box = (min(gx0, gx1), min(gy0, gy1), max(gx0, gx1), max(gy0, gy1))
                grown = (box[0] - width / 2, box[1] - width / 2, box[2] + width / 2, box[3] + width / 2)
                nxt = []
                for p, q in parts:
                    nxt += geom.clip_segment_outside_box(p, q, grown)
                parts = nxt
            segs += [(p, q) for p, q in parts if geom.dist(p, q) > 1e-6]
        for a, b in segs:
            self.track(ni_name, [a, b], width, layer)
        n_mask = 0
        if mask > 0:
            # opening strip on the outer part of the band, 0.05 mm inside the band edge
            ml = _inset_closed(poly, 0.05 + mask / 2)
            for a, b in zip(ml, ml[1:] + ml[:1]):
                parts = [(a, b)]
                for gx0, gy0, gx1, gy1 in gaps:
                    box = (min(gx0, gx1), min(gy0, gy1), max(gx0, gx1), max(gy0, gy1))
                    grown = (box[0] - mask / 2 - 0.1, box[1] - mask / 2 - 0.1,
                             box[2] + mask / 2 + 0.1, box[3] + mask / 2 + 0.1)
                    nxt = []
                    for p, q in parts:
                        nxt += geom.clip_segment_outside_box(p, q, grown)
                    parts = nxt
                for p, q in parts:
                    if geom.dist(p, q) > 1e-6:
                        self.graphic_line(p, q, mask, 'F.Mask' if lname(layer) == 'F.Cu' else 'B.Mask')
                        n_mask += 1
        placed, skipped = [], []
        if via_pitch > 0:
            # vias on the inner part of the band, beside the opening (inner edges aligned)
            vo = width - size / 2 if (mask > 0 and via_side == 'inner') else width / 2
            vl = _inset_closed(poly, vo)
            cands = []
            for a, b in zip(vl, vl[1:] + vl[:1]):
                L = geom.dist(a, b)
                n = max(1, int(round(L / via_pitch)))
                for i in range(n):
                    t = (i + 0.5) / n
                    x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                    if any(min(g[0], g[2]) - size / 2 - 0.2 <= x <= max(g[0], g[2]) + size / 2 + 0.2 and
                           min(g[1], g[3]) - size / 2 - 0.2 <= y <= max(g[1], g[3]) + size / 2 + 0.2 for g in gaps):
                        continue
                    cands.append((round(x / 0.05) * 0.05, round(y / 0.05) * 0.05))
            placed, skipped = self._try_vias(net, cands, size, drill, 'ring vias')
        rep = {'kind': 'ring', 'block': self.name, 'segments': len(segs), 'mask_segments': n_mask,
               'vias': len(placed), 'vias_skipped': len(skipped), 'gaps': len(gaps), 'closed': closed[0]}
        self.reports.append(rep)
        return rep

    # ------------------------------------------------------------------ zones and rule areas
    def zone(self, net, layers, polygon, priority=0, clearance=None, connect='solid', min_width=None,
             name=None, thermal_gap=None, thermal_spoke=None, islands='remove'):
        """Copper zone.  layers: one name or a list ('F.Cu', 'In1.Cu', 'L2' ...).  connect: 'solid'
        (every pad solid), 'thermal' (thermal reliefs on every pad), 'tht_thermal' (reliefs on
        through-hole pads only - the board default of spec 05 3.1), 'none'.  Higher priority is
        poured first.  islands: 'remove' | 'keep'."""
        z = pcbnew.ZONE(self.board.b)
        ls = pcbnew.LSET()
        for la in ([layers] if isinstance(layers, str) else layers):
            ls.AddLayer(lid(la))
        z.SetLayerSet(ls)
        z.SetNet(self._net(net))
        self._outline(z, polygon)
        z.SetAssignedPriority(int(priority))
        z.SetLocalClearance(FROM_MM(rules.ZONE_CLEARANCE if clearance is None else clearance))
        z.SetMinThickness(FROM_MM(rules.ZONE_MIN_WIDTH if min_width is None else min_width))
        z.SetPadConnection({'solid': pcbnew.ZONE_CONNECTION_FULL, 'thermal': pcbnew.ZONE_CONNECTION_THERMAL,
                            'tht_thermal': pcbnew.ZONE_CONNECTION_THT_THERMAL,
                            'none': pcbnew.ZONE_CONNECTION_NONE}[connect])
        z.SetThermalReliefGap(FROM_MM(rules.THERMAL_GAP if thermal_gap is None else thermal_gap))
        z.SetThermalReliefSpokeWidth(FROM_MM(rules.THERMAL_SPOKE if thermal_spoke is None else thermal_spoke))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS if islands == 'remove'
                               else pcbnew.ISLAND_REMOVAL_MODE_NEVER)
        z.SetFillMode(pcbnew.ZONE_FILL_MODE_POLYGONS)
        z.SetZoneName(name or f'{self.name}:{self.net(net)}')
        self.board.b.Add(z)
        self.items.append(('zone', z))
        return z

    def keepout(self, layers, polygon, tracks=True, vias=True, copper=True, pads=False, footprints=False,
                name=None):
        """Rule area: forbid tracks / vias / copper pour (/ pads / footprints) inside the polygon
        on the given layers.  The S1 layer-2 cut-out is  keepout('In1.Cu', poly, tracks=False,
        vias=False, copper=True);  an L3 plane split line is a narrow keepout on 'In2.Cu'."""
        z = pcbnew.ZONE(self.board.b)
        ls = pcbnew.LSET()
        for la in ([layers] if isinstance(layers, str) else layers):
            ls.AddLayer(lid(la))
        z.SetLayerSet(ls)
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(bool(tracks))
        z.SetDoNotAllowVias(bool(vias))
        z.SetDoNotAllowCopperPour(bool(copper))
        z.SetDoNotAllowPads(bool(pads))
        z.SetDoNotAllowFootprints(bool(footprints))
        self._outline(z, polygon)
        z.SetZoneName(name or f'{self.name}:keepout')
        self.board.b.Add(z)
        self.items.append(('keepout', z))
        return z

    def _outline(self, z, polygon):
        pts = [self.tf.pt(*_xy(p)) for p in polygon]
        o = z.Outline()
        o.NewOutline()
        for x, y in pts:
            o.Append(FROM_MM(x), FROM_MM(y))
        z.SetHatchStyle(pcbnew.ZONE_BORDER_DISPLAY_STYLE_DIAGONAL_EDGE)

    # ------------------------------------------------------------------ graphics and text
    def graphic_line(self, a, b, width, layer):
        s = pcbnew.PCB_SHAPE(self.board.b, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*self.tf.pt(*_xy(a))))
        s.SetEnd(V(*self.tf.pt(*_xy(b))))
        s.SetWidth(FROM_MM(width))
        s.SetLayer(lid(layer))
        self.board.b.Add(s)
        self.items.append(('graphic', s))
        return s

    def graphic_circle(self, centre, radius, layer, width=0.1):
        s = pcbnew.PCB_SHAPE(self.board.b, pcbnew.SHAPE_T_CIRCLE)
        c = self.tf.pt(*_xy(centre))
        s.SetCenter(V(*c))
        s.SetEnd(V(c[0] + radius, c[1]))
        s.SetWidth(FROM_MM(width))
        s.SetLayer(lid(layer))
        self.board.b.Add(s)
        self.items.append(('graphic', s))
        return s

    def graphic_poly(self, polygon, layer, width=0.0, fill=True):
        s = pcbnew.PCB_SHAPE(self.board.b, pcbnew.SHAPE_T_POLY)
        s.SetPolyPoints([V(*self.tf.pt(*_xy(p))) for p in polygon])
        s.SetWidth(FROM_MM(width))
        s.SetFilled(bool(fill))
        s.SetLayer(lid(layer))
        self.board.b.Add(s)
        self.items.append(('graphic', s))
        return s

    def text(self, txt, x, y, layer='F.SilkS', size=1.0, thickness=None, rot=0, justify='center'):
        """Text on silkscreen / fab / comment layers.  Silkscreen: size >= 1.0 mm and thickness
        >= 0.15 mm (rule "JLC silkscreen text").  rot is local (the block rotation is added;
        KiCad keeps silkscreen text readable)."""
        t = pcbnew.PCB_TEXT(self.board.b)
        t.SetText(txt)
        t.SetLayer(lid(layer))
        t.SetTextSize(pcbnew.VECTOR2I(FROM_MM(size), FROM_MM(size)))
        t.SetTextThickness(FROM_MM(thickness if thickness is not None else max(0.15, size * 0.15)))
        t.SetHorizJustify({'left': pcbnew.GR_TEXT_H_ALIGN_LEFT, 'center': pcbnew.GR_TEXT_H_ALIGN_CENTER,
                           'right': pcbnew.GR_TEXT_H_ALIGN_RIGHT}[justify])
        t.SetPosition(V(*self.tf.pt(x, y)))
        a = self.tf.angle(rot) % 180 if lname(layer).endswith('SilkS') else self.tf.angle(rot)
        t.SetTextAngleDegrees(a)
        self.board.b.Add(t)
        self.items.append(('text', t))
        return t

    # ------------------------------------------------------------------ router
    def router(self, **kw):
        from .router import Router
        return Router(self, **kw)

    # ------------------------------------------------------------------ net check
    def check_nets(self):
        """KiCad re-nets copper when the connectivity is built (on every save and fill): a track,
        via or neck that touches copper of another net and has no pad of its own net in its
        cluster silently TAKES THAT OTHER NET.  No DRC error follows - the short has been
        'repaired' by renaming.  This compares the net every item has now with the net the block
        asked for.  Call after Board.save() / BuildConnectivity; returns problem strings."""
        problems = []
        for kind, it, want in self.intent:
            try:
                got = str(it.GetNetname())
            except Exception:                              # item was removed from the board
                continue
            if got != want:
                if kind == 'via':
                    p = it.GetPosition()
                    where = f'({TO_MM(p.x):.3f}, {TO_MM(p.y):.3f})'
                else:
                    a, b = it.GetStart(), it.GetEnd()
                    where = f'({TO_MM(a.x):.3f}, {TO_MM(a.y):.3f}) - ({TO_MM(b.x):.3f}, {TO_MM(b.y):.3f})'
                problems.append(f'{self.name}: {kind} drawn on net "{want}" at {where} was re-netted to "{got}" by KiCad: '
                                f'it touches copper of "{got}" and no pad of "{want}"')
        return problems

    # ------------------------------------------------------------------ region check
    def check_region(self, port_radius=0.75, tol=0.002):
        """Copper (tracks, vias, necks, zones) and courtyards of everything this block created
        must lie inside its region; copper within ``port_radius`` of a port is excepted.
        Returns a list of problem strings (empty = pass)."""
        if not self.region:
            return [f'{self.name}: no region defined']
        reg = pcbnew.SHAPE_POLY_SET()
        reg.NewOutline()
        for x, y in self.region_board():
            reg.Append(FROM_MM(x), FROM_MM(y))
        for p in self.ports.values():
            bx, by = self.tf.pt(p['x'], p['y'])
            c = pcbnew.SHAPE_POLY_SET()
            c.NewOutline()
            for i in range(32):
                c.Append(FROM_MM(bx + port_radius * math.cos(i * math.pi / 16)),
                         FROM_MM(by + port_radius * math.sin(i * math.pi / 16)))
            reg.BooleanAdd(c)
        reg.Inflate(FROM_MM(tol), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, FROM_MM(0.001))
        problems = []

        def test(ps, what):
            d = pcbnew.SHAPE_POLY_SET(ps)
            d.BooleanSubtract(reg)
            a = d.Area() / 1e12
            if a > 1e-5:
                bb = d.BBox()
                problems.append(f'{self.name}: {what} leaves the region by {a:.4f} mm2 near '
                                f'({TO_MM(bb.GetCenter().x):.2f}, {TO_MM(bb.GetCenter().y):.2f})')
        for kind, it in self.items:
            if kind in ('track', 'via', 'neck'):
                ps = pcbnew.SHAPE_POLY_SET()
                layer = it.GetLayer() if kind != 'via' else pcbnew.F_Cu
                it.TransformShapeToPolygon(ps, layer, 0, FROM_MM(0.002), pcbnew.ERROR_INSIDE)
                net = str(it.GetNetname())
                test(ps, f'{kind} [{net}]')
            elif kind in ('zone', 'keepout'):
                test(it.Outline(), f'{kind} outline "{it.GetZoneName()}"')
        for r in self.refs:
            fp = self.board.fp(r)
            cy = fp.GetCourtyard(pcbnew.F_CrtYd)
            if cy.OutlineCount() == 0:
                cy = pcbnew.SHAPE_POLY_SET()
                bb = fp.GetBoundingBox(False)
                cy.NewOutline()
                for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()),
                             (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
                    cy.Append(x, y)
            test(cy, f'courtyard of {r}')
        return problems


# ---------------------------------------------------------------------- helpers
def _inset_closed(poly, d):
    """Inset a closed polygon (clockwise on screen, y down) by d, mitred corners."""
    n = len(poly)
    out = []
    for i in range(n):
        a, v, b = poly[i - 1], poly[i], poly[(i + 1) % n]
        la, lb = geom.dist(a, v), geom.dist(v, b)
        u0 = ((v[0] - a[0]) / la, (v[1] - a[1]) / la)
        u1 = ((b[0] - v[0]) / lb, (b[1] - v[1]) / lb)
        # inward normal for a clockwise-on-screen polygon (y down): right of travel = (-uy, ux)
        n0 = (-u0[1], u0[0])
        n1 = (-u1[1], u1[0])
        bx, by = n0[0] + n1[0], n0[1] + n1[1]
        k = 2 * d / (bx * bx + by * by)
        out.append((round(v[0] + bx * k, 6), round(v[1] + by * k, 6)))
    return out


def _add_bump(line, extra, side, used=0):
    """Lengthen a polyline by ``extra`` with one 45 degree triangular bump on its longest
    straight segment, bulging to ``side`` (+1 = left of travel on screen, -1 = right).  Returns the
    new polyline or None if no segment is long enough."""
    b = extra / (math.sqrt(2) - 1)                         # base of the bump
    best, bi = 0.0, -1
    for i, (p, q) in enumerate(zip(line, line[1:])):
        L = geom.dist(p, q)
        if L > best:
            best, bi = L, i
    if best < b + 3.0:
        return None
    p, q = line[bi], line[bi + 1]
    ux, uy = (q[0] - p[0]) / best, (q[1] - p[1]) / best
    nx, ny = uy * side, -ux * side                         # left of travel on screen = (uy, -ux)
    s0 = 1.2 + used * 1.5                                  # keep bumps apart and away from the bend
    if s0 + b + 1.2 > best:
        s0 = (best - b) / 2
    a0 = (p[0] + ux * s0, p[1] + uy * s0)
    a1 = (a0[0] + ux * b / 2 + nx * b / 2, a0[1] + uy * b / 2 + ny * b / 2)
    a2 = (a0[0] + ux * b, a0[1] + uy * b)
    return line[:bi + 1] + [a0, a1, a2] + line[bi + 1:]


def cell_net_map(k):
    """Net map of tuner cell k (ARCHITECTURE 7.2): written for cell 1."""
    def f(n):
        if k == 1:
            return n
        m = re.fullmatch(r'(.*)_T1', n)
        if m:
            return f'{m.group(1)}_T{k}'
        m = re.fullmatch(r'USB_T1_([PN])', n)
        if m:
            return f'USB_T{k}_{m.group(1)}'
        if n == 'RF_T1':
            return f'RF_T{k}'
        if n == 'PWR_EN_1':
            return f'PWR_EN_{k}'
        return n
    return f


def cell_ref_map(k):
    """Reference map of tuner cell k: n -> n + 100 * (k - 1) for the cell-1 references 1100..1199."""
    def f(r):
        m = re.fullmatch(r'([A-Za-z]+)(\d+)', r)
        if not m:
            return r
        num = int(m.group(2))
        if 1100 <= num <= 1199:
            return f'{m.group(1)}{num + 100 * (k - 1)}'
        return r
    return f
