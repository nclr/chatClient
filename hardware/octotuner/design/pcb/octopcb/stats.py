"""Board statistics: track length per net class, vias, controlled-impedance widths found on the
board versus the allowed geometry (ARCHITECTURE M2), nets that change layer."""
import math
from collections import defaultdict

import pcbnew

from . import rules

TO_MM = pcbnew.ToMM
CU_NAME = {pcbnew.F_Cu: 'F.Cu', pcbnew.In1_Cu: 'In1.Cu', pcbnew.In2_Cu: 'In2.Cu', pcbnew.B_Cu: 'B.Cu'}
CONTROLLED = ('RF75', 'RF50', 'USB90')


def collect(board):
    """board: pcb.Board.  Returns a dict (JSON-able)."""
    b = board.b
    length = defaultdict(float)                      # class -> mm of track
    layer_len = defaultdict(float)                   # (class, layer) -> mm
    widths = defaultdict(lambda: defaultdict(float))  # class -> width -> mm
    net_layers = defaultdict(set)
    net_vias = defaultdict(int)
    net_len = defaultdict(float)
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
    necks = defaultdict(float)                       # net -> mm of net-tied copper lines
    for d in b.GetDrawings():
        if d.GetClass() == 'PCB_SHAPE' and d.GetLayer() in CU_NAME and str(d.GetNetname()):
            if d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
                s, e = d.GetStart(), d.GetEnd()
                necks[str(d.GetNetname())] += TO_MM(math.hypot(e.x - s.x, e.y - s.y))
    problems = []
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
    if st['neck_copper_by_net']:
        out.append('pin-width neck copper (net-tied copper lines, mm): ' +
                   ', '.join(f'{n} {v}' for n, v in st['neck_copper_by_net'].items()))
    out.append(f"nets that change layer: {len(st['layer_changing_nets'])}")
    for r in st['layer_changing_nets']:
        out.append(f"  {r['net']:22s} {r['class']:8s} {','.join(r['layers'])}  vias {r['vias']}")
    if st['zone_fill_mm2']:
        out.append('zone fill area (mm2): ' + ', '.join(f'{k}: {v}' for k, v in st['zone_fill_mm2'].items()))
    out.append('PROBLEMS: ' + ('none' if not st['problems'] else ''))
    out += [f'  {p}' for p in st['problems']]
    return '\n'.join(out)
