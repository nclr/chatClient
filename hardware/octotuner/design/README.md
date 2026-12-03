# OctoTuner schematic-as-code toolchain (`octo`)

The schematic is written as Python, checked as Python, and emitted as real KiCad 9 files.
You describe parts and nets; the tool places the symbols, draws a wire stub with a net label
(or power symbol, or no-connect flag) on every pin, writes the `.kicad_sch` files, runs KiCad's
ERC, and proves that the netlist KiCad extracts is the one you described.

Do not edit the generated files in `kicad/` by hand: `gen` overwrites them.

```
hardware/octotuner/
  design/
    README.md            this file
    octo/                the toolchain (model, emitter, checks, build CLI)
    octotuner.py         top level: project, global nets, hierarchy, integration checks (default design)
    parts/*.json         parts catalogue, one file per subsystem, merged at load
    sheets/<name>.py     one module per schematic sheet, entry point build(design)
    sheets/root.py       the drawing of the root sheet (block diagram, notes) and the interface table
    tools/               whole-board checks: netlist_check.py, bom_verify.py (section 10)
    standalone/          each subsystem alone on a private root, with the author's verification tools
    demo/                self-contained proof design (not the real circuit)
  lib/                   project libraries: octo_tuner, octo_rf, octo_usb, octo_power
                         (.kicad_sym + .pretty), octo_pwr.kicad_sym (generated)
  kicad/                 GENERATED: octotuner.kicad_pro, *.kicad_sch, sym-lib-table, fp-lib-table
    out/                 GENERATED: netlist, ERC report, BOM, DNP list, schematic PDF, netlist check report,
                         catalogue answers used by the BOM verification
```

## 1. Quick start

```
cd /home/user/chatClient/hardware/octotuner/design
python3 -m octo.build all                    # the real board (design/octotuner.py)
python3 -m octo.build --design demo all      # the demo (design/demo/design.py)
```

`all` = `gen erc netlist parity fpcheck bom pdf`. Any target list can be given; the exit code is
non-zero if any step fails. Always run from `design/`.

| target | what it does | output |
|---|---|---|
| `gen` | validate the model, write schematics, library tables, project file | `kicad/*.kicad_sch`, `kicad/*-lib-table`, `kicad/<name>.kicad_pro`, `lib/octo_pwr.kicad_sym` |
| `erc` | `kicad-cli sch erc`, JSON report, every violation printed; exit 1 on errors (`--strict`: also on warnings) | `kicad/out/<name>_erc.json` |
| `netlist` | `kicad-cli sch export netlist` | `kicad/out/<name>.net` |
| `parity` | compare the Python model with that netlist: components (value, footprint, LCSC, MPN, DNP, sheet), every net by name, every pin, every no-connect | pass/fail |
| `fpcheck` | every footprint resolves to a real `.kicad_mod` (loaded with pcbnew) and has a pad for every symbol pin number; pads without a pin are warned; a footprint name that exists in two project libraries must have identical pads and copper / mask / paste graphics in both | pass/fail |
| `bom` | JLCPCB BOM `Comment,Designator,Footprint,JLCPCB Part #`; DNP parts in a separate file; fails if a fitted part has no C-number, if one C-number is used with two values/footprints or with two MPN fields; warns if one value + footprint is ordered under two C-numbers | `kicad/out/<name>_bom.csv`, `_dnp.csv` |
| `pdf` | `kicad-cli sch export pdf` (all sheets) | `kicad/out/<name>_schematic.pdf` |

Helper commands (not part of `all`):

```
python3 -m octo.build pins Interface_USB:USB2514B_Bi "octo_tuner:R860"   # pin table of a symbol
python3 -m octo.build libfix                 # after importing parts into lib/ (see section 6)
python3 -m octo.build pintype octo_usb:XYZ 1,3=input 4=output 2,5=power_in
```

`parity` needs a fresh `netlist`, and both need a fresh `gen`: run them in that order (or `all`).

## 2. What each author has to do

1. Add your parts to `design/parts/<subsystem>.json` (section 4).
2. Import non-stock symbols/footprints into `lib/octo_<subsystem>` (section 6).
3. Write `design/sheets/<name>.py` with `build(design)` (sections 3 and 5).
4. `python3 -m octo.build all` until ERC has 0 errors and parity passes, then read the PDF.

Module names are fixed by `design/octotuner.py`; a module that does not exist yet is skipped
with a note on the root sheet, so subsystems can be brought up independently:

| module | sheet instance (page order) | reference numbers | ports |
|---|---|---|---|
| `sheets/rf_frontend.py` | `RF` | 1-99 | none (global nets only) |
| `sheets/tuner_cell.py` | `T1`..`T8` (one file, 8 instances) | write 1-99; instance k adds 1000+100*k | `RF_IN`, `USB_DP`, `USB_DM`, `PWR_EN` |
| `sheets/usb.py` | `USB` (+ `Root`, `LeafA`, `LeafB`) | 300-399 | none |
| `sheets/power.py` | `Power` (+ `RF5V`, `Mech`) | 400-499 | none |

`octotuner.py` rejects references outside these ranges, on the subsystem's first page and on its
child pages. If a subsystem needs a second page, create a second sheet in your module and add it
as a child of your first sheet with `first.add(second, 'Name')`.

The root sheet itself is drawn by `sheets/root.py`: a block diagram in which the boxes are the
real sheet symbols, and three notes (first-article gates, nets that cross sheets, sheet index).
`sheets/root.py` also holds `INTERFACE`, the list of nets that may cross a sheet boundary with the
sheets allowed on each; `octotuner.py` compares the flattened design with it on every build
(section 10).

Global nets already declared by `octotuner.py` (ARCHITECTURE.md section 4):

- power nets (drawn as power symbols): `GND VIN_JACK VIN_PROT VMID +3V3 +5V_RF VBUS_UP`
- signal nets (drawn as global labels): `RF_T1..RF_T8`, `USB_T1_P/USB_T1_N..USB_T8_P/_N`, `PWR_EN_1..PWR_EN_8`

Need another net that crosses sheets? Call `design.add_power('NAME')` or
`design.add_globals('NAME', ...)` at the top of your `build()`. Every other net name is local to
the sheet it is used on.

**`+3V3` is the hub rail and it is global.** Inside the tuner cell the cell's own 3.3 V rail must
have a different name (see 5.2), or all eight cell rails are shorted to the hub rail.

## 3. API reference

```python
from octo import Design, NC, ModelError
```

### Design (created once, in `octotuner.py`; you receive it as the argument of `build`)

| call | meaning |
|---|---|
| `Design(name, title, *, out_dir, lib_dir, parts_dirs, rev='A', date='', company='', description='', power=('GND',), globals=())` | a project; `design.root` is the root sheet. `title` is the title-block title of the root page (other pages: `title - sheet title`), `description` is printed as a comment line in every title block |
| `design.sheet(name, title=None, paper='A3')` | new sheet = one file `<name>.kicad_sch`; name is lower-case `[a-z0-9_]`; paper `A4 A3 A2 A1` |
| `design.add_power(*nets)` | declare global power nets. Stock symbol `power:<net>` is used when it exists, otherwise a symbol is generated into `lib/octo_pwr.kicad_sym` (ground style for names starting GND/AGND/DGND/PGND/VSS, arrow style otherwise) |
| `design.add_globals(*nets)` | declare global signal nets (global labels) |
| `design.catalog` | the merged parts catalogue (dict) |

### Sheet

| call | meaning |
|---|---|
| `sh.block(title, col_height=None, new_row=False, strip_width=None)` | start a titled functional block (dashed frame). Everything added afterwards goes into it, in order |
| `sh.part(ref, key, value=None, *, footprint=None, dnp=None, fields=None, block=None, orient=None, rot=0)` | add a part. `ref` like `U1`, `R12`; `key` is a catalogue key; `value`, `footprint`, `dnp` override the catalogue; `fields` adds symbol fields; returns the `Part` |
| `sh.two(ref, key, net1, net2, value=None, **kw)` | two-pin shortcut: pin 1 to `net1`, pin 2 to `net2` |
| `sh.port(name, direction='passive', side=None)` | hierarchical port (hierarchical label here, sheet pin on the parent). direction: `input output bidirectional tri_state passive`; side `left`/`right` on the sheet symbol |
| `sh.add(child, name, ref_offset=0, ports=None, block=None, at=None, size=None)` | instantiate sheet `child` as sheet symbol `name`; `ports` maps every child port to a net of this sheet (or `NC`); `ref_offset` is added to every reference number inside the child for this instance; `at=(drawing, x, y)` puts the symbol at an explicit place inside a drawing (below), `size=(w, h)` is a minimum symbol size |
| `sh.drawing(width, height, block=None)` | an area of explicitly positioned graphics for a block diagram, returned as a `Drawing`: `d.box(x, y, w, h, dash=False)`, `d.line(*points, head=False, tail=False, dash=False, width=0.25)`, `d.arrow(*points, both=False)`, `d.text(x, y, text, size=1.27, bold=False, justify='left')`. Millimetres from the top-left corner of the area. Graphics have no electrical meaning; sheet symbols placed with `at=` are real, their position and size must be multiples of 2.54 mm |
| `sh.pwr_flag(net, block=None)` | PWR_FLAG on a net that ERC cannot see a source for (connector-fed rail, rail behind a ferrite bead) |
| `sh.note(text, block=None, size=1.5)` | free text inside a block (`\n` for lines) |
| `sh.kind(net)` | `'power' | 'global' | 'port' | 'local'` |

### Part: pins are addressed by pin NUMBER

| call | meaning |
|---|---|
| `p.pin(num, net, name=None)` | connect pin `num` (int or str). `name` asserts the symbol's pin name and raises if it differs |
| `p.pins({num: net, ...})` | many pins. A key may be written `'27/VBUS_DET'` = number `27`, asserted name `VBUS_DET` (split at the first `/`). Use this form when transcribing a datasheet pin table: a wrong number is caught immediately |
| `p.nc(*nums)` | deliberate no-connect (drawn as a no-connect flag) |
| `p.all(name, net)` | connect every pin whose name is `name` (e.g. all `VDD33`) |
| `p.nums(name)` / `p.pin_name(num)` | look-ups for readability |

Rules enforced when the model is validated (before anything is written):

- every pin of every part is connected or `.nc()`; pins of electrical type `no_connect` default to NC;
- stacked pins (several pin numbers at one position, e.g. hidden GND/EP pins) are one node: connect
  one of them and the others follow; `pins` shows `stacked with ...`;
- a pin cannot be assigned twice; pin numbers must exist; asserted names must match;
- references are unique across the flattened design (checks `ref_offset` collisions);
- every port of a child is mapped by the parent; every declared port is used;
- net names: no spaces, quotes, slashes, brackets. `~{NAME}` gives an overbar.
- a net with a single pin is printed as a `gen warning` (KiCad ERC normally reports it as a
  dangling-label error).

### How nets are drawn and named

| kind of net | declared by | drawn as | name in the KiCad netlist |
|---|---|---|---|
| power | `Design(power=...)` / `design.add_power` | power symbol | `GND`, `VMID` |
| global | `Design(globals=...)` / `design.add_globals` | global label | `RF_T1` |
| port | `sh.port(...)` | hierarchical label | the parent's net it is mapped to |
| local | nothing (any other name) | local label | `/<sheet instance>/<name>`, e.g. `/USB/XI`, `/T3/IF_P`; `/<name>` on the root |

Per-instance names in a reused sheet: a net name may contain the KiCad text variable
`${SHEETNAME}`, which expands to the instance name (`T1`..`T8`). A local net `IF_P_${SHEETNAME}`
becomes `/T1/IF_P_T1`; declared with `design.add_globals('IF_P_${SHEETNAME}')` it becomes the
global net `IF_P_T1`, which is exactly the ARCHITECTURE section 4 form. Power nets cannot contain
variables. Not allowed on the root sheet.

### Layout (automatic)

- Parts are placed in declaration order, top to bottom, in columns inside their block; a new column
  starts when `col_height` (default 110 mm) would be exceeded. Blocks are placed left to right and
  wrap to a new row (`new_row=True` forces it). If a block does not fit the page `gen` stops with a
  message: split the block or sheet, change `col_height`, or use `paper='A2'`.
- Multi-pin parts: upright, a label on every pin, reference and value at the top-left corner. All
  units of a multi-unit symbol are placed one after the other. A local label is drawn above its
  wire; if the pin one grid step above carries a framed label (global, hierarchical) or a power
  symbol, the stub of the local label is lengthened so that its text starts beyond that label.
- Title block: a page title longer than about 56 characters, or a design description longer than
  about 84, overflows KiCad's default title block; `gen` prints a warning.
- Two-pin in-line parts (R, C, L, D, ferrite ...): horizontal row `NET1 -[part]- NET2`, pin 1 on
  the left. If one net is a ground-style power net and the other a rail-style power net (a
  decoupling capacitor) the part is drawn vertically and consecutive ones form a row
  (`strip_width`, default 120 mm, wraps the row). `orient='h'` or `'v'` overrides.
- `rot=90/180/270` rotates a multi-pin part. Mirroring is not available.

## 4. Parts catalogue (`design/parts/*.json`)

Every `*.json` in `design/parts/` is loaded and merged into one dictionary. One file per
subsystem (`tuner.json`, `rf.json`, `usb.json`, `power.json`). Top level: an object mapping a
part key to an entry. Keys starting with `_` (e.g. `"_comment"`) are ignored.

```json
{
  "_comment": "C-numbers checked with tools/jlc.py on <date>",
  "usb_r_10k": {
    "mpn": "0402WGF1002TCE",
    "lcsc": "C25744",
    "value": "10k",
    "description": "Resistor 10k 1% 0402",
    "symbol": "Device:R",
    "footprint": "Resistor_SMD:R_0402_1005Metric",
    "dnp_default": false
  }
}
```

| field | required | meaning |
|---|---|---|
| `mpn` | yes (may be `""`) | manufacturer part number, written to the symbol field `MPN` |
| `lcsc` | yes (may be `""`) | JLCPCB/LCSC C-number, `C` + digits, written to the field `LCSC`. A fitted BOM part with `""` fails `bom` |
| `value` | yes | symbol Value and BOM "Comment" |
| `description` | yes | symbol Description |
| `symbol` | yes | `library:name`, stock (`Device:R`) or project (`octo_usb:...`) |
| `footprint` | yes (may be `""`) | `library:name`; `""` fails `fpcheck` |
| `dnp_default` | no, default `false` | part is not fitted unless a part overrides it with `dnp=False` |
| `bom` | no, default `true` | `false` for things that are never ordered or placed (mounting hole, fiducial, bare test pad): no BOM or DNP line |
| `manufacturer` | no | written to the field `Manufacturer` |
| `datasheet` | no | symbol Datasheet |
| `fields` | no | object of extra symbol fields |
| `note` | no | free text for humans, ignored |

Unknown fields are errors. The same key in two files is accepted only if the entries are
identical, so prefix your keys with your subsystem (`rf_`, `usb_`, `pwr_`, `tun_`) unless you
deliberately share an identical entry. A value override on a part (`value='12k'` on a 10k key)
keeps the catalogue's C-number, and `bom` rejects one C-number with two values: give every
distinct value its own catalogue entry.

## 5. Worked examples

Both examples are the demo design and are built and verified by
`python3 -m octo.build --design demo all`.

### 5.1 An ordinary sub-sheet module (`design/demo/demo_sheets/hub.py`)

```python
from octo import NC


def build(design):
    """Entry point: create the sheet in ``design`` and return it."""
    sh = design.sheet('demo_hub', 'Demo hub (ordinary sub-sheet)')
    for n in ('DN1_P', 'DN1_N', 'DN2_P', 'DN2_N'):
        sh.port(n, 'bidirectional')
    sh.port('PWR_EN1', 'output')
    sh.port('PWR_EN2', 'output')

    sh.block('Hub controller', col_height=150)
    u1 = sh.part('U1', 'usb2514bi')                       # stock symbol, 37 pins
    u1.all('VDDA33', '+3V3').all('VDD33', '+3V3')         # every pin with that name
    u1.pins({
        '37/VSS': 'GND',                                  # "number/name": name is asserted
        '30/USBDM_UP': 'USB_UP_N', '31/USBDP_UP': 'USB_UP_P',       # global nets
        '1/USBDM_DN1/PRT_DIS_M1': 'DN1_N', '2/USBDP_DN1/PRT_DIS_P1': 'DN1_P',   # ports
        '3/USBDM_DN2/PRT_DIS_M2': 'DN2_N', '4/USBDP_DN2/PRT_DIS_P2': 'DN2_P',
        12: 'PWR_EN1', 16: 'PWR_EN2',
        13: 'OCS_PU', 17: 'OCS_PU', 19: 'OCS_PU', 21: 'OCS_PU',     # local net
        '33/XTALIN/CLKIN': 'XI', '32/XTALOUT': 'XO',
        '35/RBIAS': 'RBIAS', '34/PLLFILT': 'PLLFILT', '14/CRFILT': 'CRFILT',
        '27/VBUS_DET': 'VBUS_DET', '26/RESET_N': '~{HUB_RESET}', '11/TEST': 'GND',
        22: 'SDA', 24: 'SCL', 28: 'SUSP_IND',
        '25/HS_IND/CFG_SEL1': NC,                         # NC works in a pin map too
    })
    u1.nc(6, 7, 8, 9, 18, 20)                             # no-connect flags

    sh.block('Clock, bias, straps')
    y1 = sh.part('Y1', 'xtal_24m_3225')
    y1.pins({1: 'XI', 3: 'XO', '2/G': 'GND'})             # pin 4 is stacked on pin 2
    sh.two('R1', 'r0402_12k', 'RBIAS', 'GND')             # pin 1 -> RBIAS, pin 2 -> GND
    sh.two('C1', 'c0402_1u', 'PLLFILT', 'GND')
    sh.two('R3', 'r0402_10k', '+3V3', '~{HUB_RESET}')
    sh.note('Notes are free text inside a block.\nSecond line of the note.')

    sh.block('Configuration EEPROM (not fitted)')
    u2 = sh.part('U2', 'eeprom_m24c02')                   # "dnp_default": true in the catalogue
    u2.pins({'8/VCC': '+3V3', '4/VSS': 'GND', 1: 'GND', 2: 'GND', 3: 'GND',
             '5/SDA': 'SDA', '6/SCL': 'SCL', '7/~{WC}': 'GND'})
    sh.two('R7', 'r0402_10k', '+3V3', 'SDA', dnp=True)    # DNP per part

    sh.block('3.3 V regulator and decoupling')
    u3 = sh.part('U3', 'ldo_tlv75533')
    u3.pins({'6/IN': 'VMID', '4/EN': 'VMID', '1/OUT': '+3V3', '3/GND': 'GND'})
    for n in range(4, 10):
        sh.two(f'C{n}', 'c0402_100n', '+3V3', 'GND')      # rail/ground: drawn as a vertical row
    return sh
```

(The file in the repository has a few more parts, including a multi-unit 74LVC2G17.)

### 5.2 A reused hierarchical sheet (`design/demo/demo_sheets/cell.py` + the root)

One sheet object, one `.kicad_sch` file, instantiated several times. References inside are
written with small numbers; each instance adds its `ref_offset`.

```python
def build(design):
    sh = design.sheet('demo_cell', 'Demo cell (one file, instantiated 2 times)')
    design.add_globals('LED_A_${SHEETNAME}')              # per-instance GLOBAL net: LED_A_T1, LED_A_T2
    sh.port('USB_DP', 'bidirectional', side='left')
    sh.port('USB_DM', 'bidirectional', side='left')
    sh.port('PWR_EN', 'input')

    sh.block('Cell regulator')
    u1 = sh.part('U1', 'ldo_tlv75533')                    # U1101 in T1, U1201 in T2
    u1.pins({'6/IN': 'VMID', '4/EN': 'PWR_EN', '1/OUT': '+3V3_CELL', '3/GND': 'GND'})
    sh.two('C1', 'c0402_1u', 'VMID', 'GND')               # VMID, GND: global power nets
    sh.two('C2', 'c0402_1u', '+3V3_CELL', 'GND')          # +3V3_CELL: local -> /T1/+3V3_CELL
    sh.two('R5', 'r0402_0r', 'PWR_EN', 'VMID', dnp=True)

    sh.block('Cell logic')
    u3 = sh.part('U3', 'buf_74lvc2g17_easyeda')           # symbol from a project library
    u3.pins({'1/1A': 'USB_DP', '6/1Y': 'SCL', '3/2A': 'USB_DM', '4/2Y': 'LED_A_${SHEETNAME}',
             '5/VCC': '+3V3_CELL', '2/GND': 'GND'})
    ...
    return sh
```

The parent (here the root, `design/demo/design.py`):

```python
    c = cell.build(d)                                     # build ONCE
    for k in (1, 2):                                      # instantiate many times
        root.add(c, f'T{k}', ref_offset=1000 + 100 * k, ports={
            'USB_DP': f'USB_T{k}_P', 'USB_DM': f'USB_T{k}_N', 'PWR_EN': f'PWR_EN_{k}'})
```

Result: `demo_cell.kicad_sch` exists once; KiCad shows it as sheets `T1` and `T2`; the netlist
contains `U1101`/`U1201`, nets `/T1/+3V3_CELL` and `/T2/+3V3_CELL`, `LED_A_T1` and `LED_A_T2`.
The mechanism is KiCad's own: each symbol carries one `(instances (project ... (path "/<root
uuid>/<sheet symbol uuid>" (reference "U1101") ...)))` entry per instance.

The real root does the same for the tuner cell (`octotuner.py`, `cell_ports(k)`): `RF_IN` to
`RF_Tk`, `USB_DP` to `USB_Tk_P`, `USB_DM` to `USB_Tk_N`, `PWR_EN` to `PWR_EN_k`,
`ref_offset = 1000 + 100*k`. `VMID` and `GND` are global power nets and are used directly inside
the cell; they must not be declared as ports. All eight cells are identical: KiCad 9 has no
per-instance value or DNP, so a cell-specific difference (e.g. the stagger capacitors of rulings
U3 / S14) has to live outside the cell.

Naming the cell's internal nets, pick one and use it consistently:

- plain local names (`IF_P`, `VDD_3V3`): netlist names `/T1/IF_P` ... `/T8/IF_P`;
- `NAME_${SHEETNAME}` plus `design.add_globals('NAME_${SHEETNAME}')`: netlist names `NAME_T1` ...
  `NAME_T8` (the ARCHITECTURE section 4 form).

A rail drawn with labels has no power symbol. If ERC reports "Input Power pin not driven" on it
(no `power_out` pin on the net, e.g. a rail behind a bead), add `sh.pwr_flag('<net>')`.

### 5.3 How the root includes the sheets

`design/octotuner.py` (complete, short, read it) builds the `Design`, declares the global nets,
imports `sheets.<module>` if it exists, calls `module.build(design)`, checks the reference range
and calls `root.add(...)`. Nothing else is needed from a sheet module than `build(design)`
returning the sheet. A module may create further sheets and add them as children of its own sheet.

## 6. Libraries

- Stock KiCad libraries (`/usr/share/kicad/symbols`, `/usr/share/kicad/footprints`) are used by
  name: `Device:R`, `Resistor_SMD:R_0402_1005Metric`, `power:GND`.
- Project libraries live in `lib/`: `octo_tuner`, `octo_rf`, `octo_usb`, `octo_power`
  (`lib/<name>.kicad_sym` and `lib/<name>.pretty/`). They are created empty by the first `gen` and
  registered in `kicad/sym-lib-table` and `kicad/fp-lib-table` with `${KIPRJMOD}/../lib/...`.
  Any other `*.kicad_sym` / `*.pretty` found in `lib/` is registered too.
- `lib/octo_pwr.kicad_sym` is generated (power symbols for rail names with no stock symbol).
  Do not put anything else in it.
- The stock libraries the design actually uses are also listed in the project tables (with
  `${KICAD9_SYMBOL_DIR}` / `${KICAD9_FOOTPRINT_DIR}`), because this machine has no global symbol
  library table; without them ERC reports "configuration does not include the symbol library".
- Used symbols are embedded in each schematic's `lib_symbols` (derived symbols are flattened the
  way KiCad does it). ERC compares the embedded copy with the library and reported no mismatch
  for stock, derived, generated and imported symbols in the demo.

Importing a part from LCSC/EasyEDA:

```
easyeda2kicad --full --lcsc_id=C80500 --output /home/user/chatClient/hardware/octotuner/lib/octo_usb
cd /home/user/chatClient/hardware/octotuner/design
python3 -m octo.build libfix                       # re-save in KiCad 9 format, relative 3D paths
python3 -m octo.build pins "octo_usb:74LVC2G17GW,125"
python3 -m octo.build pintype "octo_usb:74LVC2G17GW,125" 1,3=input 4,6=output 2,5=power_in
```

- Always run `libfix` after an import. easyeda2kicad writes an older symbol format into a new
  file and an absolute 3D-model path into the footprint; `libfix` re-saves every project symbol
  library with `kicad-cli sym upgrade --force` and rewrites the model path to
  `${KIPRJMOD}/../lib/<lib>.3dshapes/...`. `gen` refuses a pre-KiCad-9 library and says so.
- easyeda2kicad gives every pin the type `unspecified`. ERC then reports "Pins of type
  Unspecified and ... are connected" (warning) and cannot tell whether a power pin is driven.
  Set real types with `pintype` (types: `input output bidirectional tri_state passive free
  unspecified power_in power_out open_collector open_emitter no_connect`), from the datasheet.
- The EasyEDA symbol is a second source for pin numbers, not proof. Check against the datasheet
  and use the `'num/name'` form so the tool checks what you typed against the symbol.
- `fpcheck` then verifies that the footprint has a pad for every pin number.

## 7. What the checks prove (and what they do not)

- `parity` proves the drawing equals the model: a label that did not attach to its pin, a net
  that merged with another, a wrong value/footprint/C-number field or a lost DNP flag fails it.
- `erc` proves KiCad's electrical rules on the drawing: unconnected pins, dangling labels,
  undriven inputs and power pins, output conflicts, library mismatches.
- Neither proves the circuit is the right circuit. A wrong pin number that exists on the symbol,
  connected to a plausible net, passes both. The `'num/name'` assertions are the guard for that.

Demonstrated on the demo (commands and results are in the hand-over report):
`OCTO_SABOTAGE=U1.33 python3 -m octo.build --design demo gen erc netlist parity` detaches one
label on purpose (test hook in the emitter); ERC reports 3 errors and parity reports
`net /Hub/XI: U1.33 ended up on KiCad net "unconnected-(...)"`. Run `gen` again without the
variable afterwards.

## 8. Conventions

- Reference designators: ARCHITECTURE.md section 4 (table in section 2 above). Power symbols and
  flags are numbered automatically (`#PWRppnnn`, `#FLGppnnn`, pp = page).
- Every symbol carries `Value`, `Footprint`, `LCSC`, `MPN` (plus `Manufacturer` when the catalogue
  has it) and KiCad's DNP flag; DNP parts are crossed out on the drawing.
- UUIDs are derived from (design, sheet, reference, pin), so regenerating changes only what you
  changed; files are not rewritten when their content is unchanged. Renaming a reference changes
  that symbol's UUID (it is a new footprint to the PCB).
- `gen` only touches the keys `sheets` and `meta.filename` of an existing `.kicad_pro`; net
  classes and board settings added later are kept.
- No personal data, no machine names in any file. The title-block date comes from `Design(date=...)`.
- Pages are A3, landscape, KiCad's default title block.

## 9. Known limitations

- Connectivity is by label only: no point-to-point wires, no junctions, no buses.
- No mirroring; no De Morgan bodies; no alternate pin functions.
- Text widths are estimated (1.15 mm per character at 1.27 mm); very long values or net names
  only make the spacing looser. Pins closer than 2.54 mm on the top or bottom of a symbol get
  overlapping vertical labels.
- A global label containing `${SHEETNAME}` is plotted by KiCad with a frame sized for the
  unexpanded prefix, so the text overhangs the frame slightly. Cosmetic; the net name is right.
  This is KiCad's own geometry, not the emitter's: the `.kicad_sch` stores only the label text and
  position, the frame is computed by KiCad when it plots. Measured with `kicad-cli sch export svg`
  (9.0.9) on the cell page: the frame of `IF_P_${SHEETNAME}` is 6.233 mm long on page T1, on page T8
  and after renaming the instance to `T1ABCDEFGH`, i.e. it is sized as if the variable were empty. No
  change in `octo/emit.py` can move it short of giving up per-instance net names.
- The root sheet cannot have ports. Power nets cannot contain `${SHEETNAME}`.
- All instances of a reused sheet are identical (no per-instance value, footprint or DNP).
- A symbol with a hidden `power_in` pin (old "invisible power pin" style) would also connect to
  the global net named after that pin; `parity` reports the resulting merge. None of the stock
  symbols used so far has one.
- Net classes (RF75, RF50, USB90, Power) are not written by this tool; they belong to the PCB
  step (the project file is preserved across `gen`).
- Not verified: "Update PCB from Schematic" in the PCB editor, and saving the generated files
  from the KiCad GUI (KiCad will re-format them; the next `gen` overwrites them again).
- KiCad itself creates a global `fp-lib-table` in the user's KiCad configuration directory the
  first time `kicad-cli sch erc` runs. The tool does not write outside `hardware/octotuner/`.
- Arrow heads of `Drawing` lines are plotted as outlines by `kicad-cli` (hollow), not filled.

## 10. Whole-board integration checks

Made by `octotuner.py` on every build, before anything is written (a failure stops `gen`):

- reference ranges of every subsystem including its child pages;
- `sheets/root.py INTERFACE`: each net that crosses a sheet boundary is used by exactly the listed
  top-level sheets (RF_Tk: RF and Tk; USB_Tk_P/N and PWR_EN_k: USB and Tk; VMID: Power and the
  cells; +3V3: Power and USB; +5V_RF: Power and RF; VIN_JACK, VIN_PROT, VBUS_UP: one sheet); every
  other global net is a cell net `NAME_Tk` used only inside cell k;
- every reference designator quoted in the texts of the root sheet exists.

Run after `netlist`, on the file KiCad exported (they do not read the Python model):

```
python3 tools/netlist_check.py --report ../kicad/out/octotuner_netcheck.txt   # add --list for all 2-pin nets
python3 tools/bom_verify.py            # live JLCPCB catalogue; --offline rebuilds the report from the cache
```

- `tools/netlist_check.py`: every IC supply pin on the intended rail and each rail with a DC path
  to its regulator; only flagged, listed pins left open; every two-pin net classified; the four
  ports of each cell on the expected partner pins; USB D+/D- from J301 to each RTL2832U with
  polarity; each RF_Tk from one star resistor to one cell; reference ranges, fields, DNP list,
  eight identical cells; and, in its section 8, the audit rulings S11-S17 of ARCHITECTURE section 8
  pin by pin (ESD clamp rail off VBUS_UP, root strap network, root OCS_N pull-ups, stagger capacitors
  and the 1 nF at every LDO EN pin, BUCK2 feedback recomputed from the fitted values, fan link and
  silkscreen field, the nine test pads), in its section 9 the RF rulings S18 / S19, and in its section 10 the
  layout-review ruling V10 (TP1101..TP1801 on +3V3_T1..T8 at the cell LDO output, GND pads TP413 / TP414 on the
  Power sheet, all on the bare 1.0 mm S17 pad without paste, the complete test-pad list). Exit code 1 on any failure. The expectation table was
  proved both ways: 0 failures on the current netlist, 63 on the netlist before the rulings.
- `tools/bom_verify.py`: one catalogue query per C-number, MPN and package comparison, library
  class, stock, cost, search for Basic alternatives; writes `docs/BOM_VERIFICATION.md` and
  `kicad/out/octotuner_jlc.json`. Exit code 1 on a mismatch or an unreviewed Basic candidate.
