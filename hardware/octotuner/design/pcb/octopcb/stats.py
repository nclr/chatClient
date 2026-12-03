"""Board statistics: track length per net class, vias, controlled-impedance widths found on the
board versus the allowed geometry (ARCHITECTURE M2), nets that change layer, the length of
Power neck-downs per pad (ARCHITECTURE L2), and the checks of the rulings V1 - V4 and V11
(octopcb/vchecks.py: parts at the long edges, USB pairs at the L2 plane edge, vias at SMD lands,
the return path of the hub-to-hub twists, silkscreen strokes).  Every entry of 'problems' fails
the build."""
import math
from collections import defaultdict

import pcbnew

from . import geom, rules, shapes, vchecks

TO_MM = pcbnew.ToMM
CU_NAME = {pcbnew.F_Cu: 'F.Cu', pcbnew.In1_Cu: 'In1.Cu', pcbnew.In2_Cu: 'In2.Cu', pcbnew.B_Cu: 'B.Cu'}
CONTROLLED = ('RF75', 'RF50', 'USB90')


def power_necks(board, step=0.01):
    """Ruling L2: Power-class copper may be narrower than 0.30 mm only as a short neck-down at a
    pin.  Measured here because no KiCad rule can limit the LENGTH of a narrow track.

    Narrow copper = tracks, arcs and net-tied copper lines of a Power net below rules.POWER_MIN_W.
    Narrow segments that meet outside a pad form one piece; a junction inside a pad does not join
    them (the pad is wide copper).  The length of a piece counts only what lies OUTSIDE the pads of
    its net (copper on top of a land is not a constriction), sampled every ``step`` mm.

    Returns (rows, problems): one row {net, pad, length, layer} per pad that has narrow copper on
    it, and a problem for every pad with more than rules.POWER_NECK_MAX_LEN and for every narrow
    piece that touches no pad at all."""
    b = board.b
    segs = defaultdict(list)                         # net -> [dict]
    def add(net, la, pts, w, what):
        if len(pts) >= 2:
            segs[net].append({'layer': la, 'pts': pts, 'w': w, 'what': what})
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            continue
        net = str(t.GetNetname())
        w = TO_MM(t.GetWidth())
        if not net or not shapes.is_power_neck(board.netclass(net), w):
            continue
        if t.GetClass() == 'PCB_ARC':
            pts = shapes.arc_points(shapes._xy(t.GetStart()), shapes._xy(t.GetMid()), shapes._xy(t.GetEnd()))
        else:
            pts = [shapes._xy(t.GetStart()), shapes._xy(t.GetEnd())]
        add(net, t.GetLayer(), pts, w, 'track')
    for d in b.GetDrawings():
        if d.GetClass() == 'PCB_SHAPE' and d.GetLayer() in CU_NAME and d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
            net = str(d.GetNetname())
            w = TO_MM(d.GetWidth())
            if net and shapes.is_power_neck(board.netclass(net), w):
                add(net, d.GetLayer(), [shapes._xy(d.GetStart()), shapes._xy(d.GetEnd())], w, 'copper line')
    if not segs:
        return [], []
    pads = defaultdict(list)                         # net -> [(pad, name, bbox mm)]
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            net = str(pad.GetNetname())
            if net in segs:
                bb = pad.GetBoundingBox()
                pads[net].append((pad, f'{fp.GetReference()}.{pad.GetNumber()}',
                                  (TO_MM(bb.GetLeft()), TO_MM(bb.GetTop()), TO_MM(bb.GetRight()), TO_MM(bb.GetBottom()))))

    def pad_at(net, la, x, y):
        for pad, name, bb in pads[net]:
            if bb[0] - 1e-6 <= x <= bb[2] + 1e-6 and bb[1] - 1e-6 <= y <= bb[3] + 1e-6 and pad.IsOnLayer(la) \
                    and pad.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))):
                return name
        return None
    rows, problems = [], []
    for net in sorted(segs):
        ss = segs[net]
        for sg in ss:                                # length outside pads, pads touched
            out_len, touched = 0.0, set()
            for a, c in zip(sg['pts'], sg['pts'][1:]):
                L = math.hypot(c[0] - a[0], c[1] - a[1])
                n = max(1, int(math.ceil(L / step)))
                inside = []
                for i in range(n + 1):
                    name = pad_at(net, sg['layer'], a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n)
                    inside.append(name is not None)
                    if name:
                        touched.add(name)
                out_len += L * sum(1 for i in range(n) if not (inside[i] and inside[i + 1])) / n
            sg['out'], sg['pads'] = out_len, touched
        parent = list(range(len(ss)))                # pieces: union of segments that meet outside a pad
        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for i, si in enumerate(ss):
            for j, sj in enumerate(ss):
                if i == j or si['layer'] != sj['layer'] or find(i) == find(j):
                    continue
                for e in (si['pts'][0], si['pts'][-1]):
                    if min(geom.seg_point_dist(e, a, c) for a, c in zip(sj['pts'], sj['pts'][1:])) <= 0.03 \
                            and pad_at(net, si['layer'], e[0], e[1]) is None:
                        parent[find(i)] = find(j)
                        break
        pieces = defaultdict(list)
        for i in range(len(ss)):
            pieces[find(i)].append(ss[i])
        per_pad = {}
        for piece in pieces.values():
            L = sum(sg['out'] for sg in piece)
            touched = set().union(*(sg['pads'] for sg in piece))
            la = CU_NAME[piece[0]['layer']]
            if not touched:
                if L > 0.05:
                    x, y = piece[0]['pts'][0]
                    problems.append(f'Power net {net}: {L:.2f} mm of copper below {rules.POWER_MIN_W} mm on {la} near '
                                    f'({x:.2f}, {y:.2f}) is not a neck-down at a pin (ARCHITECTURE L2)')
                continue
            for name in touched:
                per_pad[name] = (per_pad.get(name, (0.0, la))[0] + L, la)
        for name in sorted(per_pad, key=lambda n: (shapes_natural(n), n)):
            L, la = per_pad[name]
            rows.append({'net': net, 'pad': name, 'length': round(L, 2), 'layer': la})
            if L > rules.POWER_NECK_MAX_LEN + step / 2:
                problems.append(f'Power net {net}: {L:.2f} mm of track below {rules.POWER_MIN_W} mm at pad {name} '
                                f'(ARCHITECTURE L2 allows {rules.POWER_NECK_MAX_LEN} mm per pin)')
    return rows, problems


def waive_rule(ctrl_cls, other_net, other_cls, other_kind):
    """(rule name, distance) the rule file would apply between a controlled track of class ``ctrl_cls``
    and copper of another net, or None if no track-to-track rule applies (rulings L3, B1)."""
    if ctrl_cls == 'RF75':
        if other_cls == 'RF75':
            return 'RF75 to RF75', rules.RF75_RF75_GAP
        if other_net == 'GND':
            return ('RF75 to coplanar ground', rules.RF75_GND_GAP) if other_kind != 'via' else None   # GND vias exempt
        return 'RF75 to other nets', rules.RF75_OTHER_GAP
    if ctrl_cls == 'USB90':
        if other_cls == 'USB90' or other_net == 'GND':
            return None
        return 'USB90 to other nets', rules.USB_OTHER_GAP
    return None                                       # RF50: no track-to-track rule (class clearance only)


def _centreline(t):
    if t.GetClass() == 'PCB_ARC':
        return shapes.arc_points(shapes._xy(t.GetStart()), shapes._xy(t.GetMid()), shapes._xy(t.GetEnd()))
    return [shapes._xy(t.GetStart()), shapes._xy(t.GetEnd())]


def _poly_dist(p, pts):
    return min(geom.seg_point_dist(p, a, c) for a, c in zip(pts, pts[1:]))


def waived_escapes(board, step=0.01):
    """Rulings L3 / B1, measured.  The rule file waives "RF75 to other nets", "RF75 to coplanar ground"
    (GND tracks), "RF75 to RF75" and "USB90 to other nets" between an RF75 / USB90 track A that touches
    a pin-escape zone ESCAPE_<ref> (intersectsArea) and a track or via B of another net that lies
    entirely inside one (enclosedByArea).  Ruling B1 bounds it: per IC (zone) and per other net, the
    length of that net's copper inside the zone that lies closer to such a track than the rule asks
    must not exceed rules.ESCAPE_MAX_WAIVED (1.5 mm).

    Measured: B = F.Cu tracks and arcs and all vias of every net, enclosed by a zone's outline (the same
    polygon test KiCad makes); A = F.Cu RF75 / USB90 tracks and arcs that touch any escape zone.  Along
    B's centre line, sampled every ``step`` mm, a point counts when its edge-to-edge distance to some A
    is below the rule A and B would get; a via counts with its diameter.  B inside two zones counts
    for both ICs.  Returns {'areas', 'pairs': one row per (zone, other net, rule) with the waived length,
    the smallest gap and the controlled nets, 'problems'}."""
    b = board.b
    areas = [z for z in b.Zones() if z.GetIsRuleArea() and str(z.GetZoneName()).startswith(rules.ESCAPE_PREFIX)]
    out = {'areas': sorted(str(z.GetZoneName()) for z in areas), 'pairs': [], 'problems': []}
    if not areas:
        return out
    err = pcbnew.FromMM(0.005)

    def shape_of(t, layer=pcbnew.F_Cu):
        ps = pcbnew.SHAPE_POLY_SET()
        t.TransformShapeToPolygon(ps, layer, 0, err, pcbnew.ERROR_OUTSIDE)
        return ps
    copper = [t for t in b.GetTracks() if str(t.GetNetname()) and
              (t.GetClass() == 'PCB_VIA' or t.GetLayer() == pcbnew.F_Cu)]
    ctrl = []                                          # A: (net, class, half width, centre line, bbox)
    for t in copper:
        if t.GetClass() == 'PCB_VIA':
            continue
        n = str(t.GetNetname())
        c = board.netclass(n)
        if c not in rules.TRACK_TO_TRACK:
            continue
        ps = shape_of(t)
        touch = False
        for z in areas:
            if not z.GetBoundingBox().Intersects(t.GetBoundingBox()):
                continue
            cut = pcbnew.SHAPE_POLY_SET(ps)
            cut.BooleanIntersection(z.Outline())
            if not cut.IsEmpty():
                touch = True
                break
        if touch:
            pts = _centreline(t)
            bb = t.GetBoundingBox()
            ctrl.append((n, c, TO_MM(t.GetWidth()) / 2, pts,
                         (TO_MM(bb.GetLeft()), TO_MM(bb.GetTop()), TO_MM(bb.GetRight()), TO_MM(bb.GetBottom()))))
    if not ctrl:
        return out
    rows = {}
    for z in sorted(areas, key=lambda z: str(z.GetZoneName())):
        zname = str(z.GetZoneName())
        zb = z.GetBoundingBox()
        for t in copper:
            nb = str(t.GetNetname())
            if not zb.Intersects(t.GetBoundingBox()):
                continue
            rest = shape_of(t)
            rest.BooleanSubtract(z.Outline())
            if not rest.IsEmpty():
                continue                               # not enclosed: DRC checks it in full
            cb = board.netclass(nb)
            is_via = t.GetClass() == 'PCB_VIA'
            kind = 'via' if is_via else 'track'
            hb = TO_MM(t.GetWidth(pcbnew.F_Cu) if is_via else t.GetWidth()) / 2
            pts = [shapes._xy(t.GetPosition())] * 2 if is_via else _centreline(t)
            reach = hb + max(rules.RF75_RF75_GAP, rules.RF75_OTHER_GAP, rules.USB_OTHER_GAP) + 0.2
            bx0, by0 = min(q[0] for q in pts) - reach, min(q[1] for q in pts) - reach
            bx1, by1 = max(q[0] for q in pts) + reach, max(q[1] for q in pts) + reach
            cands = []
            for na, ca, ha, apts, abb in ctrl:
                if na == nb or abb[0] > bx1 or abb[2] < bx0 or abb[1] > by1 or abb[3] < by0:
                    continue
                r = waive_rule(ca, nb, cb, kind)
                if r:
                    cands.append((na, ha, apts, r))
            if not cands:
                continue
            # sample B's centre line; a point is "closer than the rule" if any A is nearer than its rule
            hits = {}                                  # rule -> [length, min gap, set of A nets]
            if is_via:
                samples = [(pts[0], 2 * hb)]
            else:
                samples = []
                for a, c in zip(pts, pts[1:]):
                    L = geom.dist(a, c)
                    n = max(1, int(math.ceil(L / step)))
                    for i in range(n):
                        f = (i + 0.5) / n
                        samples.append(((a[0] + (c[0] - a[0]) * f, a[1] + (c[1] - a[1]) * f), L / n))
            for q, dl in samples:
                counted = set()
                for na, ha, apts, (rname, need) in cands:
                    gap = _poly_dist(q, apts) - ha - hb
                    if gap < need - 1e-6:
                        h = hits.setdefault(rname, [0.0, 9.9, set(), need])
                        if rname not in counted:
                            h[0] += dl
                            counted.add(rname)
                        h[1] = min(h[1], gap)
                        h[2].add(na)
            for rname, (L, g, nets, need) in hits.items():
                key = (zname, nb, rname)
                r = rows.setdefault(key, {'area': zname, 'ic': zname[len(rules.ESCAPE_PREFIX):], 'other': nb,
                                          'rule': f'"{rname}"', 'min': need, 'length': 0.0, 'gap': 9.9,
                                          'controlled': set(), 'items': 0, 'vias': 0})
                r['length'] += L
                r['gap'] = min(r['gap'], g)
                r['controlled'] |= nets
                r['items'] += 1
                r['vias'] += 1 if is_via else 0
    per = defaultdict(float)
    for r in rows.values():
        per[(r['area'], r['other'])] += r['length']
    for key in sorted(rows):
        r = rows[key]
        r['length'] = round(r['length'], 3)
        r['gap'] = round(r['gap'], 3)
        r['controlled'] = sorted(r['controlled'])
        out['pairs'].append(r)
    for (area, net), L in sorted(per.items()):
        if L > rules.ESCAPE_MAX_WAIVED + 1e-6:
            ctrl_nets = sorted(set().union(*(set(r['controlled']) for r in out['pairs']
                                             if r['area'] == area and r['other'] == net)))
            out['problems'].append(
                f'{area[len(rules.ESCAPE_PREFIX):]} / net {net}: {L:.2f} mm of copper inside {area} lies closer to '
                f'{", ".join(ctrl_nets)} than the rule (ARCHITECTURE B1 allows {rules.ESCAPE_MAX_WAIVED} mm per IC and net)')
    return out


def hub_twists(board, net_vias, net_layer_len):
    """Ruling B3: the hub-to-hub links HUBA and HUBB may each carry exactly one P/N twist: per line 0 or
    exactly rules.TWIST_VIAS vias, the same number on P and N, at most rules.TWIST_L4_MAX mm of track on
    L4 and none on L2 / L3, every L4 piece over L3 GND copper (the island of the twist; grown by
    rules.TWIST_ISLAND_MARGIN; needs filled zones), every via within rules.TWIST_HUB_DIST of the leaf
    hub's pad of the same net (U302 / U303 pins 31 = P, 30 = N; skipped while the hub is not placed).
    Returns (rows, problems); every other controlled-impedance net keeps 0 vias and L1 only."""
    b = board.b
    rows, problems = [], []
    gnd_l3 = pcbnew.SHAPE_POLY_SET()
    filled = True
    for z in b.Zones():
        if not z.GetIsRuleArea() and str(z.GetNetname()) == 'GND' and z.IsOnLayer(pcbnew.In2_Cu):
            if z.IsFilled():
                gnd_l3.Append(z.GetFilledPolysList(pcbnew.In2_Cu))
            else:
                filled = False
    tracks = defaultdict(list)
    vias = defaultdict(list)
    for t in b.GetTracks():
        n = str(t.GetNetname())
        if t.GetClass() == 'PCB_VIA':
            vias[n].append(t)
        elif t.GetLayer() == pcbnew.B_Cu:
            tracks[n].append(t)
    for (np_, nn), hub in sorted(rules.TWIST_LINKS.items()):
        counts = {}
        for net, pin in ((np_, '31'), (nn, '30')):
            nv = net_vias.get(net, 0)
            counts[net] = nv
            l4 = net_layer_len.get((net, 'B.Cu'), 0.0)
            inner = [la for la in ('In1.Cu', 'In2.Cu') if net_layer_len.get((net, la), 0.0) > 0]
            island = 'n/a'
            if tracks[net]:
                bad = []
                # the fill necessarily keeps its clearance around the twist's own vias (both lines pass
                # through L3 there): the disc of via radius + zone clearance + margin around each via of
                # the link is not tested
                holes = pcbnew.SHAPE_POLY_SET()
                for v in vias[np_] + vias[nn]:
                    r = pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)) / 2 + rules.ZONE_CLEARANCE + rules.TWIST_ISLAND_MARGIN + 0.02
                    c = shapes._xy(v.GetPosition())
                    holes.NewOutline()
                    for k in range(32):
                        a = 2 * math.pi * k / 32
                        holes.Append(pcbnew.FromMM(c[0] + r * math.cos(a) / math.cos(math.pi / 32)),
                                     pcbnew.FromMM(c[1] + r * math.sin(a) / math.cos(math.pi / 32)))
                for t in tracks[net]:
                    ps = pcbnew.SHAPE_POLY_SET()
                    t.TransformShapeToPolygon(ps, pcbnew.B_Cu, pcbnew.FromMM(rules.TWIST_ISLAND_MARGIN),
                                              pcbnew.FromMM(0.005), pcbnew.ERROR_OUTSIDE)
                    if holes.OutlineCount():
                        ps.BooleanSubtract(holes)
                    ps.BooleanSubtract(gnd_l3)
                    if not ps.IsEmpty():
                        bad.append(t)
                island = 'yes' if not bad else ('NOT FILLED' if not filled else f'NO ({len(bad)} piece(s))')
                if bad:
                    problems.append(f'B3: {net}: {len(bad)} L4 piece(s) not over L3 GND (+{rules.TWIST_ISLAND_MARGIN} mm)'
                                    + (' - zones not filled' if not filled else ''))
            via_dist = None
            if vias[net] and (hub in board.placed or _placed_on_board(board, hub)):
                pad = [q for q in board.fp(hub).Pads() if str(q.GetNumber()) == pin][0]
                pp = shapes._xy(pad.GetPosition())
                via_dist = round(max(geom.dist(pp, shapes._xy(v.GetPosition())) for v in vias[net]), 2)
                if via_dist > rules.TWIST_HUB_DIST + 1e-6:
                    problems.append(f'B3: {net}: a twist via is {via_dist} mm from {hub}.{pin} '
                                    f'(the twist sits within {rules.TWIST_HUB_DIST} mm of the leaf hub)')
            rows.append({'net': net, 'hub': f'{hub}.{pin}', 'vias': nv, 'l4': round(l4, 3), 'island': island,
                         'via_dist': via_dist if via_dist is not None else 'n/a'})
            if nv not in (0, rules.TWIST_VIAS):
                problems.append(f'B3: {net} has {nv} via(s); a hub-to-hub twist has exactly {rules.TWIST_VIAS} per line')
            if l4 > rules.TWIST_L4_MAX + 1e-6:
                problems.append(f'B3: {net} has {l4:.2f} mm of track on B.Cu (a twist allows {rules.TWIST_L4_MAX} mm per line)')
            if inner:
                problems.append(f'B3: {net} has tracks on {inner} (a twist uses L1 and L4 only)')
            if nv and not l4:
                problems.append(f'B3: {net} has vias but no L4 piece')
        if counts[np_] != counts[nn]:
            problems.append(f'B3: {np_} has {counts[np_]} via(s), {nn} has {counts[nn]}: a twist needs the same number '
                            f'on both lines')
    return rows, problems


def _placed_on_board(board, ref):
    """True if a footprint sits inside the board outline (loaded boards have no 'placed' record)."""
    if ref not in board.fps:
        return False
    box = board.edge_bbox()
    if box is None:
        return False
    x, y = shapes._xy(board.fps[ref].GetPosition())
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def shapes_natural(name):
    ref, _, num = name.partition('.')
    return ref, int(num) if num.isdigit() else 0


def collect(board):
    """board: pcb.Board.  Returns a dict (JSON-able)."""
    b = board.b
    length = defaultdict(float)                      # class -> mm of track
    layer_len = defaultdict(float)                   # (class, layer) -> mm
    widths = defaultdict(lambda: defaultdict(float))  # class -> width -> mm
    net_layers = defaultdict(set)
    net_vias = defaultdict(int)
    net_len = defaultdict(float)
    net_layer_len = defaultdict(float)               # (net, layer) -> mm
    net_widths = defaultdict(lambda: defaultdict(float))   # Power net -> width -> mm
    vias = defaultdict(int)                          # (pad, drill) -> count
    via_cls = defaultdict(int)
    ntracks = 0
    for t in b.GetTracks():
        net = str(t.GetNetname())
        cls = board.netclass(net) if net else 'Default'
        if t.GetClass() == 'PCB_VIA':
            vias[(round(TO_MM(t.GetWidth(pcbnew.F_Cu)), 3), round(TO_MM(t.GetDrillValue()), 3))] += 1
            via_cls[cls] += 1
            net_vias[net] += 1
            continue
        ntracks += 1
        L = TO_MM(t.GetLength())
        w = round(TO_MM(t.GetWidth()), 4)
        la = CU_NAME.get(t.GetLayer(), str(t.GetLayer()))
        length[cls] += L
        layer_len[(cls, la)] += L
        widths[cls][w] += L
        net_layers[net].add(la)
        net_len[net] += L
        net_layer_len[(net, la)] += L
        if cls == 'Power':
            net_widths[net][w] += L
    necks = defaultdict(float)                       # net -> mm of net-tied copper lines
    for d in b.GetDrawings():
        if d.GetClass() == 'PCB_SHAPE' and d.GetLayer() in CU_NAME and str(d.GetNetname()):
            if d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
                s, e = d.GetStart(), d.GetEnd()
                necks[str(d.GetNetname())] += TO_MM(math.hypot(e.x - s.x, e.y - s.y))
    neck_rows, problems = power_necks(board)
    for n, L in sorted(necks.items()):
        problems.append(f'net {n}: {L:.2f} mm of net-tied copper line (a PCB_SHAPE with a net on a copper layer): no '
                        f'track rule sees it - draw a track (ARCHITECTURE L2 / L3)')
    escapes = waived_escapes(board)
    problems += escapes['problems']
    for cls in CONTROLLED:
        ok = rules.ALLOWED_WIDTHS[cls]
        for w, L in sorted(widths.get(cls, {}).items()):
            if not any(abs(w - a) < 1e-6 for a in ok):
                problems.append(f'{cls}: {L:.2f} mm of track is {w} mm wide (allowed: {sorted(ok)})')
    changers = []
    twists, twist_problems = hub_twists(board, net_vias, net_layer_len)
    problems += twist_problems
    whitelisted = {r['net'] for r in twists}
    for net in sorted(set(net_layers) | {n for n in net_vias if n}):
        cls = board.netclass(net) if net else 'Default'
        if len(net_layers[net]) > 1 or (net_vias.get(net) and cls in CONTROLLED):
            changers.append({'net': net, 'class': cls, 'layers': sorted(net_layers[net]), 'vias': net_vias.get(net, 0),
                             'b3_twist': net in whitelisted})
            if cls in CONTROLLED and net not in whitelisted:
                problems.append(f'{cls} net {net} changes layer / has vias (ARCHITECTURE 7.1 forbids it)')
    for net, ls in sorted(net_layers.items()):
        cls = board.netclass(net) if net else 'Default'
        if cls in CONTROLLED and ls - {'F.Cu'} and not (net in whitelisted and ls - {'F.Cu'} == {'B.Cu'}):
            problems.append(f'{cls} net {net} has tracks on {sorted(ls - {"F.Cu"})}')
        if 'In1.Cu' in ls:
            # no rule of the rule file forbids it
            problems.append(f'net {net or "(none)"} has tracks on In1.Cu: L2 is unbroken GND (ARCHITECTURE 7.1)')
    vr = {'v1_edge_keepout': vchecks.edge_keepout(board), 'v2_pair_plane_edges': vchecks.pair_plane_edges(board),
          'v3_via_mask_webs': vchecks.via_mask_webs(board), 'v4_twist_returns': vchecks.twist_returns(board),
          'v11_silk_strokes': vchecks.silk_strokes(board)}
    for r in vr.values():
        problems += r['problems']
    zones = defaultdict(float)
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        for lid, name in CU_NAME.items():
            if z.IsOnLayer(lid):
                zones[(str(z.GetNetname()), name)] += z.GetFilledPolysList(lid).Area() / 1e12 if z.IsFilled() else 0.0
    return {
        'tracks': ntracks,
        'length_by_class': {c: round(v, 3) for c, v in sorted(length.items())},
        'length_by_class_layer': {f'{c} {la}': round(v, 3) for (c, la), v in sorted(layer_len.items())},
        'widths_by_class': {c: {str(w): round(L, 3) for w, L in sorted(ws.items())} for c, ws in sorted(widths.items())},
        'vias': {f'{p}/{d}': n for (p, d), n in sorted(vias.items())},
        'vias_total': sum(vias.values()),
        'vias_by_class': dict(sorted(via_cls.items())),
        'controlled_nets': {n: {'class': board.netclass(n), 'length': round(net_len[n], 3),
                                'layers': sorted(net_layers[n]), 'vias': net_vias.get(n, 0)}
                            for n in sorted(net_len) if n and board.netclass(n) in CONTROLLED},
        'neck_copper_by_net': {n: round(v, 3) for n, v in sorted(necks.items())},
        'escape_areas': escapes['areas'],
        'waived_escapes': escapes['pairs'],
        'power_necks': neck_rows,
        'power_narrow_by_net': {n: round(sum(L for w, L in ws.items() if w < rules.POWER_MIN_W - 1e-9), 3)
                                for n, ws in sorted(net_widths.items())
                                if any(w < rules.POWER_MIN_W - 1e-9 for w in ws)},
        'layer_changing_nets': changers,
        'hub_twists': twists,
        'zone_fill_mm2': {f'{n} {la}': round(a, 2) for (n, la), a in sorted(zones.items())},
        'footprints': b.GetFootprints().size() if hasattr(b.GetFootprints(), 'size') else len(list(b.GetFootprints())),
        'rulings_v': {k: {kk: vv for kk, vv in r.items() if kk != 'problems'} for k, r in vr.items()},
        'problems': problems,
    }


def text(st):
    out = [f"footprints {st['footprints']}, track segments {st['tracks']}, vias {st['vias_total']}"]
    out.append('track length per net class (mm):')
    for c, v in st['length_by_class'].items():
        per = ', '.join(f"{k.split(' ', 1)[1]} {x}" for k, x in st['length_by_class_layer'].items() if k.split(' ', 1)[0] == c)
        out.append(f'  {c:8s} {v:10.3f}   ({per})')
    out.append('vias (pad/drill: count): ' + ', '.join(f'{k}: {n}' for k, n in st['vias'].items()))
    out.append('vias per net class: ' + ', '.join(f'{k}: {n}' for k, n in st['vias_by_class'].items()))
    out.append('controlled-impedance widths found (allowed: RF75 0.14, RF50 0.35, USB90 0.28 with 0.20 neck-down):')
    for c in CONTROLLED:
        ws = st['widths_by_class'].get(c)
        out.append(f'  {c:6s} ' + (', '.join(f'{w} mm: {L} mm' for w, L in ws.items()) if ws else '(no tracks)'))
    if st['controlled_nets']:
        out.append('controlled nets:')
        for n, r in st['controlled_nets'].items():
            out.append(f"  {n:22s} {r['class']:6s} {r['length']:9.3f} mm  layers {','.join(r['layers'])}  vias {r['vias']}")
    rows = st.get('power_necks') or []
    if rows:
        worst = max(rows, key=lambda r: r['length'])
        out.append(f"Power neck-downs (copper below {rules.POWER_MIN_W} mm outside the lands, per pad; limit "
                   f"{rules.POWER_NECK_MAX_LEN} mm, ARCHITECTURE L2): {len(rows)} pad(s), longest {worst['length']} mm "
                   f"at {worst['pad']} [{worst['net']}]")
        by_net = {}
        for r in rows:
            by_net.setdefault(r['net'], []).append(r)
        for n, rs in by_net.items():
            out.append(f"  {n:22s} " + ', '.join(f"{r['pad']} {r['length']}" for r in rs))
    else:
        out.append(f'Power neck-downs (copper below {rules.POWER_MIN_W} mm at a pad): none')
    if st.get('power_narrow_by_net'):
        out.append(f'Power track below {rules.POWER_MIN_W} mm, total per net (mm): ' +
                   ', '.join(f'{n} {v}' for n, v in st['power_narrow_by_net'].items()))
    out.append('net-tied copper lines (invisible to the track rules; each one is a PROBLEM): ' +
               (', '.join(f'{n} {v} mm' for n, v in st['neck_copper_by_net'].items()) or 'none'))
    pairs = st.get('waived_escapes') or []
    out.append(f"pin-escape zones (IC courtyard + {rules.ESCAPE_GROW} mm, ARCHITECTURE L3 / B1): "
               f"{', '.join(st.get('escape_areas') or []) or 'none'}")
    out.append(f"waived pin escapes (copper of another net inside a zone, closer to an RF75 / USB90 track than the "
               f"rule; B1 limit {rules.ESCAPE_MAX_WAIVED} mm per IC and net): {len(pairs)}")
    for r in pairs:
        out.append(f"  {r['ic']:8s} {r['other']:24s} {r['length']:6.3f} mm, min gap {r['gap']:.3f} mm "
                   f"(rule {r['rule']} {r['min']} mm; {r['items']} item(s), {r['vias']} via(s)) beside "
                   f"{', '.join(r['controlled'])}")
    out.append(f"nets that change layer: {len(st['layer_changing_nets'])}")
    for r in st['layer_changing_nets']:
        out.append(f"  {r['net']:22s} {r['class']:8s} {','.join(r['layers'])}  vias {r['vias']}"
                   + ('  (hub-to-hub twist, ruling B3)' if r.get('b3_twist') else ''))
    tw = st.get('hub_twists') or []
    out.append(f"hub-to-hub twists (ARCHITECTURE B3: per line 0 or {rules.TWIST_VIAS} vias, <= {rules.TWIST_L4_MAX} mm on L4 "
               f"over L3 GND, vias within {rules.TWIST_HUB_DIST} mm of the leaf hub): "
               + ('none' if not any(r['vias'] for r in tw) else ''))
    for r in tw:
        if r['vias'] or r['l4']:
            out.append(f"  {r['net']:16s} vias {r['vias']}, L4 {r['l4']:.3f} mm, L4 over L3 GND: {r['island']}, "
                       f"farthest via {r['via_dist']} mm from {r['hub']}")
    out += v_text(st.get('rulings_v') or {})
    if st['zone_fill_mm2']:
        out.append('zone fill area (mm2): ' + ', '.join(f'{k}: {v}' for k, v in st['zone_fill_mm2'].items()))
    out.append('PROBLEMS: ' + ('none' if not st['problems'] else ''))
    out += [f'  {p}' for p in st['problems']]
    return '\n'.join(out)


def v_text(v):
    """Summary lines of the checks of rulings V1 - V4 and V11 (each violation is in PROBLEMS)."""
    out = []
    r = v.get('v1_edge_keepout')
    if r:
        m = r.get('min')
        out.append(f"parts at the long edges (ARCHITECTURE V1: lands and body >= {rules.EDGE_KEEP} mm from y = 0 and "
                   f"y = 105; body = courtyard): {r['checked']} part(s) on the board, {len(r['rows'])} closer"
                   + (f", closest {m['ref']} {m['dist']} mm ({m['by']}) from {m['edge']}" if m else '')
                   + (f"; mounting holes exempt: {', '.join(r['exempt'])}" if r['exempt'] else '')
                   + (f"; no courtyard (lands only): {', '.join(r['no_courtyard'])}" if r['no_courtyard'] else ''))
    r = v.get('v2_pair_plane_edges')
    if r:
        out.append(f"USB90 pairs to the edge of the L2 GND plane (ARCHITECTURE V2: outer line >= {rules.PAIR_PLANE_EDGE} mm; "
                   f"{r['antipads_closed']} anti-pad(s) closed): " + ('none' if not r['pairs'] else ''))
        for p in r['pairs']:
            out.append(f"  {p['pair']:16s} min {p['dist']:7.3f} mm ({p['net']} at ({p['at'][0]:.2f}, {p['at'][1]:.2f}))"
                       + (f", {p['short']} mm of track closer than {rules.PAIR_PLANE_EDGE} mm" if p['short'] else ''))
    r = v.get('v3_via_mask_webs')
    if r:
        m = r.get('min')
        out.append(f"vias at SMD lands (ARCHITECTURE V3: mask web >= {rules.VIA_MASK_WEB} mm to every land's mask "
                   f"opening): {r['checked']} via(s) checked, {r['exempt']} EP_VIAS exempt, {len(r['rows'])} below"
                   + (f", smallest web {m['web']} mm ({m['via']} via at ({m['at'][0]:.2f}, {m['at'][1]:.2f}) to {m['pad']})"
                      if m else ''))
    r = v.get('v4_twist_returns')
    if r and r['rows']:
        out.append(f"twist return paths (ARCHITECTURE V4: a GND via {rules.TWIST_GND_VIA_MIN}-{rules.TWIST_GND_VIA_MAX} mm "
                   f"from every twist via on L3 GND, >= {rules.TWIST_ISLAND_VIAS} GND vias per island, L4 GND around the "
                   f"L4 pieces):")
        for x in r['rows']:
            if 'via' in x:
                out.append(f"  {x['net']:16s} via ({x['via'][0]:.2f}, {x['via'][1]:.2f}): GND via at "
                           + (f"{x['gnd_via']} mm" if x['gnd_via'] is not None else f"NONE in range (nearest {x['nearest_gnd']} mm)"))
            elif 'island' in x:
                b = x['island']
                out.append(f"  {x['link']}: L3 GND island ({b[0]}..{b[2]}, {b[1]}..{b[3]}): {x['gnd_vias']} GND via(s)")
            else:
                out.append(f"  {x['link']}: {x['l4_ring_points'] - x['outside_l4_gnd']} of {x['l4_ring_points']} ring points "
                           f"in L4 GND, {x['l4_gnd_pieces']} piece(s)"
                           + (f"; other L4 copper at the gap: {', '.join(x['other_l4_nets'])}" if x['other_l4_nets'] else ''))
    r = v.get('v11_silk_strokes')
    if r:
        out.append(f"silkscreen (ARCHITECTURE V11: strokes >= {rules.SILK_MIN_W} mm): {r['strokes']} stroke(s) (width: count "
                   + ', '.join(f'{w} mm: {n}' for w, n in r['widths'].items()) + f"), {r['texts']} visible text(s); "
                   f"{len(r['rows'])} owner(s) with thinner strokes")
    return out
