"""The OctoTuner board layout: called by  python3 -m octopcb.build layout  on a board that was
just regenerated from the netlist (every part parked below the outline).

Order: mechanics -> planes -> block modules (blocks/<name>.py, every instance) -> integration.
A block module that does not exist yet is skipped with a note, so the blocks can be brought up
independently (use  python3 -m octopcb.build standalone <name>  while working on one block).

Integration (ARCHITECTURE 7.3: everything that crosses a zone border and is not owned by a block is
routed here, from PORTS to PORTS) - docs/layout/BOARD.md describes every item:
  * L3 split planes with SPLIT_GAP between pieces of different nets (floorplan.planes(split_gap=)),
    the leaf hubs' L3 islands cut out of the board +3V3 plane with ISLAND_GAP;
  * VMID ties: L4 copper from the power block's VMID_A / VMID_B ports across the corridor into the
    south-east corner of cell 4 / cell 5, with power vias down to the cell rows' L3 VMID pieces
    (LEAFB_EN hops to L1 in the corridor for both crossings: blocks/usb.py, blocks/usb_leaves_b.py);
  * +5V5_PRE: L4, 1.00 mm (ruling V16), from the power port (206, 103) to the rf port (38, 91.44);
  * the cell-bank ground loops TP423 / TP424 (the only parts no block places);
  * board silkscreen (title, T1..T8 at cells and LEDs, USB label, bottom JLC order-number mark),
    the RTL2832U pin-1 dots and the clipping of J1 / J401 library silk at the board edge;
  * board stitching (about 5 mm grid in open areas, 2.5 mm candidates along the edge and the zone
    borders, kept off the silk texts).
Fiducial clear areas (3 mm, L1 rule areas) are drawn by floorplan.fiducials.
"""
import math

from octopcb import blocks, floorplan, geom
from octopcb.ctx import Block

# block modules in build order (ARCHITECTURE 7.1 "Owner block"); the integrator appends his own
BLOCKS = ['cell', 'rf', 'usb', 'usb_leaves', 'power']

SPLIT_GAP = 0.60          # L3 split width between planes of different nets (task: >= 0.5 mm)
ISLAND_GAP = 0.50         # board +3V3 plane to the leaf hubs' L3 islands (rail and twist GND)
PLANE_OPEN = 0.30         # +3V3 plane: copper narrower than 2 x this is removed after the island cut-outs
P5_NET = '/Power/RF5V/+5V5_PRE'
P5_W = 1.00               # +5V5_PRE link width (ruling V16, phase 3d; was 0.50)
P5_Y = 91.80              # its lane on L4 along the ring band of the bottom cells (see BOARD.md; was 91.45)
P5_YC = 91.00             # corridor crossing, north of LEAFB_EN's L1-hop via (203.45, 92.35)
P5_YD = 90.90             # dip past the PWR_EN_5 / PWR_EN_6 port vias (177, 92) / (137, 92)
P5_DIPS = (177.0, 137.0)  # x of those vias
P5_RHO = 0.491            # mOhm per mm of 1 mm wide 35 um copper at 20 C (1.72e-8 Ohm m / 35 um)

ZOOMS = {
    'rf_front': (0.0, 38.0, 42.0, 67.0),
    'star': (100.0, 44.0, 140.0, 61.0),
    'cell1': (39.0, 12.0, 81.0, 47.0),
    'cell8': (39.0, 58.0, 81.0, 93.0),
    'hub_a': (122.0, 0.0, 165.0, 14.0),
    'hub_b': (122.0, 91.0, 165.0, 105.0),
    'twist_a': (127.0, 0.0, 138.0, 7.0),
    'twist_b': (144.0, 99.0, 155.0, 105.0),
    'root': (198.0, 0.0, 240.0, 35.0),
    'power': (198.0, 33.0, 240.0, 105.0),
    'j1': (0.0, 44.0, 16.0, 61.0),
    'j301': (226.0, 12.0, 240.0, 30.0),
    'j401_j402': (204.0, 66.0, 240.0, 104.0),
    'tie_a': (190.0, 38.0, 210.0, 50.0),
    'tie_b': (190.0, 80.0, 210.0, 95.0),
    # phase 3d: the changed areas
    'p5v5_east': (196.0, 86.0, 210.0, 105.0),       # V16: +5V5_PRE 1.0 mm, corridor crossing, LEAFB_EN hop
    'p5v5_west': (30.0, 74.0, 50.0, 96.0),          # V16: rf port on the TP406 tap, FB402 via
    'dip5': (168.0, 84.0, 186.0, 96.0),             # V16: dip past PWR_EN_5's port via; cell 5 LDO U1504 (V15)
    'dip6': (128.0, 84.0, 146.0, 96.0),             # V16: dip past PWR_EN_6's port via; cell 6 LDO U1604 (V15)
    'ldo2': (96.0, 8.0, 114.0, 22.0),               # V15: cell 2 LDO U1204, lanes T1 / T2 moved north
    'ldo3': (136.0, 8.0, 154.0, 22.0),              # V15: cell 3 LDO U1304, PWR_EN_3 via on the port
    'pwr_en4': (160.0, 3.0, 190.0, 18.0),           # V15: PWR_EN_4 at y 8.0, L4 drop to the port
    'tie_b_stitch': (198.0, 80.0, 210.0, 92.0),     # V19: border vias beside TIE_B
    'edge_h406': (108.0, 96.0, 146.0, 105.0),       # V19: y = 105 edge vias at H406 and hub B's south band
}


def build(board, route=True):
    floorplan.outline(board)
    floorplan.mounting_holes(board)
    floorplan.fiducials(board)
    floorplan.planes(board, split_gap=SPLIT_GAP)
    built = {}
    for name in BLOCKS:
        if blocks.find(name) is None:
            board.log.append(f'layout: block module blocks/{name}.py does not exist yet - skipped')
            continue
        mod = blocks.load(name)
        for inst in blocks.instances(mod):
            blk, res = blocks.run(board, mod, inst, **({} if route else {'route': False}))
            built[blk.name] = res
    rep = integrate(board)
    return {'blocks': sorted(built), 'integrate': rep}


# ====================================================================== integration
def integrate(board):
    """Integrator: tracks that cross zone borders, from PORTS to PORTS (ARCHITECTURE 7.3)."""
    blk = Block(board, 'integrate', region=geom.rect(0.0, 0.0, floorplan.BOARD_W, floorplan.BOARD_H))
    rep = {}
    rep['islands'] = island_gaps(board)
    rep['vmid'] = vmid_ties(blk)
    rep['p5v5'] = p5v5_link(blk)
    rep['loops'] = gnd_loops(blk)
    rep['silk'] = silkscreen(blk)
    rep['pin1'] = pin1_marks(blk)
    rep['edge_silk'] = edge_silk(board)
    rep['stitch'] = stitching(blk, avoid=rep['silk']['boxes'])
    return rep


# ---------------------------------------------------------------------- L3 islands
def _poly_of(z):
    import pcbnew
    o = z.Outline().Outline(0)
    return [(pcbnew.ToMM(o.CPoint(i).x), pcbnew.ToMM(o.CPoint(i).y)) for i in range(o.PointCount())]


def _set_outline(z, ps):
    import pcbnew
    z.Outline().RemoveAllContours()
    z.Outline().Append(ps)


def island_gaps(board):
    """The leaf-hub blocks pour four L3 islands (priority 12) inside the board +3V3 plane: the two hub-rail
    islands and the GND islands under the B3 twists.  A higher-priority zone only keeps the zone clearance
    (0.15-0.20 mm) from the plane it sits in; the integrated board wants every L3 split >= 0.5 mm, so the
    board +3V3 plane gets a hole of island + ISLAND_GAP around each island, and a twist GND island that
    lies closer than ISLAND_GAP to a rail island is trimmed back from it (its L4 pieces stay covered:
    checked by stats, 'L4 over L3 GND')."""
    import pcbnew
    from octopcb.pcb import FROM_MM
    l3 = board.b.GetLayerID('In2.Cu')
    zs = [z for z in board.b.Zones() if not z.GetIsRuleArea() and z.GetLayerSet().Contains(l3)]
    islands = [z for z in zs if z.GetAssignedPriority() >= 10]
    plane = [z for z in zs if z.GetZoneName().startswith('planes:+3V3')]
    out = []
    for p in plane:
        ps = p.Outline().CloneDropTriangulation()
        for z in islands:
            hole = z.Outline().CloneDropTriangulation()
            hole.Inflate(FROM_MM(ISLAND_GAP), pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, FROM_MM(0.005))
            ps.BooleanSubtract(hole)
        ps.Simplify()
        # morphological opening: no +3V3 copper narrower than 2 x PLANE_OPEN survives the cut-outs (the
        # 0.2-0.3 mm strip between the board edge and the strip A / B islands, slivers between two holes)
        keep = ps.CloneDropTriangulation()
        ps.Deflate(FROM_MM(PLANE_OPEN), pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, FROM_MM(0.005))
        ps.Inflate(FROM_MM(PLANE_OPEN), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, FROM_MM(0.005))
        ps.BooleanIntersection(keep)
        ps.Simplify()
        _set_outline(p, ps)
        out.append(f'{p.GetZoneName()}: {ps.OutlineCount()} outline(s), {sum(ps.HoleCount(i) for i in range(ps.OutlineCount()))} hole(s)')
    rails = [z for z in islands if z.GetNetname() != 'GND']
    for z in islands:
        if z.GetNetname() != 'GND':
            continue
        ps = z.Outline().CloneDropTriangulation()
        for r in rails:
            hole = r.Outline().CloneDropTriangulation()
            hole.Inflate(FROM_MM(ISLAND_GAP), pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, FROM_MM(0.005))
            ps.BooleanSubtract(hole)
        ps.Simplify()
        _set_outline(z, ps)
        bb = z.GetBoundingBox()
        out.append(f'{z.GetZoneName()}: now x {pcbnew.ToMM(bb.GetX()):.2f}-{pcbnew.ToMM(bb.GetRight()):.2f}')
    return out


# ---------------------------------------------------------------------- VMID ties
# Each tie: L4 VMID copper (zone, priority 25) from the power block's VMID_x port copper (x 204-207.6) west
# across the corridor (x 200-204; LEAFB_EN is on L1 there, HUBB on L1 does not care about L4) into the free
# south-east corner of the neighbouring cell, and 0.60 / 0.30 power vias down to that cell row's L3 VMID
# piece.  Cell 4 (top row): between the EEPROM U1403 and the ring (board x 193-198.3, y 41.9-44.3); cell 5
# (bottom row, rotated): the empty band inside its east ring (board x 194-198.3, y 84-88).
TIE_A = dict(name='VMID_A', poly=[(204.3, 42.0), (204.3, 45.5), (198.3, 45.5), (198.3, 44.30), (193.0, 44.30),
                                  (193.0, 41.90), (198.3, 41.90), (198.3, 42.0)],
             vias=[(x, y) for y in (42.60, 43.70) for x in (193.6, 194.6, 195.6, 196.6, 197.6)])
TIE_B = dict(name='VMID_B', poly=[(204.3, 84.3), (204.3, 87.7), (194.0, 87.7), (194.0, 84.3)],
             vias=[(x, y) for y in (85.40, 86.60) for x in (194.6, 195.6, 196.6, 197.6)])


def vmid_ties(blk):
    rep = {}
    for t in (TIE_A, TIE_B):
        blk.zone('VMID', 'B.Cu', t['poly'], priority=25, connect='solid', name=f"integrate:{t['name']} tie L4")
        for v in t['vias']:
            blk.via('VMID', v, power=True)
        xs = [p[0] for p in t['poly']]
        ys = [p[1] for p in t['poly']]
        rep[t['name']] = {'vias': len(t['vias']), 'x': [min(xs), max(xs)], 'y': [min(ys), max(ys)]}
    return rep


# ---------------------------------------------------------------------- +5V5_PRE
def p5v5_path():
    """+5V5_PRE from the power port (206, 103) [B.Cu, W] to the rf port (38, 91.44) [B.Cu, E, the TP406 tap], all on
    L4, P5_W wide (ruling V16).  North in the power zone's free strip x 205.5 (west of the fan header), west
    across the corridor at P5_YC (LEAFB_EN is on L1 there; its hop via at (203.45, 92.35) keeps 0.6 mm), then
    along the ring band of the four bottom cells at P5_Y: the ring vias at y 90.75 keep 0.225 mm, the PWR_EN_5..8
    lanes of leaf B (L4, y >= 92.75) 0.25 mm; at the PWR_EN_5 / PWR_EN_6 port vias (x 177 / 137, y 92) it dips
    to P5_YD inside the USB ring gap of cells 5 and 6 (no ring via between x +-2 of the port); PWR_EN_7's via
    (97, 92.75) keeps 0.225 mm.  The west end turns 45 degrees into the rf port at x 38."""
    y, yd, yc = P5_Y, P5_YD, P5_YC
    pts = [(206.0, 103.0), (205.5, 102.5), (205.5, yc + 0.5), (205.0, yc), (201.6, yc), (201.6 - (y - yc), y)]
    for x in P5_DIPS:
        h = y - yd
        pts += [(x + 0.4 + h, y), (x + 0.4, yd), (x - 0.4, yd), (x - 0.4 - h, y)]
    pts += [(38.0 + 0.36, y), (38.0, 91.44)]
    return [(round(a, 3), round(b, 3)) for a, b in pts]


def p5v5_link(blk):
    pts = p5v5_path()
    blk.track(P5_NET, pts, P5_W, layer='B.Cu')
    return {'length': round(geom.length(pts), 3), 'width': P5_W, 'layer': 'B.Cu', 'points': pts,
            'r_mohm_20c': round(geom.length(pts) * P5_RHO / P5_W, 1)}


# ---------------------------------------------------------------------- ground loops
LOOPS = {'TP423': (190.0, 6.0), 'TP424': (190.0, 99.0)}   # 'Place': cell bank T1-T4 / T5-T8 (strip A / B east)


def gnd_loops(blk):
    rep = {}
    for ref, (x, y) in LOOPS.items():
        blk.place(ref, x, y, 0, ref_text='hide')
        for dx in (-2.65, 2.65):
            v = (round(x + dx, 3), y)
            blk.track('GND', [(x, y), v], 0.50)
            blk.via('GND', v)
        blk.text('GND', x, round(y - 2.5 if y < 50 else y + 2.5, 3), size=1.0)
        rep[ref] = (x, y)
    return rep


# ---------------------------------------------------------------------- stitching
def _courtyards(board):
    """Shapely union of every placed footprint's courtyard (F.CrtYd), for keeping stitching vias out
    from under part bodies."""
    import pcbnew
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    polys = []
    for fp in board.b.GetFootprints():
        ps = fp.GetCourtyard(pcbnew.F_CrtYd)
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            pts = [(pcbnew.ToMM(o.CPoint(j).x), pcbnew.ToMM(o.CPoint(j).y)) for j in range(o.PointCount())]
            if len(pts) >= 3:
                polys.append(Polygon(pts).buffer(0))
    return unary_union(polys)


def _rule_areas(board):
    """Union of the rule areas (other than the B1 escape zones) - cut-outs, antipads, crystal and RF input
    keep-outs: no board stitching inside them."""
    import pcbnew
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    out = []
    for z in board.b.Zones():
        if not z.GetIsRuleArea() or z.GetZoneName().startswith('ESCAPE_'):
            continue
        o = z.Outline().Outline(0)
        out.append(Polygon([(pcbnew.ToMM(o.CPoint(j).x), pcbnew.ToMM(o.CPoint(j).y)) for j in range(o.PointCount())]))
    return unary_union(out)


def _outer_non_gnd(board):
    """Union of the copper zones on L1 / L4 that carry another net than GND (the VMID ties, the power
    block's pours): a GND stitching via inside one would only punch a hole into that copper."""
    import pcbnew
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    out = []
    for z in board.b.Zones():
        if z.GetIsRuleArea() or z.GetNetname() == 'GND':
            continue
        ls = z.GetLayerSet()
        if not (ls.Contains(pcbnew.F_Cu) or ls.Contains(pcbnew.B_Cu)):
            continue
        o = z.Outline().Outline(0)
        out.append(Polygon([(pcbnew.ToMM(o.CPoint(j).x), pcbnew.ToMM(o.CPoint(j).y))
                            for j in range(o.PointCount())]).buffer(0))
    return unary_union(out)


def _gnd_vias(board):
    import pcbnew
    return [(pcbnew.ToMM(t.GetPosition().x), pcbnew.ToMM(t.GetPosition().y)) for t in board.b.GetTracks()
            if t.GetClass() == 'PCB_VIA' and t.GetNetname() == 'GND']


GRID = 5.0                # open-area stitching pitch
EDGE_PITCH = 2.5          # candidates along the board edge and the zone borders
EDGE_INSET = (0.9, 1.4, 1.9)
NEAR = 2.0                # an existing GND via within this distance makes a grid candidate redundant
BORDER_OFFSETS = (0.0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9, 1.2, -1.2, 1.5, -1.5, 1.8, -1.8)   # across a zone border
# open-area grid: when the grid point itself is refused, these offsets are tried in turn (phase 3d, ruling V19: without
# them a refused grid point left holes of up to 4.4 mm radius, e.g. at TP407, L402, L403, R403)
GRID_ALT = ((0.0, 0.0), (0.5, 0.0), (-0.5, 0.0), (0.0, 0.5), (0.0, -0.5), (0.5, 0.5), (-0.5, 0.5), (0.5, -0.5),
            (-0.5, -0.5), (1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0), (1.0, 1.0), (-1.0, 1.0), (1.0, -1.0),
            (-1.0, -1.0))
# Phase 3d (ruling V19): sites the edge and border walks cannot reach.  PORT_GAP: cell-local, on the ring row between
# the cell's USB pair (local x 20.0) and its PWR_EN port (23.0), where the ring has no via (local 17.5 -> 25.0: 7.5 mm
# along the bottom cells' edge); in every cell, so that the cells stay alike.  0.40 mm from the pair's P line (GND is
# exempt from the USB90 0.5 mm rule), 0.33 mm from the +5V5_PRE lane on L4 in the bottom row.
PORT_GAP = (21.0, 1.25)
STITCH_EXTRA = [
    [(204.2, 83.7), (204.2, 83.55), (204.2, 83.4)],      # x = 204 border, north of the TIE_B VMID band (L4 y 84.3-87.7)
    [(204.4, 88.35), (204.4, 88.5), (204.4, 88.65)],     # x = 204 border, south of it (was 7.6 mm, y 82.2-89.8)
    [(116.25, 102.1), (116.0, 102.1), (116.25, 102.3)],  # y = 105 edge, west of H406, between OCS_N3 and PRTPWR4
    [(139.25, 103.2), (139.25, 103.0), (139.25, 103.4)],  # y = 105 edge, under hub B's south band (CFG_SEL0 / SEL1)
]


def _cells_union():
    from shapely.geometry import box
    from shapely.ops import unary_union
    return unary_union([box(*floorplan.cell_box(k)) for k in range(1, 9)])


def stitching(blk, avoid=()):
    """Board stitching vias (GND, 0.45 / 0.20, L1-L2-L3(GND)-L4): (1) along the board edge, 2.5 mm pitch at
    0.9 / 1.4 / 1.9 mm inset; (2) along the zone borders of ARCHITECTURE 7.1 that are not cell edges (the
    cell rings already stitch those at 2.5 mm), 2.5 mm pitch, offsets 0 to +-1.8 mm in 0.3 mm steps,
    the first that passes (x = 203.7 is the only free line between LEAFB_EN on L4 and the power parts);
    (2b) phase 3d (V19): one via per cell at PORT_GAP and the sites of STITCH_EXTRA (first alternative that
    passes); (3) a 5 mm grid in the open areas outside the cells, each point with the GRID_ALT offsets as
    alternatives.  A candidate is dropped when it lies under a part
    courtyard (+0.2 mm), inside a rule area (+0.3 mm), inside an L1 / L4 zone of another net (+0.4 mm),
    under a board silkscreen text (avoid: its boxes, +0.3 mm), within NEAR of an existing GND via (grid
    only), or when the toolkit's via check (clearances, hole rules, RF / USB margins) refuses it."""
    from shapely.geometry import Point, box
    from shapely.ops import unary_union
    board = blk.board
    crt = _courtyards(board).buffer(0.2)
    ra = unary_union([_rule_areas(board).buffer(0.3), _outer_non_gnd(board).buffer(0.4)]
                     + [box(*b).buffer(0.3) for b in avoid])
    cells = _cells_union()
    W, H = floorplan.BOARD_W, floorplan.BOARD_H

    def ok_static(x, y):
        p = Point(x, y)
        return not crt.contains(p) and not ra.contains(p)

    def snap(v):
        return round(round(v / 0.05) * 0.05, 3)

    placed = {'edge': 0, 'border': 0, 'port': 0, 'extra': 0, 'grid': 0}
    # (1) board edge: walk the straight parts of the outline
    edge_lines = [((2.0, 0.0), (W - 2.0, 0.0), (0, 1)), ((W, 2.0), (W, H - 2.0), (-1, 0)),
                  ((W - 2.0, H), (2.0, H), (0, -1)), ((0.0, H - 2.0), (0.0, 2.0), (1, 0))]
    for a, b, n in edge_lines:
        L = geom.dist(a, b)
        k = int(L // EDGE_PITCH)
        cands = []
        for i in range(k + 1):
            t = (i * EDGE_PITCH + (L - k * EDGE_PITCH) / 2) / L
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            cands.append([(snap(x + n[0] * d), snap(y + n[1] * d)) for d in EDGE_INSET])
        placed['edge'] += _place_alternatives(blk, cands, ok_static)
    # (2) zone borders that are not cell edges
    borders = [((40.0, 0.0), (40.0, 13.0)), ((40.0, 92.0), (40.0, 105.0)),     # rf | strips
               ((40.0, 46.0), (40.0, 59.0)),                                    # rf | spine (rf block: link port)
               ((200.0, 0.0), (200.0, 13.0)), ((200.0, 92.0), (200.0, 105.0)),  # strips | root / corridor
               ((200.0, 46.0), (200.0, 59.0)),                                  # spine | corridor
               ((204.0, 34.0), (204.0, 105.0)),                                 # corridor | power
               ((200.0, 34.0), (240.0, 34.0))]                                  # root | power
    for a, b in borders:
        L = geom.dist(a, b)
        k = max(1, int(L // EDGE_PITCH))
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = (-u[1], u[0])
        cands = []
        for i in range(k + 1):
            t = i * L / k
            x, y = a[0] + u[0] * t, a[1] + u[1] * t
            alts = []
            for d in BORDER_OFFSETS:
                cx, cy = snap(x + n[0] * d), snap(y + n[1] * d)
                if 0.9 <= cx <= W - 0.9 and 0.9 <= cy <= H - 0.9 and not cells.contains(Point(cx, cy)):
                    alts.append((cx, cy))
            cands.append(alts)
        placed['border'] += _place_alternatives(blk, cands, ok_static)
    # (2b) phase 3d (V19): the ring gap at each cell's port, and the sites of STITCH_EXTRA
    cands = [[tuple(round(v, 3) for v in geom.Transform(*floorplan.cell_transform(k)).pt(*PORT_GAP))]
             for k in range(1, 9)]
    placed['port'] = _place_alternatives(blk, cands, ok_static)
    placed['extra'] = _place_alternatives(blk, [list(a) for a in STITCH_EXTRA], ok_static)
    # (3) open-area grid (outside the cells), staggered
    existing = _gnd_vias(board)
    from shapely.strtree import STRtree
    tree = STRtree([Point(p) for p in existing])
    cands = []
    row = 0
    y = 2.5
    while y <= H - 2.0:
        x = 2.5 + (GRID / 2 if row % 2 else 0.0)
        while x <= W - 2.0:
            p = Point(x, y)
            if not cells.buffer(0.3).contains(p) and not tree.query(p.buffer(NEAR)).size:
                alts = [(snap(x + dx), snap(y + dy)) for dx, dy in GRID_ALT]
                cands.append([q for q in alts if 0.9 <= q[0] <= W - 0.9 and 0.9 <= q[1] <= H - 0.9
                              and not cells.buffer(0.3).contains(Point(*q))])
            x += GRID
        y += GRID / 2
        row += 1
    placed['grid'] += _place_alternatives(blk, cands, ok_static)
    return placed


def _place_alternatives(blk, cands, ok_static):
    """cands: list of lists of alternative positions (board = local frame here); the first alternative
    that passes the static filter and the toolkit's via check is placed.  Tiled so that the obstacle maps
    stay small."""
    from octopcb import rules, shapes
    size, drill = rules.VIA
    item = blk._via_item('GND', size, drill)
    flat = [p for alts in cands for p in alts]
    if not flat:
        return 0
    n = 0
    tiles = {}
    for alts in cands:
        alts = [p for p in alts if ok_static(*p)]
        if not alts:
            continue
        key = (int(alts[0][0] // 30), int(alts[0][1] // 30))
        tiles.setdefault(key, []).append(alts)
    for key in sorted(tiles):
        group = tiles[key]
        xs = [p[0] for alts in group for p in alts]
        ys = [p[1] for alts in group for p in alts]
        sp = blk._space((min(xs), min(ys), max(xs), max(ys)))
        for alts in group:
            for (x, y) in alts:
                if sp.via_ok(item, x, y):
                    blk.via('GND', x, y)
                    for s in shapes.via_shapes('GND', item.cls, x, y, size, drill):
                        sp.add(s)
                    n += 1
                    break
    return n


# ---------------------------------------------------------------------- silkscreen
# Board texts (task step 4).  Positions were chosen on the renders and checked free of pads, part silk and
# vias (scratch check: text box + 0.2 mm).  No names, no date: the revision letter only.
TITLE = ('OctoTuner rev A', 20.0, 24.0, 2.0)       # rf zone, open area north of the antenna input
# above the USB-C receptacle J301 (HS HOST label beside it); phase 3d: 0.5 mm west (was 236.5) so that the edge
# stitching at x 239.1, y 10.0 / 12.5 clears the text box (V19: 7.5 mm gap, y 7.5-15)
USB_TEXT = ('USB', 236.0, 11.0, 1.5)
JLC_TEXT = ('JLCJLCJLCJLC', 20.0, 32.95, 1.0)      # B.SilkS: JLC order-number placeholder, rf zone, mirrored, between via rows
CELL_NUM = (3.8, 14.0, 2.0)                        # cell-local: free band west of the R860 group (T5-T8: east)
# cell-local: beside the activity LED D1k02 (local 36.2, 3.0), east of its resistor R1k19 (local 36.2, 4.6); phase 3d:
# moved from (37.9, 3.5) after the cell moved the LED 0.7 mm east (the label touched its pad 2: silk_over_copper x 8)
LED_NUM = (38.0, 4.6, 1.0)


def silkscreen(blk):
    """'OctoTuner rev A', T1..T8 in every cell (2 mm) and beside every activity LED (1 mm), 'USB' at J301,
    the JLC order-number placeholder on the bottom silk.  The blocks already wrote 'ANT 75R', the P5 jack
    text, the S16 fan text and the test-pad net names (checked in BOARD.md).  Returns the text boxes so
    that the board stitching keeps out from under them."""
    import pcbnew
    boxes, texts = [], []

    def put(txt, x, y, size, layer='F.SilkS'):
        t = blk.text(txt, x, y, layer=layer, size=size)
        if layer.startswith('B.'):
            t.SetMirrored(True)
        r = t.GetBoundingBox()
        boxes.append((pcbnew.ToMM(r.GetX()), pcbnew.ToMM(r.GetY()), pcbnew.ToMM(r.GetRight()),
                      pcbnew.ToMM(r.GetBottom())))
        texts.append((txt, layer, round(x, 3), round(y, 3), size))

    put(*TITLE)
    put(*USB_TEXT)
    put(*JLC_TEXT, layer='B.SilkS')
    for k in range(1, 9):
        tf = geom.Transform(*floorplan.cell_transform(k))
        put(f'T{k}', *tf.pt(*CELL_NUM[:2]), CELL_NUM[2])
        put(f'T{k}', *tf.pt(*LED_NUM[:2]), LED_NUM[2])
    return {'texts': texts, 'boxes': boxes}


PIN1_DOT = (-3.0, -3.5, 0.2)     # U1x02 footprint-local centre and diameter of the replacement pin-1 dot


def pin1_marks(blk):
    """Every IC carries its library pin-1 mark (checked in BOARD.md).  Integrator change to the cell
    block's parts: the QFN-48 library arrow of the RTL2832U U1x02 sits between C1x17 and C1x18 and is
    clipped by C1x17's mask opening (DRC silk_over_copper, 8x); it is replaced by a filled 0.4 mm silk dot
    just outside the pin-1 corner of the body, >= 0.3 mm from every mask opening."""
    import pcbnew
    rep = []
    for k in range(1, 9):
        fp = blk.board.b.FindFootprintByReference(f'U1{k}02')
        if fp is None:
            continue
        for g in list(fp.GraphicalItems()):
            if g.GetClass() == 'PCB_SHAPE' and g.GetLayer() == pcbnew.F_SilkS and g.GetShapeStr() == 'Polygon':
                fp.Remove(g)
        c = fp.GetPosition()
        ox, oy = geom.Transform((0.0, 0.0), fp.GetOrientationDegrees()).pt(PIN1_DOT[0], PIN1_DOT[1])
        x, y = pcbnew.ToMM(c.x) + ox, pcbnew.ToMM(c.y) + oy
        d = blk.graphic_circle((x, y), PIN1_DOT[2] / 2, 'F.SilkS', width=PIN1_DOT[2])
        d.SetFilled(True)
        rep.append((fp.GetReference(), round(x, 3), round(y, 3)))
    return rep


EDGE_SILK_INSET = 0.25            # silk to board edge (rule 0.15 + half the 0.12 mm line)


def edge_silk(board, refs=('J1', 'J401')):
    """The library body outlines of the two edge connectors run to / past the board edge (J1 flange line
    at x = 0, J401 body to x = 240.1): clipped to EDGE_SILK_INSET inside the outline, removed where
    nothing is left.  Integrator change to rf (J1) and power (J401) parts' silk."""
    import pcbnew
    from shapely.geometry import LineString, box
    from octopcb.pcb import FROM_MM
    inner = box(EDGE_SILK_INSET, EDGE_SILK_INSET, floorplan.BOARD_W - EDGE_SILK_INSET,
                floorplan.BOARD_H - EDGE_SILK_INSET)
    rep = []
    for ref in refs:
        fp = board.b.FindFootprintByReference(ref)
        if fp is None:
            continue
        for g in list(fp.GraphicalItems()):
            if g.GetClass() != 'PCB_SHAPE' or g.GetLayer() != pcbnew.F_SilkS or g.GetShapeStr() != 'Line':
                continue
            a, b = g.GetStart(), g.GetEnd()
            ln = LineString([(pcbnew.ToMM(a.x), pcbnew.ToMM(a.y)), (pcbnew.ToMM(b.x), pcbnew.ToMM(b.y))])
            if inner.contains(ln):
                continue
            cut = ln.intersection(inner)
            if cut.is_empty or cut.length < 0.2:
                fp.Remove(g)
                rep.append(f'{ref}: removed {list(ln.coords)}')
                continue
            (x0, y0), (x1, y1) = list(cut.coords)[0], list(cut.coords)[-1]
            g.SetStart(pcbnew.VECTOR2I(FROM_MM(x0), FROM_MM(y0)))
            g.SetEnd(pcbnew.VECTOR2I(FROM_MM(x1), FROM_MM(y1)))
            rep.append(f'{ref}: clipped to ({x0:.2f},{y0:.2f})-({x1:.2f},{y1:.2f})')
    return rep
