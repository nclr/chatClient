"""The P/N twist of a USB90 pair (ARCHITECTURE ruling B3, spec 03 section 6.2 rule 4): pure geometry.
The drawing primitive is ctx.Block.twist(); "build stats" checks what the ruling allows (stats.hub_twists).

Why a twist exists at all: seen along the direction of travel the D+ line of a pair is on the left or on
the right of the D- line, and on one copper layer that can never change.  Every USB2514B port has D- on the
lower pin number, so a link from a root downstream port to a leaf upstream port (both parts on top) always
arrives with D+ on the wrong side: exactly one twist per hub-to-hub link (HUBA, HUBB) is allowed (B3).

Construction (model: the first USB author's blocks/usb_geo.twist_geometry, built and DRC-checked in the USB
root layout).  Start point on the pair centre line, travel direction d, the line on the LEFT before the
twist is X, the other Y:
  * both lines spread with mirrored 45 degree jogs to +-``spread`` and drop to L4 through one via each;
  * X runs on L4 straight, diagonally under Y's path and straight again, and comes up on the far side;
  * Y comes up again after 0.6 mm of L4 and crosses over X's L4 run on L1 with one 45 degree diagonal;
  * both lines converge to the pair pitch; the shorter one gets 45 degree bumps (height <= MAX_BUMP_H,
    spec 03 6.2 rule 5: <= 3 w) so that the two lines are equally long over the whole link (``extra_x``).
Per line: 2 vias, L4 pieces of about 0.6 mm (Y) and 3.2 mm (X) at the default spread (B3: <= 4 mm).
No two P / N segments on L1 are parallel AND facing each other at a gap other than the pair gap: KiCad's
diff-pair coupling test treats any such pair of segments as coupled, at any distance, and reported
diff_pair_gap errors for an earlier construction.  Four GND stitching vias sit beside the twist and an L3
GND island (``box``) lies under it: the L4 pieces are referenced to L3 (spec 03 6.2 rule 2), which under
the USB strips is the +3V3 plane.  Ruling V4 (return path): every signal via has a GND via whose centre is
0.60 - 1.00 mm from it (0.76 mm for the two vias of X, 0.81 mm for both vias of Y), the island holds four
GND vias, and the L4 GND pour must surround the L4 pieces ("build stats" checks all three,
vchecks.twist_returns).
"""
import math

from . import geom

MAX_BUMP_H = 0.55


def left_of(d):
    """Unit normal to the LEFT of travel direction d on screen (y down)."""
    return (d[1], -d[0])


def geometry(start, d, spread=0.55, half_pitch=0.24, extra_x=0.0):
    """Polylines (LOCAL mm) of a twist that starts at ``start`` (a point on the pair centre line) with
    travel direction ``d`` (unit vector; axis-aligned keeps the 0.05 mm grid).  ``half_pitch`` = (w + gap) / 2
    of the pair; ``extra_x`` = how much longer X (the line on the left before the twist) is than Y in the
    REST of the link: the bumps make the whole link equal.  Returns a dict:
      x_l1_in, x_l4, x_l1_out, y_l1_in, y_l4, y_l1_out   polylines per line and layer
      vias_x, vias_y        the two via positions of each line
      gnd_vias              four GND stitching vias beside the twist (ruling V4)
      box                   polygon of the L3 GND island under the twist
      end                   end point on the centre line (both lines back at +-half_pitch)
      length                length of the twist along d; len_x / len_y the line lengths inside it;
      l4_x / l4_y           length of each line's L4 piece"""
    d = (float(d[0]), float(d[1]))
    L_ = math.hypot(*d)
    d = (d[0] / L_, d[1] / L_)
    h = half_pitch
    n = left_of(d)
    r2 = math.sqrt(2)

    def P(s, t):                                    # s along travel, t to the left
        return (round(start[0] + d[0] * s + n[0] * t, 6), round(start[1] + d[1] * s + n[1] * t, 6))
    sp = spread
    if sp < h + 0.25:
        raise ValueError(f'twist spread {sp} mm: needs at least half pitch + 0.25 = {h + 0.25:.2f} mm (via clearance)')
    s0 = 0.15 + (sp - h)                            # end of the spread jogs = the first vias
    xa = [P(0, h), P(0.15, h), P(s0, sp)]
    vy2_s = s0 + 0.6                                # Y comes up again here
    ys_h = vy2_s + 0.50                             # Y leaves -sp here (after 0.50 mm at -sp)
    sy = ys_h + (sp + h)                            # Y is back on +h here
    s1 = sy + h + sp + 0.05                         # X's L1 jog must not face Y's diagonal: starts beyond it
    x4 = [P(s0, sp), P(s0 + 0.45, sp), P(s0 + 0.45 + 2 * sp, -sp), P(s1, -sp)]
    sx = s1 + (sp - h)                              # X back on -h
    ya = [P(0, -h), P(0.15, -h), P(s0, -sp)]
    y4 = [P(s0, -sp), P(vy2_s, -sp)]
    lx = geom.length(xa) + geom.length(x4) + geom.length([P(s1, -sp), P(sx, -h)])
    ly = geom.length(ya) + geom.length(y4) + geom.length([P(vy2_s, -sp), P(ys_h, -sp), P(sy, h), P(sx, h)])
    extra = (lx + extra_x) - ly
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
            # ruling V4: X's vias (s0, +sp), (s1, -sp) get the first and the last GND via (0.76 mm), Y's vias
            # (s0, -sp), (vy2_s, -sp) share the second (0.81 mm from both); the third makes four per island
            'gnd_vias': [P(s0 - 0.1, sp + 0.75), P(s0 + 0.3, -sp - 0.75), P((sy + s1) / 2, sp + 0.75),
                         P(s1 + 0.1, -sp - 0.75)],
            'end': P(s_end, 0.0), 'length': round(s_end, 6), 'box': box, 'bumps': nb,
            'len_x': geom.length(xa) + geom.length(x4) + geom.length(xb),
            'len_y': geom.length(ya) + geom.length(y4) + geom.length(yb),
            'l4_x': geom.length(x4), 'l4_y': geom.length(y4)}


def side_of_p(pad_p, pad_n):
    """'L' or 'R': side of the D+ pad seen along the travel direction AWAY from two pads (their common
    escape direction, PadRef.ux / uy).  A link from pads A to pads B needs a twist exactly when
    side_of_p(A) == side_of_p(B) (arriving, the travel direction is opposite to B's escape direction)."""
    n = left_of((pad_p.ux, pad_p.uy))
    s = (pad_p.x - pad_n.x) * n[0] + (pad_p.y - pad_n.y) * n[1]
    return 'L' if s > 0 else 'R'


def needs_twist(start_pads, end_pads):
    """start_pads / end_pads = (PadRef P, PadRef N) at the two ends of a link.  True if the link cannot
    be planar on one layer."""
    return side_of_p(*start_pads) == side_of_p(*end_pads)
