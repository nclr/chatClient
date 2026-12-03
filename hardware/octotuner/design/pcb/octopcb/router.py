"""Grid A* maze router for the non-critical nets of a block.

* Works in the LOCAL frame of its Block, so a block instantiated at another place / rotation is
  routed identically (results are cached per identical obstacle picture).
* Obstacle maps come from the real copper already on the board (shapes.Space): pads, tracks,
  vias, net-tied copper, holes, rule areas, board edge - with per-net-class clearance and the
  track-to-track rules of RF75 / USB90.  Zone fills are not obstacles (zones are poured afterwards).
* Multi-layer (default L1 + L4, optionally L3) with through vias; 45 degree output on the grid.
* Fine-pitch pads (QFN, WSON) are left by a straight stub along the pad axis first.
* A pad of a plane net (a net with a zone on L2 / L3 / L4) is connected with a via beside it.
* Net ordering with retries: nets that failed are routed first in the next pass; the best pass
  is written to the board.
* It never routes RF75 / RF50 / USB90 nets.

See README "Router" for what it cannot do.
"""
import hashlib
import heapq
import math
import time

import numpy as np
import pcbnew

from . import geom, rules, shapes
from .shapes import Item, Shape

VERSION = 'r8'                # r8: vias of other nets keep the RF75 / USB90 track distance (ruling B1); r7: necks, 'escape' stubs (L3)
TO_MM = pcbnew.ToMM
SQ2 = math.sqrt(2.0)
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
DCOST = [1.0, SQ2, 1.0, SQ2, 1.0, SQ2, 1.0, SQ2]
NEXT = {d: ((d - 1) % 8, d, (d + 1) % 8) for d in range(8)}
NEXT[8] = tuple(range(8))
_CACHE = {}


class Conn:
    """One routed connection: polylines per layer, vias, wire style."""
    __slots__ = ('net', 'style', 'width', 'paths', 'vias', 'length', 'shapes', 'stub')

    def __init__(self, net, style, width, stub=False):
        self.net, self.style, self.width, self.stub = net, style, width, stub
        self.paths = []                      # (layer index, [(x, y), ...])
        self.vias = []                       # (x, y, size, drill)
        self.length = 0.0
        self.shapes = []


class Router:
    def __init__(self, blk, region=None, layers=('F.Cu', 'B.Cu'), pitch=0.05, planes='auto', widths=None,
                 via=None, via_cost=1.5, plane_via_cost=0.4, layer_cost=None, bend_cost=0.12, stub=0.30,
                 neck_width=0.20, neck_max=3.0, fanout_max=4.0, max_expand=400000, passes=2, rip_limit=3,
                 rip_cost=4.0, cache=True, verbose=False):
        """blk      Block the router belongs to (its region is the default routing region)
        region      polygon in LOCAL coordinates: nothing is routed outside it
        layers      routing layers, first = preferred; e.g. ('F.Cu', 'B.Cu', 'In2.Cu')
        planes      'auto' (every net with a zone on In1.Cu / In2.Cu / B.Cu that covers the pad) or a
                    dict {local net name: layer}; pads of these nets get a via to the plane
        widths      {class name or LOCAL net name: track width}; default Default 0.20, Power 0.30
        via         {class name or LOCAL net name: (pad, drill)}; default Default 0.45/0.20,
                    Power 0.60/0.30
        via_cost    cost of a layer change, in mm of track
        plane_via_cost  cost of a new plane via, in mm of track (lower = every pad gets its own via)
        layer_cost  {layer: factor}, default 1.0 for outer layers, 3.0 for inner layers
        stub        length of the straight escape stub beyond the outer end of a fine-pitch pad
        neck_max    longest neck-down (pin-width connection of a Power net from a fine-pitch pad)
        fanout_max  longest track from a pad to its plane via
        max_expand  search limit of one connection (grid cells expanded)
        passes      routing passes; a later pass starts with the nets that failed, hardest first
        rip_limit   how often one net may be ripped up to let another net through (0 = no rip-up)
        rip_cost    cost factor of a grid step through the copper of a rippable net"""
        self.blk = blk
        self.board = blk.board
        self.region = [tuple(p) for p in (region or blk.region or [])]
        if not self.region:
            raise ValueError('Router needs a region polygon')
        self.layers = [shapes.LAYER_IDX[blk_layer(l)] for l in layers]
        self.pitch = pitch
        self.planes_arg = planes
        self.widths = {'Default': 0.20, 'Power': rules.POWER_MIN_W}
        self.widths.update(widths or {})
        self.vias = {'Default': rules.VIA, 'Power': rules.VIA_POWER}
        self.vias.update(via or {})
        self.via_cost = via_cost
        self.plane_via_cost = plane_via_cost
        self.layer_cost = {i: (1.0 if i in (0, 3) else 3.0) for i in range(4)}
        for k, v in (layer_cost or {}).items():
            self.layer_cost[shapes.LAYER_IDX[blk_layer(k)]] = v
        self.bend_cost = bend_cost
        self.stub = stub
        self.neck_width = neck_width
        self.neck_max = neck_max
        self.fanout_max = fanout_max
        self.max_expand = max_expand
        self.passes = passes
        self.rip_limit = rip_limit
        self.rip_cost = rip_cost
        self._conns = []
        self._rips = {}
        self.cache = cache
        self.verbose = verbose
        self.report = None
        self._stub_len = {}

    # ------------------------------------------------------------------ parameters per net
    def _local_name(self, bnet):
        return self._inv_net.get(bnet, bnet)

    def _width(self, bnet):
        ln = self._local_name(bnet)
        if ln in self.widths:
            return self.widths[ln]
        return self.widths.get(self.board.netclass(bnet), self.widths['Default'])

    def _via(self, bnet):
        ln = self._local_name(bnet)
        if ln in self.vias:
            return self.vias[ln]
        return self.vias.get(self.board.netclass(bnet), self.vias['Default'])

    # ------------------------------------------------------------------ scene
    def _scene(self, nets, exclude):
        blk, board = self.blk, self.board
        tf = blk.tf
        reg_b = tf.pts(self.region)
        bb = geom.bbox(reg_b)
        grow = 2.0
        box_b = (bb[0] - grow, bb[1] - grow, bb[2] + grow, bb[3] + grow)
        sh_b = shapes.board_shapes(board, box_b)
        self.shapes0 = [s.xform(tf.inv) for s in sh_b]
        lb = geom.bbox(self.region)
        self.space = shapes.Space(None, lb, self.pitch, region=self.region, shapes=self.shapes0)
        self.grid = self.space.grid
        # pads inside the region
        self.pads = {}                                  # board net -> [PadRef]
        self.fp_pads = {}                               # board ref -> [PadRef]
        for fp in board.b.GetFootprints():
            fb = fp.GetBoundingBox(False)
            if (pcbnew.ToMM(fb.GetRight()) < box_b[0] or pcbnew.ToMM(fb.GetLeft()) > box_b[2] or
                    pcbnew.ToMM(fb.GetBottom()) < box_b[1] or pcbnew.ToMM(fb.GetTop()) > box_b[3]):
                continue
            ref = fp.GetReference()
            for pad in fp.Pads():
                if str(pad.GetNumber()) == '' or not str(pad.GetNetname()):
                    continue
                pr = blk._padref(fp, pad, ref)
                self.fp_pads.setdefault(ref, []).append(pr)
                if geom.point_in_poly(self.region, pr.x, pr.y):
                    self.pads.setdefault(pr.net, []).append(pr)
        # inverse net map (board -> local) for parameters and the cache signature
        self._inv_net = {}
        for n in board.netlist.nets:                    # names the block map really changes first
            if blk.net(n) != n:
                self._inv_net.setdefault(blk.net(n), n)
        for n in board.netlist.nets:
            self._inv_net.setdefault(n, n)
        # plane nets: board net -> list of (layer idx, local polygon)
        self.planes = {}
        if self.planes_arg == 'auto':
            for z in board.b.Zones():
                if z.GetIsRuleArea() or not str(z.GetNetname()):
                    continue
                for name in ('In1.Cu', 'In2.Cu', 'B.Cu'):
                    if z.IsOnLayer(shapes.LAYER_ID[name]):
                        for poly in shapes._poly_pts(z.Outline()):
                            self.planes.setdefault(str(z.GetNetname()), []).append(
                                (shapes.LAYER_IDX[name], [tf.inv(x, y) for x, y in poly]))
        else:
            for ln, layer in (self.planes_arg or {}).items():
                self.planes.setdefault(blk.net(ln), []).append((shapes.LAYER_IDX[blk_layer(layer)], list(self.region)))
        # nets to route
        excl = {blk.net(n) for n in exclude}
        if nets is None:
            cand = sorted(self.pads)
        else:
            cand = [blk.net(n) for n in nets]
        todo, skipped = [], {}
        for bn in cand:
            if bn in excl:
                continue
            cls = board.netclass(bn)
            if cls in ('RF75', 'RF50', 'USB90'):
                skipped[bn] = f'class {cls}: route by waypoints'
                continue
            if bn not in self.pads:
                skipped[bn] = 'no pad inside the region'
                continue
            if len(self.pads[bn]) < 2 and bn not in self.planes:
                if nets is not None:
                    skipped[bn] = 'single pad inside the region'
                continue
            todo.append(bn)
        return todo, skipped

    # ------------------------------------------------------------------ clusters
    def _clusters(self, bnet):
        """Connected groups of the copper of one net: list of dicts
        {'shapes': [...], 'pads': [PadRef], 'plane': bool}."""
        sh = [s for s in self.space.by_net.get(bnet, []) if s.layer >= 0]
        pads = self.pads.get(bnet, [])
        n = len(sh)
        parent = list(range(n))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        def anchors(s):
            g = s.geom
            if g[0] == 'circle':
                return [(g[1], g[2])]
            if g[0] == 'capsule':
                return [(g[1], g[2]), (g[3], g[4])]
            xs = [p[0] for p in g[1]]
            ys = [p[1] for p in g[1]]
            return [(sum(xs) / len(xs), sum(ys) / len(ys))]
        key = {}
        for i, s in enumerate(sh):
            if s.kind in ('via',) or (s.kind == 'pad' and not s.smd):
                g = s.geom
                c = anchors(s)[0]
                k = (s.kind, round(c[0], 4), round(c[1], 4))
                if k in key:
                    union(key[k], i)
                else:
                    key[k] = i
        for i in range(n):
            a = sh[i]
            ab = a.bbox
            for j in range(i + 1, n):
                b = sh[j]
                if a.layer != b.layer:
                    continue
                bb_ = b.bbox
                if ab[2] < bb_[0] - 0.01 or bb_[2] < ab[0] - 0.01 or ab[3] < bb_[1] - 0.01 or bb_[3] < ab[1] - 0.01:
                    continue
                if find(i) == find(j):
                    continue
                touch = any(b.dist_pt(x, y) <= 1e-4 for x, y in anchors(a)) or \
                    any(a.dist_pt(x, y) <= 1e-4 for x, y in anchors(b))
                if touch:
                    union(i, j)
        groups = {}
        for i, s in enumerate(sh):
            groups.setdefault(find(i), []).append(s)
        out = []
        for g in groups.values():
            cl = {'shapes': g, 'pads': [], 'plane': False}
            for p in pads:
                if any(s.kind == 'pad' and s.dist_pt(p.x, p.y) <= 1e-4 for s in g):
                    cl['pads'].append(p)
            if bnet in self.planes:
                for s in g:
                    if s.kind == 'via' or (s.kind == 'pad' and not s.smd):
                        c = anchors(s)[0]
                        if any(geom.point_in_poly(poly, c[0], c[1]) for _, poly in self.planes[bnet]):
                            cl['plane'] = True
                            break
            out.append(cl)
        # only clusters that own a pad inside the region, or copper touching the region, matter
        out = [c for c in out if c['pads'] or any(self._in_region(s) for s in c['shapes'])]
        out.sort(key=lambda c: (min((p.ref, p.num) for p in c['pads']) if c['pads'] else ('~', ''),
                                min(s.bbox for s in c['shapes'])))
        return out

    def _in_region(self, s):
        bb = s.bbox
        return geom.point_in_poly(self.region, (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)

    # ------------------------------------------------------------------ terminals
    def _terminals(self, cluster, item):
        """Grid nodes (layer idx, i, j) where a new wire of ``item`` may start / end on a cluster."""
        g = self.grid
        hw = item.hw
        out = set()
        fine = [p for p in cluster['pads'] if p.fine]
        for s in cluster['shapes']:
            if s.layer not in self.layers:
                continue
            w = g.window(s.bbox, 0.0)
            if w is None:
                continue
            i0, i1, j0, j1 = w
            X, Y = self.space.X[j0:j1, i0:i1], self.space.Y[j0:j1, i0:i1]
            if s.kind == 'pad':
                c = _centre(s)
                if s.smd and any(abs(c[0] - p.x) < 1e-3 and abs(c[1] - p.y) < 1e-3 for p in fine):
                    continue                                   # fine-pitch pad: only through its stub
                dep = s.depth(X, Y)
                need = min(hw + 0.02, float(dep.max()) - 1e-6) if dep.size else hw
                mask = dep >= max(need, 1e-6)
            elif s.kind == 'via':
                mask = np.hypot(X - s.geom[1], Y - s.geom[2]) <= self.pitch * 0.5
            elif s.geom[0] == 'capsule':
                d_axis = geom.np_dist_segment(X, Y, s.geom[1], s.geom[2], s.geom[3], s.geom[4])
                if s.kind == 'neck' and s.geom[5] + 1e-9 < hw:      # (narrow Power tracks are 'neck' shapes too)
                    continue                                   # a wide wire never hangs on a neck
                d_axis = geom.np_dist_segment(X, Y, s.geom[1], s.geom[2], s.geom[3], s.geom[4])
                mask = d_axis <= max(self.pitch * 0.5, s.geom[5] - hw) + 1e-9
            else:
                dep = s.depth(X, Y)
                mask = dep >= hw
            for p in fine:                                     # nothing attaches inside the pad row
                if s.layer == 0:
                    keep = self._stub_len.get((p.ref, p.num), p.length / 2 + self.stub)
                    mask &= np.hypot(X - p.x, Y - p.y) >= keep - 1e-6
            js, is_ = np.nonzero(mask)
            for jj, ii in zip(js.tolist(), is_.tolist()):
                out.add((s.layer, i0 + ii, j0 + jj))
        return out

    # ------------------------------------------------------------------ A*
    def _astar(self, item, via_item, sources, goals, via_goal=None, max_len=None, allow_layers=None,
               max_expand=None, soft=None, soft_via=None, forbid=None):
        """sources / goals: sets of (layer, i, j).  via_goal: bool array [ny, nx] of nodes where a
        plane via may be dropped (terminal action).  soft: {layer: bytes}, soft_via: bytes - cells
        that are passable at ``rip_cost`` (copper of nets that may be ripped up).  forbid: {layer: bool array}
        of cells this net's own wire must not enter (the pad rows of its own fine-pitch pads).
        Returns (nodes, end) with nodes a list of (layer, i, j) and end 'goal' or 'via', or
        (None, reason).

        The search state is the grid cell (layer, i, j); the direction of arrival of the best
        path to a cell is remembered with it, and a wire may turn by at most 45 degrees per grid
        step, so the output has no acute corners."""
        g = self.grid
        nx, ny = g.nx, g.ny
        N = nx * ny
        layers = allow_layers or self.layers
        blk = {}
        for l in layers:
            m = self.space.blocked(item, l)
            if forbid is not None and l in forbid:
                m = m | forbid[l]                           # own pad rows (see _own_pad_rows)
            blk[l] = m.tobytes()
        multi = len(layers) > 1
        vblk = self.space.via_blocked(via_item).tobytes() if (multi or via_goal is not None) else None
        vg = None
        if via_goal is not None:
            vg = (via_goal & ~np.frombuffer(vblk, dtype=np.bool_).reshape(ny, nx)).tobytes()
        goal = {l: bytearray(N) for l in layers}
        gi0 = gj0 = 10 ** 9
        gi1 = gj1 = -10 ** 9
        ng = 0
        for (l, i, j) in goals:
            if l in goal and 0 <= i < nx and 0 <= j < ny and not blk[l][j * nx + i]:
                goal[l][j * nx + i] = 1
                ng += 1
                gi0, gi1, gj0, gj1 = min(gi0, i), max(gi1, i), min(gj0, j), max(gj1, j)
        if ng == 0 and vg is None:
            return None, 'no reachable target terminal'
        if vg is None and not self._probe(goal, blk, vblk, layers, nx, ny, sources):
            return None, 'target is boxed in (no free way out of its pad / stub end)'
        use_h = vg is None
        pitch = self.pitch
        bend = self.bend_cost / pitch
        viac = self.via_cost / pitch
        pvc = self.plane_via_cost / pitch
        lcost = self.layer_cost
        maxg = (max_len / pitch) if max_len else None
        softc = self.rip_cost
        limit = max_expand or self.max_expand

        def h(i, j):
            if not use_h:
                return 0.0
            dx = gi0 - i if i < gi0 else (i - gi1 if i > gi1 else 0)
            dy = gj0 - j if j < gj0 else (j - gj1 if j > gj1 else 0)
            return (dx + dy - 0.5858 * (dx if dx < dy else dy)) * 1.2
        heap = []
        best = {}
        dirof = {}
        parent = {}
        nsrc = 0
        for (l, i, j) in sorted(sources):
            if l not in blk or not (0 <= i < nx and 0 <= j < ny) or blk[l][j * nx + i]:
                continue
            sid = l * N + j * nx + i
            best[sid] = 0.0
            dirof[sid] = 8
            heapq.heappush(heap, (h(i, j), 0.0, sid))
            nsrc += 1
        if nsrc == 0:
            return None, 'no free source terminal (pad or stub end is boxed in)'
        expanded = 0
        end_sid, end_kind = None, None
        VIRT = -1
        while heap:
            f, gc, sid = heapq.heappop(heap)
            if sid == VIRT:
                end_sid, end_kind = parent[VIRT], 'via'
                break
            if best[sid] < gc - 1e-9:
                continue
            l, idx = divmod(sid, N)
            if goal[l][idx] and gc > 0:
                end_sid, end_kind = sid, 'goal'
                break
            expanded += 1
            if expanded > limit:
                return None, f'search limit ({limit} cells)'
            d = dirof[sid]
            j, i = divmod(idx, nx)
            if vg is not None and vg[idx] and l == layers[0]:
                c2 = gc + pvc + (softc * 8 if (soft_via is not None and soft_via[idx]) else 0.0)
                if best.get(VIRT, 1e18) > c2:
                    best[VIRT] = c2
                    parent[VIRT] = sid
                    heapq.heappush(heap, (c2, c2, VIRT))
            b = blk[l]
            sf = soft[l] if soft is not None else None
            lc = lcost[l]
            for nd in NEXT[d]:
                dx, dy = DIRS[nd]
                i2, j2 = i + dx, j + dy
                if i2 < 0 or j2 < 0 or i2 >= nx or j2 >= ny:
                    continue
                idx2 = j2 * nx + i2
                if b[idx2]:
                    continue
                c2 = gc + DCOST[nd] * lc + (bend if (d != 8 and nd != d) else 0.0)
                if sf is not None and sf[idx2]:
                    c2 += softc
                if maxg is not None and c2 > maxg:
                    continue
                sid2 = l * N + idx2
                if best.get(sid2, 1e18) > c2 + 1e-9:
                    best[sid2] = c2
                    dirof[sid2] = nd
                    parent[sid2] = sid
                    heapq.heappush(heap, (c2 + h(i2, j2), c2, sid2))
            if multi and not vblk[idx] and gc > 0:
                for l2 in layers:
                    if l2 == l or blk[l2][idx]:
                        continue
                    c2 = gc + viac + (softc * 8 if (soft_via is not None and soft_via[idx]) else 0.0)
                    if maxg is not None and c2 > maxg:
                        continue
                    sid2 = l2 * N + idx
                    if best.get(sid2, 1e18) > c2 + 1e-9:
                        best[sid2] = c2
                        dirof[sid2] = 8
                        parent[sid2] = sid
                        heapq.heappush(heap, (c2 + h(i, j), c2, sid2))
        if end_sid is None:
            return None, 'no path' + (f' within {max_len} mm' if max_len else '')
        nodes = []
        sid = end_sid
        while True:
            l, idx = divmod(sid, N)
            j, i = divmod(idx, nx)
            nodes.append((l, i, j))
            if sid not in parent:
                break
            sid = parent[sid]
        nodes.reverse()
        return nodes, end_kind

    def _probe(self, goal, blk, vblk, layers, nx, ny, sources, budget=6000):
        """Cheap flood from the goal nodes: False if the goals sit in a closed pocket that holds
        no source (then the full search would flood the whole board for nothing)."""
        N = nx * ny
        src = set()
        for (l, i, j) in sources:
            if l in blk and 0 <= i < nx and 0 <= j < ny:
                src.add(l * N + j * nx + i)
        seen = set()
        stack = []
        for l in layers:
            gl = goal[l]
            start = gl.find(1)
            while start >= 0:
                stack.append(l * N + start)
                start = gl.find(1, start + 1)
        seen.update(stack)
        multi = len(layers) > 1
        while stack:
            if len(seen) > budget:
                return True
            c = stack.pop()
            if c in src:
                return True
            l, idx = divmod(c, N)
            j, i = divmod(idx, nx)
            b = blk[l]
            for dx, dy in DIRS:
                i2, j2 = i + dx, j + dy
                if 0 <= i2 < nx and 0 <= j2 < ny:
                    idx2 = j2 * nx + i2
                    c2 = l * N + idx2
                    if not b[idx2] and c2 not in seen:
                        seen.add(c2)
                        stack.append(c2)
            if multi and vblk is not None and not vblk[idx]:
                for l2 in layers:
                    c2 = l2 * N + idx
                    if l2 != l and not blk[l2][idx] and c2 not in seen:
                        seen.add(c2)
                        stack.append(c2)
        return False

    # ------------------------------------------------------------------ commit / undo (virtual)
    def _commit(self, bnet, style, width, nodes, end_kind, via_size):
        g = self.grid
        cls = self.board.netclass(bnet)
        conn = Conn(bnet, style, width)
        run = []
        cur_l = None
        for (l, i, j) in nodes:
            p = g.xy(i, j)
            if cur_l is None:
                cur_l = l
            if l != cur_l:
                if len(run) > 1:
                    conn.paths.append((cur_l, geom.simplify(run)))
                conn.vias.append((p[0], p[1], via_size[0], via_size[1]))
                run = [p]
                cur_l = l
            else:
                run.append(p)
        if len(run) > 1:
            conn.paths.append((cur_l, geom.simplify(run)))
        if end_kind == 'via':
            p = g.xy(nodes[-1][1], nodes[-1][2])
            conn.vias.append((p[0], p[1], via_size[0], via_size[1]))
        for l, pts in conn.paths:
            conn.length += geom.length(pts)
            conn.shapes += shapes.seg_shapes(bnet, cls, l, pts, width, kind=style)
        for (x, y, size, drill) in conn.vias:
            conn.shapes += shapes.via_shapes(bnet, cls, x, y, size, drill)
        for s in conn.shapes:
            self.space.add(s)
        return conn

    def _undo(self, conns):
        for c in conns:
            for s in c.shapes:
                self.space.remove(s)

    # ------------------------------------------------------------------ stubs
    def _stub(self, p, bnet, conns, notes):
        """Escape stub of a fine-pitch pad: straight out along the pad axis (or straight in to an
        exposed pad of the same net).  Returns True if the pad got one."""
        cls = self.board.netclass(bnet)
        short = round(min(p.w, p.h), 4)
        w = min(self._width(bnet), short)
        neck_only = cls == 'Power' and w < rules.POWER_MIN_W - 1e-9
        if neck_only:
            w = min(self.neck_width, short)
        g = self.grid
        # tie to an exposed pad of the same net, straight inwards
        for q in self.fp_pads.get(p.ref, []):
            if q.net == bnet and q.side == 'C' and q is not p:
                gap = abs((q.x - p.x) * p.ux + (q.y - p.y) * p.uy) - p.length / 2 - \
                    (q.w if abs(p.ux) > 0.5 else q.h) / 2
                if 0 < gap < 1.0:
                    tip = p.out(-(p.length / 2 + gap + 0.25))
                    it = Item('track', bnet, cls, w / 2)
                    pts = [p.xy, tip]
                    if self.space.clear(it, 0, pts):
                        conn = Conn(bnet, 'track', w, stub=True)
                        conn.paths.append((0, pts))
                        conn.length = geom.length(pts)
                        conn.shapes = shapes.seg_shapes(bnet, cls, 0, pts, w, kind='track')
                        for s in conn.shapes:
                            self.space.add(s)
                        conns.append(conn)
                        return True
        # outward stub; its end is snapped to the grid.  If the full stub does not fit, shorter
        # ones are tried (a neighbour's waypoint track may fan out right after the pad row).
        # A stub that lies entirely inside its IC's escape zone (courtyard + 1.0 mm, ruling B1) may also be an
        # 'escape': it keeps only
        # the class clearance to RF75 / USB90 tracks, because the rule file waives the track-to-track
        # rules there (ruling L3).  Its copper is an ordinary track / neck all the same.
        kind = 'neck' if neck_only else 'track'
        for extra in (self.stub, self.stub - 0.1, self.stub - 0.2):
            if extra < 0.05:
                continue
            d = p.length / 2 + extra
            tip = p.out(d)
            i, j = g.node(*tip)
            gx, gy = g.xy(i, j)
            if abs(p.ux) > 0.5:
                tip = (gx if (gx - p.x) * p.ux >= d - 1e-9 else g.xy(i + int(round(p.ux)), j)[0], p.y)
            else:
                tip = (p.x, gy if (gy - p.y) * p.uy >= d - 1e-9 else g.xy(i, j + int(round(p.uy)))[1])
            pts = [p.xy, tip]
            for style in (kind, 'escape'):
                if style == 'escape' and not self._in_courtyard(p, pts, w):
                    continue
                it = Item(style, bnet, cls, w / 2)
                if self.space.clear(it, 0, pts):
                    if not g.on_grid(*tip):
                        notes.append(f'{p.ref}.{p.num}: pad is off the {self.pitch} mm grid, stub end not on a node')
                    conn = Conn(bnet, kind, w, stub=True)
                    conn.paths.append((0, pts))
                    conn.length = geom.length(pts)
                    conn.shapes = shapes.seg_shapes(bnet, cls, 0, pts, w, kind=kind)
                    for s in conn.shapes:
                        self.space.add(s)
                    conns.append(conn)
                    self._stub_len[(p.ref, p.num)] = geom.dist(p.xy, tip)
                    return True
        notes.append(f'{p.ref}.{p.num} [{bnet}]: escape stub blocked')
        return False

    def _in_courtyard(self, p, pts, w):
        """True if the stub ``pts`` (LOCAL), ``w`` wide, lies entirely inside the pin-escape
        zone (courtyard + 1.0 mm, ruling B1) of the pad's own IC (pcb.Board.escape_courtyards), with the margin the rule
        file's enclosedByArea() test needs."""
        ps = self.board.escape_courtyards(w / 2 + rules.ESCAPE_MARGIN).get(self.blk.ref(p.ref))
        if ps is None:
            return False
        bp = [self.blk.to_board(q) for q in pts]
        for i in range(ps.OutlineCount()):
            o = ps.Outline(i)
            poly = [(TO_MM(o.CPoint(j).x), TO_MM(o.CPoint(j).y)) for j in range(o.PointCount())]
            if all(geom.point_in_poly(poly, x, y) for x, y in bp) and \
                    not any(geom.seg_poly_crossings(a, b, poly) for a, b in zip(bp, bp[1:])):
                return True
        return False

    # ------------------------------------------------------------------ one net
    def _route_net(self, bnet, rep):
        """Connect everything of one net; returns the list of nets that were ripped up for it."""
        conns = self._conns
        ripped = []
        cls = self.board.netclass(bnet)
        width = self._width(bnet)
        via_size = self._via(bnet)
        via_item = Item('via', bnet, cls, via_size[0] / 2, via_size[1])
        plane = bnet in self.planes
        plane_goal = None
        if plane:
            # where a plane via of this net may be dropped: inside a zone outline of the net and
            # inside the region.  A net whose plane is somewhere else on the board (+3V3 in the
            # power zone, where layer 3 is VMID) is an ordinary net HERE: its pads are joined by
            # tracks.
            plane_goal = np.zeros((self.grid.ny, self.grid.nx), dtype=bool)
            for _, poly in self.planes[bnet]:
                plane_goal |= geom.np_inside_poly(self.space.X, self.space.Y, poly)
            plane_goal &= ~self.space.region_mask(via_size[0] / 2)
            if not plane_goal.any():
                plane, plane_goal = False, None
                rep['notes'].append('no plane of this net under the region: routed as an ordinary net')
        forbid = self._own_pad_rows(bnet)
        failed_src = set()
        guard = 0
        while True:
            guard += 1
            if guard > 400:
                rep['notes'].append('iteration guard hit')
                break
            cl = self._clusters(bnet)
            if plane:
                open_ = [c for c in cl if not c['plane'] and c['pads']]
            else:
                open_ = cl if len(cl) > 1 else []
            open_ = [c for c in open_ if _cid(c) not in failed_src]
            if not open_:
                break
            # most constrained first: clusters that hang on a neck / fine pad, then small ones
            def rank(c):
                neck = any(s.kind == 'neck' for s in c['shapes'])
                fine = any(p.fine for p in c['pads'])
                return (0 if neck else 1, 0 if fine else 1, len(c['shapes']), _cid(c))
            src = min(open_, key=rank)
            others = [c for c in cl if c is not src]
            neck_src = any(s.kind == 'neck' for s in src['shapes']) and all(p.fine for p in src['pads']) \
                and not any(s.kind in ('track', 'via') for s in src['shapes'])
            if neck_src:
                style, w, max_len = 'neck', self.neck_width, self.neck_max
            else:
                style, w, max_len = 'track', width, None
            item = Item(style, bnet, cls, w / 2)
            sources = self._terminals(src, item)
            goals = set()
            for c in others:
                if plane and not c['plane']:
                    continue
                goals |= self._terminals(c, item)
            via_goal = plane_goal if plane else None
            t0 = time.time()
            free_len = max_len                              # length limit of an ordinary connection
            if plane and max_len is None:
                max_len = self.fanout_max
            layers_ok = [0] if (plane or style == 'neck') else None
            nodes, end = None, 'no reachable target terminal'
            if plane or not goals or not sources:
                nodes, end = self._astar(item, via_item, sources, goals, via_goal=via_goal, max_len=max_len,
                                         allow_layers=layers_ok, forbid=forbid)
                if nodes is None and plane and sources:
                    # no plane via and no plane-connected copper within fanout_max: join any other
                    # copper of the net by an ordinary track; that group goes for the plane later
                    goals2 = set()
                    for c in others:
                        goals2 |= self._terminals(c, item)
                    if goals2:
                        n2, e2 = self._astar(item, via_item, sources, goals2, max_len=free_len,
                                             allow_layers=[0] if style == 'neck' else None, forbid=forbid)
                        if n2 is not None:
                            nodes, end = n2, e2
            else:
                # aim at the nearest part of the rest of the net first (a tight target box keeps
                # the A* heuristic sharp), widen if that part cannot be reached
                g = self.grid
                sx = sum(i for _, i, _ in sources) / len(sources)
                sy = sum(j for _, _, j in sources) / len(sources)
                dist = sorted(((i - sx) ** 2 + (j - sy) ** 2, (l, i, j)) for (l, i, j) in goals)
                dmin = math.sqrt(dist[0][0]) * g.pitch
                tried = 0
                for window, limit in ((1.0, self.max_expand // 4), (6.0, self.max_expand // 2), (1e9, self.max_expand)):
                    lim2 = ((dmin + window) / g.pitch) ** 2
                    sub = {n for d2, n in dist if d2 <= lim2}
                    if len(sub) == tried:
                        continue
                    tried = len(sub)
                    nodes, end = self._astar(item, via_item, sources, sub, max_len=max_len,
                                             allow_layers=layers_ok, max_expand=limit, forbid=forbid)
                    if nodes is not None or end.startswith('no free source') or end.startswith('no path'):
                        break
            if nodes is None and self.rip_limit > 0 and not end.startswith('no reachable target'):
                r = self._rip_search(bnet, item, via_item, sources, goals, via_goal, max_len, layers_ok, forbid)
                if r is not None:
                    nodes, end, victims = r
                    ripped += [v for v in victims if v not in ripped]
            rep['time'] += time.time() - t0
            if nodes is None:
                # a neck that found nothing in reach: fall back to a plane via / report
                failed_src.add(_cid(src))
                who = ', '.join(f'{p.ref}.{p.num}' for p in src['pads'][:4]) or 'copper'
                rep['failed'].append(f'{who}: {end}')
                continue
            conn = self._commit(bnet, style, w, nodes, end, via_size)
            conns.append(conn)
            rep['length'] += conn.length
            rep['vias'] += len(conn.vias)
            rep['connections'] += 1
            if style == 'neck':
                rep['neck_length'] = max(rep['neck_length'], conn.length)
        rep['status'] = 'routed' if not rep['failed'] else ('partial' if rep['connections'] else 'failed')
        return ripped

    def _own_pad_rows(self, bnet):
        """{0: bool array}: cells a wire of ``bnet`` must not enter on L1 - the inside of the pad row
        of its own fine-pitch pads (everything nearer to the pad centre than the end of its escape
        stub).  Without it a cornered search walks back along its own stub, through the pad, and
        leaves between the lands under the package, or leaves the stub end backwards at 135
        degrees (both seen in the whole-cell stress test).  A last-resort fallback that lifted
        the rule when nothing else worked was tried in the review and dropped: on the stress
        test it routed fewer nets (31 instead of 36 of 51) and took 45 % longer."""
        m = None
        g = self.grid
        for p in self.pads.get(bnet, []):
            if not (p.fine and p.layer == 'F.Cu'):
                continue
            keep = self._stub_len.get((p.ref, p.num), p.length / 2 + self.stub)
            w = g.window((p.x, p.y, p.x, p.y), keep)
            if w is None:
                continue
            if m is None:
                m = np.zeros((g.ny, g.nx), dtype=bool)
            i0, i1, j0, j1 = w
            m[j0:j1, i0:i1] |= np.hypot(self.space.X[j0:j1, i0:i1] - p.x, self.space.Y[j0:j1, i0:i1] - p.y) < keep - 1e-6
        return {0: m} if m is not None else None

    def _rip_search(self, bnet, item, via_item, sources, goals, via_goal, max_len, layers_ok, forbid=None):
        """A connection of ``bnet`` found no way: search again with the routed copper of the
        other nets (this router's own work only, never their escape stubs, never copper that was
        on the board before) passable at a price, rip up the nets the best path crosses and
        return (nodes, end, [ripped nets]); None if there is no way even then."""
        others = [c for c in self._conns if c.net != bnet and not c.stub and
                  self._rips.get(c.net, 0) < self.rip_limit]
        if not others:
            return None
        layers = layers_ok or self.layers
        with_all = {l: self.space.blocked(item, l) for l in layers}
        v_with = self.space.via_blocked(via_item)
        for c in others:
            for sh in c.shapes:
                self.space.remove(sh)
        soft = {l: (with_all[l] & ~self.space.blocked(item, l)).tobytes() for l in layers}
        soft_via = (v_with & ~self.space.via_blocked(via_item)).tobytes()
        nodes, end = self._astar(item, via_item, sources, goals, via_goal=via_goal, max_len=max_len,
                                 allow_layers=layers_ok, soft=soft, soft_via=soft_via, forbid=forbid)
        by_net = {}
        for c in others:
            by_net.setdefault(c.net, []).append(c)
        if nodes is None:
            for c in others:
                for sh in c.shapes:
                    self.space.add(sh)
            return None
        via_nodes = [(i, j) for (l0, i0, j0), (l, i, j) in zip(nodes, nodes[1:]) if l != l0]
        if end == 'via':
            via_nodes.append((nodes[-1][1], nodes[-1][2]))
        victims = []
        for net2 in sorted(by_net):
            for c in by_net[net2]:
                for sh in c.shapes:
                    self.space.add(sh)
            hit = False
            maps = {l: self.space.blocked(item, l) for l in layers}
            for (l, i, j) in nodes:
                if maps[l][j, i]:
                    hit = True
                    break
            if not hit and via_nodes:
                vm = self.space.via_blocked(via_item)
                hit = any(vm[j, i] for i, j in via_nodes)
            if hit:
                for c in by_net[net2]:
                    for sh in c.shapes:
                        self.space.remove(sh)
                victims.append(net2)
        for v in victims:
            self._rips[v] = self._rips.get(v, 0) + 1
        self._conns[:] = [c for c in self._conns if c.net not in victims or c.stub]
        return nodes, end, victims

    # ------------------------------------------------------------------ public
    def route(self, nets=None, exclude=(), priority=()):
        """Route ``nets`` (LOCAL names; None = every Default / Power net that has pads inside
        the region and is not complete), except ``exclude``.  ``priority``: nets routed first, in
        that order.  Returns the report dict (also appended to Block.reports):
        {'nets': {board net: {status, length, vias, connections, failed: [...], notes}}, ...}"""
        t_start = time.time()
        todo, skipped = self._scene(nets, exclude)
        prio = [self.blk.net(n) for n in priority]
        sig = self._signature(todo, prio) if self.cache else None
        disk = _disk_cache(sig)
        if sig is not None and sig not in _CACHE and disk is not None and disk.exists():
            import pickle
            _CACHE[sig] = pickle.loads(disk.read_bytes())
        if sig is not None and sig in _CACHE:
            result = _CACHE[sig]
            cached = True
        else:
            result = self._solve(todo, prio)
            cached = False
            if sig is not None:
                _CACHE[sig] = result
                if disk is not None:
                    import pickle
                    disk.write_bytes(pickle.dumps(result, protocol=4))
        best_conns, best_rep = result
        self._emit(best_conns)
        nets_rep = {}
        for ln, r in best_rep.items():
            nets_rep[self.blk.net(ln)] = dict(r)
        rep = {'kind': 'router', 'block': self.blk.name, 'nets': nets_rep, 'skipped': skipped,
               'routed': sum(1 for r in nets_rep.values() if r['status'] == 'routed'),
               'failed': sum(1 for r in nets_rep.values() if r['status'] != 'routed'),
               'length': round(sum(r['length'] for r in nets_rep.values()), 3),
               'vias': sum(r['vias'] for r in nets_rep.values()),
               'seconds': round(time.time() - t_start, 2), 'cached': cached,
               'grid': self.pitch, 'layers': [rules.CU[l] for l in self.layers]}
        self.report = rep
        self.blk.reports.append(rep)
        return rep

    def _solve(self, todo, prio):
        """Returns (connections with LOCAL net names, {local net: report})."""
        def est(bn):
            ps = self.pads.get(bn, [])
            if len(ps) < 2:
                return 0.0
            xs = [p.x for p in ps]
            ys = [p.y for p in ps]
            return (max(xs) - min(xs)) + (max(ys) - min(ys))

        def new_rep(bn):
            return {'status': 'failed', 'length': 0.0, 'vias': 0, 'connections': 0, 'failed': [],
                    'notes': [], 'neck_length': 0.0, 'time': 0.0, 'class': self.board.netclass(bn), 'ripped': 0}
        order = [n for n in prio if n in todo] + sorted(
            (n for n in todo if n not in prio),
            key=lambda n: (0 if (self.board.netclass(n) == 'Power' and any(p.fine for p in self.pads[n])) else
                           1 if n in self.planes else 2 if any(p.fine for p in self.pads[n]) else 3, est(n), n))
        best = None
        for pas in range(max(1, self.passes)):
            self._conns = conns = []
            self._rips = {}
            reps, notes = {}, []
            self._stub_len = {}
            # 1. escape stubs of every fine-pitch pad of every net to route
            stub_fail = {}
            for bn in sorted(todo):
                for p in sorted(self.pads[bn], key=lambda p: (p.ref, int(p.num) if p.num.isdigit() else 0)):
                    if p.fine and p.layer == 'F.Cu' and not self._has_copper(p, bn):
                        if not self._stub(p, bn, conns, notes):
                            stub_fail.setdefault(bn, []).append(f'{p.ref}.{p.num}: escape stub blocked')
            # 2. nets in order; a net that was ripped up for another one is routed again right
            #    after it
            queue = list(order)
            times = {}
            guard = 0
            while queue:
                guard += 1
                if guard > 8 * len(order) + 50:
                    notes.append('rip-up guard hit')
                    break
                bn = queue.pop(0)
                rep = new_rep(bn)
                rep['failed'] += stub_fail.get(bn, [])
                victims = self._route_net(bn, rep)
                times[bn] = times.get(bn, 0.0) + rep['time']
                rep['time'] = times[bn]
                reps[bn] = rep
                for v in victims:
                    if v in queue:
                        queue.remove(v)
                for v in reversed(victims):
                    queue.insert(0, v)
            for bn in order:
                reps.setdefault(bn, new_rep(bn))
                reps[bn]['ripped'] = self._rips.get(bn, 0)
            nfail = sum(len(r['failed']) for r in reps.values())
            total = sum(c.length for c in conns)
            score = (nfail, total)
            if self.verbose:
                print(f'  router pass {pas + 1}: {nfail} failed connection(s), {total:.1f} mm, '
                      f'{sum(len(c.vias) for c in conns)} via(s), {sum(self._rips.values())} rip-up(s)')
            keep = (list(conns), reps, notes)
            if best is None or score < best[0]:
                best = (score, keep, order[:])
            self._undo(conns)
            if nfail == 0:
                break
            failed = sorted((n for n in order if reps[n]['failed']), key=lambda n: (-len(reps[n]['failed']), n))
            order = failed + [n for n in order if n not in failed]
        (score, (conns, reps, notes), _) = best
        # final lengths per net include stubs
        per_net = {}
        for c in conns:
            per_net.setdefault(c.net, [0.0, 0])
            per_net[c.net][0] += c.length
            per_net[c.net][1] += len(c.vias)
        out_rep = {}
        for bn, r in reps.items():
            r = dict(r)
            r['length'] = round(per_net.get(bn, [0.0, 0])[0], 3)
            r['vias'] = per_net.get(bn, [0.0, 0])[1]
            r['neck_length'] = round(r['neck_length'], 3)
            r['time'] = round(r['time'], 2)
            out_rep[self._local_name(bn)] = r
        local_conns = []
        for c in conns:
            lc = Conn(self._local_name(c.net), c.style, c.width, c.stub)
            lc.paths, lc.vias, lc.length = c.paths, c.vias, c.length
            local_conns.append(lc)
        if notes:
            for n in notes:
                self.board.log.append(f'{self.blk.name} router: {n}')
        return local_conns, out_rep

    def _has_copper(self, p, bnet):
        """True if something other than the pad itself already sits on the pad centre (a waypoint
        track, an earlier stub)."""
        for s in self.space.by_net.get(bnet, []):
            if s.kind in ('track', 'neck') and s.layer == 0 and s.dist_pt(p.x, p.y) <= 1e-4:
                return True
        return False

    def _emit(self, conns):
        blk = self.blk
        for c in conns:
            bnet = blk.net(c.net)
            ni = self.board.net(bnet)
            for l, pts in c.paths:
                layer = rules.CU[l]
                if c.style == 'neck':
                    blk._necks(ni, pts, c.width, layer)
                else:
                    for a, b in zip(pts, pts[1:]):
                        blk._seg(ni, a, b, c.width, layer)
            for (x, y, size, drill) in c.vias:
                blk._via(ni, x, y, size, drill)

    def _signature(self, todo, prio):
        h = hashlib.sha256()
        h.update(repr((VERSION, self.pitch, self.layers, sorted(self.widths.items()), sorted(self.vias.items()),
                       self.via_cost, self.plane_via_cost, sorted(self.layer_cost.items()), self.bend_cost,
                       self.stub, self.neck_width, self.neck_max, self.max_expand, self.passes, self.rip_limit, self.rip_cost,
                       [(round(x, 4), round(y, 4)) for x, y in self.region])).encode())
        inv = self._local_name
        h.update(repr(sorted(inv(n) for n in todo)).encode())
        h.update(repr([inv(n) for n in prio]).encode())
        rows = []
        for s in self.shapes0:
            g = s.geom
            if g[0] == 'poly':
                gg = ('poly', tuple((round(x, 4), round(y, 4)) for x, y in g[1]))
            else:
                gg = (g[0],) + tuple(round(v, 4) for v in g[1:])
            rows.append((s.kind, s.layer, inv(s.net) if s.net else '', s.cls, s.smd, s.no_tracks, s.no_vias, s.pth, gg))
        rows.sort(key=repr)
        h.update(repr(rows).encode())
        pl = sorted((inv(n), [(l, tuple((round(x, 3), round(y, 3)) for x, y in poly)) for l, poly in v])
                    for n, v in self.planes.items())
        h.update(repr(pl).encode())
        return h.hexdigest()


def _disk_cache(sig):
    """Optional on-disk solution cache (an iteration aid of the integrator): with the environment
    variable OCTOPCB_ROUTER_CACHE=<directory> a solution is stored under its obstacle-picture
    signature and re-used by a later process.  The signature covers everything the solver sees, so
    a hit returns exactly what a fresh solve would; deliverable builds run without the variable."""
    import os
    from pathlib import Path
    d = os.environ.get('OCTOPCB_ROUTER_CACHE')
    if not d or sig is None:
        return None
    Path(d).mkdir(parents=True, exist_ok=True)
    return Path(d) / f'{sig}.pkl'


def blk_layer(layer):
    return {'L1': 'F.Cu', 'L2': 'In1.Cu', 'L3': 'In2.Cu', 'L4': 'B.Cu'}.get(layer, layer)


def _centre(s):
    g = s.geom
    if g[0] == 'circle':
        return (g[1], g[2])
    if g[0] == 'capsule':
        return ((g[1] + g[3]) / 2, (g[2] + g[4]) / 2)
    xs = [p[0] for p in g[1]]
    ys = [p[1] for p in g[1]]
    return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)


def _cid(c):
    """Stable identity of a cluster within one net (its first shape's bbox)."""
    return min((round(s.bbox[0], 4), round(s.bbox[1], 4), round(s.bbox[2], 4), round(s.bbox[3], 4), s.layer)
               for s in c['shapes'])
