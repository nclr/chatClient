"""Circuit description model: Design -> Sheet -> Part / ports / child sheet instances."""
import re
import uuid
from pathlib import Path

from . import catalog as _catalog
from .symlib import Libs, LibError

NC = '__NC__'                       # marker: pin deliberately not connected
PROJECT_LIBS = ('octo_tuner', 'octo_rf', 'octo_usb', 'octo_power')
PWR_LIB = 'octo_pwr'                # generated power symbols for non-stock rail names
_NS = uuid.UUID('6f63746f-7475-6e65-7200-000000000001')
_REF = re.compile(r'^([A-Za-z_#]+)(\d+)$')
_NET = re.compile(r'^[^\s"\'/\\(){}$]+$|^~\{[^\s{}$]+\}$')
SHEETVAR = '${SHEETNAME}'           # KiCad text variable: expands to the sheet instance name
PORT_DIRS = ('input', 'output', 'bidirectional', 'tri_state', 'passive')


class ModelError(Exception):
    pass


def uid(*key):
    """Deterministic UUID from a key tuple (stable across regenerations)."""
    return str(uuid.uuid5(_NS, '/'.join(str(k) for k in key)))


def natural(s):
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', str(s))]


class Part:
    """One component.  Pins are addressed by pin NUMBER (as in the symbol / datasheet)."""

    def __init__(self, sheet, ref, key, entry, sym, value, footprint, dnp, fields, orient, rot):
        self.sheet, self.ref, self.key, self.entry, self.sym = sheet, ref, key, entry, sym
        self.value = entry['value'] if value is None else value
        self.footprint = entry['footprint'] if footprint is None else footprint
        self.dnp = entry['dnp_default'] if dnp is None else bool(dnp)
        self.lcsc, self.mpn = entry['lcsc'], entry['mpn']
        self.bom = entry.get('bom', True)        # False: no BOM line (mounting hole, fiducial, ...)
        self.fields = {'LCSC': self.lcsc, 'MPN': self.mpn}
        if entry.get('manufacturer'):
            self.fields['Manufacturer'] = entry['manufacturer']
        self.fields.update(entry.get('fields') or {})
        self.fields.update(fields or {})
        self.orient, self.rot = orient, rot
        self.conn = {}                 # pin number -> net name or NC
        self.special = None            # 'flag' for PWR_FLAG helper parts

    # -- pin access ---------------------------------------------------------
    def _num(self, num, name=None):
        num = str(num)
        if name is None and '/' in num:
            num, name = num.split('/', 1)
        if num not in self.sym.by_number:
            raise ModelError(f'{self.sheet.name}:{self.ref}: symbol {self.sym.lib_id} has no pin '
                             f'number "{num}" (has: {", ".join(sorted(self.sym.by_number, key=natural))})')
        if name is not None:
            actual = {p.name for p in self.sym.by_number[num]}
            if name not in actual:
                raise ModelError(f'{self.sheet.name}:{self.ref}: pin {num} is named '
                                 f'"{"/".join(sorted(actual))}" in {self.sym.lib_id}, not "{name}"')
        return num

    def pin(self, num, net, name=None):
        """Connect pin ``num`` to ``net``.  ``name`` (or the form "num/name") asserts the pin name."""
        num = self._num(num, name)
        if net is not NC:
            self.sheet._check_net(net)
        if num in self.conn and self.conn[num] != net:
            raise ModelError(f'{self.sheet.name}:{self.ref}: pin {num} already assigned to '
                             f'{self.conn[num]!r}, cannot reassign to {net!r}')
        self.conn[num] = net
        return self

    def pins(self, mapping):
        """Connect many pins: {number | "number/name": net | NC}."""
        for num, net in mapping.items():
            self.pin(num, net)
        return self

    def nc(self, *nums):
        """Mark pins as deliberately unconnected (no-connect flag)."""
        for n in nums:
            self.pin(n, NC)
        return self

    def pin_name(self, num):
        return self.sym.by_number[self._num(num)][0].name

    def nums(self, name):
        """All pin numbers whose pin name is ``name`` (natural order)."""
        out = sorted({p.number for p in self.sym.pins if p.name == name}, key=natural)
        if not out:
            raise ModelError(f'{self.sheet.name}:{self.ref}: no pin named "{name}" in {self.sym.lib_id}')
        return out

    def all(self, name, net):
        """Connect every pin called ``name`` to ``net``."""
        for n in self.nums(name):
            self.pin(n, net)
        return self

    # -- derived ------------------------------------------------------------
    def groups(self, unit):
        """Pins of a unit grouped by position (stacked pins are one electrical point).
        Returns [(pins, net|NC)] and raises on unassigned / conflicting pins."""
        by_pos = {}
        for p in self.sym.unit_pins(unit):
            by_pos.setdefault((p.x, p.y), []).append(p)
        out = []
        for pins in by_pos.values():
            nets = {self.conn[p.number] for p in pins if p.number in self.conn}
            who = f'{self.sheet.name}:{self.ref} pin(s) {",".join(p.number + "/" + p.name for p in pins)}'
            if not nets and all(p.etype == 'no_connect' for p in pins):
                nets = {NC}                    # pins of electrical type "no_connect" default to NC
            if not nets:
                raise ModelError(f'{who}: not assigned (connect it or mark it with .nc())')
            if len(nets) > 1:
                raise ModelError(f'{who}: stacked pins share one point but were given {sorted(map(str, nets))}')
            out.append((pins, nets.pop()))
        return out

    def flat_pins(self):
        """[(pin number, net|NC)] for every pin of every unit (stacked pins expanded)."""
        res = {}
        for u in self.sym.units:
            for pins, net in self.groups(u):
                for p in pins:
                    if res.setdefault(p.number, net) != net:
                        raise ModelError(f'{self.sheet.name}:{self.ref}: pin number {p.number} appears '
                                         f'in several places with different nets')
        return sorted(res.items(), key=lambda kv: natural(kv[0]))


class Block:
    def __init__(self, title, col_height, new_row, strip_width):
        self.title, self.col_height, self.new_row, self.strip_width = title, col_height, new_row, strip_width
        self.items = []                # Part | Note | SheetInst, in declaration order


class Note:
    def __init__(self, text, size):
        self.text, self.size = text, size


class SheetInst:
    def __init__(self, parent, sheet, name, ref_offset, ports):
        self.parent, self.sheet, self.name, self.ref_offset, self.ports = parent, sheet, name, ref_offset, ports
        self.uuid = uid(parent.name, 'sheet', name)
        self.min_size = (0.0, 0.0)


class Drawing:
    """Explicitly positioned graphics for a block diagram: boxes, lines / arrows, text, and sheet symbols.

    Coordinates are millimetres from the drawing's top-left corner (x right, y down).  Boxes, lines and
    text are plain graphics with no electrical meaning.  Sheet symbols placed with
    ``sheet.add(child, name, ..., at=(drawing, x, y), size=(w, h))`` are real hierarchical sheets; their
    pins get the usual stub + label, so x, y, w, h must be multiples of 2.54 mm."""

    def __init__(self, sheet, width, height):
        self.sheet, self.width, self.height = sheet, float(width), float(height)
        self.shapes = []               # ('box', ...) | ('line', ...) | ('text', ...)
        self.sheets = []               # (SheetInst, x, y, w, h)

    def box(self, x, y, w, h, *, dash=False, width=0.0):
        """Rectangle outline."""
        self.shapes.append(('box', x, y, w, h, dash, width))
        return self

    def line(self, *pts, head=False, tail=False, dash=False, width=0.25):
        """Polyline through ``pts`` [(x, y), ...]; ``head`` / ``tail`` put an arrow head on the last / first point."""
        if len(pts) < 2:
            raise ModelError(f'{self.sheet.name}: drawing line needs at least two points')
        self.shapes.append(('line', [tuple(map(float, p)) for p in pts], head, tail, dash, width))
        return self

    def arrow(self, *pts, both=False, **kw):
        """Polyline with an arrow head on the last point (and on the first one if ``both``)."""
        return self.line(*pts, head=True, tail=both, **kw)

    def text(self, x, y, text, size=1.27, bold=False, justify='left'):
        """Text with its top-left (``justify='left'``), top-centre (``'center'``) or top-right (``'right'``)
        corner at (x, y)."""
        if justify not in ('left', 'center', 'right'):
            raise ModelError(f'{self.sheet.name}: drawing text justify must be left / center / right')
        self.shapes.append(('text', x, y, text, size, bold, justify))
        return self


class Sheet:
    """One schematic file.  Create with ``Design.sheet()``; the root is ``Design.root``."""

    def __init__(self, design, name, title, paper):
        self.design, self.name, self.title, self.paper = design, name, title or name, paper
        self.ports = {}                # name -> (direction, side)
        self.blocks = []
        self.parts = {}                # local ref -> Part
        self.children = []             # SheetInst
        self._cur = None
        self._nflag = 0

    @property
    def filename(self):
        return f'{self.name}.kicad_sch'

    # -- structure ----------------------------------------------------------
    def block(self, title, col_height=None, new_row=False, strip_width=None):
        """Start a titled functional block; later parts/notes go into it."""
        b = Block(title, col_height, new_row, strip_width)
        self.blocks.append(b)
        self._cur = b
        return b

    def _block(self, block):
        if block is not None:
            if block not in self.blocks:
                raise ModelError(f'{self.name}: block belongs to another sheet')
            return block
        if self._cur is None:
            self.block('')
        return self._cur

    def port(self, name, direction='passive', side=None):
        """Declare a hierarchical port (hierarchical label here, sheet pin on the parent)."""
        if direction not in PORT_DIRS:
            raise ModelError(f'{self.name}: port {name}: direction must be one of {PORT_DIRS}')
        if self is self.design.root:
            raise ModelError('the root sheet cannot have ports')
        self._check_net(name)
        if name in self.design.power_nets or name in self.design.global_nets:
            raise ModelError(f'{self.name}: port "{name}" clashes with a global/power net of that name')
        if side is None:
            side = 'right' if direction in ('output', 'bidirectional', 'tri_state') else 'left'
        self.ports[name] = (direction, side)
        return name

    def _check_net(self, net):
        if not isinstance(net, str) or not _NET.match(net.replace(SHEETVAR, 'X')):
            raise ModelError(f'{self.name}: illegal net name {net!r} (no spaces, quotes, slashes, brackets; '
                             f'the only variable allowed is {SHEETVAR})')
        if SHEETVAR in net and self is self.design.root:
            raise ModelError(f'{self.name}: {SHEETVAR} cannot be used on the root sheet')

    def kind(self, net):
        """'power' | 'global' | 'port' | 'local'"""
        d = self.design
        if net in d.power_nets:
            return 'power'
        if net in d.global_nets:
            return 'global'
        if net in self.ports:
            return 'port'
        return 'local'

    # -- content ------------------------------------------------------------
    def part(self, ref, key, value=None, *, footprint=None, dnp=None, fields=None, block=None,
             orient=None, rot=0):
        """Add a part.  ``key`` is a parts-catalogue key; ``value``/``footprint``/``dnp`` override it."""
        d = self.design
        if not _REF.match(ref):
            raise ModelError(f'{self.name}: reference "{ref}" must be letters followed by a number')
        if ref in self.parts:
            raise ModelError(f'{self.name}: duplicate reference {ref}')
        if key not in d.catalog:
            raise ModelError(f'{self.name}:{ref}: unknown catalogue key "{key}"')
        entry = d.catalog[key]
        if orient not in (None, 'h', 'v') or rot not in (0, 90, 180, 270):
            raise ModelError(f'{self.name}:{ref}: orient must be None/"h"/"v", rot 0/90/180/270')
        try:
            sym = d.libs.symbol(entry['symbol'])
        except LibError as e:
            raise ModelError(f'{self.name}:{ref} (catalogue key "{key}"): {e}')
        if sym.power:
            raise ModelError(f'{self.name}:{ref}: power symbols are placed automatically; declare the net '
                             f'with Design(power=[...]) instead')
        p = Part(self, ref, key, entry, sym, value, footprint, dnp, fields, orient, rot)
        self.parts[ref] = p
        self._block(block).items.append(p)
        return p

    def two(self, ref, key, net1, net2, value=None, **kw):
        """Two-pin part shortcut: pin 1 -> net1, pin 2 -> net2."""
        p = self.part(ref, key, value, **kw)
        return p.pin(1, net1).pin(2, net2)

    def pwr_flag(self, net, block=None):
        """Place a PWR_FLAG on ``net`` (tells ERC the net is driven, e.g. a connector-fed rail)."""
        self._check_net(net)
        self._nflag += 1
        d = self.design
        sym = d.libs.symbol('power:PWR_FLAG')
        ent = {'value': 'PWR_FLAG', 'footprint': '', 'dnp_default': False, 'lcsc': '', 'mpn': ''}
        p = Part(self, f'#FLG{self._nflag}', None, ent, sym, None, None, None, None, None, 0)
        p.special = 'flag'
        p.fields = {}
        p.conn['1'] = net
        self._block(block).items.append(p)
        self.parts[p.ref] = p
        return p

    def note(self, text, block=None, size=1.5):
        """Free text note inside a block (multi-line allowed)."""
        self._block(block).items.append(Note(text, size))

    def drawing(self, width, height, block=None):
        """Add an explicitly positioned drawing area (block diagram) of ``width`` x ``height`` mm to the
        current block and return it (see ``Drawing``)."""
        d = Drawing(self, width, height)
        self._block(block).items.append(d)
        return d

    def add(self, child, name, ref_offset=0, ports=None, block=None, at=None, size=None):
        """Instantiate ``child`` as a hierarchical sheet called ``name``.

        ``ports`` maps each child port to a net of THIS sheet (or NC).  ``ref_offset`` is added to
        the number of every reference inside the child (and its descendants) for this instance.
        ``at=(drawing, x, y)`` places the sheet symbol at an explicit position inside a ``Drawing`` of this
        sheet instead of flowing it into a block; ``size=(w, h)`` is a minimum symbol size in mm."""
        if child.design is not self.design or child is self.design.root:
            raise ModelError(f'{self.name}: cannot instantiate sheet "{child.name}" here')
        if any(c.name == name for c in self.children):
            raise ModelError(f'{self.name}: duplicate sheet instance name "{name}"')
        if not re.match(r'^[A-Za-z0-9_.+-]+$', name):
            raise ModelError(f'{self.name}: sheet instance name "{name}": use letters, digits, _ . + -')
        ports = dict(ports or {})
        for n in ports.values():
            if n is not NC:
                self._check_net(n)
        inst = SheetInst(self, child, name, ref_offset, ports)
        w, h = size or (0.0, 0.0)
        if at is not None:
            dwg, x, y = at
            if not isinstance(dwg, Drawing) or dwg.sheet is not self:
                raise ModelError(f'{self.name}: sheet "{name}": at=(drawing, x, y) needs a drawing of this sheet')
            for v in (x, y, w, h):
                if abs(v / 2.54 - round(v / 2.54)) > 1e-6:
                    raise ModelError(f'{self.name}: sheet "{name}": position and size must be multiples of '
                                     f'2.54 mm (got {v})')
            dwg.sheets.append((inst, float(x), float(y), float(w), float(h)))
        else:
            inst.min_size = (float(w), float(h))
            self._block(block).items.append(inst)
        self.children.append(inst)
        return inst


class Instance:
    """One occurrence of a Sheet in the flattened hierarchy."""

    def __init__(self, sheet, parent, inst, page):
        self.sheet, self.parent, self.inst, self.page = sheet, parent, inst, page
        if parent is None:
            self.names, self.path, self.ref_offset = (), '/' + sheet.design.root_uuid, 0
        else:
            self.names = parent.names + (inst.name,)
            self.path = parent.path + '/' + inst.uuid
            self.ref_offset = parent.ref_offset + inst.ref_offset

    def ref(self, local_ref):
        m = _REF.match(local_ref)
        if local_ref.startswith('#'):
            return f'{m.group(1)}{self.page:02d}{int(m.group(2)):03d}'
        return f'{m.group(1)}{int(m.group(2)) + self.ref_offset}'

    def net(self, net):
        """Final (KiCad) net name of a sheet-local net name in this instance."""
        kind = self.sheet.kind(net)
        shown = net.replace(SHEETVAR, self.names[-1]) if self.names else net
        if kind in ('power', 'global'):
            return shown
        if kind == 'port' and self.inst.ports.get(net, NC) is not NC:
            return self.parent.net(self.inst.ports[net])
        return '/' + '/'.join(self.names + (shown,))


class Flat:
    """Flattened design: what the KiCad netlist must contain."""

    def __init__(self):
        self.comps = {}      # ref -> (Part, Instance)
        self.nets = {}       # net name -> set of (ref, pin)
        self.nc = set()      # (ref, pin) flagged no-connect


class Design:
    """A whole project.  See README.md for the worked examples."""

    def __init__(self, name, title, *, out_dir, lib_dir, parts_dirs, rev='A', date='', company='',
                 description='', power=('GND',), globals=()):
        self.name, self.title, self.rev, self.date, self.company = name, title, rev, date, company
        self.description = description         # one line, title-block comment 3 of every page
        self.out_dir, self.lib_dir = Path(out_dir).resolve(), Path(lib_dir).resolve()
        self.catalog = _catalog.load([Path(p) for p in parts_dirs])
        self.libs = Libs(self.lib_dir)
        self.power_nets, self.global_nets = [], []
        self.root_uuid = uid(name, 'root')
        self.sheets = {}
        self.root = self.sheet(name, title)
        self.add_power(*power)
        self.add_globals(*globals)

    def sheet(self, name, title=None, paper='A3'):
        """Create a sheet (one .kicad_sch file).  Instantiate it with ``parent.add(sheet, ...)``."""
        if not re.match(r'^[a-z0-9_]+$', name):
            raise ModelError(f'sheet name "{name}" must be lower-case letters, digits, underscore')
        if name in self.sheets:
            raise ModelError(f'duplicate sheet name "{name}"')
        if paper not in PAPER:
            raise ModelError(f'paper must be one of {sorted(PAPER)}')
        s = Sheet(self, name, title, paper)
        self.sheets[name] = s
        return s

    def add_power(self, *nets):
        """Declare global power nets (drawn as power symbols).  Idempotent."""
        for n in nets:
            if n in self.global_nets:
                raise ModelError(f'"{n}" is already a global signal net')
            if '$' in n:
                raise ModelError(f'power net "{n}": variables are not allowed in power nets; declare a '
                                 f'per-instance rail with add_globals("NAME_{SHEETVAR}") instead')
            if n not in self.power_nets:
                self.power_nets.append(n)

    def add_globals(self, *nets):
        """Declare global signal nets (drawn as global labels).  Idempotent."""
        for n in nets:
            if n in self.power_nets:
                raise ModelError(f'"{n}" is already a power net')
            if n not in self.global_nets:
                self.global_nets.append(n)

    # -- hierarchy ----------------------------------------------------------
    def instances(self):
        """All sheet instances, root first, depth-first in declaration order (page order)."""
        out = []

        def walk(sheet, parent, inst, stack):
            if sheet in stack:
                raise ModelError(f'sheet "{sheet.name}" contains itself')
            me = Instance(sheet, parent, inst, len(out) + 1)
            out.append(me)
            for c in sheet.children:
                walk(c.sheet, me, c, stack + [sheet])
        walk(self.root, None, None, [])
        return out

    def flatten(self):
        """Validate the whole design and return the flattened netlist (``Flat``)."""
        flat, errs = Flat(), []
        insts = self.instances()
        used = {i.sheet for i in insts}
        for s in self.sheets.values():
            if s not in used:
                errs.append(f'sheet "{s.name}" is never instantiated')
        for i in insts:
            s = i.sheet
            if i.inst is not None:
                for port in s.ports:
                    if port not in i.inst.ports:
                        errs.append(f'{i.parent.sheet.name}: instance "{i.inst.name}": port "{port}" of '
                                    f'"{s.name}" is not mapped (map it to a net or NC)')
                for port in i.inst.ports:
                    if port not in s.ports:
                        errs.append(f'{i.parent.sheet.name}: instance "{i.inst.name}": "{s.name}" has no '
                                    f'port "{port}"')
            used_nets = set()
            for p in s.parts.values():
                try:
                    pins = p.flat_pins()
                except ModelError as e:
                    errs.append(str(e))
                    continue
                used_nets |= {n for _, n in pins if n is not NC}
                if p.special:
                    continue
                ref = i.ref(p.ref)
                if ref in flat.comps:
                    o = flat.comps[ref][1]
                    errs.append(f'reference {ref} is used twice (sheet instance /{"/".join(o.names)} and '
                                f'/{"/".join(i.names)}): check ref_offset')
                    continue
                flat.comps[ref] = (p, i)
                for num, net in pins:
                    if net is NC:
                        flat.nc.add((ref, num))
                    else:
                        flat.nets.setdefault(i.net(net), set()).add((ref, num))
            for port in s.ports:
                if port in self.power_nets or port in self.global_nets:
                    errs.append(f'{s.name}: port "{port}" clashes with a global/power net of that name')
                if port not in used_nets and not any(port in c.ports.values() for c in s.children):
                    errs.append(f'{s.name}: port "{port}" is declared but nothing connects to it')
        if errs:
            raise ModelError('design errors:\n  ' + '\n  '.join(dict.fromkeys(errs)))
        return flat


PAPER = {'A4': (297.0, 210.0), 'A3': (420.0, 297.0), 'A2': (594.0, 420.0), 'A1': (841.0, 594.0)}
