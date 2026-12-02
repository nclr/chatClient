"""PROOF block (not the real layout): a 40 mm RF75 line with a via fence.  Net RF_T1 between its
two real end parts: the star resistor R11 (pad 2) and the cell-1 input capacitor C1101 (pad 1).

Frame: origin at the top-left corner of a 60 x 13 mm piece of the RF spine.
"""
from octopcb import geom

NAME = 'rf_demo'
REGION = geom.rect(0.0, 0.0, 60.0, 13.0)
PORTS = []
ALLOW_UNCONNECTED = []
R_AT = (8.0, 8.5)
C_AT = (47.5, 4.5)                        # 40.0 mm of line from pad centre to pad centre


def parts():
    return ['R11', 'C1101']


def instances():
    return [dict(name=NAME, origin=(40.0, 46.0), rot=0)]


def build(blk, route=True):
    blk.place('R11', *R_AT, 0)                             # pad 2 (RF_T1) on the right
    blk.place('C1101', *C_AT, 0)                           # pad 1 (RF_T1) on the left
    a, b = blk.pad('R11', 2), blk.pad('C1101', 1)
    assert a.net == b.net == blk.net('RF_T1')
    # centre line: east, one 45 degree jog up, east again (two 45 degree bends), pad to pad
    jog = a.y - b.y
    x_jog = 22.0
    line = [a.xy, (x_jog, a.y), (x_jog + jog, b.y), b.xy]
    blk.track('RF_T1', line, corner='arc', radius=2.0)     # width from the net class: 0.14 mm; real arcs
    # via fence on both sides, 0.9 mm from the centre line, every 2.5 mm; the vias next to the
    # end parts are skipped automatically
    placed, skipped = blk.fence(line, pitch=2.5, offset=0.9)
    # an S1-style layer-2 cut-out (rule area: no copper pour on In1.Cu) under the pad of R11 that
    # is not on the line - proves the rule-area primitive
    p1 = blk.pad('R11', 1)
    blk.keepout('In1.Cu', geom.rect(p1.x - 0.6, p1.y - 0.6, p1.x + 0.6, p1.y + 0.6), tracks=False, vias=False,
                copper=True, name='rf_demo:L2 cut-out demo')
    # a block-local zone on top of the board planes (priority >= 10): a solid L1 ground patch
    blk.zone('GND', 'F.Cu', geom.rect(52.0, 8.0, 58.0, 12.0), priority=10, connect='solid', name='rf_demo:patch')
    # stitching vias on a 2 mm grid inside that patch; whatever would violate a rule is skipped
    st_placed, st_skipped = blk.stitch(geom.rect(52.0, 8.0, 58.0, 12.0), pitch=2.0, margin=0.6)
    blk.text('RF75 demo', 30.0, 11.5, 'F.SilkS', size=1.0)
    blk.text('40 mm RF_T1, fence 2.5 mm', 30.0, 1.2, 'F.Fab', size=0.8)
    return {'centre_line_length': round(geom.length(line), 3), 'fence': [len(placed), len(skipped)],
            'stitch': [len(st_placed), len(st_skipped)]}
