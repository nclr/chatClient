#!/usr/bin/env python3
"""Generate the tuner-cell project library:

    lib/octo_tuner.kicad_sym          RTL2832U, R860, TLV75533PDRV_NCGND, XTAL_TCXO_3225_4P
    lib/octo_tuner.pretty/*.kicad_mod QFN-48 (RTL2832U), QFN-24 (R860), WSON-6 (TI DRV),
                                      L_Murata_LQW15AN_0402, L_Murata_LQW18AN_0603

    python3 design/standalone/tuner/tools/gen_lib.py
        # writes both; the symbol library is re-saved by "kicad-cli sym upgrade" (canonical KiCad 9 form,
        # deterministic), every footprint is parsed back with pcbnew.  Output is byte-identical on re-runs.
        # NOTE: all *.kicad_mod in lib/octo_tuner.pretty are replaced - this script is the source of that library.

Every number in this file is traceable:
  RTK-DS  docs/datasheets/RTL2832U_datasheet_v1.4.pdf   Fig. 2 (p.4), Table 1 (p.5-6), section 14 (p.45-46)
  RAF-DS  docs/datasheets/R820T_datasheet.pdf            Fig. 2-1 / Table 2-1 (p.13-14), Fig. 5-1 (p.22)
  TI-DRV  docs/datasheets/TLV755P_C2861750.pdf           p.3 (pins), DRV0006A outline / land / stencil (p.34-36)
  HCI-X   docs/datasheets/XC32M4-28.800-F18JJHPL_C3034369.pdf, HCI-T 8132S-Y28.800NN33DT_C52954961.pdf
  DFM     docs/research/05_jlcpcb_dfm.md section 3.5 / 3.6 (exposed-pad policy), 1.3 (hole rules)
The comparison tables are in docs/footprints/tuner.md; tools/fpdump.py and tools/fpverify.py read the
generated files back through pcbnew / Gerber export to prove the numbers.

Exposed-pad policy (DFM 3.6): full-size copper land, covered by solder mask except for windows separated by
0.60 mm masked streets; one paste aperture per window; vias (0.45/0.20 mm) ONLY in the streets.
The vias are NOT pads of the footprint: the binding rule file (DFM 3.3) demands hole >= 0.30 mm and
annulus >= 0.20 mm for through-hole *pads* and 0.45 mm hole-to-hole for pads, so a 0.20 mm thermal-via pad
would fail DRC.  The via positions are therefore (a) drawn on Cmts.User and (b) stored in the hidden
footprint field EP_VIAS ("x,y;x,y;..." in mm, footprint coordinates) for the layout step to place real vias.
"""
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]                     # hardware/octotuner
LIB = PROJECT / 'lib'
SYM = LIB / 'octo_tuner.kicad_sym'
PRETTY = LIB / 'octo_tuner.pretty'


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
    top = 2.54 * (rows // 2)                  # y of the first pin row (on the 1.27 mm grid)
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

# ---- RTL2832U: number, name, type.  Names = RTK-DS Table 1 (p.5-6); numbers = Table 1 and Fig. 2 (p.4).
# Type mapping from the RTK-DS type column: I -> input, O -> output, OD -> open_collector,
# I/OD and I/O -> bidirectional, Tri (GPIO, also sampled as straps) -> bidirectional, PS/GND -> power_in.
# Exceptions (documented in docs/footprints/tuner.md): VCMI and R12K are listed "I" but are a decoupled
# reference node and a bias-resistor node -> passive.  Pin 49 = exposed pad = the only digital ground.
RTL_L = [
    ('14', 'VDD3', 'power_in'), ('33', 'VDD3', 'power_in'), ('43', 'VDDA33', 'power_in'),
    ('25', 'SW_VDD3', 'power_in'), ('26', 'SW_VDD3', 'power_in'), G,
    ('12', 'VDD1', 'power_in'), ('20', 'VDD1', 'power_in'), ('28', 'VDD1', 'power_in'), ('34', 'VDD1', 'power_in'),
    ('44', 'VDDA', 'power_in'), ('47', 'VDDA', 'power_in'), ('7', 'VDDPLL', 'power_in'), ('42', 'UVDDA', 'power_in'), G,
    ('27', 'ENSWREG', 'input'), ('23', 'FB', 'input'), G,
    ('1', 'VIP', 'input'), ('2', 'VIN', 'input'), ('4', 'VQP', 'input'), ('5', 'VQN', 'input'),
    ('6', 'VINR', 'input'), ('46', 'VCMI', 'passive'), ('48', 'R12K', 'passive'), G,
    ('11', 'XI', 'input'), G,
    ('38', 'IRRC', 'input'),
]
RTL_R = [
    ('24', 'REG_OUT', 'output'), G,
    ('10', 'XO', 'output'), ('9', 'TP_CKO', 'bidirectional'), G,
    ('40', 'HSDP', 'bidirectional'), ('41', 'HSDM', 'bidirectional'), G,
    ('16', 'I2C_SCLT', 'open_collector'), ('17', 'I2C_SDAT', 'bidirectional'),
    ('18', 'I2C_SCL', 'open_collector'), ('19', 'I2C_SDA', 'bidirectional'), G,
    ('13', 'AGC_IF', 'open_collector'), ('15', 'AGC_RF', 'open_collector'), ('35', 'M_ERR', 'output'), G,
    ('37', 'GPIO0', 'bidirectional'), ('32', 'GPIO1', 'bidirectional'), ('31', 'GPIO2', 'bidirectional'),
    ('36', 'GPIO3', 'bidirectional'), ('30', 'GPIO4', 'bidirectional'), ('29', 'GPIO5', 'bidirectional'),
    ('22', 'GPIO6', 'bidirectional'), ('21', 'GPIO7', 'bidirectional'), G,
    ('3', 'GNDA', 'power_in'), ('45', 'GNDA', 'power_in'), ('8', 'GNDPLL', 'power_in'),
    ('39', 'SEGND', 'power_in'), ('49', 'EP', 'power_in'),
]

# ---- R860 / R820T2: names and numbers = RAF-DS Table 2-1 and Fig. 2-1 (p.13-14, document is for the R820T;
# the R860 pinout is vendor-asserted identical, ARCHITECTURE ruling T10).  Pad "0" of RAF-DS = pin 25 here.
R860_L = [
    ('2', 'VCC', 'power_in'), ('11', 'VCC', 'power_in'), ('18', 'VCC', 'power_in'), ('23', 'VCC', 'power_in'), G,
    ('24', 'RF_In', 'input'), G,
    ('8', 'Xtal_I', 'input'), G,
    ('6', 'SCL', 'input'), ('7', 'SDA', 'bidirectional'), ('14', 'IF_AGC', 'input'), G,
    ('22', 'TF1P', 'passive'), ('20', 'TF2P', 'passive'), ('21', 'TF1N', 'passive'), ('19', 'TF2N', 'passive'),
]
R860_R = [
    ('17', 'VDD_PLL', 'power_out'), G,
    ('3', 'LT', 'output'), G,
    ('9', 'Xtal_O', 'output'), ('10', 'CLK_Out', 'output'), G,
    ('13', 'IF_P', 'output'), ('12', 'IF_N', 'output'), G,
    ('15', 'CP', 'passive'), ('4', 'Det1', 'passive'), ('5', 'Det2', 'passive'), G,
    ('1', 'NC', 'no_connect'), G,
    ('16', 'GND', 'power_in'), ('25', 'EP', 'power_in'),
]

# ---- TLV75533PDRV: TI-DRV p.3.  Unlike the stock KiCad symbol, pins 2 and 5 ("NC = no internal connection")
# are passive, so they can be tied to GND as docs/research/04_power.md 5.2.1 specifies, and the thermal pad
# is its own visible pin 7.
LDO_L = [('6', 'IN', 'power_in'), ('4', 'EN', 'input'), G, ('2', 'NC', 'passive'), ('5', 'NC', 'passive')]
LDO_R = [('1', 'OUT', 'power_out'), G, G, ('3', 'GND', 'power_in'), ('7', 'EP', 'passive')]

# ---- 3225 4-pad site that takes the crystal (HCI-X: 1/3 crystal, 2/4 lid) or the TCXO (HCI-T: 1 GND or NC,
# 2 GND, 3 output, 4 VCC).  All four pins separate and passive (stock Device:Crystal_GND24 stacks 2 and 4).
XTAL_L = [('1', 'X1', 'passive'), ('2', 'GND', 'passive')]
XTAL_R = [('3', 'X2_OUT', 'passive'), ('4', 'LID_VCC', 'passive')]

FP_RTL = 'QFN-48-1EP_6x6mm_P0.4mm_EP4.3x4.3mm_MaskedStreets'
FP_R860 = 'QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm_MaskedStreets'
FP_LDO = 'WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm_TI-DRV_MaskedStreet'


def symbols():
    out = '(kicad_symbol_lib\n\t(version 20241209)\n\t(generator "kicad_symbol_editor")\n\t(generator_version "9.0")\n'
    out += box_symbol('R860', 'U', 'R860', f'octo_tuner:{FP_R860}', '',
                      'Rafael Micro R860 / R820T2 / R820T silicon TV tuner 42-1002 MHz, QFN-24 4x4 mm, exposed pad = GND',
                      'tuner DVB-T R820T R820T2 R860', 'QFN*24*4x4mm*P0.5mm*', 12.7, R860_L, R860_R)
    out += box_symbol('RTL2832U', 'U', 'RTL2832U', f'octo_tuner:{FP_RTL}', '',
                      'Realtek RTL2832U DVB-T COFDM demodulator + USB 2.0 HS, QFN-48 6x6 mm 0.4 mm pitch, '
                      'exposed pad = digital ground',
                      'DVB-T demodulator USB RTL-SDR', 'QFN*48*6x6mm*P0.4mm*', 15.24, RTL_L, RTL_R)
    out += box_symbol('TLV75533PDRV_NCGND', 'U', 'TLV75533P', f'octo_tuner:{FP_LDO}',
                      'http://www.ti.com/lit/ds/symlink/tlv755p.pdf',
                      'TI TLV75533PDRV 500 mA LDO 3.3 V, WSON-6 2x2 mm (DRV); NC pins 2 and 5 drawn passive so they '
                      'can be tied to GND; thermal pad = pin 7',
                      'LDO regulator fixed 3.3V', 'WSON*6*2x2mm*P0.65mm*', 7.62, LDO_L, LDO_R)
    out += box_symbol('XTAL_TCXO_3225_4P', 'Y', '28.8MHz', 'Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm', '',
                      '3225 four-pad site: crystal (pads 1 and 3 crystal, 2 and 4 lid) or TCXO '
                      '(1 GND/NC, 2 GND, 3 output, 4 VCC); all four pads are separate pins',
                      'crystal TCXO 3225', 'Crystal*3225*4Pin*', 7.62, XTAL_L, XTAL_R)
    out += ')\n'
    return out


# ==================================================================================== footprints
def smd(num, shape, x, y, sx, sy, layers, extra=''):
    rr = '\n\t\t(roundrect_rratio 0.25)' if shape == 'roundrect' else ''
    ls = ' '.join(f'"{l}"' for l in layers)
    return (f'\t(pad "{num}" smd {shape}\n\t\t(at {f(x)} {f(y)})\n\t\t(size {f(sx)} {f(sy)}){extra}\n'
            f'\t\t(layers {ls}){rr}\n\t)\n')


def line(x1, y1, x2, y2, layer, w):
    return (f'\t(fp_line\n\t\t(start {f(x1)} {f(y1)})\n\t\t(end {f(x2)} {f(y2)})\n\t\t(stroke\n\t\t\t(width {f(w)})\n'
            f'\t\t\t(type solid)\n\t\t)\n\t\t(layer "{layer}")\n\t)\n')


def poly(pts, layer, w, fill='no'):
    p = ' '.join(f'(xy {f(x)} {f(y)})' for x, y in pts)
    return (f'\t(fp_poly\n\t\t(pts\n\t\t\t{p}\n\t\t)\n\t\t(stroke\n\t\t\t(width {f(w)})\n\t\t\t(type solid)\n\t\t)\n'
            f'\t\t(fill {fill})\n\t\t(layer "{layer}")\n\t)\n')


def circle(x, y, r, layer, w):
    return (f'\t(fp_circle\n\t\t(center {f(x)} {f(y)})\n\t\t(end {f(x + r)} {f(y)})\n\t\t(stroke\n\t\t\t(width {f(w)})\n'
            f'\t\t\t(type solid)\n\t\t)\n\t\t(fill no)\n\t\t(layer "{layer}")\n\t)\n')


def text_prop(name, value, x, y, layer, size=1.0, hide=False):
    h = '\n\t\t(hide yes)' if hide else ''
    return (f'\t(property "{name}" "{value}"\n\t\t(at {f(x)} {f(y)} 0)\n\t\t(layer "{layer}"){h}\n\t\t(effects\n'
            f'\t\t\t(font\n\t\t\t\t(size {f(size)} {f(size)})\n\t\t\t\t(thickness {f(size * 0.15)})\n\t\t\t)\n\t\t)\n\t)\n')


def header(name, descr, tags, ref_y, val_y, vias, tsize=1.0):
    out = (f'(footprint "{name}"\n\t(version 20241229)\n\t(generator "octo_gen_lib")\n\t(layer "F.Cu")\n'
           f'\t(descr "{descr}")\n\t(tags "{tags}")\n')
    out += text_prop('Reference', 'REF**', 0, ref_y, 'F.SilkS', tsize)
    out += text_prop('Value', name, 0, val_y, 'F.Fab', tsize)
    out += text_prop('EP_VIAS', ';'.join(f'{f(x)},{f(y)}' for x, y in vias), 0, 0, 'Cmts.User', 0.3, hide=True)
    out += '\t(attr smd)\n'
    return out


def footer(model):
    t = ('\t(fp_text user "${REFERENCE}"\n\t\t(at 0 0 0)\n\t\t(layer "F.Fab")\n\t\t(effects\n\t\t\t(font\n'
         '\t\t\t\t(size 0.5 0.5)\n\t\t\t\t(thickness 0.08)\n\t\t\t)\n\t\t)\n\t)\n\t(embedded_fonts no)\n')
    t += (f'\t(model "{model}"\n\t\t(offset\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n'
          f'\t\t(rotate\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t)\n)\n')
    return t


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


def qfn(name, descr, n, pitch, body, pad_l, pad_w, pad_c, ep, street, paste, via_arm, model):
    """Square QFN, n pads per side, pin 1 top-left, counter-clockwise (KiCad / JEDEC top view)."""
    npad = 4 * n
    win = (ep - street) / 2
    c = street / 2 + win / 2
    quad = [(sx * c, sy * c) for sx in (-1, 1) for sy in (-1, 1)]
    vias = [(0, 0)] + [(sx * d, 0) for d in via_arm for sx in (-1, 1)] + [(0, sy * d) for d in via_arm for sy in (-1, 1)]
    b = body / 2
    ext = pad_c + pad_l / 2                    # outer end of the lands
    first = (n - 1) / 2 * pitch                # |offset| of the first pad of a side
    out = header(name, descr, 'QFN NoLead masked-street exposed pad', -(ext + 0.95), ext + 0.95, vias)
    # silkscreen: four corners + filled pin-1 triangle outside pad 1 (visible with the part fitted)
    s = b + 0.11
    e = first + pad_w / 2 + 0.26
    for sx in (-1, 1):
        for sy in (-1, 1):
            out += line(sx * s, sy * s, sx * e, sy * s, 'F.SilkS', 0.12)
            out += line(sx * s, sy * s, sx * s, sy * e, 'F.SilkS', 0.12)
    tx = -(ext + 0.26)
    out += poly([(tx, -first), (tx - 0.33, -first + 0.24), (tx - 0.33, -first - 0.24)], 'F.SilkS', 0.12, 'yes')
    # courtyard: 0.25 mm beyond lands and body, stepped at the corners
    up = lambda v: math.ceil(v * 100 - 1e-6) / 100          # courtyard on a 0.01 mm grid, rounded outwards
    co, ci, cc = up(ext + 0.25), up(b + 0.25), up(first + pad_w / 2 + 0.25)
    out += poly([(-co, -cc), (-ci, -cc), (-ci, -ci), (-cc, -ci), (-cc, -co), (cc, -co), (cc, -ci), (ci, -ci),
                 (ci, -cc), (co, -cc), (co, cc), (ci, cc), (ci, ci), (cc, ci), (cc, co), (-cc, co), (-cc, ci),
                 (-ci, ci), (-ci, cc), (-co, cc)], 'F.CrtYd', 0.05)
    # fabrication outline with pin-1 chamfer
    ch = min(1.0, body / 4)
    out += poly([(-b + ch, -b), (b, -b), (b, b), (-b, b), (-b, -b + ch)], 'F.Fab', 0.1)
    # signal lands
    k = 0
    for i in range(n):
        k += 1
        out += smd(k, 'roundrect', -pad_c, -first + i * pitch, pad_l, pad_w, ['F.Cu', 'F.Mask', 'F.Paste'])
    for i in range(n):
        k += 1
        out += smd(k, 'roundrect', -first + i * pitch, pad_c, pad_w, pad_l, ['F.Cu', 'F.Mask', 'F.Paste'])
    for i in range(n):
        k += 1
        out += smd(k, 'roundrect', pad_c, first - i * pitch, pad_l, pad_w, ['F.Cu', 'F.Mask', 'F.Paste'])
    for i in range(n):
        k += 1
        out += smd(k, 'roundrect', first - i * pitch, -pad_c, pad_w, pad_l, ['F.Cu', 'F.Mask', 'F.Paste'])
    out += ep_block(npad + 1, ep, ep, [(x, y, win, win) for x, y in quad], [(x, y, paste, paste) for x, y in quad], vias)
    out += footer(model)
    return out


def wson6():
    """TI DRV0006A (TI-DRV p.34-36): body 2.0 x 2.0, pitch 0.65, lands 6 x 0.45 x 0.30 on a 1.95 mm span,
    thermal pad 1.0 x 1.6.  EP per DFM 3.6 scaled to the small pad: ONE 0.60 mm masked street across the
    middle, two windows 1.0 x 0.5, paste 0.95 x 0.45 each (53 %), two vias in the street."""
    name = FP_LDO
    vias = [(-0.25, 0), (0.25, 0)]
    out = header(name, 'WSON-6 2x2 mm P0.65 mm, TI DRV0006A land pattern (TLV755P datasheet), thermal pad 1.0x1.6 mm with '
                 'one 0.6 mm solder-mask street: 2 windows 1.0x0.5, paste 0.95x0.45, vias only in the street '
                 '(positions: field EP_VIAS and Cmts.User)', 'WSON NoLead TI DRV masked-street exposed pad',
                 -2.0, 2.0, vias)
    x, pw, pl = 0.975, 0.30, 0.45
    out += line(-0.7, -1.11, 1.0, -1.11, 'F.SilkS', 0.12)
    out += line(-1.0, 1.11, 1.0, 1.11, 'F.SilkS', 0.12)
    out += poly([(-1.0, -1.12), (-1.14, -1.31), (-0.86, -1.31)], 'F.SilkS', 0.12, 'yes')
    out += poly([(-1.45, -1.05), (-1.25, -1.05), (-1.25, -1.25), (1.25, -1.25), (1.25, -1.05), (1.45, -1.05),
                 (1.45, 1.05), (1.25, 1.05), (1.25, 1.25), (-1.25, 1.25), (-1.25, 1.05), (-1.45, 1.05)], 'F.CrtYd', 0.05)
    out += poly([(-0.5, -1), (1, -1), (1, 1), (-1, 1), (-1, -0.5)], 'F.Fab', 0.1)
    rr = '\n\t\t(roundrect_rratio 0.1667)'
    for k, (px, py) in enumerate([(-x, -0.65), (-x, 0), (-x, 0.65), (x, 0.65), (x, 0), (x, -0.65)], 1):
        out += (f'\t(pad "{k}" smd roundrect\n\t\t(at {f(px)} {f(py)})\n\t\t(size {f(pl)} {f(pw)})\n'
                f'\t\t(layers "F.Cu" "F.Mask" "F.Paste"){rr}\n\t)\n')
    out += ep_block(7, 1.0, 1.6, [(0, -0.55, 1.0, 0.5), (0, 0.55, 1.0, 0.5)],
                    [(0, -0.55, 0.95, 0.45), (0, 0.55, 0.95, 0.45)], vias)
    out += footer('${KICAD9_3DMODEL_DIR}/Package_SON.3dshapes/WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm.step')
    return name, out


def chip_l(name, descr, body_l, body_w, pad_x, pad_y, pad_c, cy_x, cy_y, silk):
    """Two-terminal Murata wire-wound chip inductor on Murata's own land pattern (a = gap, b = overall,
    c = width).  Same name and pad geometry as the RF front end's octo_rf footprint of that name, so one
    C-number has one footprint board-wide (the BOM check compares footprint names)."""
    out = (f'(footprint "{name}"\n\t(version 20241229)\n\t(generator "octo_gen_lib")\n\t(layer "F.Cu")\n'
           f'\t(descr "{descr}")\n\t(tags "inductor Murata wire-wound RF")\n')
    out += text_prop('Reference', 'REF**', 0, -(cy_y + 0.75), 'F.SilkS', 1.0)
    out += text_prop('Value', name, 0, cy_y + 0.75, 'F.Fab', 1.0)
    out += '\t(attr smd)\n'
    if silk:
        out += line(-0.15, -silk, 0.15, -silk, 'F.SilkS', 0.12)
        out += line(-0.15, silk, 0.15, silk, 'F.SilkS', 0.12)
    out += poly([(-cy_x, -cy_y), (cy_x, -cy_y), (cy_x, cy_y), (-cy_x, cy_y)], 'F.CrtYd', 0.05)
    out += poly([(-body_l / 2, -body_w / 2), (body_l / 2, -body_w / 2), (body_l / 2, body_w / 2),
                 (-body_l / 2, body_w / 2)], 'F.Fab', 0.1)
    out += smd(1, 'rect', -pad_c, 0, pad_x, pad_y, ['F.Cu', 'F.Mask', 'F.Paste'])
    out += smd(2, 'rect', pad_c, 0, pad_x, pad_y, ['F.Cu', 'F.Mask', 'F.Paste'])
    out += ('\t(fp_text user "${REFERENCE}"\n\t\t(at 0 0 0)\n\t\t(layer "F.Fab")\n\t\t(effects\n\t\t\t(font\n'
            '\t\t\t\t(size 0.25 0.25)\n\t\t\t\t(thickness 0.04)\n\t\t\t)\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n')
    return out


FP_L0402 = 'L_Murata_LQW15AN_0402'
FP_L0603 = 'L_Murata_LQW18AN_0603'


def footprints():
    fps = {}
    # Murata LQW15AN_00 reference spec JELF243A-0050 section 11.1: a 0.50, b 1.2, c 0.65; body 1.0 x 0.6 (1N5..23N)
    fps[FP_L0402] = chip_l(FP_L0402, 'Murata LQW15AN_00 wire-wound inductor 1.0x0.6 mm, Murata land pattern a=0.50 b=1.2 '
                           'c=0.65 (reference spec JELF243A-0050, 11.1)', 1.0, 0.6, 0.35, 0.65, 0.425, 0.85, 0.5, 0)
    # Murata LQW18AN_00 reference spec JELF243A-0024 section 11.1: a 0.6-0.8, b 1.9-2.0, c 0.7-1.0; body 1.6 x 0.8
    fps[FP_L0603] = chip_l(FP_L0603, 'Murata LQW18AN_00 wire-wound inductor 1.6x0.8 mm, Murata land pattern a=0.70 b=2.0 '
                           'c=0.85 (reference spec JELF243A-0024: a 0.6-0.8, b 1.9-2.0, c 0.7-1.0)',
                           1.6, 0.8, 0.65, 0.85, 0.675, 1.25, 0.7, 0.585)
    fps[FP_RTL] = qfn(
        FP_RTL, 'RTL2832U QFN-48 6x6 mm P0.4 mm (JEDEC MO-220; Realtek datasheet rev 1.4 section 14: b 0.15/0.20/0.25, '
        'L 0.30/0.40/0.50, D2=E2 4.05/4.30/4.55). Exposed pad 4.3 mm: copper land under mask, 0.6 mm masked cross, '
        '4 windows 1.85 mm, paste 4 x 1.65 mm (59 %), 9 vias only in the cross (positions: field EP_VIAS and Cmts.User)',
        n=12, pitch=0.4, body=6.0, pad_l=0.8, pad_w=0.2, pad_c=2.95, ep=4.3, street=0.6, paste=1.65,
        via_arm=(0.8, 1.6),
        model='${KICAD9_3DMODEL_DIR}/Package_DFN_QFN.3dshapes/QFN-48-1EP_6x6mm_P0.4mm_EP4.3x4.3mm.step')
    fps[FP_R860] = qfn(
        FP_R860, 'R860 / R820T2 QFN-24 4x4 mm P0.5 mm (JEDEC MO-220; Rafael R820T datasheet Fig. 5-1: b 0.18/0.25/0.30, '
        'L 0.35/0.40/0.45, D2=E2 2.60/2.70/2.75). Exposed pad 2.7 mm: copper land under mask, 0.6 mm masked cross, '
        '4 windows 1.05 mm, paste 4 x 1.00 mm (55 %), 5 vias only in the cross (positions: field EP_VIAS and Cmts.User)',
        n=6, pitch=0.5, body=4.0, pad_l=0.825, pad_w=0.25, pad_c=1.9625, ep=2.7, street=0.6, paste=1.0,
        via_arm=(0.825,),
        model='${KICAD9_3DMODEL_DIR}/Package_DFN_QFN.3dshapes/QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm.step')
    n, t = wson6()
    fps[n] = t
    return fps


def main():
    PRETTY.mkdir(parents=True, exist_ok=True)
    SYM.write_text(symbols(), encoding='utf-8')
    r = subprocess.run(['kicad-cli', 'sym', 'upgrade', '--force', str(SYM)], capture_output=True, text=True)
    print(f'{SYM.name}: kicad-cli sym upgrade rc={r.returncode} {(r.stdout + r.stderr).strip()}')
    rc = r.returncode
    # Footprints are written in the style of the stock KiCad library (no UUIDs), so regenerating gives
    # byte-identical files.  They are NOT passed through "kicad-cli fp upgrade" (it stamps fresh random
    # UUIDs on every run); instead each file is parsed back with pcbnew as a syntax / content check.
    import pcbnew
    for old in PRETTY.glob('*.kicad_mod'):
        old.unlink()
    for name, text in footprints().items():
        (PRETTY / f'{name}.kicad_mod').write_text(text, encoding='utf-8')
        fp = pcbnew.FootprintLoad(str(PRETTY), name)
        ok = fp is not None and fp.GetFPID().GetLibItemName().wx_str() == name
        nums = sorted({p.GetNumber() for p in fp.Pads() if p.GetNumber()}, key=int) if ok else []
        print(f'   {name}.kicad_mod: {"loads in pcbnew" if ok else "FAILED TO LOAD"}, pads {nums[0]}..{nums[-1]} '
              f'({len(nums)} numbers, {len(fp.Pads())} pad objects)' if ok else f'   {name}: FAILED')
        rc = rc or (0 if ok else 1)
    return rc


if __name__ == '__main__':
    sys.exit(main())
