"""Plain geometry helpers (millimetres, x right, y DOWN).  No pcbnew in here.

Angles are KiCad angles: degrees, positive = counter-clockwise as seen on the screen.  With y
pointing down that is   (x, y) -> (x cos a + y sin a, -x sin a + y cos a).
"""
import math

import numpy as np

EPS = 1e-9
DIRS = {'E': (1, 0), 'W': (-1, 0), 'N': (0, -1), 'S': (0, 1)}       # N = towards -y (up on screen)


def rot_vec(dx, dy, a):
    a = a % 360
    if a == 0:
        return dx, dy
    if a == 90:
        return dy, -dx
    if a == 180:
        return -dx, -dy
    if a == 270:
        return -dy, dx
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return dx * c + dy * s, -dx * s + dy * c


def side_of(dx, dy):
    """'N' 'E' 'S' 'W' of a direction vector (dominant axis)."""
    if abs(dx) >= abs(dy):
        return 'E' if dx > 0 else 'W'
    return 'S' if dy > 0 else 'N'


class Transform:
    """Rigid transform local -> board: rotation by 0/90/180/270 about the block origin, then
    translation of the origin to ``origin`` (board mm)."""

    def __init__(self, origin=(0.0, 0.0), rot=0):
        if rot % 90:
            raise ValueError('block rotation must be 0, 90, 180 or 270')
        self.ox, self.oy = float(origin[0]), float(origin[1])
        self.rot = int(rot) % 360

    def pt(self, x, y):
        dx, dy = rot_vec(x, y, self.rot)
        return round(self.ox + dx, 6), round(self.oy + dy, 6)

    def pts(self, pts):
        return [self.pt(x, y) for x, y in pts]

    def vec(self, dx, dy):
        return rot_vec(dx, dy, self.rot)

    def inv(self, x, y):
        dx, dy = rot_vec(x - self.ox, y - self.oy, -self.rot)
        return round(dx, 6), round(dy, 6)

    def inv_vec(self, dx, dy):
        return rot_vec(dx, dy, -self.rot)

    def angle(self, a):
        return (a + self.rot) % 360

    def __repr__(self):
        return f'Transform(origin=({self.ox}, {self.oy}), rot={self.rot})'


# ---------------------------------------------------------------------- polylines
def dist(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def length(pts):
    return sum(dist(a, b) for a, b in zip(pts, pts[1:]))


def dedupe(pts, tol=1e-6):
    out = []
    for p in pts:
        if not out or dist(out[-1], p) > tol:
            out.append((float(p[0]), float(p[1])))
    return out


def simplify(pts, tol=1e-7):
    """Drop repeated points and interior points of straight runs."""
    pts = dedupe(pts)
    out = []
    for p in pts:
        while len(out) >= 2:
            (ax, ay), (bx, by) = out[-2], out[-1]
            cross = (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)
            dot = (bx - ax) * (p[0] - bx) + (by - ay) * (p[1] - by)
            if abs(cross) <= tol and dot > 0:
                out.pop()
            else:
                break
        out.append(p)
    return out


def dogleg(a, b, first='ortho'):
    """Points a -> b with one 45 degree bend.  first='ortho': leave ``a`` along the axis with the
    longer travel, arrive diagonally; first='diag': leave diagonally."""
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    adx, ady = abs(dx), abs(dy)
    if adx < EPS or ady < EPS or abs(adx - ady) < EPS:
        return [a, b]
    d = min(adx, ady)
    sx, sy = math.copysign(1, dx), math.copysign(1, dy)
    if first == 'diag':
        mid = (ax + sx * d, ay + sy * d)
    else:
        mid = (bx - sx * d, by - sy * d)
    return [a, mid, b]


def octilinear(pts, first='ortho'):
    """Insert 45 degree bends so that every segment of the polyline is at 0/45/90 degrees."""
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        out += dogleg(a, b, first)[1:]
    return simplify(out)


def is_octilinear(pts, tol=1e-6):
    for a, b in zip(pts, pts[1:]):
        dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
        if not (dx < tol or dy < tol or abs(dx - dy) < tol):
            return False
    return True


def chamfer(pts, d):
    """Cut every corner: the vertex is replaced by two points ``d`` before and after it (a 90
    degree corner becomes two 45 degree bends)."""
    pts = simplify(pts)
    if len(pts) < 3:
        return pts
    out = [pts[0]]
    for a, v, b in zip(pts, pts[1:], pts[2:]):
        la, lb = dist(a, v), dist(v, b)
        k = min(d, la / 2, lb / 2)
        out.append((v[0] + (a[0] - v[0]) * k / la, v[1] + (a[1] - v[1]) * k / la))
        out.append((v[0] + (b[0] - v[0]) * k / lb, v[1] + (b[1] - v[1]) * k / lb))
    out.append(pts[-1])
    return dedupe(out)


def fillet(pts, r):
    """Round every corner with radius ``r``.  Returns a list of elements
    ('line', p0, p1) and ('arc', start, mid, end)."""
    pts = simplify(pts)
    if len(pts) < 3:
        return [('line', a, b) for a, b in zip(pts, pts[1:])]
    out, cur = [], pts[0]
    for a, v, b in zip(pts, pts[1:], pts[2:]):
        ua = ((a[0] - v[0]) / dist(a, v), (a[1] - v[1]) / dist(a, v))
        ub = ((b[0] - v[0]) / dist(v, b), (b[1] - v[1]) / dist(v, b))
        cosang = max(-1.0, min(1.0, ua[0] * ub[0] + ua[1] * ub[1]))
        ang = math.acos(cosang)                       # interior angle at the vertex
        if ang < 1e-6 or abs(ang - math.pi) < 1e-6:
            continue
        t = r / math.tan(ang / 2)                     # setback along both legs
        t = min(t, dist(a, v) / 2, dist(v, b) / 2)
        rr = t * math.tan(ang / 2)
        p0 = (v[0] + ua[0] * t, v[1] + ua[1] * t)
        p1 = (v[0] + ub[0] * t, v[1] + ub[1] * t)
        bis = (ua[0] + ub[0], ua[1] + ub[1])
        bl = math.hypot(*bis)
        cdist = rr / math.sin(ang / 2)
        c = (v[0] + bis[0] / bl * cdist, v[1] + bis[1] / bl * cdist)
        mid = (c[0] - bis[0] / bl * rr, c[1] - bis[1] / bl * rr)
        if dist(cur, p0) > 1e-6:
            out.append(('line', cur, p0))
        out.append(('arc', p0, mid, p1))
        cur = p1
    if dist(cur, pts[-1]) > 1e-6:
        out.append(('line', cur, pts[-1]))
    return out


def arc_length(start, mid, end):
    ax, ay = start
    bx, by = mid
    cx, cy = end
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return dist(start, end)
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    a0 = math.atan2(ay - uy, ax - ux)
    a1 = math.atan2(by - uy, bx - ux)
    a2 = math.atan2(cy - uy, cx - ux)

    def norm(x):
        while x < 0:
            x += 2 * math.pi
        while x >= 2 * math.pi:
            x -= 2 * math.pi
        return x
    ccw = norm(a2 - a0)
    if norm(a1 - a0) > ccw:
        ccw = 2 * math.pi - ccw
    return r * ccw


def offset_polyline(pts, d):
    """Parallel polyline at signed distance ``d`` with mitred joins.  Positive d = to the LEFT of
    the direction of travel as seen on the screen (y down)."""
    pts = simplify(pts)
    n = len(pts)
    if n < 2:
        raise ValueError('offset_polyline needs two points')
    norms = []
    for a, b in zip(pts, pts[1:]):
        L = dist(a, b)
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        norms.append((uy, -ux))                      # left of travel on screen (y down)
    out = [(pts[0][0] + norms[0][0] * d, pts[0][1] + norms[0][1] * d)]
    for i in range(1, n - 1):
        n0, n1 = norms[i - 1], norms[i]
        bx, by = n0[0] + n1[0], n0[1] + n1[1]
        bl2 = bx * bx + by * by
        if bl2 < 1e-12:
            raise ValueError('offset_polyline: 180 degree reversal')
        k = 2 * d / bl2                              # mitre: p + b * d / (1 + n0.n1)
        out.append((pts[i][0] + bx * k, pts[i][1] + by * k))
    out.append((pts[-1][0] + norms[-1][0] * d, pts[-1][1] + norms[-1][1] * d))
    return out


def walk(pts, pitch, start=0.0, end_margin=0.0):
    """Points every ``pitch`` along a polyline, from ``start`` to length - end_margin.
    Yields (x, y, ux, uy) with the unit direction of travel."""
    total = length(pts)
    s = start
    acc = 0.0
    seg = 0
    out = []
    while s <= total - end_margin + 1e-9 and seg < len(pts) - 1:
        a, b = pts[seg], pts[seg + 1]
        L = dist(a, b)
        if s > acc + L + 1e-9:
            acc += L
            seg += 1
            continue
        t = (s - acc) / L if L > 0 else 0.0
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, (b[0] - a[0]) / L, (b[1] - a[1]) / L))
        s += pitch
    return out


# ---------------------------------------------------------------------- polygons
def rect(x0, y0, x1, y1):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def area(poly):
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))


def point_in_poly(poly, x, y):
    n, c = len(poly), False
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def seg_point_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 < 1e-18 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def seg_seg_dist(a, b, c, d):
    """Distance between the segments a-b and c-d (0 if they cross)."""
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = side(c, d, a), side(c, d, b), side(a, b, c), side(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 * d2 != 0 and d3 * d4 != 0:
        return 0.0
    return min(seg_point_dist(a, c, d), seg_point_dist(b, c, d), seg_point_dist(c, a, b), seg_point_dist(d, a, b))


def seg_poly_crossings(a, b, poly):
    """Parameters t (0 < t < 1) at which the segment a-b crosses an edge of the closed polygon
    ``poly`` (list of points).  Collinear overlaps are ignored."""
    out = []
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = len(poly)
    for i in range(n):
        c, d = poly[i], poly[(i + 1) % n]
        ex, ey = d[0] - c[0], d[1] - c[1]
        den = dx * ey - dy * ex
        if abs(den) < 1e-15:
            continue
        t = ((c[0] - a[0]) * ey - (c[1] - a[1]) * ex) / den
        u = ((c[0] - a[0]) * dy - (c[1] - a[1]) * dx) / den
        if 0.0 < t < 1.0 and -1e-12 <= u <= 1.0 + 1e-12:
            out.append(t)
    return out


def poly_edge_dist(poly, x, y):
    return min(seg_point_dist((x, y), a, b) for a, b in zip(poly, poly[1:] + poly[:1]))


def clip_segment_outside_box(a, b, box):
    """Parts of segment a-b that lie OUTSIDE the axis-aligned box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if abs(p) < 1e-12:
            if q < 0:
                return [(a, b)]
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
    if t0 >= t1 - 1e-12:
        return [(a, b)]
    out = []
    pa = (a[0] + dx * t0, a[1] + dy * t0)
    pb = (a[0] + dx * t1, a[1] + dy * t1)
    if t0 > 1e-9:
        out.append((a, pa))
    if t1 < 1 - 1e-9:
        out.append((pb, b))
    return out


# ---------------------------------------------------------------------- numpy distance fields
def np_dist_segment(X, Y, x0, y0, x1, y1):
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    if L2 < 1e-18:
        return np.hypot(X - x0, Y - y0)
    t = np.clip(((X - x0) * dx + (Y - y0) * dy) / L2, 0.0, 1.0)
    return np.hypot(X - x0 - t * dx, Y - y0 - t * dy)


def np_dist_poly(X, Y, verts):
    """Distance from points to a simple polygon; 0 inside."""
    X = np.asarray(X, dtype=float)
    Y = np.asarray(Y, dtype=float)
    n = len(verts)
    d = np.full(X.shape, np.inf)
    inside = np.zeros(X.shape, dtype=bool)
    for i in range(n):
        x0, y0 = verts[i]
        x1, y1 = verts[(i + 1) % n]
        d = np.minimum(d, np_dist_segment(X, Y, x0, y0, x1, y1))
        if y0 != y1:
            cond = ((y0 > Y) != (y1 > Y)) & (X < (x1 - x0) * (Y - y0) / (y1 - y0) + x0)
            inside = inside ^ cond
    return np.where(inside, 0.0, d)


def np_inside_poly(X, Y, verts):
    X = np.asarray(X, dtype=float)
    Y = np.asarray(Y, dtype=float)
    n = len(verts)
    inside = np.zeros(X.shape, dtype=bool)
    for i in range(n):
        x0, y0 = verts[i]
        x1, y1 = verts[(i + 1) % n]
        if y0 != y1:
            inside = inside ^ (((y0 > Y) != (y1 > Y)) & (X < (x1 - x0) * (Y - y0) / (y1 - y0) + x0))
    return inside
