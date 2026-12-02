"""Re-run of the antenna-side match model (design/standalone/rf/tools/antenna_match.py, rf.md section 7) with the
lengths of the routed rf block (ruling S25: "after routing, antenna_match.py is re-run with the routed length").

    cd design/pcb && python3 blocks/rf_match.py [standalone/rf/rf.kicad_pcb]

The model is imported, not modified, and its own output file is not touched (this script prints only).  Inputs
taken from the board: the routed centre-line length of RF_LINK50 (C9 pad 2 to L6 pad 1) and of LNA_OUT (U1 pin 3 to
C9 pad 1), the shortest and longest branch RF_T1..8.  The model puts C9 at the LNA (LNA_OUT = 0 mm), so the
50 ohm length the LNA really sees is LNA_OUT + C9 + RF_LINK50; both are reported.
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pcbnew

HERE = Path(__file__).resolve().parent
AM = HERE.parents[1] / 'standalone' / 'rf' / 'tools' / 'antenna_match.py'


def routed(path):
    b = pcbnew.LoadBoard(str(path))
    L = {}
    for t in b.GetTracks():
        if t.GetClass() in ('PCB_TRACK', 'PCB_ARC'):
            n = str(t.GetNetname())
            L[n] = L.get(n, 0.0) + pcbnew.ToMM(t.GetLength())
    return L


def main(path):
    spec = importlib.util.spec_from_file_location('antenna_match', AM)
    am = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(am)
    L = routed(path)
    link = round(L['/RF/RF_LINK50'], 1)
    lout = round(L['/RF/LNA_OUT'], 1)
    br = sorted(round(L[f'RF_T{k}'], 1) for k in range(1, 9))
    print(f'board {path}')
    print(f'routed: RF_LINK50 {link} mm, LNA_OUT {lout} mm (C9 adds about 1.0 mm), branches {br[0]} to {br[-1]} mm')
    tab = am.fringe_table(False, log=lambda *a: None)
    model = am.Model(am.Lands(tab))
    fin = dict(am.FINAL)
    cases = [('rf.md 7.3 (85 mm link, 60 mm branch)', 85.0, 60.0),
             (f'as routed: link {link}, branch {br[-1]} (longest)', link, br[-1]),
             (f'as routed: link {link}, branch {br[0]} (shortest)', link, br[0]),
             (f'link + LNA_OUT + C9 = {link + lout + 1.0:.1f}, branch {br[-1]}', link + lout + 1.0, br[-1])]
    f = am.F_REP
    print('\nreturn loss at J1 / gain J1 -> tuner port [dB], S18 cut-out, final values (L9 13 nH), nominal parts:')
    print('  %-48s' % 'f [MHz]' + ''.join('%14.0f' % (x / 1e6) for x in f) + '   min 470-862   min 174-230')
    for name, lk, bm in cases:
        p = am.with_(case='S18', link_mm=lk, branch_mm=bm, **fin)
        rl, g = model.rl_gain(f, p)
        fg = am.figures(model, p)
        worst_f = am.F_OPT[am.UHF][int(np.argmin(fg['rl'][am.UHF]))] / 1e6
        print('  %-48s' % name + ''.join('%7.1f /%+5.1f' % (a, b) for a, b in zip(rl, g)) +
              f'   {fg["rl_uhf"]:5.2f} ({worst_f:.0f})   {fg["rl_vhf"]:5.2f}')
    print('\nminimum return loss 470-862 MHz against link length (final values):')
    lks = [link - 5, link - 2.5, link, link + 2.5, link + 5, link + lout + 1.0]
    print('  link [mm]  ' + ''.join('%8.1f' % x for x in lks))
    print('  RL [dB]    ' + ''.join('%8.2f' % am.figures(model, am.with_(case='S18', link_mm=x, **fin))['rl_uhf']
                                     for x in lks))
    print('\nL9 (the first-article tuning part, same land) at the routed length: minimum return loss 470-862 / 174-230 MHz')
    for lk in (link, link + lout + 1.0):
        row = []
        for l9 in (10.0, 11.0, 12.0, 13.0, 15.0):
            fg = am.figures(model, am.with_(case='S18', topo='B', L9=l9, link_mm=lk))
            row.append(f'{l9:4.0f} nH {fg["rl_uhf"]:5.2f} / {fg["rl_vhf"]:5.2f}')
        print(f'  link {lk:5.1f} mm: ' + ';  '.join(row))
    runs = 1000
    RL, G = am.tolerance(model, am.with_(case='S18', link_mm=link, **fin), n=runs)
    mu = RL[:, am.UHF].min(axis=1)
    mv = RL[:, am.VHF].min(axis=1)
    print(f'\ntolerance run as in rf.md 7.4 ({runs} runs, link {link} +-5 mm): minimum return loss 470-862 MHz worst '
          f'{mu.min():.2f} dB, 5 % point {np.percentile(mu, 5):.2f}, median {np.median(mu):.2f}; 174-230 MHz worst '
          f'{mv.min():.2f}, 5 % point {np.percentile(mv, 5):.2f}, median {np.median(mv):.2f}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else HERE.parent / 'standalone' / 'rf' / 'rf.kicad_pcb')
