"""Board statistics: track length per net class, vias, controlled-impedance widths found on the
board versus the allowed geometry (ARCHITECTURE M2), nets that change layer, and the length of
Power neck-downs per pad (ARCHITECTURE L2).  Every entry of 'problems' fails the build."""
import math
from collections import defaultdict

import pcbnew

from . import geom, rules, shapes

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


def waived_escapes(board):
    """Ruling L3: the rule file waives the track-to-track rules of RF75 / USB90 between a track of
    those classes that touches an ESCAPE_<ref> rule area (an IC courtyard) and a track of another net
    that lies ENTIRELY inside it (a pin escape).  List every such pair that is nearer than the waived
    rule asks, with the edge-to-edge gap, so that a reviewer sees what DRC no longer checks.
    Returns {'areas': [...], 'pairs': [...]}."""
    b = board.b
    areas = [z for z in b.Zones() if z.GetIsRuleArea() and str(z.GetZoneName()).startswith(rules.ESCAPE_PREFIX)]
    out = {'areas': sorted(str(z.GetZoneName()) for z in areas), 'pairs': []}
    if not areas:
        return out
    tracks = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetLayer() == pcbnew.F_Cu and str(t.GetNetname())]
    for z in sorted(areas, key=lambda z: str(z.GetZoneName())):
        zb = z.GetBoundingBox()
        inside, touching = [], []
        for t in tracks:
            if not zb.Intersects(t.GetBoundingBox()):
                continue
            ps = pcbnew.SHAPE_POLY_SET()
            t.TransformShapeToPolygon(ps, pcbnew.F_Cu, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_OUTSIDE)
            rest = pcbnew.SHAPE_POLY_SET(ps)
            rest.BooleanSubtract(z.Outline())
            if rest.IsEmpty():
                inside.append(t)
            if board.netclass(str(t.GetNetname())) in rules.TRACK_TO_TRACK:
                cut = pcbnew.SHAPE_POLY_SET(ps)
                cut.BooleanIntersection(z.Outline())
                if not cut.IsEmpty():
                    touching.append(t)
        for a in touching:
            na = str(a.GetNetname())
            ca = board.netclass(na)
            for o in inside:
                no = str(o.GetNetname())
                if no == na:
                    continue
                co = board.netclass(no)
                if ca == 'RF75':
                    rule, need = (('RF75 to RF75', rules.RF75_RF75_GAP) if co == 'RF75' else
                                  ('RF75 to coplanar ground', rules.RF75_GND_GAP) if no == 'GND' else
                                  ('RF75 to other nets', rules.RF75_OTHER_GAP))
                else:
                    if co == 'USB90' or no == 'GND':
                        continue
                    rule, need = 'USB90 to other nets', rules.USB_OTHER_GAP
                d = geom.seg_seg_dist(shapes._xy(a.GetStart()), shapes._xy(a.GetEnd()),
                                      shapes._xy(o.GetStart()), shapes._xy(o.GetEnd())) \
                    - TO_MM(a.GetWidth()) / 2 - TO_MM(o.GetWidth()) / 2
                if d < need - 1e-6:
                    out['pairs'].append({'area': str(z.GetZoneName()), 'controlled': na, 'other': no,
                                         'gap': round(d, 3), 'rule': f'"{rule}"', 'min': need,
                                         'len_c': round(TO_MM(a.GetLength()), 3), 'len_o': round(TO_MM(o.GetLength()), 3)})
    out['pairs'].sort(key=lambda r: (r['area'], r['controlled'], r['other'], r['gap']))
    return out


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
    for cls in CONTROLLED:
        ok = rules.ALLOWED_WIDTHS[cls]
        for w, L in sorted(widths.get(cls, {}).items()):
            if not any(abs(w - a) < 1e-6 for a in ok):
                problems.append(f'{cls}: {L:.2f} mm of track is {w} mm wide (allowed: {sorted(ok)})')
    changers = []
    for net in sorted(net_layers):
        cls = board.netclass(net) if net else 'Default'
        if len(net_layers[net]) > 1 or (net_vias.get(net) and cls in CONTROLLED):
            changers.append({'net': net, 'class': cls, 'layers': sorted(net_layers[net]), 'vias': net_vias.get(net, 0)})
            if cls in CONTROLLED:
                problems.append(f'{cls} net {net} changes layer / has vias (ARCHITECTURE 7.1 forbids it)')
    for net, ls in sorted(net_layers.items()):
        cls = board.netclass(net) if net else 'Default'
        if cls in CONTROLLED and ls - {'F.Cu'}:
            problems.append(f'{cls} net {net} has tracks on {sorted(ls - {"F.Cu"})}')
        if 'In1.Cu' in ls:
            # no rule of the rule file forbids it
            problems.append(f'net {net or "(none)"} has tracks on In1.Cu: L2 is unbroken GND (ARCHITECTURE 7.1)')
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
        'zone_fill_mm2': {f'{n} {la}': round(a, 2) for (n, la), a in sorted(zones.items())},
        'footprints': b.GetFootprints().size() if hasattr(b.GetFootprints(), 'size') else len(list(b.GetFootprints())),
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
    out.append(f"pin-escape areas (IC courtyards, ARCHITECTURE L3): {', '.join(st.get('escape_areas') or []) or 'none'}; "
               f"{len(pairs)} pin-escape pair(s) nearer than an RF75 / USB90 track-to-track rule "
               f"(waived by the rule file; listed for review)")
    for r in pairs:
        out.append(f"  {r['area']:14s} {r['controlled']:22s} - {r['other']:22s} {r['gap']:.3f} mm (rule {r['rule']} {r['min']} mm)")
    out.append(f"nets that change layer: {len(st['layer_changing_nets'])}")
    for r in st['layer_changing_nets']:
        out.append(f"  {r['net']:22s} {r['class']:8s} {','.join(r['layers'])}  vias {r['vias']}")
    if st['zone_fill_mm2']:
        out.append('zone fill area (mm2): ' + ', '.join(f'{k}: {v}' for k, v in st['zone_fill_mm2'].items()))
    out.append('PROBLEMS: ' + ('none' if not st['problems'] else ''))
    out += [f'  {p}' for p in st['problems']]
    return '\n'.join(out)
