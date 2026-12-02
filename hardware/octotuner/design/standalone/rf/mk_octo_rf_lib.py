#!/usr/bin/env python3
"""Generate the RF front-end project library (lib/octo_rf.kicad_sym + lib/octo_rf.pretty).

    cd design && python3 standalone/rf/mk_octo_rf_lib.py

Every dimension below is copied from a manufacturer drawing; the source is named next to it
and the comparison table is in docs/footprints/rf.md.  The files are written as KiCad 9
s-expressions and then re-read with pcbnew (the footprint dump printed at the end is what
KiCad itself sees).  Re-running the script reproduces the same files (deterministic UUIDs).
"""
import subprocess
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESIGN = HERE.parent.parent
sys.path.insert(0, str(DESIGN))
from octo.sexpr import S, Sym, dump                      # noqa: E402  (read-only use of the toolchain)

LIB = DESIGN.parent / 'lib'
PRETTY = LIB / 'octo_rf.pretty'
SYMLIB = LIB / 'octo_rf.kicad_sym'
NS = uuid.UUID('6f63746f-7266-6c69-6200-000000000002')
IN = 25.4                                                # Mini-Circuits drawings are in inches


def uid(*key):
    return str(uuid.uuid5(NS, '/'.join(map(str, key))))


# ------------------------------------------------------------------------------- footprints
class FP:
    def __init__(self, name, descr, tags, attr):
        self.name, self.n = name, 0
        self.t = S('footprint', name, S('version', 20241229), S('generator', 'pcbnew'),
                   S('generator_version', '9.0'), S('layer', 'F.Cu'), S('descr', descr), S('tags', tags))
        self.attr = attr
        self.body = []

    def _u(self):
        self.n += 1
        return S('uuid', uid(self.name, self.n))

    def prop(self, key, val, x, y, layer, hide=False, size=1.0):
        p = S('property', key, val, S('at', x, y, 0), S('layer', layer))
        if hide:
            p.append(S('hide', True))
        p += [self._u(), S('effects', S('font', S('size', size, size), S('thickness', 0.15)))]
        self.t.append(p)

    def line(self, x0, y0, x1, y1, layer, w=None):
        w = w or {'F.SilkS': 0.12, 'F.CrtYd': 0.05}.get(layer, 0.1)
        self.body.append(S('fp_line', S('start', x0, y0), S('end', x1, y1),
                           S('stroke', S('width', w), S('type', Sym('solid'))), S('layer', layer), self._u()))

    def rect(self, x0, y0, x1, y1, layer, w=None):
        w = w or {'F.SilkS': 0.12, 'F.CrtYd': 0.05}.get(layer, 0.1)
        self.body.append(S('fp_rect', S('start', x0, y0), S('end', x1, y1),
                           S('stroke', S('width', w), S('type', Sym('solid'))), S('fill', False),
                           S('layer', layer), self._u()))

    def circle(self, x, y, r, layer, w=0.1, fill=False):
        self.body.append(S('fp_circle', S('center', x, y), S('end', x + r, y),
                           S('stroke', S('width', w), S('type', Sym('solid'))), S('fill', fill),
                           S('layer', layer), self._u()))

    def text(self, txt, x, y, layer, size=1.0, rot=0):
        self.body.append(S('fp_text', Sym('user'), txt, S('at', x, y, rot), S('layer', layer), self._u(),
                           S('effects', S('font', S('size', size, size), S('thickness', 0.15)))))

    def smd(self, num, x, y, w, h, layers=('F.Cu', 'F.Mask', 'F.Paste'), poly=None, solid=False):
        p = S('pad', str(num), Sym('smd'), Sym('custom' if poly else 'rect'), S('at', x, y), S('size', w, h),
              S('layers', *layers))
        if solid:
            p.append(S('zone_connect', 2))
        if poly:
            p.append(S('options', S('clearance', Sym('outline')), S('anchor', Sym('rect'))))
            p.append(S('primitives', S('gr_poly', S('pts', *[S('xy', px - x, py - y) for px, py in poly]),
                                       S('width', 0), S('fill', True))))
        p.append(self._u())
        self.body.append(p)

    def tht(self, num, x, y, dia, drill, layers=('*.Cu', '*.Mask'), solid=False):
        p = S('pad', str(num), Sym('thru_hole'), Sym('circle'), S('at', x, y), S('size', dia, dia),
              S('drill', drill), S('layers', *layers), S('remove_unused_layers', False))
        if solid:
            p.append(S('zone_connect', 2))
        p.append(self._u())
        self.body.append(p)

    def ep_vias(self, vias, copper=None, note=None):
        """Ground-via positions for the layout (ARCHITECTURE S3 / S19): hidden field EP_VIAS "x,y;x,y;..." in mm,
        footprint coordinates, the same format as the octo_tuner / octo_usb / octo_power footprints, plus the
        same picture on Cmts.User (0.45 mm pad and 0.20 mm hole of each via).  ``copper`` = (x0, y0, x1, y1) of
        ground copper the layout has to provide (drawn on Cmts.User, not a pad).  UUID keys are separate from
        the running counter so that adding the field does not renumber the other items."""
        def num(v):
            t = f'{v:.4f}'.rstrip('0').rstrip('.')
            return '0' if t in ('-0', '') else t
        self.t.append(S('property', 'EP_VIAS', ';'.join(f'{num(x)},{num(y)}' for x, y in vias), S('at', 0, 0, 0),
                        S('layer', 'Cmts.User'), S('hide', True), S('uuid', uid(self.name, 'EP_VIAS')),
                        S('effects', S('font', S('size', 0.3, 0.3), S('thickness', 0.045)))))
        extra = []
        for i, (x, y) in enumerate(vias):
            for r in (0.225, 0.1):
                extra.append(S('fp_circle', S('center', x, y), S('end', x + r, y),
                               S('stroke', S('width', 0.05), S('type', Sym('solid'))), S('fill', False),
                               S('layer', 'Cmts.User'), S('uuid', uid(self.name, 'EP_VIAS', i, r))))
        if copper:
            x0, y0, x1, y1 = copper
            extra.append(S('fp_rect', S('start', x0, y0), S('end', x1, y1),
                           S('stroke', S('width', 0.05), S('type', Sym('solid'))), S('fill', False),
                           S('layer', 'Cmts.User'), S('uuid', uid(self.name, 'EP_VIAS', 'copper'))))
        if note:
            extra.append(S('fp_text', Sym('user'), note, S('at', (copper[0] + copper[2]) / 2, copper[3] + 0.35, 0),
                           S('layer', 'Cmts.User'), S('uuid', uid(self.name, 'EP_VIAS', 'note')),
                           S('effects', S('font', S('size', 0.3, 0.3), S('thickness', 0.045)))))
        self.tail = extra

    def write(self):
        t = self.t + [S('attr', Sym(self.attr))] + self.body + getattr(self, 'tail', []) + [S('embedded_fonts', False)]
        PRETTY.mkdir(parents=True, exist_ok=True)
        (PRETTY / f'{self.name}.kicad_mod').write_text(dump(t), encoding='utf-8')


def std_props(fp, ref_y, val_y, datasheet, descr):
    fp.prop('Reference', 'REF**', 0, ref_y, 'F.SilkS')
    fp.prop('Value', fp.name, 0, val_y, 'F.Fab')
    fp.prop('Datasheet', datasheet, 0, 0, 'F.Fab', hide=True, size=1.27)
    fp.prop('Description', descr, 0, 0, 'F.Fab', hide=True, size=1.27)


def chip_inductor(name, descr, ds, gap, overall, width, body_l, body_w, cy_x, cy_y, silk):
    """Two-terminal chip part from the manufacturer's a (gap) / b (overall) / c (width) land figure."""
    pw = (overall - gap) / 2
    cx = (gap + pw) / 2
    fp = FP(name, descr, 'inductor Murata wire-wound RF', 'smd')
    std_props(fp, -(cy_y + 0.75), cy_y + 0.75, ds, descr)
    fp.rect(-body_l / 2, -body_w / 2, body_l / 2, body_w / 2, 'F.Fab')
    fp.rect(-cy_x, -cy_y, cy_x, cy_y, 'F.CrtYd')
    if silk:
        for s in (-1, 1):
            fp.line(-(gap / 2 - 0.2), s * (width / 2 + 0.16), gap / 2 - 0.2, s * (width / 2 + 0.16), 'F.SilkS')
    fp.text('${REFERENCE}', 0, 0, 'F.Fab', size=min(0.8, body_l * 0.25))
    fp.smd(1, -cx, 0, pw, width)
    fp.smd(2, cx, 0, pw, width)
    fp.write()


def footprints():
    # ---- J1  Amphenol RF 531-40047-3 (drawing 531-40047-3 rev L, "recommended PCB footprint") ----
    # holes: centre contact dia 1.19 +-0.08 at (0, 0); four legs dia 2.36 +-0.08 on a 7.62 +-0.08 square.
    # contact pin dia 0.89 +-0.05, legs dia 2.03 typ.  Body 13.34 long x 11.1 wide x 12.17 high, front
    # face 7.78 in front of the contact; thread 3/8-32 UNEF-2A, tip 33.02 from the rear face.
    name = 'F_Amphenol_531-40047-3_Horizontal'
    d = ('F connector, female, right angle, through hole, 75 ohm, Amphenol RF 531-40047-3 (JLCPCB C3174829); '
         'thread axis along -X, 6.6 mm above the board; origin = centre contact')
    fp = FP(name, d, 'F coax connector 75ohm Amphenol 531-40047-3', 'through_hole')
    std_props(fp, -7.3, 7.3, 'https://www.amphenolrf.com/531-40047-3.html', d)
    front, rear, cap, half_w = -7.78, 13.34 - 7.78, 1.52, 11.1 / 2
    barrel_tip, barrel_r = rear - 33.02, 9.525 / 2
    fp.rect(front, -half_w, rear, half_w, 'F.Fab')                         # die-cast body
    fp.line(rear, -half_w, rear + cap, -3.0, 'F.Fab')                      # rear cap, 1.52 max
    fp.line(rear + cap, -3.0, rear + cap, 3.0, 'F.Fab')
    fp.line(rear + cap, 3.0, rear, half_w, 'F.Fab')
    fp.rect(barrel_tip, -barrel_r, front, barrel_r, 'Dwgs.User')           # threaded barrel (off board)
    fp.line(front, -9.0, front, 9.0, 'Cmts.User', 0.15)
    fp.text('body front face = panel inside; PCB edge at or behind this line', front - 0.9, 0, 'Cmts.User',
            size=0.6, rot=90)
    fp.text('${REFERENCE}', 0.9, -1.9, 'F.Fab', size=1.0)
    for s in (-1, 1):                                                      # silk: body sides and rear,
        fp.line(front, s * (half_w + 0.35), rear + 0.35, s * (half_w + 0.35), 'F.SilkS')   # 0.33 clear of the leg pads
    fp.line(rear + 0.35, -(half_w + 0.35), rear + 0.35, half_w + 0.35, 'F.SilkS')
    fp.rect(front, -(half_w + 0.5), rear + cap + 0.5, half_w + 0.5, 'F.CrtYd')
    fp.tht(1, 0, 0, 1.8, 1.19)                                             # centre contact (annulus 0.305)
    for num, (x, y) in zip((2, 3, 4, 5), ((-3.81, -3.81), (-3.81, 3.81), (3.81, 3.81), (3.81, -3.81))):
        fp.tht(num, x, y, 3.4, 2.36)                                       # body legs = shield
    fp.write()

    # ---- GDT1  Bourns 2051-xx-SM (datasheet rev E 09/19, "Recommended Pad Layout") ----
    # pads 1.5 x 4.2, 3.0 between them; body 4.5 +-0.3 x 3.2 +-0.3 x 2.7 +-0.3, end caps 0.5 +-0.1
    name = 'GDT_Bourns_2051-SM_4.5x3.2mm'
    d = 'Gas discharge tube, Bourns 2051-xx-SM, 4.5 x 3.2 x 2.7 mm, land pattern per Bourns datasheet rev E'
    fp = FP(name, d, 'GDT gas discharge tube surge Bourns 2051', 'smd')
    std_props(fp, -3.2, 3.2, 'https://www.bourns.com/docs/Product-Datasheets/2051.pdf', d)
    fp.rect(-2.25, -1.6, 2.25, 1.6, 'F.Fab')
    fp.text('${REFERENCE}', 0, 0, 'F.Fab', size=0.8)
    for s in (-1, 1):
        fp.line(-1.2, s * 1.76, 1.2, s * 1.76, 'F.SilkS')
    fp.rect(-3.25, -2.35, 3.25, 2.35, 'F.CrtYd')
    fp.smd(1, -2.25, 0, 1.5, 4.2)
    fp.smd(2, 2.25, 0, 1.5, 4.2)
    fp.write()

    # ---- U1  Mini-Circuits case style DF782 (SOT-89), land pattern from 98-DF rev G sheet 1 ----
    # pads 1, 3: .028 x .059 in, pitch .059; pad 2: stem .036 wide, 45 deg flare to .075, 45 deg chamfer
    # back to .036 at the far end, overall .210, full width reached .095 from the lead end.
    # Package position on the pattern from PL-313 (drawn, not dimensioned): lead tips 0.55 mm inside
    # the lead end of the pads.  Body 2.44 x 4.50 nominal (A/B, C/D), lead 1.04 (L), tab tip 0.61
    # beyond the body, tab 1.65 wide (P).  Origin = body centre, leads towards -X, pin 1 at -Y,
    # the same orientation as KiCad's Package_TO_SOT_SMD:SOT-89-3.
    x0 = -(2.44 / 2 + 1.04 + 0.55)                       # lead end of the land pattern: -2.81
    pw, pl, pitch = .028 * IN, .059 * IN, .059 * IN
    stem, wide, total, full = .036 * IN / 2, .075 * IN / 2, .210 * IN, .095 * IN
    fl = wide - stem                                     # 45 degrees: run = rise
    poly = [(x0, -stem), (x0 + full - fl, -stem), (x0 + full, -wide), (x0 + total - fl, -wide),
            (x0 + total, -stem), (x0 + total, stem), (x0 + total - fl, wide), (x0 + full, wide),
            (x0 + full - fl, stem), (x0, stem)]
    # Ground vias (ARCHITECTURE S19, S3): NOT footprint pads.  The layout places real 0.45 / 0.20 mm GND vias at
    # the positions of the field EP_VIAS, in ground copper that it pours itself under the solder mask.
    # Positions against Mini-Circuits PL-313 ("7X dia .020 PTH for ground"; drawing origin = lead-side edge of
    # the masked ground copper, which is .010 in clear of lands 1 and 3, i.e. x = -1.3114 + 0.254 = -1.057):
    #   PL-313                                              footprint x, y       EP_VIAS
    #   2 side vias  .041 from that edge, +-.050 off axis   -0.016, +-1.27       0,    +-1.30
    #   2 side vias  .041 + .050,         +-.050            +1.254, +-1.27       1.27, +-1.30
    #   1 end via    .041 + .114,          0                +2.880,  0           2.90,  0
    #   2 end vias   .041 + .100,         +-.100            +2.524, +-2.54       2.90, +-1.30
    # The side vias are 0.03 further out than PL-313 so that the via pad keeps 0.0975 mm of solder mask to the
    # tab-land opening (rule: >= 0.075; with 1.27 it would be 0.0675).  The two outer end vias are drawn in at
    # the tab end (PL-313 has them 1.24 mm further out in a .240 in wide copper flag): closer to the heat and
    # inside a ground window that fits the courtyard.  No position is inside a pasted land.
    VIAS = ((0, -1.3), (0, 1.3), (1.27, -1.3), (1.27, 1.3), (2.9, -1.3), (2.9, 0), (2.9, 1.3))
    GND_CU = (-1.05, -2.30, 3.30, 2.30)                  # masked ground copper window, footprint coordinates
    name = 'SOT-89-3_MiniCircuits_DF782'
    d = ('SOT-89, Mini-Circuits case style DF782 (PGA-103+), land pattern per Mini-Circuits 98-DF rev G; '
         'pad 2 = centre lead + tab. Three lands only. LAYOUT (ARCHITECTURE S19, after Mini-Circuits PL-313): '
         'seven 0.45/0.20 mm GND vias at the positions of the field EP_VIAS (also drawn on Cmts.User), none in a '
         'pasted land; they sit in solder-mask-covered GND copper that the layout pours on F.Cu over at least '
         'x -1.05..+3.30, y -2.30..+2.30 (footprint coordinates), joined solidly to pad 2 and 0.25 mm clear of '
         'lands 1 and 3. The positions are beside and beyond the tab land, not on a pad: place them with net GND.')
    fp = FP(name, d, 'SOT-89 DF782 Mini-Circuits PGA-103+', 'smd')
    std_props(fp, -3.4, 3.4, 'https://www.minicircuits.com/case_style/DF782.pdf', d)
    bx, by = 2.44 / 2, 4.50 / 2
    fp.line(-bx, -by + 0.6, -bx + 0.6, -by, 'F.Fab')                       # body, chamfer at pin 1
    fp.line(-bx + 0.6, -by, bx, -by, 'F.Fab')
    fp.line(bx, -by, bx, by, 'F.Fab')
    fp.line(bx, by, -bx, by, 'F.Fab')
    fp.line(-bx, by, -bx, -by + 0.6, 'F.Fab')
    fp.rect(bx, -0.825, bx + 0.61, 0.825, 'F.Fab')                         # tab
    for y in (-pitch, 0, pitch):
        fp.rect(-bx - 1.04, y - 0.22, -bx, y + 0.22, 'F.Fab')              # leads
    fp.text('${REFERENCE}', 0, 0, 'F.Fab', size=0.8, rot=90)
    for s in (-1, 1):                                                      # silk: body ends
        fp.line(-bx, s * (by + 0.12), bx + 0.12, s * (by + 0.12), 'F.SilkS')
        fp.line(bx + 0.12, s * (by + 0.12), bx + 0.12, s * 1.75, 'F.SilkS')
    fp.line(x0, -by - 0.12, -bx, -by - 0.12, 'F.SilkS')                    # pin-1 mark: line over pad 1
    fp.circle(x0 - 0.35, -pitch, 0.1, 'F.SilkS', w=0.2)                    # and a dot left of pad 1
    fp.rect(x0 - 0.25, -by - 0.25, 3.45, by + 0.25, 'F.CrtYd')             # includes the via / ground window
    fp.smd(1, x0 + pl / 2, -pitch, pl, pw)
    sx = (full - fl) / 2                                                   # anchor = middle of the stem
    fp.smd(2, x0 + sx, 0, 2 * sx, 2 * stem, poly=poly, solid=True)
    fp.smd(3, x0 + pl / 2, pitch, pl, pw)
    fp.ep_vias(VIAS, copper=GND_CU, note='GND copper under mask + 7 GND vias (EP_VIAS): by the layout')
    fp.write()
    stale = PRETTY / 'SOT-89-3_MiniCircuits_DF782_GndVias.kicad_mod'      # S19: the variant with vias as pads is gone
    if stale.exists():
        stale.unlink()

    # ---- Murata wire-wound RF inductors: lands from the reference specifications ----
    chip_inductor('L_Murata_LQW15AN_0402',
                  'Murata LQW15AN_00 wire-wound inductor 1.0x0.5/0.6 mm, land a=0.50 b=1.2 c=0.65 '
                  '(spec JELF243A-0050AE-01, 12.1)',
                  'https://pim.murata.com/asset/pim4/inductor/JELF243A-0050_PDF_INDUCTOR',
                  gap=0.50, overall=1.2, width=0.65, body_l=1.0, body_w=0.6, cy_x=0.85, cy_y=0.5, silk=False)
    chip_inductor('L_Murata_LQW18AN_0603',
                  'Murata LQW18AN_00 wire-wound inductor 1.6x0.8 mm, land a=0.7 b=2.0 c=0.85 '
                  '(spec JELF243A-0024Y-01, 11.1: a 0.6-0.8, b 1.9-2.0, c 0.7-1.0)',
                  'https://www.murata.com/en-global/products/inductor/chip/overview/lineup/lqw',
                  gap=0.7, overall=2.0, width=0.85, body_l=1.6, body_w=0.8, cy_x=1.25, cy_y=0.7, silk=False)
    chip_inductor('L_Murata_LQW2BAS_0805',
                  'Murata LQW2BAS_00 wire-wound inductor 2.09x1.53x1.42 mm, land gap 0.76, overall 2.8, '
                  'width 1.78 (spec JELF243A-0084N-01, 11.1)',
                  'https://www.murata.com/en-global/products/inductor/chip/overview/lineup/lqw',
                  gap=0.76, overall=2.8, width=1.78, body_l=2.09, body_w=1.53, cy_x=1.65, cy_y=1.15, silk=False)


# ---------------------------------------------------------------------------------- symbols
def font(size=1.27):
    return S('effects', S('font', S('size', size, size)))


def prop(key, val, x, y, hide=False, justify=None):
    e = font()
    if justify:
        e.append(S('justify', Sym(justify)))
    if hide:
        e.append(S('hide', True))
    return S('property', key, val, S('at', x, y, 0), e)


def pin(etype, x, y, ang, name, num, hide=False, length=2.54):
    p = S('pin', Sym(etype), Sym('line'), S('at', x, y, ang), S('length', length))
    if hide:
        p.append(S('hide', True))
    p += [S('name', name, font()), S('number', str(num), font())]
    return p


def stroke(w=0.254):
    return S('stroke', S('width', w), S('type', Sym('default')))


def poly(pts, w=0.254, fill='none'):
    return S('polyline', S('pts', *[S('xy', x, y) for x, y in pts]), stroke(w), S('fill', S('type', Sym(fill))))


def symbols():
    out = S('kicad_symbol_lib', S('version', 20241209), S('generator', 'kicad_symbol_editor'),
            S('generator_version', '9.0'))

    # PGA-103+ : pin numbers and names from the Mini-Circuits datasheet rev A page 2 (pin 4 = tab, which
    # is the same lead frame as pin 2; ARCHITECTURE R7: the tab is part of pad 2, so the symbol has 3 pins)
    n = 'PGA-103+'
    out.append(S(
        'symbol', n, S('pin_names', S('offset', 0.762)), S('exclude_from_sim', False), S('in_bom', True),
        S('on_board', True),
        prop('Reference', 'U', -12.7, 6.35, justify='left'),
        prop('Value', n, 2.54, 6.35, justify='left'),
        prop('Footprint', 'octo_rf:SOT-89-3_MiniCircuits_DF782', 0, 0, hide=True),
        prop('Datasheet', 'https://www.minicircuits.com/pdfs/PGA-103+.pdf', 0, 0, hide=True),
        prop('Description', 'E-pHEMT MMIC gain block 0.05-4 GHz, NF 0.5 dB, OIP3 +39 dBm, 5 V 97 mA, SOT-89 '
             '(DF782); pin 3 is RF output and DC supply; pin 2 = centre lead + tab', 0, 0, hide=True),
        prop('ki_keywords', 'LNA amplifier MMIC E-pHEMT SOT-89 Mini-Circuits', 0, 0, hide=True),
        prop('ki_fp_filters', 'SOT?89*', 0, 0, hide=True),
        S('symbol', f'{n}_0_1',
          S('rectangle', S('start', -12.7, 5.08), S('end', 12.7, -7.62), stroke(), S('fill', S('type', Sym('background'))))),
        S('symbol', f'{n}_1_1',
          pin('input', -15.24, 0, 0, 'RF-IN', 1),
          pin('power_in', 0, -10.16, 90, 'GND', 2),
          pin('passive', 15.24, 0, 180, 'RF-OUT&DC-IN', 3)),
        S('embedded_fonts', False)))

    # F connector: pad numbers as in the footprint (1 = centre contact, 2..5 = the four body legs)
    n = 'F_531-40047-3'
    arc1 = S('arc', S('start', -1.778, 0.508), S('mid', 0.2221, 1.8084), S('end', 1.778, 0), stroke(),
             S('fill', S('type', Sym('none'))))
    arc2 = S('arc', S('start', 1.778, 0), S('mid', 0.222, -1.8079), S('end', -1.778, -0.508), stroke(),
             S('fill', S('type', Sym('none'))))
    out.append(S(
        'symbol', n, S('pin_names', S('offset', 1.016), S('hide', True)), S('exclude_from_sim', False),
        S('in_bom', True), S('on_board', True),
        prop('Reference', 'J', 0.254, 3.048),
        prop('Value', n, 0, 5.08),
        prop('Footprint', 'octo_rf:F_Amphenol_531-40047-3_Horizontal', 0, 0, hide=True),
        prop('Datasheet', 'https://www.amphenolrf.com/531-40047-3.html', 0, 0, hide=True),
        prop('Description', 'F connector, female, right angle, through hole, 75 ohm, Amphenol RF 531-40047-3; '
             'pin 1 = centre contact, pins 2-5 = body legs (shield)', 0, 0, hide=True),
        prop('ki_keywords', 'F coaxial connector 75 ohm antenna', 0, 0, hide=True),
        prop('ki_fp_filters', 'F_Amphenol*', 0, 0, hide=True),
        S('symbol', f'{n}_0_1',
          poly([(-2.54, 0), (-0.508, 0)], w=0), arc1, arc2,
          S('circle', S('center', 0, 0), S('radius', 0.508), stroke(0.2032), S('fill', S('type', Sym('none')))),
          poly([(0, -2.54), (0, -1.778)], w=0)),
        S('symbol', f'{n}_1_1',
          pin('passive', -5.08, 0, 0, 'SIG', 1),
          pin('passive', 0, -5.08, 90, 'SHIELD', 2),
          pin('passive', 0, -5.08, 90, 'SHIELD', 3, hide=True),
          pin('passive', 0, -5.08, 90, 'SHIELD', 4, hide=True),
          pin('passive', 0, -5.08, 90, 'SHIELD', 5, hide=True)),
        S('embedded_fonts', False)))
    # Gas discharge tube, two electrodes, pads 1 and 2 (symmetrical part)
    n = 'GDT_2051-SM'
    out.append(S(
        'symbol', n, S('pin_numbers', S('hide', True)), S('pin_names', S('offset', 0), S('hide', True)),
        S('exclude_from_sim', False), S('in_bom', True), S('on_board', True),
        prop('Reference', 'GDT', 3.048, 1.27, justify='left'),
        prop('Value', n, 3.048, -1.27, justify='left'),
        prop('Footprint', 'octo_rf:GDT_Bourns_2051-SM_4.5x3.2mm', 0, 0, hide=True),
        prop('Datasheet', 'https://www.bourns.com/docs/Product-Datasheets/2051.pdf', 0, 0, hide=True),
        prop('Description', 'Gas discharge tube, 2 electrodes, Bourns 2051-xx-SM (symmetrical)', 0, 0, hide=True),
        prop('ki_keywords', 'GDT gas discharge tube surge arrester', 0, 0, hide=True),
        prop('ki_fp_filters', 'GDT*', 0, 0, hide=True),
        S('symbol', f'{n}_0_1',
          S('circle', S('center', 0, 0), S('radius', 2.54), stroke(), S('fill', S('type', Sym('none')))),
          poly([(0, 2.54), (0, 0.635)], w=0), poly([(-1.27, 0.635), (1.27, 0.635)]),
          poly([(0, -2.54), (0, -0.635)], w=0), poly([(-1.27, -0.635), (1.27, -0.635)]),
          S('circle', S('center', 1.524, 0), S('radius', 0.127), stroke(), S('fill', S('type', Sym('outline'))))),
        S('symbol', f'{n}_1_1',
          pin('passive', 0, 3.81, 270, '1', 1, length=1.27),
          pin('passive', 0, -3.81, 90, '2', 2, length=1.27)),
        S('embedded_fonts', False)))
    SYMLIB.write_text(dump(out), encoding='utf-8')
    r = subprocess.run(['kicad-cli', 'sym', 'upgrade', '--force', str(SYMLIB)], capture_output=True, text=True)
    print('kicad-cli sym upgrade:', r.returncode, (r.stdout + r.stderr).strip())


def report():
    import pcbnew
    mm = pcbnew.ToMM
    for f in sorted(PRETTY.glob('*.kicad_mod')):
        fp = pcbnew.FootprintLoad(str(PRETTY), f.stem)
        print(f'{f.stem}: {len(fp.Pads())} pad objects, numbers {sorted({p.GetNumber() for p in fp.Pads()})}')
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            lay = [n for n, l in (('F.Cu', pcbnew.F_Cu), ('B.Cu', pcbnew.B_Cu), ('F.Mask', pcbnew.F_Mask),
                                  ('F.Paste', pcbnew.F_Paste)) if p.IsOnLayer(l)]
            dr = p.GetDrillSize()
            print(f'   pad {p.GetNumber():>2s} centre ({mm(p.GetPosition().x):7.4f},{mm(p.GetPosition().y):7.4f}) '
                  f'bbox x {mm(bb.GetLeft()):7.4f}..{mm(bb.GetRight()):7.4f} y {mm(bb.GetTop()):7.4f}..'
                  f'{mm(bb.GetBottom()):7.4f} drill {mm(dr.x):.2f} {"+".join(lay)}')
        if fp.HasFieldByName('EP_VIAS'):
            check_ep_vias(fp, f.stem)


def _seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return ((px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2) ** 0.5


def check_ep_vias(fp, name, via_pad=0.45, via_hole=0.20, mask_exp=0.025):
    """EP_VIAS against the pads as pcbnew sees them (docs/research/05_jlcpcb_dfm.md 3.6): no via in a pasted land,
    >= 0.075 mm solder mask between the via pad and a land opening, hole edge >= 0.20 mm from a land opening."""
    import pcbnew
    mm = pcbnew.ToMM
    txt = fp.GetFieldByName('EP_VIAS').GetText()
    vias = [tuple(float(v) for v in xy.split(',')) for xy in txt.split(';')]
    lands = []
    for pad in fp.Pads():
        if not pad.IsOnLayer(pcbnew.F_Mask):
            continue
        ps = pcbnew.SHAPE_POLY_SET()
        pad.TransformShapeToPolygon(ps, pcbnew.F_Cu, 0, pcbnew.FromMM(0.001), pcbnew.ERROR_INSIDE)
        o = ps.Outline(0)
        lands.append((pad, [(mm(o.CPoint(i).x), mm(o.CPoint(i).y)) for i in range(o.PointCount())]))
    print(f'   EP_VIAS "{txt}": {len(vias)} positions, via {via_pad}/{via_hole} mm, mask expansion {mask_exp} mm')
    ok = True
    for x, y in vias:
        best = None
        for pad, pts in lands:
            inside = pad.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
            d = min(_seg_dist(x, y, *pts[i], *pts[(i + 1) % len(pts)]) for i in range(len(pts)))
            d = -d if inside else d
            if best is None or d < best[0]:
                best = (d, pad.GetNumber())
        web = best[0] - via_pad / 2 - mask_exp               # solder mask between via pad and land opening
        hole = best[0] - via_hole / 2 - mask_exp             # hole edge to land opening
        good = best[0] > 0 and web >= 0.075 - 1e-9 and hole >= 0.20 - 1e-9
        ok &= good
        print(f'     via ({x:5.2f},{y:5.2f}): nearest land = pad {best[1]}, centre to copper {best[0]:.3f}, '
              f'mask web {web:.3f} (>= 0.075), hole to opening {hole:.3f} (>= 0.20)  {"ok" if good else "FAIL"}')
    print(f'   EP_VIAS check: {"PASS" if ok else "FAIL"} (no position inside a pasted land)')
    if not ok:
        raise SystemExit(f'{name}: EP_VIAS violates the via policy')


if __name__ == '__main__':
    footprints()
    symbols()
    report()
