"""The proof run:  python3 -m octopcb.build demo   (from design/pcb)

1. demo/layout.py -> demo/out/demo.kicad_pcb, zone fill, DRC with the real rule file and schematic
   parity, statistics, images.  Must be clean.
2. NEGATIVE test on a copy (demo/out/negative.kicad_pcb): planted violations, each of which DRC
   must report.  The step passes only if every planted violation is found.  Two more copies:
   negative_b1 (edges of the pin-escape zones, ruling B1) and negative_v (rulings V1 - V4 and V11,
   checked by "build stats": a planted fault and a clean case at the limit for each).
"""
import json
import math
import re
import shutil
from pathlib import Path

import pcbnew

from octopcb import build, drc, geom, stats
from octopcb.ctx import Block
from octopcb.pcb import Board, FROM_MM

HERE = Path(__file__).resolve().parent
OUT = HERE / 'out'
BOARD = OUT / 'demo.kicad_pcb'
NEG = OUT / 'negative.kicad_pcb'


def pour_gaps(path):
    """Ruling L3 on the clean board: the L1 GND pour as filled keeps >= 0.40 mm from every RF75 / RF50
    / USB90 track, but only the class clearance (0.15 mm) from their PADS - pads are not tracks.
    Returns (ok, text)."""
    board = Board.load(path, seed='pour-gaps')
    b = board.b
    fill = pcbnew.SHAPE_POLY_SET()
    for z in b.Zones():
        if not z.GetIsRuleArea() and str(z.GetNetname()) == 'GND' and z.IsOnLayer(pcbnew.F_Cu) and z.IsFilled():
            fill.Append(z.GetFilledPolysList(pcbnew.F_Cu))
    def gap_seg(a, c, hw):
        return math.sqrt(fill.SquaredDistanceToSeg(pcbnew.SEG(a, c))) / 1e6 - hw
    trk, pad = {}, {}
    for t in b.GetTracks():
        n = str(t.GetNetname())
        if t.GetClass() == 'PCB_TRACK' and t.GetLayer() == pcbnew.F_Cu and board.netclass(n) in ('RF75', 'RF50', 'USB90'):
            g = gap_seg(t.GetStart(), t.GetEnd(), pcbnew.ToMM(t.GetWidth()) / 2)
            trk[n] = min(trk.get(n, 9.9), g)
    for fp in b.GetFootprints():
        for pd in fp.Pads():
            n = str(pd.GetNetname())
            if n and board.netclass(n) in ('USB90', 'RF75') and pd.IsOnLayer(pcbnew.F_Cu):
                ps = pcbnew.SHAPE_POLY_SET()
                pd.TransformShapeToPolygon(ps, pcbnew.F_Cu, 0, FROM_MM(0.001), pcbnew.ERROR_INSIDE)
                o = ps.Outline(0)
                g = min(gap_seg(o.CPoint(i), o.CPoint((i + 1) % o.PointCount()), 0.0) for i in range(o.PointCount()))
                pad[f'{fp.GetReference()}.{pd.GetNumber()}'] = g
    tmin = min(trk.values()) if trk else None
    pmin = min(pad.values()) if pad else None
    ok = tmin is not None and tmin >= 0.40 - 0.002 and pmin is not None and pmin < 0.40 - 0.05
    txt = (f"pour gaps (L1 GND fill, ruling L3): to RF75 / USB90 tracks min {tmin:.3f} mm (rule 0.40) over "
           f"{len(trk)} nets; to RF75 / USB90 pads min {pmin:.3f} mm (pads keep the class clearance 0.15) over "
           f"{len(pad)} pads -> {'PASS' if ok else 'FAIL'}")
    return ok, txt


def positive(details=20):
    ok = build.do_layout(BOARD, HERE / 'layout.py')
    ok &= build.do_fill(BOARD)
    ok &= build.do_drc(BOARD, details=details)
    ok &= build.do_stats(BOARD)
    g_ok, g_txt = pour_gaps(BOARD)
    print(g_txt)
    ok &= g_ok
    lay = build.load_layout(HERE / 'layout.py')
    build.do_render(BOARD, OUT / 'render', zooms=lay.ZOOMS)
    return ok


def plant():
    """Copy the clean board and plant the violations.  Returns the list of expectations:
    (label, DRC section or 'stats', violation type, text - or tuple of texts - that must appear in
    one entry)."""
    for suffix in ('.kicad_pcb', '.kicad_pro', '.kicad_dru', '.layout.json'):
        shutil.copy(BOARD.with_suffix(suffix), NEG.with_suffix(suffix))
    board = Board.load(NEG, seed='negative')
    blk = Block(board, 'negative')                      # identity frame: local = board coordinates
    expect = []
    # 1. clearance: a 0.20 mm IRRC_T1 track 0.10 mm beside the 0.50 mm VMID link on L4 (needs 0.20)
    blk.track('IRRC_T1', [(98.45, 45.0), (98.45, 50.0)], 0.20, layer='B.Cu')
    expect.append(('clearance 0.10 mm between IRRC_T1 and VMID on B.Cu', 'violations', 'clearance',
                   ('Track [IRRC_T1] on B.Cu', 'Track [VMID]', 'actual 0.1000')))
    # 2. RF75 track of the wrong width (0.20 mm) on top of the first 3 mm of the RF line
    a = Block(board, 'neg_rf', origin=(40.0, 46.0))
    p = a.pad('R11', 2)
    a.track('RF_T1', [p.xy, (p.x + 3.0, p.y)], 0.20)
    expect.append(('RF_T1 drawn 0.20 mm wide (rule "RF75 width on L1")', 'violations', 'track_width', 'RF75 width on L1'))
    # 3. an RF75 track on the wrong layer
    a.track('RF_T1', [(p.x + 1.0, p.y), (p.x + 2.0, p.y)], 0.14, layer='B.Cu')
    expect.append(('RF_T1 segment on B.Cu (rule "RF75 only on L1")', 'violations', 'items_not_allowed', 'RF75 only on L1'))
    # 4. intra-pair skew: 0.40 mm of extra track on USB_T1_P inside its hub land
    u = Block(board, 'neg_usb', origin=(40.0, 0.0))
    q = u.pad('U302', 2)
    u.track('USB_T1_P', [q.xy, (q.x + 0.40, q.y)], 0.20)
    expect.append(('USB_T1_P 0.40 mm longer than USB_T1_N (rule "USB90 intra-pair skew")', 'violations',
                   'skew_out_of_range', ('USB90 intra-pair skew', 'USB_T1_')))
    # 5. a Power track below the 0.20 mm floor of ruling L2 (0.20 mm itself is legal since L2), hanging
    # on a via: for "stats" it is also narrow Power copper that is not a neck-down at a pin
    blk.track('VMID', [(98.0, 40.0), (100.0, 40.0)], 0.15, layer='B.Cu')
    # (KiCad words this one "board setup constraints min width 0.2000 mm": the only 0.20 mm minimum
    # in force is the custom rule; the board setup minimum is 0.10 mm)
    expect.append(('VMID track 0.15 mm wide (rule "Power track width", floor 0.20 mm)', 'violations', 'track_width',
                   'Track [VMID]'))
    expect.append(('the same track is narrow Power copper away from any pin (ruling L2)', 'stats', '',
                   'Power net VMID: 2.00 mm of copper below 0.3 mm on B.Cu'))
    # 6. unconnected: cut the LED_A_T1 connection (delete its tracks)
    n = 0
    for t in list(board.b.GetTracks()):
        if str(t.GetNetname()) == 'LED_A_T1':
            board.b.Remove(t)
            n += 1
    expect.append((f'{n} track(s) of LED_A_T1 deleted', 'unconnected_items', 'unconnected_items', 'LED_A_T1'))
    # 7. schematic parity: a pad on the wrong net, a wrong value, a missing part
    pad = [x for x in board.fp('R1117').Pads() if str(x.GetNumber()) == '1'][0]
    pad.SetNet(board.net('GND') if str(pad.GetNetname()) != 'GND' else board.net('VMID'))
    expect.append(('R1117 pad 1 moved to another net', 'schematic_parity', 'net_conflict', 'R1117'))
    board.fp('C1136').SetValue('47u')
    expect.append(('value of C1136 changed', 'schematic_parity', 'footprint_symbol_mismatch', 'C1136'))
    board.b.Remove(board.fp('C1843'))
    expect.append(('C1843 removed from the board', 'schematic_parity', 'missing_footprint', 'C1843'))
    # ---- added by the review: the rules of spec 05 section 3.3 that had never been exercised.
    # All in the empty lower part of cell 1 (board y 34..45) or in the empty spine, away from other
    # copper: KiCad re-nets a track that touches copper of another net (README section 5.1).
    # 8. three vias on one USB90 net
    for x in (45.0, 47.0, 49.0):
        blk.via('USB_T1_P', x, 36.0)
    expect.append(('three vias on USB_T1_P (rule "USB90 via count")', 'violations', 'too_many_vias',
                   ('USB90 via count', 'USB_T1_P')))
    # 9. a pair drawn with a 0.35 mm gap
    blk.track('USB_T1_P', [(55.0, 38.0), (61.0, 38.0)], 0.28)
    blk.track('USB_T1_N', [(55.0, 38.63), (61.0, 38.63)], 0.28)
    expect.append(('USB pair with a 0.35 mm gap (rule "USB90 pair geometry on L1")', 'violations',
                   'diff_pair_gap_out_of_range', 'USB90 pair geometry on L1'))
    # 10. two different RF75 nets 0.86 mm apart
    blk.track('RF_T1', [(45.0, 42.0), (47.0, 42.0)], 0.14)
    blk.track('RF_A_T1', [(45.0, 43.0), (47.0, 43.0)], 0.14)
    expect.append(('RF_T1 and RF_A_T1 0.86 mm apart (rule "RF75 to RF75")', 'violations', 'clearance', 'RF75 to RF75'))
    # 11. a signal track 0.40 mm from an RF75 track, a GND track 0.30 mm from it
    blk.track('RF_T1', [(52.0, 42.0), (54.0, 42.0)], 0.14)
    blk.track('LED_A_T1', [(52.0, 42.0 + 0.07 + 0.40 + 0.10), (54.0, 42.0 + 0.07 + 0.40 + 0.10)], 0.20)
    expect.append(('LED_A_T1 0.40 mm from RF_T1 (rule "RF75 to other nets")', 'violations', 'clearance', 'RF75 to other nets'))
    blk.track('GND', [(52.0, 42.0 - 0.07 - 0.30 - 0.10), (54.0, 42.0 - 0.07 - 0.30 - 0.10)], 0.20)
    expect.append(('GND track 0.30 mm from RF_T1 (rule "RF75 to coplanar ground")', 'violations', 'clearance',
                   'RF75 to coplanar ground'))
    # 12. a signal track 0.30 mm from a USB90 track
    blk.track('LED_A_T1', [(55.0, 38.0 - 0.14 - 0.30 - 0.10), (61.0, 38.0 - 0.14 - 0.30 - 0.10)], 0.20)
    expect.append(('LED_A_T1 0.30 mm from USB_T1_P (rule "USB90 to other nets")', 'violations', 'clearance',
                   ('USB90 to other nets', 'Track [LED_A_T1]', 'Track [USB_T1_P]')))
    # 13. via 0.35 / 0.15, two via holes 0.10 mm apart
    blk.via('GND', 66.0, 42.0, size=0.35, drill=0.15)
    expect.append(('via 0.35 / 0.15: drill', 'violations', 'drill_out_of_range', 'actual 0.1500'))
    expect.append(('via 0.35 / 0.15: diameter', 'violations', 'via_diameter', 'actual 0.3500'))
    expect.append(('via 0.35 / 0.15: annulus (rule "JLC via drill and diameter")', 'violations', 'annular_width',
                   'JLC via drill and diameter'))
    blk.via('GND', 70.0, 42.0)
    blk.via('GND', 70.3, 42.0)
    expect.append(('two via holes 0.10 mm apart (rule "JLC hole to hole, vias")', 'violations', 'hole_to_hole',
                   'JLC hole to hole, vias'))
    # 14. copper 0.10 mm from the board edge: a track and a via
    blk.track('GND', [(103.8, 40.0), (103.8, 42.0)], 0.20)
    expect.append(('track 0.10 mm from the edge (rule "Tracks to board edge")', 'violations', 'copper_edge_clearance',
                   'Tracks to board edge'))
    blk.via('GND', 36.0 + 0.10 + 0.225, 40.0)
    expect.append(('via 0.10 mm from the edge (rule "JLC copper to routed edge")', 'violations', 'copper_edge_clearance',
                   'JLC copper to routed edge'))
    # 15. a 0.08 mm track, silkscreen text 0.6 mm high
    blk.track('LED_A_T1', [(75.0, 44.0), (77.0, 44.0)], 0.08)
    expect.append(('track 0.08 mm wide (board minimum 0.10 mm)', 'violations', 'track_width', 'actual 0.0800'))
    blk.text('tiny', 85.0, 40.0, 'F.SilkS', size=0.6, thickness=0.08)
    expect.append(('silkscreen text 0.6 mm high (rule "JLC silkscreen text")', 'violations', 'text_height', 'JLC silkscreen text'))
    # 16. necks must not be a DRC blind spot.
    # (a) a Power neck is an ordinary track since ruling L2: 0.08 mm from another track
    made = blk.neck('+3V3_RTL_T1', [(80.0, 36.0), (83.0, 36.0)], 0.20)
    assert all(m.GetClass() == 'PCB_TRACK' for m in made), 'a Power neck must be written as a track (ruling L2)'
    blk.track('LED_A_T1', [(80.0, 36.28), (83.0, 36.28)], 0.20)
    expect.append(('Power neck (an ordinary track since ruling L2) 0.08 mm from a track', 'violations', 'clearance',
                   'Track [+3V3_RTL_T1]'))
    # (b) a net-tied copper line (the toolkit writes none since rulings L2 / L3): DRC still sees its
    # clearance, and "stats" fails on it because no track rule sees it
    cl = pcbnew.PCB_SHAPE(board.b, pcbnew.SHAPE_T_SEGMENT)
    cl.SetStart(pcbnew.VECTOR2I(FROM_MM(62.0), FROM_MM(34.56)))
    cl.SetEnd(pcbnew.VECTOR2I(FROM_MM(65.0), FROM_MM(34.56)))
    cl.SetWidth(FROM_MM(0.20))
    cl.SetLayer(pcbnew.F_Cu)
    cl.SetNet(board.net('LED_K_T1'))
    board.b.Add(cl)
    blk.track('IRRC_T1', [(62.0, 34.56 - 0.10 - 0.08 - 0.10), (65.0, 34.56 - 0.10 - 0.08 - 0.10)], 0.20)
    expect.append(('net-tied copper line 0.08 mm from a track (clearance)', 'violations', 'clearance',
                   ('Segment [LED_K_T1]', 'Track [IRRC_T1]', 'actual 0.0800')))
    expect.append(('the same copper line is a stats problem (ARCHITECTURE L2 / L3)', 'stats', '',
                   'net LED_K_T1: 3.00 mm of net-tied copper line'))
    # ---- added with rulings L2 - L4
    # 17. an RF50 track of the wrong width
    blk.track('/RF/RF_STAR', [(62.0, 44.5), (65.0, 44.5)], 0.20)
    # (a minimum is again worded "board setup constraints min width 0.3500 mm" by KiCad, see 5.)
    expect.append(('RF_STAR drawn 0.20 mm wide (rule "RF50 width", min)', 'violations', 'track_width',
                   ('Track [/RF/RF_STAR]', 'min width 0.3500 mm; actual 0.2000')))
    blk.track('/RF/RF_STAR', [(62.0, 45.4), (65.0, 45.4)], 0.50)
    expect.append(('RF_STAR drawn 0.50 mm wide (rule "RF50 width", max)', 'violations', 'track_width',
                   ("rule 'RF50 width' max width 0.3500 mm; actual 0.5000",)))
    # 18. more than 3 mm of Power neck at one pad: 4.2 mm of 0.20 mm track westwards from the bead FB1104
    fb = min((blk.pad('FB1104', n) for n in ('1', '2')), key=lambda q: q.x)
    blk.track(fb.net, [fb.xy, (fb.x - 4.2, fb.y)], 0.20)
    expect.append((f'4.2 mm of 0.20 mm track at FB1104.{fb.num} (ruling L2: 3 mm per pin)', 'stats', '',
                   f'at pad FB1104.{fb.num} (ARCHITECTURE L2 allows 3.0 mm per pin)'))
    # 19. / 20. copper pours 0.15 mm from a USB90 pair and from an RF50 track (rule "Controlled-impedance
    # tracks to copper pours", 0.40 mm).  The zone filler obeys the rule, so a pour cannot be drawn too
    # close: the tracks are laid 0.25 mm further away, the zones are poured (0.40 mm), then the tracks
    # are moved towards the pour without refilling - exactly what a stale fill looks like.
    late = blk.track('USB_T8_P', [(86.0, 43.0), (92.0, 43.0)], 0.28)                 # GND board pour above it
    late += blk.track('USB_T8_N', [(86.0, 43.48), (92.0, 43.48)], 0.28)
    late += blk.track('/RF/RF_STAR', [(86.0, 36.5), (92.0, 36.5)], 0.35)             # a VMID pour above it
    blk.zone('VMID', 'F.Cu', geom.rect(85.0, 34.6, 93.0, 36.2), priority=10, islands='keep', name='negative:VMID pour')
    expect.append(('GND pour 0.15 mm from the pair USB_T8_P / N (rule "... tracks to copper pours")', 'violations',
                   'clearance', ("Controlled-impedance tracks to copper pours' clearance 0.4000 mm; actual 0.15",
                                 'Track [USB_T8_P]', "Zone 'planes:GND'")))
    expect.append(('VMID pour 0.15 mm from the RF50 track RF_STAR (rule "... tracks to copper pours")', 'violations',
                   'clearance', ("Controlled-impedance tracks to copper pours' clearance 0.4000 mm; actual 0.15",
                                 'Track [/RF/RF_STAR]', "Zone 'negative:VMID pour'")))
    # 21. rulings L3 / B1, pin escapes: USB_T2_P from U302 pad 4 straight out, 0.26 mm beside the router's
    # +3V3_HUB1 neck of pad 5 (0.5 mm pitch: the boxed-in pin of the USB root, docs/layout/usb.md F1).
    # Since ruling B1 the escape zone is the courtyard grown by 1.0 mm: everything here lies inside
    # ESCAPE_U302, DRC must stay silent, and "stats" must count the +3V3_HUB1 copper (within 1.5 mm).
    hub = Block(board, 'neg_hub', origin=(40.0, 0.0))
    q4 = hub.pad('U302', 4)
    hub.track('USB_T2_P', [q4.xy, q4.end(0.55)], 0.28)
    expect.append(('USB_T2_P beside the +3V3_HUB1 neck INSIDE the grown zone ESCAPE_U302: not reported by DRC (B1)',
                   'absent', 'clearance', ('USB90 to other nets', 'Track [USB_T2_P]', 'Track [/USB/LeafA/+3V3_HUB1]')))
    expect.append(('... and counted by stats as waived copper of +3V3_HUB1 at U302, at most 1.5 mm (B1)', 'waived', '',
                   ('U302', '/USB/LeafA/+3V3_HUB1', 0.0, 1.5)))
    # ---- added with ruling B1 (escape zone = courtyard + 1.0 mm; vias of other nets count like tracks
    # outside the zones, GND exempt; the waived length is bounded by stats).  The pair USB_T1_P / N leaves
    # U302 westwards on y = 6.09 / 5.61 (0.28 mm); north of it the courtyard ends at x = 86.555 (y < 5.225).
    # (1.1 mm further south than before ruling V1: usb_demo.PAIR_Y = 5.85)
    zone = board.escape_courtyards().get('U302')
    assert zone is not None, 'the proof board has no ESCAPE_U302'

    def enclosed(items):
        """True if every item lies inside ESCAPE_U302 (the test of the rule file's enclosedByArea)."""
        for it in items:
            ps = pcbnew.SHAPE_POLY_SET()
            it.TransformShapeToPolygon(ps, pcbnew.F_Cu, 0, FROM_MM(0.005), pcbnew.ERROR_OUTSIDE)
            ps.BooleanSubtract(zone)
            if not ps.IsEmpty():
                return False
        return True
    n_top = 5.61 - 0.14                                 # north edge of USB_T1_N
    p_bot = 6.09 + 0.14                                 # south edge of USB_T1_P
    cy_x = 86.555                                       # U302 courtyard, west edge north of the land row
    assert board.courtyard('U302').Contains(pcbnew.VECTOR2I(FROM_MM(cy_x + 0.001), FROM_MM(5.1))) and \
        not board.courtyard('U302').Contains(pcbnew.VECTOR2I(FROM_MM(cy_x - 0.001), FROM_MM(5.1)))
    # 22. an other-net track 1.3 mm beyond the courtyard (0.3 mm beyond the grown zone), 0.30 mm from the pair
    w = 0.15
    made = blk.track('IRRC_T1', [(83.6, n_top - 0.30 - w / 2), (cy_x - 1.3 - w / 2, n_top - 0.30 - w / 2)], w)
    assert not enclosed(made), 'plant 22 must lie outside ESCAPE_U302'
    expect.append(('IRRC_T1 track 1.3 mm beyond the U302 courtyard, 0.30 mm from USB_T1_N (B1: outside the zone)',
                   'violations', 'clearance', ('USB90 to other nets', 'Track [IRRC_T1]', 'Track [USB_T1_N]')))
    # 23. / 24. an other-net via 0.30 mm from the pair outside any zone; a GND via at the same distance
    blk.via('EE_SCL_T1', 75.0, n_top - 0.30 - 0.225)
    expect.append(('EE_SCL_T1 via 0.30 mm from USB_T1_N outside any zone (B1: vias count like tracks)', 'violations',
                   'clearance', ('USB90 to other nets', 'Via [EE_SCL_T1]', 'Track [USB_T1_N]')))
    blk.via('GND', 70.0, n_top - 0.30 - 0.225)
    expect.append(('GND via 0.30 mm from USB_T1_N: not reported (B1: GND exempt; fences, shunt vias)', 'absent', '',
                   ('Via [GND]', (70.0, round(n_top - 0.30 - 0.225, 4)))))
    # 25. 2.0 mm of copper of one other net inside ESCAPE_U302 beside the pair: a via 0.30 mm from it (counts
    # with its 0.45 mm diameter) and 1.55 mm of 0.10 mm track 0.25 mm from it.  DRC waives both, stats must
    # fail (B1: at most 1.5 mm per IC and net)
    w = 0.10
    made = [blk.via('EE_SDA_T1', 85.70, n_top - 0.30 - 0.225)]
    made += blk.track('EE_SDA_T1', [(85.85, n_top - 0.25 - w / 2), (87.40, n_top - 0.25 - w / 2)], w)
    assert enclosed(made), 'plant 25 must lie inside ESCAPE_U302'
    expect.append(('EE_SDA_T1 track inside ESCAPE_U302, 0.25 mm from USB_T1_N: waived by DRC (B1)', 'absent', 'clearance',
                   ('USB90 to other nets', 'Track [EE_SDA_T1]')))
    expect.append(('EE_SDA_T1 via inside ESCAPE_U302, 0.30 mm from USB_T1_N: waived by DRC like a track (B1)', 'absent',
                   'clearance', ('USB90 to other nets', 'Via [EE_SDA_T1]')))
    expect.append(('... together 2.0 mm (1.55 track + 0.45 via): a stats problem (B1: 1.5 mm per IC and net)', 'stats', '',
                   ('U302 / net EE_SDA_T1: 2.00 mm', 'ARCHITECTURE B1 allows 1.5 mm per IC and net')))
    # 26. a track that pokes out of the zone is checked in full: ONE segment (raw, not split by the toolkit)
    # from inside the courtyard (west edge x = 86.355 at the land row) to 0.15 mm beyond the zone (its
    # end cap), 0.30 mm south of the pair; also the counter-evidence for intersectsCourtyard() (see
    # negative()).  0.10 mm wide and ending at x = 85.25 so that it keeps 0.16 mm from the GND via of
    # C331.2 at (84.95, 6.90) (router via-to-pad gap 0.13 mm since ruling V3) and is not re-netted to GND.
    seg = pcbnew.PCB_TRACK(board.b)
    seg.SetStart(pcbnew.VECTOR2I(FROM_MM(86.38), FROM_MM(p_bot + 0.30 + 0.05)))
    seg.SetEnd(pcbnew.VECTOR2I(FROM_MM(85.25), FROM_MM(p_bot + 0.30 + 0.05)))
    seg.SetWidth(FROM_MM(0.10))
    seg.SetLayer(pcbnew.F_Cu)
    seg.SetNet(board.net('VCMI_T1'))
    board.b.Add(seg)
    assert not enclosed([seg])
    expect.append(('VCMI_T1 from inside the U302 courtyard to 0.15 mm beyond the zone, unsplit (B1: checked in full)',
                   'violations', 'clearance', ('USB90 to other nets', 'Track [VCMI_T1]', 'Track [USB_T1_P]')))
    # 27. / 28. RF75: an other-net via 0.40 mm from an RF_T1 track ("RF75 to other nets" 0.60 mm), a GND via
    # 0.30 mm from it ("RF75 to coplanar ground" names GND zones and tracks only: GND vias are exempt)
    blk.track('RF_T1', [(66.0, 39.0), (72.0, 39.0)], 0.14)
    blk.via('T_SDA_T1', 67.5, 39.0 + 0.07 + 0.40 + 0.225)
    expect.append(('T_SDA_T1 via 0.40 mm from RF_T1 (B1: vias count in "RF75 to other nets")', 'violations',
                   'clearance', ('RF75 to other nets', 'Via [T_SDA_T1]', 'Track [RF_T1]')))
    blk.via('GND', 70.5, 39.0 - 0.07 - 0.30 - 0.225)
    expect.append(('GND via 0.30 mm from RF_T1: not reported (B1: GND vias exempt)', 'absent', '',
                   ('Via [GND]', (70.5, round(39.0 - 0.07 - 0.30 - 0.225, 4)))))
    # 29. the zones are rule areas on L1 only: L4 copper inside the outline of ESCAPE_U302 is checked in full
    blk.track('USB_T2_N', [(85.5, 7.5), (86.2, 7.5)], 0.28, layer='B.Cu')
    blk.track('ADC_IP_T1', [(85.5, 7.5 + 0.14 + 0.30 + 0.10), (86.2, 7.5 + 0.14 + 0.30 + 0.10)], 0.20, layer='B.Cu')
    expect.append(('ADC_IP_T1 0.30 mm from USB_T2_N on B.Cu under ESCAPE_U302 (the zone is on L1 only)', 'violations',
                   'clearance', ('USB90 to other nets', 'Track [ADC_IP_T1] on B.Cu', 'Track [USB_T2_N] on B.Cu')))
    # ---- added with ruling B3 (hub-to-hub twist: the only controlled nets that may change layer)
    # 30. a third via on HUBA_P (the twist of twist_demo already has 2 per line)
    blk.via('/USB/HUBA_P', 77.0, 12.0)
    expect.append(('a third via on HUBA_P (rule "USB90 via count")', 'violations', 'too_many_vias',
                   ('USB90 via count', '/USB/HUBA_P')))
    expect.append(('... and in stats (B3: exactly 2 vias per line)', 'stats', '',
                   'B3: /USB/HUBA_P has 3 via(s); a hub-to-hub twist has exactly 2 per line'))
    expect.append(('... and unequal via counts on HUBA_P / HUBA_N (B3)', 'stats', '',
                   'B3: /USB/HUBA_P has 3 via(s), /USB/HUBA_N has 2'))
    # 31. 4.5 mm of HUBB_P on L4 (B3: at most 4 mm per line), over the VMID plane of the cells
    blk.track('/USB/HUBB_P', [(95.0, 30.0), (99.5, 30.0)], 0.28, layer='B.Cu')
    expect.append(('4.5 mm of HUBB_P on B.Cu (B3: 4 mm per line)', 'stats', '',
                   'B3: /USB/HUBB_P has 4.50 mm of track on B.Cu'))
    expect.append(('... not over L3 GND (B3: L3 GND island under the L4 pieces)', 'stats', '',
                   'B3: /USB/HUBB_P: 1 L4 piece(s) not over L3 GND'))
    # 32. an L4 piece of HUBA_N outside the twist's island, over the +3V3 plane of strip A
    blk.track('/USB/HUBA_N', [(75.0, 11.0), (76.0, 11.0)], 0.28, layer='B.Cu')
    expect.append(('1 mm of HUBA_N on B.Cu over the +3V3 plane, not over L3 GND (B3)', 'stats', '',
                   'B3: /USB/HUBA_N: 1 L4 piece(s) not over L3 GND'))
    # 33. every other controlled net keeps 0 vias: USB_T1_P (plant 8) is not whitelisted
    expect.append(('the vias of plant 8 on USB_T1_P are a stats problem too (B3 whitelists HUBA / HUBB only)', 'stats',
                   '', 'USB90 net USB_T1_P changes layer / has vias'))
    board.fill()
    for t in late:                                      # 0.25 mm towards -y, no refill
        a, e = t.GetStart(), t.GetEnd()
        t.SetStart(pcbnew.VECTOR2I(a.x, a.y - FROM_MM(0.25)))
        t.SetEnd(pcbnew.VECTOR2I(e.x, e.y - FROM_MM(0.25)))
    board.save()
    renetted = [p for b_ in board.blocks for p in b_.check_nets()]
    if renetted:
        raise RuntimeError('negative test: KiCad re-netted planted copper, the plants test nothing:\n' + '\n'.join(renetted))
    return expect


def texts(v):
    return v.get('description', '') + ' ' + ' '.join(i.get('description', '') for i in v.get('items', []))


def evaluate(rep, st, expect):
    """Check every expectation against a DRC report and a stats result; prints one line each."""
    ok = True
    def item_at(v, xy):
        return any(abs(i.get('pos', {}).get('x', 1e9) - xy[0]) < 0.002 and abs(i.get('pos', {}).get('y', 1e9) - xy[1]) < 0.002
                   for i in v.get('items', []))
    all_v = rep.get('violations', []) + rep.get('unconnected_items', []) + rep.get('schematic_parity', [])
    for label, section, vtype, needle in expect:
        needles = (needle,) if isinstance(needle, str) else needle          # all of them must appear
        if section == 'stats':
            hits = [p for p in st['problems'] if all(n in p for n in needles)]
            vtype = 'stats'
            good = bool(hits)
        elif section == 'waived':                       # (ic, net, min length, max length) in stats
            ic, net, lo, hi = needles
            rows = [r for r in st['waived_escapes'] if r['ic'] == ic and r['other'] == net]
            L = round(sum(r['length'] for r in rows), 3)
            hits = [f"{ic} / {net}: {L} mm waived, min gap {min(r['gap'] for r in rows)} mm"] if rows else []
            good = bool(rows) and lo < L <= hi and not any(f'{ic} / net {net}:' in p for p in st['problems'])
            vtype = 'stats'
        elif section == 'stats_absent':                 # stats must NOT report it
            hits = [p for p in st['problems'] if all(n in p for n in needles)]
            vtype = 'stats'
            good = not hits
        elif section == 'absent':                       # DRC must NOT report it
            texts_ = [n for n in needles if isinstance(n, str)]
            pos = [n for n in needles if isinstance(n, tuple)]
            hits = [texts(v) for v in all_v if (not vtype or v.get('type') == vtype)
                    and all(n in texts(v) for n in texts_) and all(item_at(v, xy) for xy in pos)]
            good = not hits
        else:
            hits = [texts(v) for v in rep.get(section, [])
                    if (section == 'unconnected_items' or v.get('type') == vtype) and all(n in texts(v) for n in needles)]
            good = bool(hits)
        if section in ('absent', 'stats_absent'):
            print(f"  {'SILENT  ' if good else 'REPORTED'} {label}")
        else:
            print(f"  {'FLAGGED ' if good else 'MISSED  '} {label}")
        for h in hits[:2]:
            print(f'            [{vtype}] {h[:230]}')
        ok &= good
    return ok


def negative_zone_edges():
    """Ruling B1, two more cases on a second copy of the clean board (the free space beside the U302 pair is
    taken by the plants of the main copy): a via of another net STRADDLING the border of ESCAPE_U302, 0.30 mm
    from USB_T1_N, is checked in full; an ARC of another net entirely inside the zone, 0.30 mm from USB_T1_P, is
    waived like a straight track (KiCad's A.Type of an arc is 'track') and counted by stats."""
    neg2 = OUT / 'negative_b1.kicad_pcb'
    for suffix in ('.kicad_pcb', '.kicad_pro', '.kicad_dru', '.layout.json'):
        shutil.copy(BOARD.with_suffix(suffix), neg2.with_suffix(suffix))
    board = Board.load(neg2, seed='negative-b1')
    blk = Block(board, 'negative_b1')
    zone_x = 85.355                                     # west edge of ESCAPE_U302 at y 5.225 .. 9.975
    # the via north of the pair, the arc south of it: south of the pair beside the zone border sits the GND
    # via of C331.2 at (84.95, 6.90), which a via there would touch
    blk.via('T_SCL_T1', zone_x, 5.61 - 0.14 - 0.30 - 0.225)
    y = 6.09 + 0.14 + 0.30 + 0.05
    arc = blk.arc('VCMI_T1', (85.6, y), (85.95, y + 0.05), (86.3, y), width=0.10)
    board.fill()
    board.save()
    expect = [('T_SCL_T1 via straddling the ESCAPE_U302 border, 0.30 mm from USB_T1_N (B1: checked in full)', 'violations',
               'clearance', ('USB90 to other nets', 'Via [T_SCL_T1]', 'Track [USB_T1_N]')),
              ('VCMI_T1 arc inside ESCAPE_U302, 0.30 mm from USB_T1_P: waived by DRC like a track', 'absent', 'clearance',
               ('USB90 to other nets', '[VCMI_T1]')),
              ('... and counted by stats with its length (0.71 mm)', 'waived', '', ('U302', 'VCMI_T1', 0.6, 0.8))]
    meta = build.read_meta(neg2)
    rep = drc.run(neg2, expect_refs=meta.get('refs_on_board'), allow_unconnected=meta.get('allow_unconnected') or (),
                  quiet=True)
    st = stats.collect(Board.load(neg2, seed='negative-b1-stats'))
    print(f'NEGATIVE test, second copy ({neg2.name}): zone edges (ruling B1)')
    return evaluate(rep, st, expect)


def negative_v():
    """Rulings V1 - V4 and V11 (phase-3c reviews, checked by "build stats" only, octopcb/vchecks.py) on a third
    copy of the clean board: for each check a planted fault that must be a stats PROBLEM and a clean case just
    inside the limit that must stay silent (the clean board itself is the other clean case: its stats have no
    problem at all)."""
    neg3 = OUT / 'negative_v.kicad_pcb'
    for suffix in ('.kicad_pcb', '.kicad_pro', '.kicad_dru', '.layout.json'):
        shutil.copy(BOARD.with_suffix(suffix), neg3.with_suffix(suffix))
    board = Board.load(neg3, seed='negative-v')
    blk = Block(board, 'negative_v')                    # identity frame: board coordinates
    expect = []

    def move(ref, x=None, y=None):
        fp = board.fp(ref)
        p = fp.GetPosition()
        fp.SetPosition(pcbnew.VECTOR2I(FROM_MM(x) if x is not None else p.x, FROM_MM(y) if y is not None else p.y))

    def cy_top(ref):
        fp = board.fp(ref)
        fp.BuildCourtyardCaches()
        return pcbnew.ToMM(fp.GetCourtyard(pcbnew.F_CrtYd).BBox().GetTop())
    # V1: the 10u bulk C330 with its courtyard 2.95 mm from y = 0 (fires); C335 with its courtyard exactly 3.00 mm
    # from it (silent); C334 parked above the board, outside the outline (silent: not placed)
    for ref, top in (('C330', 2.95), ('C335', 3.00)):
        y = pcbnew.ToMM(board.fp(ref).GetPosition().y)
        move(ref, y=round(y + top - cy_top(ref), 6))
        assert abs(cy_top(ref) - top) < 1e-6, (ref, cy_top(ref))
    move('C334', y=-5.0)
    expect.append(('C330 courtyard 2.95 mm from the long edge y = 0 (V1)', 'stats', '',
                   ('V1: C330', 'courtyard 2.95 mm from the long edge y = 0')))
    expect.append(('C335 courtyard exactly 3.00 mm from y = 0 (V1 limit): silent', 'stats_absent', '', 'V1: C335'))
    expect.append(('C334 parked above the board (not placed): silent (V1)', 'stats_absent', '', 'V1: C334'))
    # V2: the L2 GND plane stops 0.30 mm inside the north edge (y = 0).  USB_T8_P / N run with the outer line
    # 0.90 mm from it (fires); USB_T1_P 1.05 mm from it, with an EE_SCL_T1 via 0.30 mm beside the line whose
    # anti-pad in L2 comes within 0.2 mm of it (silent: an anti-pad is a perforation, not the plane edge)
    blk.track('USB_T8_P', [(44.0, 0.30 + 0.90 + 0.14), (48.0, 0.30 + 0.90 + 0.14)], 0.28)
    blk.track('USB_T8_N', [(44.0, 0.30 + 0.90 + 0.14 + 0.48), (48.0, 0.30 + 0.90 + 0.14 + 0.48)], 0.28)
    y1 = 0.30 + 1.05 + 0.14
    blk.track('USB_T1_P', [(50.0, y1), (55.0, y1)], 0.28)
    blk.via('EE_SCL_T1', 52.5, y1 + 0.14 + 0.30 + 0.225)
    expect.append(('USB_T8 pair 0.90 mm from the edge of the L2 plane (V2)', 'stats', '',
                   ('V2: pair USB_T8: USB_T8_P 0.90 mm from the edge of the L2 GND plane',)))
    expect.append(('USB_T1_P 1.05 mm from the plane edge, an anti-pad 0.2 mm beside it: silent (V2)', 'stats_absent', '',
                   'V2: pair USB_T1:'))
    # V3: a +1V2_ADC_T1 via 0.10 mm (copper) beyond the end of its own land C1135.1: 0.075 mm of mask (fires);
    # a +3V3 via 0.13 mm beyond FB331.1: 0.105 mm (silent); a GND via in a mask window of U302's exposed pad,
    # not at an EP_VIAS position (fires); the EP_VIAS via at the centre of that pad (silent: exempt)
    q = blk.pad('C1135', 1)
    blk.via(q.net, *q.end(0.10 + 0.225))
    expect.append(('via 0.10 mm beyond its own land C1135.1: 0.075 mm mask web (V3)', 'stats', '',
                   ('V3: via [+1V2_ADC_T1]', '0.075 mm of mask to the opening of C1135.1')))
    q = blk.pad('FB331', 1)
    blk.via(q.net, *q.end(0.13 + 0.225))
    expect.append(('via 0.13 mm beyond its own land FB331.1: 0.105 mm mask web: silent (V3)', 'stats_absent', '',
                   ('V3: via [+3V3]', 'FB331.1')))
    u = blk.pad('U302', 37)
    blk.via('GND', u.x + 1.0, u.y + 1.0)
    expect.append(('GND via in a mask window of the U302 exposed pad, not an EP_VIAS position (V3)', 'stats', '',
                   (f'V3: via [GND] at ({u.x + 1.0:.2f}, {u.y + 1.0:.2f})', 'copper inside the mask opening of U302')))
    expect.append(('the EP_VIAS via at the centre of the U302 exposed pad: silent (V3: exempt)', 'stats_absent', '',
                   f'V3: via [GND] at ({u.x:.2f}, {u.y:.2f})'))
    # V4: remove the GND via the twist of twist_demo shares between HUBA_N's two vias (two vias without a GND
    # via, three GND vias left on the island), and run an LED_A_T1 track on L4 0.20 mm beside HUBA_P's L4 piece
    # (the L4 GND pour no longer surrounds it)
    gv = [t for t in board.b.GetTracks() if t.GetClass() == 'PCB_VIA' and str(t.GetNetname()) == 'GND'
          and abs(pcbnew.ToMM(t.GetPosition().x) - 84.54) < 0.005 and abs(pcbnew.ToMM(t.GetPosition().y) - 8.70) < 0.005]
    assert len(gv) == 1, 'the twist GND via at (84.54, 8.70) is not on the clean board'
    board.b.Remove(gv[0])
    expect.append(('twist GND via removed: HUBA_N via at (84.84, 9.45) without a GND via 0.60-1.00 mm (V4)', 'stats', '',
                   'V4: /USB/HUBA_N via at (84.84, 9.45): no GND via'))
    expect.append(('... and the one at (84.24, 9.45) (V4)', 'stats', '', 'V4: /USB/HUBA_N via at (84.24, 9.45): no GND via'))
    expect.append(('... and the L3 island holds 3 GND vias (V4: >= 4)', 'stats', '',
                   ('V4: /USB/HUBA_P / /USB/HUBA_N: the L3 GND island', 'holds 3 GND via(s)')))
    expect.append(('HUBA_P via at (84.84, 10.55) keeps its GND via at 0.76 mm: silent (V4)', 'stats_absent', '',
                   'V4: /USB/HUBA_P via at (84.84, 10.55)'))
    blk.track('LED_A_T1', [(84.40, 10.55 + 0.14 + 0.20 + 0.10), (83.60, 10.55 + 0.14 + 0.20 + 0.10)], 0.20, layer='B.Cu')
    expect.append(('LED_A_T1 on L4 0.20 mm beside the twist: L4 GND no longer surrounds it (V4)', 'stats', '',
                   ('V4: /USB/HUBA_P / /USB/HUBA_N:', 'not in the L4 GND fill', 'L4 copper of LED_A_T1')))
    # V11: a 0.12 mm and a 0.15 mm line on the board silkscreen, one footprint stroke of C1136 back to 0.12 mm
    for w, y in ((0.12, 30.0), (0.15, 31.0)):
        ln = pcbnew.PCB_SHAPE(board.b, pcbnew.SHAPE_T_SEGMENT)
        ln.SetStart(pcbnew.VECTOR2I(FROM_MM(46.0), FROM_MM(y)))
        ln.SetEnd(pcbnew.VECTOR2I(FROM_MM(50.0), FROM_MM(y)))
        ln.SetWidth(FROM_MM(w))
        ln.SetLayer(pcbnew.F_SilkS)
        board.b.Add(ln)
    g = [x for x in board.fp('C1136').GraphicalItems() if x.GetClass() == 'PCB_SHAPE' and x.GetLayer() == pcbnew.F_SilkS]
    g[0].SetWidth(FROM_MM(0.12))
    expect.append(('board silkscreen line 0.12 mm (V11); the 0.15 mm line beside it is not counted', 'stats', '',
                   'V11: board silkscreen: 1 silk stroke(s) below 0.15 mm (thinnest 0.120 mm, first at (46.00, 30.00))'))
    expect.append(('one silk stroke of C1136 at 0.12 mm (V11)', 'stats', '', 'V11: C1136: 1 silk stroke(s) below 0.15 mm'))
    expect.append(('C1135 keeps its widened 0.15 mm strokes: silent (V11)', 'stats_absent', '', 'V11: C1135:'))
    board.fill()
    board.save()
    renetted = blk.check_nets()
    if renetted:
        raise RuntimeError('negative V test: KiCad re-netted planted copper:\n' + '\n'.join(renetted))
    st = stats.collect(Board.load(neg3, seed='negative-v-stats'))
    n_abs = sum(1 for e in expect if e[1] == 'stats_absent')
    print(f'NEGATIVE test, third copy ({neg3.name}): rulings V1 - V4, V11 ({len(expect) - n_abs} planted faults, '
          f'{n_abs} clean cases; stats only)')
    return evaluate({}, st, expect)


def negative(details=20):
    expect = plant()
    meta = build.read_meta(NEG)
    rep = drc.run(NEG, expect_refs=meta.get('refs_on_board'), allow_unconnected=meta.get('allow_unconnected') or (),
                  quiet=True)
    st = stats.collect(Board.load(NEG, seed='negative-stats'))
    n_abs = sum(1 for e in expect if e[1] == 'absent')
    print(f'NEGATIVE test ({len(expect) - n_abs} expected findings and {n_abs} things that must stay silent, on a copy '
          f'of the clean board):')
    s = rep['summary']
    print(f"  DRC {NEG.name}: {s['errors']} error(s), {s['warnings']} warning(s), {s['unconnected']} unconnected, "
          f"{s['parity']} parity difference(s)  -> overall {'PASS' if rep['ok'] else 'FAIL'} (must be FAIL)")
    print(f"  stats {NEG.name}: {len(st['problems'])} problem(s)  -> {'PASS' if not st['problems'] else 'FAIL'} (must be FAIL)")
    ok = not rep['ok'] and bool(st['problems'])

    ok &= evaluate(rep, st, expect)
    # the pour rule must not touch anything but pours: every hit names a zone and a planted track,
    # and neither the pair partner nor a pad is ever an item of it (ruling L3)
    pour = [texts(v) for v in rep.get('violations', []) if 'tracks to copper pours' in v.get('description', '')]
    wrong = [t for t in pour if t.count('Zone ') != 1 or 'Pad' in t or t.count('Track [') != 1
             or not ('Track [USB_T8_' in t or 'Track [/RF/RF_STAR]' in t)]
    print(f"  pour rule: {len(pour)} violation(s), every one between one moved track and one zone (no pad, no pair partner): "
          f"{'yes' if pour and not wrong else 'NO'}")
    ok &= bool(pour) and not wrong
    # B1 bound, as stats measured it on this board
    for r in st['waived_escapes']:
        print(f"  waived (stats, B1): {r['ic']:6s} {r['other']:24s} {r['length']:.3f} mm, min gap {r['gap']} mm "
              f"(rule {r['rule']}) beside {', '.join(r['controlled'])}")
    # counter-evidence: the same board under intersectsCourtyard() instead of the escape areas: the
    # unsplit VCMI_T1 track of plant 26 merely touches the courtyard and would be waived in full
    var = OUT / 'negative_cy.kicad_pcb'
    shutil.copy(NEG, var)
    shutil.copy(NEG.with_suffix('.kicad_pro'), var.with_suffix('.kicad_pro'))
    var.with_suffix('.kicad_dru').write_text(NEG.with_suffix('.kicad_dru').read_text().replace(
        "enclosedByArea('ESCAPE_*')", "intersectsCourtyard('U*')"))
    vrep = drc.run(var, parity=False, quiet=True)
    def poking(r):
        return [texts(v) for v in r.get('violations', []) if 'USB90 to other nets' in v.get('description', '')
                and 'Track [VCMI_T1]' in texts(v)]
    n_enc, n_cy = len(poking(rep)), len(poking(vrep))
    print(f"  plant 26 with intersectsCourtyard('U*') in place of the escape zones: {n_cy} of {n_enc} violation(s) "
          f"reported ({'it hides a track that pokes out of the courtyard: not usable' if n_cy < n_enc else 'no difference'})")
    ok &= negative_zone_edges()
    ok &= negative_v()
    print('  negative test:', 'PASS (every planted violation was reported, every waived one stayed silent)' if ok
          else 'FAIL')
    return ok


def main(details=20, only=None):
    ok = True
    if only in (None, 'positive'):
        ok &= positive(details)
    if only in (None, 'negative'):
        ok &= negative(details)
    return ok


if __name__ == '__main__':
    import sys
    sys.exit(0 if main(only=sys.argv[1] if len(sys.argv) > 1 else None) else 1)
