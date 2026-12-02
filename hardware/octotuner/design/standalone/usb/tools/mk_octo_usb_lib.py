#!/usr/bin/env python3
"""Generate the USB-subsystem project library (owner: the USB sheet, design/sheets/usb.py):

    lib/octo_usb.kicad_sym            TLV803S (supervisor), ACM2012_2P (common-mode choke)
    lib/octo_usb.pretty/
        QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm_Microchip_MaskedStreets   USB2514BI-AEZG (legacy 36-QFN)
        USB_C_Receptacle_HRO_TYPE-C-31-M-12_2020                      upstream connector
        L_CommonModeChoke_TDK_ACM2012-2P                              upstream common-mode choke

    python3 design/standalone/usb/tools/mk_octo_usb_lib.py        # writes everything, then reads it back

Every number is traceable to a drawing in docs/datasheets/:
  MCHP   USB2514B_DS00001692E_microchip.pdf  Fig. 3-3 (p.9, pin diagram), Fig. 9-2 (p.49, 36-pin QFN "legacy":
         the package of the -AEZG / -AEZC order codes, see the Product Identification System p.55)
  HRO    TYPE-C-31-M-12_C165948.pdf          drawing dated 2020.12.08, "RECOMMEND P.C.B LAYOUT (COMPONENT SIDE)"
  TDK    ACM2012-900-2P_C307642.pdf          p.3 shape, recommended land pattern, circuit diagram
  TI     TLV803SDBZR_C132016.pdf             pin table (DBZ: 1 GND, 2 RESET, 3 VDD)
  DFM    docs/research/05_jlcpcb_dfm.md      1.3 (holes), 3.5 (vias), 3.6 (exposed-pad policy)
The comparison tables are in docs/footprints/usb.md; tools/fpdump.py and tools/fpverify.py read the generated
files back through pcbnew / a Gerber plot.

Exposed pad (DFM 3.6): full-size copper land covered by solder mask; a 0.60 mm masked cross leaves four mask
windows of 1.55 mm; one 1.35 mm paste aperture per window (53 %); nine vias 0.45/0.20 mm ONLY in the cross.
The vias are not pads of the footprint (the board rule file wants >= 0.30 mm holes for pads); their positions
are drawn on Cmts.User and stored in the hidden footprint field EP_VIAS ("x,y;x,y;..." in mm) for the layout
step.  This is the same convention as lib/octo_tuner.pretty (design/standalone/tuner/tools/gen_lib.py), so one
layout script can place the vias of all QFNs.
"""
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]                     # hardware/octotuner
LIB = PROJECT / 'lib'
SYM = LIB / 'octo_usb.kicad_sym'
PRETTY = LIB / 'octo_usb.pretty'

FP_HUB = 'QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm_Microchip_MaskedStreets'
FP_USBC = 'USB_C_Receptacle_HRO_TYPE-C-31-M-12_2020'
FP_CMC = 'L_CommonModeChoke_TDK_ACM2012-2P'


def f(v):
    """number -> shortest exact decimal string"""
    s = f'{v:.4f}'.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


# ====================================================================================== symbols
def prop(name, value, x, y, hide=True, justify=None):
    j = f'\n\t\t\t\t(justify {justify})' if justify else ''
    h = '\n\t\t\t\t(hide yes)' if hide else ''
    return (f'\t\t(property "{name}" "{value}"\n\t\t\t(at {f(x)} {f(y)} 0)\n\t\t\t(effects\n\t\t\t\t(font\n'
            f'\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t){j}{h}\n\t\t\t)\n\t\t)\n')


def pin(etype, x, y, ang, name, num, length=2.54):
    return (f'\t\t\t(pin {etype} line\n\t\t\t\t(at {f(x)} {f(y)} {ang})\n\t\t\t\t(length {f(length)})\n'
            f'\t\t\t\t(name "{name}"\n\t\t\t\t\t(effects\n\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t(size 1.27 1.27)\n'
            f'\t\t\t\t\t\t)\n\t\t\t\t\t)\n\t\t\t\t)\n'
            f'\t\t\t\t(number "{num}"\n\t\t\t\t\t(effects\n\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t(size 1.27 1.27)\n'
            f'\t\t\t\t\t\t)\n\t\t\t\t\t)\n\t\t\t\t)\n\t\t\t)\n')


def polyline(pts, width=0.254):
    p = ' '.join(f'(xy {f(x)} {f(y)})' for x, y in pts)
    return (f'\t\t\t(polyline\n\t\t\t\t(pts\n\t\t\t\t\t{p}\n\t\t\t\t)\n\t\t\t\t(stroke\n\t\t\t\t\t(width {f(width)})\n'
            f'\t\t\t\t\t(type default)\n\t\t\t\t)\n\t\t\t\t(fill\n\t\t\t\t\t(type none)\n\t\t\t\t)\n\t\t\t)\n')


def box_symbol(name, ref, value, footprint, datasheet, descr, keywords, fpfilter, half_w, left, right, art=''):
    """Rectangular symbol.  left/right: lists of (number, name, type), top to bottom, 2.54 mm pitch."""
    rows = max(len(left), len(right))
    top = 2.54 * (rows // 2)
    bot = top - 2.54 * (rows - 1)
    y1, y0 = top + 2.54, bot - 2.54
    out = f'\t(symbol "{name}"\n\t\t(pin_names\n\t\t\t(offset 1.016)\n\t\t)\n'
    out += '\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n'
    out += prop('Reference', ref, -half_w, y1 + 1.27, hide=False, justify='left')
    out += prop('Value', value, -half_w + 7.62, y1 + 1.27, hide=False, justify='left')
    out += prop('Footprint', footprint, 0, y0 - 2.54)
    out += prop('Datasheet', datasheet, 0, y0 - 5.08)
    out += prop('Description', descr, 0, y0 - 7.62)
    out += prop('ki_keywords', keywords, 0, 0)
    out += prop('ki_fp_filters', fpfilter, 0, 0)
    out += (f'\t\t(symbol "{name}_0_1"\n\t\t\t(rectangle\n\t\t\t\t(start {f(-half_w)} {f(y1)})\n'
            f'\t\t\t\t(end {f(half_w)} {f(y0)})\n\t\t\t\t(stroke\n\t\t\t\t\t(width 0.254)\n\t\t\t\t\t(type default)\n'
            f'\t\t\t\t)\n\t\t\t\t(fill\n\t\t\t\t\t(type background)\n\t\t\t\t)\n\t\t\t)\n{art}\t\t)\n')
    out += f'\t\t(symbol "{name}_1_1"\n'
    for side, x, ang in ((left, -half_w - 2.54, 0), (right, half_w + 2.54, 180)):
        for i, p in enumerate(side):
            if p is not None:
                out += pin(p[2], x, top - 2.54 * i, ang, p[1], p[0])
    out += '\t\t)\n\t\t(embedded_fonts no)\n\t)\n'
    return out


# ---- TLV803S (TI, DBZ / SOT-23): TI pin table: 1 GND, 2 RESET (open drain, active low), 3 VDD.
SUP_L = [('3', 'VDD', 'power_in'), ('1', 'GND', 'power_in')]
SUP_R = [('2', '~{RESET}', 'open_collector'), None]

# ---- ACM2012-900-2P (TDK): circuit diagram p.3: one winding between terminals 1 and 4, the other between 2 and 3;
# top view: 1 top-left, 2 bottom-left, 3 bottom-right, 4 top-right.  A line goes straight through (1 -> 4, 2 -> 3).
CMC_L = [('1', 'A', 'passive'), ('2', 'B', 'passive')]
CMC_R = [('4', 'A', 'passive'), ('3', 'B', 'passive')]
# two bars = the common core; drawn between the two rows (pins are at y = +2.54 and 0 for a two-row symbol)
CMC_ART = (polyline([(-2.54, 1.778), (2.54, 1.778)], 0.2) + polyline([(-2.54, 0.762), (2.54, 0.762)], 0.2))


def symbols():
    out = '(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "kicad_symbol_editor")\n\t(generator_version "9.0")\n'
    out += box_symbol('TLV803S', 'U', 'TLV803S', 'Package_TO_SOT_SMD:SOT-23',
                      'https://www.ti.com/lit/ds/symlink/tlv803.pdf',
                      'TI TLV803S supply supervisor, threshold 2.93 V, 200 ms delay, open-drain active-low RESET, '
                      'SOT-23 (DBZ): 1 GND, 2 RESET, 3 VDD',
                      'supervisor reset voltage monitor', 'SOT?23*', 7.62, SUP_L, SUP_R)
    out += box_symbol('ACM2012_2P', 'L', 'ACM2012-900-2P', f'octo_usb:{FP_CMC}',
                      'https://product.tdk.com/en/system/files?file=dam/doc/product/emc/emc/cmf_cmc/catalog/'
                      'cmf_automotive_signal_acm2012_en.pdf',
                      'TDK ACM2012-2P common-mode choke 2.0x1.2 mm: winding A = terminals 1-4, winding B = terminals 2-3',
                      'common mode choke filter USB', 'L*CommonModeChoke*ACM2012*', 5.08, CMC_L, CMC_R, CMC_ART)
    out += ')\n'
    return out


# ==================================================================================== footprints
def pad(num, kind, shape, x, y, sx, sy, layers, extra=''):
    rr = '\n\t\t(roundrect_rratio 0.25)' if shape == 'roundrect' else ''
    ls = ' '.join(f'"{l}"' for l in layers)
    return (f'\t(pad "{num}" {kind} {shape}\n\t\t(at {f(x)} {f(y)})\n\t\t(size {f(sx)} {f(sy)}){extra}\n'
            f'\t\t(layers {ls}){rr}\n\t)\n')


def smd(num, shape, x, y, sx, sy, layers=('F.Cu', 'F.Mask', 'F.Paste'), extra=''):
    return pad(num, 'smd', shape, x, y, sx, sy, layers, extra)


def line(x1, y1, x2, y2, layer, w):
    return (f'\t(fp_line\n\t\t(start {f(x1)} {f(y1)})\n\t\t(end {f(x2)} {f(y2)})\n\t\t(stroke\n\t\t\t(width {f(w)})\n'
            f'\t\t\t(type solid)\n\t\t)\n\t\t(layer "{layer}")\n\t)\n')


def poly(pts, layer, w, fill='no'):
    p = ' '.join(f'(xy {f(x)} {f(y)})' for x, y in pts)
    return (f'\t(fp_poly\n\t\t(pts\n\t\t\t{p}\n\t\t)\n\t\t(stroke\n\t\t\t(width {f(w)})\n\t\t\t(type solid)\n\t\t)\n'
            f'\t\t(fill {fill})\n\t\t(layer "{layer}")\n\t)\n')


def rect(x1, y1, x2, y2, layer, w):
    return poly([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], layer, w)


def circle(x, y, r, layer, w, fill='no'):
    return (f'\t(fp_circle\n\t\t(center {f(x)} {f(y)})\n\t\t(end {f(x + r)} {f(y)})\n\t\t(stroke\n\t\t\t(width {f(w)})\n'
            f'\t\t\t(type solid)\n\t\t)\n\t\t(fill {fill})\n\t\t(layer "{layer}")\n\t)\n')


def text(txt, x, y, layer, size=0.5):
    return (f'\t(fp_text user "{txt}"\n\t\t(at {f(x)} {f(y)} 0)\n\t\t(layer "{layer}")\n\t\t(effects\n\t\t\t(font\n'
            f'\t\t\t\t(size {f(size)} {f(size)})\n\t\t\t\t(thickness {f(size * 0.15)})\n\t\t\t)\n\t\t)\n\t)\n')


def text_prop(name, value, x, y, layer, size=1.0, hide=False):
    h = '\n\t\t(hide yes)' if hide else ''
    return (f'\t(property "{name}" "{value}"\n\t\t(at {f(x)} {f(y)} 0)\n\t\t(layer "{layer}"){h}\n\t\t(effects\n'
            f'\t\t\t(font\n\t\t\t\t(size {f(size)} {f(size)})\n\t\t\t\t(thickness {f(size * 0.15)})\n\t\t\t)\n\t\t)\n\t)\n')


def header(name, descr, tags, ref_y, val_y, attr='smd', vias=None):
    out = (f'(footprint "{name}"\n\t(version 20241229)\n\t(generator "octo_mk_usb_lib")\n\t(layer "F.Cu")\n'
           f'\t(descr "{descr}")\n\t(tags "{tags}")\n')
    out += text_prop('Reference', 'REF**', 0, ref_y, 'F.SilkS')
    out += text_prop('Value', name, 0, val_y, 'F.Fab')
    if vias:
        out += text_prop('EP_VIAS', ';'.join(f'{f(x)},{f(y)}' for x, y in vias), 0, 0, 'Cmts.User', 0.3, hide=True)
    out += f'\t(attr {attr})\n'
    return out


def footer(model, ref_size=0.5):
    t = text('${REFERENCE}', 0, 0, 'F.Fab', ref_size) + '\t(embedded_fonts no)\n'
    if model is None:
        return t + ')\n'
    t += (f'\t(model "{model}"\n\t\t(offset\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n'
          f'\t\t(rotate\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t)\n)\n')
    return t


# ------------------------------------------------------------------------------------------ hub QFN-36
# MCHP Fig. 9-2 (36-pin QFN, legacy):  D/E 5.85/6.00/6.15, D2/E2 3.55/3.70/3.85, L 0.50/0.60/0.75,
# b 0.18/0.25/0.30, e 0.50 BSC, terminal to exposed pad 0.2 min.
# "RECOMMENDED PCB LAND PATTERN" of the same figure: GD/GE 4.60 min (inner distance between opposite land
# rows), D2'/E2' 3.70 nom, X 0.28 max (land width), Y 0.90 max (land length), e 0.50.
HUB = dict(n=9, pitch=0.5, body=6.0,
           pad_w=0.25,            # X: <= 0.28 max; = nominal terminal width b; leaves 0.25 between lands
           pad_l=0.90,            # Y: 0.90 max
           gd=4.60,               # GD/GE min -> inner land edge at 2.30
           ep=3.70,               # D2'/E2' nominal
           street=0.60, paste=1.35, via_arm=(0.70, 1.40))      # DFM 3.6


def hub_qfn():
    h = HUB
    n, pitch, b = h['n'], h['pitch'], h['body'] / 2
    pad_c = h['gd'] / 2 + h['pad_l'] / 2          # 2.75
    ext = pad_c + h['pad_l'] / 2                  # 3.20 outer end of the lands
    first = (n - 1) / 2 * pitch                   # 2.0
    win = (h['ep'] - h['street']) / 2             # 1.55
    c = h['street'] / 2 + win / 2                 # 1.075
    quad = [(sx * c, sy * c) for sx in (-1, 1) for sy in (-1, 1)]
    vias = ([(0, 0)] + [(sx * d, 0) for d in h['via_arm'] for sx in (-1, 1)]
            + [(0, sy * d) for d in h['via_arm'] for sy in (-1, 1)])
    descr = ('Microchip USB2514B/Bi-AEZG/AEZC 36-pin QFN (legacy) 6x6 mm P0.5 mm. Lands per DS00001692E Fig. 9-2 land '
             'pattern: GD/GE 4.60, Y 0.90, X 0.25 (max 0.28), EP 3.70. Exposed pad: copper land under mask, 0.6 mm '
             'masked cross, 4 windows 1.55 mm, paste 4 x 1.35 mm (53 %), 9 vias only in the cross '
             '(positions: field EP_VIAS and Cmts.User)')
    out = header(FP_HUB, descr, 'QFN NoLead USB2514B masked-street exposed pad', -(ext + 0.95), ext + 0.95, vias=vias)
    # silkscreen: four corners + filled pin-1 triangle outside pad 1 (visible with the part fitted)
    s, e = b + 0.11, first + h['pad_w'] / 2 + 0.26
    for sx in (-1, 1):
        for sy in (-1, 1):
            out += line(sx * s, sy * s, sx * e, sy * s, 'F.SilkS', 0.12)
            out += line(sx * s, sy * s, sx * s, sy * e, 'F.SilkS', 0.12)
    tx = -(ext + 0.26)
    out += poly([(tx, -first), (tx - 0.33, -first + 0.24), (tx - 0.33, -first - 0.24)], 'F.SilkS', 0.12, 'yes')
    # courtyard 0.25 beyond lands and body, stepped at the corners, on a 0.01 grid rounded outwards
    up = lambda v: math.ceil(v * 100 - 1e-6) / 100
    co, ci, cc = up(ext + 0.25), up(b + 0.25), up(first + h['pad_w'] / 2 + 0.25)
    out += poly([(-co, -cc), (-ci, -cc), (-ci, -ci), (-cc, -ci), (-cc, -co), (cc, -co), (cc, -ci), (ci, -ci),
                 (ci, -cc), (co, -cc), (co, cc), (ci, cc), (ci, ci), (cc, ci), (cc, co), (-cc, co), (-cc, ci),
                 (-ci, ci), (-ci, cc), (-co, cc)], 'F.CrtYd', 0.05)
    out += poly([(-b + 1.0, -b), (b, -b), (b, b), (-b, b), (-b, -b + 1.0)], 'F.Fab', 0.1)      # pin-1 chamfer
    # signal lands: pin 1 top-left, counter-clockwise seen from the top (MCHP Fig. 3-3 rotated by 90 degrees)
    k = 0
    for i in range(n):
        k += 1
        out += smd(k, 'roundrect', -pad_c, -first + i * pitch, h['pad_l'], h['pad_w'])
    for i in range(n):
        k += 1
        out += smd(k, 'roundrect', -first + i * pitch, pad_c, h['pad_w'], h['pad_l'])
    for i in range(n):
        k += 1
        out += smd(k, 'roundrect', pad_c, first - i * pitch, h['pad_l'], h['pad_w'])
    for i in range(n):
        k += 1
        out += smd(k, 'roundrect', first - i * pitch, -pad_c, h['pad_w'], h['pad_l'])
    # exposed pad 37 = VSS, the only ground of the device
    solid = '\n\t\t(property pad_prop_heatsink)\n\t\t(zone_connect 2)'
    out += smd(4 * n + 1, 'rect', 0, 0, h['ep'], h['ep'], ['F.Cu'], solid)              # copper land, mask-covered
    for x, y in quad:
        out += smd('', 'rect', x, y, win, win, ['F.Mask'])                              # mask window, exact size
    for x, y in quad:
        out += smd('', 'rect', x, y, h['paste'], h['paste'], ['F.Paste'])               # one paste aperture each
    for x, y in vias:                                                                   # via positions: drawing only
        out += circle(x, y, 0.225, 'Cmts.User', 0.05)
        out += circle(x, y, 0.1, 'Cmts.User', 0.05)
    out += footer('${KICAD9_3DMODEL_DIR}/Package_DFN_QFN.3dshapes/QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm.step')
    return out


# ------------------------------------------------------------------------------------------ USB-C receptacle
# HRO drawing (2020.12.08), "RECOMMEND P.C.B LAYOUT (COMPONENT SIDE)", tolerance +-0.05, PCB edge at the bottom.
# Reference line of the drawing = axis of the two locating pegs.  Read off the drawing:
#   pegs            2 x dia 0.60 hole (pegs dia 0.50), 5.78 apart
#   lands           8 x 0.30 wide (B8 A5 B7 A6 A7 B6 A8 B5) at 0.50 pitch: +-0.25, +-0.75, +-1.25 (2.50), +-1.75 (3.50)
#                   4 x 0.60 wide: A4/B9 and B4/A9 at +-2.40 (4.80), A1/B12 and B1/A12 at +-3.20 (6.40)
#                   far end 1.64 behind the peg axis, near end 0.50 behind it -> length 1.14
#   shell slots     8.65 apart; rear pair (next to the lands) 0.50 behind the peg axis, hole 0.60 x 1.70;
#                   front pair 4.18 in front of the rear pair, hole 0.60 x 1.40; drawn copper 0.90 x 2.00 / 1.70
#   PCB edge        5.79 in front of the peg axis
# Body (top / side / bottom views): 8.94 wide, 7.35 deep, peg axis 6.28 behind the front face, so the mouth
# overhangs the board edge by 0.49 and the body ends 1.07 behind the pegs; contact tails 0.40 +-0.10 beyond that.
# Footprint origin and orientation = KiCad stock USB_C_Receptacle_HRO_TYPE-C-31-M-12: pegs at y = -2.60, mouth
# towards +y, A1 on the left.  "behind the pegs" = -y.
PEG_Y = -2.60
USBC_LANDS = [(-3.20, 0.60, ('A1', 'B12')), (-2.40, 0.60, ('A4', 'B9')), (-1.75, 0.30, ('B8',)), (-1.25, 0.30, ('A5',)),
              (-0.75, 0.30, ('B7',)), (-0.25, 0.30, ('A6',)), (0.25, 0.30, ('A7',)), (0.75, 0.30, ('B6',)),
              (1.25, 0.30, ('A8',)), (1.75, 0.30, ('B5',)), (2.40, 0.60, ('B4', 'A9')), (3.20, 0.60, ('B1', 'A12'))]
LAND_FAR, LAND_NEAR = 1.64, 0.56      # near end pulled back 0.06 (drawing 0.50): see usb.md, NPTH-to-copper 0.26
PEG_X, PEG_D = 2.89, 0.60
SLOT_X, SLOT_W = 4.325, 0.60
SLOT_REAR = (-0.50, 1.70)             # y relative to the peg axis, hole length
SLOT_FRONT = (4.18 - 0.50, 1.40)
SLOT_PAD_W, SLOT_RING = 1.20, 0.30    # DFM 1.3: connector pads annulus >= 0.30
EDGE = 5.79


def usbc():
    descr = ('USB Type-C receptacle, USB 2.0, 16 contacts, HRO TYPE-C-31-M-12 (LCSC C165948). Land pattern per the HRO '
             'drawing of 2020.12.08: lands 0.30/0.60 x 1.08 at +-0.25/0.75/1.25/1.75/2.40/3.20, pegs 2 x 0.60 NPTH 5.78 '
             'apart, shell slots 0.60 x 1.70 and 0.60 x 1.40 on 8.65. Board edge 5.79 mm in front of the pegs '
             '(line on Dwgs.User). Double pads (A1+B12, A4+B9, B4+A9, B1+A12) are two coincident pads')
    ly = PEG_Y - (LAND_FAR + LAND_NEAR) / 2
    ll = LAND_FAR - LAND_NEAR
    out = header(FP_USBC, descr, 'USB C Type-C receptacle USB2.0 16P HRO', PEG_Y - LAND_FAR - 1.3, 5.0, attr='smd')
    for x, w, names in USBC_LANDS:
        for nm in names:
            out += smd(nm, 'rect', x, ly, w, ll)
    for sx in (-1, 1):
        out += pad('', 'np_thru_hole', 'circle', sx * PEG_X, PEG_Y, PEG_D, PEG_D, ['*.Cu', '*.Mask'],
                   f'\n\t\t(drill {f(PEG_D)})')
        for dy, hl in (SLOT_REAR, SLOT_FRONT):
            out += pad('S1', 'thru_hole', 'oval', sx * SLOT_X, PEG_Y + dy, SLOT_PAD_W, hl + 2 * SLOT_RING,
                       ['*.Cu', '*.Mask'], f'\n\t\t(drill oval {f(SLOT_W)} {f(hl)})')
    # body: 8.94 wide; rear face 1.07 behind the pegs, front face 6.28 in front of them
    bx, y_rear, y_front, y_edge = 8.94 / 2, PEG_Y - 1.07, PEG_Y + 6.28, PEG_Y + EDGE
    out += rect(-bx, y_rear, bx, y_front, 'F.Fab', 0.1)
    out += line(-bx - 1.0, y_edge, bx + 1.0, y_edge, 'Dwgs.User', 0.1)
    out += text('PCB edge', 0, y_edge - 0.5, 'Dwgs.User', 0.4)
    # silkscreen: body sides between the two slot pads
    r_end = PEG_Y + SLOT_REAR[0] + (SLOT_REAR[1] / 2 + SLOT_RING)
    f_beg = PEG_Y + SLOT_FRONT[0] - (SLOT_FRONT[1] / 2 + SLOT_RING)
    for sx in (-1, 1):
        out += line(sx * (bx + 0.11), r_end + 0.25, sx * (bx + 0.11), f_beg - 0.25, 'F.SilkS', 0.12)
    # courtyard: lands, slot pads and body + 0.25 (the plug needs free space in front of the board edge)
    cx = SLOT_X + SLOT_PAD_W / 2 + 0.25
    out += rect(-cx, PEG_Y - LAND_FAR - 0.25, cx, y_front + 0.25, 'F.CrtYd', 0.05)
    out += footer('${KICAD9_3DMODEL_DIR}/Connector_USB.3dshapes/USB_C_Receptacle_HRO_TYPE-C-31-M-12.step', 1.0)
    return out


# ------------------------------------------------------------------------------------------ common-mode choke
# TDK p.3 "RECOMMENDED LAND PATTERN": four lands 0.75 (along the 2.0 mm body) x 0.40, 1.1 between the left and
# right lands, 0.4 between the two rows.  Terminals (top view): 1 top-left, 2 bottom-left, 3 bottom-right,
# 4 top-right; windings 1-4 and 2-3.  Body 2.0 +-0.2 x 1.2 +-0.2.
def cmc():
    descr = ('TDK ACM2012-2P common-mode choke 2.0x1.2 mm, TDK recommended land pattern: 4 x 0.75 x 0.40, 1.1 between '
             'the ends, 0.4 between the rows; terminals 1 top-left, 2 bottom-left, 3 bottom-right, 4 top-right '
             '(windings 1-4 and 2-3)')
    px, py, sx_, sy_ = 1.1 / 2 + 0.75 / 2, 0.4 / 2 + 0.4 / 2, 0.75, 0.40
    out = header(FP_CMC, descr, 'common mode choke filter TDK ACM2012', -1.75, 1.75)
    for num, x, y in ((1, -px, -py), (2, -px, py), (3, px, py), (4, px, -py)):
        out += smd(num, 'rect', x, y, sx_, sy_)
    out += rect(-1.0, -0.6, 1.0, 0.6, 'F.Fab', 0.1)
    for sy in (-1, 1):
        out += line(-0.35, sy * 0.86, 0.35, sy * 0.86, 'F.SilkS', 0.12)
    out += circle(-1.75, -py, 0.1, 'F.SilkS', 0.12, 'yes')                              # terminal 1
    out += rect(-1.55, -0.95, 1.55, 0.95, 'F.CrtYd', 0.05)                              # lands / max body + 0.25
    out += footer(None, 0.4)                                                            # no stock 3D model fits
    return out


def footprints():
    return {FP_HUB: hub_qfn(), FP_USBC: usbc(), FP_CMC: cmc()}


def main():
    PRETTY.mkdir(parents=True, exist_ok=True)
    SYM.write_text(symbols(), encoding='utf-8')
    r = subprocess.run(['kicad-cli', 'sym', 'upgrade', '--force', str(SYM)], capture_output=True, text=True)
    print(f'{SYM.name}: kicad-cli sym upgrade rc={r.returncode} {(r.stdout + r.stderr).strip()}')
    rc = r.returncode
    # Footprints are written in the style of the stock library (no UUIDs) so that regenerating is byte-identical;
    # each file is parsed back with pcbnew as a syntax / content check.
    import pcbnew
    for old in PRETTY.glob('*.kicad_mod'):
        old.unlink()
    for name, txt in footprints().items():
        (PRETTY / f'{name}.kicad_mod').write_text(txt, encoding='utf-8')
        fp = pcbnew.FootprintLoad(str(PRETTY), name)
        ok = fp is not None and fp.GetFPID().GetLibItemName().wx_str() == name
        nums = sorted({p.GetNumber() for p in fp.Pads() if p.GetNumber()}) if ok else []
        print(f'   {name}.kicad_mod: ' + (f'loads in pcbnew, {len(nums)} pad numbers, {len(fp.Pads())} pad objects'
                                          if ok else 'FAILED TO LOAD'))
        rc = rc or (0 if ok else 1)
    return rc


if __name__ == '__main__':
    sys.exit(main())
