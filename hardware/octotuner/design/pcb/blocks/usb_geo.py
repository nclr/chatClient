"""Geometry helpers of the usb block (blocks/usb.py): hub pin geometry, pair chirality, the P/N twist,
small polyline tools.  Pure geometry plus thin wrappers around octopcb.Block primitives; no placement
decisions live here (those are in usb.py).

Chirality.  Seen along the direction of travel, the D+ line of a pair is either on the LEFT or on the
RIGHT of the D- line.  On one copper layer a pair cannot change that (it would have to cross itself).
Every pad pair has a fixed requirement: leaving the pads, D+ is on a fixed side; arriving at the
pads, D+ must be on a fixed side.  ``pad_side(pp, pn)`` gives that side for travel AWAY from the pads
(the pads' common escape direction); for travel INTO the pads the side is the opposite one.  A link
from pads A to pads B needs a twist exactly when side_out(A) != side_in(B).
"""
import math

from octopcb import geom

HALF_PITCH = 0.24             # USB90 pair: (0.28 + 0.20) / 2
MAX_BUMP_H = 0.55             # largest bump height (bump base 1.1 mm)
W = 0.28
NECK = 0.20


# ---------------------------------------------------------------------------- small vector tools
def add(p, v, k=1.0):
    return (round(p[0] + v[0] * k, 6), round(p[1] + v[1] * k, 6))


def unit(v):
    L = math.hypot(*v)
    return (v[0] / L, v[1] / L)


def left_of(d):
    """Unit normal to the LEFT of travel direction d on screen (y down)."""
    return (d[1], -d[0])


def snap(p, g=0.05):
    return (round(round(p[0] / g) * g, 6), round(round(p[1] / g) * g, 6))


def polylen(pts):
    return geom.length(pts)


# ---------------------------------------------------------------------------- chirality
def pad_side(pp, pn):
    """'L' or 'R': side of the D+ pad seen along the travel direction AWAY from the two pads
    (their common escape direction)."""
    d = (pp.ux, pp.uy)
    n = left_of(d)
    s = (pp.x - pn.x) * n[0] + (pp.y - pn.y) * n[1]
    return 'L' if s > 0 else 'R'


def needs_twist(start_pads, end_pads):
    """start_pads / end_pads = (pad_p, pad_n).  Leaving the start pads D+ is on side_out; arriving
    at the end pads the travel direction is opposite to their escape direction, so D+ must be on
    the opposite of pad_side(end)."""
    s_out = pad_side(*start_pads)
    e_out = pad_side(*end_pads)
    s_in_needed = 'R' if e_out == 'L' else 'L'
    return s_out != s_in_needed


# ---------------------------------------------------------------------------- hub geometry (USB2514B, rot 0)
# footprint frame: pins 1-9 down the west side, 10-18 along the south side, 19-27 up the east side,
# 28-36 along the north side right to left; land ends at +-3.2, courtyard +-3.445 along the rows
def hub_pin_local(n):
    """Pin centre in the footprint frame (rotation 0)."""
    if 1 <= n <= 9:
        return (-2.75, -2.0 + 0.5 * (n - 1))
    if 10 <= n <= 18:
        return (-2.0 + 0.5 * (n - 10), 2.75)
    if 19 <= n <= 27:
        return (2.75, 2.0 - 0.5 * (n - 19))
    if 28 <= n <= 36:
        return (2.0 - 0.5 * (n - 28), -2.75)
    raise ValueError(n)


# ---------------------------------------------------------------------------- the twist
def twist_geometry(start, d, p_left, spread=0.55, extra_x=0.0):
    """Geometry of a P/N twist that starts at ``start`` (point on the pair centre line), travel
    direction ``d`` (unit, axis-aligned); the line on the LEFT before the twist (X) ends on the right.

    Both lines change layer twice at the same place (spec 03 6.2 rule 4): at s0 the two lines have
    spread to +-``spread`` (mirrored 45 degree jogs) and drop to L4 through one via each; X runs
    diagonally on L4 under the other line (Y) and comes up on the far side; Y comes up again at once
    and crosses over X's L4 run on L1.  Per line: 2 vias.  Rules kept by construction:
      * no two P/N segments on L1 are parallel AND facing each other at a gap other than the pair
        gap (KiCad's diff-pair coupling test treats every such pair as coupled, any distance);
      * the two lines are equally long (Y gets one 45 degree bump), via counts are equal;
      * vias and tracks of the two nets keep >= 0.20 mm.
    Returns a dict of polylines per role and layer, via positions, GND via positions, the end point
    of the centre line and the L3 island polygon."""
    h = HALF_PITCH
    n = left_of(d)
    r2 = math.sqrt(2)

    def P(s, t):                                    # s along travel, t to the left
        return (round(start[0] + d[0] * s + n[0] * t, 6), round(start[1] + d[1] * s + n[1] * t, 6))
    sp = spread
    s0 = 0.15 + (sp - h)                            # end of the spread jogs = the first vias
    # X (left line): L1 +h -> +sp, via; L4: straight 0.45, diagonal to -sp, straight to s1; via
    xa = [P(0, h), P(0.15, h), P(s0, sp)]
    vy2_s = s0 + 0.6                                # Y comes up again here
    ys_h = vy2_s + 0.50                             # Y leaves -sp here (after 0.50 mm at -sp)
    sy = ys_h + (sp + h)                            # Y is back on +h here
    s1 = sy + h + sp + 0.05                         # X's L1 jog must not face Y's diagonal: starts beyond it
    x4 = [P(s0, sp), P(s0 + 0.45, sp), P(s0 + 0.45 + 2 * sp, -sp), P(s1, -sp)]
    sx = s1 + (sp - h)                              # X back on -h
    ya = [P(0, -h), P(0.15, -h), P(s0, -sp)]
    y4 = [P(s0, -sp), P(vy2_s, -sp)]
    # actual lengths up to s = sx (from there both lines run straight to s_end)
    lx = polylen(xa) + polylen(x4) + polylen([P(s1, -sp), P(sx, -h)])
    ly = polylen(ya) + polylen(y4) + polylen([P(vy2_s, -sp), P(ys_h, -sp), P(sy, h), P(sx, h)])
    # extra_x: how much longer X is than Y in the rest of the link (outside the twist); the twist
    # makes the two nets equal over the whole link with one 45 degree bump on the shorter line
    extra = (lx + extra_x) - ly
    # compensation: 45 degree bumps of at most MAX_BUMP_H height (spec 03 6.2 rule 5: <= 3 w), one after
    # the other on the shorter line, bulging away from the other line
    nb = max(1, int(math.ceil(abs(extra) / (r2 - 1) / 2 / MAX_BUMP_H - 1e-9))) if abs(extra) > 0.01 else 0
    b = abs(extra) / (r2 - 1) / nb if nb else 0.0
    b0 = sx + 0.10
    s_end = b0 + nb * (b + 0.15) + 0.10
    yb = [P(vy2_s, -sp), P(ys_h, -sp), P(sy, h)]
    xb = [P(s1, -sp), P(sx, -h)]
    for i in range(nb):
        q = b0 + i * (b + 0.15)
        if extra > 0:
            yb += [P(q, h), P(q + b / 2, h + b / 2), P(q + b, h)]
        else:
            xb += [P(q, -h), P(q + b / 2, -h - b / 2), P(q + b, -h)]
    yb.append(P(s_end, h))
    xb.append(P(s_end, -h))
    box = [P(-0.3, sp + 1.0), P(s_end + 0.3, sp + 1.0), P(s_end + 0.3, -sp - 1.0), P(-0.3, -sp - 1.0)]
    return {'x_l1_in': xa, 'x_l4': x4, 'x_l1_out': xb, 'y_l1_in': ya, 'y_l4': y4, 'y_l1_out': yb,
            'vias_x': [P(s0, sp), P(s1, -sp)], 'vias_y': [P(s0, -sp), P(vy2_s, -sp)],
            'end': P(s_end, 0.0), 'length': s_end, 'x_is': 'P' if p_left else 'N', 'box': box,
            'gnd_vias': [P(s0 - 0.1, sp + 0.75), P(s1 + 0.1, -sp - 0.75)]}


def draw_twist(blk, net_p, net_n, start, d, p_left, spread=0.55, l3_island=True, extra_p=0.0):
    """Draw a twist (see twist_geometry); returns (end point, report)."""
    g = twist_geometry(start, d, p_left, spread, extra_x=(extra_p if p_left else -extra_p))
    nx, ny = (net_p, net_n) if p_left else (net_n, net_p)
    w = W
    blk.track(nx, g['x_l1_in'], w)
    blk.track(nx, g['x_l4'], w, layer='B.Cu')
    blk.track(nx, g['x_l1_out'], w)
    blk.track(ny, g['y_l1_in'], w)
    blk.track(ny, g['y_l4'], w, layer='B.Cu')
    blk.track(ny, g['y_l1_out'], w)
    for v in g['vias_x']:
        blk.via(nx, v)
    for v in g['vias_y']:
        blk.via(ny, v)
    for v in g['gnd_vias']:
        blk.via('GND', v)
    if l3_island:
        blk.zone('GND', 'In2.Cu', g['box'], priority=12, name=f'{blk.name}:L3 GND under twist {net_p}')
    lx = polylen(g['x_l1_in']) + polylen(g['x_l4']) + polylen(g['x_l1_out'])
    ly = polylen(g['y_l1_in']) + polylen(g['y_l4']) + polylen(g['y_l1_out'])
    rep = {'kind': 'twist', 'net_p': blk.net(net_p), 'net_n': blk.net(net_n), 'at': [round(v, 3) for v in start],
           'len_x': round(lx, 4), 'len_y': round(ly, 4), 'x_is': g['x_is'], 'vias': 4}
    blk.reports.append(rep)
    return g['end'], rep


def draw_line(blk, net, pts, width=W, layer='F.Cu'):
    """Track polyline; returns its length (for the pair length bookkeeping)."""
    blk.track(net, pts, width, layer=layer)
    return polylen(pts)


def pair_lines(centre, p_side):
    """(P polyline, N polyline) at +-HALF_PITCH around a centre line; p_side 'L' or 'R' of travel."""
    left = geom.offset_polyline(centre, +HALF_PITCH)
    right = geom.offset_polyline(centre, -HALF_PITCH)
    return (left, right) if p_side == 'L' else (right, left)


def bumped(seg, extra, side, max_h=MAX_BUMP_H, gap=0.15):
    """Two-point axis-parallel segment ``seg`` with 45 degree bumps (base b, height b / 2) that add ``extra``
    mm of length, bulging to the +normal side (``side`` +1) or the -normal side (-1) of the segment, the
    row centred on the segment.  The normal of a horizontal segment is +y, of a vertical one +x.  Spec 03
    6.2 rule 5: bump height <= 3 w.  Returns the polyline (unchanged when ``extra`` < 0.02 mm).
    (Added in the second USB root round, ruling B2: the length match of the via-free upstream pairs.)"""
    (xa, ya), (xb, yb) = seg
    if extra < 0.02:
        return [tuple(seg[0]), tuple(seg[1])]
    k = math.sqrt(2) - 1
    nb = max(1, int(math.ceil(extra / k / 2 / max_h - 1e-9)))
    b = extra / k / nb
    span = nb * b + (nb - 1) * gap
    L = math.hypot(xb - xa, yb - ya)
    if span > L - 0.2:
        raise ValueError(f'bumped: {nb} bump(s) of base {b:.3f} need {span:.2f} mm, the segment is {L:.2f} mm')
    u = ((xb - xa) / L, (yb - ya) / L)
    nrm = (0.0, 1.0) if abs(u[1]) < 1e-9 else (1.0, 0.0)
    s = (L - span) / 2
    out = [(xa, ya)]
    for _ in range(nb):
        p0 = (xa + u[0] * s, ya + u[1] * s)
        pm = (p0[0] + u[0] * b / 2 + nrm[0] * side * b / 2, p0[1] + u[1] * b / 2 + nrm[1] * side * b / 2)
        p1 = (p0[0] + u[0] * b, p0[1] + u[1] * b)
        out += [(round(p0[0], 6), round(p0[1], 6)), (round(pm[0], 6), round(pm[1], 6)), (round(p1[0], 6), round(p1[1], 6))]
        s += b + gap
    return out + [(xb, yb)]
