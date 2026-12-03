"""Measurements of the power block that DRC does not make (docs/layout/power.md quotes this output).

    cd design/pcb && python3 blocks/power_check.py [board]      (default: standalone/power/power.kicad_pcb)

Reads the board only.  Every number is computed from the copper and footprints as they are on the board:
  - part-to-pin distances (copper gap and centre distance) for every part with a placement requirement
  - hot loops of both converters: the 100 nF input capacitor to its VIN / GND pins, loop length on L1, vias in it
  - switch-node copper: area outside the lands, x of the westmost copper (rule: >= 10 mm from the corridor, x >= 214)
  - inductor bodies / courtyards versus x = 214, BUCK2 versus BUCK1 distance from the tuner cells
  - through-hole pads (J401, J402) to the nearest SMT land and courtyard (spec 05 4.4: 3 mm)
  - the mounting hole circle (236, 101) r 4.5: nearest copper and courtyard of the block
  - VMID: power vias after the capacitors, vias of each tie, the sense line
  - PGND vias within 2 mm of U401 pins 9 / 11
  - ports: copper that ends on each port point
  - Power copper widths on the input path (narrowest zone / track per net)
"""
import math
import sys
from pathlib import Path

import pcbnew

T = pcbnew.ToMM
F = pcbnew.FromMM
BOARD = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[1] / 'standalone/power/power.kicad_pcb')
b = pcbnew.LoadBoard(BOARD)
fps = {fp.GetReference(): fp for fp in b.GetFootprints()}


def pad(ref, num):
    return [p for p in fps[ref].Pads() if p.GetNumber() == str(num)][0]


def poly(item, layer=pcbnew.F_Cu):
    ps = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(ps, layer, 0, F(0.002), pcbnew.ERROR_INSIDE)
    return ps


def gap(a, b_):
    """Smallest copper-to-copper distance between two items (pads / tracks / vias) on F.Cu, mm."""
    pa, pb = poly(a), poly(b_)
    c = pcbnew.SHAPE_POLY_SET(pa)
    c.BooleanIntersection(pb)
    if c.OutlineCount() and c.Area() > 0:
        return 0.0
    best = 1e9
    for x, y in (pa, pb), (pb, pa):
        for i in range(x.OutlineCount()):
            o = x.Outline(i)
            for j in range(o.PointCount()):
                p = o.CPoint(j)
                q = y.Outline(0)
                d = q.SquaredDistance(p) ** 0.5 if hasattr(q, 'SquaredDistance') else None
                if d is not None:
                    best = min(best, T(int(d)))
    return round(best, 3)


def cdist(a, b_):
    pa, pb = a.GetPosition(), b_.GetPosition()
    return round(math.hypot(T(pa.x - pb.x), T(pa.y - pb.y)), 3)


def crt(ref):
    fp = fps[ref]
    fp.BuildCourtyardCaches()
    return fp.GetCourtyard(pcbnew.F_CrtYd)


def bbox_mm(ps):
    bb = ps.BBox()
    return (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))


out = []
P = out.append

# ------------------------------------------------------------------ part to pin
P('1. part-to-pin distances (copper edge gap / centre distance, mm)')
pairs = [  # (part pad, IC pad, what)
    (('C414', 2), ('U401', 11), 'C414 GND - PGND2 (pin 11)'), (('C414', 1), ('U401', 12), 'C414 VIN - VIN2 (pin 12)'),
    (('C413', 2), ('U401', 9), 'C413 GND - PGND1 (pin 9)'), (('C413', 1), ('U401', 8), 'C413 VIN - VIN1 (pin 8)'),
    (('C412', 1), ('U401', 12), 'C412 VIN - VIN2 (10 uF bulk)'), (('C411', 1), ('U401', 8), 'C411 VIN - VIN1 (10 uF bulk)'),
    (('C412', 2), ('U401', 11), 'C412 GND - PGND2 (10 uF bulk)'), (('C411', 2), ('U401', 9), 'C411 GND - PGND1 (10 uF bulk)'),
    (('C415', 1), ('U401', 10), 'C415 SW - SW (boot)'), (('C415', 2), ('U401', 14), 'C415 CBOOT - CBOOT (pin 14)'),
    (('C415', 1), ('U401', 13), 'C415 SW pad - RBOOT pin 13 (beside)'), (('R411', 1), ('U401', 13), 'R411 - RBOOT (pin 13)'),
    (('R411', 2), ('U401', 14), 'R411 - CBOOT (pin 14)'), (('C416', 1), ('U401', 2), 'C416 - VCC (pin 2)'),
    (('C416', 2), ('U401', 3), 'C416 - AGND (pin 3)'), (('C417', 1), ('U401', 1), 'C417 - BIAS (pin 1)'),
    (('R417', 1), ('U401', 4), 'R417 (RFBB) - FB (pin 4)'), (('R413', 1), ('U401', 6), 'R413 (RT) - pin 6'),
    (('R414', 2), ('U401', 7), 'R414 (EN) - pin 7'), (('L401', 1), ('U401', 10), 'L401 SW land - SW pad'),
    (('C432', 1), ('U402', 3), 'C432 VIN - VIN (pin 3)'), (('C432', 2), ('U402', 4), 'C432 GND - GND (pin 4)'),
    (('C431', 1), ('U402', 3), 'C431 VIN - VIN (10 uF bulk)'), (('C431', 2), ('U402', 4), 'C431 GND - GND (pin 4)'),
    (('R435', 2), ('U402', 6), 'R435 - BST (pin 6)'),
    (('C433', 1), ('U402', 5), 'C433 SW - SW (pin 5)'), (('R434', 1), ('U402', 8), 'R434 (RFBB) - FB (pin 8)'),
    (('R436', 2), ('U402', 8), 'R436 - FB (pin 8)'), (('C434', 1), ('U402', 7), 'C434 (SS) - pin 7'),
    (('R432', 1), ('U402', 2), 'R432 (EN) - pin 2'), (('L402', 1), ('U402', 5), 'L402 SW land - SW pin'),
    (('C454', 1), ('U404', 1), 'C454 - OUT (pin 1)'), (('C453', 1), ('U404', 1), 'C453 - OUT (pin 1)'),
    (('C452', 1), ('U404', 6), 'C452 - IN (pin 6)'), (('C451', 1), ('U404', 6), 'C451 - IN (pin 6)'),
    (('C403', 1), ('D401', 1), 'C403 - TVS cathode'), (('C401', 1), ('J401', 1), 'C401 - J401 centre pin'),
    (('C402', 1), ('J401', 1), 'C402 - J401 centre pin')]


def edge(a, b_):
    """Edge-to-edge distance of the pads' bounding boxes (lands are rectangles or L-shapes)."""
    A, B = a.GetBoundingBox(), b_.GetBoundingBox()
    dx = max(T(B.GetLeft() - A.GetRight()), T(A.GetLeft() - B.GetRight()), 0)
    dy = max(T(B.GetTop() - A.GetBottom()), T(A.GetTop() - B.GetBottom()), 0)
    return round(math.hypot(dx, dy), 3)


for (r1, n1), (r2, n2), what in pairs:
    a, c = pad(r1, n1), pad(r2, n2)
    P(f'   {what:34s} gap {edge(a, c):6.3f}   centres {cdist(a, c):6.3f}')

# ------------------------------------------------------------------ hot loops
P('2. input hot loops (L1 only; vias inside the loop polygon)')


def loop(cref, ic, vin, gnd):
    cv, cg, pv, pgnd = pad(cref, 1), pad(cref, 2), pad(ic, vin), pad(ic, gnd)
    pts = [cv.GetPosition(), pv.GetPosition(), pgnd.GetPosition(), cg.GetPosition()]
    xs = [T(p.x) for p in pts]
    ys = [T(p.y) for p in pts]
    per = sum(math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1]) for i in range(4))
    area = abs(sum(xs[i - 1] * ys[i] - xs[i] * ys[i - 1] for i in range(4))) / 2
    nv = 0
    ring = pcbnew.SHAPE_LINE_CHAIN()
    for p in pts:
        ring.Append(p)
    ring.SetClosed(True)
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T and ring.PointInside(t.GetPosition()):
            nv += 1
    P(f'   {cref} -> {ic} pins {vin}/{gnd}: pad-centre loop {per:.2f} mm, enclosed area {area:.2f} mm2, vias inside {nv}')


loop('C414', 'U401', 12, 11)
loop('C413', 'U401', 8, 9)
loop('C432', 'U402', 3, 4)

# ------------------------------------------------------------------ switch nodes, inductors, 10 mm rule
P('3. switch nodes and inductors (rule: >= 10 mm from the USB corridor x 200-204 and the zone border, x >= 214)')
for net in ('/Power/B1_SW', '/Power/RF5V/B2_SW'):
    ni = b.GetNetcodeFromNetname(net)
    xmin, area_z, area_t = 1e9, 0.0, 0.0
    layers = set()
    for z in b.Zones():
        if z.GetNetname() == net and not z.GetIsRuleArea():
            fill = z.GetFilledPolysList(pcbnew.F_Cu)
            area_z += fill.Area() / 1e12
            xmin = min(xmin, bbox_mm(fill)[0])
            layers.add(z.GetLayerName())
    for t in b.GetTracks():
        if t.GetNetname() == net:
            area_t += T(t.GetLength()) * T(t.GetWidth()) if t.Type() != pcbnew.PCB_VIA_T else 0
            xmin = min(xmin, bbox_mm(poly(t))[0])
            layers.add(t.GetLayerName())
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == net:
                xmin = min(xmin, T(p.GetBoundingBox().GetLeft()))
    P(f'   {net:22s} pour fill {area_z:.2f} mm2 (incl. overlap with lands), tracks {area_t:.2f} mm2, layers {sorted(layers)}, '
      f'westmost copper x = {xmin:.3f} ({xmin - 204:.2f} mm from x 204)')
for ref in ('L401', 'L402'):
    cb = bbox_mm(crt(ref))
    P(f'   {ref} courtyard x {cb[0]:.3f}-{cb[2]:.3f} ({cb[0] - 204:.2f} mm from x 204)')
for ref in ('U401', 'L401', 'U402', 'L402'):
    p = fps[ref].GetPosition()
    x, y = T(p.x), T(p.y)
    dt = min(math.hypot(max(0, x - 200), max(0, 13 - y, y - 46)), math.hypot(max(0, x - 200), max(0, 59 - y, y - 92)))
    P(f'   {ref} centre ({x:.2f}, {y:.2f}): distance to the nearest tuner cell box {dt:.2f} mm')

# ------------------------------------------------------------------ THT keep-away
P('4. through-hole pads to SMT parts (spec 05 4.4: keep 3 mm free on L1)')
smt = [fp for fp in b.GetFootprints() if not (fp.GetAttributes() & pcbnew.FP_THROUGH_HOLE)]
for ref in ('J401', 'J402'):
    for tp in fps[ref].Pads():
        if tp.GetAttribute() != pcbnew.PAD_ATTRIB_PTH:
            continue
        tpp = poly(tp)
        best = []
        for fp in smt:
            for sp in fp.Pads():
                if not sp.GetLayerSet().Contains(pcbnew.F_Cu):
                    continue
                d = edge(tp, sp)
                best.append((d, f'{fp.GetReference()}.{sp.GetNumber()}'))
        best.sort()
        cbest = []
        for fp in smt:
            cy = bbox_mm(crt(fp.GetReference())) if crt(fp.GetReference()).OutlineCount() else None
            if not cy:
                continue
            A = tp.GetBoundingBox()
            dx = max(cy[0] - T(A.GetRight()), T(A.GetLeft()) - cy[2], 0)
            dy = max(cy[1] - T(A.GetBottom()), T(A.GetTop()) - cy[3], 0)
            cbest.append((round(math.hypot(dx, dy), 3), fp.GetReference()))
        cbest.sort()
        bbest = []
        A = tp.GetBoundingBox()
        for fp in smt:
            fab = [g for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.F_Fab and g.Type() == pcbnew.PCB_SHAPE_T]
            if not fab or fp.GetReference().startswith('TP'):
                continue
            xs = [T(g.GetBoundingBox().GetLeft()) for g in fab] + [T(g.GetBoundingBox().GetRight()) for g in fab]
            ys = [T(g.GetBoundingBox().GetTop()) for g in fab] + [T(g.GetBoundingBox().GetBottom()) for g in fab]
            dx = max(min(xs) - T(A.GetRight()), T(A.GetLeft()) - max(xs), 0)
            dy = max(min(ys) - T(A.GetBottom()), T(A.GetTop()) - max(ys), 0)
            bbest.append((round(math.hypot(dx, dy), 3), fp.GetReference()))
        bbest.sort()
        P(f'   {ref}.{tp.GetNumber()} ({tp.GetNetname()}): nearest SMT land {best[0][0]:.2f} mm ({best[0][1]}), '
          f'nearest assembled SMT body (F.Fab outline) {bbest[0][0]:.2f} mm ({bbest[0][1]}), '
          f'nearest SMT courtyard {cbest[0][0]:.2f} mm ({cbest[0][1]})')

# ------------------------------------------------------------------ mounting hole circle
P('5. mounting hole H404 at (236, 101): keep 4.5 mm free')
hx, hy = 236.0, 101.0
dmin_c, who_c = 1e9, ''
for t in b.GetTracks():
    bb = bbox_mm(poly(t, t.GetLayer() if t.Type() != pcbnew.PCB_VIA_T else pcbnew.F_Cu))
    nx, ny = min(max(hx, bb[0]), bb[2]), min(max(hy, bb[1]), bb[3])
    d = math.hypot(nx - hx, ny - hy)
    if d < dmin_c:
        dmin_c, who_c = d, f'{t.GetNetname()} {t.GetLayerName()}'
for fp in b.GetFootprints():
    if fp.GetReference().startswith('H'):
        continue
    cy = crt(fp.GetReference())
    if not cy.OutlineCount():
        continue
    bb = bbox_mm(cy)
    nx, ny = min(max(hx, bb[0]), bb[2]), min(max(hy, bb[1]), bb[3])
    d = math.hypot(nx - hx, ny - hy)
    if d < dmin_c:
        dmin_c, who_c = d, f'courtyard {fp.GetReference()}'
for z in b.Zones():
    if z.GetIsRuleArea() or not z.GetZoneName().startswith('power:') and not z.GetZoneName().endswith('tie'):
        continue
    for li in (pcbnew.F_Cu, pcbnew.B_Cu):
        if z.IsOnLayer(li):
            fill = z.GetFilledPolysList(li)
            if fill.OutlineCount():
                bb = bbox_mm(fill)
                nx, ny = min(max(hx, bb[0]), bb[2]), min(max(hy, bb[1]), bb[3])
                d = math.hypot(nx - hx, ny - hy)
                if d < dmin_c:
                    dmin_c, who_c = d, f'zone {z.GetZoneName()}'
P(f'   nearest block copper / courtyard to the hole centre: {dmin_c:.2f} mm ({who_c})')

# ------------------------------------------------------------------ VMID
P('6. VMID')
vb = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == 'VMID']
bank_east = max(T(pad(r, n).GetBoundingBox().GetRight()) for r in ('C424', 'C429') for n in (1, 2))
after = [v for v in vb if T(v.GetPosition().x) > bank_east]
P(f'   power vias after the capacitors (east of the bank, x > {bank_east:.2f}): {len(after)} x '
  f'{sorted({(round(T(v.GetWidth(pcbnew.F_Cu)), 2), round(T(v.GetDrillValue()), 2)) for v in after})}')
for name, y0, y1 in (('VMID_A tie', 42.0, 46.5), ('VMID_B tie', 84.0, 88.5)):
    n = [v for v in vb if T(v.GetPosition().x) < 208.0 and y0 <= T(v.GetPosition().y) <= y1]
    P(f'   {name}: {len(n)} power vias (L1-L3-L4) into the L4 tie copper at the west border')
P(f'   all VMID vias: {len(vb)}')

# ------------------------------------------------------------------ PGND vias
P('7. GND vias within 2 mm of the PGND lands of U401 (none in a land)')
gv = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == 'GND']
for n in (11, 9):
    p = pad('U401', n)
    bb = p.GetBoundingBox()
    cnt, inl = 0, 0
    for v in gv:
        x, y = T(v.GetPosition().x), T(v.GetPosition().y)
        dx = max(T(bb.GetLeft()) - x, x - T(bb.GetRight()), 0)
        dy = max(T(bb.GetTop()) - y, y - T(bb.GetBottom()), 0)
        d = math.hypot(dx, dy) - T(v.GetWidth(pcbnew.F_Cu)) / 2
        if d <= 2.0:
            cnt += 1
        if p.HitTest(v.GetPosition()):
            inl += 1
    P(f'   pin {n}: {cnt} GND vias within 2 mm (via edge to land bounding box), {inl} inside the land')

# ------------------------------------------------------------------ ports
P('8. ports: copper ending on the port point')
ports = [('+3V3', '+3V3', 204.0, 40.0, pcbnew.F_Cu), ('+5V5_PRE', '/Power/RF5V/+5V5_PRE', 206.0, 103.0, pcbnew.B_Cu)]
for name, net, x, y, layer in ports:
    hit = [t for t in b.GetTracks() if t.GetNetname() == net and t.GetLayer() == layer and t.Type() == pcbnew.PCB_TRACE_T
           and any(abs(T(q.x) - x) < 1e-3 and abs(T(q.y) - y) < 1e-3 for q in (t.GetStart(), t.GetEnd()))]
    P(f'   {name:9s} ({x}, {y}) {pcbnew.LayerName(layer)}: {len(hit)} track end(s) on the point, width '
      f'{", ".join(str(round(T(t.GetWidth()), 2)) for t in hit)} mm')
for z in b.Zones():
    if z.GetZoneName().endswith('tie'):
        fill = z.GetFilledPolysList(pcbnew.B_Cu)
        bb = bbox_mm(fill)
        P(f'   {z.GetZoneName():10s} L4 fill x {bb[0]:.2f}-{bb[2]:.2f}, y {bb[1]:.2f}-{bb[3]:.2f} (width {bb[3] - bb[1]:.2f} mm)')

# ------------------------------------------------------------------ input path widths
P('9. input path copper (filled zones on F.Cu: bounding width of the narrowest axis)')
for net in ('VIN_JACK', '/Power/VIN_CM', '/Power/VIN_FUSED', '/Power/VIN_RP', 'VIN_PROT'):
    for z in b.Zones():
        if z.GetNetname() == net and not z.GetIsRuleArea():
            for li in (pcbnew.F_Cu, pcbnew.B_Cu):
                if z.IsOnLayer(li):
                    fill = z.GetFilledPolysList(li)
                    if fill.OutlineCount():
                        bb = bbox_mm(fill)
                        P(f'   {net:18s} {z.GetZoneName():24s} {pcbnew.LayerName(li):6s} fill {fill.Area() / 1e12:7.2f} mm2, '
                          f'bbox {bb[2] - bb[0]:.2f} x {bb[3] - bb[1]:.2f}')
wid = {}
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() in ('VIN_PROT', '/Power/FAN_V', 'VMID', '/Power/RF5V/+5V5_PRE', '+3V3'):
        k = (t.GetNetname(), t.GetLayerName())
        wid.setdefault(k, set()).add(round(T(t.GetWidth()), 2))
for k in sorted(wid):
    P(f'   tracks {k[0]:22s} {k[1]:6s} widths {sorted(wid[k])}')

# ------------------------------------------------------------------ sense lines
P('10. feedback sense lines')
for net, lay in (('VMID', 'F.Cu'), ('/Power/RF5V/+5V5_PRE', 'B.Cu')):
    L = sum(T(t.GetLength()) for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() == net
            and t.GetLayerName() == lay and abs(T(t.GetWidth()) - 0.30) < 1e-3)
    P(f'   {net:22s} {lay}: {L:.2f} mm of 0.30 mm sense track')

print('\n'.join(out))

# ------------------------------------------------------------------ GND_JACK island
P2 = []
box = pcbnew.SHAPE_POLY_SET()
box.NewOutline()
c = fps['L403'].GetPosition()
for x, y in ((T(c.x), 73.2), (219.2, 73.2), (219.2, 79.8), (T(c.x), 79.8)):
    box.Append(F(x), F(y))
gnd = 0.0
for z in b.Zones():
    if z.GetNetname() == 'GND' and z.IsOnLayer(pcbnew.F_Cu):
        f = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(pcbnew.F_Cu))
        f.BooleanIntersection(box)
        gnd += f.Area() / 1e12
jack = sorted(f'{p.GetParentFootprint().GetReference()}.{p.GetNumber()}' for fp in b.GetFootprints() for p in fp.Pads()
              if p.GetNetname() == '/Power/GND_JACK')
print('11. GND_JACK island (sheet note: meets GND only through L403 2-3; no L1 GND under the jack-side half of L403)')
print(f'   pads on GND_JACK: {", ".join(jack)}')
print(f'   board GND fill on L1 under the jack-side half of L403 (x {T(c.x):.2f}-219.2, y 73.2-79.8): {gnd:.3f} mm2')

# ================================================================== phase 3d (rulings V3, V9, V10, V14, V16, V23)
from shapely.geometry import LineString, Point, box as sbox   # noqa: E402  (PyPI shapely, as octopcb.vchecks)

vias_all = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]


def vxy(v):
    return T(v.GetPosition().x), T(v.GetPosition().y)


def vsize(v):
    return round(T(v.GetWidth(pcbnew.F_Cu)), 2), round(T(v.GetDrillValue()), 2)


def shp(ps):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    return unary_union([Polygon([(T(ps.Outline(i).CPoint(j).x), T(ps.Outline(i).CPoint(j).y))
                                 for j in range(ps.Outline(i).PointCount())]) for i in range(ps.OutlineCount())])


_land = {}


def land_gap(v, p):
    """Via copper edge to the copper of a land (true pad shape), mm."""
    k = (p.GetParentFootprint().GetReference(), p.GetNumber())
    if k not in _land:
        _land[k] = shp(poly(p))
    return _land[k].distance(Point(*vxy(v))) - T(v.GetWidth(pcbnew.F_Cu)) / 2


def track_len(net, width=None, layer=None):
    return sum(T(t.GetLength()) for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() == net
               and (width is None or abs(T(t.GetWidth()) - width) < 1e-3)
               and (layer is None or t.GetLayerName() == layer))


def fill_shape(zname, layer):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    polys = []
    for z in b.Zones():
        if z.GetZoneName() == zname and z.IsOnLayer(layer):
            f = z.GetFilledPolysList(layer)
            for i in range(f.OutlineCount()):
                o = f.Outline(i)
                polys.append(Polygon([(T(o.CPoint(j).x), T(o.CPoint(j).y)) for j in range(o.PointCount())]))
    return unary_union(polys) if polys else None


print('12. ruling V14: power stages')
# FB401: VIN_PROT island and its power vias into the L4 strap
fb2 = pad('FB401', 2)
strap = fill_shape('VIN_PROT strap L4', pcbnew.B_Cu)
isl = fill_shape('VIN_PROT FB401', pcbnew.F_Cu)
fbv = [v for v in vias_all if v.GetNetname() == 'VIN_PROT' and isl is not None and isl.contains(Point(*vxy(v)))]
in_strap = sum(1 for v in fbv if strap is not None and strap.buffer(1e-3).contains(Point(*vxy(v)).buffer(T(v.GetWidth(pcbnew.F_Cu)) / 2)))
xb = isl.bounds if isl is not None else (0, 0, 0, 0)
print(f'   FB401.2 island: L1 fill {isl.area:.2f} mm2, x {xb[0]:.2f}-{xb[2]:.2f}, y {xb[1]:.2f}-{xb[3]:.2f} (joins FB401.2 and C412.1); '
      f'{len(fbv)} VIN_PROT vias {sorted({vsize(v) for v in fbv})} in it, {in_strap} of them inside the L4 strap fill; '
      f'per via at 3.5 A: {3.5 / max(len(fbv), 1):.2f} A')
# BUCK1 PGND vias by land edge distance
gvs = [v for v in vias_all if v.GetNetname() == 'GND']
for n in (11, 9):
    p = pad('U401', n)
    ds = sorted(round(land_gap(v, p), 3) for v in gvs if land_gap(v, p) <= 2.0)
    print(f'   U401 pin {n} (PGND): GND vias by copper gap to the land: {ds} -> {sum(d <= 1.5 for d in ds)} within 1.5 mm, '
          f'{len(ds)} within 2.0 mm')
# boot loop
p10, p13, p14 = pad('U401', 10), pad('U401', 13), pad('U401', 14)
print(f'   boot: C415.2 (CBOOT) - pin 14 gap {edge(pad("C415", 2), p14):.3f} mm, C415.1 (SW) - pin 13 gap '
      f'{edge(pad("C415", 1), p13):.3f} mm; tracks: SW pad 10 -> C415.1 {track_len("/Power/B1_SW", 0.30):.2f} mm '
      f'(0.30 mm, under the package between pins 12 and 13), TP409 stub {track_len("/Power/B1_SW", 0.25):.2f} mm, '
      f'pin 14 -> C415.2 {track_len("/Power/B1_CBOOT", 0.25):.2f} mm (0.25), R411.2 -> C415.2 '
      f'{track_len("/Power/B1_CBOOT", 0.30):.2f} mm, RBOOT pin 13 -> R411.1 {track_len("/Power/B1_RBOOT"):.2f} mm (0.20)')
sw_t = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() == '/Power/B1_SW']
print(f'   B1_SW track copper area {sum(T(t.GetLength()) * T(t.GetWidth()) for t in sw_t):.2f} mm2 in {len(sw_t)} segments')
# BUCK2 input
p3, p4 = pad('U402', 3), pad('U402', 4)
vin2 = fill_shape('VIN BUCK2', pcbnew.F_Cu)
c32 = pad('C432', 1)
xr = T(c32.GetBoundingBox().GetRight())
x3 = T(p3.GetBoundingBox().GetLeft())
body_part = vin2.intersection(sbox(0, 0, xr, 200))
neck = vin2.intersection(sbox(xr + 0.05, 0, x3, 200))
nb = neck.bounds if not neck.is_empty else (0, 0, 0, 0)
bb2 = body_part.bounds
print(f'   BUCK2 VIN copper: pour C431.1 - C432.1 x {bb2[0]:.2f}-{bb2[2]:.2f}, {bb2[3] - bb2[1]:.2f} mm wide (y {bb2[1]:.2f}-{bb2[3]:.2f}); '
      f'from C432.1 to the land of pin 3 {x3 - xr:.2f} mm at {nb[3] - nb[1]:.2f} mm (the pin width: EN pin 2 and GND pin 4 '
      f'sit 0.20 mm beside it)')
for ref, n in (('U402', 4), ('C432', 2)):
    p = pad(ref, n)
    ds = sorted(round(land_gap(v, p), 3) for v in gvs if land_gap(v, p) <= 1.0)
    print(f'   {ref}.{n} (GND): GND vias by copper gap to the land within 1.0 mm: {ds}')
c31g = pad('C431', 2)
print(f'   C431 GND pad faces pin 4: pad x {T(c31g.GetBoundingBox().GetLeft()):.2f}-{T(c31g.GetBoundingBox().GetRight()):.2f}, '
      f'gap to pin 4 {edge(c31g, p4):.3f} mm, joined on L1 by the GND pour')

print('13. ruling V9: body ring round the leadless packages (F.Fab outlines shrunk by half the line width; >= 1.0 mm, '
      '0.65 mm accepted)')


def body(fp):
    xs, ys, w = [], [], 0
    for g in fp.GraphicalItems():
        if g.GetLayer() == pcbnew.F_Fab and g.Type() == pcbnew.PCB_SHAPE_T:
            bb = g.GetBoundingBox()
            w = max(w, T(g.GetWidth()))
            xs += [T(bb.GetLeft()), T(bb.GetRight())]
            ys += [T(bb.GetTop()), T(bb.GetBottom())]
    if not xs:
        return None
    return sbox(min(xs) + w / 2, min(ys) + w / 2, max(xs) - w / 2, max(ys) - w / 2)


for ic in ('U401', 'U404'):
    bi = body(fps[ic])
    near = sorted((round(bi.distance(body(f)), 3), r) for r, f in fps.items()
                  if r != ic and not r.startswith('TP') and body(f) is not None and bi.distance(body(f)) < 2.0)
    print(f'   {ic}: ' + ', '.join(f'{r} {d:.3f}' for d, r in near) + f'  (smallest {near[0][0]:.3f} mm)')

print('14. ruling V10: test pads (pad edge to the nearest part body; >= 2.0 mm beside C404, J402, the inductors and '
      'the jack, else >= 0.8 mm; a GND pad within 10 mm of every power test pad)')
TALL = ('C404', 'J402', 'J401', 'L401', 'L402', 'L403')
tps = sorted(r for r in fps if r.startswith('TP'))
gtp = [r for r in tps if list(fps[r].Pads())[0].GetNetname() == 'GND']
for r in tps:
    q = list(fps[r].Pads())[0]
    x, y = T(q.GetPosition().x), T(q.GetPosition().y)
    disc = Point(x, y).buffer(T(q.GetSize().x) / 2, 64)
    near = sorted((round(disc.distance(body(f)), 3), o) for o, f in fps.items() if not o.startswith('TP') and body(f) is not None)
    tall = [(d, o) for d, o in near if o in TALL]
    gd = sorted((round(math.hypot(x - T(fps[o].GetPosition().x), y - T(fps[o].GetPosition().y)), 2), o) for o in gtp if o != r)
    ok = near[0][0] >= 0.8 and tall[0][0] >= 2.0 and (q.GetNetname() == 'GND' or gd[0][0] <= 10.0)
    print(f'   {r} {q.GetNetname():18s} ({x:.2f}, {y:.2f}) D{2 * T(q.GetSize().x) / 2:.1f}: body {near[0][0]:.2f} ({near[0][1]}), '
          f'tall {tall[0][0]:.2f} ({tall[0][1]}), GND pad {gd[0][0]:.2f} mm ({gd[0][1]})  {"ok" if ok else "FAIL"}')

print('15. ruling V23 / V17: LEAFB_EN (usb blocks, from their constants) to the surge-path copper VIN_RP / VIN_FUSED')
import importlib.util  # noqa: E402
_here = Path(__file__).resolve().parent
sys.path.insert(0, str(_here.parent))


def _mod(name):
    spec = importlib.util.spec_from_file_location(name, _here / f'{name}.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ub, lb = _mod('usb'), _mod('usb_leaves_b')
hx, top = lb.LEAF_EN_HOP_X, lb.LEAF_EN_HOP_TOP
tx, xc = lb.LEAF_EN_TOP_X, lb.X_EN_COR
px_, py_ = lb.LEAF_EN_PORT
h1, h2 = lb.LEAF_EN_HOP_LOW
en_l1 = [LineString([ub.LEAFB_EN_HOP, ub.LEAFB_EN_PORT]).buffer(0.10),
         LineString([(tx, top), (tx, py_ + 0.4 + (px_ - tx)), (px_, py_ + 0.4), (px_, py_)]).buffer(0.10),
         LineString([(hx, h2), (hx, h1)]).buffer(0.10)]
en_vias = [Point(*ub.LEAFB_EN_HOP).buffer(0.225), Point(tx, top).buffer(0.225), Point(hx, h1).buffer(0.225),
           Point(hx, h2).buffer(0.225)]
en_l4 = [LineString([(tx, top), (xc, top + (tx - xc)), (xc, h1 - (hx - xc)), (hx, h1)]).buffer(0.10),
         LineString([(ub.LEAFB_EN_RUN_X, 34.0), (ub.LEAFB_EN_RUN_X, ub.LEAFB_EN_HOP[1] - 0.30),
                     (ub.LEAFB_EN_RUN_X + 0.30, ub.LEAFB_EN_HOP[1]), ub.LEAFB_EN_HOP]).buffer(0.10)]


def net_copper(net, layer):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    polys = []
    for z in b.Zones():
        if z.GetNetname() == net and z.IsOnLayer(layer) and not z.GetIsRuleArea():
            f = z.GetFilledPolysList(layer)
            for i in range(f.OutlineCount()):
                o = f.Outline(i)
                polys.append(Polygon([(T(o.CPoint(j).x), T(o.CPoint(j).y)) for j in range(o.PointCount())]))
    for fp in b.GetFootprints():
        for q in fp.Pads():
            if q.GetNetname() == net and q.IsOnLayer(layer):
                ps = poly(q, layer)
                for i in range(ps.OutlineCount()):
                    o = ps.Outline(i)
                    polys.append(Polygon([(T(o.CPoint(j).x), T(o.CPoint(j).y)) for j in range(o.PointCount())]))
    for t in b.GetTracks():
        if t.GetNetname() == net and (t.Type() == pcbnew.PCB_VIA_T or t.GetLayer() == layer):
            ps = poly(t, layer)
            for i in range(ps.OutlineCount()):
                o = ps.Outline(i)
                polys.append(Polygon([(T(o.CPoint(j).x), T(o.CPoint(j).y)) for j in range(o.PointCount())]))
    return unary_union(polys) if polys else None


for lname, layer, items in (('L1', pcbnew.F_Cu, en_l1 + en_vias), ('L4', pcbnew.B_Cu, en_l4 + en_vias)):
    for net in ('/Power/VIN_RP', '/Power/VIN_FUSED'):
        cu = net_copper(net, layer)
        if cu is None:
            print(f'   {lname} {net}: no copper')
            continue
        d = min(cu.distance(i) for i in items)
        print(f'   {lname} {net}: smallest gap to LEAFB_EN copper (tracks, vias, port) {d:.3f} mm  {"ok" if d >= 1.5 else "FAIL"}')
rp = fill_shape('VIN_RP', pcbnew.F_Cu)
north = rp.intersection(sbox(200, 0, 240, 48.49))     # the fill's joint with the wider part sits on y 48.50
print(f'   VIN_RP L1 pour north of y 48.5: westmost x {north.bounds[0]:.3f} (ruling: >= 204.85)  '
      f'{"ok" if north.bounds[0] >= 204.85 - 1e-3 else "FAIL"}')

print('16. ruling V16: +5V5_PRE output run on L4 (power block part of the link)')
pre = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() == '/Power/RF5V/+5V5_PRE'
       and t.GetLayerName() == 'B.Cu' and T(t.GetWidth()) > 0.5]
L = sum(T(t.GetLength()) for t in pre)
w = sorted({round(T(t.GetWidth()), 2) for t in pre})
r_mohm = 0.0172 * L / (w[0] * 0.035) if pre else 0            # rho 1.72e-8 Ohm m, 1 oz (35 um) outer copper, 20 C
print(f'   {L:.2f} mm at {w} mm: {r_mohm:.1f} mOhm, {r_mohm * 0.150:.2f} mV at 150 mA')
