#!/usr/bin/env python3
"""Dump the geometry of KiCad footprints as pcbnew loads them (pads with their real bounding box and
copper area, courtyard / fab / silk extents, hidden fields).

usage: fpdump.py <dir.pretty> <footprint name> [...]
       fpdump.py <lib nickname>:<footprint name> [...]      nickname = stock library or octo_power

Used to fill the comparison tables of docs/footprints/power.md: every "footprint" figure there is read
back from the .kicad_mod through pcbnew by this script, not copied from the generator.
"""
import sys
from pathlib import Path
import pcbnew

MM = 1e-6
STOCK = Path('/usr/share/kicad/footprints')
PROJECT_LIB = Path(__file__).resolve().parents[4] / 'lib'
CU = ('F.Cu', 'B.Cu', 'In1.Cu', 'In2.Cu', 'F.Mask', 'B.Mask', 'F.Paste', 'B.Paste')


def libdir(nick):
    p = PROJECT_LIB / f'{nick}.pretty'
    return str(p if p.is_dir() else STOCK / f'{nick}.pretty')


def dump(lib, name):
    fp = pcbnew.FootprintLoad(lib, name)
    if fp is None:
        print(f'{lib}:{name}: NOT FOUND')
        return 1
    print(f'== {Path(lib).name}/{name}: {len(fp.Pads())} pad objects, attributes={fp.GetAttributes()}')
    for p in sorted(fp.Pads(), key=lambda q: (q.GetNumber() == '', q.GetNumber().zfill(4), q.GetPosition().x, q.GetPosition().y)):
        ls = ','.join(l for l in (pcbnew.LayerName(i) for i in p.GetLayerSet().Seq()) if l in CU)
        lay = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else (pcbnew.F_Paste if p.IsOnLayer(pcbnew.F_Paste) else pcbnew.F_Mask)
        poly = pcbnew.SHAPE_POLY_SET()
        p.TransformShapeToPolygon(poly, lay, 0, 2000, pcbnew.ERROR_INSIDE)
        bb = poly.BBox()
        area = poly.Area() * MM * MM
        drill = p.GetDrillSize()
        d = ''
        if drill.x:
            d = f' drill {drill.x * MM:g}' + (f'x{drill.y * MM:g}' if drill.y != drill.x else '')
            d += ' NPTH' if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else ''
        print(f'  pad "{p.GetNumber()}" {p.ShowPadShape(lay)} at ({p.GetPosition().x * MM:g},{p.GetPosition().y * MM:g}) '
              f'size {p.GetSize(lay).x * MM:g} x {p.GetSize(lay).y * MM:g}{d} '
              f'bbox x {bb.GetLeft() * MM:.3f}..{bb.GetRight() * MM:.3f} y {bb.GetTop() * MM:.3f}..{bb.GetBottom() * MM:.3f} '
              f'area {area:.4f} mm2 [{ls}]')
    for layer in ('F.Courtyard', 'F.Fab', 'F.Silkscreen', 'User.Comments', 'Dwgs.User'):
        xs, ys, n = [], [], 0
        for g in fp.GraphicalItems():
            if g.GetLayerName() != layer or g.GetClass() != 'PCB_SHAPE':
                continue
            n += 1
            bb = g.GetBoundingBox()
            xs += [bb.GetLeft() * MM, bb.GetRight() * MM]
            ys += [bb.GetTop() * MM, bb.GetBottom() * MM]
        if n:
            print(f'  {layer}: {n} shapes, extent x {min(xs):.3f}..{max(xs):.3f}  y {min(ys):.3f}..{max(ys):.3f} (incl. line width)')
    for fld in fp.GetFields():
        if fld.GetName() not in ('Reference', 'Value', 'Footprint', 'Datasheet', 'Description'):
            print(f'  field {fld.GetName()} = {fld.GetText()}')
    print(f'  descr: {fp.GetLibDescription()}')
    return 0


if __name__ == '__main__':
    args = sys.argv[1:]
    rc = 0
    if args and ':' in args[0]:
        for a in args:
            nick, name = a.split(':', 1)
            rc |= dump(libdir(nick), name)
    else:
        for n in args[1:]:
            rc |= dump(args[0], n)
    sys.exit(rc)
