"""Measurements of the rf block that DRC does not make (README section 13), on a built and FILLED board.

    cd design/pcb && python3 blocks/rf_check.py [standalone/rf/rf.kicad_pcb] [--render]

--render also writes silkscreen + fab views (whole block, front end, star) next to the standalone images:
render/rf_silkfab*.png (F.Paste, F.SilkS, F.Fab, Edge.Cuts).

Prints:
  * routed length, width, layer, vias, arcs of every RF75 / RF50 net (track centre lines, arcs included)
  * nearest L1 GND pour fill to every RF75 / RF50 track and to every RF node zone (ruling L3, rf.md 7.2)
  * nearest copper of another net (except GND) to RF_ANT (spec 02 rule 3: >= 1.0 mm before GDT1 fires)
  * L2 copper inside the S1/S18 cut-out and inside the J1 antipad; L3 copper under the cut-out
  * fence vias along each branch and the link: largest gap between consecutive GND vias within 1.6 mm of the line
  * the star island: disc diameter, extent including the pad-1 lands
  * corners: the smallest angle between consecutive straight pieces of every RF net (no acute corners)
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


def silkfab(path):
    sys.path.insert(0, str(HERE.parent))
    from octopcb import render
    out = Path(path).parent / 'render'
    views = [('silkfab', 'F.Paste,F.SilkS,F.Fab,Edge.Cuts')]
    files = render.render(path, out, views=views)
    files += render.render(path, out, box=(0, 44, 42, 80), tag='front', views=views)
    files += render.render(path, out, box=(108, 45.5, 132, 59.5), tag='star', views=views)
    for f in files:
        print('  wrote', f)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    board = args[0] if args else HERE.parent / 'standalone' / 'rf' / 'rf.kicad_pcb'
    main(board)
    if '--render' in sys.argv:
        silkfab(board)
