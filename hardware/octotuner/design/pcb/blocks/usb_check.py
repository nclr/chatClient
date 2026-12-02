"""Measurements of the USB root layout that DRC does not make (docs/layout/usb.md quotes this output).

    cd hardware/octotuner/design/pcb
    python3 blocks/usb_check.py [standalone/usb/usb.kicad_pcb]

Reads the (filled) board and prints:
  * USB90 pairs: length per line, skew, vias, layers, track widths;
  * the root crystal: straight-line distance from the outer end of U301's X pins to the crystal pad, and the
    copper length outside the land up to the pad edge (ruling B9);
  * LED lines (LED_HS_A, LED_HOST_A) and the hand-drawn L4 trunks: copper length;
  * every via near a USB90 track: smallest edge-to-edge gap, per net (GND vias are exempt from DRC's
    "USB90 to other nets" but should keep 0.30 mm: their anti-pads cut L2);
  * the L3 (In2.Cu) copper under every USB90 track: which nets, and the smallest distance from a track to
    the edge of the L3 copper of that net (a split under a pair would show as two nets);
  * the published ports: whether copper of the port's net ends on the port point, on the port's layer.
Plain pcbnew + the toolkit's geometry helpers; nothing is written.
"""
import importlib.util
import math
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from octopcb import geom  # noqa: E402

T = pcbnew.ToMM
PAIRS = [('/USB/USB_CONN_P', '/USB/USB_CONN_N'), ('/USB/USB_UP_P', '/USB/USB_UP_N'),
         ('/USB/HUBA_P', '/USB/HUBA_N'), ('/USB/HUBB_P', '/USB/HUBB_N')]


def _usb():
    spec = importlib.util.spec_from_file_location('usb_block_for_check', HERE / 'usb.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def xy(p):
    return (T(p.x), T(p.y))


def tracks(b, net=None, layer=None):
    out = []
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            continue
        if net is not None and str(t.GetNetname()) != net:
            continue
        if layer is not None and t.GetLayer() != layer:
            continue
        out.append(t)
    return out


def tlen(ts):
    return sum(T(t.GetLength()) for t in ts)


def pad(b, ref, num):
    fp = b.FindFootprintByReference(ref)
    return [p for p in fp.Pads() if str(p.GetNumber()) == str(num)][0]


def pad_box(p):
    bb = p.GetBoundingBox()
    return (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()))


def pt_box_dist(q, bx):
    dx = max(bx[0] - q[0], 0.0, q[0] - bx[2])
    dy = max(bx[1] - q[1], 0.0, q[1] - bx[3])
    return math.hypot(dx, dy)


def copper_to_pad(b, net, start_pad, end_pad):
    """Length of the net's F.Cu track outside start_pad's land up to end_pad's edge: walk the track graph
    from the segment touching start_pad, clipping at both pads (the tracks of these nets form a chain)."""
    segs = [(xy(t.GetStart()), xy(t.GetEnd())) for t in tracks(b, net, pcbnew.F_Cu)]
    sb, eb = pad_box(start_pad), pad_box(end_pad)

    def inside(q, bx):
        return bx[0] - 1e-6 <= q[0] <= bx[2] + 1e-6 and bx[1] - 1e-6 <= q[1] <= bx[3] + 1e-6

    def outside_len(a, c):
        n = max(1, int(geom.dist(a, c) / 0.005))
        L = 0.0
        for i in range(n):
            f0, f1 = i / n, (i + 1) / n
            m = (a[0] + (c[0] - a[0]) * (f0 + f1) / 2, a[1] + (c[1] - a[1]) * (f0 + f1) / 2)
            if not inside(m, sb) and not inside(m, eb):
                L += geom.dist(a, c) / n
        return L
    # keep only the chain from start to end: segments connected to the start pad, breadth first
    adj = {}
    for i, (a, c) in enumerate(segs):
        adj[i] = [j for j, (d, e) in enumerate(segs) if j != i and
                  min(geom.dist(a, d), geom.dist(a, e), geom.dist(c, d), geom.dist(c, e)) < 1e-4]
    start = [i for i, (a, c) in enumerate(segs) if inside(a, sb) or inside(c, sb)]
    seen, frontier, path = set(start), list(start), []
    parent = {i: None for i in start}
    goal = None
    while frontier:
        i = frontier.pop(0)
        a, c = segs[i]
        if inside(a, eb) or inside(c, eb):
            goal = i
            break
        for j in adj[i]:
            if j not in seen:
                seen.add(j)
                parent[j] = i
                frontier.append(j)
    while goal is not None:
        path.append(goal)
        goal = parent[goal]
    return sum(outside_len(*segs[i]) for i in path)


def main(board_path):
    b = pcbnew.LoadBoard(str(board_path))
    usb = _usb()
    print(f'board: {board_path}')
    # ------------------------------------------------------------------ pairs
    print('\nUSB90 pairs (net: length mm, vias, layers, widths):')
    for p, n in PAIRS:
        row = []
        for net in (p, n):
            ts = tracks(b, net)
            vias = [v for v in b.GetTracks() if v.GetClass() == 'PCB_VIA' and str(v.GetNetname()) == net]
            layers = sorted({t.GetLayerName() for t in ts})
            widths = sorted({round(T(t.GetWidth()), 3) for t in ts})
            row.append((tlen(ts), len(vias), layers, widths))
        print(f'  {p:18s} {row[0][0]:8.3f}   {n:18s} {row[1][0]:8.3f}   skew {abs(row[0][0] - row[1][0]):.3f}   '
              f'vias {row[0][1]}/{row[1][1]}   layers {row[0][2]}   widths {row[0][3]}')
    # ------------------------------------------------------------------ crystal (B9)
    print('\nroot crystal (ruling B9: X_OUT within 5 mm of its pin):')
    for name, pin, xp in (('X_OUT', 32, 3), ('X_IN', 33, 1)):
        u, y = pad(b, 'U301', pin), pad(b, 'Y301', xp)
        ub = pad_box(u)
        tip = ((ub[0] + ub[2]) / 2, ub[1])                  # outer end of a north-side land
        straight = pt_box_dist(tip, pad_box(y))
        cu = copper_to_pad(b, f'/USB/Root/X0_{name[2:]}', u, y)
        print(f'  {name}: U301.{pin} land end -> Y301.{xp} pad edge {straight:.2f} mm straight, '
              f'{cu:.2f} mm of copper outside the land')
    # ------------------------------------------------------------------ LED lines and trunks
    print('\nhand-drawn slow lines (copper length per net and layer, mm):')
    for net in ('/USB/Root/LED_HS_A', '/USB/Root/LED_HOST_A', '/USB/Root/HS_IND', '/USB/Root/SUSP_IND',
                '/USB/LEAFA_EN', '/USB/LEAFB_EN'):
        f, k = tlen(tracks(b, net, pcbnew.F_Cu)), tlen(tracks(b, net, pcbnew.B_Cu))
        print(f'  {net:22s} L1 {f:6.2f}  L4 {k:6.2f}')
    # ------------------------------------------------------------------ vias beside the pairs
    print('\nvias within 1.0 mm of a USB90 track (smallest edge-to-edge gap per net):')
    usb_t = [t for t in tracks(b, layer=pcbnew.F_Cu) if any(str(t.GetNetname()) in pr for pr in PAIRS)]
    rows = {}
    for v in b.GetTracks():
        if v.GetClass() != 'PCB_VIA' or any(str(v.GetNetname()) in pr for pr in PAIRS):
            continue
        c = xy(v.GetPosition())
        r = T(v.GetWidth(pcbnew.F_Cu)) / 2
        for t in usb_t:
            g = geom.seg_point_dist(c, xy(t.GetStart()), xy(t.GetEnd())) - r - T(t.GetWidth()) / 2
            if g < 1.0:
                k = str(v.GetNetname())
                if k not in rows or g < rows[k][0]:
                    rows[k] = (g, c, str(t.GetNetname()))
    for k, (g, c, tn) in sorted(rows.items(), key=lambda kv: kv[1][0]):
        print(f'  {k:24s} {g:.3f} mm  via at ({c[0]:.2f}, {c[1]:.2f}) beside {tn}')
    # ------------------------------------------------------------------ L3 under the pairs
    print('\nL3 (In2.Cu) copper under the USB90 tracks:')
    zones = [z for z in b.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.In2_Cu)]
    for p, n in PAIRS:
        nets = {}
        for t in tracks(b, p) + tracks(b, n):
            a, c = xy(t.GetStart()), xy(t.GetEnd())
            L = geom.dist(a, c)
            for i in range(max(1, int(L / 0.1)) + 1):
                q = (a[0] + (c[0] - a[0]) * i / max(1, int(L / 0.1)), a[1] + (c[1] - a[1]) * i / max(1, int(L / 0.1)))
                v = pcbnew.VECTOR2I(pcbnew.FromMM(q[0]), pcbnew.FromMM(q[1]))
                hit = [str(z.GetNetname()) for z in zones if z.GetFilledPolysList(pcbnew.In2_Cu).Contains(v)]
                for h in hit or ['(none)']:
                    nets[h] = nets.get(h, 0) + 1
        print(f'  {p[5:-2]:10s} ' + ', '.join(f'{k}: {v} samples' for k, v in sorted(nets.items())))
    # ------------------------------------------------------------------ ports
    print('\nports (copper of the net ending on the port point, on the port layer):')
    for pt in usb.PORTS:
        if pt['dir'] == 'C':
            print(f"  {pt['name']:11s} ({pt['x']:.2f}, {pt['y']:.2f}) {pt['layer']}: plane port (dir C)")
            continue
        lid = b.GetLayerID(pt['layer'])
        hit = [t for t in tracks(b, pt['net'], lid)
               if min(geom.dist(xy(t.GetStart()), (pt['x'], pt['y'])), geom.dist(xy(t.GetEnd()), (pt['x'], pt['y']))) < 0.005]
        print(f"  {pt['name']:11s} ({pt['x']:.2f}, {pt['y']:.2f}) {pt['layer']} dir {pt['dir']}: "
              + (f'track end on the point, width {T(hit[0].GetWidth()):.2f} mm' if hit else 'NO COPPER ENDS HERE'))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else HERE.parent / 'standalone' / 'usb' / 'usb.kicad_pcb')
