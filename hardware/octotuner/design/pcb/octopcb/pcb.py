"""Board: a pcbnew.BOARD generated from the schematic netlist, plus the bookkeeping the block
contexts and the router need (footprints by reference, nets by name, net classes as KiCad
resolved them).

All public coordinates are millimetres in BOARD coordinates here (x right, y down, origin at the
top-left board corner).  Block-local coordinates live in ctx.Block.
"""
import re
import zlib
from pathlib import Path

import pcbnew

from . import rules
from .netlist import Netlist

TO_MM = pcbnew.ToMM


def FROM_MM(mm):
    """Millimetres -> internal units (nm), ROUNDED to the nearest nm.  pcbnew.FromMM truncates
    (int(mm * 1e6)): about 1 % of the coordinates on a 0.05 mm grid came out 1 nm short (133.2 ->
    133.199999), which made instances of one block differ by 1 nm from each other and let the
    router find different solutions for two cells.  Use this function everywhere."""
    return int(round(float(mm) * 1e6))


def V(x, y):
    return pcbnew.VECTOR2I(FROM_MM(float(x)), FROM_MM(float(y)))


def seed_uuids(tag):
    """Make every KIID created from now on reproducible.  Each build stage uses its own tag so
    that a later stage never repeats the UUIDs of an earlier one."""
    pcbnew.KIID.SeedGenerator(zlib.crc32(tag.encode()) & 0x7FFFFFFF)


def natural(ref):
    m = re.match(r'([A-Za-z#]+)(\d+)', ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


class Board:
    def __init__(self, path, board, netlist):
        self.path = Path(path)
        self.b = board
        self.netlist = netlist
        self.fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
        self._nets = {}
        self._cls = {}
        self.placed = {}                     # ref -> block name (who placed it)
        self.blocks = []                     # Block contexts in creation order
        self.log = []                        # free-form notes of primitives (skipped vias ...)
        self._escape_refs = None             # ICs with a pad on an RF75 / RF50 / USB90 net (ruling L3)
        self._escape_cache = {}              # (ref, inset, position, orientation) -> SHAPE_POLY_SET

    # ------------------------------------------------------------------ creation / load / save
    @classmethod
    def create(cls, path, netlist=None, refs=None, park=True, seed='new'):
        """New board from the netlist.  ``refs``: subset of references (standalone boards); None =
        all.  Writes <name>.kicad_pro (merged) and <name>.kicad_dru next to the board."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        netlist = netlist or Netlist(rules.NETLIST)
        rules.write_project(path.with_suffix('.kicad_pro'))
        rules.write_dru(path.with_suffix('.kicad_dru'))
        path.write_text(rules.template_pcb())
        _IO.clear()                          # cold library readers: the same UUID sequence on every build
        seed_uuids(f'{seed}:{path.stem}')
        b = pcbnew.LoadBoard(str(path))
        want = list(netlist.comps) if refs is None else [r for r in netlist.comps if r in set(refs)]
        missing = set(refs or []) - set(netlist.comps)
        if missing:
            raise KeyError(f'references not in the netlist: {sorted(missing)}')
        netnames = set()
        for r in want:
            netnames.update(netlist.comps[r].pins.values())
        for name in netlist.nets:            # netlist order: deterministic net codes
            if name in netnames:
                b.Add(pcbnew.NETINFO_ITEM(b, name))
        nets = b.GetNetsByName()
        widened = []                         # (ref, strokes) widened to rules.SILK_MIN_W (ruling V11)
        for r in want:
            c = netlist.comps[r]
            if c.exclude_from_board:
                continue
            fp = _load_footprint(c)
            _dress_footprint(fp, c, nets)
            n = widen_silk(fp)
            if n:
                widened.append((r, n))
            b.Add(fp)
        b.SynchronizeNetsAndNetClasses(True)
        self = cls(path, b, netlist)
        if widened:
            self.log.append(f'V11: {sum(n for _, n in widened)} silkscreen stroke(s) below {rules.SILK_MIN_W} mm in '
                            f'{len(widened)} footprint(s) widened to {rules.SILK_MIN_W} mm (ruling V11)')
        if park:
            self.park()
        return self

    @classmethod
    def load(cls, path, seed='load'):
        path = Path(path)
        seed_uuids(f'{seed}:{path.stem}')
        b = pcbnew.LoadBoard(str(path))
        return cls(path, b, Netlist(rules.NETLIST))

    def save(self, path=None):
        path = Path(path or self.path)
        self.b.BuildConnectivity()
        pcbnew.SaveBoard(str(path), self.b, True)            # True: never touch the project file
        return path

    # ------------------------------------------------------------------ pin-escape areas (rulings L3, B1)
    # The rule file waives the track-to-track rules of RF75 / USB90 tracks only towards copper of
    # another net (track or via) that lies entirely inside a rule area named ESCAPE_<ref>
    # (B.enclosedByArea('ESCAPE_*')), and only for a controlled track that touches one.  Such an area
    # is the courtyard of an IC (reference U...) that has a pad on an RF75, RF50 or USB90 net, GROWN
    # BY rules.ESCAPE_GROW = 1.0 mm (ruling B1; round corners), on F.Cu, with no restriction of its
    # own.  The toolkit writes them (finish(), from the courtyards as placed); block code never draws
    # them.  KiCad 9.0.9 has no "enclosed by courtyard" function and intersectsCourtyard() is true for
    # a track that merely pokes into a courtyard: it hid violations outside the courtyard in the test
    # of README section 6.
    def escape_refs(self):
        """References of the ICs whose courtyard is a pin-escape area (whether placed or not)."""
        if self._escape_refs is None:
            out = set()
            for ref, fp in self.fps.items():
                if not re.fullmatch(r'U\d+', ref):
                    continue
                for p in fp.Pads():
                    n = str(p.GetNetname())
                    if n and self.netclass(n) in rules.ESCAPE_CLASSES:
                        out.add(ref)
                        break
            self._escape_refs = out
        return self._escape_refs

    def escape_courtyards(self, inset=0.0):
        """{ref: SHAPE_POLY_SET} of the pin-escape zones in force on this board (BOARD nm): the
        courtyard of every escape IC that a block placed or that already has its ESCAPE_ area
        (loaded boards), grown by rules.ESCAPE_GROW (ruling B1, round corners), then shrunk by
        ``inset`` mm (round corners).  inset = 0 is the rule area itself; the track cutter and the
        router ask for the zone shrunk by half a track width + ESCAPE_MARGIN."""
        have = {str(z.GetZoneName())[len(rules.ESCAPE_PREFIX):] for z in self.b.Zones()
                if z.GetIsRuleArea() and str(z.GetZoneName()).startswith(rules.ESCAPE_PREFIX)}
        out = {}
        for ref in sorted(self.escape_refs()):
            if ref not in self.placed and ref not in have:
                continue
            fp = self.fps[ref]
            pos = fp.GetPosition()
            key = (ref, round(inset, 4), pos.x, pos.y, round(fp.GetOrientationDegrees(), 4))
            ps = self._escape_cache.get(key)
            if ps is None:
                if inset > 0:
                    # derived from the zone polygon itself, so that the cut lies inside the rule area
                    ps = pcbnew.SHAPE_POLY_SET(self.escape_courtyards(0.0).get(ref, pcbnew.SHAPE_POLY_SET()))
                    if ps.OutlineCount():
                        ps.Deflate(FROM_MM(inset), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, FROM_MM(0.002))
                else:
                    fp.BuildCourtyardCaches()
                    ps = pcbnew.SHAPE_POLY_SET(fp.GetCourtyard(pcbnew.F_CrtYd))
                    if ps.OutlineCount() and rules.ESCAPE_GROW > 0:
                        # the Minkowski sum: straight edges moved out by 1.0 mm, corners rounded
                        # (arc approximation error at most 0.005 mm)
                        ps.Inflate(FROM_MM(rules.ESCAPE_GROW), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS,
                                   FROM_MM(0.005))
                        ps.Simplify()
                self._escape_cache[key] = ps
            if ps.OutlineCount():
                out[ref] = ps
        return out

    def courtyard(self, ref):
        """Front courtyard of a footprint as placed (SHAPE_POLY_SET, BOARD nm)."""
        fp = self.fps[ref]
        fp.BuildCourtyardCaches()
        return pcbnew.SHAPE_POLY_SET(fp.GetCourtyard(pcbnew.F_CrtYd))

    def add_escape_areas(self):
        """Write (or re-shape) the ESCAPE_<ref> rule area of every placed escape IC.  Returns the
        references."""
        zones = {str(z.GetZoneName()): z for z in self.b.Zones() if z.GetIsRuleArea()}
        done = []
        for ref, cy in self.escape_courtyards().items():
            if ref not in self.placed:
                continue
            name = rules.ESCAPE_PREFIX + ref
            z = zones.get(name)
            if z is None:
                z = pcbnew.ZONE(self.b)
                z.SetIsRuleArea(True)
                ls = pcbnew.LSET()
                ls.AddLayer(pcbnew.F_Cu)
                z.SetLayerSet(ls)
                for f in ('SetDoNotAllowTracks', 'SetDoNotAllowVias', 'SetDoNotAllowCopperPour',
                          'SetDoNotAllowPads', 'SetDoNotAllowFootprints'):
                    getattr(z, f)(False)
                z.SetZoneName(name)
                self.b.Add(z)
            o = z.Outline()
            o.RemoveAllContours()
            src = cy.Outline(0)
            o.NewOutline()
            for i in range(src.PointCount()):
                q = src.CPoint(i)
                o.Append(q.x, q.y)
            z.SetHatchStyle(pcbnew.ZONE_BORDER_DISPLAY_STYLE_NO_HATCH)
            done.append(ref)
        return done

    # ------------------------------------------------------------------ nets
    def net(self, name):
        n = self._nets.get(name)
        if n is None:
            n = self.b.FindNet(name)
            if n is None:
                if name not in self.netlist.nets:
                    raise KeyError(f'net "{name}" is not in the netlist')
                # a netlist net none of whose pads is on this (standalone) board: e.g. a plane
                n = pcbnew.NETINFO_ITEM(self.b, name)
                self.b.Add(n)
                self.b.SynchronizeNetsAndNetClasses(True)
            self._nets[name] = n
        return n

    def has_net(self, name):
        return self.b.FindNet(name) is not None

    def netclass(self, name):
        """Effective net class name as resolved by KiCad from the project patterns."""
        c = self._cls.get(name)
        if c is None:
            c = self._cls[name] = str(self.net(name).GetNetClassName())
        return c

    def class_param(self, net, key):
        cls = self.netclass(net)
        return rules.CLASS.get(cls, rules.CLASS['Default'])[key]

    def clearance(self, net):
        return self.class_param(net, 'clearance')

    def track_width(self, net):
        return self.class_param(net, 'track_width')

    def fp(self, ref):
        try:
            return self.fps[ref]
        except KeyError:
            raise KeyError(f'footprint {ref} is not on this board') from None

    # ------------------------------------------------------------------ parking
    def park(self, refs=None, x0=0.0, y0=None, width=240.0, gap=0.6):
        """Park footprints off-board (below the outline) in one labelled group per sheet, sorted
        by reference, shelf-packed.  Called by create(); layout moves the parts it places."""
        refs = list(self.fps) if refs is None else list(refs)
        if y0 is None:
            y0 = 115.0
        groups = {}
        for r in refs:
            c = self.netlist.comps.get(r)
            groups.setdefault(c.sheet if c else '/', []).append(r)
        y = y0
        for sheet in sorted(groups):
            lab = pcbnew.PCB_TEXT(self.b)
            lab.SetText(f'parked: sheet {sheet}')
            lab.SetLayer(pcbnew.Cmts_User)
            lab.SetTextSize(pcbnew.VECTOR2I(FROM_MM(1.5), FROM_MM(1.5)))
            lab.SetTextThickness(FROM_MM(0.2))
            lab.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
            lab.SetPosition(V(x0, y + 1.0))
            self.b.Add(lab)
            y += 3.0
            x, rowh = x0, 0.0
            for r in sorted(groups[sheet], key=natural):
                fp = self.fps[r]
                bb = fp.GetBoundingBox(False)
                w, h = TO_MM(bb.GetWidth()), TO_MM(bb.GetHeight())
                if x + w > x0 + width and x > x0:
                    x, y, rowh = x0, y + rowh + gap, 0.0
                # put the bbox corner at (x, y)
                pos = fp.GetPosition()
                dx = FROM_MM(x) - bb.GetLeft()
                dy = FROM_MM(y) - bb.GetTop()
                g = FROM_MM(0.05)
                fp.SetPosition(pcbnew.VECTOR2I(int(round((pos.x + dx) / g)) * g + g,
                                               int(round((pos.y + dy) / g)) * g + g))
                x += w + gap
                rowh = max(rowh, h)
            y += rowh + 2.0
        return y

    def unplaced(self):
        return sorted((r for r in self.fps if r not in self.placed), key=natural)

    # ------------------------------------------------------------------ zones
    def fill(self):
        self.b.BuildConnectivity()
        filler = pcbnew.ZONE_FILLER(self.b)
        zones = self.b.Zones()
        ok = filler.Fill(zones)
        self.b.BuildConnectivity()
        return ok

    def unfill(self):
        for z in self.b.Zones():
            z.UnFill()

    # ------------------------------------------------------------------ board-level drawing (board mm)
    def edge_line(self, a, b, width=0.05):
        s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(*a))
        s.SetEnd(V(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(FROM_MM(width))
        self.b.Add(s)
        return s

    def edge_arc(self, start, mid, end, width=0.05):
        s = pcbnew.PCB_SHAPE(self.b, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(V(*start), V(*mid), V(*end))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(FROM_MM(width))
        self.b.Add(s)
        return s

    def outline_rect(self, x0, y0, x1, y1, radius=0.0):
        """Closed outline on Edge.Cuts, optionally with rounded corners."""
        r = radius
        if r <= 0:
            pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            for a, b in zip(pts, pts[1:] + pts[:1]):
                self.edge_line(a, b)
            return
        k = r * (1 - 2 ** -0.5)
        self.edge_line((x0 + r, y0), (x1 - r, y0))
        self.edge_arc((x1 - r, y0), (x1 - k, y0 + k), (x1, y0 + r))
        self.edge_line((x1, y0 + r), (x1, y1 - r))
        self.edge_arc((x1, y1 - r), (x1 - k, y1 - k), (x1 - r, y1))
        self.edge_line((x1 - r, y1), (x0 + r, y1))
        self.edge_arc((x0 + r, y1), (x0 + k, y1 - k), (x0, y1 - r))
        self.edge_line((x0, y1 - r), (x0, y0 + r))
        self.edge_arc((x0, y0 + r), (x0 + k, y0 + k), (x0 + r, y0))

    def edge_bbox(self):
        """(x0, y0, x1, y1) of everything on Edge.Cuts, or None."""
        box = None
        for d in self.b.GetDrawings():
            if d.GetLayer() == pcbnew.Edge_Cuts:
                bb = d.GetBoundingBox()
                t = (TO_MM(bb.GetLeft()), TO_MM(bb.GetTop()), TO_MM(bb.GetRight()), TO_MM(bb.GetBottom()))
                box = t if box is None else (min(box[0], t[0]), min(box[1], t[1]),
                                             max(box[2], t[2]), max(box[3], t[3]))
        return box


# ---------------------------------------------------------------------- footprint from library
def _lib_dir(lib):
    p = rules.LIB / f'{lib}.pretty'
    if p.is_dir():
        return p
    p = rules.STOCK_FP / f'{lib}.pretty'
    if p.is_dir():
        return p
    raise FileNotFoundError(f'footprint library "{lib}" not found in lib/ or the stock libraries')


_IO = {}


def _load_footprint(c):
    """One reader per library: a fresh plugin per call re-scans the whole .pretty directory
    (26 ms per footprint, 25 s for the board); a kept plugin caches it."""
    d = str(_lib_dir(c.lib))
    io = _IO.get(d)
    if io is None:
        io = _IO[d] = pcbnew.PCB_IO_KICAD_SEXPR()
    fp = io.FootprintLoad(d, c.fpname)
    if fp is None:
        raise FileNotFoundError(f'{c.ref}: footprint {c.footprint} not found')
    return fp


def _set_field(fp, name, text, visible=False):
    if fp.HasFieldByName(name):
        f = fp.GetFieldByName(name)
        f.SetText(text)
    else:
        f = pcbnew.PCB_FIELD(fp, fp.GetNextFieldId() if hasattr(fp, 'GetNextFieldId') else 0, name)
        f.SetText(text)
        f.SetLayer(pcbnew.F_Fab)
        f.SetVisible(visible)
        f.SetPosition(fp.GetPosition())
        f.SetTextSize(pcbnew.VECTOR2I(FROM_MM(1.0), FROM_MM(1.0)))
        f.SetTextThickness(FROM_MM(0.15))
        fp.Add(f)
    return f


def widen_silk(fp):
    """Ruling V11: JLCPCB prints no silkscreen stroke below 0.15 mm, and the KiCad libraries draw footprint
    outlines at 0.12 mm.  Every stroke of a footprint on F.SilkS / B.SilkS (line, arc, circle, rectangle,
    polygon outline) below rules.SILK_MIN_W is set to it when the footprint is loaded; a filled shape
    without a stroke is a printed area and stays as it is; texts are left alone (the rule file's
    "JLC silkscreen text" / board text minimum 0.15 mm already holds them).  The board copy then differs
    from the library in stroke width only.  DRC effect, measured on the full board with kicad-cli 9.0.9:
    no lib_footprint_mismatch warning for the widened footprints (its footprint comparison does not flag a
    stroke width; ruling V11 would accept them as a class), but 29 more silk_overlap warnings, because the
    outlines of neighbouring 0402 / 0603 parts come 0.03 mm closer (47 -> 76).  "build stats" checks the
    result (vchecks.silk_strokes).  Returns the number of strokes widened."""
    wmin = FROM_MM(rules.SILK_MIN_W)
    n = 0
    for g in fp.GraphicalItems():
        if g.GetClass() != 'PCB_SHAPE' or g.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            continue
        w = g.GetWidth()
        if w >= wmin or (w <= 0 and g.IsFilled()):
            continue
        g.SetWidth(wmin)
        n += 1
    return n


def _dress_footprint(fp, c, nets):
    fp.SetReference(c.ref)
    fp.SetValue(c.value)
    fp.SetFPIDAsString(c.footprint)
    fp.SetPath(pcbnew.KIID_PATH(c.path))
    fp.SetSheetname(c.sheet)
    fp.SetSheetfile(c.sheetfile)
    if c.datasheet:
        _set_field(fp, 'Datasheet', c.datasheet)
    if c.description:
        _set_field(fp, 'Description', c.description)
    for k, v in c.fields.items():
        if k in ('Reference', 'Value'):
            continue
        _set_field(fp, k, v)
    attr = fp.GetAttributes()
    if c.dnp:
        attr |= pcbnew.FP_DNP | pcbnew.FP_EXCLUDE_FROM_POS_FILES
    if c.exclude_from_bom:
        attr |= pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES
    fp.SetAttributes(attr)
    for pad in fp.Pads():
        num = str(pad.GetNumber())
        net = c.pins.get(num)
        if net is not None and num != '':
            pad.SetNet(nets[net])
            pf = c.pinfunc.get(num)
            if pf:
                pad.SetPinFunction(pf[0])
                pad.SetPinType(pf[1])
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
