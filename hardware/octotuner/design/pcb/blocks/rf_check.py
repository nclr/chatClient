"""Measurements of the rf block that DRC does not make (README section 13), on a built and FILLED board.

    cd design/pcb && python3 blocks/rf_check.py [standalone/rf/rf.kicad_pcb] [--render]

--render also writes silkscreen + fab views (whole block, front end, star, test points) next to the standalone
images: render/rf_*silkfab.png (F.Paste, F.SilkS, F.Fab, Edge.Cuts) and render/rf_testpoints_silkcu.png.

Prints:
  * routed length, width, layer, vias, arcs of every RF75 / RF50 net (track centre lines, arcs included)
  * nearest L1 GND pour fill to every RF75 / RF50 track and to every RF node zone (ruling L3, rf.md 7.2)
  * nearest copper of another net (except GND) to RF_ANT (spec 02 rule 3: >= 1.0 mm before GDT1 fires)
  * L2 copper inside the S1/S18 cut-out and inside the J1 antipad; L3 copper under the cut-out
  * fence vias along each branch and the link: largest gap between consecutive GND vias within 1.6 mm of the line
  * the star island: disc diameter, extent including the pad-1 lands
  * corners: the smallest angle between consecutive straight pieces of every RF net (no acute corners)
  * ruling B4: the free end of every branch RF_Tk against floorplan.cell_port(k, 'RF_IN'), the star resistor it
    starts on, and the smallest edge-to-edge distance between two different branch nets (no crossing)
  * every via's edge distance to the nearest RF75 / RF50 track (GND vias should keep 0.40 mm: their anti-pads cut
    L2; other nets 0.60 mm, which DRC checks outside the escape zones since ruling B1)
  * ruling B7: test points TP406 / TP407 / TP421 (position, net, copper joined to the pad, nearest part body)
  * ruling V5: GND vias ringing the S26 cut-out (centre rf.RING_BAND outside the outline) and the gaps between them
    along the closed outline (limit rf.RING_MAX), the nearest ring via either side of the row exit at C2 with its
    copper distance to RF node copper and to the cut-out lands
  * spec 02 rule 4: edge-to-edge gaps between the bodies (F.Fab) of the shunt inductors L2 / L3 / L4 and of the
    low-pass L6 / L7 / L8, and whether neighbours are at right angles
"""
import math
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
TO_MM = pcbnew.ToMM
RF = ('RF75', 'RF50')


def polys(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        out.append([(TO_MM(o.CPoint(j).x), TO_MM(o.CPoint(j).y)) for j in range(o.PointCount())])
    return out


def item_poly(it, layer=pcbnew.F_Cu):
    ps = pcbnew.SHAPE_POLY_SET()
    it.TransformShapeToPolygon(ps, layer, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_INSIDE)
    return ps


def seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def order_chain(segs):
    """Order track pieces (arcs as chords) into one chain from one free end to the other."""
    segs = [tuple(s) for s in segs]
    ends = {}
    for s in segs:
        for e in s:
            k = (round(e[0], 4), round(e[1], 4))
            ends[k] = ends.get(k, 0) + 1
    free = [k for k, n in ends.items() if n == 1]
    start = min(free) if free else (round(segs[0][0][0], 4), round(segs[0][0][1], 4))
    out, cur, left = [], start, list(segs)
    while left:
        for s in left:
            a = (round(s[0][0], 4), round(s[0][1], 4))
            c = (round(s[1][0], 4), round(s[1][1], 4))
            if a == cur or c == cur:
                out.append((s[0], s[1]) if a == cur else (s[1], s[0]))
                cur = c if a == cur else a
                left.remove(s)
                break
        else:
            out += left
            break
    return out


def main(path):
    b = pcbnew.LoadBoard(str(path))
    b.BuildConnectivity()
    cls = {}

    def nc(n):
        if n not in cls:
            cls[n] = str(b.FindNet(n).GetNetClassName()) if b.FindNet(n) else ''
        return cls[n]
    tracks = [t for t in b.GetTracks() if t.GetClass() in ('PCB_TRACK', 'PCB_ARC')]
    vias = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA']
    rfnets = sorted({str(t.GetNetname()) for t in tracks if nc(str(t.GetNetname())) in RF})
    print('RF nets (class, routed length along the centre line, widths, layers, arcs, vias):')
    for n in rfnets:
        ts = [t for t in tracks if str(t.GetNetname()) == n]
        L = sum(TO_MM(t.GetLength()) for t in ts)
        ws = sorted({round(TO_MM(t.GetWidth()), 3) for t in ts})
        ls = sorted({t.GetLayerName() for t in ts})
        na = sum(1 for t in ts if t.GetClass() == 'PCB_ARC')
        nv = sum(1 for v in vias if str(v.GetNetname()) == n)
        print(f'  {n:16s} {nc(n):5s} {L:8.2f} mm  w {ws}  {ls}  arcs {na}  vias {nv}')
    # ---- pour clearances
    gnd_fill = None
    for z in b.Zones():
        if not z.GetIsRuleArea() and str(z.GetNetname()) == 'GND' and z.IsOnLayer(pcbnew.F_Cu):
            f = z.GetFilledPolysList(pcbnew.F_Cu)
            if gnd_fill is None:
                gnd_fill = pcbnew.SHAPE_POLY_SET(f)
            else:
                gnd_fill.BooleanAdd(f)
    gfill = polys(gnd_fill)
    edges = [(poly[i], poly[(i + 1) % len(poly)]) for poly in gfill for i in range(len(poly))]

    def pour_gap_pts(samples):
        best = 1e9
        for p in samples:
            for a, c in edges:
                if abs(a[0] - p[0]) > 3 and abs(c[0] - p[0]) > 3:
                    continue
                if abs(a[1] - p[1]) > 3 and abs(c[1] - p[1]) > 3:
                    continue
                best = min(best, seg_dist(p, a, c))
        return best
    print('L1 GND pour fill to RF copper (edge to edge, mm):')
    for n in rfnets:
        ts = [t for t in tracks if str(t.GetNetname()) == n and t.GetLayer() == pcbnew.F_Cu]
        worst = 1e9
        for t in ts:
            ps = item_poly(t)
            for poly in polys(ps):
                worst = min(worst, pour_gap_pts(poly))
        print(f'  track {n:16s} {worst:.3f}')
    for z in b.Zones():
        if z.GetIsRuleArea() or str(z.GetNetname()) == 'GND' or not z.IsOnLayer(pcbnew.F_Cu):
            continue
        f = z.GetFilledPolysList(pcbnew.F_Cu)
        worst = min(pour_gap_pts(poly) for poly in polys(f))
        print(f'  zone  {str(z.GetZoneName()):28s} {worst:.3f}')
    # ---- L1 ground to the nine lands of the S1 / S18 cut-out (S1: >= 0.5 mm; rf.md 7.2: 0.75 mm in the outline)
    pts = [p for poly in gfill for p in poly]
    for i in range(gnd_fill.OutlineCount()):
        for h in range(gnd_fill.HoleCount(i)):
            hh = gnd_fill.Hole(i, h)
            pts += [(TO_MM(hh.CPoint(j).x), TO_MM(hh.CPoint(j).y)) for j in range(hh.PointCount())]
    row = []
    for ref, num in (('GDT1', '1'), ('R1', '1'), ('C1', '1'), ('C1', '2'), ('L9', '1'), ('L9', '2'), ('D1', '1'),
                     ('R2', '1'), ('C2', '1')):
        p = [q for q in b.FindFootprintByReference(ref).Pads() if q.GetNumber() == num][0]
        bb = p.GetBoundingBox()
        x0, y0, x1, y1 = [TO_MM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]
        d = min(math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)) for x, y in pts)
        row.append(f'{ref}.{num} {d:.2f}')
    print('L1 GND pour (fill vertices) to the cut-out lands, mm: ' + ', '.join(row))
    # ---- RF_ANT to other copper (not GND)
    ant = '/RF/RF_ANT'
    ant_items = [t for t in tracks if str(t.GetNetname()) == ant]
    ant_pads = [p for fp in b.GetFootprints() for p in fp.Pads() if str(p.GetNetname()) == ant]
    ant_z = [z for z in b.Zones() if not z.GetIsRuleArea() and str(z.GetNetname()) == ant]
    ant_ps = pcbnew.SHAPE_POLY_SET()
    for it in ant_items + ant_pads:
        ant_ps.BooleanAdd(item_poly(it))
    for z in ant_z:
        ant_ps.BooleanAdd(z.GetFilledPolysList(pcbnew.F_Cu))
    apts = [p for poly in polys(ant_ps) for p in poly]
    worst = (1e9, None)
    for fp in b.GetFootprints():
        for p in fp.Pads():
            n = str(p.GetNetname())
            if n in (ant, 'GND') or not p.IsOnLayer(pcbnew.F_Cu):
                continue
            for poly in polys(item_poly(p)):
                for q in poly:
                    for a in apts:
                        d = math.hypot(a[0] - q[0], a[1] - q[1])
                        if d < worst[0]:
                            worst = (d, f'{fp.GetReference()}.{p.GetNumber()} [{n}]')
    for t in tracks:
        n = str(t.GetNetname())
        if n in (ant, 'GND') or t.GetLayer() != pcbnew.F_Cu:
            continue
        for poly in polys(item_poly(t)):
            for q in poly[::4]:
                for a in apts:
                    d = math.hypot(a[0] - q[0], a[1] - q[1])
                    if d < worst[0]:
                        worst = (d, f'track [{n}]')
    print(f'RF_ANT copper to the nearest copper of another net except GND (vertex sampled): {worst[0]:.3f} mm at {worst[1]}')
    # ---- L2 / L3 copper in the cut-out and the antipad
    for z in b.Zones():
        nm = str(z.GetZoneName())
        if z.GetIsRuleArea() and (nm.startswith('rf:L2 cut-out') or nm.startswith('rf:J1 antipad In')):
            area = z.Outline()
            for layer in (pcbnew.In1_Cu, pcbnew.In2_Cu):
                cu = 0.0
                for zz in b.Zones():
                    if zz.GetIsRuleArea() or not zz.IsOnLayer(layer):
                        continue
                    f = pcbnew.SHAPE_POLY_SET(zz.GetFilledPolysList(layer))
                    f.BooleanIntersection(area)
                    cu += f.Area() / 1e12
                print(f'  {nm:28s} {b.GetLayerName(layer):7s}: zone copper inside the area {cu:8.3f} mm2 '
                      f'(area {area.Area() / 1e12:.3f} mm2)')
    # ---- fences: GND vias within 1.6 mm of a branch / the link, largest gap along the line
    gv = [(TO_MM(v.GetPosition().x), TO_MM(v.GetPosition().y)) for v in vias if str(v.GetNetname()) == 'GND']
    print('fence vias (GND vias with centre 0.5-2.0 mm from the line centre; largest spacing along the line):')
    for n in rfnets:
        if not (n.startswith('RF_T') or n.endswith('RF_LINK50')):
            continue
        ts = [t for t in tracks if str(t.GetNetname()) == n]
        segs = []
        for t in ts:
            a, c = t.GetStart(), t.GetEnd()
            segs.append(((TO_MM(a.x), TO_MM(a.y)), (TO_MM(c.x), TO_MM(c.y))))
        # order the segments along the line (walk from the end nearest to the star / C9 end)
        cum, acc = [], 0.0
        chain = order_chain(segs)
        for a, c in chain:
            cum.append(acc)
            acc += math.hypot(c[0] - a[0], c[1] - a[1])
        for side in (+1, -1):
            near = []
            for v in gv:
                k = min(range(len(chain)), key=lambda i: seg_dist(v, *chain[i]))
                a, c = chain[k]
                d = seg_dist(v, a, c)
                if not 0.5 <= d <= 2.0:
                    continue
                cr = (c[0] - a[0]) * (v[1] - a[1]) - (c[1] - a[1]) * (v[0] - a[0])
                if cr * side <= 0:
                    continue
                L = math.hypot(c[0] - a[0], c[1] - a[1]) or 1e-9
                t = max(0.0, min(1.0, ((v[0] - a[0]) * (c[0] - a[0]) + (v[1] - a[1]) * (c[1] - a[1])) / L ** 2))
                near.append((cum[k] + t * L, v))
            if len(near) < 2:
                print(f'  {n:16s} side {side:+d}: {len(near)} via(s)')
                continue
            near.sort()
            gaps = [math.hypot(p[1][0] - q[1][0], p[1][1] - q[1][1]) for p, q in zip(near, near[1:])]
            for p, q, g in zip(near, near[1:], gaps):
                if g > 3.0:
                    print(f'      gap {g:.2f} mm between ({p[1][0]:.2f}, {p[1][1]:.2f}) and ({q[1][0]:.2f}, {q[1][1]:.2f})')
            print(f'  {n:16s} side {side:+d}: {len(near):3d} vias over {near[-1][0] - near[0][0]:6.1f} mm of line, '
                  f'largest spacing {max(gaps):.2f} mm, median {sorted(gaps)[len(gaps) // 2]:.2f} mm')
    # ---- star island
    for z in b.Zones():
        if str(z.GetZoneName()) == 'rf:star island':
            f = polys(z.GetFilledPolysList(pcbnew.F_Cu))[0]
            xs = [p[0] for p in f]
            ys = [p[1] for p in f]
            print(f'star island fill: extent {max(xs) - min(xs):.2f} x {max(ys) - min(ys):.2f} mm, area '
                  f'{z.GetFilledPolysList(pcbnew.F_Cu).Area() / 1e12:.2f} mm2')
    # ---- corners
    print('smallest angle between consecutive straight track pieces of each RF net (180 = straight):')
    for n in rfnets:
        ts = [t for t in tracks if str(t.GetNetname()) == n and t.GetClass() == 'PCB_TRACK']
        ends = {}
        for t in ts:
            for e in (t.GetStart(), t.GetEnd()):
                ends.setdefault((e.x, e.y), []).append(t)
        worst = 180.0
        for (x, y), lst in ends.items():
            if len(lst) != 2:
                continue
            vs = []
            for t in lst:
                o = t.GetEnd() if (t.GetStart().x, t.GetStart().y) == (x, y) else t.GetStart()
                vs.append((o.x - x, o.y - y))
            (ax, ay), (bx, by) = vs
            la, lb = math.hypot(ax, ay), math.hypot(bx, by)
            if la == 0 or lb == 0:
                continue
            ang = math.degrees(math.acos(max(-1, min(1, (ax * bx + ay * by) / (la * lb)))))
            worst = min(worst, ang)
        print(f'  {n:16s} {worst:6.1f} deg')


def arc_points(t, n=40):
    a, m, c = t.GetStart(), t.GetMid(), t.GetEnd()
    (ax, ay), (mx, my), (cx, cy) = [(TO_MM(v.x), TO_MM(v.y)) for v in (a, m, c)]
    d = 2 * (ax * (my - cy) + mx * (cy - ay) + cx * (ay - my))
    ux = ((ax ** 2 + ay ** 2) * (my - cy) + (mx ** 2 + my ** 2) * (cy - ay) + (cx ** 2 + cy ** 2) * (ay - my)) / d
    uy = ((ax ** 2 + ay ** 2) * (cx - mx) + (mx ** 2 + my ** 2) * (ax - cx) + (cx ** 2 + cy ** 2) * (mx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    a0, am = math.atan2(ay - uy, ax - ux), math.atan2(my - uy, mx - ux)
    da = (am - a0 + math.pi) % (2 * math.pi) - math.pi
    return [(ux + r * math.cos(a0 + 2 * da * i / n), uy + r * math.sin(a0 + 2 * da * i / n)) for i in range(n + 1)]


def centre_segments(b, nets):
    """[(p, q, half width, net)] of every track and arc (arcs as 40 chords) of the given nets."""
    out = []
    for t in b.GetTracks():
        n = str(t.GetNetname())
        if n not in nets or t.GetClass() not in ('PCB_TRACK', 'PCB_ARC'):
            continue
        hw = TO_MM(t.GetWidth()) / 2
        if t.GetClass() == 'PCB_ARC':
            P = arc_points(t)
            out += [(p, q, hw, n) for p, q in zip(P, P[1:])]
        else:
            out.append(((TO_MM(t.GetStart().x), TO_MM(t.GetStart().y)), (TO_MM(t.GetEnd().x), TO_MM(t.GetEnd().y)), hw, n))
    return out


def seg_seg(a, b, c, d):
    """Distance between segments ab and cd (0 if they cross)."""
    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2, d3, d4 = cross(c, d, a), cross(c, d, b), cross(a, b, c), cross(a, b, d)
    if (d1 > 0) != (d2 > 0) and (d3 > 0) != (d4 > 0):
        return 0.0
    return min(seg_dist(a, c, d), seg_dist(b, c, d), seg_dist(c, a, b), seg_dist(d, a, b))


def b4_b7(path):
    sys.path.insert(0, str(HERE.parent))
    from octopcb import floorplan
    b = pcbnew.LoadBoard(str(path))
    b.BuildConnectivity()
    print('ruling B4: branch ends against floorplan.cell_port(k, "RF_IN"), star resistor, length:')
    branches = [f'RF_T{k}' for k in range(1, 9)]
    segs = centre_segments(b, set(branches))
    ok = True
    for k in range(1, 9):
        n = f'RF_T{k}'
        port = floorplan.cell_port(k, 'RF_IN')
        ends = {}
        for t in b.GetTracks():
            if str(t.GetNetname()) == n and t.GetClass() in ('PCB_TRACK', 'PCB_ARC'):
                for e in (t.GetStart(), t.GetEnd()):
                    key = (round(TO_MM(e.x), 4), round(TO_MM(e.y), 4))
                    ends[key] = ends.get(key, 0) + 1
        free = [e for e, c in ends.items() if c == 1]
        res = [p for fp in b.GetFootprints() for p in fp.Pads() if str(p.GetNetname()) == n]
        rpads = [f'{p.GetParentFootprint().GetReference()}.{p.GetNumber()}' for p in res]
        far = max(free, key=lambda e: math.hypot(e[0] - 120.0, e[1] - 52.5))
        hit = math.hypot(far[0] - port['x'], far[1] - port['y']) < 1e-3
        ok &= hit
        L = sum(TO_MM(t.GetLength()) for t in b.GetTracks()
                if str(t.GetNetname()) == n and t.GetClass() in ('PCB_TRACK', 'PCB_ARC'))
        print(f'  {n}: from {", ".join(rpads)} to ({far[0]:.2f}, {far[1]:.2f}), cell port ({port["x"]:.2f}, '
              f'{port["y"]:.2f}) {"OK" if hit else "WRONG"}, {L:.3f} mm')
    best = (1e9, None)
    for i, (a, c, hw, n) in enumerate(segs):
        for p, q, hw2, m in segs[i + 1:]:
            if m == n:
                continue
            if min(a[0], c[0]) - 3 > max(p[0], q[0]) or min(p[0], q[0]) - 3 > max(a[0], c[0]):
                continue
            d = seg_seg(a, c, p, q) - hw - hw2
            if d < best[0]:
                best = (d, f'{n} / {m}')
    print(f'  all ends at their ports: {"PASS" if ok else "FAIL"}; smallest edge-to-edge distance between two '
          f'different branches: {best[0]:.3f} mm ({best[1]}) -> {"no crossing" if best[0] > 0 else "CROSSING"}')
    # vias beside RF tracks
    nc = {}
    rf_nets = {str(n) for n, ni in b.GetNetsByName().items() if str(ni.GetNetClassName()) in RF}
    rseg = centre_segments(b, rf_nets)
    for n in rf_nets:
        nc[n] = str(b.FindNet(n).GetNetClassName())
    rows = []
    for v in b.GetTracks():
        if v.GetClass() != 'PCB_VIA':
            continue
        p = (TO_MM(v.GetPosition().x), TO_MM(v.GetPosition().y))
        r = TO_MM(v.GetWidth(pcbnew.F_Cu)) / 2
        best = (1e9, None)
        for a, c, hw, n in rseg:
            if min(a[0], c[0]) - 4 > p[0] or max(a[0], c[0]) + 4 < p[0]:
                continue
            d = seg_dist(p, a, c) - hw - r
            if d < best[0]:
                best = (d, n)
        rows.append((best[0], str(v.GetNetname()), best[1]))
    g = [r for r in rows if r[1] == 'GND']
    o = [r for r in rows if r[1] != 'GND']
    print(f'vias beside RF tracks (edge to edge): {len(g)} GND vias, nearest {min(g)[0]:.3f} mm '
          f'({min(g)[2]}), {sum(1 for r in g if r[0] < 0.40)} below 0.40 mm; {len(o)} other vias, nearest '
          f'{min(o)[0]:.3f} mm ({min(o)[1]} to {min(o)[2]})' if o else '')
    # test points
    print('ruling B7: test points')
    yards = {}
    for fp in b.GetFootprints():
        fp.BuildCourtyardCaches()
        bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
        yards[fp.GetReference()] = [TO_MM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]
    for ref in ('TP407', 'TP421', 'TP406'):
        fp = b.FindFootprintByReference(ref)
        pad = list(fp.Pads())[0]
        pos = (TO_MM(fp.GetPosition().x), TO_MM(fp.GetPosition().y))
        net = str(pad.GetNetname())
        cu = [t for t in b.GetTracks() if t.GetClass() != 'PCB_VIA' and str(t.GetNetname()) == net
              and (pad.HitTest(t.GetStart()) or pad.HitTest(t.GetEnd()))]
        x0, y0, x1, y1 = yards[ref]
        near = min(((max(a[0] - x1, 0, x0 - a[2]) ** 2 + max(a[1] - y1, 0, y0 - a[3]) ** 2) ** 0.5, r)
                   for r, a in yards.items() if r != ref)
        pb = pad.GetBoundingBox()
        print(f'  {ref} [{net}] at ({pos[0]:.2f}, {pos[1]:.2f}), pad {TO_MM(pb.GetWidth()):.2f} x '
              f'{TO_MM(pb.GetHeight()):.2f} mm, {len(cu)} track(s) end in the pad, courtyard {near[0]:.2f} mm from '
              f'the nearest other courtyard ({near[1]})')


def v5_inductors(path):
    """Ruling V5 (S26 stitching) and spec 02 rule 4 (shunt inductors), measured on the board file."""
    sys.path.insert(0, str(HERE.parent))
    sys.path.insert(0, str(HERE))
    import rf
    b = pcbnew.LoadBoard(str(path))
    outline = None
    for z in b.Zones():
        if z.GetIsRuleArea() and str(z.GetZoneName()).startswith('rf:L2 cut-out'):
            outline = polys(z.Outline())[0]
    gv = [(TO_MM(v.GetPosition().x), TO_MM(v.GetPosition().y)) for v in b.GetTracks()
          if v.GetClass() == 'PCB_VIA' and str(v.GetNetname()) == 'GND']
    per, ring, gaps = rf.ring_gaps(outline, gv)
    ds = [d for _, _, d in ring]
    print(f'ruling V5: S26 cut-out outline {per:.2f} mm; {len(ring)} ring vias (GND, centre {rf.RING_BAND[0]}-'
          f'{rf.RING_BAND[1]} mm outside; measured {min(ds):.3f}-{max(ds):.3f} mm); gaps along the outline, largest '
          f'first (limit {rf.RING_MAX} mm):')
    for g, a, c in gaps[:5]:
        print(f'  {g:5.2f} mm  ({a[0]:.2f}, {a[1]:.2f}) -> ({c[0]:.2f}, {c[1]:.2f}), straight '
              f'{math.hypot(a[0] - c[0], a[1] - c[1]):.2f} mm')
    print(f'  RESULT: largest gap {gaps[0][0]:.2f} mm -> {"PASS" if gaps[0][0] <= rf.RING_MAX else "FAIL"}')
    # the RF exit: where the row leaves the outline (C2 centre line), the nearest ring via on each side
    c2 = {p.GetNumber(): p for p in b.FindFootprintByReference('C2').Pads()}
    ex = ((TO_MM(c2['1'].GetPosition().x) + TO_MM(c2['2'].GetPosition().x)) / 2, TO_MM(c2['1'].GetPosition().y))
    se = rf.ring_param(outline, ex)[0]
    for side, sgn in (('north', -1), ('south', +1)):
        cand = [(abs(s - se), q, d) for s, q, d in ring if (q[1] - ex[1]) * sgn > 0]
        u, q, d = min(cand)
        # copper of the via to the nearest RF copper (pads and node zones of RF75 / RF50 nets) and to the cut-out lands
        rfd, land = 1e9, 1e9
        for fp in b.GetFootprints():
            for p in fp.Pads():
                n = str(p.GetNetname())
                if not n or n == 'GND' or not p.IsOnLayer(pcbnew.F_Cu):
                    continue
                bb = p.GetBoundingBox()
                x0, y0, x1, y1 = [TO_MM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom())]
                dd = math.hypot(max(x0 - q[0], 0, q[0] - x1), max(y0 - q[1], 0, q[1] - y1)) - 0.225
                rfd = min(rfd, dd)
                if (fp.GetReference(), p.GetNumber()) in (('GDT1', '1'), ('R1', '1'), ('C1', '1'), ('C1', '2'),
                                                          ('L9', '1'), ('L9', '2'), ('D1', '1'), ('R2', '1'), ('C2', '1')):
                    land = min(land, dd)
        for z in b.Zones():
            if z.GetIsRuleArea() or str(z.GetNetname()) == 'GND' or not z.IsOnLayer(pcbnew.F_Cu):
                continue
            for poly in polys(z.GetFilledPolysList(pcbnew.F_Cu)):
                for a, c in zip(poly, poly[1:] + poly[:1]):
                    rfd = min(rfd, seg_dist(q, a, c) - 0.225)
        print(f'  exit at ({ex[0]:.2f}, {ex[1]:.2f}), {side}: via ({q[0]:.2f}, {q[1]:.2f}), {u:.2f} mm along the outline '
              f'from the exit, centre {d:.3f} mm outside; copper {rfd:.3f} mm from the nearest other-net copper '
              f'(RF node), {land:.3f} mm from the nearest cut-out land (S1 >= 0.5)')
    # spec 02 rule 4: shunt inductors at right angles, >= 1.5 mm apart (F.Fab body outlines); LPF L6 / L7 / L8 too
    body = {}
    for ref in ('L2', 'L3', 'L4', 'L6', 'L7', 'L8'):
        fp = b.FindFootprintByReference(ref)
        xs, ys = [], []
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.F_Fab:
                bb = g.GetBoundingBox()
                xs += [TO_MM(bb.GetLeft()), TO_MM(bb.GetRight())]
                ys += [TO_MM(bb.GetTop()), TO_MM(bb.GetBottom())]
        body[ref] = (min(xs), min(ys), max(xs), max(ys), round(fp.GetOrientationDegrees()) % 180)
    rows = []
    for a, c in (('L2', 'L3'), ('L3', 'L4'), ('L2', 'L4'), ('L6', 'L7'), ('L7', 'L8')):
        A, C = body[a], body[c]
        gap = math.hypot(max(A[0] - C[2], 0, C[0] - A[2]), max(A[1] - C[3], 0, C[1] - A[3]))
        rows.append(f'{a}/{c} {gap:.2f} mm ({"at right angles" if A[4] != C[4] else "PARALLEL"})')
    print('spec 02 rule 4: inductor bodies (F.Fab) edge to edge: ' + ', '.join(rows))


def silkfab(path):
    sys.path.insert(0, str(HERE.parent))
    from octopcb import render
    out = Path(path).parent / 'render'
    views = [('silkfab', 'F.Paste,F.SilkS,F.Fab,Edge.Cuts')]
    files = render.render(path, out, views=views)
    files += render.render(path, out, box=(0, 44, 42, 80), tag='front', views=views)
    files += render.render(path, out, box=(108, 45.5, 132, 59.5), tag='star', views=views)
    files += render.render(path, out, box=(22, 62, 41, 96), tag='testpoints',
                           views=views + [('silkcu', 'F.Cu,F.SilkS,F.Mask,Edge.Cuts')])
    for f in files:
        print('  wrote', f)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    board = args[0] if args else HERE.parent / 'standalone' / 'rf' / 'rf.kicad_pcb'
    main(board)
    b4_b7(board)
    v5_inductors(board)
    if '--render' in sys.argv:
        silkfab(board)
