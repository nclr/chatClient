"""PROOF block (not the real layout): leaf hub A (U302) with its rail parts in USB strip A, and the
USB90 pair USB_T1_P / USB_T1_N from the hub's port-1 pins to the port of tuner cell 1.

Frame: origin at the top-left corner of the strip piece, x right, y down; y = 13 is the border
to the cells (the cell-1 USB port sits at local (20.0, 13.0)).

This is also the worked example of design/pcb/README.md: placement relative to pads, EP vias,
a differential pair between two pad pairs, plane connections and the router.
"""
from octopcb import geom

NAME = 'usb_demo'
REGION = geom.rect(0.0, 0.0, 60.0, 13.0)
PORTS = [                                                  # where the pair leaves towards cell 1
    dict(name='T1_N', net='USB_T1_N', x=19.76, y=13.0, layer='F.Cu', dir='S'),
    dict(name='T1_P', net='USB_T1_P', x=20.24, y=13.0, layer='F.Cu', dir='S'),
]
# nets of U302 whose other parts are not on the proof board: nothing to connect, listed for the record
ALLOW_UNCONNECTED = []
PAIR_Y = 4.75                                              # the pair runs east at this height
HUB_X = 49.8                                               # makes the pair 40 mm from pad to pad


def parts():
    return ['U302', 'FB331', 'C330', 'C331', 'C332', 'C333', 'C334', 'C335', 'C336']


def instances():
    return [dict(name=NAME, origin=(40.0, 0.0), rot=0)]


def build(blk, route=True):
    # ---- placement: the hub so that the middle of its pads 1 / 2 lies on the pair's centre line
    blk.place('U302', HUB_X, PAIR_Y + 1.75, 0)
    dm, dp = blk.pad('U302', 1), blk.pad('U302', 2)        # USBDM_DN1, USBDP_DN1 (west side)
    assert dm.net == blk.net('USB_T1_N') and dp.net == blk.net('USB_T1_P')
    # decoupling at the rail pins, each placed relative to its pin (distance beyond the pad end,
    # shift to the left of the escape direction, facing pad)
    for ref, pin in (('C331', 5), ('C332', 10), ('C333', 15), ('C334', 23), ('C335', 29), ('C336', 36)):
        blk.place_facing(ref, blk.pad('U302', pin), 1.20, 0.0, pad='1')    # one 100n per rail pin
    blk.place('C330', HUB_X + 6.4, PAIR_Y - 1.0, 90)                       # 10u bulk
    blk.place('FB331', HUB_X + 6.4, PAIR_Y + 2.2, 90)                      # +3V3 (pad 1) -> +3V3_HUB1
    blk.ep_vias('U302')                                                    # 9 GND vias in the masked cross

    # ---- the pair: centre line from the hub pads to the cell port, two 45 degree bends.
    # The first point lies on the symmetry axis of the two pads, 0.60 mm beyond their outer ends.
    y_mid = (dm.y + dp.y) / 2
    x_start = dm.end(0.60)[0]
    port_x = (PORTS[0]['x'] + PORTS[1]['x']) / 2
    rep = blk.diffpair('USB_T1_P', 'USB_T1_N',
                       [(x_start, y_mid), (port_x + 3.0, y_mid), (port_x, y_mid + 3.0), (port_x, 13.0)],
                       start=(dp, dm))
    # ground-return vias beside the pair (spec 05 3.5), skipped where they would violate anything
    blk.fence([(x_start - 1.0, y_mid), (port_x + 3.0, y_mid), (port_x, y_mid + 3.0), (port_x, 12.0)],
              pitch=5.0, offset=1.2)

    # ---- the rest (rail, decoupling, reset pair of pins, plane connections): the router
    rr = None
    if route:
        rr = blk.router(layers=('F.Cu', 'B.Cu')).route()
    return {'usb': rep, 'router': rr}
