"""Checks of the rulings on the phase-3c layout reviews (docs/ARCHITECTURE.md section 12) that no KiCad
rule expresses: V1 (parts keep 3.0 mm from the long edges), V2 (USB90 pairs keep 1.0 mm from the edge
of the L2 plane), V3 (no via in or at an SMD land: 0.10 mm of solder mask between a via's copper and
the land's mask opening), V4 (return path of the hub-to-hub twists) and V11 (silkscreen strokes
>= 0.15 mm).  stats.collect() runs them; every problem they return fails "build stats" and names the
item (reference, net, position).

Geometry with shapely (V2, V4: plane edges, islands, rings) and with pcbnew's own polygons (V1, V3:
the copper and mask shapes exactly as KiCad builds them).  All numbers come from rules.py."""
import math
import re
from collections import defaultdict

import pcbnew

from . import floorplan, geom, rules

TO_MM = pcbnew.ToMM
ERR = 1000                                           # nm: polygon approximation of round shapes (0.001 mm)
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)


def _xy(p):
    return (TO_MM(p.x), TO_MM(p.y))


def _fmt(p):
    return f'({p[0]:.2f}, {p[1]:.2f})'


def _shapely(ps):
    """SHAPE_POLY_SET (nm) -> shapely (Multi)Polygon in mm, holes kept."""
    from shapely.geometry import MultiPolygon, Polygon
    q = pcbnew.SHAPE_POLY_SET(ps)
    q.Unfracture()
    polys = []

    def ring(c):
        return [(c.CPoint(j).x / 1e6, c.CPoint(j).y / 1e6) for j in range(c.PointCount())]
    for i in range(q.OutlineCount()):
        ext = ring(q.Outline(i))
        if len(ext) < 3:
            continue
        holes = [ring(q.Hole(i, h)) for h in range(q.HoleCount(i))]
        p = Polygon(ext, [h for h in holes if len(h) >= 3])
        if not p.is_valid:
            p = p.buffer(0)
        polys.append(p)
    if not polys:
        return MultiPolygon()
    from shapely.ops import unary_union
    return unary_union(polys)


def _parts(g):
    """Polygons of a (Multi)Polygon / GeometryCollection."""
    if g.is_empty:
        return []
    if g.geom_type == 'Polygon':
        return [g]
    return [p for p in getattr(g, 'geoms', []) if p.geom_type == 'Polygon']


def gnd_fill(board, layer):
    """(shapely geometry of the filled GND zones on ``layer``, True if every such zone is filled)."""
    ps = pcbnew.SHAPE_POLY_SET()
    filled = True
    for z in board.b.Zones():
        if z.GetIsRuleArea() or str(z.GetNetname()) != 'GND' or not z.IsOnLayer(layer):
            continue
        if z.IsFilled():
            ps.Append(z.GetFilledPolysList(layer))
        else:
            filled = False
    return _shapely(ps), filled


def _on_board(fp, box):
    x, y = _xy(fp.GetPosition())
    return box is not None and box[0] <= x <= box[2] and box[1] <= y <= box[3]


# ---------------------------------------------------------------------- V1
def edge_keepout(board):
    """Ruling V1: every part's lands and body keep rules.EDGE_KEEP (3.0 mm) from the long edges y = 0 and
    y = floorplan.BOARD_H (105 mm), in BOARD coordinates on every board the toolkit builds (the demo and
    the standalone boards are windows of the real floorplan).  Lands = the copper of every pad (all
    layers); body = the COURTYARD (F.CrtYd / B.CrtYd) as a proxy that contains the body: stricter than
    the body by the courtyard margin (0.15-0.25 mm in the libraries), never weaker.  A footprint without
    a courtyard is measured by its lands only and listed.  Parts whose anchor lies outside the board
    outline (parked, not placed) are skipped; mounting holes (library name MountingHole*: mechanical
    holes placed by the floorplan decree, section 7, not assembled) are listed as exempt.
    Returns {rows, checked, exempt, no_courtyard, min, problems}."""
    box = board.edge_bbox()
    out = {'rows': [], 'checked': 0, 'exempt': [], 'no_courtyard': [], 'problems': [], 'min': None}
    if box is None:
        return out
    y0, y1 = 0.0, floorplan.BOARD_H
    keep = rules.EDGE_KEEP
    best = None
    for fp in sorted(board.b.GetFootprints(), key=lambda f: _nat(f.GetReference())):
        if not _on_board(fp, box):
            continue
        ref = fp.GetReference()
        if str(fp.GetFPID().GetLibItemName()).startswith('MountingHole'):
            out['exempt'].append(ref)                  # mechanical holes of the decree (section 7), not parts
            continue
        out['checked'] += 1
        lands, cyd = [], []                            # (top, bottom) in mm
        for pad in fp.Pads():
            if not any(pad.IsOnLayer(la) for la in (pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu)):
                continue
            bb = pad.GetBoundingBox()
            lands.append((TO_MM(bb.GetTop()), TO_MM(bb.GetBottom())))
        fp.BuildCourtyardCaches()
        for la in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            c = fp.GetCourtyard(la)
            if c.OutlineCount():
                bb = c.BBox()
                cyd.append((TO_MM(bb.GetTop()), TO_MM(bb.GetBottom())))
        if not cyd:
            out['no_courtyard'].append(ref)
        if not lands and not cyd:
            continue
        x, y = _xy(fp.GetPosition())
        for k, edge in ((0, y0), (1, y1)):
            def dist(spans):
                if not spans:
                    return None
                return (min(s[0] for s in spans) - y0) if k == 0 else (y1 - max(s[1] for s in spans))
            dl, dc = dist(lands), dist(cyd)
            d, what = min((v, w) for v, w in ((dl, 'land'), (dc, 'courtyard')) if v is not None)
            if best is None or d < best[0]:
                best = (d, ref, f'y = {edge:g}', what)
            if d < keep - 1e-6:
                out['rows'].append({'ref': ref, 'edge': f'y = {edge:g}', 'dist': round(d, 3), 'by': what,
                                    'lands': round(dl, 3) if dl is not None else None, 'at': [round(x, 3), round(y, 3)]})
                out['problems'].append(
                    f'V1: {ref} at {_fmt((x, y))}: {what} {d:.2f} mm from the long edge y = {edge:g}'
                    + (f' (lands {dl:.2f} mm)' if dl is not None and what != 'land' else '')
                    + f' (ARCHITECTURE V1: lands and body >= {keep} mm; body = courtyard)')
    if best:
        out['min'] = {'dist': round(best[0], 3), 'ref': best[1], 'edge': best[2], 'by': best[3]}
    return out


def _nat(ref):
    m = re.match(r'([A-Za-z#]+)(\d+)', ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


# ---------------------------------------------------------------------- V2
def pair_key(net):
    """Pair name of a USB90 net: the name without its trailing P / N (USB_T1_P -> USB_T1)."""
    m = re.fullmatch(r'(.*?)_?(P|N|DP|DM)', net)
    return m.group(1) if m else net


def plane_edges(board):
    """The L2 (In1.Cu) GND plane as filled, with its anti-pads closed: within rules.ANTIPAD_GROW of a via
    or a plated hole, the fill is closed morphologically (grown and shrunk by 1.0 mm), so the anti-pad
    of a via is a perforation, not an edge - also where it merges with the outline of the fill (V2 is
    about the plane's edge: the board edge, cut-outs, splits; a pair crossing near an anti-pad is the
    business of the no-via corridor and of the DRC).  A straight or convex edge is not moved by the
    closing; holes away from vias stay holes.  Returns (plane polygon(s), list of boundary rings as
    shapely LineStrings, filled?, number of fill holes closed)."""
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union
    l2, filled = gnd_fill(board, pcbnew.In1_Cu)
    discs = []
    for t in board.b.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            discs.append(Point(_xy(t.GetPosition())).buffer(TO_MM(t.GetWidth(pcbnew.F_Cu)) / 2 + rules.ANTIPAD_GROW, 16))
    for fp in board.b.GetFootprints():
        for pad in fp.Pads():
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                s = pad.GetSize(pcbnew.F_Cu)
                r = max(TO_MM(s.x), TO_MM(s.y)) / 2
                discs.append(Point(_xy(pad.GetPosition())).buffer(r + rules.ANTIPAD_GROW, 16))
    holes0 = sum(len(p.interiors) for p in _parts(l2))
    if discs and not l2.is_empty:
        anti = unary_union(discs)
        closed = l2.buffer(1.0, 8).buffer(-1.0, 8)
        plane = unary_union([l2, closed.intersection(anti)])
    else:
        plane = l2
    polys = _parts(plane)
    rings = []
    for p in polys:
        rings.append(LineString(p.exterior.coords))
        rings += [LineString(h.coords) for h in p.interiors]
    return plane, rings, filled, holes0 - sum(len(p.interiors) for p in polys)


def pair_plane_edges(board):
    """Ruling V2: the outer line of every USB90 pair keeps rules.PAIR_PLANE_EDGE (1.0 mm) from the edge of
    its L2 GND reference plane.  Measured on the FILLED board: every F.Cu track / arc of a USB90 net,
    edge of the copper to the nearest edge of the L2 GND fill with its anti-pads closed (plane_edges);
    a track whose centre line leaves the plane counts as negative distance.  The pair's minimum over
    both lines is the outer line's distance.  L4 pieces of the hub-to-hub twists are referenced to L3
    (ruling B3 / V4) and are not measured.  Returns {pairs: one row per pair, problems, filled,
    antipads_closed}."""
    import numpy as np
    import shapely
    from shapely.geometry import LineString
    from shapely.ops import nearest_points
    out = {'pairs': [], 'problems': [], 'filled': True, 'antipads_closed': 0}
    lines = []                                        # (net, half width, LineString)
    for t in board.b.GetTracks():
        if t.GetClass() == 'PCB_VIA' or t.GetLayer() != pcbnew.F_Cu:
            continue
        n = str(t.GetNetname())
        if not n or board.netclass(n) != 'USB90':
            continue
        if t.GetClass() == 'PCB_ARC':
            from .shapes import arc_points
            pts = arc_points(_xy(t.GetStart()), _xy(t.GetMid()), _xy(t.GetEnd()))
        else:
            pts = [_xy(t.GetStart()), _xy(t.GetEnd())]
        if geom.length(pts) < 1e-6:
            continue
        lines.append((n, TO_MM(t.GetWidth()) / 2, LineString(pts)))
    if not lines:
        return out
    plane, rings, filled, closed = plane_edges(board)
    out['filled'], out['antipads_closed'] = filled, closed
    if not filled:
        out['problems'].append('V2: the L2 GND zone is not filled: run "build fill" before "build stats"')
        return out
    segs = []
    for r in rings:
        c = list(r.coords)
        segs += [LineString([a, b]) for a, b in zip(c, c[1:]) if a != b]
    if not segs:
        out['problems'].append('V2: no L2 GND plane on the board')
        return out
    tree = shapely.STRtree(segs)
    geoms = [ln for _, _, ln in lines]
    idx, dist = tree.query_nearest(geoms, return_distance=True, all_matches=False)
    near = dict(zip(idx[0].tolist(), zip(idx[1].tolist(), dist.tolist())))
    shapely.prepare(plane)
    inside = shapely.covers(plane, np.array(geoms, dtype=object))
    pairs = {}
    for i, (n, hw, ln) in enumerate(lines):
        j, d = near[i]
        if inside[i]:
            v = d - hw
            at = nearest_points(ln, segs[j])[0]
        else:
            off = ln.difference(plane)
            pts = [c for g in getattr(off, 'geoms', [off]) for c in g.coords] or list(ln.coords)
            v = -hw - max(plane.distance(shapely.Point(c)) for c in pts)
            at = shapely.Point(pts[0])
        k = pair_key(n)
        short = 0.0                                   # length of this line closer than the limit
        if v < rules.PAIR_PLANE_EDGE - 1e-6:
            L = ln.length
            m = max(1, int(math.ceil(L / 0.05)))
            pts = [ln.interpolate(L * (q + 0.5) / m) for q in range(m)]
            ins = shapely.covers(plane, np.array(pts, dtype=object))
            _, dd = tree.query_nearest(pts, return_distance=True, all_matches=False)
            short = sum(L / m for q in range(m) if (not ins[q]) or dd[q] - hw < rules.PAIR_PLANE_EDGE - 1e-6)
        r = pairs.get(k)
        if r is None or v < r['dist']:
            pairs[k] = {'pair': k, 'dist': round(v, 3), 'net': n, 'at': [round(at.x, 3), round(at.y, 3)],
                        'short': (r or {}).get('short', 0.0)}
        pairs[k]['short'] = pairs[k].get('short', 0.0) + short
    for k in sorted(pairs):
        r = pairs[k]
        r['short'] = round(r['short'], 2)
        out['pairs'].append(r)
        if r['dist'] < rules.PAIR_PLANE_EDGE - 1e-6:
            out['problems'].append(
                f"V2: pair {k}: {r['net']} {r['dist']:.2f} mm from the edge of the L2 GND plane at {_fmt(r['at'])}, "
                f"{r['short']:.1f} mm of the pair's track closer than {rules.PAIR_PLANE_EDGE} mm "
                f"(ARCHITECTURE V2: the outer line keeps >= {rules.PAIR_PLANE_EDGE} mm)")
    return out


# ---------------------------------------------------------------------- V3
def ep_via_positions(board):
    """Board positions (mm) of the EP_VIAS field of every footprint (ctx.Block.ep_vias places a via at
    each, rotated with the footprint)."""
    out = []
    for fp in board.b.GetFootprints():
        if not fp.HasFieldByName('EP_VIAS'):
            continue
        txt = str(fp.GetFieldByName('EP_VIAS').GetText())
        x0, y0 = _xy(fp.GetPosition())
        ang = fp.GetOrientationDegrees()
        for item in txt.split(';'):
            if item.strip():
                fx, fy = (float(v) for v in item.split(','))
                dx, dy = geom.rot_vec(fx, fy, ang)
                out.append((x0 + dx, y0 + dy, fp.GetReference()))
    return out


def via_mask_webs(board):
    """Ruling V3: no via in or at a pad.  Every via except those at the EP_VIAS positions of a footprint
    (the vias of exposed pads, ruling S3 / S19; within 0.005 mm) keeps a solder-mask web of
    rules.VIA_MASK_WEB (0.10 mm) between its copper (tented: covered by mask) and the mask opening of
    every SMD land on the same side: web = distance from the via's copper to the opening, the opening
    being the pad's shape grown by its solder-mask expansion as KiCad computes it (0.025 mm on this
    board) - pads with a mask aperture only (exposed-pad windows) count too.  Through vias are checked
    against F.Cu / F.Mask and B.Cu / B.Mask lands.  Returns {checked, exempt, min, rows, problems}."""
    sides = ((pcbnew.F_Cu, pcbnew.F_Mask), (pcbnew.B_Cu, pcbnew.B_Mask))
    grid = defaultdict(list)                          # (side, ix, iy) -> [(uid, name, net, polyset, bbox)]
    G = 1.0
    uid = 0
    for fp in board.b.GetFootprints():
        for pad in fp.Pads():
            if pad.GetAttribute() not in (pcbnew.PAD_ATTRIB_SMD, pcbnew.PAD_ATTRIB_CONN):
                continue
            for k, (cu, mk) in enumerate(sides):
                if not pad.IsOnLayer(mk):
                    continue
                exp = pad.GetSolderMaskExpansion(mk)
                ps = pcbnew.SHAPE_POLY_SET()
                pad.TransformShapeToPolygon(ps, cu if pad.IsOnLayer(cu) else mk, exp, ERR, pcbnew.ERROR_OUTSIDE)
                if ps.IsEmpty():
                    continue
                bb = ps.BBox()
                x0, y0, x1, y1 = TO_MM(bb.GetLeft()), TO_MM(bb.GetTop()), TO_MM(bb.GetRight()), TO_MM(bb.GetBottom())
                uid += 1
                entry = (uid, f'{fp.GetReference()}.{pad.GetNumber()}' if pad.GetNumber() else
                         f'{fp.GetReference()} (unnumbered mask aperture)', str(pad.GetNetname()), ps,
                         (x0, y0, x1, y1))
                for ix in range(int(math.floor(x0 / G)), int(math.floor(x1 / G)) + 1):
                    for iy in range(int(math.floor(y0 / G)), int(math.floor(y1 / G)) + 1):
                        grid[(k, ix, iy)].append(entry)
    ep = ep_via_positions(board)
    ep_grid = defaultdict(list)
    for x, y, ref in ep:
        ep_grid[(round(x, 1), round(y, 1))].append((x, y, ref))

    def is_ep(x, y):
        for kx in (round(x, 1) - 0.1, round(x, 1), round(x, 1) + 0.1):
            for ky in (round(y, 1) - 0.1, round(y, 1), round(y, 1) + 0.1):
                for ex, ey, ref in ep_grid.get((round(kx, 1), round(ky, 1)), []):
                    if abs(ex - x) < 0.005 and abs(ey - y) < 0.005:
                        return ref
        return None
    out = {'checked': 0, 'exempt': 0, 'min': None, 'rows': [], 'problems': []}
    web = rules.VIA_MASK_WEB
    best = None
    vias = sorted((t for t in board.b.GetTracks() if t.GetClass() == 'PCB_VIA'),
                  key=lambda v: (v.GetPosition().x, v.GetPosition().y))
    for v in vias:
        x, y = _xy(v.GetPosition())
        if is_ep(x, y):
            out['exempt'] += 1
            continue
        out['checked'] += 1
        worst = None
        for k, (cu, mk) in enumerate(sides):
            if not v.IsOnLayer(cu):
                continue
            r = TO_MM(v.GetWidth(cu)) / 2
            lim = r + web + 0.01
            seen = set()
            for ix in range(int(math.floor((x - lim) / G)), int(math.floor((x + lim) / G)) + 1):
                for iy in range(int(math.floor((y - lim) / G)), int(math.floor((y + lim) / G)) + 1):
                    for uid_, name, net, ps, bb in grid.get((k, ix, iy), []):
                        if uid_ in seen or bb[0] > x + lim or bb[2] < x - lim or bb[1] > y + lim or bb[3] < y - lim:
                            continue
                        seen.add(uid_)
                        d = math.sqrt(ps.SquaredDistance(v.GetPosition())) / 1e6 - r
                        if worst is None or d < worst[0]:
                            worst = (d, name, net, 'F' if k == 0 else 'B')
        if worst is None:
            continue
        if best is None or worst[0] < best[0]:
            best = (worst[0], str(v.GetNetname()), (x, y), worst[1])
        if worst[0] < web - 1e-4:
            d, name, net, side = worst
            out['rows'].append({'via': str(v.GetNetname()), 'at': [round(x, 3), round(y, 3)], 'pad': name,
                                'pad_net': net, 'web': round(d, 3), 'side': side})
            what = (f'{d:.3f} mm of mask to the opening of {name}' if d > 0 else
                    f'copper inside the mask opening of {name}')
            out['problems'].append(
                f"V3: via [{v.GetNetname()}] at {_fmt((x, y))}: {what} (ARCHITECTURE V3: >= {web} mm; only the "
                f"EP_VIAS of exposed pads are exempt)")
    if best:
        out['min'] = {'web': round(best[0], 3), 'via': best[1], 'at': [round(best[2][0], 3), round(best[2][1], 3)],
                      'pad': best[3]}
    return out


# ---------------------------------------------------------------------- V4
def twist_returns(board):
    """Ruling V4, the return path of the hub-to-hub twists (completes B3), per link of rules.TWIST_LINKS
    that has vias:
      * every signal via of the link has a GND via whose centre lies rules.TWIST_GND_VIA_MIN ..
        TWIST_GND_VIA_MAX (0.60 .. 1.00 mm) from it AND inside the L3 GND fill (it lands on the island);
      * every L3 GND fill piece under the link's L4 pieces (the island) holds >= rules.TWIST_ISLAND_VIAS
        (4) GND via centres;
      * the L4 GND fill surrounds the link's L4 copper: every point of the ring at rules.TWIST_L4_RING
        (0.50 mm = the pour gap of ruling L3 + 0.10 mm) around the L4 pieces and the link's vias,
        sampled every 0.05 mm, lies in the L4 GND fill, and all of them in ONE piece of it (no other net
        encircles the twist on L4).
    Needs filled zones.  Returns {rows, problems}."""
    import shapely
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union
    out = {'rows': [], 'problems': []}
    tracks = defaultdict(list)
    vias = defaultdict(list)
    for t in board.b.GetTracks():
        n = str(t.GetNetname())
        if t.GetClass() == 'PCB_VIA':
            vias[n].append(t)
        elif t.GetLayer() == pcbnew.B_Cu:
            tracks[n].append(t)
    links = [(k, hub) for k, hub in sorted(rules.TWIST_LINKS.items()) if vias[k[0]] or vias[k[1]]]
    if not links:
        return out
    l3, f3 = gnd_fill(board, pcbnew.In2_Cu)
    l4, f4 = gnd_fill(board, pcbnew.B_Cu)
    if not (f3 and f4):
        out['problems'].append('V4: GND zones on In2.Cu / B.Cu not filled: run "build fill" before "build stats"')
        return out
    shapely.prepare(l3)
    gnd = [(_xy(v.GetPosition()), TO_MM(v.GetWidth(pcbnew.F_Cu)) / 2) for v in vias['GND']]
    l3_parts = _parts(l3)
    l4_parts = _parts(l4)
    lo, hi = rules.TWIST_GND_VIA_MIN, rules.TWIST_GND_VIA_MAX
    for (np_, nn), hub in links:
        name = f'{np_} / {nn}'
        sig = [(n, v) for n in (np_, nn) for v in vias[n]]
        for n, v in sorted(sig, key=lambda s: (s[0], s[1].GetPosition().x, s[1].GetPosition().y)):
            c = _xy(v.GetPosition())
            ds = sorted((geom.dist(c, g), g) for g, _ in gnd)
            ok = [(d, g) for d, g in ds if lo - 1e-6 <= d <= hi + 1e-6]
            on = [(d, g) for d, g in ok if l3.covers(Point(g))]
            row = {'link': name, 'net': n, 'via': [round(c[0], 3), round(c[1], 3)],
                   'gnd_via': round(on[0][0], 3) if on else None,
                   'nearest_gnd': round(ds[0][0], 3) if ds else None}
            out['rows'].append(row)
            if not on:
                why = ('no GND via' if not ok else 'the GND via(s) do not land on L3 GND')
                out['problems'].append(
                    f"V4: {n} via at {_fmt(c)}: {why} with its centre {lo:.2f} - {hi:.2f} mm away "
                    f"(nearest GND via {ds[0][0]:.2f} mm)" if ds else f"V4: {n} via at {_fmt(c)}: no GND via on the board")
        l4_geo = []
        for n in (np_, nn):
            for t in tracks[n]:
                if t.GetClass() == 'PCB_ARC':
                    from .shapes import arc_points
                    pts = arc_points(_xy(t.GetStart()), _xy(t.GetMid()), _xy(t.GetEnd()))
                else:
                    pts = [_xy(t.GetStart()), _xy(t.GetEnd())]
                l4_geo.append(LineString(pts).buffer(TO_MM(t.GetWidth()) / 2, 16))
        if not l4_geo:
            continue
        pieces = unary_union(l4_geo)
        # island(s): the L3 GND fill pieces under the L4 copper
        islands = [p for p in l3_parts if p.intersects(pieces)]
        if not islands:
            out['problems'].append(f'V4: {name}: no L3 GND under the L4 pieces of the twist')
        for isl in islands:
            n_in = sum(1 for g, _ in gnd if isl.covers(Point(g)))
            cx, cy = isl.representative_point().coords[0]
            b = isl.bounds
            out['rows'].append({'link': name, 'island': [round(b[0], 2), round(b[1], 2), round(b[2], 2), round(b[3], 2)],
                                'gnd_vias': n_in})
            if n_in < rules.TWIST_ISLAND_VIAS:
                out['problems'].append(
                    f'V4: {name}: the L3 GND island at ({b[0]:.2f}..{b[2]:.2f}, {b[1]:.2f}..{b[3]:.2f}) holds {n_in} '
                    f'GND via(s) (ARCHITECTURE V4: >= {rules.TWIST_ISLAND_VIAS})')
        # L4 ring
        own = [pieces] + [Point(_xy(v.GetPosition())).buffer(TO_MM(v.GetWidth(pcbnew.B_Cu)) / 2, 16) for _, v in sig]
        zone = unary_union(own).buffer(rules.TWIST_L4_RING, 16)
        miss, comps, first = 0, set(), None
        total = 0
        for poly in _parts(zone):
            ring = poly.exterior
            L = ring.length
            k = max(8, int(math.ceil(L / 0.05)))
            for i in range(k):
                p = ring.interpolate(L * i / k)
                total += 1
                hit = [j for j, q in enumerate(l4_parts) if q.covers(p)]
                if not hit:
                    miss += 1
                    if first is None:
                        first = (p.x, p.y)
                else:
                    comps.add(hit[0])
        others = set()                                # L4 copper of other nets around the gap in the fill
        if miss:
            void = zone.buffer(3.0, 8).difference(l4)
            hole = [q for q in _parts(void) if q.buffer(0.01).covers(Point(first))]
            hole = hole[0].buffer(0.05, 8) if hole else zone
            for t in board.b.GetTracks():
                n = str(t.GetNetname())
                if n in (np_, nn, 'GND') or not t.IsOnLayer(pcbnew.B_Cu):
                    continue
                if t.GetClass() == 'PCB_VIA':
                    g = Point(_xy(t.GetPosition())).buffer(TO_MM(t.GetWidth(pcbnew.B_Cu)) / 2, 8)
                elif t.GetClass() == 'PCB_ARC':
                    from .shapes import arc_points
                    g = LineString(arc_points(_xy(t.GetStart()), _xy(t.GetMid()), _xy(t.GetEnd()))).buffer(
                        TO_MM(t.GetWidth()) / 2, 8)
                else:
                    g = LineString([_xy(t.GetStart()), _xy(t.GetEnd())]).buffer(TO_MM(t.GetWidth()) / 2, 8)
                if g.intersects(hole):
                    others.add(n)
            for fp in board.b.GetFootprints():
                for pad in fp.Pads():
                    n = str(pad.GetNetname())
                    if n not in (np_, nn, 'GND') and pad.IsOnLayer(pcbnew.B_Cu) and \
                            hole.distance(Point(_xy(pad.GetPosition()))) < 0.5:
                        others.add(f'{n or "(no net)"} ({fp.GetReference()}.{pad.GetNumber()})')
        out['rows'].append({'link': name, 'l4_ring_points': total, 'outside_l4_gnd': miss, 'l4_gnd_pieces': len(comps),
                            'other_l4_nets': sorted(others)})
        if miss:
            out['problems'].append(
                f'V4: {name}: {miss} of {total} points {rules.TWIST_L4_RING} mm around the L4 pieces are not in the L4 '
                f'GND fill (first at {_fmt(first)})'
                + (f'; L4 copper of {", ".join(sorted(others))} borders the gap' if others else '')
                + ': the L4 GND pour must surround the twist (ARCHITECTURE V4)')
        if len(comps) > 1:
            out['problems'].append(f'V4: {name}: the L4 GND around the twist is {len(comps)} separate pieces (another '
                                   f'net encircles the twist on L4, ARCHITECTURE V4)')
    return out


# ---------------------------------------------------------------------- V11
def silk_strokes(board):
    """Ruling V11: every stroke on F.SilkS / B.SilkS is >= rules.SILK_MIN_W (0.15 mm): lines, arcs,
    circles, rectangles and polygon outlines of footprints and of the board (a FILLED shape without a
    stroke is a printed area, not a stroke, and is not counted), and the stroke of every VISIBLE silk
    text.  The toolkit widens the footprint strokes when it loads a footprint (pcb.widen_silk).
    Returns {strokes, texts, widths: {width: count}, rows, problems}."""
    wmin = rules.SILK_MIN_W
    out = {'strokes': 0, 'texts': 0, 'widths': {}, 'rows': [], 'problems': []}
    widths = defaultdict(int)
    bad = defaultdict(list)                               # owner -> [width]

    def shape(g, owner):
        if g.GetLayer() not in SILK:
            return
        w = TO_MM(g.GetWidth())
        if w <= 0 and g.IsFilled():
            return
        out['strokes'] += 1
        widths[round(w, 4)] += 1
        if w < wmin - 1e-6:
            bad[owner].append(('stroke', w, _xy(g.GetStart())))

    def text(t, owner):
        if t.GetLayer() not in SILK or not t.IsVisible():
            return
        w = TO_MM(t.GetTextThickness())
        out['texts'] += 1
        if w < wmin - 1e-6:
            bad[owner].append(('text', w, _xy(t.GetPosition())))
    for fp in board.b.GetFootprints():
        ref = fp.GetReference()
        for g in fp.GraphicalItems():
            if g.GetClass() == 'PCB_SHAPE':
                shape(g, ref)
            elif g.GetClass() in ('PCB_TEXT', 'PCB_TEXTBOX'):
                text(g, ref)
        for f in fp.GetFields():
            text(f, ref)
    for d in board.b.GetDrawings():
        if d.GetClass() == 'PCB_SHAPE':
            shape(d, '(board)')
        elif d.GetClass() in ('PCB_TEXT', 'PCB_TEXTBOX'):
            text(d, '(board)')
    out['widths'] = {str(w): n for w, n in sorted(widths.items())}
    for owner in sorted(bad, key=_nat):
        items = bad[owner]
        w = min(i[1] for i in items)
        kinds = sorted({i[0] for i in items})
        at = items[0][2]
        out['rows'].append({'owner': owner, 'count': len(items), 'min': round(w, 4), 'kinds': kinds,
                            'at': [round(at[0], 3), round(at[1], 3)]})
        out['problems'].append(f"V11: {'board silkscreen' if owner == '(board)' else owner}: {len(items)} silk "
                               f"{'/'.join(kinds)}(s) below {wmin} mm (thinnest {w:.3f} mm, first at {_fmt(at)}) "
                               f"(ARCHITECTURE V11)")
    return out
