#!/usr/bin/env python3
"""Generate the power-subsystem project library:

    lib/octo_power.kicad_sym          LM61460, TPS62933F, TLV75733PDRV_NCGND, TLV76750DRV, CMC_ACM7060, PJ-102AH
    lib/octo_power.pretty/*.kicad_mod Texas_RJR0014A_VQFN-HR-14_3.5x4mm            (LM61460, TI land pattern)
                                      WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm_TI-DRV_MaskedStreet (TLV757P, TLV767)
                                      TO-252-2_AOS_PO-00009                        (AOD4185, AOS land pattern)
                                      Fuse_Bourns_SF-1206S                         (Bourns pad layout)
                                      L_TDK_MPZ2012_0805                           (TDK land pattern)
                                      MountingHole_3.2mm_M3_Pad6.0mm               (spec 05 section 6.2)

    python3 design/standalone/power/tools/gen_lib.py
        # writes both; the symbol library is re-saved by "kicad-cli sym upgrade" (canonical KiCad 9 form),
        # every footprint is parsed back with pcbnew.  Output is byte-identical on re-runs.
        # NOTE: all *.kicad_mod in lib/octo_power.pretty are replaced - this script is the source of that library.

Every number is traceable (files in docs/datasheets/):
  DS-LM    LM61460_C2864505.pdf           p.3 (Fig. 6-1, Table 6-1), RJR0014A outline / land / stencil p.56-58
                                          (TI drawing 4223976/E 03/2021)
  DS-TPS   TPS62933F_C5219272.pdf         Fig. 7-1 / Table 7-1 (p.3), DRL0008A p.47-49
  DS-757   TLV757P_C2868428.pdf           p.3 (pins), DRV0006A p.30-32 (TI drawing 4222173/B 04/2018)
  DS-767   TLV767_C2872569.pdf            Fig. 5-2 / Table 5-1 (p.3-4), DRV0006A p.37-39 (same drawing 4222173/B)
  DS-CMC   TDK_ACM7060-701-2PL_C78246.pdf p.3 (shape, land pattern, circuit diagram)
  DS-JACK  CUI_PJ-102AH_C3096093.pdf      p.2 (mechanical drawing, PCB layout, schematic)
  AOS-PO   AOS_TO252_PO-00009W.pdf        aosmd.com packaging document PO-00009 rev W "TO252 PACKAGE OUTLINE"
                                          (recommended land pattern; AOD4185_C400894.pdf has no package drawing)
  DS-FUSE  Bourns_SF-1206S300-2_C1972473.pdf p.2 (product dimensions, recommended pad layout)
  DS-MPZ   TDK_MPZ2012S221AT000_C76818.pdf   p.3 (shape, recommended land pattern)
  DFM      docs/research/05_jlcpcb_dfm.md 3.5 / 3.6 (exposed pads), 6.2 (M3 holes)
The comparison tables are in docs/footprints/power.md; tools/fpdump.py reads the generated files back and
tools/fpverify.py checks them (and the stock footprints used) against the datasheet figures.

Exposed-pad policy (DFM 3.6) for the two WSON LDOs: identical construction (and identical footprint name
and geometry) to the tuner cell's regulator footprint in lib/octo_tuner.pretty - full-size copper land
under solder mask, mask windows separated by a 0.60 mm masked street, one paste aperture per window, vias
(0.45/0.20 mm) only in the street.  The vias are NOT pads of the footprint (a 0.20 mm via-pad fails the
through-hole pad rules of DFM 3.3); their positions are drawn on Cmts.User and stored in the hidden field
EP_VIAS ("x,y;x,y" in mm) for the layout step.  The LM61460 (VQFN-HR, flip chip on lead frame) has NO
exposed pad: nothing of that policy applies to it, and no via may sit in any of its lands (DFM 3.6 item 3).
"""
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]                     # hardware/octotuner
LIB = PROJECT / 'lib'
SYM = LIB / 'octo_power.kicad_sym'
PRETTY = LIB / 'octo_power.pretty'
NICK = 'octo_power'


def f(v):
    """number -> shortest exact decimal string"""
    s = f'{v:.4f}'.rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


# ====================================================================================== symbols
def prop(name, value, x, y, hide=True, justify=None, italic=False):
    j = f'\n\t\t\t\t(justify {justify})' if justify else ''
    h = '\n\t\t\t\t(hide yes)' if hide else ''
    it = '\n\t\t\t\t\t(italic yes)' if italic else ''
    return (f'\t\t(property "{name}" "{value}"\n\t\t\t(at {f(x)} {f(y)} 0)\n\t\t\t(effects\n\t\t\t\t(font\n'
            f'\t\t\t\t\t(size 1.27 1.27){it}\n\t\t\t\t){j}{h}\n\t\t\t)\n\t\t)\n')


def pin(etype, x, y, ang, name, num, length=2.54):
    return (f'\t\t\t(pin {etype} line\n\t\t\t\t(at {f(x)} {f(y)} {ang})\n\t\t\t\t(length {f(length)})\n'
            f'\t\t\t\t(name "{name}"\n\t\t\t\t\t(effects\n\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t(size 1.27 1.27)\n'
            f'\t\t\t\t\t\t)\n\t\t\t\t\t)\n\t\t\t\t)\n'
            f'\t\t\t\t(number "{num}"\n\t\t\t\t\t(effects\n\t\t\t\t\t\t(font\n\t\t\t\t\t\t\t(size 1.27 1.27)\n'
            f'\t\t\t\t\t\t)\n\t\t\t\t\t)\n\t\t\t\t)\n\t\t\t)\n')


def box_symbol(name, ref, value, footprint, datasheet, descr, keywords, fpfilter, half_w, left, right):
    """Rectangular symbol.  left/right: lists of (number, name, type) or None (= one grid gap),
    top to bottom, 2.54 mm pitch."""
    rows = max(len(left), len(right))
    top = 2.54 * (rows // 2)
    bot = top - 2.54 * (rows - 1)
    y1, y0 = top + 2.54, bot - 2.54
    out = f'\t(symbol "{name}"\n\t\t(pin_names\n\t\t\t(offset 1.016)\n\t\t)\n'
    out += '\t\t(exclude_from_sim no)\n\t\t(in_bom yes)\n\t\t(on_board yes)\n'
    out += prop('Reference', ref, -half_w, y1 + 1.27, hide=False, justify='left')
    out += prop('Value', value, -half_w + 7.62, y1 + 1.27, hide=False, justify='left')
    out += prop('Footprint', footprint, 0, y0 - 2.54, italic=True)
    out += prop('Datasheet', datasheet, 0, y0 - 5.08)
    out += prop('Description', descr, 0, y0 - 7.62)
    out += prop('ki_keywords', keywords, 0, 0)
    out += prop('ki_fp_filters', fpfilter, 0, 0)
    out += (f'\t\t(symbol "{name}_0_1"\n\t\t\t(rectangle\n\t\t\t\t(start {f(-half_w)} {f(y1)})\n'
            f'\t\t\t\t(end {f(half_w)} {f(y0)})\n\t\t\t\t(stroke\n\t\t\t\t\t(width 0.254)\n\t\t\t\t\t(type default)\n'
            f'\t\t\t\t)\n\t\t\t\t(fill\n\t\t\t\t\t(type background)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n')
    out += f'\t\t(symbol "{name}_1_1"\n'
    for side, x, ang in ((left, -half_w - 2.54, 0), (right, half_w + 2.54, 180)):
        for i, p in enumerate(side):
            if p is not None:
                out += pin(p[2], x, top - 2.54 * i, ang, p[1], p[0])
    out += '\t\t)\n\t\t(embedded_fonts no)\n\t)\n'
    return out


G = None            # one empty row between pin groups

FP_LM = 'Texas_RJR0014A_VQFN-HR-14_3.5x4mm'
FP_LDO = 'WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm_TI-DRV_MaskedStreet'
FP_DPAK = 'TO-252-2_AOS_PO-00009'
FP_FUSE = 'Fuse_Bourns_SF-1206S'
FP_MPZ = 'L_TDK_MPZ2012_0805'
FP_M3 = 'MountingHole_3.2mm_M3_Pad6.0mm'

# ---- LM61460: names and numbers = DS-LM Table 6-1 / Fig. 6-1 (p.3); EasyEDA symbol of C2864505 identical.
# Types from the I/O column: P -> power_in (VCC is the internal LDO OUTPUT -> power_out), G -> power_in,
# I -> input, PGOOD "open-drain" -> open_collector, SW "switch node" -> output,
# RT / RBOOT / CBOOT (resistor and capacitor nodes, column "I/O") -> passive.
LM_L = [('8', 'VIN1', 'power_in'), ('12', 'VIN2', 'power_in'), G, ('7', 'EN/SYNC', 'input'), ('6', 'RT', 'passive'), G,
        ('1', 'BIAS', 'power_in'), ('4', 'FB', 'input'), G, ('3', 'AGND', 'power_in')]
LM_R = [('10', 'SW', 'output'), ('14', 'CBOOT', 'passive'), ('13', 'RBOOT', 'passive'), G,
        ('2', 'VCC', 'power_out'), ('5', 'PGOOD', 'open_collector'), G, G,
        ('9', 'PGND1', 'power_in'), ('11', 'PGND2', 'power_in')]

# ---- TPS62933F: DS-TPS Table 7-1 / Fig. 7-1 (p.3); EasyEDA symbol of C5219272 identical.
# RT, SS, BST are resistor / capacitor nodes (type A / P in the table) -> passive.
TPS_L = [('3', 'VIN', 'power_in'), ('2', 'EN', 'input'), G, ('1', 'RT', 'passive'), ('7', 'SS', 'passive')]
TPS_R = [('5', 'SW', 'output'), ('6', 'BST', 'passive'), G, ('8', 'FB', 'input'), ('4', 'GND', 'power_in')]

# ---- TLV75733PDRV: DS-757 p.3.  NC pins 2 and 5 ("no internal connection") are passive so that they can be
# tied to GND as 04_power.md 5.2.1 specifies; the thermal pad is its own pin 7.  Same pin map and drawing as
# the tuner cell's octo_tuner:TLV75533PDRV_NCGND (same DRV package, TLV755P / TLV757P pin-compatible).
L757_L = [('6', 'IN', 'power_in'), ('4', 'EN', 'input'), G, ('2', 'NC', 'passive'), ('5', 'NC', 'passive')]
L757_R = [('1', 'OUT', 'power_out'), G, G, ('3', 'GND', 'power_in'), ('7', 'EP', 'passive')]

# ---- TLV76750DRV (fixed voltage): DS-767 Fig. 5-2 / Table 5-1: 1 OUT, 2 SNS, 3 GND, 4 EN, 5 GND, 6 IN, pad.
L767_L = [('6', 'IN', 'power_in'), ('4', 'EN', 'input'), G, G, ('3', 'GND', 'power_in')]
L767_R = [('1', 'OUT', 'power_out'), ('2', 'SNS', 'input'), G, ('5', 'GND', 'power_in'), ('7', 'EP', 'passive')]

# ---- TDK ACM7060: DS-CMC p.3 circuit diagram: winding 1-4 and winding 2-3, no polarity.
CMC_L = [('1', '1A', 'passive'), G, ('2', '2A', 'passive')]
CMC_R = [('4', '1B', 'passive'), G, ('3', '2B', 'passive')]

# ---- CUI PJ-102AH: DS-JACK p.2 schematic: 1 = centre pin, 2 = sleeve spring, 3 = switch contact (closed to 2
# with no plug inserted).
JACK_L = []
JACK_R = [('1', 'CENTER', 'passive'), ('2', 'SLEEVE', 'passive'), ('3', 'SWITCH', 'passive')]


def symbols():
    out = '(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "kicad_symbol_editor")\n\t(generator_version "9.0")\n'
    out += box_symbol('LM61460', 'U', 'LM61460AAN', f'{NICK}:{FP_LM}', 'https://www.ti.com/lit/ds/symlink/lm61460.pdf',
                      'TI LM61460 3-36 V 6 A synchronous buck converter, VQFN-HR-14 3.5x4 mm (RJR), no exposed pad',
                      'buck converter step-down 6A 36V', 'Texas*RJR0014A*', 10.16, LM_L, LM_R)
    out += box_symbol('TPS62933F', 'U', 'TPS62933F', 'Package_TO_SOT_SMD:SOT-583-8',
                      'https://www.ti.com/lit/ds/symlink/tps62933.pdf',
                      'TI TPS62933F 3.8-30 V 3 A synchronous buck converter, forced CCM, SOT-583 (DRL)',
                      'buck converter step-down 3A 30V FCCM', 'SOT?583*', 7.62, TPS_L, TPS_R)
    out += box_symbol('TLV75733PDRV_NCGND', 'U', 'TLV75733P', f'{NICK}:{FP_LDO}',
                      'https://www.ti.com/lit/ds/symlink/tlv757p.pdf',
                      'TI TLV75733PDRV 1 A LDO 3.3 V, WSON-6 2x2 mm (DRV); NC pins 2 and 5 drawn passive so they can '
                      'be tied to GND; thermal pad = pin 7',
                      'LDO regulator fixed 3.3V 1A', 'WSON*6*2x2mm*P0.65mm*', 7.62, L757_L, L757_R)
    out += box_symbol('TLV76750DRV', 'U', 'TLV76750', f'{NICK}:{FP_LDO}',
                      'https://www.ti.com/lit/ds/symlink/tlv767.pdf',
                      'TI TLV76750DRV 1 A LDO 5.0 V fixed, 16 V input, WSON-6 2x2 mm (DRV); thermal pad = pin 7',
                      'LDO regulator fixed 5V 1A', 'WSON*6*2x2mm*P0.65mm*', 7.62, L767_L, L767_R)
    out += box_symbol('CMC_ACM7060', 'L', 'ACM7060-701-2PL', 'Inductor_SMD:L_CommonModeChoke_TDK_ACM7060',
                      'https://product.tdk.com/system/files/dam/doc/product/emc/emc/cmf_cmc/catalog/'
                      'cmf_commercial_power_acm7060_en.pdf',
                      'TDK ACM7060 common-mode choke for power lines; winding 1 = pins 1-4, winding 2 = pins 2-3',
                      'common mode choke filter', 'L*CommonModeChoke*TDK*ACM7060*', 6.35, CMC_L, CMC_R)
    out += box_symbol('PJ-102AH', 'J', 'PJ-102AH', 'Connector_BarrelJack:BarrelJack_CUI_PJ-102AH_Horizontal',
                      'https://www.cuidevices.com/product/resource/pj-102ah.pdf',
                      'CUI PJ-102AH DC power jack 5.5 mm, 2.0 mm centre pin, right angle, through-hole; '
                      '1 = centre pin, 2 = sleeve, 3 = sleeve switch',
                      'DC barrel jack 2.0mm', 'BarrelJack*CUI*PJ-102AH*', 6.35, JACK_L, JACK_R)
    out += ')\n'
    return out


# ==================================================================================== footprints
def smd(num, shape, x, y, sx, sy, layers, extra='', rr=0.25):
    r = f'\n\t\t(roundrect_rratio {f(rr)})' if shape == 'roundrect' else ''
    ls = ' '.join(f'"{l}"' for l in layers)
    return (f'\t(pad "{num}" smd {shape}\n\t\t(at {f(x)} {f(y)})\n\t\t(size {f(sx)} {f(sy)}){extra}\n'
            f'\t\t(layers {ls}){r}\n\t)\n')


def smd_box(num, x0, y0, x1, y1, layers, extra=''):
    """rect SMD pad given by its corners"""
    return smd(num, 'rect', (x0 + x1) / 2, (y0 + y1) / 2, abs(x1 - x0), abs(y1 - y0), layers, extra)


def smd_L(num, bar, foot, layers):
    """One L-shaped SMD pad = KiCad custom pad: anchor rectangle `bar` plus polygon primitive `foot`
    (both (x0, y0, x1, y1) in footprint coordinates; they share one edge)."""
    bx, by = (bar[0] + bar[2]) / 2, (bar[1] + bar[3]) / 2
    pts = [(foot[0], foot[1]), (foot[2], foot[1]), (foot[2], foot[3]), (foot[0], foot[3])]
    p = ' '.join(f'(xy {f(x - bx)} {f(y - by)})' for x, y in pts)
    ls = ' '.join(f'"{l}"' for l in layers)
    return (f'\t(pad "{num}" smd custom\n\t\t(at {f(bx)} {f(by)})\n\t\t(size {f(abs(bar[2] - bar[0]))} {f(abs(bar[3] - bar[1]))})\n'
            f'\t\t(layers {ls})\n\t\t(options\n\t\t\t(clearance outline)\n\t\t\t(anchor rect)\n\t\t)\n'
            f'\t\t(primitives\n\t\t\t(gr_poly\n\t\t\t\t(pts\n\t\t\t\t\t{p}\n\t\t\t\t)\n\t\t\t\t(width 0)\n'
            f'\t\t\t\t(fill yes)\n\t\t\t)\n\t\t)\n\t)\n')


def line(x1, y1, x2, y2, layer, w):
    return (f'\t(fp_line\n\t\t(start {f(x1)} {f(y1)})\n\t\t(end {f(x2)} {f(y2)})\n\t\t(stroke\n\t\t\t(width {f(w)})\n'
            f'\t\t\t(type solid)\n\t\t)\n\t\t(layer "{layer}")\n\t)\n')


def poly(pts, layer, w, fill='no'):
    p = ' '.join(f'(xy {f(x)} {f(y)})' for x, y in pts)
    return (f'\t(fp_poly\n\t\t(pts\n\t\t\t{p}\n\t\t)\n\t\t(stroke\n\t\t\t(width {f(w)})\n\t\t\t(type solid)\n\t\t)\n'
            f'\t\t(fill {fill})\n\t\t(layer "{layer}")\n\t)\n')


def rect(x0, y0, x1, y1, layer, w):
    return poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, w)


def circle(x, y, r, layer, w):
    return (f'\t(fp_circle\n\t\t(center {f(x)} {f(y)})\n\t\t(end {f(x + r)} {f(y)})\n\t\t(stroke\n\t\t\t(width {f(w)})\n'
            f'\t\t\t(type solid)\n\t\t)\n\t\t(fill no)\n\t\t(layer "{layer}")\n\t)\n')


def text_prop(name, value, x, y, layer, size=1.0, hide=False):
    h = '\n\t\t(hide yes)' if hide else ''
    return (f'\t(property "{name}" "{value}"\n\t\t(at {f(x)} {f(y)} 0)\n\t\t(layer "{layer}"){h}\n\t\t(effects\n'
            f'\t\t\t(font\n\t\t\t\t(size {f(size)} {f(size)})\n\t\t\t\t(thickness {f(size * 0.15)})\n\t\t\t)\n\t\t)\n\t)\n')


def header(name, descr, tags, ref_y, val_y, vias=None, attr='smd', tsize=1.0):
    out = (f'(footprint "{name}"\n\t(version 20241229)\n\t(generator "octo_gen_lib")\n\t(layer "F.Cu")\n'
           f'\t(descr "{descr}")\n\t(tags "{tags}")\n')
    out += text_prop('Reference', 'REF**', 0, ref_y, 'F.SilkS', tsize)
    out += text_prop('Value', name, 0, val_y, 'F.Fab', tsize)
    if vias is not None:
        out += text_prop('EP_VIAS', ';'.join(f'{f(x)},{f(y)}' for x, y in vias), 0, 0, 'Cmts.User', 0.3, hide=True)
    out += f'\t(attr {attr})\n'
    return out


def footer(model=None, tsize=0.5):
    t = ('\t(fp_text user "${REFERENCE}"\n\t\t(at 0 0 0)\n\t\t(layer "F.Fab")\n\t\t(effects\n\t\t\t(font\n'
         f'\t\t\t\t(size {f(tsize)} {f(tsize)})\n\t\t\t\t(thickness {f(tsize * 0.16)})\n\t\t\t)\n\t\t)\n\t)\n'
         '\t(embedded_fonts no)\n')
    if model:
        t += (f'\t(model "{model}"\n\t\t(offset\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n'
              f'\t\t(rotate\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t)\n')
    return t + ')\n'


CMP = ['F.Cu', 'F.Mask', 'F.Paste']


# ---------------------------------------------------------------------------------------- LM61460
def lm61460():
    """TI RJR0014A (drawing 4223976/E), "LAND PATTERN EXAMPLE" and "SOLDER PASTE EXAMPLE" (DS-LM p.57-58).
    Origin = package centre (PKG centre line x = 0, SYMM centre line y = 0).  Top view, pin 1 top-left,
    numbering counter-clockwise: 1-5 left side (top to bottom), 6-9 bottom (left to right), 10 right,
    11-14 top (right to left).  Package 4.0 (x) x 3.5 (y).  Every land = lead + 0.20 mm beyond the package
    edge, lead width 1:1.  Corner leads 1, 5, 9, 11 are L-shaped.

      pins 2, 4          0.70 x 0.25 at x = -1.85, y = -/+0.525      "(1.85)", "(0.525)", "7X (0.7)", "6X (0.25)"
      pin 3              0.70 x 0.30 at (-1.85, 0)                    "(0.3)"
      pins 14, 13, 6, 7  0.25 x 0.70 at x = -1.125 / -0.625, y = -/+1.6   "(0.625)", "(0.5)", "(3.2)"
      pins 12, 8         0.40 x 1.00 at x = 0.45, y = -/+1.45         "(0.45)", "2X (0.4)", "2X (1)", "(2.9)"
      pin 10             2.40 x 0.40 at (1.0, 0)                      "(2.4)", "(0.4)", "(1)"
      pins 1, 5          bar 0.35 x 1.00, x -1.85..-1.50, |y| 0.95..1.95; foot x -2.20..-1.85, |y| 0.95..1.35
                                                                      "2X (0.35)", "4X (1)", "2X (0.7)", "4X (0.4)"
      pins 11, 9         bar 0.40 x 1.00, x 1.40..1.80, |y| 0.95..1.95; foot x 1.80..2.20, |y| 0.95..1.35
                                                                      "2X (0.4)", "2X (0.8)", "4X (0.4)"
    Paste (TI stencil example, 0.1 mm stencil): 1:1 on the plain lands; pad 10 split into 2 x (1.1 x 0.4) at
    x = 0.35 and 1.65; corner pads reduced to 90 %: pads 1/5 bar 0.30 wide, foot 0.35 high; pads 9/11 bar 0.35
    wide, foot 0.35 high (the reduction is on the inner corner side)."""
    name = FP_LM
    out = header(name, 'Texas Instruments RJR0014A VQFN-HR-14, 3.5x4.0x1.0 mm, flip chip on lead frame, no exposed pad '
                 '(LM61460 / LM62460). TI land pattern and stencil example, drawing 4223976/E; L-shaped corner '
                 'lands 1, 5, 9, 11 are custom pads; paste of pad 10 split, corner pads 90 %',
                 'VQFN-HR RJR0014A LM61460 buck', -3.2, 3.2)
    # silkscreen: lines above and below the lands, pin-1 triangle left of pad 1
    out += line(-1.3, -2.26, 2.2, -2.26, 'F.SilkS', 0.12)
    out += line(-2.2, 2.26, 2.2, 2.26, 'F.SilkS', 0.12)
    out += poly([(-2.2, -2.2), (-2.6, -2.2), (-2.6, -1.8)], 'F.SilkS', 0.12, 'yes')
    # courtyard 0.25 beyond the lands (lands reach +-2.2 / +-1.95)
    out += rect(-2.45, -2.2, 2.45, 2.2, 'F.CrtYd', 0.05)
    # fabrication outline 4.0 x 3.5 with pin-1 chamfer
    out += poly([(-1.2, -1.75), (2.0, -1.75), (2.0, 1.75), (-2.0, 1.75), (-2.0, -0.95)], 'F.Fab', 0.1)
    for sy, corner_l, corner_r, small in ((-1, 1, 11, (14, 13, 12)), (1, 5, 9, (6, 7, 8))):
        ya, yb = sy * 0.95, sy * 1.95                 # inner / outer end of the corner bars
        yf = sy * 1.35                                # end of the feet
        yp = sy * 1.30                                # paste: foot 0.35 high
        # left corner (BIAS / PGOOD)
        out += smd_L(corner_l, (-1.85, min(ya, yb), -1.5, max(ya, yb)), (-2.2, min(ya, yf), -1.85, max(ya, yf)),
                     ['F.Cu', 'F.Mask'])
        out += smd_box('', -1.8, min(yp, yb), -1.5, max(yp, yb), ['F.Paste'])
        out += smd_box('', -2.2, min(ya, yp), -1.5, max(ya, yp), ['F.Paste'])
        # right corner (PGND2 / PGND1)
        out += smd_L(corner_r, (1.4, min(ya, yb), 1.8, max(ya, yb)), (1.8, min(ya, yf), 2.2, max(ya, yf)),
                     ['F.Cu', 'F.Mask'])
        out += smd_box('', 1.4, min(yp, yb), 1.75, max(yp, yb), ['F.Paste'])
        out += smd_box('', 1.4, min(ya, yp), 2.2, max(ya, yp), ['F.Paste'])
        # CBOOT, RBOOT / RT, EN: 0.25 x 0.7 on the 3.2 mm row span;  VIN2 / VIN1: 0.4 x 1.0 on the 2.9 mm span
        out += smd(small[0], 'rect', -1.125, sy * 1.6, 0.25, 0.7, CMP)
        out += smd(small[1], 'rect', -0.625, sy * 1.6, 0.25, 0.7, CMP)
        out += smd(small[2], 'rect', 0.45, sy * 1.45, 0.4, 1.0, CMP)
    out += smd(2, 'rect', -1.85, -0.525, 0.7, 0.25, CMP)
    out += smd(3, 'rect', -1.85, 0, 0.7, 0.3, CMP)
    out += smd(4, 'rect', -1.85, 0.525, 0.7, 0.25, CMP)
    out += smd(10, 'rect', 1.0, 0, 2.4, 0.4, ['F.Cu', 'F.Mask'])
    out += smd('', 'rect', 0.35, 0, 1.1, 0.4, ['F.Paste'])
    out += smd('', 'rect', 1.65, 0, 1.1, 0.4, ['F.Paste'])
    out += footer()
    return out


# ---------------------------------------------------------------------------------------- WSON-6 (TI DRV)
def ep_block(num, epx, epy, windows, paste, vias):
    """Exposed pad per DFM 3.6.  windows/paste: lists of (x, y, sx, sy); vias: list of (x, y)."""
    solid = '\n\t\t(property pad_prop_heatsink)\n\t\t(zone_connect 2)'
    out = smd(num, 'rect', 0, 0, epx, epy, ['F.Cu'], solid)           # copper land, mask-covered
    for x, y, sx, sy in windows:
        out += smd('', 'rect', x, y, sx, sy, ['F.Mask'])               # solder-mask window (exact size)
    for x, y, sx, sy in paste:
        out += smd('', 'rect', x, y, sx, sy, ['F.Paste'])              # one paste aperture per window
    for x, y in vias:                                                  # via positions: drawing only
        out += circle(x, y, 0.225, 'Cmts.User', 0.05)
        out += circle(x, y, 0.1, 'Cmts.User', 0.05)
    return out


def wson6():
    """TI DRV0006A (drawing 4222173/B; DS-757 p.30-32, DS-767 p.37-39): body 2.0 x 2.0, pitch 0.65, lands
    6 x 0.45 x 0.30 on a 1.95 mm span, thermal pad 1.0 x 1.6.  EP per DFM 3.6 scaled to the small pad: ONE
    0.60 mm masked street across the middle, two windows 1.0 x 0.5, paste 0.95 x 0.45 each (53 %), two via
    positions in the street.  Geometry identical to lib/octo_tuner.pretty (same name)."""
    vias = [(-0.25, 0), (0.25, 0)]
    out = header(FP_LDO, 'WSON-6 2x2 mm P0.65 mm, TI DRV0006A land pattern (TLV757P / TLV767 datasheets, drawing '
                 '4222173/B), thermal pad 1.0x1.6 mm with one 0.6 mm solder-mask street: 2 windows 1.0x0.5, paste '
                 '0.95x0.45, vias only in the street (positions: field EP_VIAS and Cmts.User)',
                 'WSON NoLead TI DRV masked-street exposed pad', -2.0, 2.0, vias)
    x, pw, pl = 0.975, 0.30, 0.45
    out += line(-0.7, -1.11, 1.0, -1.11, 'F.SilkS', 0.12)
    out += line(-1.0, 1.11, 1.0, 1.11, 'F.SilkS', 0.12)
    out += poly([(-1.0, -1.12), (-1.14, -1.31), (-0.86, -1.31)], 'F.SilkS', 0.12, 'yes')
    out += poly([(-1.45, -1.05), (-1.25, -1.05), (-1.25, -1.25), (1.25, -1.25), (1.25, -1.05), (1.45, -1.05),
                 (1.45, 1.05), (1.25, 1.05), (1.25, 1.25), (-1.25, 1.25), (-1.25, 1.05), (-1.45, 1.05)], 'F.CrtYd', 0.05)
    out += poly([(-0.5, -1), (1, -1), (1, 1), (-1, 1), (-1, -0.5)], 'F.Fab', 0.1)
    for k, (px, py) in enumerate([(-x, -0.65), (-x, 0), (-x, 0.65), (x, 0.65), (x, 0), (x, -0.65)], 1):
        out += smd(k, 'roundrect', px, py, pl, pw, CMP, rr=0.1667)
    out += ep_block(7, 1.0, 1.6, [(0, -0.55, 1.0, 0.5), (0, 0.55, 1.0, 0.5)],
                    [(0, -0.55, 0.95, 0.45), (0, 0.55, 0.95, 0.45)], vias)
    out += footer('${KICAD9_3DMODEL_DIR}/Package_SON.3dshapes/WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm.step')
    return out


# ---------------------------------------------------------------------------------------- TO-252 (AOS)
def to252_aos():
    """AOS PO-00009 rev W, "RECOMMENDED LAND PATTERN": tab land 6.80 MIN (along the leads) x 6.25 MIN, lead
    lands 3.00 MIN x 1.50 MIN, lead pitch 4.572 BSC (+-2.286), tab-land centre to lead-land centre 6.60.
    Leads on the left (-x), tab on the right, pad 1 top-left (gate), pad 3 bottom-left (source), pad 2 = tab
    (drain); the centre lead is cropped on this package.  Origin = centre of the land pattern, which is also
    the centre of the package over all (H 10.03 nom): body edge -2.10, lead tips -5.02, tab tip +5.02
    (consistent with L1 2.921 REF and L3 1.016)."""
    xl, xt = -4.25, 2.35
    out = header(FP_DPAK, 'TO-252 (DPAK) on the Alpha & Omega recommended land pattern, document PO-00009 rev W: tab '
                 'land 6.8x6.25, lead lands 3.0x1.5, pitch 4.572, tab centre to lead centre 6.60. Pad 2 = tab; tab '
                 'paste in 4 apertures (91 %)', 'TO-252 DPAK AOS AOD4185', -4.6, 4.6)
    out += line(-5.75, -3.41, 4.1, -3.41, 'F.SilkS', 0.12)            # long line on the pin-1 side
    out += line(-2.2, 3.41, 4.1, 3.41, 'F.SilkS', 0.12)
    out += rect(-6.0, -3.65, 6.0, 3.65, 'F.CrtYd', 0.05)
    out += rect(-2.1, -3.3, 4.0, 3.3, 'F.Fab', 0.1)                    # body D 6.1 x E 6.6
    out += rect(4.0, -2.67, 5.02, 2.67, 'F.Fab', 0.1)                  # tab b2 5.34, L3 1.02
    for y in (-2.286, 2.286):
        out += rect(-5.02, y - 0.38, -2.1, y + 0.38, 'F.Fab', 0.1)     # leads b 0.76
    out += smd(1, 'roundrect', xl, -2.286, 3.0, 1.5, CMP, rr=0.1)
    out += smd(3, 'roundrect', xl, 2.286, 3.0, 1.5, CMP, rr=0.1)
    out += smd(2, 'rect', xt, 0, 6.8, 6.25, ['F.Cu', 'F.Mask'])
    for dx in (-1, 1):
        for dy in (-1, 1):
            out += smd('', 'rect', xt + dx * 1.775, dy * 1.6375, 3.25, 2.975, ['F.Paste'])
    out += footer('${KICAD9_3DMODEL_DIR}/Package_TO_SOT_SMD.3dshapes/TO-252-2.step', 1.0)
    return out


# ---------------------------------------------------------------------------------------- two-terminal chips
def chip(name, descr, tags, body_l, body_w, pad_x, pad_y, pad_c, silk_y=None, model=None):
    """Two-terminal chip on the manufacturer's land pattern: lands pad_x x pad_y centred at +-pad_c."""
    ext_x, ext_y = pad_c + pad_x / 2, max(pad_y, body_w) / 2
    up = lambda v: math.ceil(v * 100 - 1e-6) / 100
    cx, cy = up(ext_x + 0.25), up(ext_y + 0.25)
    out = header(name, descr, tags, -(cy + 0.85), cy + 0.85)
    if silk_y:
        sx = pad_c - pad_x / 2 - 0.3
        out += line(-sx, -silk_y, sx, -silk_y, 'F.SilkS', 0.12)
        out += line(-sx, silk_y, sx, silk_y, 'F.SilkS', 0.12)
    out += rect(-cx, -cy, cx, cy, 'F.CrtYd', 0.05)
    out += rect(-body_l / 2, -body_w / 2, body_l / 2, body_w / 2, 'F.Fab', 0.1)
    out += smd(1, 'roundrect', -pad_c, 0, pad_x, pad_y, CMP, rr=0.1)
    out += smd(2, 'roundrect', pad_c, 0, pad_x, pad_y, CMP, rr=0.1)
    out += footer(model, 0.4)
    return out


# ---------------------------------------------------------------------------------------- M3 hole
def m3():
    """DFM 6.2 / 3.5: plated hole 3.2 mm (ISO 273 fine), pad 6.0 mm on all layers, no solder mask on the pad,
    keep-out 7.0 mm diameter for a pan head or washer.  One pad, number 1 (net GND in the schematic)."""
    out = (f'(footprint "{FP_M3}"\n\t(version 20241229)\n\t(generator "octo_gen_lib")\n\t(layer "F.Cu")\n'
           f'\t(descr "Mounting hole M3: plated hole 3.2 mm, pad 6.0 mm on all copper layers, mask opening on both '
           f'sides, 7.0 mm keep-out (docs/research/05_jlcpcb_dfm.md 6.2)")\n\t(tags "mounting hole M3 plated")\n')
    out += text_prop('Reference', 'REF**', 0, -4.3, 'F.SilkS', 1.0)
    out += text_prop('Value', FP_M3, 0, 4.3, 'F.Fab', 1.0)
    out += '\t(attr exclude_from_pos_files exclude_from_bom)\n'
    out += circle(0, 0, 3.0, 'Cmts.User', 0.15)
    out += circle(0, 0, 3.5, 'F.CrtYd', 0.05)
    out += circle(0, 0, 3.5, 'B.CrtYd', 0.05)
    out += ('\t(pad "1" thru_hole circle\n\t\t(at 0 0)\n\t\t(size 6 6)\n\t\t(drill 3.2)\n'
            '\t\t(layers "*.Cu" "*.Mask")\n\t\t(zone_connect 2)\n\t)\n')
    out += '\t(embedded_fonts no)\n)\n'
    return out


def footprints():
    fps = {}
    fps[FP_LM] = lm61460()
    fps[FP_LDO] = wson6()
    fps[FP_DPAK] = to252_aos()
    # Bourns SF-1206S "Recommended Pad Layout" (DS-FUSE p.2): gap 2.2 +-0.2, overall 4.7 +-0.3, width 1.65 +-0.15
    # -> lands 1.25 x 1.65 at +-1.725.  Body 3.1 +-0.1 x 1.55 +-0.1, terminations 0.5 +-0.2 (bottom) / 0.5 +-0.3.
    fps[FP_FUSE] = chip(FP_FUSE, 'Bourns SinglFuse SF-1206S slow-blow chip fuse 3.1x1.55 mm on the Bourns recommended '
                        'pad layout: gap 2.2, overall 4.7, width 1.65', 'fuse 1206 Bourns SF-1206S',
                        3.1, 1.55, 1.25, 1.65, 1.725, silk_y=0.9,
                        model='${KICAD9_3DMODEL_DIR}/Fuse.3dshapes/Fuse_1206_3216Metric.step')
    # TDK MPZ2012 "RECOMMENDED LAND PATTERN" (DS-MPZ p.3): lands 0.8 x 1.2, gap 1.0 -> centres +-0.9.
    # Body 2.0 +-0.2 x 1.25 +-0.2 x 0.85 +-0.2, terminals 0.5 +-0.3.
    fps[FP_MPZ] = chip(FP_MPZ, 'TDK MPZ2012 chip bead 2.0x1.25 mm on the TDK recommended land pattern: lands 0.8x1.2, '
                       'gap 1.0', 'ferrite bead 0805 TDK MPZ2012', 2.0, 1.25, 0.8, 1.2, 0.9,
                       model='${KICAD9_3DMODEL_DIR}/Inductor_SMD.3dshapes/L_0805_2012Metric.step')
    fps[FP_M3] = m3()
    return fps


def main():
    PRETTY.mkdir(parents=True, exist_ok=True)
    SYM.write_text(symbols(), encoding='utf-8')
    r = subprocess.run(['kicad-cli', 'sym', 'upgrade', '--force', str(SYM)], capture_output=True, text=True)
    print(f'{SYM.name}: kicad-cli sym upgrade rc={r.returncode} {(r.stdout + r.stderr).strip()}')
    rc = r.returncode
    # Footprints are written in the style of the stock KiCad library (no UUIDs), so regenerating gives
    # byte-identical files; each file is parsed back with pcbnew as a syntax / content check.
    import pcbnew
    for old in PRETTY.glob('*.kicad_mod'):
        old.unlink()
    for name, text in footprints().items():
        (PRETTY / f'{name}.kicad_mod').write_text(text, encoding='utf-8')
        fp = pcbnew.FootprintLoad(str(PRETTY), name)
        ok = fp is not None and fp.GetFPID().GetLibItemName().wx_str() == name
        if not ok:
            print(f'   {name}: FAILED TO LOAD')
            rc = rc or 1
            continue
        nums = sorted({p.GetNumber() for p in fp.Pads() if p.GetNumber()}, key=int)
        print(f'   {name}.kicad_mod: loads in pcbnew, pads {nums[0]}..{nums[-1]} '
              f'({len(nums)} numbers, {len(fp.Pads())} pad objects)')
    return rc


if __name__ == '__main__':
    sys.exit(main())
