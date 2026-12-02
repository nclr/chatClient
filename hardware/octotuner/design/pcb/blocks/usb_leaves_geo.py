"""Geometry helpers of the usb_leaves block (blocks/usb_leaves.py): USB90 pair polylines from a centre
line, 45 degree length-compensation bumps, small vector tools.  Pure geometry plus thin wrappers around
octopcb.Block primitives; no placement decision lives here.

Conventions (board = local frame, mm, y down):
  * a pair is drawn from its CENTRE line; ``p_side`` = 'L' or 'R' says on which side of the direction of
    travel net_p runs (seen on the screen);
  * every corner of a centre line is a 45 degree corner (the caller writes 45 degree chamfers), so the
    mitred offset lines are 45 degree corners too;
  * lengths returned are the summed track lengths of what was drawn.
"""
import math

from octopcb import geom

W = 0.28                      # USB90 track width (ARCHITECTURE M2)
GAP = 0.20                    # USB90 gap
HALF = (W + GAP) / 2          # 0.24: offset of each line from the centre line
NECK_W = 0.20                 # spec 05 2.3 neck-down
NECK_GAP = 0.15
NECK_HALF = (NECK_W + NECK_GAP) / 2
K45 = math.sqrt(2) - 1        # extra length of a 45 degree bump per unit of base


def r6(p):
    return (round(p[0], 6), round(p[1], 6))


def add(p, v, k=1.0):
    return r6((p[0] + v[0] * k, p[1] + v[1] * k))


def left_of(d):
    """Unit normal to the LEFT of travel direction d on the screen (y down)."""
    return (d[1], -d[0])


def plen(pts):
    return geom.length(pts)


def lines(centre, p_side, half=HALF):
    """(P polyline, N polyline) at +-half around a centre line."""
    left = [r6(p) for p in geom.offset_polyline(centre, +half)]
    right = [r6(p) for p in geom.offset_polyline(centre, -half)]
    return (left, right) if p_side == 'L' else (right, left)


def bump_row(a, b, extra, side, max_h=0.50, gap=0.15, at=0.5):
    """Points of a straight segment a-b with a row of 45 degree triangular bumps (base bw, height bw/2)
    that add ``extra`` mm of length.  ``side`` +1 bulges to the LEFT of travel a->b, -1 to the right.
    ``at`` (0..1) places the row along the segment (0.5 = centred).  Spec 03 6.2 rule 5: height <= 3 w.
    Returns [a, ..., b] (just [a, b] when extra < 0.01)."""
    if extra < 0.01:
        return [r6(a), r6(b)]
    nb = max(1, int(math.ceil(extra / K45 / 2 / max_h - 1e-9)))
    bw = extra / K45 / nb
    span = nb * bw + (nb - 1) * gap
    L = geom.dist(a, b)
    if span > L - 0.3:
        raise ValueError(f'bump_row: {nb} bump(s) of base {bw:.3f} need {span:.2f} mm, segment {L:.2f} mm')
    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = left_of(u)
    n = (n[0] * side, n[1] * side)
    s = (L - span) * at
    out = [r6(a)]
    for _ in range(nb):
        p0 = add(a, u, s)
        pm = add(add(p0, u, bw / 2), n, bw / 2)
        p1 = add(p0, u, bw)
        out += [p0, pm, p1]
        s += bw + gap
    return out + [r6(b)]


def insert_bumps(line, seg_index, extra, side, **kw):
    """Replace segment ``seg_index`` of polyline ``line`` by a bump row (see bump_row)."""
    a, b = line[seg_index], line[seg_index + 1]
    return line[:seg_index] + bump_row(a, b, extra, side, **kw) + line[seg_index + 2:]


def chamfered(pts, d):
    """Polyline with every corner cut by ``d`` on both sides (for 90 degree corners this gives a 45 degree
    chamfer).  End points stay."""
    return [r6(p) for p in geom.chamfer(pts, d)]


def draw(blk, net, pts, width=W, layer='F.Cu'):
    blk.track(net, pts, width, layer=layer)
    return plen(pts)
