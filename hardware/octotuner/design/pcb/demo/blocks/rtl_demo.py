"""PROOF block (not the real layout): the RTL2832U of a tuner cell with its decoupling, beads,
1.2 V switcher inductor and straps.  Written for cell 1 names; instantiated twice by
demo/layout.py (cell 1 as drawn, cell 8 rotated 180 degrees: since ruling B4 the bottom-row cell
below cell 1 is T8, x 40-80).

Frame: the 40 x 33 mm cell frame of ARCHITECTURE 7.2 (y = 0 is the USB edge).
"""
from octopcb import floorplan, geom

NAME = 'rtl_demo'
REGION = geom.rect(0.0, 0.0, 40.0, 20.0)            # the upper part of a cell is enough for the proof
PORTS = [
    dict(name='USB_N', net='USB_T1_N', x=19.76, y=0.0, layer='F.Cu', dir='N'),
    dict(name='USB_P', net='USB_T1_P', x=20.24, y=0.0, layer='F.Cu', dir='N'),
]
RING_GAPS = [(18.5, -0.1, 24.0, 1.1)]                # ARCHITECTURE 7.2: ring gap x 18.5-24.0 on the USB edge

U_AT = (19.2, 9.0)                    # U1102: pads 40 / 41 straddle x = 20.0 (ARCHITECTURE 7.2)

# First tier: the part that belongs to one pin, placed RELATIVE TO THAT PAD:
# ref: (U1102 pin, distance beyond the pad's outer end, shift to the left of the escape
#       direction, pad of the part that faces the pin)
# Two staggered rows per side (1.2 mm and 3.1 mm) leave lanes for the signals between the
# capacitors and room for a via beside each rail pad.
AT_PIN = {
    # north side (towards the USB edge), escape = -y, "left" = -x
    'C1135': (44, 1.95, 0.0, '1'),     # +1V2_ADC 100n
    'C1136': (47, 1.95, 0.0, '1'),     # +1V2_ADC 100n
    'R1118': (38, 1.20, -0.30, '2'),   # IRRC pull-up (right of the USB pair)
    # west side, escape = -x, "left" = +y
    'C1138': (7, 1.20, 0.0, '1'),      # +1V2_PLL 100n
    'C1130': (12, 1.20, +0.50, '1'),   # +1V2 100n
    # south side, escape = +y, "left" = +x
    'C1125': (14, 1.20, -0.30, '1'),   # +3V3_RTL 100n
    'C1131': (20, 1.20, +0.60, '1'),   # +1V2 100n (also feeds the FB pin 23)
    # east side, escape = +x, "left" = -y
    'C1124': (26, 1.20, -0.30, '1'),   # +3V3_RTL 100n at the switcher supply pins 25 / 26
    'C1132': (28, 3.10, +0.25, '1'),   # +1V2 100n (second row)
    'C1126': (33, 1.20, -0.25, '1'),   # +3V3_RTL 100n
    'C1133': (34, 3.10, +0.40, '1'),   # +1V2 100n (second row)
}
# Everything else: (dx, dy, rotation) relative to the centre of U1102
AT_XY = {
    'R1117': (-4.30, -3.90, 180),      # R12K 10k for pin 48 (north-west corner)
    'FB1104': (-9.00, -4.60, 0),       # +1V2 -> +1V2_ADC
    'C1134': (-6.60, -4.60, 0),        # +1V2_ADC 2u2
    'FB1105': (-9.00, 0.20, 0),        # +1V2 -> +1V2_PLL
    'C1137': (-6.60, 0.20, 0),         # +1V2_PLL 2u2
    'R1105': (-6.60, 1.60, 90),        # 1M across XI (pad 1) / XO (pad 2)
    'R1115': (-0.60, 6.90, 90),        # EE_SCL pull-up (pad 2 towards the pin)
    'R1116': (0.60, 6.90, 90),         # EE_SDA pull-up
    'R1121': (9.20, 1.40, 180),        # ENSWREG strap to +3V3_RTL (fitted)
    'R1122': (8.70, -0.20, 90),        # ENSWREG strap to GND (DNP site)
    'C1123': (7.40, 4.00, 180),        # +3V3_RTL 10u
    'FB1102': (10.10, 4.00, 180),      # +3V3 -> +3V3_RTL
    'L1104': (7.40, 7.20, 0),          # 4.7 uH: SW_LX (pad 1) -> +1V2 (pad 2)
    'C1129': (11.10, 7.20, 90),        # +1V2 22u at the inductor output
    'D1102': (12.30, -4.00, 0),        # in-use LED on GPIO4
    'R1119': (12.30, -2.20, 0),        # LED series resistor
    'FB1107': (14.00, 4.50, 90),       # cell LDO input bead: VMID (pad 1) from the L3 plane
    'C1143': (14.00, 7.00, 90),        # VMID_C 100n
}
# Nets of U1102 that this proof leaves open ON PURPOSE (their parts are not on the demo board,
# or - pins 42, 43, 46 - they need the real cell placement beside the USB pair):
LEFT_OUT = ['+1V2_USB_T1', '+3V3_ADC_T1', 'VCMI_T1', 'ADC_IP_T1', 'ADC_IN_T1', 'AGC_OD_T1', 'T_SCL_T1',
            'T_SDA_T1']


ALLOW_UNCONNECTED = LEFT_OUT


def parts():
    """Local references of every part this block places."""
    return ['U1102'] + sorted(AT_PIN) + sorted(AT_XY)


def instances():
    """Cell 1 as drawn and cell 8 rotated 180 degrees, at their real board positions
    (ARCHITECTURE 7.2 / ruling B4: T8 is the bottom-row cell at x 40-80, inside the demo window), with
    the reference and net maps of the cells."""
    return floorplan.cell_instances((1, 8), prefix='rtl_demo_T')


def build(blk, route=True, ring=True):
    """Entry point.  blk: octopcb.Block (frame as above)."""
    # ---- placement
    blk.place('U1102', *U_AT, 0)
    for ref, (pin, dist, lat, facing) in AT_PIN.items():
        blk.place_facing(ref, blk.pad('U1102', pin), dist, lat, pad=facing)
    for ref, (dx, dy, rot) in AT_XY.items():
        blk.place(ref, U_AT[0] + dx, U_AT[1] + dy, rot)

    # ---- planes: the GND pours on L1 / L2 / L4 and the VMID plane on L3 under the cell come from
    # floorplan.planes() (board level; the standalone build makes them too).  A block adds only
    # LOCAL zones, with a priority above the board planes (>= 10).

    # ---- exposed pad vias (ARCHITECTURE S3)
    blk.ep_vias('U1102')

    # ---- critical stub by waypoints, pad-relative: the 1.2 V switch node.  Pin-width neck out
    # of the 0.4 mm pitch row, one 45 degree jog away from the neighbouring pin, then 0.30 mm.
    sw = blk.pad('U1102', 24)
    l1 = blk.pad('L1104', 1)
    k0 = sw.end(0.30)
    k1 = (k0[0] + 0.45, k0[1] + 0.45)
    blk.neck('SW_LX_T1', [sw.xy, k0, k1])
    blk.track('SW_LX_T1', [k1, (k1[0], l1.y - 1.0), (k1[0] + 1.0, l1.y), l1.xy], 0.30)

    # ---- USB pair from pads 40 / 41 to the cell port (ARCHITECTURE 7.2)
    dp, dm = blk.pad('U1102', 40), blk.pad('U1102', 41)
    mid_x = (dp.x + dm.x) / 2
    rep = blk.diffpair('USB_T1_P', 'USB_T1_N', [(mid_x, dp.end(0.60)[1]), (mid_x, 0.0)], start=(dp, dm))

    # ---- ground ring piece with the port gap (ruling T9)
    if ring:
        blk.ring(REGION, width=1.0, gaps=RING_GAPS, via_pitch=2.5)

    # ---- everything else: the router
    rr = None
    if route:
        r = blk.router(layers=('F.Cu', 'B.Cu'), neck_max=4.0)
        rr = r.route()
    # ---- ground stitching L1 - L2 - L4 on a 2.5 mm grid in the empty right-hand part of the block;
    # every candidate that would violate a clearance, a hole rule or the region is skipped
    st = blk.stitch(geom.rect(26.0, 1.5, 38.5, 18.5), pitch=2.5, margin=0.5)
    return {'usb': rep, 'router': rr, 'stitch': [len(st[0]), len(st[1])]}
