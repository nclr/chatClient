"""Proof of ruling B2 (docs/ARCHITECTURE.md section 11): with L301's windings swapped (D+ on winding B, pins
2 -> 3; D- on winding A, pins 1 -> 4) the upstream path J301 -> U304 -> L301 -> U301 is planar on L1 for both
lines, with J301, U304, L301 and U301 exactly where the USB root layout puts them (design/pcb/blocks/usb.py,
place_root).  Two parts, both run from design/pcb:

1. Constructive: this file is also a layout module.  It places the five parts of the path with usb.place_root,
   draws both pairs on L1 with no via (receptacle links and the run through U304 as blocks/usb.py draws them,
   then straight into L301's 1/2 side and from its 3/4 side round one left turn into U301 pins 31 / 30) and
   lets kicad-cli DRC with the project rule file judge it:

     python3 -m octopcb.build --board /tmp/b2proof/b2proof.kicad_pcb \\
         --layout ../standalone/usb/tools/b2_proof.py layout fill drc stats

2. Chirality, from the pad centres of the board built in 1 (or any board with the four parts placed):

     python3 ../standalone/usb/tools/b2_proof.py /tmp/b2proof/b2proof.kicad_pcb

   On one copper layer the line on the LEFT of the direction of travel can never become the line on the right
   (it would have to cross the other line).  A link from the exit pads of one part to the entry pads of the next
   is planar iff D+ leaves on the side it must arrive on.  Inside U304 the lines run straight under the body
   (3 -> 4, 1 -> 6) and keep their order; L301's windings are inside the part.  The table is printed for the
   four combinations (L301 swapped or not) x (U304 channels swapped or not).

Not part of the layout and not a block: a scratch proof, its board is not kept.
"""
import importlib.util
import itertools
import math
import re
import sys
from pathlib import Path

PCB_DIR = Path(__file__).resolve().parents[3] / 'pcb'

REFS = ['J301', 'U304', 'L301', 'U301', 'C306']
CONN_P, CONN_N, UP_P, UP_N = '/USB/USB_CONN_P', '/USB/USB_CONN_N', '/USB/USB_UP_P', '/USB/USB_UP_N'
BOX = (200.0, 12.0, 240.0, 34.0)


def _usb():
    spec = importlib.util.spec_from_file_location('usb_block_for_b2_proof', PCB_DIR / 'blocks' / 'usb.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------------------------------ 1. layout module
def refs():
    return REFS


def allow_unconnected():
    """Every net of the five parts except the two upstream pairs (those must be complete)."""
    from octopcb import rules
    from octopcb.netlist import Netlist
    nl = Netlist(rules.NETLIST)
    nets = set()
    for r in REFS:
        nets.update(nl.comps[r].pins.values())
    return sorted(n for n in nets if not re.fullmatch(r'/USB/USB_(CONN|UP)_[PN]', n))


def bumped(seg, extra, side, max_h=0.55):
    """Two-point horizontal segment with 45 degree bumps (base b, height b / 2) adding ``extra`` mm, bulging to
    +y (side +1) or -y, centred on the segment (spec 03 6.2 rule 5: height <= 3 w)."""
    (xa, y), (xb, _) = seg
    if extra < 0.02:
        return list(seg)
    k = math.sqrt(2) - 1
    nb = max(1, math.ceil(extra / k / 2 / max_h - 1e-9))
    b = extra / k / nb
    span = nb * b + (nb - 1) * 0.15
    x = (xa + xb) / 2 + span / 2
    out = [(xa, y)]
    for _ in range(nb):
        out += [(round(x, 6), y), (round(x - b / 2, 6), round(y + side * b / 2, 6)), (round(x - b, 6), y)]
        x -= b + 0.15
    return out + [(xb, y)]


def build(board, route=True):
    from octopcb import floorplan, geom
    from octopcb.ctx import Block
    usb = _usb()
    ug = usb.ug
    floorplan.outline(board, *BOX, radius=1.0)
    floorplan.planes(board, box=BOX)
    blk = Block(board, 'b2proof', region=geom.rect(BOX[0], BOX[1], BOX[2] + 1.0, BOX[3]))   # + J301's mouth tab
    usb.place_root(blk)                                 # J301, U304, L301, U301, C306 as the USB root layout
    jp = {n: blk.pad('J301', n) for n in ('A6', 'A7', 'B6', 'B7')}
    h = ug.HALF_PITCH
    L = {CONN_P: 0.0, CONN_N: 0.0, UP_P: 0.0, UP_N: 0.0}

    def line(net, pts, w=0.28):
        blk.track(net, pts, w)
        L[net] += geom.length(pts)
    # receptacle links (D+ in front of the land row, D- behind it) and the run through U304: as blocks/usb.py
    fx = jp['A6'].x + jp['A6'].w / 2
    rx = jp['A6'].x - jp['A6'].w / 2
    lx_ = fx + 0.40
    line(CONN_P, [(fx - 0.10, jp['B6'].y), (lx_ - 0.10, jp['B6'].y), (lx_, jp['B6'].y + 0.10),
                  (lx_, jp['A6'].y - 0.10), (lx_ - 0.10, jp['A6'].y), (fx - 0.10, jp['A6'].y)], 0.20)
    yc = (jp['B6'].y + jp['A7'].y) / 2
    bx = rx - 0.55
    yb7 = jp['B7'].y - 0.08
    line(CONN_N, [(bx, yc + h), (bx, yb7 - 0.15), (bx + 0.15, yb7), (rx + 0.08, yb7)], 0.20)
    u3, u1 = blk.pad('U304', 3), blk.pad('U304', 1)
    u4, u6 = blk.pad('U304', 4), blk.pad('U304', 6)
    s = abs(u3.y - (yc - h))
    ex = u3.x + u3.w / 2
    x0 = ex - 0.08 + s
    line(CONN_P, [(rx + 0.15, yc - h), (x0, yc - h), (x0 - s, u3.y), (u4.x, u4.y)])
    line(CONN_N, [(rx + 0.15, yc + h), (x0, yc + h), (x0 - s, u1.y), (u6.x, u6.y)])
    p2, p5 = blk.pad('U304', 2), blk.pad('U304', 5)    # GND and clamp capacitor between the rows, as usb.py
    blk.via('GND', usb.U304_AT)
    blk.track('GND', [p2.xy, usb.U304_AT], 0.30)
    c1_, c2_ = blk.pad('C306', 1), blk.pad('C306', 2)
    blk.track('/USB/ESD_VCLAMP', [p5.xy, c1_.xy], 0.30)
    gv = (round(c2_.x - c2_.w / 2 - 0.15 - 0.225 - 0.03, 2), yc)
    blk.via('GND', gv)
    blk.track('GND', [c2_.xy, gv], 0.30)
    xw = gv[0] - 0.30
    line(CONN_P, [(u4.x, u4.y), (xw, u4.y), (xw - s, yc - h)])
    line(CONN_N, [(u6.x, u6.y), (xw, u6.y), (xw - s, yc + h)])
    # ruling B2: straight on into L301's 1/2 side, D+ (north = right of travel) into pad 2, D- into pad 1
    c2, c1 = blk.pad('L301', 2), blk.pad('L301', 1)
    if (c2.net, c1.net) != (CONN_P, CONN_N):
        raise ValueError(f'L301 pads 2 / 1 are on {c2.net} / {c1.net}: the netlist is not the B2 netlist')
    j = c1.y - (yc + h)
    ce = c1.x + c1.w / 2
    t_end = ce - 0.08 + j
    pre_p = L[CONN_P] + geom.length([(xw - s, yc - h), (t_end, yc - h), (ce - 0.08, c2.y), c2.xy])
    pre_n = L[CONN_N] + geom.length([(xw - s, yc + h), (t_end, yc + h), (ce - 0.08, c1.y), c1.xy])
    line(CONN_P, [(xw - s, yc - h), (t_end, yc - h), (ce - 0.08, c2.y), c2.xy])
    line(CONN_N, bumped([(xw - s, yc + h), (t_end, yc + h)], pre_p - pre_n, +1) + [(ce - 0.08, c1.y), c1.xy])
    # L301 3/4 side -> one left turn -> U301 pins 31 (D+) / 30 (D-): D+ stays on the right of travel
    a3, a4 = blk.pad('L301', 3), blk.pad('L301', 4)
    if (a3.net, a4.net) != (UP_P, UP_N):
        raise ValueError(f'L301 pads 3 / 4 are on {a3.net} / {a4.net}: the netlist is not the B2 netlist')
    we = a4.x - a4.w / 2
    p31, p30 = blk.pad('U301', 31), blk.pad('U301', 30)
    xc = (p31.x + p30.x) / 2
    yend = p31.y - p31.h / 2 - 0.15
    corner = [(we + 0.08 - j, yc), (xc + 0.60, yc), (xc, yc + 0.60), (xc, yend)]
    cp, cn = ug.pair_lines(corner, 'R')
    line(UP_P, [a3.xy, (we + 0.08, a3.y), cp[0]])
    line(UP_N, [a4.xy, (we + 0.08, a4.y), cn[0]])
    lp = L[UP_P] + geom.length(cp + [p31.xy])
    ln = L[UP_N] + geom.length(cn + [p30.xy])
    line(UP_P, cp + [p31.xy])
    line(UP_N, bumped(cn[:2], lp - ln, +1) + cn[2:] + [p30.xy])
    return {'lengths': {k: round(v, 4) for k, v in L.items()}}


# ------------------------------------------------------------------------------------------ 2. chirality
def chirality(board_path):
    import pcbnew
    b = pcbnew.LoadBoard(str(board_path))
    fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
    P = {}
    for ref, nums in (('J301', ('A6', 'B6', 'A7', 'B7')), ('U304', '123456'), ('L301', '1234'), ('U301', ('30', '31'))):
        fp = fps[ref]
        print(f'{ref}: at ({pcbnew.ToMM(fp.GetPosition().x):.3f}, {pcbnew.ToMM(fp.GetPosition().y):.3f}) '
              f'rot {fp.GetOrientationDegrees():.0f}:  ' + ', '.join(
                  f'{n} ({pcbnew.ToMM(p.GetPosition().x):.3f}, {pcbnew.ToMM(p.GetPosition().y):.3f})'
                  for n in nums for p in fp.Pads() if str(p.GetNumber()) == n))
        for n in nums:
            p = [q for q in fp.Pads() if str(q.GetNumber()) == n][0].GetPosition()
            P[(ref, n)] = (pcbnew.ToMM(p.x), pcbnew.ToMM(p.y))

    def side(pp, pn, d):
        n = (d[1], -d[0])                               # left normal of travel direction d (y down)
        return 'L' if (pp[0] - pn[0]) * n[0] + (pp[1] - pn[1]) * n[1] > 0 else 'R'

    def towards(a, b):
        ma = ((a['P'][0] + a['N'][0]) / 2, (a['P'][1] + a['N'][1]) / 2)
        mb = ((b['P'][0] + b['N'][0]) / 2, (b['P'][1] + b['N'][1]) / 2)
        L_ = math.hypot(mb[0] - ma[0], mb[1] - ma[1])
        return ((mb[0] - ma[0]) / L_, (mb[1] - ma[1]) / L_)
    total = {}
    for l_sw, u_sw in itertools.product((False, True), (False, True)):
        j_exit = {'P': P[('J301', 'B6')], 'N': P[('J301', 'A7')]}      # the inner contacts, as blocks/usb.py
        u_in = {'P': P[('U304', '1')], 'N': P[('U304', '3')]} if u_sw else {'P': P[('U304', '3')], 'N': P[('U304', '1')]}
        u_out = {'P': P[('U304', '6')], 'N': P[('U304', '4')]} if u_sw else {'P': P[('U304', '4')], 'N': P[('U304', '6')]}
        l_in = ({'P': P[('L301', '2')], 'N': P[('L301', '1')]} if l_sw else {'P': P[('L301', '1')], 'N': P[('L301', '2')]})
        l_out = ({'P': P[('L301', '3')], 'N': P[('L301', '4')]} if l_sw else {'P': P[('L301', '4')], 'N': P[('L301', '3')]})
        hub = {'P': P[('U301', '31')], 'N': P[('U301', '30')]}
        rows = []
        for name, a, c, d_out, d_in in (('J301 -> U304', j_exit, u_in, None, None),
                                        ('U304 (under the package)', u_in, u_out, None, None),
                                        ('U304 -> L301', u_out, l_in, None, None),
                                        ('L301 -> U301 (left turn)', l_out, hub, (-1.0, 0.0), (0.0, 1.0))):
            so = side(a['P'], a['N'], d_out or towards(a, c))
            si = side(c['P'], c['N'], d_in or towards(a, c))
            rows.append((name, so, si))
        tw = sum(1 for _, so, si in rows if so != si)
        total[(l_sw, u_sw)] = tw
        print(f'\nL301 windings swapped: {l_sw!s:5s}  U304 channels swapped: {u_sw!s:5s}  -> links needing a twist: {tw}')
        for name, so, si in rows:
            print(f'    {name:28s} D+ leaves on {so}, must arrive on {si}: {"planar" if so == si else "TWIST"}')
    best = min(total, key=lambda k: (total[k], k[1], k[0]))
    print(f'\nminimal combination: L301 swapped {best[0]}, U304 swapped {best[1]}: {total[best]} twist(s)')
    return total[best] == 0 and best == (True, False)


if __name__ == '__main__':
    sys.exit(0 if chirality(sys.argv[1]) else 1)
