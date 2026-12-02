"""The proof run:  python3 -m octopcb.build demo   (from design/pcb)

1. demo/layout.py -> demo/out/demo.kicad_pcb, zone fill, DRC with the real rule file and schematic
   parity, statistics, images.  Must be clean.
2. NEGATIVE test on a copy (demo/out/negative.kicad_pcb): planted violations, each of which DRC
   must report.  The step passes only if every planted violation is found.
"""
import json
import shutil
from pathlib import Path

import pcbnew

from octopcb import build, drc, geom
from octopcb.ctx import Block
from octopcb.pcb import Board, FROM_MM

HERE = Path(__file__).resolve().parent
OUT = HERE / 'out'
BOARD = OUT / 'demo.kicad_pcb'
NEG = OUT / 'negative.kicad_pcb'


def positive(details=20):
    ok = build.do_layout(BOARD, HERE / 'layout.py')
    ok &= build.do_fill(BOARD)
    ok &= build.do_drc(BOARD, details=details)
    ok &= build.do_stats(BOARD)
    lay = build.load_layout(HERE / 'layout.py')
    build.do_render(BOARD, OUT / 'render', zooms=lay.ZOOMS)
    return ok


def plant():
    """Copy the clean board and plant the violations.  Returns the list of expectations:
    (label, DRC section, violation type, text that must appear in the entry)."""
    for suffix in ('.kicad_pcb', '.kicad_pro', '.kicad_dru', '.layout.json'):
        shutil.copy(BOARD.with_suffix(suffix), NEG.with_suffix(suffix))
    board = Board.load(NEG, seed='negative')
    blk = Block(board, 'negative')                      # identity frame: local = board coordinates
    expect = []
    # 1. clearance: a 0.20 mm IRRC_T1 track 0.10 mm beside the 0.50 mm VMID link on L4 (needs 0.20)
    blk.track('IRRC_T1', [(98.45, 45.0), (98.45, 50.0)], 0.20, layer='B.Cu')
    expect.append(('clearance 0.10 mm between IRRC_T1 and VMID on B.Cu', 'violations', 'clearance', 'IRRC_T1'))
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
                   'skew_out_of_range', 'USB90 intra-pair skew'))
    # 5. a Power track that is too narrow
    blk.track('VMID', [(98.0, 40.0), (100.0, 40.0)], 0.20, layer='B.Cu')
    # (KiCad words this one "board setup constraints min width 0.3000 mm": the only 0.30 mm minimum
    # in force is the custom rule; the board setup minimum is 0.10 mm)
    expect.append(('VMID track 0.20 mm wide (rule "Power track width")', 'violations', 'track_width', 'Track [VMID]'))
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
    board.b.Remove(board.fp('C1543'))
    expect.append(('C1543 removed from the board', 'schematic_parity', 'missing_footprint', 'C1543'))
    # ---- added by the review: the rules of spec 05 section 3.3 that had never been exercised.
    # All in the empty lower part of cell 1 (board y 34..45) or in the empty spine, away from other
    # copper: KiCad re-nets a track that touches copper of another net (README section 5.1).
    # 8. three vias on one USB90 net
    for x in (45.0, 47.0, 49.0):
        blk.via('USB_T1_P', x, 36.0)
    expect.append(('three vias on USB_T1_P (rule "USB90 via count")', 'violations', 'too_many_vias', 'USB90 via count'))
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
    expect.append(('LED_A_T1 0.30 mm from USB_T1_P (rule "USB90 to other nets")', 'violations', 'clearance', 'USB90 to other nets'))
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
    # 16. a net-tied copper line (blk.neck) 0.08 mm from a track: necks must not be a DRC blind spot
    blk.neck('+3V3_RTL_T1', [(80.0, 36.0), (83.0, 36.0)], 0.20)
    blk.track('LED_A_T1', [(80.0, 36.28), (83.0, 36.28)], 0.20)
    expect.append(('neck (net-tied copper line) 0.08 mm from a track', 'violations', 'clearance', 'Segment [+3V3_RTL_T1]'))
    board.fill()
    board.save()
    renetted = [p for b_ in board.blocks for p in b_.check_nets()]
    if renetted:
        raise RuntimeError('negative test: KiCad re-netted planted copper, the plants test nothing:\n' + '\n'.join(renetted))
    return expect


def negative(details=20):
    expect = plant()
    meta = build.read_meta(NEG)
    rep = drc.run(NEG, expect_refs=meta.get('refs_on_board'), allow_unconnected=meta.get('allow_unconnected') or (),
                  quiet=True)
    print(f'NEGATIVE test ({len(expect)} planted violations on a copy of the clean board):')
    s = rep['summary']
    print(f"  DRC {NEG.name}: {s['errors']} error(s), {s['warnings']} warning(s), {s['unconnected']} unconnected, "
          f"{s['parity']} parity difference(s)  -> overall {'PASS' if rep['ok'] else 'FAIL'} (must be FAIL)")
    ok = not rep['ok']
    for label, section, vtype, needle in expect:
        hits = []
        for v in rep.get(section, []):
            text = v.get('description', '') + ' ' + ' '.join(i.get('description', '') for i in v.get('items', []))
            if (section == 'unconnected_items' or v.get('type') == vtype) and needle in text:
                hits.append(text)
        print(f"  {'FLAGGED ' if hits else 'MISSED  '} {label}")
        for h in hits[:2]:
            print(f'            [{vtype}] {h[:230]}')
        ok &= bool(hits)
    print('  negative test:', 'PASS (every planted violation was reported)' if ok else 'FAIL')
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
