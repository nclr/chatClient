"""Images of a board: kicad-cli pcb export pdf -> pdftoppm PNG (per layer and composite, whole
board or a zoom box), and kicad-cli pcb render for a 3D-style top view.

The PDF page is the board's A3 sheet with the board origin at the page origin, so a board box in
millimetres maps straight to pixels; boxes must lie inside 0..420 x 0..297 mm.
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

VIEWS = [                                   # name, layers (plotted in this order)
    ('L1_F.Cu', 'F.Cu,Edge.Cuts'),
    ('L2_In1.Cu', 'In1.Cu,Edge.Cuts'),
    ('L3_In2.Cu', 'In2.Cu,Edge.Cuts'),
    ('L4_B.Cu', 'B.Cu,Edge.Cuts'),
    ('top', 'F.Cu,F.Mask,F.SilkS,F.Fab,Edge.Cuts'),
    # "routes": tracks, pads and vias of L4 (blue) under L1 (red) with the zone fills REMOVED
    # (plotted from an unfilled temporary copy) - the view for judging routing
    ('routes', 'B.Cu,F.Cu,F.Fab,Edge.Cuts'),
]
UNFILLED_VIEWS = ('routes',)


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f'{" ".join(cmd)}\n{r.stdout}\n{r.stderr}')
    return r


def export_pdf(board_path, layers, pdf):
    _run(['kicad-cli', 'pcb', 'export', 'pdf', '--mode-single', '-l', layers, '-o', str(pdf), str(board_path)])


def pdf_to_png(pdf, png, box, dpi):
    """box: (x0, y0, x1, y1) mm on the page."""
    k = dpi / 25.4
    x, y = int(round(box[0] * k)), int(round(box[1] * k))
    w, h = int(round((box[2] - box[0]) * k)), int(round((box[3] - box[1]) * k))
    stem = Path(png).with_suffix('')
    _run(['pdftoppm', '-r', str(dpi), '-png', '-singlefile', '-x', str(max(x, 0)), '-y', str(max(y, 0)),
          '-W', str(w), '-H', str(h), str(pdf), str(stem)])
    return Path(png)


def render(board_path, outdir, box=None, tag=None, views=None, width_px=2400, max_dpi=2400, three_d=False):
    """Write <outdir>/<board>[_<tag>]_<view>.png for every view.  box: board mm (default: the
    Edge.Cuts bounding box grown by 2 mm).  Returns the list of files written."""
    board_path = Path(board_path)
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    if box is None:
        box = edge_box(board_path)
    dpi = int(min(max_dpi, max(72, round(width_px / ((box[2] - box[0]) / 25.4)))))
    out = []
    with tempfile.TemporaryDirectory(prefix='octopcb_render_') as tmp:
        unfilled = None
        for name, layers in (views or VIEWS):
            pdf = Path(tmp) / f'{name}.pdf'
            src = board_path
            if name in UNFILLED_VIEWS:
                if unfilled is None:
                    unfilled = _unfilled_copy(board_path, Path(tmp))
                src = unfilled
            export_pdf(src, layers, pdf)
            png = outdir / f"{board_path.stem}{'_' + tag if tag else ''}_{name}.png"
            pdf_to_png(pdf, png, box, dpi)
            out.append(png)
    if three_d:
        png = outdir / f'{board_path.stem}_3d_top.png'
        try:
            _run(['kicad-cli', 'pcb', 'render', '--side', 'top', '--background', 'opaque', '-w', '2400', '-h', '1350',
                  '-o', str(png), str(board_path)])
            out.append(png)
        except RuntimeError as e:
            print(f'  3D render failed: {str(e).splitlines()[-1] if str(e) else e}')
    return out


def _unfilled_copy(board_path, tmp):
    import pcbnew
    b = pcbnew.LoadBoard(str(board_path))
    for z in b.Zones():
        z.UnFill()
    for fp in b.GetFootprints():                  # small reference texts only clutter this view
        fp.Value().SetVisible(False)
    out = tmp / 'unfilled' / Path(board_path).name
    out.parent.mkdir()
    pcbnew.SaveBoard(str(out), b, True)
    return out


def edge_box(board_path, grow=2.0):
    import pcbnew
    b = pcbnew.LoadBoard(str(board_path))
    box = None
    for d in b.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            bb = d.GetBoundingBox()
            t = (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
            box = t if box is None else (min(box[0], t[0]), min(box[1], t[1]), max(box[2], t[2]), max(box[3], t[3]))
    if box is None:
        raise ValueError(f'{board_path}: no board outline')
    return (max(0.0, box[0] - grow), max(0.0, box[1] - grow), box[2] + grow, box[3] + grow)


def have_tools():
    return {t: shutil.which(t) is not None for t in ('kicad-cli', 'pdftoppm')}
