"""The PCB floorplan decree (docs/ARCHITECTURE.md section 7) as data and board-level helpers.

Board coordinates: origin at the top-left board corner, x right, y DOWN, millimetres, top view.
Nothing in here is a design choice of this toolkit: every number is copied from section 7.
"""
import math

from . import geom
from .ctx import Block, cell_net_map, cell_ref_map
from .pcb import FROM_MM

BOARD_W, BOARD_H = 240.0, 105.0
CORNER_R = 2.0

# 7.1 Zones: name, x range, y range, owner block, net of the layer-3 plane under the zone
ZONES = [
    dict(name='rf', title='RF front end', x=(0, 40), y=(0, 105), owner='rf', l3='GND'),
    dict(name='spine', title='RF spine', x=(40, 200), y=(46, 59), owner='rf', l3='GND'),
    dict(name='cells_top', title='Tuner cells T1..T4', x=(40, 200), y=(13, 46), owner='cell', l3='VMID'),
    dict(name='cells_bottom', title='Tuner cells T8..T5 (west to east, ruling B4)', x=(40, 200), y=(59, 92), owner='cell', l3='VMID'),
    dict(name='usb_a', title='USB strip A', x=(40, 200), y=(0, 13), owner='usb', l3='+3V3'),
    dict(name='usb_b', title='USB strip B', x=(40, 200), y=(92, 105), owner='usb', l3='+3V3'),
    dict(name='usb_root', title='USB root', x=(200, 240), y=(0, 34), owner='usb', l3='+3V3'),
    dict(name='usb_corridor', title='USB corridor', x=(200, 204), y=(34, 105), owner='usb', l3='+3V3'),   # ruling L5
    dict(name='power', title='Power', x=(204, 240), y=(34, 105), owner='power', l3='VMID'),
]
ZONE = {z['name']: z for z in ZONES}

# 7.1 mechanics
MOUNTING_HOLES = [(4.0, 4.0), (236.0, 4.0), (4.0, 101.0), (236.0, 101.0), (120.0, 4.5), (120.0, 100.5)]
MOUNTING_KEEPOUT_R = 4.5
MOUNTING_REFS = ['H401', 'H402', 'H403', 'H404', 'H405', 'H406']
FIDUCIALS = [(8.0, 12.0), (232.0, 12.0), (8.0, 93.0)]
FIDUCIAL_REFS = ['FID401', 'FID402', 'FID403']
FIDUCIAL_CLEAR = 3.0
CONNECTORS = {                      # decreed positions (edge, coordinate along the edge)
    'J1': dict(what='F connector', edge='left', x=0.0, y=52.5),
    'J301': dict(what='USB-C', edge='right', x=240.0, y=14.0),
    'J401': dict(what='DC jack', edge='right', x=240.0, y=78.0),
}

# 7.2 tuner cell
CELL_W, CELL_H = 40.0, 33.0
CELL_REGION = geom.rect(0.0, 0.0, CELL_W, CELL_H)
CELL_PORTS = [                      # cell-LOCAL frame, written with the cell-1 net names
    dict(name='RF_IN', net='RF_T1', x=20.00, y=33.0, layer='F.Cu', dir='S'),
    dict(name='USB_N', net='USB_T1_N', x=19.76, y=0.0, layer='F.Cu', dir='N'),
    dict(name='USB_P', net='USB_T1_P', x=20.24, y=0.0, layer='F.Cu', dir='N'),
    dict(name='PWR_EN', net='PWR_EN_1', x=23.00, y=0.0, layer='F.Cu', dir='N'),
]
# interruptions of the 1.0 mm ground ring (boxes x0, y0, x1, y1 in the cell frame)
CELL_RING_GAPS = [(18.5, 32.0, 21.5, 33.0),        # RF_IN: x 18.5-21.5 on the spine edge
                  (18.5, 0.0, 24.0, 1.0)]          # USB pair + PWR_EN: x 18.5-24.0 on the USB edge

# 7.3 fixed interface points between blocks (board coordinates)
LINK50_PORT = dict(name='RF_LINK50', net='/RF/RF_LINK50', x=40.0, y=52.5, layer='F.Cu', dir='E')


def zone_rect(name):
    z = ZONE[name]
    return geom.rect(z['x'][0], z['y'][0], z['x'][1], z['y'][1])


def zone_at(x, y):
    """Name of the floorplan zone that holds a board point (None outside the board)."""
    for z in ZONES:
        if z['x'][0] <= x <= z['x'][1] and z['y'][0] <= y <= z['y'][1]:
            return z['name']
    return None


def regions():
    """Floorplan zones as DRC summary regions."""
    return [{'name': f"zone:{z['name']}", 'polygon': zone_rect(z['name'])} for z in ZONES]


# ---------------------------------------------------------------------- tuner cells
def cell_transform(k):
    """(origin, rotation) of the cell-local frame of cell k (1..8) on the board.
    Top row k = 1..4:    local (x, y) -> board (40 k + x, 13 + y)            rotation 0
    Bottom row k = 5..8: local (x, y) -> board (400 - 40 k - x, 92 - y)      rotation 180 (rulings S9, B4)
    Ruling B4: the tuner numbers run clockwise round the board, T1-T4 west to east in the top row and
    T5-T8 EAST to west in the bottom row (T5 at x 160-200, T8 at x 40-80), so that leaf B's port 1
    leaves towards T5 without a crossing (ruling U5 unchanged)."""
    if 1 <= k <= 4:
        return (40.0 * k, 13.0), 0
    if 5 <= k <= 8:
        return (400.0 - 40.0 * k, 92.0), 180
    raise ValueError('cell number must be 1..8')


def cell_box(k):
    """Board rectangle (x0, y0, x1, y1) of cell k (the 40 x 33 mm cell region on the board)."""
    origin, rot = cell_transform(k)
    pts = geom.Transform(origin, rot).pts(CELL_REGION)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def cell_at(x, y):
    """Number of the cell whose region holds a board point, or None."""
    for k in range(1, 9):
        x0, y0, x1, y1 = cell_box(k)
        if x0 <= x <= x1 and y0 <= y <= y1:
            return k
    return None


def cell_block(board, k, name=None, region=None, ports=None):
    """Block context of tuner cell k: transform, reference map n -> n + 100 (k-1), net map
    _T1 -> _Tk / RF_T1 -> RF_Tk / USB_T1_x -> USB_Tk_x / PWR_EN_1 -> PWR_EN_k."""
    origin, rot = cell_transform(k)
    return Block(board, name or f'cell{k}', origin=origin, rot=rot, refmap=cell_ref_map(k),
                 netmap=cell_net_map(k), region=region or CELL_REGION,
                 ports=CELL_PORTS if ports is None else ports)


def cell_instances(cells=range(1, 9), prefix='cell'):
    """Instance list for a block module written in the cell frame: one dict(name, origin, rot,
    refmap, netmap) per cell (use as the module's ``instances()``)."""
    out = []
    for k in cells:
        origin, rot = cell_transform(k)
        out.append(dict(name=f'{prefix}{k}', origin=origin, rot=rot, refmap=cell_ref_map(k), netmap=cell_net_map(k)))
    return out


def cell_port(k, name):
    """Board position and direction of a cell port: dict(net, x, y, layer, dir)."""
    origin, rot = cell_transform(k)
    tf = geom.Transform(origin, rot)
    p = next(p for p in CELL_PORTS if p['name'] == name)
    x, y = tf.pt(p['x'], p['y'])
    return {'name': name, 'net': cell_net_map(k)(p['net']), 'x': x, 'y': y, 'layer': p['layer'],
            'dir': geom.side_of(*tf.vec(*geom.DIRS[p['dir']]))}


def all_cell_ports():
    return [dict(cell_port(k, p['name']), block=f'cell{k}') for k in range(1, 9) for p in CELL_PORTS]


# ---------------------------------------------------------------------- board-level items
def outline(board, x0=0.0, y0=0.0, x1=BOARD_W, y1=BOARD_H, radius=CORNER_R):
    board.outline_rect(x0, y0, x1, y1, radius)


def mech_block(board):
    """The block that owns outline-level mechanics (mounting holes, fiducials)."""
    for b in board.blocks:
        if b.name == 'mech':
            return b
    return Block(board, 'mech', region=geom.rect(0.0, 0.0, BOARD_W, BOARD_H))


def mounting_holes(board, keepout=True):
    """Place H401..H406 at the decreed positions; optionally a no-footprint courtyard circle is
    documented on Dwgs.User (4.5 mm radius: 'keep free of parts')."""
    blk = mech_block(board)
    for ref, (x, y) in zip(MOUNTING_REFS, MOUNTING_HOLES):
        if ref in board.fps:
            blk.place(ref, x, y, 0, ref_text='hide')
            if keepout:
                blk.graphic_circle((x, y), MOUNTING_KEEPOUT_R, 'Dwgs.User', 0.1)
    return blk


def fiducials(board):
    """The three fiducials (1 mm dot, 2 mm mask opening) and, around each, an L1 rule area of FIDUCIAL_CLEAR
    diameter (no pour, track or via of another net: 7.1 "3 mm clear of other copper", read as a clear
    circle three times the dot diameter)."""
    blk = mech_block(board)
    r = FIDUCIAL_CLEAR / 2 / math.cos(math.pi / 24)          # 24-gon circumscribing the clear circle
    for ref, (x, y) in zip(FIDUCIAL_REFS, FIDUCIALS):
        if ref in board.fps:
            blk.place(ref, x, y, 0, ref_text='hide')
            poly = [(round(x + r * math.cos(math.pi * (2 * i + 1) / 24), 4), round(y + r * math.sin(math.pi * (2 * i + 1) / 24), 4))
                    for i in range(24)]
            blk.keepout('F.Cu', poly, tracks=True, vias=True, copper=True, pads=False, name=f'mech:{ref} clear')
    return blk


def _clip(r, box):
    x0, y0, x1, y1 = max(r[0], box[0]), max(r[1], box[1]), min(r[2], box[2]), min(r[3], box[3])
    return (x0, y0, x1, y1) if x1 - x0 > 1e-6 and y1 - y0 > 1e-6 else None


def planes(board, box=None, l1=True, l3_inset=0.0, split_gap=None):
    """The board-level copper planes of the decree, clipped to ``box`` (x0, y0, x1, y1; default =
    the whole board):
      L1 (optional) and L4: GND pour;  L2: GND, unbroken;
      L3: GND everywhere at priority 0, and one zone per row of the zones table whose plane is not
          GND (VMID, +3V3) at priority 1 - the split lines are the zone borders, the gap is the
          zone clearance.
    split_gap (the integrated board, docs/layout/BOARD.md): L3 is built from explicit pieces for
          every net of the table, GND included (rf front end + spine), each piece pulled back by
          split_gap / 2 from every table line, so that every L3 split is at least split_gap wide
          (instead of the zone clearance).
    Returns the block that owns them ('planes')."""
    box = box or (0.0, 0.0, BOARD_W, BOARD_H)
    blk = Block(board, 'planes', region=geom.rect(*box))
    full = geom.rect(*box)
    layers = (['F.Cu'] if l1 else []) + ['In1.Cu', 'B.Cu']
    blk.zone('GND', layers, full, priority=0, connect='tht_thermal', name='planes:GND')
    if split_gap is not None:
        return _split_planes(board, blk, box, split_gap)
    blk.zone('GND', 'In2.Cu', full, priority=0, connect='tht_thermal', name='planes:GND L3')
    # one zone per connected piece of each rail: rows of the table that touch are merged, because
    # KiCad reports abutting zones of equal priority as intersecting.  The four +3V3 rows (strip A,
    # root, corridor, strip B) form ONE piece since ruling L5: the corridor x 200-204 runs down to
    # y = 105 and meets strip B along its whole 4 mm width on the line y 92-105.
    import pcbnew
    rails = {}
    for z in ZONES:
        if z['l3'] == 'GND':
            continue
        r = _clip((z['x'][0], z['y'][0], z['x'][1], z['y'][1]), box)
        if r is None or not board.has_net(z['l3']):
            continue                                   # outside the box / no pad of that rail on a partial board
        rails.setdefault(z['l3'], []).append((r, z['name']))
    for net in sorted(rails):
        ps = pcbnew.SHAPE_POLY_SET()
        for r, _ in rails[net]:
            one = pcbnew.SHAPE_POLY_SET()
            one.NewOutline()
            for x, y in geom.rect(r[0] + l3_inset, r[1] + l3_inset, r[2] - l3_inset, r[3] - l3_inset):
                one.Append(FROM_MM(x), FROM_MM(y))
            ps.BooleanAdd(one)
        ps.Simplify()
        # pull every piece 0.05 mm back from the table lines (two pieces of one rail that meet in
        # a single point would otherwise also "intersect"; none does in the table as ruled)
        ps.Deflate(FROM_MM(0.05), pcbnew.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS, FROM_MM(0.005))
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            poly = [(round(pcbnew.ToMM(o.CPoint(j).x), 4), round(pcbnew.ToMM(o.CPoint(j).y), 4))
                    for j in range(o.PointCount())]
            names = '+'.join(n for r, n in rails[net]
                             if geom.point_in_poly(poly, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2))
            blk.zone(net, 'In2.Cu', poly, priority=1, connect='tht_thermal', name=f'planes:{net} L3 {names}')
    return blk


def _split_planes(board, blk, box, gap):
    """L3 as explicit pieces per net (GND / VMID / +3V3), every piece pulled back gap / 2 from the
    table lines (and from the board edge), priority 1.  Rows of one net that touch are one piece."""
    import pcbnew
    nets = {}
    for z in ZONES:
        r = _clip((z['x'][0], z['y'][0], z['x'][1], z['y'][1]), box)
        if r is None or not board.has_net(z['l3']):
            continue
        nets.setdefault(z['l3'], []).append((r, z['name']))
    for net in sorted(nets):
        ps = pcbnew.SHAPE_POLY_SET()
        for r, _ in nets[net]:
            one = pcbnew.SHAPE_POLY_SET()
            one.NewOutline()
            for x, y in geom.rect(*r):
                one.Append(FROM_MM(x), FROM_MM(y))
            ps.BooleanAdd(one)
        ps.Simplify()
        ps.Deflate(FROM_MM(gap / 2), pcbnew.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS, FROM_MM(0.005))
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            poly = [(round(pcbnew.ToMM(o.CPoint(j).x), 4), round(pcbnew.ToMM(o.CPoint(j).y), 4))
                    for j in range(o.PointCount())]
            names = '+'.join(n for r, n in nets[net]
                             if geom.point_in_poly(poly, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2))
            blk.zone(net, 'In2.Cu', poly, priority=1, connect='tht_thermal', name=f'planes:{net} L3 {names}')
    return blk


def table():
    """Printable zones table."""
    rows = [f"{'zone':14s} {'x':>9s} {'y':>9s}  {'owner':6s} L3"]
    for z in ZONES:
        rows.append(f"{z['name']:14s} {z['x'][0]:4.0f}-{z['x'][1]:<4.0f} {z['y'][0]:4.0f}-{z['y'][1]:<4.0f}  "
                    f"{z['owner']:6s} {z['l3']}")
    return '\n'.join(rows)
