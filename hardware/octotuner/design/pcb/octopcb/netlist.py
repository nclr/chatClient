"""Reader for the KiCad netlist exported by the schematic toolchain (kicad/out/octotuner.net)."""
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

from . import sexpr


@dataclass
class Comp:
    ref: str
    value: str
    footprint: str                       # "lib:name"
    fields: dict                         # LCSC, MPN, Manufacturer, ... (schematic fields, in order)
    dnp: bool
    exclude_from_bom: bool
    exclude_from_board: bool
    sheet: str                           # "/T1/"
    sheetfile: str
    path: str                            # "/<sheet uuid>/<symbol uuid>"  (footprint path)
    datasheet: str = ''
    description: str = ''
    pins: dict = field(default_factory=dict)       # pad number -> net name
    pinfunc: dict = field(default_factory=dict)    # pad number -> (pin function, pin type)

    @property
    def lib(self):
        return self.footprint.split(':', 1)[0]

    @property
    def fpname(self):
        return self.footprint.split(':', 1)[1]


class Netlist:
    """components: ref -> Comp (netlist order);  nets: name -> [(ref, pin), ...]"""

    def __init__(self, path):
        self.path = Path(path)
        tree = sexpr.parse(self.path.read_text())
        self.comps = OrderedDict()
        for c in sexpr.find_all(sexpr.find(tree, 'components'), 'comp'):
            props = OrderedDict()
            for p in sexpr.find_all(c, 'property'):
                name = sexpr.val(p, 'name')
                props[name] = sexpr.val(p, 'value', '')
            flds = OrderedDict()
            fl = sexpr.find(c, 'fields')
            for f in (sexpr.find_all(fl, 'field') if fl else []):
                flds[sexpr.val(f, 'name')] = f[2] if len(f) > 2 else ''
            sp = sexpr.find(c, 'sheetpath')
            sheet_ts = sexpr.val(sp, 'tstamps', '/')
            ts = sexpr.val(c, 'tstamps')
            comp = Comp(
                ref=sexpr.val(c, 'ref'), value=sexpr.val(c, 'value'), footprint=sexpr.val(c, 'footprint'),
                fields=OrderedDict((k, v) for k, v in flds.items()
                                   if k not in ('Footprint', 'Datasheet', 'Description')),
                dnp='dnp' in props, exclude_from_bom='exclude_from_bom' in props,
                exclude_from_board='exclude_from_board' in props,
                sheet=sexpr.val(sp, 'names', '/'), sheetfile=props.get('Sheetfile', ''),
                path=sheet_ts + ts, datasheet=sexpr.val(c, 'datasheet', ''),
                description=sexpr.val(c, 'description', ''))
            if comp.ref in self.comps:
                raise ValueError(f'netlist: duplicate reference {comp.ref}')
            self.comps[comp.ref] = comp
        self.nets = OrderedDict()
        for n in sexpr.find_all(sexpr.find(tree, 'nets'), 'net'):
            name = sexpr.val(n, 'name')
            nodes = []
            for nd in sexpr.find_all(n, 'node'):
                ref, pin = sexpr.val(nd, 'ref'), sexpr.val(nd, 'pin')
                nodes.append((ref, pin))
                self.comps[ref].pins[pin] = name
                self.comps[ref].pinfunc[pin] = (sexpr.val(nd, 'pinfunction', ''), sexpr.val(nd, 'pintype', ''))
            self.nets[name] = nodes

    def refs_on_sheet(self, prefix):
        """References whose sheet path starts with ``prefix`` (e.g. '/T1/')."""
        return [r for r, c in self.comps.items() if c.sheet.startswith(prefix)]

    def named_nets(self):
        return [n for n in self.nets if not n.startswith('unconnected-')]
