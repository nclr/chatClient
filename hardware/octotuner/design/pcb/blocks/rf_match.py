"""Re-run of the antenna-side match model (design/standalone/rf/tools/antenna_match.py, rf.md section 7) with the
lengths and the star-island copper of the routed rf block (ruling S25: "after routing, antenna_match.py is re-run
with the routed length"; ruling V6: the RF_STAR island copper goes into the model).

    cd design/pcb && python3 blocks/rf_match.py [standalone/rf/rf.kicad_pcb]

The model is imported and its own output file is not touched (this script prints only).  Inputs taken from the
board: the routed centre-line length of RF_LINK50 (C9 pad 2 to L6 pad 1) and of LNA_OUT (U1 pin 3 to C9 pad 1),
the shortest and longest branch RF_T1..8, and the RF_STAR copper on F.Cu (union of the zone fill 'rf:star island'
and the pads of the net: area, outline length, extent, gap to the L1 ground pour), from which
antenna_match.island_c() computes the island capacitance (parallel plate to L2 + fringe from the 2-D solver).
The model puts C9 at the LNA (LNA_OUT = 0 mm), so the 50 ohm length the LNA really sees is LNA_OUT + C9 +
RF_LINK50; both are reported.
"""
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pcbnew

HERE = Path(__file__).resolve().parent
AM = HERE.parents[1] / 'standalone' / 'rf' / 'tools' / 'antenna_match.py'
TO_MM = pcbnew.ToMM
STAR = '/RF/RF_STAR'


def routed(b):
    L = {}
    for t in b.GetTracks():
        if t.GetClass() in ('PCB_TRACK', 'PCB_ARC'):
            n = str(t.GetNetname())
            L[n] = L.get(n, 0.0) + TO_MM(t.GetLength())
    return L


def _segs(sps):
    out = []
    for i in range(sps.OutlineCount()):
        for ch in [sps.Outline(i)] + [sps.Hole(i, h) for h in range(sps.HoleCount(i))]:
            pts = [(TO_MM(ch.CPoint(k).x), TO_MM(ch.CPoint(k).y)) for k in range(ch.PointCount())]
            out += list(zip(pts, pts[1:] + pts[:1]))
    return out


def _seg_d(p, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def island(b):
    """RF_STAR copper on F.Cu: union of the island zone fill and the pads.  Returns a dict of the measurements."""
    u = pcbnew.SHAPE_POLY_SET()
    fill = 0.0
    for z in b.Zones():
        if not z.GetIsRuleArea() and str(z.GetNetname()) == STAR and z.IsOnLayer(pcbnew.F_Cu):
            f = z.GetFilledPolysList(pcbnew.F_Cu)
            fill += f.Area() / 1e12
            u.BooleanAdd(f)
    pads = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if str(p.GetNetname()) == STAR and p.IsOnLayer(pcbnew.F_Cu):
                s = pcbnew.SHAPE_POLY_SET()
                p.TransformShapeToPolygon(s, pcbnew.F_Cu, 0, pcbnew.FromMM(0.001), pcbnew.ERROR_INSIDE)
                u.BooleanAdd(s)
                pads.append(f'{fp.GetReference()}.{p.GetNumber()}')
    u.Simplify()
    per = sum(TO_MM(u.Outline(i).Length()) for i in range(u.OutlineCount()))
    bb = u.BBox()
    ext = (TO_MM(bb.GetWidth()), TO_MM(bb.GetHeight()))
    # gap from the island outline to the L1 GND pour fill (edge to edge), GND fill pieces near the island only
    x0, y0, x1, y1 = TO_MM(bb.GetLeft()) - 2, TO_MM(bb.GetTop()) - 2, TO_MM(bb.GetRight()) + 2, TO_MM(bb.GetBottom()) + 2
    gsegs = []
    for z in b.Zones():
        if not z.GetIsRuleArea() and str(z.GetNetname()) == 'GND' and z.IsOnLayer(pcbnew.F_Cu):
            gsegs += [s for s in _segs(z.GetFilledPolysList(pcbnew.F_Cu))
                      if x0 <= min(s[0][0], s[1][0]) and max(s[0][0], s[1][0]) <= x1
                      and y0 <= min(s[0][1], s[1][1]) and max(s[0][1], s[1][1]) <= y1]
    isegs = _segs(u)
    gap = min(min(_seg_d(a, g0, g1) for g0, g1 in gsegs) for a, _ in isegs)
    gap = min(gap, min(min(_seg_d(g0, a, c) for a, c in isegs) for g0, _ in gsegs))
    return dict(area=u.Area() / 1e12, fill=fill, per=per, ext=ext, gap=gap, pieces=u.OutlineCount(),
                holes=sum(u.HoleCount(i) for i in range(u.OutlineCount())), pads=sorted(pads))


def main(path):
    spec = importlib.util.spec_from_file_location('antenna_match', AM)
    am = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(am)
    b = pcbnew.LoadBoard(str(path))
    L = routed(b)
    link = round(L['/RF/RF_LINK50'], 1)
    lout = round(L['/RF/LNA_OUT'], 1)
    br = sorted(round(L[f'RF_T{k}'], 1) for k in range(1, 9))
    print(f'board {path}')
    print(f'routed: RF_LINK50 {link} mm ({L["/RF/RF_LINK50"]:.3f}), LNA_OUT {lout} mm (C9 adds about 1.0 mm), '
          f'branches {br[0]} to {br[-1]} mm')
    tab = am.fringe_table(False, log=lambda *a: None)
    lands = am.Lands(tab)
    model = am.Model(lands)
    fin = dict(am.FINAL)

    # ---------------------------------------------------------------- V6: the RF_STAR island
    isl = island(b)
    w = min(isl['ext'])
    cis, plate, fpm = am.island_c(isl['area'], isl['per'], w, gap=round(isl['gap'], 2))
    cland = lands.c('LQW15', False) + 9 * lands.c('R0402', False)
    print(f'\nruling V6, RF_STAR copper on F.Cu (zone fill + pads {", ".join(isl["pads"])}): {isl["pieces"]} piece, '
          f'{isl["holes"]} holes, area {isl["area"]:.3f} mm2 (zone fill alone {isl["fill"]:.3f}), outline '
          f'{isl["per"]:.3f} mm, extent {isl["ext"][0]:.2f} x {isl["ext"][1]:.2f} mm, L1 GND pour {isl["gap"]:.3f} mm '
          f'from the edge')
    print(f'  stack-up: L1 to L2 {am.H12} mm, Dk {am.DK12}: {am.CPP_L2:.4f} pF/mm2; fringe from the 2-D solver for a '
          f'{w:.2f} mm wide strip with the pour at {round(isl["gap"], 2):.2f} mm: {fpm:.4f} pF/mm of outline')
    print(f'  island C = {am.CPP_L2:.4f} x {isl["area"]:.3f} + {fpm:.4f} x {isl["per"]:.3f} = {plate:.3f} + '
          f'{fpm * isl["per"]:.3f} = {cis:.3f} pF; the model so far had the lands only (LQW15 + 9 x R0402) '
          f'{cland:.3f} pF -> {cis - cland:+.3f} pF')

    f = am.F_REP
    hdr = '  %-50s' % 'f [MHz]' + ''.join('%14.0f' % (x / 1e6) for x in f) + '   min 470-862   min 174-230'

    def row(name, **kw):
        p = am.with_(case='S18', **dict(fin, **kw))
        rl, g = model.rl_gain(f, p)
        fg = am.figures(model, p)
        worst_f = am.F_OPT[am.UHF][int(np.argmin(fg['rl'][am.UHF]))] / 1e6
        print('  %-50s' % name + ''.join('%7.2f /%+5.1f' % (a, c) for a, c in zip(rl, g)) +
              f'   {fg["rl_uhf"]:5.2f} ({worst_f:.0f})   {fg["rl_vhf"]:5.2f}')
        return rl, g, fg

    print('\nreturn loss at J1 / gain J1 -> tuner port [dB], S18 cut-out, final values (L9 13 nH), nominal parts:')
    print(hdr)
    row('rf.md 7.3 (85 mm link, 60 mm branch), lands only', link_mm=85.0, branch_mm=60.0)
    _, g0, _ = row(f'routed link {link}, branch {br[-1]}, lands only', link_mm=link, branch_mm=br[-1])
    _, g1, _ = row(f'routed link {link}, branch {br[-1]}, + island (V6)', link_mm=link, branch_mm=br[-1], Cisl=cis)
    row(f'routed link {link}, branch {br[0]}, + island (V6)', link_mm=link, branch_mm=br[0], Cisl=cis)
    row(f'link + LNA_OUT + C9 = {link + lout + 1.0:.1f}, branch {br[-1]}, + island', link_mm=link + lout + 1.0,
        branch_mm=br[-1], Cisl=cis)
    print('  gain change from the island [dB]:             ' + ''.join('%14.2f' % x for x in g1 - g0))

    print('\nminimum return loss 470-862 / 174-230 MHz against the island capacitance (routed link, final values):')
    for c in (0.0, cland + 1.0, cland + 1.6, cis, cland + 2.0, cis * 1.1, cis * 0.9):
        fg = am.figures(model, am.with_(case='S18', link_mm=link, Cisl=c, **fin))
        print(f'  star C {c if c else cland:6.3f} pF ({(c - cland) if c else 0.0:+.3f} over the lands): '
              f'{fg["rl_uhf"]:5.2f} / {fg["rl_vhf"]:5.2f}')

    print('\nminimum return loss 470-862 MHz against link length (final values, + island):')
    lks = [link - 5, link - 2.5, link, link + 2.5, link + 5, link + lout + 1.0]
    print('  link [mm]  ' + ''.join('%8.1f' % x for x in lks))
    print('  RL [dB]    ' + ''.join('%8.2f' % am.figures(model, am.with_(case='S18', link_mm=x, Cisl=cis, **fin))['rl_uhf']
                                     for x in lks))

    print('\nL9 (the first-article tuning part, same land) with the island: minimum return loss 470-862 / 174-230 MHz')
    for lk in (link, link + lout + 1.0):
        rows = []
        for l9 in (10.0, 11.0, 12.0, 13.0, 15.0):
            fg = am.figures(model, am.with_(case='S18', topo='B', L9=l9, link_mm=lk, Cisl=cis))
            rows.append(f'{l9:4.0f} nH {fg["rl_uhf"]:5.2f} / {fg["rl_vhf"]:5.2f}')
        print(f'  link {lk:5.1f} mm: ' + ';  '.join(rows))

    runs = 1000
    print(f'\ntolerance run as in rf.md 7.4 ({runs} runs, seed as antenna_match, link {link} +-5 mm; with the island '
          f'also Cisl +-10 %): minimum return loss [dB], worst / 5 % point / median')
    for name, kw in (('lands only', {}), (f'+ island {cis:.2f} pF', dict(Cisl=cis))):
        RL, G = am.tolerance(model, am.with_(case='S18', link_mm=link, **dict(fin, **kw)), n=runs)
        mu = RL[:, am.UHF].min(axis=1)
        mv = RL[:, am.VHF].min(axis=1)
        print(f'  {name:24s} 470-862 MHz {mu.min():5.2f} / {np.percentile(mu, 5):5.2f} / {np.median(mu):5.2f};  '
              f'174-230 MHz {mv.min():5.2f} / {np.percentile(mv, 5):5.2f} / {np.median(mv):5.2f};  runs below the S24 '
              f'gate (8 / 7 dB): {int((mu < 8).sum())} / {int((mv < 7).sum())}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else HERE.parent / 'standalone' / 'rf' / 'rf.kicad_pcb')
