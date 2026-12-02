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
    (('C415', 1), ('U401', 10), 'C415 SW - SW (boot)'), (('R411', 1), ('U401', 13), 'R411 - RBOOT (pin 13)'),
    (('R411', 2), ('U401', 14), 'R411 - CBOOT (pin 14)'), (('C416', 1), ('U401', 2), 'C416 - VCC (pin 2)'),
    (('C416', 2), ('U401', 3), 'C416 - AGND (pin 3)'), (('C417', 1), ('U401', 1), 'C417 - BIAS (pin 1)'),
    (('R417', 1), ('U401', 4), 'R417 (RFBB) - FB (pin 4)'), (('R413', 1), ('U401', 6), 'R413 (RT) - pin 6'),
    (('R414', 2), ('U401', 7), 'R414 (EN) - pin 7'), (('L401', 1), ('U401', 10), 'L401 SW land - SW pad'),
    (('C432', 1), ('U402', 3), 'C432 VIN - VIN (pin 3)'), (('C432', 2), ('U402', 4), 'C432 GND - GND (pin 4)'),
    (('C431', 1), ('U402', 3), 'C431 VIN - VIN (10 uF bulk)'), (('R435', 2), ('U402', 6), 'R435 - BST (pin 6)'),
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
