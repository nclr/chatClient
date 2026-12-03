"""RF front end and RF spine (docs/ARCHITECTURE.md 7.1 zones 'RF front end' x 0-40 and 'RF spine' x 40-200,
y 46-59; rulings R4, S1, S8, S18, S19, S20, S24, S25, S26).

Frame: the block is instantiated once at the board origin, unrotated: LOCAL = BOARD coordinates (mm, y down).

Signal path, left to right (docs/footprints/rf.md section 7, design/sheets/rf_frontend.py):
  J1 (F connector, centre contact at (7.78, 52.5), body front face on the board edge x = 0)
  -> RF_ANT leaves the contact in +y inside the body recess and runs 5.4 mm straight down to GDT1 pad 1
  -> protection row on y = PATH_Y: GDT1 / R1 / C1 (one land cluster), L9, RF_B node (D1 up, R2 down, C2 on)
  -> high-pass C2 - L2 - C3 - L3 - C4 and pi-pad R3 / R4 / R5 on the same row, LNA_IN into U1 pin 1 from the west
  -> U1 PGA-103+ (rot 90: leads south, pin 1 west, pin 3 east, tab and EP_VIAS north)
  -> LNA_OUT east over the L5 bias-choke land into C9; RF_LINK50 north then along the spine centre y = 52.5
  -> low-pass / impedance step C10 L6 C11 L7 C12 L8 west of the star, star node at (120, 52.5)
  -> ten radial 0402 slots at 36 degrees (R11-R18, L8, R19) -> eight RF75 branch lines to the cell RF ports
     (floorplan.cell_port; ruling B4: bottom row T5..T8 east to west, slots 324 / 288 / 252 / 216 degrees).
Test points TP407 (+5V_RF), TP421 (GND loop), TP406 (+5V5_PRE) in one column below the RF regulator (ruling B7).

Connections inside a land cluster of one RF75 net (antenna side, high-pass, pad) are small copper ZONES that join
the lands with copper as wide as the smaller land and <= 0.6 mm long (rf.md 7.2 item 5): an RF75 TRACK must be
exactly 0.14 mm wide and keep 1.5 mm from every other RF75 net's track, which no 0402 ladder can meet, while
zones are covered by neither rule.  Tracks are used where a line is meant: RF_ANT (J1 -> GDT1), LNA_IN, LNA_OUT,
RF_LINK50, the LPF nodes (RF50, no RF50-to-RF50 rule) and the branches RF_T1..8.
"""
import math

import pcbnew

from octopcb import floorplan, geom
from octopcb.pcb import FROM_MM, TO_MM
from octopcb.shapes import VIA_PAD_GAP

NAME = 'rf'

# ---------------------------------------------------------------------- region and ports
# ARCHITECTURE 7.1: RF front end x 0-40 / y 0-105 plus RF spine x 40-200 / y 46-59 (one L-shaped region)
REGION = [(0.0, 0.0), (40.0, 0.0), (40.0, 46.0), (200.0, 46.0), (200.0, 59.0), (40.0, 59.0), (40.0, 105.0),
          (0.0, 105.0)]

# decreed cell RF ports, from the floorplan (ARCHITECTURE 7.2 and ruling B4): top row T1..T4 west to east at y 46,
# bottom row T5..T8 EAST to west at y 59: RF_T5 (180, 59), RF_T6 (140, 59), RF_T7 (100, 59), RF_T8 (60, 59)
CELL_PORT = {k: (round(floorplan.cell_port(k, 'RF_IN')['x'], 4), round(floorplan.cell_port(k, 'RF_IN')['y'], 4))
             for k in range(1, 9)}
OPPOSITE = {'N': 'S', 'S': 'N', 'E': 'W', 'W': 'E'}
# +5V5_PRE input on L4 (task decision: this block owns U403 and its parts).  Phase 3d integration (V16): the port
# is the TP406 tap (x 38, TP406's y on the 2.54 mm grid; was (38, 100) with 8.6 mm of line south of the tap), where
# the 1.0 mm board link along the bottom cells' ring band arrives
PRE_PORT = (38.0, 91.44)
PRE_W = 1.00                           # L4 width of the run up to FB402's via (phase 3d integration, V16: was 0.50)

# the branch leaves this block the opposite way it enters the cell (cell_port gives the cell's own direction)
PORTS = ([dict(name=f'RF_T{k}', net=f'RF_T{k}', x=CELL_PORT[k][0], y=CELL_PORT[k][1], layer='F.Cu',
               dir=OPPOSITE[floorplan.cell_port(k, 'RF_IN')['dir']]) for k in range(1, 9)] +
         [dict(name='+5V5_PRE', net='/Power/RF5V/+5V5_PRE', x=PRE_PORT[0], y=PRE_PORT[1], layer='B.Cu', dir='E')])
ALLOW_UNCONNECTED = []

# ---------------------------------------------------------------------- nets (board names)
ANT, DCB, RFB = '/RF/RF_ANT', '/RF/RF_DCB', '/RF/RF_B'
N1, N2, ATT, LIN = '/RF/HPF_N1', '/RF/HPF_N2', '/RF/ATT_N', '/RF/LNA_IN'
LOUT, LINK, LPF1, LPF2, STAR = '/RF/LNA_OUT', '/RF/RF_LINK50', '/RF/LPF_1', '/RF/LPF_2', '/RF/RF_STAR'
STA, STB, V5L, V5 = '/RF/STAB_A', '/RF/STAB_B', '/RF/+5V_LNA', '+5V_RF'
PRE, V5F = '/Power/RF5V/+5V5_PRE', '/Power/RF5V/+5V5_F'
GND = 'GND'

RF_PARTS = (['J1', 'GDT1', 'R1', 'C1', 'L9', 'D1', 'R2', 'C2', 'L2', 'C3', 'L3', 'D3', 'R3', 'R4', 'R5', 'C4', 'L4',
             'R6', 'C5', 'U1', 'L5', 'FB1', 'C6', 'C7', 'C8', 'C9', 'C10', 'L6', 'C11', 'L7', 'C12', 'L8', 'R19'] +
            [f'R{10 + k}' for k in range(1, 9)])
POWER_PARTS = ['FB402', 'C441', 'C442', 'U403', 'C443', 'C444']       # power.py block 'RF regulator' (ruling S8)
TEST_PARTS = ['TP407', 'TP421', 'TP406']                               # ruling B7 (power.py RF5V / Mech pages)


def parts():
    return RF_PARTS + POWER_PARTS + TEST_PARTS


def instances():
    return [dict(name=NAME, origin=(0.0, 0.0), rot=0)]


# ---------------------------------------------------------------------- anchors (every other number derives from these)
J1_AT = (7.78, 52.5)        # contact; footprint front face is 7.78 mm in front of it -> exactly on the board edge x = 0
PATH_Y = 60.90              # protection / high-pass row: GDT1 courtyard (+-2.345) touches the J1 courtyard (52.5 + 6.045)
U1_Y = 57.60               # LNA centre y, rot 90: pin 1 land end 2.81 mm south of the centre, 0.49 mm above the row
LINK_BUMP = 1.40            # RF_LINK50 runs this far north of the spine centre before it joins it (length, S25)
STAR_AT = (120.0, 52.5)     # centroid of the eight cell ports
SLOT_R = 1.95               # radius of the pad-1 centres of the ten radial star parts (36 degree pitch, courtyards touch)
SPINE_Y = 52.5              # 50 ohm link along the spine centre
# branch runs: (slot angle, run y) - inner cells T2/T3/T7/T6 run next to the cell edges, outer cells nearer the link.
# Ruling B4: the bottom row runs east to west, so the slot pointing south-west (216 degrees) now feeds T8 at (60, 59)
# and the one pointing south-east (324) feeds T5 at (180, 59); the geometry of the eight lines is unchanged, only the
# nets and the star resistors behind them moved (slot 216 R18, 252 R17, 288 R16, 324 R15).  Equal pairs: T1 / T4 /
# T5 / T8 (outer cells) and T2 / T3 / T6 / T7 (inner cells).
BRANCH = {1: (144.0, 49.0), 2: (108.0, 47.0), 3: (72.0, 47.0), 4: (36.0, 49.0),
          5: (324.0, 56.0), 6: (288.0, 58.0), 7: (252.0, 58.0), 8: (216.0, 56.0)}

CUT_MARGIN = 0.75           # rf.md 7.2: each land of the cut-out grown by 0.75 mm
NODE_CLEAR = 0.40           # clearance of the RF node copper zones (L1 ground pour >= 0.40 mm, as for RF tracks)
GND_W = 0.30                # ground straps from shunt pads to their vias
VIA_R = 0.225               # 0.45 mm GND via
# ruling V5 (S26 stitching): every gap between ring vias along the cut-out outline <= 2.5 mm.  Ring vias are the GND
# vias whose centre lies RING_BAND outside the outline (docs/footprints/rf.md 7.2-3: 0.3-0.6 mm, plus the 0.05 mm
# grid); the ring walk is filled wherever a gap is above RING_FILL.  The RF exit at C2 gets one via on each side,
# EXIT_OFF beyond the C2 centre line; S1 keeps their copper CUT_LAND_GAP from the nine cut-out lands.
RING_BAND = (0.25, 0.65)
RING_FILL = 2.0
RING_MAX = 2.5
EXIT_OFF = 0.35
CUT_LAND_GAP = 0.50


# ---------------------------------------------------------------------- small helpers
def box(p, grow=0.0):
    """(x0, y0, x1, y1) of a PadRef, grown on all four sides."""
    return (p.x - p.w / 2 - grow, p.y - p.h / 2 - grow, p.x + p.w / 2 + grow, p.y + p.h / 2 + grow)


def bridge(a, b):
    """Rectangle that joins two axis-aligned lands across their gap, as wide as their common extent."""
    ax0, ay0, ax1, ay1 = box(a)
    bx0, by0, bx1, by1 = box(b)
    if ax1 <= bx0 or bx1 <= ax0:                       # side by side in x
        y0, y1 = max(ay0, by0), min(ay1, by1)
        if y1 - y0 < 0.15:
            raise ValueError(f'bridge {a.ref}.{a.num}-{b.ref}.{b.num}: lands do not face each other')
        return (min(ax1, bx1), y0, max(ax0, bx0), y1)
    x0, x1 = max(ax0, bx0), min(ax1, bx1)
    if x1 - x0 < 0.15:
        raise ValueError(f'bridge {a.ref}.{a.num}-{b.ref}.{b.num}: lands do not face each other')
    return (x0, min(ay1, by1), x1, max(ay0, by0))


def polyset(rects):
    ps = pcbnew.SHAPE_POLY_SET()
    for x0, y0, x1, y1 in rects:
        one = pcbnew.SHAPE_POLY_SET()
        one.NewOutline()
        for x, y in geom.rect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)):
            one.Append(FROM_MM(x), FROM_MM(y))
        ps.BooleanAdd(one)
    ps.Simplify()
    return ps


def copy_polyset(dst, src):
    """Copy outlines and holes of ``src`` into the zone outline ``dst`` in place (ZONE.SetOutline would take
    ownership of a Python-owned object)."""
    dst.RemoveAllContours()
    for i in range(src.OutlineCount()):
        oi = dst.NewOutline()
        o = src.Outline(i)
        for j in range(o.PointCount()):
            dst.Append(o.CPoint(j).x, o.CPoint(j).y, oi, -1)
        for h in range(src.HoleCount(i)):
            hi = dst.NewHole(oi)
            hs = src.Hole(i, h)
            for j in range(hs.PointCount()):
                dst.Append(hs.CPoint(j).x, hs.CPoint(j).y, oi, hi)


def outlines(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        out.append([(round(TO_MM(o.CPoint(j).x), 4), round(TO_MM(o.CPoint(j).y), 4)) for j in range(o.PointCount())])
    return out


def circle(c, r, n=40):
    return [(round(c[0] + r * math.cos(2 * math.pi * i / n), 4), round(c[1] + r * math.sin(2 * math.pi * i / n), 4))
            for i in range(n)]


def snap(v, g=0.05):
    return round(round(v / g) * g, 4)


def snap_up(v, g=0.05):
    return round(math.ceil(v / g - 1e-9) * g, 4)


def ring_param(poly, q):
    """(s, d, inside): arc length along the closed outline ``poly`` of the point nearest to q, the distance to it,
    and whether q lies inside the outline."""
    best = (1e9, 0.0)
    acc = 0.0
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        L = geom.dist(a, b)
        t = 0.0 if L == 0 else max(0.0, min(1.0, ((q[0] - a[0]) * (b[0] - a[0]) + (q[1] - a[1]) * (b[1] - a[1])) / L ** 2))
        d = geom.dist(q, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        if d < best[0]:
            best = (d, acc + t * L)
        acc += L
    return best[1], best[0], geom.point_in_poly(poly, q[0], q[1])


def ring_gaps(poly, vias, band=RING_BAND):
    """Ruling V5: the vias of the stitching ring (centre outside the outline, ``band`` from it) in order along the
    outline, and every gap between consecutive ones measured along the outline (closed).
    Returns (perimeter, [(s, via)], [(gap, via_a, via_b)] sorted largest first)."""
    per = sum(geom.dist(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))
    ring = []
    for q in vias:
        s, d, inside = ring_param(poly, q)
        if not inside and band[0] - 1e-6 <= d <= band[1] + 1e-6:
            ring.append((s, q, d))
    ring.sort()
    gaps = []
    for i, (s, q, _) in enumerate(ring):
        s2, q2, _ = ring[(i + 1) % len(ring)]
        gaps.append(((s2 - s) % per if len(ring) > 1 else per, q, q2))
    gaps.sort(key=lambda g: -g[0])
    return per, ring, gaps


def polar(c, r, ang):
    """Point at radius r and angle ang (degrees, counter-clockwise on screen) from c."""
    a = math.radians(ang)
    return (c[0] + r * math.cos(a), c[1] - r * math.sin(a))


def smooth(blk, net, pts, radii, width=None):
    """Polyline with a fillet of its own radius at every corner (radii[i] for corner pts[i + 1]); real arcs.
    Returns the length of the centre line."""
    pts = [(float(x), float(y)) for x, y in pts]
    total = 0.0
    cur = pts[0]
    for i in range(1, len(pts) - 1):
        a, v, b = pts[i - 1], pts[i], pts[i + 1]
        ua = ((a[0] - v[0]) / geom.dist(a, v), (a[1] - v[1]) / geom.dist(a, v))
        ub = ((b[0] - v[0]) / geom.dist(v, b), (b[1] - v[1]) / geom.dist(v, b))
        ang = math.acos(max(-1.0, min(1.0, ua[0] * ub[0] + ua[1] * ub[1])))
        r = radii[i - 1]
        if r <= 0 or abs(ang - math.pi) < 1e-6:
            blk.track(net, [cur, v], width)
            total += geom.dist(cur, v)
            cur = v
            continue
        t = r / math.tan(ang / 2)
        if t > geom.dist(a, v) - (0 if i == 1 else 0.0) + 1e-9 or t > geom.dist(v, b) + 1e-9:
            raise ValueError(f'{net}: fillet radius {r} too large at corner {v}')
        p0 = (v[0] + ua[0] * t, v[1] + ua[1] * t)
        p1 = (v[0] + ub[0] * t, v[1] + ub[1] * t)
        bis = (ua[0] + ub[0], ua[1] + ub[1])
        bl = math.hypot(*bis)
        cd = r / math.sin(ang / 2)
        c = (v[0] + bis[0] / bl * cd, v[1] + bis[1] / bl * cd)
        mid = (c[0] - bis[0] / bl * r, c[1] - bis[1] / bl * r)
        if geom.dist(cur, p0) > 1e-6:
            blk.track(net, [cur, p0], width)
            total += geom.dist(cur, p0)
        blk.arc(net, p0, mid, p1, width)
        total += r * (math.pi - ang)
        cur = p1
    blk.track(net, [cur, pts[-1]], width)
    total += geom.dist(cur, pts[-1])
    return total


class Ctx:
    """Book-keeping of one build: node zones, cut-out lands, ground vias, reports."""

    def __init__(self, blk):
        self.blk = blk
        self.prio = 20
        self.nodes = {}            # net -> list of rects (lands + bridges) of its node zone
        self.rep = {}

    def node(self, net, lands, extra=()):
        """Copper zone joining the lands of one RF net: every land plus a bridge between consecutive lands."""
        rects = [box(p) for p in lands]
        for a, b in zip(lands, lands[1:]):
            r = bridge(a, b)
            rects.append(r)
            self.rep.setdefault('bridges', {})[f'{a.ref}.{a.num}-{b.ref}.{b.num}'] = \
                [round(abs(r[2] - r[0]), 3), round(abs(r[3] - r[1]), 3)]
        rects += list(extra)
        ps = polyset(rects)
        polys = outlines(ps)
        assert len(polys) == 1, f'node {net}: {len(polys)} pieces'
        self.blk.zone(net, 'F.Cu', polys[0], priority=self.prio, clearance=NODE_CLEAR, connect='solid',
                      name=f'rf:node {net}')
        self.prio += 1
        self.nodes[net] = rects
        return polys[0]

    def gnd_vias(self, pad, n=2, d=0.60, pitch=0.70, side=None):
        """``n`` GND vias (0.45 / 0.20) beyond the outer end of a shunt part's ground land, ``d`` from the land
        edge, ``pitch`` apart across, and a 0.30 mm strap from the land to them (works also inside the L1 pour
        keep-out of the cut-out)."""
        blk = self.blk
        ux, uy = (pad.ux, pad.uy) if side is None else geom.DIRS[side]
        half = (abs(ux) * pad.w + abs(uy) * pad.h) / 2
        cx, cy = pad.x + ux * (half + d), pad.y + uy * (half + d)
        px, py = -uy, ux
        pts = []
        for i in range(n):
            o = (i - (n - 1) / 2) * pitch
            pts.append((snap(cx + px * o), snap(cy + py * o)))
        for q in pts:
            blk.via(GND, q)
        blk.track(GND, [pad.xy, (snap(cx), snap(cy))], GND_W)
        if n > 1:
            blk.track(GND, [pts[0], pts[-1]], GND_W)
        return pts


# ---------------------------------------------------------------------- front end
def place_front(blk):
    jx, jy = J1_AT
    y = PATH_Y
    # J1 keeps its library silk outline, which starts on the body front face = the board edge: DRC reports it
    # as 2 x silk_edge_clearance (warnings; the fab clips silk at the edge).  Reshaping it on the board would
    # turn it into lib_footprint_mismatch.
    blk.place('J1', jx, jy, 0, ref_text='silk')
    gx = snap(jx) - 2.25                               # GDT1 pad 1 centred under the contact
    blk.place('GDT1', gx, y, 180)                      # pad 1 (RF_ANT) east, pad 2 (GND) west towards the J1 front leg
    g1 = blk.pad('GDT1', 1)
    # R1 (1206) hangs below GDT1 pad 1, its land 0.5 mm from the tube land; C1 (0805) continues the row east
    blk.place('R1', g1.x, snap(y + 2.345 + 2.275 + 0.03), 270)
    blk.place('C1', snap(g1.x + 0.75 + 0.50 + 0.50 + 0.95), y, 0)          # C1 land 0.50 mm east of the tube land
    c1 = blk.pad('C1', 2)
    blk.place('L9', snap(c1.x + 0.5 + 0.5 + 0.6), y, 0)                    # L9 land 0.50 mm from C1 pad 2
    l9 = blk.pad('L9', 2)
    # C2: courtyard 0.05 mm from L9's (0.845 + 0.905 from the L9 centre): its land 0.44 mm from L9 pad 2
    blk.place('C2', snap(l9.x - 0.425 + 0.845 + 0.905 + 0.05), y, 0)
    c2a = blk.pad('C2', 1)
    xb = snap((l9.x + l9.w / 2 + c2a.x - c2a.w / 2) / 2)                    # RF_B node: centre of the L9-C2 gap
    blk.place('D1', xb, snap(y - 1.35), 90)            # TVS above the node (pad 1 south), clear of the J1 courtyard
    blk.place('R2', xb, snap(y + 1.45), 270)           # 100k bleed below the node (pad 1 north)
    c2 = blk.pad('C2', 2)
    # high-pass and pad: series parts C2 C3 R4 C4 on the row with touching courtyards, shunts at the nodes
    blk.place('C3', snap(c2.x + 1.37), y, 0)
    c3 = blk.pad('C3', 1)
    # L2 (HPF_N1 shunt) vertical ABOVE the row, its land 1 on the N1 row east of the RF exit (ruling V5, phase 3d):
    # the S26 cut-out ends on the C2 centre line, and the exit needs a GND via on both sides of it (EXIT_OFF beyond
    # the centre line).  Below the row the via sits between R2.1 (S1: 0.5 mm) and nothing; above it, between D1.1
    # and L2's land, which keeps NODE_CLEAR + 0.05 from the via's copper.  (Phase 3c: L2 hung below at x 15.75,
    # where its land left no room for a via on either side between R2.1 / D1.1 and itself.)
    xexit = c2a.x + 0.48 + EXIT_OFF
    sz = [p.GetSize() for p in blk.board.fp(blk.ref('L2')).Pads() if str(p.GetNumber()) == '1'][0]
    l2w = TO_MM(max(sz.x, sz.y))                       # the land's long side lies along x when L2 stands vertical
    blk.place('L2', snap_up(xexit + VIA_R + NODE_CLEAR + 0.05 + l2w / 2), snap(y - 1.35), 90)
    assert abs(blk.pad('L2', 1).w - l2w) < 1e-6
    blk.place('R4', snap(c3.x + 2.38), y, 0)
    r4 = blk.pad('R4', 1)
    c3b = blk.pad('C3', 2)
    # L3 (HPF_N2 shunt) horizontal above the row, at right angles to L2 and >= 1.5 mm from its body (spec 02 rule
    # 4): with L2 now above the row as well, L3 moves east along R4 pad 1 (its land 1 stays on the N2 row)
    blk.place('L3', snap_up(blk.pad('L2', 1).x + 0.35 + 1.50 + 0.55), snap(y - 1.0), 0)   # F.Fab half sizes
    assert box(blk.pad('L3', 1))[0] < box(r4)[2] - 0.15, 'L3 land 1 must stay on the HPF_N2 row'
    # reserve TVS (DNP) below; 0.05 mm lower than phase 3c so that its silk clears C3's widened (V11) outline
    blk.place('D3', snap(c3b.x - 0.10), snap(y + 1.50), 270)
    blk.place('R3', snap(r4.x + 0.30), snap(y + 1.45), 270)                # pad shunt (DNP) below
    blk.place('C4', snap(r4.x + 2.43), y, 0)
    r4b, c4a = blk.pad('R4', 2), blk.pad('C4', 1)
    blk.place('R5', snap((r4b.x + c4a.x) / 2), snap(y + 1.40), 270)        # pad shunt (DNP) below
    c4 = blk.pad('C4', 2)
    # stabiliser L4 (0603, vertical) with its pad 1 on the LNA_IN line, R6 and C5 above it (AN-60-064)
    blk.place('L4', snap(c4.x + 1.22), snap(y - 0.675), 90)
    l4 = blk.pad('L4', 2)
    blk.place('R6', l4.x, snap(l4.y - 1.55), 90)
    blk.place('C5', l4.x, snap(l4.y - 3.40), 90)
    # U1 courtyard (x +-2.495 at rot 90) touches the L4 courtyard (x +-0.715)
    blk.place('U1', snap(l4.x + 0.715 + 2.495 + 0.04), U1_Y, 90, ref_text='silk')


def route_front(blk, cx):
    jx, jy = J1_AT
    g1, g2 = blk.pad('GDT1', 1), blk.pad('GDT1', 2)
    # RF_ANT: straight down from the contact in the body recess to the tube land (5.4 mm, spec 05 2.6 / rf.md 7.2-4)
    blk.track(ANT, [(jx, jy), (jx, g1.y - g1.h / 2 + 0.30)])
    # land clusters (rf.md 7.2 item 5)
    cx.node(ANT, [blk.pad('C1', 1), g1, blk.pad('R1', 1)])
    cx.node(DCB, [blk.pad('C1', 2), blk.pad('L9', 1)])
    l9b, c2a, d1a, r2a = blk.pad('L9', 2), blk.pad('C2', 1), blk.pad('D1', 1), blk.pad('R2', 1)
    rb_row = (box(l9b)[0], min(box(l9b)[1], box(c2a)[1]), box(c2a)[2], max(box(l9b)[3], box(c2a)[3]))
    cx.node(RFB, [l9b, c2a], extra=[rb_row, box(d1a), box(r2a),
                                    (box(d1a)[0], box(d1a)[3], box(d1a)[2], rb_row[1]),
                                    (box(r2a)[0], rb_row[3], box(r2a)[2], box(r2a)[1])])
    c2b, c3a, l2a = blk.pad('C2', 2), blk.pad('C3', 1), blk.pad('L2', 1)
    row = (box(c2b)[0], box(c2b)[1], box(c3a)[2], box(c2b)[3])
    # L2 hangs above the row (V5): the join runs up from the row to its land, no wider than the row reaches
    cx.node(N1, [c2b, c3a], extra=[row, box(l2a), (box(l2a)[0], box(l2a)[3], min(box(l2a)[2], row[2]), row[1])])
    c3b, r4a, l3a, d3a, r3a = (blk.pad('C3', 2), blk.pad('R4', 1), blk.pad('L3', 1), blk.pad('D3', 1),
                               blk.pad('R3', 1))
    row = (box(c3b)[0], min(box(c3b)[1], box(r4a)[1]), box(r4a)[2], max(box(c3b)[3], box(r4a)[3]))
    cx.node(N2, [c3b, r4a], extra=[row, box(l3a), (box(l3a)[0], box(l3a)[3], box(l3a)[2], row[1]),
                                   box(d3a), (box(d3a)[0], row[3], min(box(d3a)[2], box(c3b)[2]), box(d3a)[1]),
                                   box(r3a), (box(r3a)[0], row[3], min(box(r3a)[2], box(r4a)[2]), box(r3a)[1])])
    r4b, c4a, r5a = blk.pad('R4', 2), blk.pad('C4', 1), blk.pad('R5', 1)
    row = (box(r4b)[0], min(box(r4b)[1], box(c4a)[1]), box(c4a)[2], max(box(r4b)[3], box(c4a)[3]))
    cx.node(ATT, [r4b, c4a], extra=[row, box(r5a), (box(r5a)[0], row[3], box(r5a)[2], box(r5a)[1])])
    # LNA_IN: 0.14 mm line from C4 over the L4 land into U1 pin 1; it leaves pin 1 south and turns west
    c4b, u1a = blk.pad('C4', 2), blk.pad('U1', 1)
    smooth(blk, LIN, [c4b.xy, (u1a.x, c4b.y), u1a.xy], [0.30])
    # stabiliser (Default class, short straps)
    l4b, r6a, r6b, c5a = blk.pad('L4', 2), blk.pad('R6', 1), blk.pad('R6', 2), blk.pad('C5', 1)
    blk.track(STA, [l4b.xy, r6a.xy], 0.25)
    blk.track(STB, [r6b.xy, c5a.xy], 0.25)
    # ground vias of every shunt part (ARCHITECTURE R4, rf.md 7.7-3), at the end of the land away from the RF land
    gv = {}
    gv['GDT1'] = []
    for yy in (-1.65, -0.55, 0.55, 1.65):            # >= 4 vias beside the tube's ground land, towards the board edge
        q = (snap(g2.x - g2.w / 2 - 0.80), snap(g2.y + yy))
        blk.via(GND, q)
        gv['GDT1'].append(q)
    blk.track(GND, [g2.xy, (gv['GDT1'][0][0], g2.y)], GND_W)
    blk.track(GND, [gv['GDT1'][0], gv['GDT1'][-1]], GND_W)
    for ref in ('R1', 'D1', 'R2', 'L2', 'D3', 'R3', 'R5', 'C5'):
        gv[ref] = cx.gnd_vias(blk.pad(ref, 2))
    gv['L3'] = cx.gnd_vias(blk.pad('L3', 2), side='N')     # east of L3 is the R4 land
    cx.rep['gnd_vias_front'] = {k: len(v) for k, v in gv.items()}
    return gv


def cutout(blk, cx):
    """S1 / S18 / S26 layer-2 cut-out: the nine lands GDT1.1 R1.1 C1.1 C1.2 L9.1 L9.2 D1.1 R2.1 C2.1 and the
    copper joining them, each grown by 0.75 mm; cut on the centre line of C2.  Rule area on In1.Cu only.  On F.Cu
    the same outline minus the node copper is a no-pour rule area (no L1 ground inside).  Stitching vias ring it
    0.55 mm outside at <= 2.5 mm pitch.  L3 stays solid GND (the RF zone's L3 is GND, nothing else opens it)."""
    lands = [blk.pad('GDT1', 1), blk.pad('R1', 1), blk.pad('C1', 1), blk.pad('C1', 2), blk.pad('L9', 1),
             blk.pad('L9', 2), blk.pad('D1', 1), blk.pad('R2', 1), blk.pad('C2', 1)]
    rects = [box(p, CUT_MARGIN) for p in lands]
    for net in (ANT, DCB, RFB):
        rects += [(r[0] - CUT_MARGIN, r[1] - CUT_MARGIN, r[2] + CUT_MARGIN, r[3] + CUT_MARGIN) for r in cx.nodes[net]]
    ps = polyset(rects)
    xcut = blk.pad('C2', 1).x + 0.48                    # centre line of C2
    clip = polyset([(-1.0, 0.0, xcut, 105.0)])
    ps.BooleanIntersection(clip)
    ps.Simplify()
    polys = outlines(ps)
    assert len(polys) == 1, polys
    outline = polys[0]
    blk.keepout('In1.Cu', outline, tracks=False, vias=False, copper=True, name='rf:L2 cut-out S1/S18')
    # F.Cu: no ground pour inside the outline except the node copper itself (holes).  The outline is cut on the
    # C2 centre line for L2 (rf.md 7.2-1); on L1 the no-pour area also covers C2 pad 1 grown by 0.6 mm so that
    # the L1 ground keeps >= 0.5 mm from all nine lands (S1); C2 pad 2's node copper is a hole as well
    nodes = polyset([r for net in (ANT, DCB, RFB, N1) for r in cx.nodes[net]])
    f = pcbnew.SHAPE_POLY_SET(ps)
    f.BooleanAdd(polyset([box(blk.pad('C2', 1), 0.60)]))
    f.BooleanSubtract(nodes)
    f.Simplify()
    z = blk.keepout('F.Cu', outline, tracks=False, vias=False, copper=True, name='rf:L1 no-pour in cut-out')
    copy_polyset(z.Outline(), f)                       # same outline, with the node copper as holes
    xs = [p[0] for p in outline]
    ys = [p[1] for p in outline]
    cx.rep['cutout'] = {'outline': outline, 'bbox': [min(xs), min(ys), max(xs), max(ys)],
                        'area_mm2': round(ps.Area() / 1e12, 3)}

    def ring_ok(q):
        """A ring via: clear of RF copper and other lands (keep_clear), its copper CUT_LAND_GAP from the nine
        cut-out lands (S1), its centre inside RING_BAND outside the outline."""
        if not keep_clear(blk, cx, [q]):
            return False
        if any(math.hypot(max(b[0] - q[0], 0, q[0] - b[2]), max(b[1] - q[1], 0, q[1] - b[3])) < VIA_R + CUT_LAND_GAP
               for b in (box(p) for p in lands)):
            return False
        _, d, inside = ring_param(outline, q)
        return not inside and RING_BAND[0] <= d <= RING_BAND[1]

    # ruling V5: the RF exit (C2 pad 1 inside, pad 2 outside the outline) gets a ring via on each side, as close to
    # the C2 centre line as the HPF_N1 row allows (NODE_CLEAR from its copper), EXIT_OFF beyond the centre line
    c2a, c2b = blk.pad('C2', 1), blk.pad('C2', 2)
    xe = snap(xcut + EXIT_OFF)
    dy = VIA_R + NODE_CLEAR + 0.01
    exits = [(xe, round(math.floor((box(c2b)[1] - dy) / 0.05 + 1e-9) * 0.05, 4)), (xe, snap_up(box(c2b)[3] + dy))]
    for q in exits:
        if not ring_ok(q):
            raise ValueError(f'rf: V5 exit via at {q} is not clear')
    placed, _ = blk._try_vias(GND, exits, 0.45, 0.20, 'cut-out exit vias (V5)')
    if len(placed) != 2:
        raise ValueError(f'rf: V5 exit vias, only {placed} placed')
    cx.rep['cutout']['exit_vias'] = placed
    # stitching ring 0.55 mm outside the outline (phase 3b walk, 1.2 mm steps)
    ring = pcbnew.SHAPE_POLY_SET(ps)
    ring.Inflate(FROM_MM(0.55), pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, FROM_MM(0.005))
    rl = outlines(ring)[0]
    cands = []
    for x, yy, _, _ in geom.walk(rl + [rl[0]], 1.2, start=0.6):
        if min(geom.dist((x, yy), q) for q in exits) >= 0.75:     # the exit vias take the place of nearer ones
            cands.append((snap(x), snap(yy)))
    walked, _ = blk._try_vias(GND, cands, 0.45, 0.20, 'cut-out stitching')
    # fill: while a gap along the outline is above RING_FILL, add the clear candidate (rings 0.35 / 0.45 / 0.55 mm
    # outside, 0.05 mm grid) that splits it most evenly, preferring 0.75 mm or more from every GND via
    fine = []
    for off in (0.35, 0.45, 0.55):
        r2 = pcbnew.SHAPE_POLY_SET(ps)
        r2.Inflate(FROM_MM(off), pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, FROM_MM(0.005))
        rr = outlines(r2)[0]
        fine += [(snap(x), snap(yy)) for x, yy, _, _ in geom.walk(rr + [rr[0]], 0.10, start=0.0)]
    fine = sorted(set(fine))
    fills, given_up = [], set()
    for _ in range(16):
        gv = gnd_via_points(blk)
        per, _, gaps = ring_gaps(outline, gv)
        gaps = [x for x in gaps if x[0] > RING_FILL and (x[1], x[2]) not in given_up]
        if not gaps:
            break
        g, a, b = gaps[0]
        sa, sb = ring_param(outline, a)[0], ring_param(outline, b)[0]
        best = None
        for q in fine:
            s = ring_param(outline, q)[0]
            u = (s - sa) % per
            if not 0.0 < u < g:
                continue
            near = min(geom.dist(q, v) for v in gv)
            if near < 0.45 or max(u, g - u) > RING_MAX:
                continue
            # both parts <= RING_FILL if possible, then the most room to the other vias (up to 0.75), then evenness
            key = (max(u, g - u) <= RING_FILL, round(min(near, 0.75), 2), round(min(u, g - u), 3))
            if best is None or key > best[0]:
                if ring_ok(q):
                    best = (key, q)
        if best is None:                               # nothing fits in this gap (e.g. RF_ANT under the J1 body)
            given_up.add((a, b))
            continue
        ok, _ = blk._try_vias(GND, [best[1]], 0.45, 0.20, 'cut-out stitching fill (V5)')
        if not ok:
            fine.remove(best[1])
            continue
        fills += ok
    per, ring_vias, gaps = ring_gaps(outline, gnd_via_points(blk))
    if gaps and gaps[0][0] > RING_MAX:
        raise ValueError(f'rf: V5 cut-out stitching gap {gaps[0][0]:.2f} mm between {gaps[0][1]} and {gaps[0][2]}')
    cx.rep['cutout'].update(stitch_vias=len(walked), fill_vias=fills, ring_vias=len(ring_vias),
                            largest_gap=round(gaps[0][0], 3), perimeter=round(per, 3))
    return outline


def gnd_via_points(blk):
    """Centres of every GND via the block has placed so far (the block frame is the board frame)."""
    out = []
    for kind, it in blk.items:
        if kind == 'via' and str(it.GetNetname()) == GND:
            p = it.GetPosition()
            out.append((round(TO_MM(p.x), 4), round(TO_MM(p.y), 4)))
    return out


def j1_specials(blk):
    """J1: 5.0 mm antipad around the centre pin on L2, L3, L4 and no L1 pour inside it (spec 05 2.6, rf.md 7.2-4);
    the four legs solid to L2 (spec 05 4.4: thermal relief only on L1 / L4, which the board planes give)."""
    jx, jy = J1_AT
    for layer in ('F.Cu', 'In1.Cu', 'In2.Cu', 'B.Cu'):
        blk.keepout(layer, circle((jx, jy), 2.5, 48), tracks=False, vias=True, copper=True,
                    name=f'rf:J1 antipad {layer}')
    for n in (2, 3, 4, 5):
        p = blk.pad('J1', n)
        blk.zone(GND, 'In1.Cu', circle(p.xy, 2.4, 32), priority=10, connect='solid', name=f'rf:J1 leg {n} L2')


# ---------------------------------------------------------------------- LNA, bias network, RF regulator
def place_lna_out(blk):
    u3 = blk.pad('U1', 3)
    y = PATH_Y
    blk.place('L5', snap(u3.x + 2.15), snap(y + 0.89), 270, ref_text='silk')     # pad 1 centred on the LNA_OUT line
    blk.place('C9', snap(u3.x + 3.80), snap(y - 0.48), 90)                        # DC block, pad 1 on the line end
    l5b = blk.pad('L5', 2)
    bus_y = snap(l5b.y + l5b.h / 2 + 0.81)              # +5V_LNA bus below the choke
    # decoupling of the cold end of L5 in the order C6 (100p, 0.5 mm from L5), C7 (100n), C8 (10u), then FB1
    blk.place('C6', l5b.x, snap(bus_y + 0.48), 270)
    blk.place('C7', snap(l5b.x + 1.30), snap(bus_y + 0.48), 270)
    blk.place('C8', snap(l5b.x + 2.85), snap(bus_y + 0.95), 270)
    blk.place('FB1', snap(l5b.x + 5.40), bus_y, 180)    # pad 2 (+5V_LNA) west on the bus, pad 1 (+5V_RF) east
    return bus_y


def place_regulator(blk, bus_y):
    """U403 TLV76750 with FB402 / C441 / C442 at its input and C443 / C444 at its output (power.py 'RF regulator',
    Place fields: C441 / C442 at pin 6, C443 at pins 1/2, C444 at pin 1).  Rotation 270: OUT / SNS / GND face
    north towards FB1, EN / GND / IN face south towards FB402 and the +5V5_PRE via.  Capacitor bodies stay
    >= 1.0 mm from the WSON body (spec 05 4.6)."""
    fb1 = blk.pad('FB1', 1)
    ux, uy = snap(fb1.x + 0.65), snap(bus_y + 4.20)
    blk.place('U403', ux, uy, 270, ref_text='silk')
    blk.place_facing('C444', blk.pad('U403', 1), 1.35)
    blk.place_facing('C443', blk.pad('U403', 1), 1.90, lateral=-1.60)
    blk.place_facing('C442', blk.pad('U403', 6), 1.35)
    blk.place_facing('C441', blk.pad('U403', 6), 1.90, lateral=1.60)
    blk.place('FB402', snap(ux + 1.45), snap(uy + 7.20), 90)               # +5V5_PRE (pad 1) south


def silk_ref(blk, ref, x, y, rot=0):
    """Move the silkscreen reference of a part to a free spot (local coordinates) and hide its fab value."""
    fp = blk.board.fp(blk.ref(ref))
    f = fp.Reference()
    bx, by = blk.to_board((x, y))
    f.SetPosition(pcbnew.VECTOR2I(FROM_MM(bx), FROM_MM(by)))
    f.SetTextAngleDegrees(rot)
    fp.Value().SetVisible(False)


def route_lna_out(blk, cx, bus_y):
    u3, c9a, l5b = blk.pad('U1', 3), blk.pad('C9', 1), blk.pad('L5', 2)
    smooth(blk, LOUT, [u3.xy, (u3.x, c9a.y), c9a.xy], [0.50])               # leaves pin 3 south, turns east
    fb2 = blk.pad('FB1', 2)
    blk.track(V5L, [l5b.xy, (l5b.x, bus_y), fb2.xy], 0.50)
    gv = {}
    for ref in ('C6', 'C7', 'C8'):
        gv[ref] = cx.gnd_vias(blk.pad(ref, 2))
    # GND vias in a row between the LNA input side and output side, under pin 2
    u2 = blk.pad('U1', 2)
    col = []
    for i in range(5):
        q = (u2.x, snap(PATH_Y + 0.30 + 0.90 * i))
        blk.via(GND, q)
        col.append(q)
    blk.track(GND, [u2.xy, col[-1]], GND_W)
    cx.rep['lna_separation_vias'] = col
    blk.ep_vias('U1')                                   # seven GND vias from the footprint field EP_VIAS (S19)
    blk.ep_vias('U403')
    # footprint requirement (rf.md 2.4): ground copper 0.25 mm clear of lands 1 and 3
    for n in (1, 3):
        p = blk.pad('U1', n)
        blk.keepout('F.Cu', geom.rect(*box(p, 0.25)), tracks=False, vias=False, copper=True, name=f'rf:U1 pad {n} gap')
    # +5V5_PRE from the port on L4 up to FB402 pad 1: PRE_W on L4, one 0.6 / 0.3 via
    f1 = blk.pad('FB402', 1)
    v = (f1.x, snap(f1.y + f1.h / 2 + 0.75))
    blk.track(PRE, [f1.xy, v], 0.50)
    blk.via(PRE, v, power=True)
    tap = tp406_tap(blk)                               # the TP406 via sits on the port (phase 3d)
    pts = [v, (PRE_PORT[0], v[1] + (PRE_PORT[0] - v[0])), tap]
    if geom.dist(tap, PRE_PORT) > 1e-6:
        pts.append(PRE_PORT)
    blk.track(PRE, pts, PRE_W, layer='B.Cu')
    # silkscreen references of the ICs and the 0805 choke, clear of every land
    silk_ref(blk, 'U1', blk.pad('U1', 2).x, snap(U1_Y - 4.35))
    silk_ref(blk, 'L5', snap(l5b.x - 1.75), snap(l5b.y + 0.10), 90)
    # U403 reference west of the TP407 line that runs down beside the regulator (route_testpoints)
    silk_ref(blk, 'U403', snap(blk.pad('U403', 3).x - 2.70), snap(blk.pad('U403', 5).y + 1.00), 90)
    silk_ref(blk, 'J1', J1_AT[0] + 3.0, J1_AT[1] - 7.0)
    blk.text('ANT 75R', 4.6, snap(J1_AT[1] - 7.0), 'F.SilkS', size=1.0)       # functional label at the connector


def route_regulator(blk, route):
    """+5V_RF, +5V5_F and the ground pins of the regulator group: toolkit router in a small window."""
    if not route:
        return None
    r = blk.router(region=geom.rect(32.95, 62.95, 39.75, 77.5), layers=('F.Cu', 'B.Cu'), passes=2)
    return r.route(nets=[V5, V5F, GND])


def regulator_vias(blk, cx):
    """Two GND vias at the ground land of every regulator capacitor (the router adds the IC's own)."""
    for ref, side in (('C444', None), ('C443', None), ('C442', None), ('C441', None)):
        cx.gnd_vias(blk.pad(ref, 2), side=side)


# ---------------------------------------------------------------------- test points (ruling B7)
# TP407 (+5V_RF), TP421 (GND loop, Place: "RF front end") and TP406 (+5V5_PRE) in one column below the regulator
# group, in the free room of the RF zone (x 24-39, y 78-96): the scope ground clip goes on the loop in the middle and
# the probe reaches either rail pad 5.08 mm away.  Labels (reference + rail) on silk, right-justified left of each pad.
# Spec 05 7.1: pads on the 2.54 mm board grid where the layout allows (a later bed of nails) - so the column is the
# anchor-derived position snapped to that grid (off the 0.05 mm placement grid, which the toolkit notes), and at
# least 1.5 mm from part bodies; spec 04 8 item 10: a ground pad within 10 mm of each (TP421, 5.08 mm).
TP_DX = -2.40               # column x relative to FB402 (the +5V5_PRE bead at the south end of the regulator group)
TP_DY = 5.40                # TP407 below FB402 pad 1; TP421 and TP406 follow at TP_PITCH
TP_GRID = 2.54
TP_PITCH = 2 * TP_GRID
TP_LABEL = {'TP407': '+5V_RF', 'TP421': 'GND', 'TP406': '+5V5_PRE'}


def place_testpoints(blk):
    f1 = blk.pad('FB402', 1)
    x, y = (round(round((v + d) / TP_GRID) * TP_GRID, 4) for v, d in ((f1.x, TP_DX), (f1.y, TP_DY)))
    for i, ref in enumerate(('TP407', 'TP421', 'TP406')):
        blk.place(ref, x, round(y + i * TP_PITCH, 4), 0, ref_text='silk')


def tp406_tap(blk):
    """Point of the +5V5_PRE L4 line (x of the port) level with TP406: one 0.60 / 0.30 via there feeds the pad."""
    return (PRE_PORT[0], blk.pad('TP406', 1).y)


def route_testpoints(blk, cx):
    """TP407: 0.40 mm L1 track from the +5V_RF side of FB1 (pad 1, south edge) down the free strip west of U403
    and C442 into the pad.  TP406: a 0.60 / 0.30 via on the +5V5_PRE L4 line and 0.50 mm of L1 to the pad.
    TP421: three GND vias north and south of the loop's land (the L1 pour joins it as well).  Silk labels."""
    rep = {}
    fb, u3, t7 = blk.pad('FB1', 1), blk.pad('U403', 3), blk.pad('TP407', 1)
    xd = snap(u3.x - u3.w / 2 - 1.35)                  # descent: 1.35 mm west of the U403 ground land column
    y0 = snap(fb.y + fb.h / 2 + 0.50)                  # leave pad 1 south, below the FB1 courtyard
    ya = round(t7.y - t7.w / 2 - 0.80 - (t7.x - xd), 4)   # back east above the pad, then straight down into it,
    pts = [fb.xy, (fb.x, y0), (xd, round(y0 + fb.x - xd, 4)), (xd, ya), (t7.x, round(ya + t7.x - xd, 4)), t7.xy]
    # so that the line stays clear of the label left of the pad (all corners 45 degrees)
    blk.track(V5, pts, 0.40)
    rep['TP407_track'] = round(sum(geom.dist(a, b) for a, b in zip(pts, pts[1:])), 2)
    t6 = blk.pad('TP406', 1)
    tap = tp406_tap(blk)
    blk.via(PRE, tap, power=True)
    blk.track(PRE, [tap, t6.xy], 0.50)
    rep['TP406_track'] = round(geom.dist(tap, t6.xy) - t6.w / 2, 2)
    g = blk.pad('TP421', 1)
    rep['TP421_vias'] = cx.gnd_vias(g, n=3, d=0.55, pitch=1.20, side='N') + \
        cx.gnd_vias(g, n=3, d=0.55, pitch=1.20, side='S')
    for ref in ('TP407', 'TP421', 'TP406'):
        p = blk.pad(ref, 1)
        xr = snap(p.x - p.w / 2 - (0.95 if ref == 'TP421' else 0.80))   # clear of the footprint's silk outline
        silk_ref(blk, ref, xr, snap(p.y - 0.65))
        fp = blk.board.fp(blk.ref(ref))
        fp.Reference().SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT)
        blk.text(TP_LABEL[ref], xr, snap(p.y + 0.65), 'F.SilkS', size=1.0, justify='right')
    rep['positions'] = {ref: blk.pad(ref, 1).xy for ref in ('TP407', 'TP421', 'TP406')}
    return rep


# ---------------------------------------------------------------------- spine: link, low-pass, star, branches
# low-pass / step west of the star (part centres): L6 horizontal, L7 vertical, L8 horizontal in the 180 degree
# star slot; 1.5 mm or more between inductor bodies (spec 02 rule 4); every shunt C has its pad 1 on the line
LPF = {'L8': (117.70, 52.50, 0), 'C12': (116.30, 53.00, 270), 'L7': (115.30, 52.10, 270),
       'C11': (114.30, 51.20, 90), 'L6': (112.90, 51.70, 0), 'C10': (111.50, 51.20, 90)}


def slots():
    out = {0.0: 'R19'}
    for k, (ang, _) in BRANCH.items():
        out[ang] = f'R{10 + k}'
    return out


def place_spine(blk):
    for ref, (x, y, rot) in LPF.items():
        blk.place(ref, x, y, rot)
    # star: ten radial slots of 36 degrees (R11-R18, R19; L8 takes the 180 degree slot), pad 1 on the island
    for ang, ref in sorted(slots().items()):
        c = polar(STAR_AT, SLOT_R + 0.51, ang)
        blk.place(ref, snap(c[0]), snap(c[1]), ang)


def pad_polyset(blk, ref, num):
    fp = blk.board.fp(blk.ref(ref))
    ps = pcbnew.SHAPE_POLY_SET()
    for p in fp.Pads():
        if str(p.GetNumber()) == str(num):
            p.TransformShapeToPolygon(ps, pcbnew.F_Cu, 0, FROM_MM(0.002), pcbnew.ERROR_INSIDE)
    return ps


def route_spine(blk, cx):
    sy = SPINE_Y
    rep = {}
    # island: a disc to the inner edges of the ten pads, plus the pad-1 lands themselves (so the fill overlaps
    # every land whatever the 0.05 mm grid did to the part positions)
    disc = SLOT_R - 0.27 + 0.10
    island = polyset([])
    one = pcbnew.SHAPE_POLY_SET()
    one.NewOutline()
    for x, y in circle(STAR_AT, disc, 40):
        one.Append(FROM_MM(x), FROM_MM(y))
    island.BooleanAdd(one)
    for ang, ref in slots().items():
        island.BooleanAdd(pad_polyset(blk, ref, 1))
    island.BooleanAdd(pad_polyset(blk, 'L8', 2))
    island.Simplify()
    poly = outlines(island)
    assert len(poly) == 1, [(min(p[0] for p in q), min(p[1] for p in q), len(q)) for q in poly]
    blk.zone(STAR, 'F.Cu', poly[0], priority=40, clearance=NODE_CLEAR, connect='solid', name='rf:star island')
    xs = [p[0] for p in poly[0]]
    rep['star_disc_diameter'] = round(2 * disc, 3)
    rep['star_island_extent'] = round(max(xs) - min(xs), 3)
    # low-pass lines (RF50, 0.35 mm), horizontal through the shunt lands, ending in the inductor lands
    l6a, l6b, l7a, l7b, l8a = (blk.pad('L6', 1), blk.pad('L6', 2), blk.pad('L7', 1), blk.pad('L7', 2),
                               blk.pad('L8', 1))
    blk.track(LPF1, [(l6b.x, l7a.y), l7a.xy])
    blk.track(LPF2, [l7b.xy, (l8a.x, l7b.y)])
    # RF_LINK50: C9 pad 2 -> north -> 1 mm above the spine centre -> spine centre -> 45 degree jog onto the
    # LPF_1 line height -> L6 pad 1 (over the C10 land).  The 1 mm excursion makes the line 2 mm longer (S25)
    c9b, c10 = blk.pad('C9', 2), blk.pad('C10', 1)
    xb = c9b.x + 5.3
    jog = sy - l7a.y
    xj = c10.x - c10.w / 2 - 0.20 - jog
    pts = [c9b.xy, (c9b.x, sy - LINK_BUMP), (xb, sy - LINK_BUMP), (xb + LINK_BUMP, sy), (xj, sy), (xj + jog, l7a.y),
           (l6a.x, l7a.y)]
    rep['link_centre_line'] = round(smooth(blk, LINK, pts, [2.0, 1.2, 1.2, 1.0, 1.0]), 3)
    rep['link_points'] = [(round(x, 3), round(y, 3)) for x, y in pts]
    # ground vias of the shunt parts
    for ref in ('C10', 'C11', 'R19'):
        cx.gnd_vias(blk.pad(ref, 2))
    c12 = blk.pad('C12', 2)                            # C12: vias to the south-west, clear of the RF_T8 line;
    # ruling V3: the upper via keeps 0.10 mm of mask web to C12.2 (copper gap VIA_PAD_GAP 0.13 mm; phase 3c: 0.06)
    xv = snap(c12.x - c12.w / 2 - VIA_PAD_GAP - VIA_R - 0.025)
    vs = [(xv, snap(c12.y + 0.25)), (xv, snap(c12.y + 0.95))]
    for q in vs:
        blk.via(GND, q)
    blk.track(GND, [c12.xy, vs[0], vs[1]], GND_W)
    # branches: radial out of the resistor, arc onto the run, arc into the cell port
    lens = {}
    for k, (ang, run) in BRANCH.items():
        p = blk.pad(f'R{10 + k}', 2)
        a = math.radians(ang)
        u = (math.cos(a), -math.sin(a))
        t = (run - p.y) / u[1]
        corner = (p.x + u[0] * t, run)
        port = CELL_PORT[k]
        r1 = 3.0 if abs(math.cos(a)) > 0.7 else 2.0
        r2 = min(2.0, abs(run - port[1]) - 0.2)
        lens[f'RF_T{k}'] = round(smooth(blk, f'RF_T{k}', [p.xy, corner, (port[0], run), port], [r1, r2]), 3)
    rep['branch_centre_line'] = lens
    return rep


# ---------------------------------------------------------------------- fences and stitching
FIDUCIALS = [(8.0, 12.0), (8.0, 93.0)]        # floorplan: 3 mm clear of other copper (not on the standalone board)
HOLES = [(4.0, 4.0), (4.0, 101.0)]           # floorplan: M3, 6.0 mm pad, 4.5 mm kept free of parts
RF_CLASSES = ('RF75', 'RF50')


def rf_geometry(blk):
    """Centre-line samples of every RF75 / RF50 track and arc of the block: [(x, y, half width)]."""
    pts = []
    for kind, it in blk.items:
        if kind != 'track' or blk.board.netclass(str(it.GetNetname())) not in RF_CLASSES:
            continue
        hw = TO_MM(it.GetWidth()) / 2
        a, b = it.GetStart(), it.GetEnd()
        if isinstance(it, pcbnew.PCB_ARC):
            m = it.GetMid()
            seq = [(TO_MM(a.x), TO_MM(a.y)), (TO_MM(m.x), TO_MM(m.y)), (TO_MM(b.x), TO_MM(b.y))]
        else:
            seq = [(TO_MM(a.x), TO_MM(a.y)), (TO_MM(b.x), TO_MM(b.y))]
        for p, q in zip(seq, seq[1:]):
            n = max(1, int(geom.dist(p, q) / 0.05))
            for i in range(n + 1):
                pts.append((p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n, hw))
    return pts


def keep_clear(blk, cx, cands, rf_gap=0.40, pad_gap=0.40):
    """Drop candidates whose via (0.45) would come within ``rf_gap`` of an RF track edge (as the L1 pour does),
    within ``pad_gap`` of a land of another net, inside the cut-out (+0.3 mm), near a fiducial or hole."""
    import numpy as np
    rf = np.array(rf_geometry(blk)) if rf_geometry(blk) else np.zeros((0, 3))
    pads = []
    for ref in blk.refs:
        for p in blk.board.fp(ref).Pads():
            if str(p.GetNetname()) == GND:
                continue
            bb = p.GetBoundingBox()
            pads.append((TO_MM(bb.GetLeft()), TO_MM(bb.GetTop()), TO_MM(bb.GetRight()), TO_MM(bb.GetBottom())))
    cut = cx.rep.get('cutout', {}).get('outline')
    zones = [outlines(it.Outline())[0] for kind, it in blk.items
             if kind == 'zone' and str(it.GetNetname()) != GND]
    silk = []                                         # nor under silkscreen text (labels, references)
    texts = [it for kind, it in blk.items if kind == 'text' and it.GetLayer() == pcbnew.F_SilkS]
    texts += [blk.board.fp(ref).Reference() for ref in blk.refs
              if blk.board.fp(ref).Reference().IsVisible() and blk.board.fp(ref).Reference().GetLayer() == pcbnew.F_SilkS]
    for t in texts:
        bb = t.GetBoundingBox()
        silk.append((TO_MM(bb.GetLeft()), TO_MM(bb.GetTop()), TO_MM(bb.GetRight()), TO_MM(bb.GetBottom())))
    yards = []                                        # no stitching via under a part body
    for ref in blk.refs:
        fp = blk.board.fp(ref)
        fp.BuildCourtyardCaches()
        yards += outlines(fp.GetCourtyard(pcbnew.F_CrtYd))
    out = []
    for x, y in cands:
        if len(rf):
            d = np.hypot(rf[:, 0] - x, rf[:, 1] - y) - rf[:, 2]
            if d.min() < 0.225 + rf_gap:
                continue
        if any(max(x0 - x, 0, x - x1) ** 2 + max(y0 - y, 0, y - y1) ** 2 < (0.225 + pad_gap) ** 2
               for x0, y0, x1, y1 in pads):
            continue
        if cut and (geom.point_in_poly(cut, x, y) or geom.poly_edge_dist(cut, x, y) < 0.30):
            continue
        if any(geom.point_in_poly(z, x, y) or geom.poly_edge_dist(z, x, y) < 0.225 + pad_gap for z in zones):
            continue
        if any(geom.point_in_poly(c, x, y) or geom.poly_edge_dist(c, x, y) < 0.225 for c in yards):
            continue
        if any(max(x0 - x, 0, x - x1) ** 2 + max(y0 - y, 0, y - y1) ** 2 < 0.30 ** 2 for x0, y0, x1, y1 in silk):
            continue
        if any(geom.dist((x, y), f) < 4.5 for f in FIDUCIALS) or any(geom.dist((x, y), h) < 5.0 for h in HOLES):
            continue
        out.append((x, y))
    return out


def arc_fence(blk, nets, off=1.0):
    """Fence candidates beside the arcs of the given nets: on both sides, ``off`` from the centre line, at the
    middle and the quarter points of every arc (straight offsets of a filleted polyline miss the inside of a bend)."""
    out = []
    want = {blk.net(n) for n in nets}
    for kind, it in blk.items:
        if kind != 'track' or not isinstance(it, pcbnew.PCB_ARC) or str(it.GetNetname()) not in want:
            continue
        a, m, b = it.GetStart(), it.GetMid(), it.GetEnd()
        (ax, ay), (mx, my), (bx, by) = [(TO_MM(v.x), TO_MM(v.y)) for v in (a, m, b)]
        d = 2 * (ax * (my - by) + mx * (by - ay) + bx * (ay - my))
        ux = ((ax ** 2 + ay ** 2) * (my - by) + (mx ** 2 + my ** 2) * (by - ay) + (bx ** 2 + by ** 2) * (ay - my)) / d
        uy = ((ax ** 2 + ay ** 2) * (bx - mx) + (mx ** 2 + my ** 2) * (ax - bx) + (bx ** 2 + by ** 2) * (mx - ax)) / d
        r = math.hypot(ax - ux, ay - uy)
        a0 = math.atan2(ay - uy, ax - ux)
        am = math.atan2(my - uy, mx - ux)
        da = (am - a0 + math.pi) % (2 * math.pi) - math.pi
        for t in (0.5, 1.0, 1.5):
            ang = a0 + da * t
            for rr in (r - off, r + off):
                if rr > 0.6:
                    out.append((snap(ux + rr * math.cos(ang)), snap(uy + rr * math.sin(ang))))
    return out


def stitching(blk, cx):
    """Ground vias: fence rows along the spine between every pair of RF lines (pitch 2.5 mm, rows 1.5-2.75 mm
    apart; the corridor between the branches is stitched ground), a fence on both sides of RF_LINK50 in the RF
    zone, and a 3 mm stitching grid over the rest of the RF zone's L1 ground."""
    rep = {}
    rows = [46.30, 48.00, 50.75, 52.50, 54.25, 57.00, 58.70]
    cands = []
    for y in rows:
        x = 41.25 if y in (48.00, 54.25) else 40.0
        while x <= 199.6:
            cands.append((snap(x), y))
            x += 2.5
    for y in (46.30, 58.70):                          # half-pitch candidates next to the star
        x = 111.25
        while x <= 129.0:
            cands.append((snap(x), y))
            x += 1.25
    for k, (ang, run) in BRANCH.items():              # outer side of the bend into each cell port
        port = CELL_PORT[k]
        r2 = min(2.0, abs(run - port[1]) - 0.2)
        sx = 1.0 if port[0] > STAR_AT[0] else -1.0     # side of the star the port lies on
        sy = 1.0 if port[1] > run else -1.0
        c = (port[0] - sx * r2, run + sy * r2)       # arc centre
        for a in (22.5, 45.0, 67.5):
            ux, uy = math.cos(math.radians(a)) * sx, -math.sin(math.radians(a)) * sy
            cands.append((snap(c[0] + ux * (r2 + 1.0)), snap(c[1] + uy * (r2 + 1.0))))
    cands = keep_clear(blk, cx, cands)
    rep['spine_rows'] = len(blk._try_vias(GND, cands, 0.45, 0.20, 'spine fence rows')[0])
    # RF_LINK50 inside the RF zone and LNA_OUT: both sides, 1.0 mm off the centre line
    link = cx.rep['spine']['link_points']
    zone_part = [p for p in link if p[0] <= 41.0] + [(41.0, STAR_AT[1])]
    cands = []
    for sgn in (+1, -1):
        for x, y, _, _ in geom.walk(geom.offset_polyline(zone_part, sgn * 1.0), 1.6, start=0.8):
            cands.append((snap(x), snap(y)))
    cands += arc_fence(blk, [LINK, LOUT])
    cands = keep_clear(blk, cx, cands)
    rep['link_fence'] = len(blk._try_vias(GND, cands, 0.45, 0.20, 'link fence')[0])
    # RF zone grid
    cands = []
    row = 0
    y = 1.5
    while y <= 103.5:
        x = 1.5 + (1.5 if row % 2 else 0.0)
        while x <= 38.6:
            cands.append((snap(x), snap(y)))
            x += 3.0
        y += 3.0
        row += 1
    cands = keep_clear(blk, cx, cands, pad_gap=0.60)
    rep['zone_grid'] = len(blk._try_vias(GND, cands, 0.45, 0.20, 'RF zone stitching')[0])
    return rep


# ---------------------------------------------------------------------- entry point
def build(blk, route=True):
    assert (blk.tf.ox, blk.tf.oy, blk.tf.rot) == (0.0, 0.0, 0), 'rf block is written in board coordinates'
    cx = Ctx(blk)
    place_front(blk)
    bus_y = place_lna_out(blk)
    place_regulator(blk, bus_y)
    place_testpoints(blk)
    place_spine(blk)
    route_front(blk, cx)
    route_lna_out(blk, cx, bus_y)
    cutout(blk, cx)
    j1_specials(blk)
    cx.rep['spine'] = route_spine(blk, cx)
    regulator_vias(blk, cx)
    cx.rep['testpoints'] = route_testpoints(blk, cx)
    cx.rep['router_regulator'] = route_regulator(blk, route) is not None
    cx.rep['stitching'] = stitching(blk, cx)
    return cx.rep
