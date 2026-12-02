#!/usr/bin/env python3
"""Dump the geometry of a KiCad footprint with pcbnew (pads, courtyard, fab outline, pin-1 marks).

usage: fpdump.py <dir.pretty> <footprint name> [...]

Used to fill the comparison tables in docs/footprints/tuner.md: the numbers printed here are
read back from the .kicad_mod as KiCad itself loads it, not copied from the generator.
"""
import sys
import pcbnew

MM = 1e-6


def dump(lib, name):
    fp = pcbnew.FootprintLoad(lib, name)
    if fp is None:
        print(f'{lib}:{name}: NOT FOUND')
        return 1
    print(f'== {lib}/{name}: {len(fp.Pads())} pads, attributes={fp.GetAttributes()}')
    rows = {}
    for p in fp.Pads():
        ls = [pcbnew.LayerName(l) for l in p.GetLayerSet().Seq()]
        ls = ','.join(l for l in ls if l in ('F.Cu', 'B.Cu', 'In1.Cu', 'In2.Cu', 'F.Mask', 'B.Mask', 'F.Paste', 'B.Paste'))
        key = (p.GetNumber(), p.ShowPadShape(pcbnew.F_Cu) if hasattr(p, 'ShowPadShape') else '',
               round(p.GetSize().x * MM, 4), round(p.GetSize().y * MM, 4), round(p.GetDrillSize().x * MM, 3), ls)
        rows.setdefault(key, []).append((round(p.GetPosition().x * MM, 4), round(p.GetPosition().y * MM, 4)))
    for (num, shape, sx, sy, drill, ls), pos in sorted(rows.items(), key=lambda kv: (len(kv[0][0]) or 9, kv[0][0].zfill(4))):
        d = f' drill {drill}' if drill else ''
        ps = ' '.join(f'({x:g},{y:g})' for x, y in pos[:6]) + (' ...' if len(pos) > 6 else '')
        print(f'  pad "{num}" {shape} {sx:g} x {sy:g}{d} [{ls}] x{len(pos)} at {ps}')
    for layer in ('F.Courtyard', 'F.Fab', 'F.Silkscreen', 'User.Comments'):
        xs, ys, n = [], [], 0
        for g in fp.GraphicalItems():
            if g.GetLayerName() != layer or g.GetClass() != 'PCB_SHAPE':
                continue
            n += 1
            shape = g.ShowShape()
            if shape == 'Polygon':
                o = g.GetPolyShape().Outline(0)
                pts = [o.CPoint(i) for i in range(o.PointCount())]
            elif shape == 'Circle':
                c, r = g.GetCenter(), g.GetRadius()
                pts = [pcbnew.VECTOR2I(c.x - r, c.y - r), pcbnew.VECTOR2I(c.x + r, c.y + r)]
            else:
                pts = [g.GetStart(), g.GetEnd()]
            xs += [q.x * MM for q in pts]
            ys += [q.y * MM for q in pts]
        if n:
            print(f'  {layer}: {n} shapes, extent x {min(xs):.3f}..{max(xs):.3f}  y {min(ys):.3f}..{max(ys):.3f}')
    for fld in fp.GetFields():
        if fld.GetName() not in ('Reference', 'Value', 'Footprint', 'Datasheet', 'Description'):
            print(f'  field {fld.GetName()} = {fld.GetText()}')
    return 0


if __name__ == '__main__':
    lib = sys.argv[1]
    sys.exit(max(dump(lib, n) for n in sys.argv[2:]))
