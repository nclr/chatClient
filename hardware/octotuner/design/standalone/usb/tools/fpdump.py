#!/usr/bin/env python3
"""Dump the geometry of KiCad footprints with pcbnew (every pad, courtyard / fab / silk extents, extra fields).

usage: fpdump.py <dir.pretty> <footprint name> [...]

Used for docs/footprints/usb.md: the "footprint" columns there are what KiCad itself loads from the
.kicad_mod files (stock or project), not numbers copied from a generator.
"""
import sys
import pcbnew

MM = 1e-6
CU = ('F.Cu', 'B.Cu', 'In1.Cu', 'In2.Cu', 'F.Mask', 'B.Mask', 'F.Paste', 'B.Paste')


def dump(lib, name, every=True):
    fp = pcbnew.FootprintLoad(lib, name)
    if fp is None:
        print(f'{lib}:{name}: NOT FOUND')
        return 1
    print(f'== {name}: {len(fp.Pads())} pad objects')
    for p in fp.Pads():
        ls = ','.join(l for l in (pcbnew.LayerName(i) for i in p.GetLayerSet().Seq()) if l in CU)
        d = p.GetDrillSize()
        dr = f' drill {d.x * MM:g}x{d.y * MM:g}' if d.x else ''
        att = {pcbnew.PAD_ATTRIB_SMD: 'smd', pcbnew.PAD_ATTRIB_PTH: 'pth', pcbnew.PAD_ATTRIB_NPTH: 'npth'}.get(p.GetAttribute(), '?')
        print(f'  pad "{p.GetNumber()}" {att} {p.ShowPadShape(pcbnew.F_Cu)} {p.GetSize().x * MM:g} x {p.GetSize().y * MM:g}{dr} '
              f'at ({p.GetPosition().x * MM:g}, {p.GetPosition().y * MM:g}) [{ls}]')
    for layer in ('F.Courtyard', 'F.Fab', 'F.Silkscreen', 'User.Comments', 'Edge.Cuts', 'User.Drawings'):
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
    sys.exit(max(dump(sys.argv[1], n) for n in sys.argv[2:]))
