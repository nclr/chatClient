#!/usr/bin/env python3
"""Check every non-generic footprint of the power subsystem against the manufacturer's figures.

    python3 design/standalone/power/tools/fpverify.py        (exit code 1 if any check fails)

The EXPECTED numbers below are typed from the datasheet drawings (file, page and dimension names are given
with each block and repeated in docs/footprints/power.md); they are NOT read from gen_lib.py.  The ACTUAL
numbers are read back from the .kicad_mod files through pcbnew (true copper / paste outline of each pad,
custom pads included).  Checked per footprint: set of pad numbers, copper bounding box of every numbered
pad, copper area of the L-shaped pads, drill, paste apertures where the manufacturer or the DFM policy
defines them, and the pad numbers against the symbol pins used by design/sheets/power.py.
"""
import sys
from pathlib import Path
import pcbnew

MM = 1e-6
STOCK = Path('/usr/share/kicad/footprints')
PROJECT_LIB = Path(__file__).resolve().parents[4] / 'lib'
fails = 0
checks = 0


def load(lib_id):
    nick, name = lib_id.split(':', 1)
    p = PROJECT_LIB / f'{nick}.pretty'
    fp = pcbnew.FootprintLoad(str(p if p.is_dir() else STOCK / f'{nick}.pretty'), name)
    if fp is None:
        raise SystemExit(f'{lib_id}: not found')
    return fp


def outline(pad, layer):
    poly = pcbnew.SHAPE_POLY_SET()
    pad.TransformShapeToPolygon(poly, layer, 0, 2000, pcbnew.ERROR_INSIDE)
    bb = poly.BBox()
    return (bb.GetLeft() * MM, bb.GetRight() * MM, bb.GetTop() * MM, bb.GetBottom() * MM), poly.Area() * MM * MM


def ok(cond, text):
    global fails, checks
    checks += 1
    if not cond:
        fails += 1
    print(f'   {"ok  " if cond else "FAIL"} {text}')


def box(cx, cy, w, h):
    return (cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2)


def check(lib_id, source, pads, tol=0.011, areas=None, drills=None, paste=None, paste_total=None, sym_pins=None):
    """pads: {number: (x0, x1, y0, y1)} expected copper bounding boxes in mm (KiCad axes, y down)."""
    print(f'== {lib_id}\n   source: {source}')
    fp = load(lib_id)
    got, area, drill, pst = {}, {}, {}, []
    for p in fp.Pads():
        n = p.GetNumber()
        if p.IsOnLayer(pcbnew.F_Cu):
            got[n], area[n] = outline(p, pcbnew.F_Cu)
            drill[n] = p.GetDrillSize().x * MM
        if p.IsOnLayer(pcbnew.F_Paste):
            pst.append(outline(p, pcbnew.F_Paste))
    nums = {n for n in got if n}
    ok(nums == set(pads), f'pad numbers {sorted(nums, key=lambda s: int(s))} = expected {len(pads)} pads')
    for n in sorted(pads, key=int):
        if n not in got:
            continue
        e, g = pads[n], got[n]
        d = max(abs(a - b) for a, b in zip(e, g))
        ok(d <= tol, f'pad {n:>2}: copper x {g[0]:+.3f}..{g[1]:+.3f} y {g[2]:+.3f}..{g[3]:+.3f}  expected '
                     f'x {e[0]:+.3f}..{e[1]:+.3f} y {e[2]:+.3f}..{e[3]:+.3f}  (max deviation {d:.3f} mm)')
    for n, a in (areas or {}).items():
        ok(abs(area[n] - a) <= 0.006, f'pad {n:>2}: copper area {area[n]:.3f} mm2, expected {a:.3f} mm2')
    for n, dr in (drills or {}).items():
        ok(abs(drill[n] - dr) <= 0.001, f'pad {n:>2}: drill {drill[n]:.2f} mm, expected {dr:.2f} mm')
    for e in paste or []:
        hit = any(max(abs(a - b) for a, b in zip(e, g[0])) <= tol for g in pst)
        ok(hit, f'paste aperture x {e[0]:+.3f}..{e[1]:+.3f} y {e[2]:+.3f}..{e[3]:+.3f} present')
    if paste_total is not None:
        tot = sum(a for _, a in pst)
        ok(abs(tot - paste_total) <= 0.01, f'total paste area {tot:.3f} mm2, expected {paste_total:.3f} mm2')
    if sym_pins is not None:
        ok(nums == set(sym_pins), f'pad numbers = symbol pin numbers {sorted(sym_pins, key=int)}')
    return fp


def mirror(d):
    """add the y-mirrored partner pads: {top: bottom} numbers given as (top, bottom, box)"""
    out = {}
    for top, bot, b in d:
        out[top] = b
        out[bot] = (b[0], b[1], -b[3], -b[2])
    return out


# ------------------------------------------------------------------------------------------- LM61460
# docs/datasheets/LM61460_C2864505.pdf p.57 "LAND PATTERN EXAMPLE" (TI drawing 4223976/E 03/2021), top view,
# PKG centre line = x 0, SYMM = y 0.  Dimensions read from the drawing:
#   left column centre (1.85); lands "2X (0.7)" long;  pins 2, 4: "6X (0.25)" wide at (0.525); pin 3 (0.3) wide
#   top/bottom small lands: "6X (0.25)" x "7X (0.7)", x = (0.625) and (0.625)+(0.5), row span (3.2)
#   VIN lands: "2X (0.4)" x "2X (1)" at x (0.45), row span (2.9)
#   SW land: (2.4) x (0.4), centre (1) right of the package centre line
#   corner lands 1, 5: bar "2X (0.35)" x "4X (1)", foot "4X (0.4)" high, overall width "2X (0.7)"
#   corner lands 11, 9: bar "2X (0.4)" x 1, foot 0.4 high, overall width "2X (0.8)"
#   every land ends 0.20 mm outside the package edge (package 4.0 x 3.5: lands reach x +-2.2, y +-1.95)
lm = mirror([
    ('1', '5', (-2.2, -1.5, -1.95, -0.95)),          # L: bounding box 0.7 x 1.0
    ('14', '6', box(-1.125, -1.6, 0.25, 0.7)),
    ('13', '7', box(-0.625, -1.6, 0.25, 0.7)),
    ('12', '8', box(0.45, -1.45, 0.4, 1.0)),
    ('11', '9', (1.4, 2.2, -1.95, -0.95)),           # L: bounding box 0.8 x 1.0
    ('2', '4', box(-1.85, -0.525, 0.7, 0.25)),
])
lm['3'] = box(-1.85, 0, 0.7, 0.3)
lm['10'] = box(1.0, 0, 2.4, 0.4)
# L areas: bar + foot.  Paste (p.58, 0.1 mm stencil): pad 10 = 2 x (1.1 x 0.4) at x 0.35 / 1.65;
# pads 1/5: bar (0.3) x 1 + foot 0.4 x (0.35);  pads 9/11: bar (0.35) x 1 + foot 0.45 x (0.35)  ("90 %")
plain = 4 * 0.25 * 0.7 + 2 * 0.4 * 1.0 + 2 * 0.7 * 0.25 + 0.7 * 0.3
check('octo_power:Texas_RJR0014A_VQFN-HR-14_3.5x4mm',
      'LM61460_C2864505.pdf p.57 land pattern, p.58 stencil, p.3 pin numbering (TI 4223976/E)',
      lm, areas={'1': 0.35 * 1.0 + 0.35 * 0.4, '5': 0.49, '11': 0.4 * 1.0 + 0.4 * 0.4, '9': 0.56},
      paste=[box(0.35, 0, 1.1, 0.4), box(1.65, 0, 1.1, 0.4)],
      paste_total=plain + 2 * 1.1 * 0.4 + 2 * (0.3 * 1.0 + 0.4 * 0.35) + 2 * (0.35 * 1.0 + 0.45 * 0.35),
      sym_pins=[str(n) for n in range(1, 15)])

# ------------------------------------------------------------------------------------------- SOT-583
# docs/datasheets/TPS62933F_C5219272.pdf p.48 DRL0008A land pattern (TI 4224486/E): "8X (0.67)" x "8X (0.3)",
# pitch "6X (0.5)", column span (1.48); pin 1 top-left, 5 bottom-right, 8 top-right (p.47 outline, p.3 Fig. 7-1)
sot = {}
for i in range(4):
    sot[str(i + 1)] = box(-0.74, -0.75 + 0.5 * i, 0.67, 0.3)
    sot[str(8 - i)] = box(0.74, -0.75 + 0.5 * i, 0.67, 0.3)
check('Package_TO_SOT_SMD:SOT-583-8', 'TPS62933F_C5219272.pdf p.48 land pattern (TI DRL0008A, 4224486/E)', sot,
      sym_pins=[str(n) for n in range(1, 9)])

# ------------------------------------------------------------------------------------------- WSON-6 DRV
# docs/datasheets/TLV767_C2872569.pdf p.38 and TLV757P_C2868428.pdf p.31, DRV0006A (TI 4222173/B):
# "6X (0.45)" x "6X (0.3)", pitch "4X (0.65)", span (1.95), thermal pad (1) x (1.6) = pad 7.
# Pins 1-3 left top to bottom, 4-6 right bottom to top (pin drawings p.3).
# Thermal-pad paste / mask: docs/research/05_jlcpcb_dfm.md 3.6 (one 0.6 mm masked street, 2 windows 1.0 x 0.5,
# paste 0.95 x 0.45 each).
ws = {}
for i in range(3):
    ws[str(i + 1)] = box(-0.975, -0.65 + 0.65 * i, 0.45, 0.3)
    ws[str(6 - i)] = box(0.975, -0.65 + 0.65 * i, 0.45, 0.3)
ws['7'] = box(0, 0, 1.0, 1.6)
fp = check('octo_power:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm_TI-DRV_MaskedStreet',
           'TLV767_C2872569.pdf p.38, TLV757P_C2868428.pdf p.31 (TI DRV0006A, 4222173/B); DFM 3.6',
           ws, paste=[box(0, -0.55, 0.95, 0.45), box(0, 0.55, 0.95, 0.45)],
           paste_total=6 * (0.45 * 0.3 - (4 - 3.14159265) * 0.05 ** 2) + 2 * 0.95 * 0.45,
           sym_pins=[str(n) for n in range(1, 8)])
ep = [p for p in fp.Pads() if p.GetNumber() == '7'][0]
ok(not ep.IsOnLayer(pcbnew.F_Mask) and not ep.IsOnLayer(pcbnew.F_Paste),
   'pad 7 copper land carries no mask opening / paste of its own (windows are separate apertures)')
mask = [outline(p, pcbnew.F_Mask)[0] for p in fp.Pads() if not p.GetNumber() and p.IsOnLayer(pcbnew.F_Mask)]
ok(sorted(mask) == sorted([box(0, -0.55, 1.0, 0.5), box(0, 0.55, 1.0, 0.5)]) or
   all(any(max(abs(a - b) for a, b in zip(e, g)) < 0.011 for g in mask)
       for e in (box(0, -0.55, 1.0, 0.5), box(0, 0.55, 1.0, 0.5))) and len(mask) == 2,
   'two solder-mask windows 1.0 x 0.5 at y -0.55 / +0.55: masked street 0.60 mm wide across the pad')
vias = [f for f in fp.GetFields() if f.GetName() == 'EP_VIAS']
ok(bool(vias) and vias[0].GetText() == '-0.25,0;0.25,0', 'EP_VIAS field: 2 via positions in the street (-0.25,0) (0.25,0)')

# ------------------------------------------------------------------------------------------- TO-252
# Alpha & Omega PO-00009 rev W "RECOMMENDED LAND PATTERN": tab land 6.80 MIN (lead direction) x 6.25 MIN,
# lead lands 3.00 MIN x 1.50 MIN, lead pitch 4.572 BSC (2.286 from the centre line), tab-land centre to
# lead-land centre 6.60.  Pin 1 (gate) left, 3 (source) right with the tab up; footprint: leads at -x.
dp = {'1': box(-4.25, -2.286, 3.0, 1.5), '3': box(-4.25, 2.286, 3.0, 1.5), '2': box(2.35, 0, 6.8, 6.25)}
check('octo_power:TO-252-2_AOS_PO-00009', 'aosmd.com PO-00009 rev W (TO252 package outline, recommended land pattern)',
      dp, sym_pins=['1', '2', '3'])
ok(abs((2.35 - -4.25) - 6.60) < 1e-9, 'tab-land centre to lead-land centre 6.60 mm')

# ------------------------------------------------------------------------------------------- fuse, bead
# docs/datasheets/Bourns_SF-1206S300-2_C1972473.pdf p.2 "Recommended Pad Layout": gap 2.2, overall 4.7, width 1.65
check('octo_power:Fuse_Bourns_SF-1206S', 'Bourns_SF-1206S300-2_C1972473.pdf p.2 recommended pad layout',
      {'1': (-2.35, -1.1, -0.825, 0.825), '2': (1.1, 2.35, -0.825, 0.825)}, sym_pins=['1', '2'])
# docs/datasheets/TDK_MPZ2012S221AT000_C76818.pdf p.3 "RECOMMENDED LAND PATTERN": lands 0.8 x 1.2, gap 1
check('octo_power:L_TDK_MPZ2012_0805', 'TDK_MPZ2012S221AT000_C76818.pdf p.3 recommended land pattern',
      {'1': (-1.3, -0.5, -0.6, 0.6), '2': (0.5, 1.3, -0.6, 0.6)}, sym_pins=['1', '2'])

# ------------------------------------------------------------------------------------------- inductors
# docs/datasheets/cjiang_FXL1040-6R8-M_C167231.pdf p.5 "Recommend Land Pattern" (a = gap, b = overall, c = width):
# FXL1350 a 8, b 14.5, c 5.5;  FXL0630 a 3.7, b 8.4, c 3.5
check('Inductor_SMD:L_Changjiang_FXL1350', 'cjiang FXL catalogue p.5: a 8.0, b 14.5, c 5.5',
      {'1': (-7.25, -4.0, -2.75, 2.75), '2': (4.0, 7.25, -2.75, 2.75)}, sym_pins=['1', '2'])
check('Inductor_SMD:L_Changjiang_FXL0630', 'cjiang FXL catalogue p.5: a 3.7, b 8.4, c 3.5',
      {'1': (-4.2, -1.85, -1.75, 1.75), '2': (1.85, 4.2, -1.75, 1.75)}, sym_pins=['1', '2'])
# docs/datasheets/TDK_ACM7060-701-2PL_C78246.pdf p.3: overall 9.0, gap 4.0, land width 1.5, overall height 4.5;
# terminals 1 top-left, 2 bottom-left, 3 bottom-right, 4 top-right
check('Inductor_SMD:L_CommonModeChoke_TDK_ACM7060', 'TDK_ACM7060-701-2PL_C78246.pdf p.3 recommended land pattern',
      {'1': (-4.5, -2.0, -2.25, -0.75), '2': (-4.5, -2.0, 0.75, 2.25),
       '3': (2.0, 4.5, 0.75, 2.25), '4': (2.0, 4.5, -2.25, -0.75)}, sym_pins=['1', '2', '3', '4'])

# ------------------------------------------------------------------------------------------- jack
# docs/datasheets/CUI_PJ-102AH_C3096093.pdf p.2 "PCB LAYOUT TOP VIEW": terminals 1 and 2 on the axis, 6.0 apart
# (3.0 + 3.0), terminal 3 4.7 beside the axis midway; terminal 2 is 7.7, 3 is 10.7, 1 is 13.7 from the front face.
# CUI gives slots 1.00 x 1.60; the stock footprint has 1.6 mm round holes (see docs/footprints/power.md 3.6).
fp = check('Connector_BarrelJack:BarrelJack_CUI_PJ-102AH_Horizontal', 'CUI_PJ-102AH_C3096093.pdf p.2 PCB layout',
           {'1': box(0, 0, 2.6, 2.6), '2': box(0, 6.0, 2.6, 2.6), '3': box(4.7, 3.0, 2.6, 2.6)},
           drills={'1': 1.6, '2': 1.6, '3': 1.6}, sym_pins=['1', '2', '3'])
fab = [g.GetBoundingBox() for g in fp.GraphicalItems() if g.GetLayerName() == 'F.Fab' and g.GetClass() == 'PCB_SHAPE']
front = max(b.GetBottom() for b in fab) * MM
ok(abs(front - 13.7) < 0.11, f'front face of the body {front:.2f} mm from terminal 1 (CUI: 10.7 + 3.0 = 13.7)')

# ------------------------------------------------------------------------------------------- electrolytic
# docs/datasheets/Lelon_VZH221M1VTR-0810_C134820.pdf p.1, 8 x 10 row: A = B = 8.3, C = 9.0 (over the leads),
# W = 0.7-1.1 (lead width), P = 3.1 (gap between the leads under the base).  No land pattern in this datasheet:
# the footprint lands are compared with the lead footprint (x 1.55..4.5 each side, 1.1 wide).
fp = load('Capacitor_SMD:CP_Elec_8x10')
print('== Capacitor_SMD:CP_Elec_8x10\n   source: Lelon_VZH221M1VTR-0810_C134820.pdf p.1 dimension table (no land pattern published)')
for p in fp.Pads():
    (x0, x1, y0, y1), _ = outline(p, pcbnew.F_Cu)
    inner, outer = min(abs(x0), abs(x1)), max(abs(x0), abs(x1))
    ok(inner <= 1.55 and outer >= 4.5 + 0.3 and (y1 - y0) >= 1.1 + 0.6,
       f'pad {p.GetNumber()}: land |x| {inner:.2f}..{outer:.2f}, width {y1 - y0:.2f} covers lead |x| 1.55..4.50, '
       f'width 1.10 (toe {outer - 4.5:.2f}, heel {1.55 - inner:.2f}, side {(y1 - y0 - 1.1) / 2:.2f})')

# ------------------------------------------------------------------------------------------- diodes
# docs/datasheets/Littelfuse_SMBJ20A_C151257.pdf p.5 solder pads: J, L >= 2.16 (length), K <= 2.74 (gap), I >= 2.26
fp = load('Diode_SMD:D_SMB')
print('== Diode_SMD:D_SMB\n   source: Littelfuse_SMBJ20A_C151257.pdf p.5 (I min 2.26, J/L min 2.16, K max 2.74; lead span G 5.21-5.59)')
b = {p.GetNumber(): outline(p, pcbnew.F_Cu)[0] for p in fp.Pads()}
ok(b['2'][0] - b['1'][1] <= 2.74, f'gap {b["2"][0] - b["1"][1]:.2f} <= K max 2.74')
ok(b['1'][1] - b['1'][0] >= 2.16, f'pad length {b["1"][1] - b["1"][0]:.2f} >= J min 2.16')
ok(b['1'][3] - b['1'][2] >= 2.26, f'pad width {b["1"][3] - b["1"][2]:.2f} >= I min 2.26')
ok(b['2'][1] >= 5.59 / 2 + 0.3, f'pad outer edge {b["2"][1]:.2f} >= lead tip max 2.795 + 0.3 toe')
# docs/datasheets/onsemi_MMSZ52xxBT1G_C82050.pdf p.7 soldering footprint: pads 0.91 x 1.22, gap 2.36, overall 4.19
check('Diode_SMD:D_SOD-123', 'onsemi_MMSZ52xxBT1G_C82050.pdf p.7 soldering footprint; pin 1 = cathode',
      {'1': (-2.095, -1.18, -0.61, 0.61), '2': (1.18, 2.095, -0.61, 0.61)}, tol=0.021, sym_pins=['1', '2'])

# ------------------------------------------------------------------------------------------- header, LED
# docs/datasheets/JST_B2B-XH-A_C158012.pdf p.1 PC board layout: pitch 2.5 +-0.05, hole "2 circuits: dia 1 +-0.05"
check('Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical', 'JST_B2B-XH-A_C158012.pdf p.1 (pitch 2.5, hole 1.0), p.3 (B 7.4, 5.75)',
      {'1': box(0, 0, 1.7, 2.0), '2': box(2.5, 0, 1.7, 2.0)}, drills={'1': 1.0, '2': 1.0}, sym_pins=['1', '2'])
# docs/datasheets/KENTO_KT-0805G_C2297.pdf p.2 suggested pad: 1.40 wide x 1.00 long, gap 0.90
check('LED_SMD:LED_0805_2012Metric', 'KENTO_KT-0805G_C2297.pdf p.2 suggested pad (1.40 x 1.00, gap 0.90)',
      {'1': (-1.45, -0.45, -0.7, 0.7), '2': (0.45, 1.45, -0.7, 0.7)}, tol=0.026, sym_pins=['1', '2'])

# ------------------------------------------------------------------------------------------- mechanics
# docs/research/05_jlcpcb_dfm.md 6.2 / 3.5: plated hole 3.2, pad 6.0 on all layers, no mask on the pad
fp = check('octo_power:MountingHole_3.2mm_M3_Pad6.0mm', 'docs/research/05_jlcpcb_dfm.md 6.2 (3.2 mm plated, 6.0 mm pad)',
           {'1': box(0, 0, 6.0, 6.0)}, drills={'1': 3.2}, sym_pins=['1'])
p = fp.Pads()[0]
ok(all(p.IsOnLayer(l) for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu, pcbnew.F_Mask, pcbnew.B_Mask))
   and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH, 'plated, copper on all four layers, mask open on both sides')
# docs/datasheets/ronghe_RH-5019_C5199800.pdf: foot 3.81 x 2.03 (no land pattern in the datasheet)
check('TestPoint:TestPoint_Keystone_5019_Miniature', 'ronghe_RH-5019_C5199800.pdf: foot 3.81 x 2.03 mm',
      {'1': box(0, 0, 3.81, 2.03)}, tol=0.02, sym_pins=['1'])

print(f'\nfpverify: {checks} checks, {fails} failed')
sys.exit(1 if fails else 0)
