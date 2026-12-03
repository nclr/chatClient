# OctoTuner PCB layout-as-code toolkit (`octopcb`)

The board is generated from Python, from the schematic netlist, every time from scratch. There is
no autorouter binary and no GUI step: you place parts and draw copper through a small API, a
maze router written for this project connects the non-critical nets, and `kicad-cli pcb drc`
with the project rule file and schematic parity is the arbiter.

Do not edit `kicad/octotuner.kicad_pcb` by hand: `layout` overwrites it.

```
hardware/octotuner/
  kicad/out/octotuner.net        INPUT: the netlist exported by the schematic toolchain (the truth)
  kicad/octotuner.kicad_pcb      GENERATED board         kicad/octotuner.kicad_dru   GENERATED rule file
  kicad/octotuner.kicad_pro      net classes and board rules are written here; "sheets", "meta",
                                 "text_variables" of the schematic toolchain are kept as found
  kicad/octotuner.layout.json    GENERATED side file: block regions, ports, router reports
  kicad/out/octotuner_pcb_*.{json,txt}, kicad/out/render/   GENERATED reports and images
  design/pcb/
    README.md                    this file
    octopcb/                     the toolkit (sections 3 to 9)
    layout.py                    the board: mechanics, planes, block instances, integration
    blocks/<name>.py             one module per block: cell, rf, usb, power (section 4)
    standalone/<block>/          GENERATED private board of one block (section 10)
    demo/                        the proof: blocks/, layout.py, run_demo.py, out/ (section 12)
```

## 0. Rulings B1-B4 (ARCHITECTURE section 11): what changed for block authors

Read this before you touch a block that was started before these rulings.

| ruling | what it means for your block | where |
|---|---|---|
| **B2** (schematic) | L301's windings are swapped: `USB_CONN_P` enters pad **2** and leaves pad **3** as `USB_UP_P`; `USB_CONN_N` enters pad **1** and leaves pad **4** as `USB_UP_N`. U304 is unchanged. With J301, U304, L301 (rot 180) and U301 where `blocks/usb.py` places them, the path J301 -> U304 -> L301 -> U301 is planar: USB_CONN and USB_UP get **no via and no twist**. `blocks/usb.py` `draw_upstream` still draws twist 1 and twist 2 onto the OLD pads: since the new netlist they connect the wrong pads and must be replaced by straight runs (a DRC-clean, via-free proof route is `design/standalone/usb/tools/b2_proof.py`, docs/footprints/usb.md 4.3) | netlist, section 3 |
| **B1** (pin escapes) | the waiver zone `ESCAPE_<ref>` of every IC with an RF75 / RF50 / USB90 pad is its courtyard **grown by 1.0 mm** (the toolkit writes it; tracks are cut at its border as before). Inside it another net's track **or via** only needs the class clearance; outside it a **via of another net counts like a track** in "RF75 to other nets", "RF75 to RF75" and "USB90 to other nets" (GND vias stay exempt: fences, shunt vias). `stats` bounds the waiver: per IC and per other net at most **1.5 mm** of copper inside the zone may lie closer to an RF75 / USB90 track than the rule, else the build fails. The boxed-in pins (RTL2832U pin 42, USB2514B pins 5 / 29 / 32) escape as ordinary tracks. The router keeps vias of other nets 0.60 / 0.50 mm from RF75 / USB90 tracks (r8) | sections 6.2, 6.3, 13 |
| **B3** (hub-to-hub twist) | HUBA and HUBB each get exactly one P/N twist near the leaf hub: `blk.twist(...)` draws it (2 vias per line, L4 pieces 0.6 / 3.2 mm, L3 GND island, 4 GND vias since ruling V4). `stats` allows on `/USB/HUBA_P/N` and `/USB/HUBB_P/N` 0 or exactly 2 vias per line (equal on P and N), <= 4 mm of L4 per line over L3 GND, every via within 10 mm of the leaf hub's pin; **every other RF75 / RF50 / USB90 net keeps 0 vias and L1 only** | sections 5, 6.3 |
| **B4** (bottom row) | `floorplan.cell_transform(k)` for k = 5..8 is origin **(400 - 40 k, 92)**, rotation 180: local (x, y) -> board (400 - 40 k - x, 92 - y). T5 sits at x 160-200, T8 at x 40-80 (clockwise numbering). The cell block needs no change (it uses `cell_instances()`); anything that computed bottom-row positions itself must use `floorplan.cell_port(k, name)` / `cell_box(k)` (e.g. `blocks/rf.py` `CELL_PORT`: the rf block re-assigns RF_T5..RF_T8 to the branch ends at (180, 59), (140, 59), (100, 59), (60, 59)). The 32 port positions are in section 4.2 | section 4 |

The real board is regenerated from the B2 netlist with **`python3 -m octopcb.build skeleton`** (outline, holes,
fiducials, planes, no block modules; `octopcb/skeleton.py`). `python3 -m octopcb.build all` runs `layout.py`
with the block modules that exist (cell, rf, usb, power): until their authors have applied B2 / B4 they do not
fit the new netlist and floorplan.

### 0.1 Rulings V1-V19 (ARCHITECTURE section 12, phase-3c reviews): what the toolkit checks now

`build stats` measures five of them (`octopcb/vchecks.py`); every violation is a PROBLEMS line that
names the part, net, via or pad and fails the build (the list is in `docs/layout/FIXLIST_phase3d.md`
for the board as it stood when the checks arrived):

| ruling | what `stats` checks | what changed in the toolkit for your block |
|---|---|---|
| **V1** parts off the long edges | every part on the board: lands (pad copper) and body >= **3.0 mm** from y = 0 and y = 105 (board coordinates, so the demo and standalone boards count too). The body is measured by its **courtyard** (a proxy that contains the body: stricter by the library's courtyard margin, 0.15-0.25 mm). Parked parts (anchor outside the outline) are skipped; mounting holes (`MountingHole*`, placed by the decree) are listed as exempt | nothing in the API; place rows >= 3 mm (lands and courtyard) from the long edges |
| **V2** USB pairs at the plane edge | every F.Cu track of a USB90 pair: edge of the copper to the edge of the **filled L2 GND plane** >= **1.0 mm**; anti-pads of vias and plated holes are not edges (closed within 0.40 mm of the drill item); minimum and length closer than 1.0 mm per pair. L4 twist pieces (referenced to L3) are not measured | - |
| **V3** no via at a pad | every via except those at the `EP_VIAS` positions of a footprint keeps **0.10 mm of solder mask** between its (tented) copper and the mask opening (land + 0.025 mm, as KiCad computes it) of every SMD land on its side, own net included; mask-only apertures (exposed-pad windows) count | the **router** keeps own-net vias **0.13 mm** (was 0.10) from own SMD lands (`shapes.VIA_PAD_GAP` = mask expansion + web + 0.005). Vias you place yourself (`blk.via`) are your business: keep 0.13 mm from a land of any net |
| **V4** twist return path | per hub-to-hub link with vias: every signal via has a GND via 0.60-1.00 mm away (centres) inside the L3 GND fill; every L3 GND island under the L4 pieces holds >= 4 GND vias; the L4 GND fill covers the whole ring 0.50 mm (pour gap + 0.10) around the L4 pieces and the link's vias, in one piece (no other net encircles the twist) | `blk.twist(..., gnd_vias=True)` now draws **four** GND vias (0.76 mm from X's vias, one shared 0.81 mm from both of Y's, one more for the island count) |
| **V11** silkscreen strokes | every stroke on F/B.SilkS (footprints and board; filled shapes without stroke excepted) and every visible silk text >= **0.15 mm** | `Board.create` widens every footprint silk stroke below 0.15 mm to 0.15 mm when it loads the footprint (`pcb.widen_silk`; logged as a `note: V11 ...` line). DRC effect on the full board (kicad-cli 9.0.9): **no** `lib_footprint_mismatch` warning for the widened footprints (the comparison with the library does not flag a stroke width; V11 accepts them as a class should a later KiCad flag them), but **+29 `silk_overlap` warnings** (47 -> 76), because neighbouring 0402 / 0603 outlines come 0.03 mm closer; V11 accepts the 0402 `silk_overlap` warnings |

V10 is a schematic amendment (test pads TP1k01 on `+3V3_Tk` at the cell LDO output, TP413 / TP414 GND in
the power zone; bare 1.0 mm pads, no BOM line): they come from the netlist like every part and stay parked
until the cell and power blocks place them. The other rulings (V5-V9, V12-V19) are layout or order work
for the block authors and the integrator; no new toolkit check.

Full board with these checks (`python3 -m octopcb.build all`, 8 min): DRC 0 errors, 87 warnings (77
`silk_overlap`, 10 `lib_footprint_mismatch`), **10 unconnected items, all from the 10 parked V10 pads**,
parity 0. `stats`: **98 PROBLEMS**, V1 24, V2 2, V3 62 (362 before the router's 0.13 mm gap), V4 10, V11 0.
Every one is listed with refs and coordinates by owning block in `docs/layout/FIXLIST_phase3d.md`.

## 1. Quick start

```
cd /home/user/chatClient/hardware/octotuner/design/pcb
python3 -m octopcb.build floorplan             # zones, cell transforms, decreed ports
python3 -m octopcb.build new netclasses        # board from the netlist, parts parked; class of every net
python3 -m octopcb.build standalone usb_demo   # one block alone: build, fill, DRC, stats, images
python3 -m octopcb.build all                   # layout fill drc stats render of the real board
python3 -m octopcb.build skeleton              # the same without block modules (outline, holes, planes)
python3 -m octopcb.build demo                  # the proof run incl. the negative tests (about 55 s)
python3 -m octopcb.build determinism --board demo/out/demo.kicad_pcb --layout demo/layout.py   # two fresh builds, byte compare
```

Always run from `design/pcb`. Python 3 with `pcbnew` (KiCad 9.0.9), `numpy` and `shapely` (PyPI;
`stats` uses it for the plane edges and rings of rulings V2 / V4, `layout.py` for the integration);
images need `pdftoppm` (poppler). Nothing else.

## 2. Build CLI

`python3 -m octopcb.build TARGET [TARGET ...] [--board PATH] [--layout FILE] [--zoom x0,y0,x1,y1]
[--instance N] [--no-route] [--no-parity] [--details N]`

| target | what it does | output |
|---|---|---|
| `new` | board from the netlist: every footprint, nets, fields, attributes, outline; parts parked below the outline in one labelled group per sheet | `kicad/octotuner.kicad_pcb`, `.kicad_pro` (merged), `.kicad_dru` |
| `layout` | regenerate the board from scratch, run `design/pcb/layout.py` (`--layout FILE` for another one), run the region check of every block | board, `<board>.layout.json` |
| `fill` | pour all zones | board |
| `drc` | `kicad-cli pcb drc --schematic-parity --severity-all --all-track-errors --format json`; summary by violation type, by block region / floorplan zone, by unconnected net; `--details N` prints N items | `kicad/out/octotuner_pcb_drc.json` |
| `stats` | track length per net class and layer, via counts, widths of RF75 / RF50 / USB90 tracks versus the allowed geometry, nets that change layer, Power neck-downs per pad (ruling L2), the copper the rule file waives inside the pin-escape zones per IC and net with its length (rulings L3 / B1, limit 1.5 mm), the hub-to-hub twists (ruling B3), and the checks of rulings V1 (parts 3.0 mm off the long edges), V2 (USB pairs 1.0 mm from the L2 plane edge), V3 (0.10 mm mask web between a via and any SMD land), V4 (twist return path) and V11 (silk strokes 0.15 mm), section 0.1. Every entry under PROBLEMS fails the build (list in section 6.3); needs filled zones | `..._stats.txt/.json` |
| `render` | PNG per copper layer, `top` composite, `routes` (L1 red over L4 blue, zone fills removed), 3D top view; `--zoom` adds a box at up to 2400 dpi; a layout module may define `ZOOMS` | `kicad/out/render/*.png` |
| `netclasses` | class of every net as KiCad resolved it on the loaded board, the matching pattern, check against ARCHITECTURE S10 / S20 | `..._netclasses.txt` |
| `floorplan` | print the section 7 zones table, the eight cell transforms, all ports, holes | - |
| `dru` | diff of the rule file against the verbatim text of spec 05 section 3.3 | - |
| `all` | `layout fill drc stats render` | |
| `skeleton` | `all` with `octopcb/skeleton.py` as the layout: outline, mounting holes, fiducials, planes, every other part parked (the real board while the blocks are brought up standalone) | the real board |
| `standalone BLOCK` | private board with one block instance (section 10) | `design/pcb/standalone/BLOCK/` |
| `demo` | the proof (section 12) | `design/pcb/demo/out/` |
| `determinism` | build the layout twice in fresh processes, compare the files byte for byte | - |

Exit code 0 only if every step passed. `drc` fails on any error, on any unconnected item whose
nets are not all on the layout's allow list, and on any parity difference. Warnings are printed
and do not fail the build. `layout` fails if a block leaves its region or if KiCad re-netted copper
of a block (section 5.1). `stats` fails on any PROBLEMS line. `layout` (and `standalone`) also
write the pin-escape rule areas `ESCAPE_<ref>` (courtyard + 1.0 mm, section 6.2) and print which ICs got one.

`--board PATH` makes `fill drc stats render netclasses dru` act on any board that has its
`.kicad_pro` and `.kicad_dru` beside it (every board this toolkit writes has).

## 3. What `new` puts on the board (and how it was checked)

- **Footprints**: every component of the netlist with its real footprint (project libraries in
  `lib/`, stock libraries in `/usr/share/kicad/footprints`), reference, value, the fields `LCSC`,
  `MPN`, `Manufacturer` and any other schematic field, pads on their nets with pin function and
  pin type, the symbol path (this is what schematic parity matches on).
- **Attributes**: DNP parts get `DNP` + "exclude from position files" and are still placed;
  non-BOM items (test pads, mounting holes, fiducials) get "exclude from BOM" + "exclude from
  position files". Current netlist: 971 footprints, 52 DNP, 40 not in BOM (ruling V10 added the
  ten bare test pads TP1101-TP1801, TP413, TP414).
- **Silkscreen** (ruling V11): every footprint stroke on F/B.SilkS below 0.15 mm (the KiCad libraries
  draw 0.12 mm) is widened to 0.15 mm as the footprint is loaded (`pcb.widen_silk`): 2044 strokes in
  886 footprints on the full board. KiCad's library comparison does not flag a stroke width (no new
  `lib_footprint_mismatch`); the wider outlines add 29 `silk_overlap` warnings between 0402 / 0603
  neighbours (47 -> 76), accepted by the ruling.
- **Board setup** (spec 05 section 3.1): 4 copper layers, stack-up JLC04161H-7628 with the real
  thicknesses (F.Cu 0.035 / prepreg 0.2104 / In1 0.0152 / core 1.0346 / In2 0.0152 / prepreg
  0.2104 / B.Cu 0.035, masks 0.015; Dk and loss tangent as in the spec), ENIG, impedance
  controlled, mask expansion 0.025, minimum web 0.10, vias tented both sides, the `rules` block of
  3.1 verbatim, track / via / pair size lists. The stack-up is written through a board template
  (text): the `pcbnew` Python API of 9.0.9 has no usable stack-up editor.
- **Net classes** (spec 05 3.2 + ARCHITECTURE M2, S10, S20): Default 0.20 mm / 0.15 clearance;
  RF75 0.14; RF50 0.35; USB90 0.28 with pair 0.28 / 0.20; Power 0.50 / 0.20 clearance. Patterns:
  the RF sheet's own list (`sheets/rf_frontend.netclass_patterns`), `RF_A_T*`, `RF_B_T*`,
  `TUN_RFIN_T*`, `USB_T*`, `/USB/HUBA_*`, `/USB/HUBB_*`, `/USB/USB_CONN_*`, `/USB/USB_UP_*`, `+*`,
  `/*/+*`, `VMID`, `VMID_C_T*`, `VIN_*`, `/Power/VIN_*`, `/Power/VMID_H`, `/Power/B1_SW`,
  `/Power/RF5V/B2_SW`, `SW_LX_T*`, `/Power/FAN_V`, `/Power/GND_JACK`. KiCad matches a pattern
  against the whole net name and `*` also matches `/`. `netclasses` prints the class KiCad
  resolved for every net and fails if a net lands in two classes or in the wrong one.
  Result on the current netlist: Default 524, Power 99, RF75 39, RF50 5, USB90 24 (691 nets
  including 128 single-pin `unconnected-...` nets): PASS.
- **Rule file**: `kicad/octotuner.kicad_dru` is cut out of spec 05 section 3.3 at build time
  (`rules.dru_verbatim()`) and changed only by the rulings of ARCHITECTURE sections 10 and 11
  (`rules.DRU_PATCHES`, `rules.DRU_ADDITIONS`; `python3 -m octopcb.build dru` prints the diff):

  | ruling | rule | change |
  |---|---|---|
  | L1 | "USB90 intra-pair skew" | `(constraint skew (max 0.25mm) (within_diff_pairs))`: without the option KiCad compares every USB90 net with the longest USB90 net of the board (10 false errors on the proof board) |
  | L2 | "Power track width" | `(min 0.20mm)` instead of 0.30 mm: neck-down to the land width at fine-pitch pins. The LENGTH of narrow Power track is limited by `stats` (section 6) |
  | L3 | "RF75 to other nets", "RF75 to coplanar ground" (tracks only), "RF75 to RF75", "USB90 to other nets" | condition gets `&& !(A.intersectsArea('ESCAPE_*') && B.enclosedByArea('ESCAPE_*'))`: waived for pin escapes inside an IC's escape zone (section 6) |
  | B1 | the same four rules | the zones `ESCAPE_<ref>` are the courtyards grown by 1.0 mm (the rule text is unchanged, the toolkit draws bigger areas). "RF75 to other nets", "RF75 to RF75" and "USB90 to other nets": `B.Type == 'track'` becomes `(B.Type == 'track' \|\| B.Type == 'via')`: a via of another net counts like a track outside the zones and is waived like a track inside one; `B.NetName != 'GND'` / `B.NetClass != 'USB90'` / `!= 'RF75'` stay, so GND vias (fences, shunt vias) and the pair partner are exempt. "RF75 to coplanar ground" names GND zones and tracks only: unchanged (GND vias exempt). The waived length is bounded by `stats` (1.5 mm per IC and net) |
  | L3 | new "Controlled-impedance tracks to copper pours" | `(A.NetClass == 'RF75' \|\| ... 'RF50' \|\| ... 'USB90') && A.Type == 'track' && B.Type == 'zone'`: clearance 0.40 mm to every pour of another net |
  | L4 | new "RF50 width" | `A.NetClass == 'RF50' && A.Type == 'track'`: track_width min = opt = max 0.35 mm |

  The two new rules sit at the end of the controlled-impedance block (a later rule wins in KiCad).
  The pour rule acts on zones only: pads, the pair partner and the pour of the track's own net
  keep their old clearances (measured on the proof board: L1 GND fill 0.400 mm from every RF75 /
  USB90 track, 0.150 mm from their pads). The zone filler obeys the rule, so pours pull back by
  themselves; DRC reports a pour that is too near only when the fill is stale.
- **Parity**: `kicad-cli pcb drc --schematic-parity` on the generated board: 0 differences.

Two facts about KiCad 9.0.9 that shape the DRC step (both re-proved in this session):

1. `kicad-cli pcb drc --schematic-parity` **segfaults** (exit 139) on the project as generated,
   because the tuner cell sheet uses `${SHEETNAME}` in net labels. `octopcb.drc` therefore runs DRC
   in a temporary staging directory with a mechanically expanded copy of the schematic (one copy
   of the cell sheet per instance, the variable replaced by the instance name; UUIDs untouched).
   The board on disk and the schematic in `kicad/` are not modified. Parity 0 on the full board
   proves the staged schematic gives the same components and nets as the exported netlist.
2. KiCad reports **at most 199 items per violation type** (and per parity type) and at most 499
   unconnected items. A count of 199 means "199 or more" (the summary prints `199+`). On a
   partial board hundreds of parts are "missing" on purpose; the toolkit drops those entries and
   checks itself that every part that should be on the board is there.

## 4. Blocks

A block is a Python module `design/pcb/blocks/<name>.py` (proof blocks live in
`design/pcb/demo/blocks/`):

| name | meaning |
|---|---|
| `NAME` | block name = file name |
| `REGION` | polygon `[(x, y), ...]` in the block's LOCAL frame. All copper and all courtyards of the block must stay inside (checked) |
| `PORTS` | list of `dict(name, net, x, y, layer, dir)` in the LOCAL frame with LOCAL net names; `dir` = `'N' 'E' 'S' 'W'`, the way the track leaves the block (`N` = towards -y). Copper within 0.75 mm of a port may cross the region border |
| `build(blk, route=True)` | the entry point. `blk` is an `octopcb.Block`. Return value: anything JSON-like (kept in `layout.json`) |
| `parts()` or `PARTS` | LOCAL references of every part the block places (the standalone build needs them before `build` runs) |
| `instances()` (optional) | list of `dict(name, origin, rot, refmap, netmap)`. Default: one instance at the board origin, unrotated, no maps (local frame = board frame) |
| `ALLOW_UNCONNECTED` (optional) | LOCAL net names the block leaves open on purpose (DRC then does not fail on them); use only for nets that another block completes |

Module names expected by `layout.py`: `cell`, `rf`, `usb`, `power`. A module that does not exist
is skipped with a note, so blocks can be brought up independently.

### 4.1 Transform rules

Everything a block does goes through its `Block` context, in LOCAL coordinates: millimetres, x
to the right, y **down**, origin = block origin. The context applies

- a rigid transform: rotation by 0 / 90 / 180 / 270 degrees about the block origin, then
  translation of the origin to `origin` (board mm). Rotation is KiCad's: positive =
  counter-clockwise on screen. It is applied to footprint positions **and orientations**, to
  tracks, arcs, vias, zones, rule areas, mask openings, graphics and text positions. Silkscreen
  text is kept readable (angle modulo 180). There is no mirroring: all parts stay on the top
  side (ruling S9);
- a reference map (LOCAL reference -> board reference) and a net map (LOCAL net -> board net):
  dicts or callables.

The tuner cell: write the block for cell 1 (references 11xx, nets `..._T1`, `RF_T1`,
`USB_T1_P/N`, `PWR_EN_1`) in the 40 x 33 mm cell frame of ARCHITECTURE 7.2, and publish

```python
from octopcb import floorplan
REGION = floorplan.CELL_REGION            # rect 0..40 x 0..33
PORTS = floorplan.CELL_PORTS              # RF_IN (20, 33) S, USB_N (19.76, 0) N, USB_P (20.24, 0) N, PWR_EN (23, 0) N
def instances():
    return floorplan.cell_instances()     # 8 instances: top row as drawn, bottom row rotated 180
```

`floorplan.cell_transform(k)` gives `((40 k, 13), 0)` for k = 1..4 and `((400 - 40 k, 92), 180)`
for k = 5..8 (ruling B4), i.e. exactly the two formulas of section 7.2; the maps are `ctx.cell_ref_map(k)`
(n -> n + 100 (k-1)) and `ctx.cell_net_map(k)`. A pad asked for through the context comes back in
LOCAL coordinates with LOCAL escape direction, so the same code is right for every instance.
Proof: `rtl_demo` is instantiated as cell 1 and as cell 8; the router finds the identical solution
in both (157.825 mm, 29 vias) and the standalone build of the rotated instance gives the same.

Grid: put part positions on the 0.05 mm grid (a note is logged otherwise). The router works on
that grid.

Since ruling B4 the bottom row runs east to west: `cell_transform(k)` gives `((40 k, 13), 0)` for
k = 1..4 and `((400 - 40 k, 92), 180)` for k = 5..8, i.e. local (x, y) -> board (400 - 40 k - x, 92 - y):
T5 at x 160-200, T6 120-160, T7 80-120, T8 40-80, so that the tuner numbers run clockwise round the
board and leaf B's port 1 (east end of its downstream edge) reaches T5 without a crossing. The
proof instantiates `rtl_demo` as cell 1 and as cell 8 (the bottom-row cell under cell 1).

### 4.2 Board-level helpers (`octopcb.floorplan`)

| call | meaning |
|---|---|
| `ZONES`, `ZONE[name]`, `zone_rect(name)`, `zone_at(x, y)`, `table()` | the zones table of 7.1 (x, y, owner, L3 net) |
| `outline(board)` | 240 x 105 mm outline, 2 mm corner radius, on Edge.Cuts |
| `mounting_holes(board)`, `fiducials(board)` | H401..H406 and FID401..FID403 at the decreed positions; `MOUNTING_HOLES`, `MOUNTING_KEEPOUT_R` (4.5 mm circle drawn on Dwgs.User), `FIDUCIALS`, `CONNECTORS` |
| `planes(board, box=None)` | the board planes: GND zones on L1, L2, L4 (priority 0), GND on L3 (priority 0) and the L3 rail planes of the table (VMID, +3V3) at priority 1: the split lines are the table borders (each rail piece is pulled back 0.05 mm, the fill keeps the zone clearance). Table rows of one rail that touch are merged into one zone, because KiCad reports abutting zones of equal priority as `zones_intersect`: since ruling L5 (corridor x 200-204, y 34-105) the four +3V3 rows usb_a, usb_root, usb_corridor and usb_b are ONE zone, and the corridor joins strip B over its full 4 mm width. Clipped to `box` on partial boards; a rail with no pad on a partial board gets no zone |
| `cell_transform(k)`, `cell_block(board, k)`, `cell_instances()`, `cell_port(k, name)`, `all_cell_ports()`, `CELL_REGION`, `CELL_PORTS`, `CELL_RING_GAPS` | section 7.2 (bottom row per ruling B4) |
| `cell_box(k)`, `cell_at(x, y)` | board rectangle of cell k; number of the cell that holds a board point |
| `LINK50_PORT` | the 50 ohm link at (40, 52.5) |

The 32 cell ports on the board (`python3 -m octopcb.build floorplan`; board mm, direction = the way
the track leaves the cell):

| cell | origin, rotation | cell box | RF_IN | USB_N | USB_P | PWR_EN |
|---|---|---|---|---|---|---|
| T1 | (40, 13), 0 | x 40-80, y 13-46 | (60.00, 46.00) S | (59.76, 13.00) N | (60.24, 13.00) N | (63.00, 13.00) N |
| T2 | (80, 13), 0 | x 80-120, y 13-46 | (100.00, 46.00) S | (99.76, 13.00) N | (100.24, 13.00) N | (103.00, 13.00) N |
| T3 | (120, 13), 0 | x 120-160, y 13-46 | (140.00, 46.00) S | (139.76, 13.00) N | (140.24, 13.00) N | (143.00, 13.00) N |
| T4 | (160, 13), 0 | x 160-200, y 13-46 | (180.00, 46.00) S | (179.76, 13.00) N | (180.24, 13.00) N | (183.00, 13.00) N |
| T5 | (200, 92), 180 | x 160-200, y 59-92 | (180.00, 59.00) N | (180.24, 92.00) S | (179.76, 92.00) S | (177.00, 92.00) S |
| T6 | (160, 92), 180 | x 120-160, y 59-92 | (140.00, 59.00) N | (140.24, 92.00) S | (139.76, 92.00) S | (137.00, 92.00) S |
| T7 | (120, 92), 180 | x 80-120, y 59-92 | (100.00, 59.00) N | (100.24, 92.00) S | (99.76, 92.00) S | (97.00, 92.00) S |
| T8 | (80, 92), 180 | x 40-80, y 59-92 | (60.00, 59.00) N | (60.24, 92.00) S | (59.76, 92.00) S | (57.00, 92.00) S |

Zone priorities: the board planes use 0 and 1. **A block-local zone must have priority >= 10**
(KiCad reports overlapping zones of equal priority as an error, `zones_intersect`).

## 5. Primitives (`octopcb.Block`), all in LOCAL coordinates

Points may be `(x, y)` tuples or `PadRef` objects.

| call | meaning |
|---|---|
| `blk.place(ref, x, y, rot=0, ref_text='fab')` | put a footprint. `ref_text`: `'fab'` (reference moved to F.Fab at the part centre, small; default), `'silk'` (keep the library's silkscreen reference), `'hide'`. A part can be placed once; a second block placing it is an error |
| `blk.place_facing(ref, target_pad, dist, lateral=0, pad='1', snap=0.05)` | place a two-terminal part with its **centre** `dist` beyond the outer end of `target_pad` along that pad's escape direction (`lateral` to the left of it), rotated so that its pad `pad` is the one nearest to the target. This is how a decoupling capacitor is put at a pin. `dist` is to the part centre: 1.2 mm suits an 0402, an 0805 needs about 1.9 mm (at 1.2 mm its land lies on the IC's lands). The board position is snapped to the 0.05 mm grid (`snap=None`: as computed) |
| `blk.pad(ref, num)` -> `PadRef` | pad-relative addressing. Fields: `x, y` (centre), `w, h` (extent along local x / y), `net` (board name), `layer` (`'F.Cu'` or `'*'` for through-hole), `side` (`N E S W` side of its footprint, `C` = centre pad), `ux, uy` (unit vector of the escape direction: outwards along the pad's long axis), `length`, `fine` (narrow elongated pad: QFN, WSON). Methods: `.xy`, `.out(d)` (point d from the centre along the escape direction), `.end(d)` (point d beyond the pad's outer end), `.side_pt(lateral, d)` |
| `blk.pads(ref)` | all numbered pads |
| `blk.track(net, pts, width=None, layer='F.Cu', corner=None, radius=0.3)` | polyline; returns the list of tracks made. `width` default = net class track width (RF75 0.14, RF50 0.35, USB90 0.28, Power 0.50, Default 0.20). `corner`: `None` (as given), `'45'` (insert doglegs so that every segment is at 0 / 45 / 90 degrees), `'chamfer'` (cut every corner by `radius`), `'arc'` (fillet with `radius`, real `PCB_ARC` objects). Layers: `'F.Cu' 'In1.Cu' 'In2.Cu' 'B.Cu'` or `'L1'..'L4'`. On F.Cu a straight segment is cut in two where it crosses the escape zone (courtyard + 1.0 mm, ruling B1) of a placed escape IC (section 6.2): place the IC before you draw its escapes |
| `blk.arc(net, start, mid, end, width=None, layer='F.Cu')` | one arc track (never cut, so never part of a waived pin escape) |
| `blk.neck(net, pts, width=0.2, layer='F.Cu')` | pin-width ordinary track (section 6): a Power neck-down or the escape of a pin beside an RF75 / USB90 pin; the same as `track` with a default of 0.20 mm and a refusal below 0.10 mm |
| `blk.via(net, x, y)` / `blk.via(net, point)` | through via 0.45 / 0.20; `power=True`: 0.60 / 0.30; `size=0.8`: 0.80 / 0.40. Blind, buried and micro vias do not exist here |
| `blk.ep_vias(ref, net=None, positions=None)` | real vias 0.45 / 0.20 at the positions of the footprint field `EP_VIAS` (ARCHITECTURE S3). The field is the text `"x,y;x,y;..."` in millimetres in the footprint's own frame (before its rotation), as stored by the `octo_tuner`, `octo_usb`, `octo_power` footprints and, since ruling S19, by `octo_rf:SOT-89-3_MiniCircuits_DF782`. The net of each via is the net of the pad under it; a position beside the lands (S19) becomes a GND via; `positions=[...]` for a footprint without the field |
| `blk.twist(net_p, net_n, start, direction, p_left, spread=0.55, extra_p=0.0, island=True, gnd_vias=True)` | ruling B3, the one P/N twist of a hub-to-hub link (HUBA, HUBB). `start`: point on the pair centre line, `direction`: unit travel vector, `p_left`: True if net_p is on the left of travel before the twist (it ends on the right). Both lines spread to +-`spread`, drop to L4 through one via each; the left line crosses under the other on L4 (3.2 mm) and comes up beyond it, the other comes up after 0.6 mm of L4 and crosses over on L1; both converge to the pair pitch, the shorter line gets 45 degree bumps (`extra_p` = how much longer net_p is in the rest of the link: the whole link comes out equal). Two vias per line, four GND vias beside the twist (ruling V4: one 0.60-1.00 mm from every signal via, four per island), an L3 GND island (In2.Cu, priority 12) under it. No two P / N segments on L1 face each other at a non-pair gap (KiCad's diff-pair coupling test would report them). Raises if an L4 piece exceeds 4 mm. Returns (end point on the centre line, report: lengths inside the twist, L4 lengths, vias). Geometry alone: `octopcb.twist.geometry()`; `twist.needs_twist((pad_p, pad_n), (pad_p, pad_n))` tells whether a link between two pad pairs can be planar. Put it within 10 mm of the leaf hub. Proof: `demo/blocks/twist_demo.py` |
| `blk.diffpair(net_p, net_n, centre_line, start=None, end=None, width=None, gap=None, compensate=True)` | edge-coupled pair from a centre-line polyline, mitred corners; width / gap from the class (USB90: 0.28 / 0.20). `start=(pad_p, pad_n)` / `end=(...)` fan the pair into two pads: the first (last) centre-line point must lie on the symmetry axis of the two pads, at least pad end + 0.12 mm + jog away. 0.5 mm pitch lands are entered at full width, 0.4 mm pitch lands through a 0.20 mm neck with one 45 degree jog (about 1.0 mm; spec 05 2.3 allows 2 mm). `compensate` adds 45 degree bumps to the shorter track until the skew is below 0.05 mm. Returns and stores a report: `length_p`, `length_n`, `skew`, `neck_length`, `bumps`, `ok` |
| `blk.fence(centre_line, pitch=2.5, offset=0.8, net='GND', sides='both')` | via fence along a polyline at `offset` from it; a via that would violate a clearance, a hole rule, a rule area or the block region is skipped. Returns `(placed, skipped)` |
| `blk.stitch(polygon, pitch=2.5, net='GND', margin=0.5, stagger=True)` | stitching vias on a grid inside a polygon; candidates that would violate anything are skipped. Returns `(placed, skipped)` |
| `blk.ring(polygon, width=1.0, gaps=[(x0, y0, x1, y1), ...], mask=0.4, via_pitch=2.5)` | ruling T9: a closed `width` wide GND band just inside the polygon, interrupted at the gap boxes, with a solder-mask opening strip on the outer part of the band and stitching vias on the inner part, beside the opening (spec 05 3.5). It is drawn where you say: it does not look for parts in its way |
| `blk.zone(net, layers, polygon, priority=0, clearance=None, connect='solid', min_width=None, name=None)` | copper zone on one or several layers. `connect`: `'solid'`, `'thermal'`, `'tht_thermal'` (reliefs on through-hole pads only: the board default), `'none'`. Defaults: clearance 0.15, minimum width 0.15, relief gap 0.25 / spoke 0.40, islands removed |
| `blk.keepout(layers, polygon, tracks=True, vias=True, copper=True, pads=False, footprints=False)` | rule area. The S1 layer-2 cut-out is `blk.keepout('In1.Cu', poly, tracks=False, vias=False, copper=True)`; a custom L3 split line is a narrow keep-out on `'In2.Cu'` |
| `blk.text(txt, x, y, layer='F.SilkS', size=1.0, rot=0, justify='center')` | text. Silkscreen needs size >= 1.0 mm and thickness >= 0.15 mm (rule "JLC silkscreen text"); `'F.Fab'` and `'Cmts.User'` are free |
| `blk.graphic_line`, `blk.graphic_circle`, `blk.graphic_poly` | graphics on any layer (a filled polygon on `F.Mask` is a mask opening) |
| `blk.router(**options).route(nets=None, exclude=(), priority=())` | section 7 |
| `blk.check_region()`, `blk.check_nets()` | lists of problems (the build calls both for every block; section 5.1) |
| `blk.to_board(p)`, `blk.to_local(x, y)`, `blk.port(name)`, `blk.board_ports()`, `blk.ref(r)`, `blk.net(n)`, `blk.netclass(n)` | conversions |

Write routes relative to pads, not as absolute numbers:

```python
sw = blk.pad('U1102', 24)                    # REG_OUT, 0.4 mm pitch, east side
l1 = blk.pad('L1104', 1)
k0 = sw.end(0.30)                            # 0.30 mm beyond the pad's outer end, straight out
k1 = (k0[0] + 0.45, k0[1] + 0.45)            # one 45 degree jog away from the neighbouring pin
blk.neck('SW_LX_T1', [sw.xy, k0, k1])        # pin-width copper inside the pad row
blk.track('SW_LX_T1', [k1, (k1[0], l1.y - 1.0), (k1[0] + 1.0, l1.y), l1.xy], 0.30)
```

### 5.1 The net name you pass is not the last word (KiCad re-nets copper)

Every time the connectivity is built (on every save and every zone fill) KiCad looks at each
connected group of copper. If the group contains pads of exactly one net, **every track, via and
copper line in it is silently given that net**. Proved in the review: a `USB_T1_P` track drawn
across a GND stitching via came back as a GND track, with no DRC error at all. Consequences:

- A track drawn with a wrong net name that only touches copper of another net is renamed, not
  reported as a short. What DRC shows afterwards is at most an `unconnected` item or a
  `track_dangling` warning on the net you meant, or a `track_width` error of the other net's class.
- A real short (the group holds pads of two nets) is left alone and reported as `shorting_items`.
- A wrong net map in a replicated block can hide the same way.

The build therefore remembers the net every primitive and the router asked for and compares after
the connectivity is built: `net check (copper re-netted by KiCad): PASS / FAIL` in the `layout` and
`standalone` output, one line per item, kept in `layout.json` under `net_check`. A failure fails
the step. If you plant copper with plain `pcbnew` calls, check it yourself (`blk.check_nets()`).

Coordinates: everything is converted to KiCad's nanometres with `octopcb.pcb.FROM_MM`, which
rounds. Do not use `pcbnew.FromMM` in block code: it truncates, and about 1 % of the values on a
0.05 mm grid come out 1 nm short (133.2 -> 133.199999). That was enough for two instances of one
block to be routed differently.

## 6. Neck-downs and pin escapes (read this before routing at a QFN pin)

All copper the toolkit writes is ordinary tracks, arcs, vias and zones: every rule of the rule
file sees it. (Before rulings L2 / L3 necks were net-tied copper lines that four rules could not
see; the toolkit writes none any more, and `stats` fails on any it finds.)

### 6.1 Power neck-downs (ruling L2)

A 0.4 mm pitch land is 0.20 mm wide with 0.20 mm to its neighbours: a full 0.30 mm Power track
cannot leave it. The rule file allows Power tracks down to **0.20 mm**; `blk.neck(net, pts)` draws
such a pin-width track (default 0.20 mm), and the router starts every Power connection at a
fine-pitch pad as a 0.20 mm neck that must reach wider copper of the net (a capacitor pad, a via)
within `neck_max` (3 mm). Below 0.20 mm DRC reports "Track width (board setup constraints min width
0.2000 mm)". The LENGTH cannot be limited by a KiCad rule, so `stats` measures it:

- narrow copper = Power-class tracks and arcs below 0.30 mm; pieces that meet outside a pad are
  one piece (a junction inside a land does not join them); only the length OUTSIDE the lands of
  the net counts;
- per pad: the sum of the pieces touching it; **more than 3.0 mm at one pad is a PROBLEM**
  ("Power net +1V2_T1: 3.91 mm of track below 0.3 mm at pad FB1104.1 (ARCHITECTURE L2 allows 3.0
  mm per pin)"); a narrow piece that touches no pad at all is a PROBLEM too;
- the table "Power neck-downs" lists every pad with its length (proof board: 58 pads, longest
  2.44 mm at C1133.1).

### 6.2 Pin escapes beside RF75 / USB90 pins (rulings L3, B1)

"RF75 to other nets" (0.60), "RF75 to coplanar ground" (0.40 to GND tracks), "RF75 to RF75" (1.50)
and "USB90 to other nets" (0.50) are track-to-track rules that no copper can meet at the
neighbouring pin of a 0.4 / 0.5 mm pitch package, nor in the first 0.3 mm outside its courtyard.
Rulings L3 and B1 waive them inside the **pin-escape zone** of the IC: its courtyard grown by
**1.0 mm**. In the rule file:

```
(B.Type == 'track' || B.Type == 'via') ... && !(A.intersectsArea('ESCAPE_*') && B.enclosedByArea('ESCAPE_*'))
```

- `ESCAPE_<ref>` is a rule area (F.Cu, no restriction of its own) equal to the courtyard of an IC
  (`U...`) that has a pad on an RF75, RF50 or USB90 net, **grown by 1.0 mm with round corners**
  (`rules.ESCAPE_GROW`). **The toolkit writes them** in `layout` / `standalone` from the courtyards as
  placed (proof board: ESCAPE_U1102, ESCAPE_U1802, ESCAPE_U302; on the full board 21 ICs: U1, U301-U304,
  U1k01 and U1k02 of every cell). Never draw or move one yourself.
- Waived = the RF75 / USB90 track (A) touches such a zone and the track **or via** of the other net
  (B) lies **entirely** inside one. Any piece of B outside the zones is checked in full; a via that
  straddles the zone border is checked in full too (no way around the rule).
- **Vias of other nets** (ruling B1) count like tracks in "RF75 to other nets", "RF75 to RF75" and
  "USB90 to other nets": outside the zones a non-GND via keeps 0.60 / 1.50 / 0.50 mm from the track.
  GND vias are exempt (fences, shunt vias, stitching): they keep the class clearance only; keep them
  0.40 / 0.30 mm from RF / USB tracks as the router does (their anti-pads cut L2: DRC cannot see it).
- The zones are on **L1 only**: an L4 (or L3) track inside a zone's outline is checked in full (proved:
  negative plant 29). A via straddling the zone border is checked in full, an arc entirely inside a
  zone is waived like a straight track (proved on `negative_b1.kicad_pcb`).
- Every straight F.Cu segment you or the router draw is cut where it crosses an escape zone, shrunk
  by half the track width + 0.015 mm, so the piece inside qualifies. Place the IC before you draw its
  escapes; arcs are never cut (an arc entirely inside a zone is waived all the same and counted by
  `stats`).
- **The waiver is bounded** (ruling B1): per IC (zone) and per other net, the length of that net's
  copper inside the zone that lies closer to an RF75 / USB90 track (one that touches a zone) than the
  rule asks must not exceed **1.5 mm** (`rules.ESCAPE_MAX_WAIVED`). `stats` measures it along the
  centre line of every enclosed F.Cu track and arc in 0.01 mm steps (a via counts with its diameter),
  lists every (IC, net) with its length, smallest gap and the controlled nets it runs beside, and
  fails the build above 1.5 mm: "U302 / net EE_SDA_T1: 2.00 mm of copper inside ESCAPE_U302 lies closer
  to USB_T1_N than the rule (ARCHITECTURE B1 allows 1.5 mm per IC and net)". The rules measured are the
  ones the rule file waives: RF75 beside RF75 1.50, beside GND tracks 0.40 (GND vias exempt), beside
  anything else 0.60; USB90 beside anything but USB90 and GND 0.50. RF50 has no track-to-track rule
  (class clearance and the 0.40 mm pour rule only), so nothing is waived beside it.
- KiCad cannot say "inside the zone of the same IC": the rule waives A touching any zone and B inside
  any zone. `stats` counts B under every zone that encloses it, whatever IC A belongs to.
- The router may end the escape stub of a pin beside an RF75 / USB90 track inside the zone (an
  `escape`: 0.10-0.30 mm beyond the land) and keeps the full track-to-track distance everywhere else,
  also for Power necks; its vias of other nets keep 0.60 / 0.50 mm from RF75 / USB90 tracks (router
  r8), GND vias 0.40 / 0.30 mm. It never uses the zone waiver beyond its stubs: the rest is yours.

Why not `intersectsCourtyard()`: it is true for a whole segment that merely touches a courtyard.
The negative test keeps a planted track (plant 26, one unsplit segment from inside the U302
courtyard to 0.36 mm beyond the grown zone, 0.30 mm beside the USB_T1 pair): reported 6 times with
the escape zones, 2 times with `intersectsCourtyard('U*')` in their place.

**Consequence (settles the open point of the first toolkit README and docs/layout/usb.md F1):** the boxed-in pins - USB2514B
VDDA33 pin 5 between pair DN2 and the straps, pins 29 / 32 beside the upstream pair, RTL2832U pin 42
(+1V2_USB, with C1140 next to it) - escape as ordinary tracks inside the grown zone. Keep what runs
beside the pair short: `stats` prints its length per pin net (proof board: the router's +3V3_HUB1 neck
of U302 pin 5 beside a USB_T2_P stub, 1.316 mm at 0.26 mm, waived and within the bound).

### 6.3 What `stats` fails on (PROBLEMS)

RF75 / RF50 / USB90 track of a width other than 0.14 / 0.35 / 0.28 (0.20 neck); an RF75 / RF50 /
USB90 net with a via or a track off F.Cu, **except** the hub-to-hub twist of ruling B3 on
`/USB/HUBA_P/N` and `/USB/HUBB_P/N` (below); any track on In1.Cu (L2 is unbroken GND, no DRC rule
forbids it); more than 3 mm of Power track below 0.30 mm at one pad, or narrow Power track at no
pad; any net-tied copper line; **more than 1.5 mm of waived copper per IC and other net** inside a
pin-escape zone (ruling B1, section 6.2); and the rulings of section 0.1, each line naming the item:
`V1: <ref> at (x, y): courtyard|land d mm from the long edge y = 0|105`; `V2: pair <name>: <net> d mm
from the edge of the L2 GND plane at (x, y), L mm of the pair's track closer than 1.0 mm`; `V3: via [net]
at (x, y): w mm of mask to the opening of <ref>.<pad>` (or `copper inside the mask opening of ...`);
`V4: <net> via at (x, y): no GND via ...`, `... the L3 GND island at (...) holds n GND via(s)`, `... k of
n points 0.5 mm around the L4 pieces are not in the L4 GND fill (first at (x, y)); L4 copper of <nets>
borders the gap`; `V11: <ref>|board silkscreen: n silk stroke(s) below 0.15 mm (thinnest w mm, first at
(x, y))`. V2 and V4 need filled zones (`build fill` first; they report it otherwise).

Hub-to-hub twist (ruling B3, `rules.TWIST_*`, table "hub-to-hub twists" in the stats output), per line
of HUBA / HUBB: 0 or exactly 2 vias and the same number on P and N (DRC's "USB90 via count" only caps
at 2); at most 4.0 mm of track on L4 and none on L2 / L3; vias but no L4 piece; every L4 piece, grown
by 0.2 mm, over L3 GND copper (the island; the disc around the twist's own vias is not tested; the
board must be filled); every via within 10 mm of the leaf hub's pin of the same net (U302 / U303 pin
31 = P, 30 = N; skipped while the hub is not placed).

## 7. Router

`blk.router(...)` returns a grid maze router bound to the block; `.route()` runs it.

What it does:

- Obstacle map from the real geometry on the board at that moment: pads (true shapes), tracks,
  arcs, vias, necks, holes, rule areas, board edge, and the block region. Required distance per
  pair of items mirrors the rule file: class clearances (0.15, Power 0.20), track and neck to RF75
  track 0.60 (GND 0.40), track and neck to USB90 track 0.50 (waived only for an escape stub inside
  the IC's escape zone, section 6.2), via holes 0.20 / pad holes 0.45 hole to hole,
  tracks 0.50 from the edge, own-net vias 0.13 from own SMD pads (no via in or at a pad: 0.10 mm of
  mask web to the land's opening, ruling V3; 0.10 before it), vias of other
  nets 0.60 / 0.50 mm from RF75 / USB90 tracks (ruling B1, router r8; the rule file checks it), and no
  GND via within 0.40 / 0.30 mm of an RF / USB track (keeps anti-pads out of their reference
  plane - DRC cannot see that). Zone fills are not obstacles: zones are re-poured afterwards.
- A* on a 0.05 mm grid, 8 directions, at most 45 degrees of turn per grid step (no acute
  corners), layers L1 + L4 by default (`layers=('F.Cu', 'B.Cu', 'In2.Cu')` adds L3), through vias
  (Default 0.45 / 0.20, Power 0.60 / 0.30), tracks Default 0.20, Power 0.30 mm.
- Fine-pitch pads (QFN, WSON) are left by a straight stub along the pad axis first (0.30 mm
  beyond the pad end, else 0.20 / 0.10 mm; a GND pin next to an exposed pad of GND is tied straight
  inwards instead). Beside an RF75 / USB90 track that touches the IC's escape zone the stub may end
  inside the zone (an escape, section 6.2, 0.10-0.30 mm beyond the land); what follows it keeps the
  full track-to-track distance.
- Plane nets: a net with a zone on L2, L3 or L4 that covers the spot (GND; VMID and +3V3 where
  their L3 plane is) gets a via beside each pad group, at most `fanout_max` (4 mm) of track away.
  A pad group that cannot reach the plane within that length is joined to other copper of the net
  by an ordinary track instead. A net whose plane lies elsewhere on the board (+3V3 in the power
  zone, where layer 3 is VMID) is routed as an ordinary net in that region (before the review it
  failed there with "no path within 4.0 mm" on every pad).
- A wire never enters the pad row of its own fine-pitch pads: it leaves from the end of the
  escape stub. (Before the review a cornered search went back along its own stub, through the
  land and out between the lands, or left the stub end backwards at 135 degrees: legal copper,
  DRC-clean, but an acute corner and a dead spur. Two such places were in the stress-test board.)
- Power nets on fine-pitch pins start as a 0.20 mm neck (section 6.1, an ordinary track) that
  must reach wider copper of the net (a capacitor pad, a via) within `neck_max`.
- Every straight F.Cu segment it writes is cut at the border of the escape zone of an escape IC
  (courtyard + 1.0 mm, section 6.2); lengths and vias are not affected.
- Rip-up and re-route: when a connection finds no way, the search is repeated with the copper of
  the other nets that THIS router call routed passable at a price; the nets the best path
  crosses are ripped up and routed again right after. Escape stubs and everything that was on
  the board before the call (your waypoint routes, other blocks) are never touched. A net is
  ripped at most `rip_limit` (3) times. A second pass starts with the nets that failed.
- It never routes RF75, RF50 or USB90 nets, and never moves a part.
- The solution is found in the LOCAL frame and cached per identical obstacle picture.
- Report (also in `layout.json`): per net `status` (`routed` / `partial` / `failed`), `length`,
  `vias`, `connections`, `ripped`, `failed` (which pad group and why), totals, seconds.

```python
r = blk.router(layers=('F.Cu', 'B.Cu'), neck_max=4.0)
rep = r.route()                              # every Default / Power net with pads in the region
rep = r.route(nets=['EE_SCL_T1', 'EE_SDA_T1'])            # only these
rep = r.route(exclude=['XTAL_I_T1', 'XTAL_O_T1'], priority=['SW_LX_T1'])
```

Options: `region` (polygon, default the block region), `layers`, `pitch` (0.05), `planes`
(`'auto'` or `{net: layer}`), `widths` / `via` (`{class or net: value}`), `via_cost` (1.5 mm),
`plane_via_cost`, `layer_cost`, `bend_cost`, `stub`, `neck_width`, `neck_max`, `fanout_max`,
`max_expand` (search limit per connection), `passes` (2), `rip_limit`, `rip_cost`, `verbose`.

What it cannot do, and what to do instead:

| limit | consequence / workaround |
|---|---|
| critical nets | RF, USB pairs, crystal, IF pair, switch nodes: draw them by waypoints BEFORE calling the router; it routes around them with the right spacing |
| a Power pin on a fine-pitch package with no part of its net within `neck_max` | "no path within 3.0 mm". Put the decoupling capacitor / bead at the pin (`place_facing`), or draw that connection yourself. The neck stays on L1 and never takes a via. The same net then shows a second line "...: no reachable target terminal": that is the rest of the net failing to reach the stranded pin, not a second fault. Pins of 0.5 mm pitch are necked too (the land is 0.25 mm wide), although a 0.30 mm track would just fit |
| it does not place parts | walls of capacitors directly in front of a pad row leave no escape; stagger them (two rows) or leave 0.6 mm lanes |
| no length or pair matching, no shielding, no teardrops | waypoints |
| one track width per net (per class or per net via `widths`) | draw wide power paths yourself; let the router do the decoupling stubs |
| a via lands where the zone OUTLINE of the plane net is, it does not know the fill | if the fill has a hole there, DRC reports the pad as unconnected |
| zone fills are not obstacles | a routed track may cut a block-local pour into pieces (islands are then removed by the fill) |
| the grid | a pad centre off the 0.05 mm grid still works for ordinary pads; a fine-pitch pad off the grid is logged ("stub end not on a node") and may fail |
| accuracy | the map is exact at the grid nodes; between nodes a track can come at most 2.5 um closer to a convex corner than computed, inside KiCad's own 5 um tolerance. DRC stays the arbiter: always run it |
| speed | pure Python; see below |
| L3 routing | `layers=('F.Cu', 'In2.Cu')` was run in the review on the tuner group (26 of 27 nets, 29 mm of track on L3, DRC 0 errors). A track on L3 cuts the plane there: keep them short and away from RF and USB |

Speed and tips. Measured here (4 cores, one used): the proof block (30 parts, 17 nets, 0.4 mm
pitch QFN-48) 8 s; the hub block (9 parts, 4 nets) 1.3 s; see section 12 for the whole-cell
stress test. Time goes into connections that fail: a failed search floods the region.
- Give the router a good placement first; look at the `routes` image after `--no-route`.
- Route in groups: several `route(nets=[...])` calls, or two routers with smaller `region`
  polygons (the grid covers only the region's bounding box).
- `passes=1` while iterating; `verbose=True` prints one line per pass.
- A failing net is named with the pad group and the reason; fix the placement there, or draw
  that net by waypoints and let the router do the rest.

## 8. Worked example: a complete block

`design/pcb/demo/blocks/usb_demo.py`, built and DRC-clean in the proof and standalone
(`python3 -m octopcb.build standalone usb_demo`: 0 errors, 0 unconnected, 0 parity, 7 s):

```python
"""Leaf hub A (U302) with its rail parts in USB strip A, and the USB90 pair USB_T1_P / USB_T1_N
from the hub's port-1 pins to the port of tuner cell 1.
Frame: origin at the top-left corner of the strip piece; y = 13 is the border to the cells."""
from octopcb import geom

NAME = 'usb_demo'
REGION = geom.rect(0.0, 0.0, 60.0, 13.0)
PORTS = [                                                  # where the pair leaves towards cell 1
    dict(name='T1_N', net='USB_T1_N', x=19.76, y=13.0, layer='F.Cu', dir='S'),
    dict(name='T1_P', net='USB_T1_P', x=20.24, y=13.0, layer='F.Cu', dir='S'),
]
ALLOW_UNCONNECTED = []
PAIR_Y = 5.85                                              # the pair runs east at this height
HUB_X = 49.8                                               # makes the pair 40 mm from pad to pad
# Ruling V1: every part keeps 3.0 mm (lands and courtyard) from the long edge y = 0: the two north-side
# caps lie along the pin row (pad 1 straight above the pin) and the hub sits 1.1 mm lower than before.


def parts():
    return ['U302', 'FB331', 'C330', 'C331', 'C332', 'C333', 'C334', 'C335', 'C336']


def instances():
    return [dict(name=NAME, origin=(40.0, 0.0), rot=0)]


def build(blk, route=True):
    # placement: the hub so that the middle of its pads 1 / 2 lies on the pair's centre line
    blk.place('U302', HUB_X, PAIR_Y + 1.75, 0)
    dm, dp = blk.pad('U302', 1), blk.pad('U302', 2)        # USBDM_DN1, USBDP_DN1 (west side)
    assert dm.net == blk.net('USB_T1_N') and dp.net == blk.net('USB_T1_P')
    for ref, pin in (('C331', 5), ('C332', 10), ('C333', 15), ('C334', 23)):
        blk.place_facing(ref, blk.pad('U302', pin), 1.20, 0.0, pad='1')    # one 100n per rail pin
    for ref, pin, side in (('C335', 29, 1), ('C336', 36, -1)):             # north row: along the row (V1)
        q = blk.pad('U302', pin)
        blk.place(ref, q.x + side * 0.48, round(q.end(0.81)[1], 2), 0 if side > 0 else 180)
    blk.place('C330', HUB_X + 6.4, PAIR_Y - 1.0, 90)                       # 10u bulk
    blk.place('FB331', HUB_X + 6.4, PAIR_Y + 2.2, 90)                      # +3V3 (pad 1) -> +3V3_HUB1
    blk.ep_vias('U302')                                                    # 9 GND vias in the masked cross

    # the pair: centre line from the hub pads to the cell port, two 45 degree bends
    y_mid = (dm.y + dp.y) / 2
    x_start = dm.end(0.60)[0]
    port_x = (PORTS[0]['x'] + PORTS[1]['x']) / 2
    rep = blk.diffpair('USB_T1_P', 'USB_T1_N',
                       [(x_start, y_mid), (port_x + 3.0, y_mid), (port_x, y_mid + 3.0), (port_x, 13.0)],
                       start=(dp, dm))
    blk.fence([(x_start - 1.0, y_mid), (port_x + 3.0, y_mid), (port_x, y_mid + 3.0), (port_x, 12.0)],
              pitch=5.0, offset=1.2)                       # ground-return vias beside the pair

    # the rest (rail, decoupling, the two reset pins, +3V3 and GND to their planes): the router
    rr = blk.router(layers=('F.Cu', 'B.Cu')).route() if route else None
    return {'usb': rep, 'router': rr}
```

What happens: the hub rail `+3V3_HUB1` (Power, six 0.5 mm pitch pins) is joined by necks to its
capacitors and by a 0.30 mm ring around the package; `+3V3` at the bead gets a via into the L3
+3V3 plane of the strip; every GND pad gets a via into L2 / L4; pins 26 / 27 (`LEAFA_EN`) are
joined. The other end of the pair is drawn by the cell block from its port to U1102 pads 40 / 41.

## 9. `layout.py`

`layout.py` builds the board in this order: `floorplan.outline`, `mounting_holes`, `fiducials`,
`planes`, then every instance of every block module in `BLOCKS`, then `integrate(board)`
(tracks that cross zone borders, from PORTS to PORTS; ARCHITECTURE 7.3 says who owns what).
The integrator makes his own `Block(board, 'integrate', region=...)` and uses the same
primitives; ports of all blocks are in `layout.json` (`ports`, board coordinates).

`octopcb/skeleton.py` is the same board without block modules (`python3 -m octopcb.build skeleton`):
outline, holes, fiducials and planes, every other part parked. It is what the real board is between
netlist changes and the integration of the blocks.

## 10. Standalone workflow (iterate on one block without touching the real board)

```
python3 -m octopcb.build standalone cell                 # first instance (cell 1)
python3 -m octopcb.build standalone cell --instance 4    # by index, or by instance name
python3 -m octopcb.build standalone cell --no-route      # placement and waypoints only (fast)
```

writes `design/pcb/standalone/<block>/<block>.kicad_pcb` with only the block's parts, at the
instance's REAL board position, an outline 3 mm around the block region, the planes of the
floorplan under it (GND on L1 / L2 / L4, the L3 table), then runs the region check, zone fill,
DRC with parity (parts of other blocks are not reported as missing), stats and images
(`standalone/<block>/render/`). Ports end at the region border; a track that ends there is
reported as `track_dangling` (warning) - that is expected in standalone.

Loop: edit the block, `standalone <block> --no-route`, look at `..._routes.png`; then with the
router; read the DRC summary; zoom with
`python3 -m octopcb.build --board standalone/cell/cell.kicad_pcb render --zoom 53,15,66,28`.

## 11. Reading the DRC output

```
DRC demo.kicad_pcb: 0 error(s), 3 warning(s), 0 unconnected item(s) (0 not on the allow list), 0 parity difference(s) (199 'missing footprint' entries ignored: parts deliberately not on this board)
  by violation type:
        2  warning  track_dangling
        1  warning  isolated_copper
  by region:
        1  warning  integrate
        2  warning  rtl_demo_T8
  RESULT: PASS
```

- "by region" attributes each item to the first block region that contains it, then to the
  floorplan zone (`zone:spine`), so you see whose problem it is.
- `--details N` prints items with coordinates in board mm; subtract your block origin (or use
  `blk.to_local`) to get block coordinates.
- Frequent types: `clearance` (the message names the class or rule and the actual distance),
  `track_width` (rule name; a MINIMUM of a custom rule is worded "board setup constraints min
  width 0.2000 mm" (Power) / "0.3500 mm" (RF50) by KiCad although it comes from the rule file; a
  maximum names the rule), `items_not_allowed` (RF75 off L1),
  `diff_pair_gap_out_of_range`, `skew_out_of_range`, `hole_clearance`, `hole_to_hole`,
  `solder_mask_bridge` (a mask opening spans copper of two nets: usually a part on the ground
  ring or a track through a land's mask opening), `zones_intersect` (two zones, same priority),
  `courtyards_overlap`, `silk_overlap` / `silk_over_copper` (warnings), `isolated_copper`
  (a zone piece with no connection: warning), `track_dangling` (warning).
- "unconnected by net" lists every open net as `allowed` (on the allow list) or `NOT allowed`.
- Parity types: `missing_footprint`, `extra_footprint`, `net_conflict`,
  `footprint_symbol_mismatch` (value, footprint, DNP or BOM attribute differs).
- Counts stop at 199 per type (section 3).

## 12. Proof (`python3 -m octopcb.build demo`), results of this session

Board: a 68 x 96 mm window of the real floorplan (same coordinates, same L3 table), 71 real parts.

| block | content |
|---|---|
| `rtl_demo_T1` | cell 1's RTL2832U U1102 (QFN-48, 0.4 mm pitch) with 29 parts: decoupling, beads, the 1.2 V inductor, straps, LED. EP vias from `EP_VIAS`, the switch node and the USB pair by waypoints, 17 nets by the router, a piece of the ground ring with the port gap, stitching |
| `rtl_demo_T8` | the same block rotated 180 degrees with the cell-8 reference and net maps (ruling B4: T8 is the bottom-row cell at x 40-80) |
| `usb_demo` | hub U302 and the USB90 pair to the cell-1 port (section 8) |
| `rf_demo` | RF_T1 between R11 and C1101: 0.14 mm, two 45 degree bends as arcs, via fence, an L2 cut-out rule area, a local zone with stitching |
| `twist_demo` | ruling B3: `blk.twist()` on a free-standing piece of the HUBA pair in strip A, south-west of U302 (both ends open) |
| `integrate` | VMID link on L4 between the two VMID plane pieces |

Results after rulings B1-B4 and V1-V4 / V11 (toolkit as described here; 54 s for the whole target,
`determinism` 34 s; the phase-3d additions are summarised first):

- **Phase 3d (rulings V1-V4, V11).** Clean board: `stats` PROBLEMS none, and each new check reports its
  margin. V1: 71 parts, closest C335 at 3.085 mm (courtyard). V2: HUBA 9.01 mm, USB_T1 5.17 mm, USB_T8
  3.56 mm, with 34 anti-pads closed. V3: 258 vias checked, 27 EP_VIAS exempt, smallest web 0.105 mm (VMID
  via to FB1807.1). V4: the four twist vias have their GND via at 0.757 / 0.808 mm, the island holds 4 GND
  vias, and the L4 ring is 238 of 238 points in one GND piece. V11: 147 strokes in 62 footprints widened,
  0 below 0.15 mm.

  Changes to the proof that came with the rulings:
  - `usb_demo.PAIR_Y` 4.75 -> 5.85: the hub and its pair sit 1.1 mm lower, C335 / C336 now along the north
    land row (V1).
  - `twist_demo` y 9.0 -> 10.0: its new GND vias would otherwise land in C331.2's opening.
  - The router's via-to-land gap went from 0.10 to 0.13 mm (V3). The cell instances now route 160.065 mm
    with 31 vias (was 157.825 / 29), the hub block 39.979 mm with 8 vias.

  The third negative copy (`negative_v.kicad_pcb`, stats only) holds **10 planted faults, all reported,
  and 7 clean cases just inside the limits, all silent**:
  - V1: C330 courtyard at 2.95 mm (reported); C335 at exactly 3.00 mm and C334 parked off the board
    (silent).
  - V2: the USB_T8 pair at 0.90 mm from the plane edge (reported); USB_T1_P at 1.05 mm with an EE_SCL_T1
    via 0.30 mm beside it, whose anti-pad must not count as plane edge (silent).
  - V3: a via 0.10 mm beyond C1135.1, web 0.075 (reported); a GND via in a mask window of the U302 exposed
    pad, not an EP_VIAS position (reported); a via 0.13 mm beyond FB331.1 and the EP_VIAS centre via
    (silent).
  - V4: one twist GND via removed (two HUBA_N vias and the 3-via island reported); an LED_A_T1 L4 track
    0.20 mm beside the twist (L4 ring reported, naming LED_A_T1); the HUBA_P via that keeps its GND via
    (silent).
  - V11: a 0.12 mm board silk line and a C1136 stroke set back to 0.12 mm (reported); C1135 at 0.15 mm
    (silent).
- layout 15 s; region check PASS; net check PASS; pin-escape zones ESCAPE_U1102, ESCAPE_U1802,
  ESCAPE_U302 (courtyards + 1.0 mm). Router r8 with the 0.13 mm via-to-land gap: 17 / 17 nets,
  160.065 mm, 31 vias in each cell instance; 4 / 4 nets, 39.979 mm, 8 vias in the hub block. 478
  track segments, 285 vias.
- DRC with the real rule file and parity: **0 errors, 0 parity differences**, 2 unconnected items
  (HUBA_P / HUBA_N: the free twist piece is not joined to U302 pins 31 / 30; on the allow list of
  `twist_demo`); 7 warnings, all expected: the open ends of the twist piece (4 x `track_dangling`),
  the cell-8 pair ends at its port (2 x `track_dangling`; the proof has no USB strip B), and the +3V3
  plane piece of strip B has nothing on it (`isolated_copper`).
- Twist (`blk.twist`, HUBA, start (85.3, 10.0), travelling west): 5.182 mm per line inside the twist,
  P = N = 6.282 mm over the piece, L4 3.186 mm (P) and 0.600 mm (N), 2 vias per line, four GND vias
  (V4), L3 GND island poured inside the +3V3 plane, farthest via 9.39 mm from U302.31 / 8.01 mm from
  U302.30. `stats`
  whitelists it (table "hub-to-hub twists": L4 over L3 GND yes).
- `stats`: PROBLEMS none; 58 pads with a Power neck-down, the longest 2.44 mm (C1133.1, +1V2_T1);
  no net-tied copper line; no waived copper inside the zones (no Power or signal pin of the proof
  sits beside a drawn USB / RF track).
- Pour gaps measured on the filled board (ruling L3): L1 GND fill **0.400 mm** from every RF75 /
  USB90 track (7 nets), **0.150 mm** from their 17 pads (pads keep the class clearance).
- Nets deliberately not routed (their partner parts are not on the proof board, so DRC has
  nothing to connect): `+1V2_USB`, `+3V3_ADC`, `VCMI`, `ADC_IP`, `ADC_IN`, `AGC_OD`, `T_SCL`,
  `T_SDA` of T1 and T8; USB_T8_P/N end at the cell-8 port.
- USB_T1_P and USB_T1_N: 38.907 mm each from U302 pads 2 / 1 to U1102 pads 40 / 41, skew 0,
  L1 only, no via, 0.28 mm with 2 x 1.0 mm of 0.20 mm neck at the 0.4 mm pitch pads.
  RF_T1: 39.995 mm, 0.14 mm, L1 only, no via, 32 fence vias. Stitching in the cell block: 23
  vias placed, 12 candidates skipped because they would have violated a clearance.
- Negative test on three copies: **58 planted findings, every one reported** (DRC or, where DRC cannot,
  `stats`) **and 13 waived / exempt / clean plants, every one silent** (main copy 46 + 5, `negative_b1`
  2 + 1, `negative_v` 10 + 7; the V cases are listed above). The 33 of the earlier rounds: 0.10 mm
  clearance, RF75 0.20 mm wide, RF75 on B.Cu, 0.40 mm intra-pair skew, a Power track 0.15 mm wide
  (below the L2 floor; `stats` also reports it as narrow Power copper at no pin), a cut net, a pad on
  the wrong net, a wrong value, a removed part, three vias on a USB90 net, a pair with 0.35 mm gap,
  two RF75 nets 0.86 mm apart, a signal 0.40 mm from an RF75 track, a GND track 0.30 mm from it, a
  signal 0.30 mm from a USB90 track, a via 0.35 / 0.15 (drill, diameter, annulus), two via holes
  0.10 mm apart, a track and a via 0.10 mm from the edge, a 0.08 mm track, 0.6 mm silkscreen text,
  a Power neck 0.08 mm from a track, a net-tied copper line 0.08 mm from a track (DRC clearance +
  `stats`), RF50 tracks 0.20 and 0.50 mm wide ("RF50 width"), 4.2 mm of 0.20 mm Power track at
  FB1104.1 (`stats`: 3.91 mm outside the land > 3 mm), a GND pour 0.15 mm from a USB pair and a VMID
  pour 0.15 mm from an RF50 track ("Controlled-impedance tracks to copper pours"; stale fill, see
  section 3; every one of these violations is between one track and one zone, never a pad or the
  pair partner). Ruling B1:
  - USB_T2_P drawn out of U302 pad 4 beside the router's +3V3_HUB1 neck of pad 5 (0.26 mm, the
    boxed-in pin of the USB root): all of it inside the grown zone, **not reported** by DRC, counted by
    `stats` (U302 / +3V3_HUB1 1.316 mm, within 1.5 mm). Under ruling L3 alone the neck piece outside
    the courtyard was reported;
  - an IRRC_T1 track 1.3 mm beyond the U302 courtyard (0.3 mm beyond the zone), 0.30 mm from
    USB_T1_N: **reported** ("USB90 to other nets");
  - an EE_SCL_T1 via 0.30 mm from USB_T1_N outside any zone: **reported**; a GND via at the same
    distance: **silent**;
  - 2.0 mm of EE_SDA_T1 inside ESCAPE_U302 beside the pair (a via 0.30 mm away, counted with its
    0.45 mm diameter, and 1.55 mm of 0.10 mm track 0.25 mm away): both **silent** in DRC, `stats`
    PROBLEM "U302 / net EE_SDA_T1: 2.00 mm ... (ARCHITECTURE B1 allows 1.5 mm per IC and net)";
  - one unsplit VCMI_T1 segment (0.10 mm wide) from inside the U302 courtyard to 0.15 mm beyond the
    zone: **reported** (5 items); with `intersectsCourtyard('U*')` in place of the escape zones only 1 of
    the 5. It ends at x = 85.25 so that it keeps 0.16 mm from the C331.2 GND via the router now puts at
    (84.95, 6.90); touching it, KiCad would re-net the plant to GND;
  - a T_SDA_T1 via 0.40 mm from an RF_T1 track: **reported** ("RF75 to other nets"); a GND via 0.30 mm
    from it: **silent** ("RF75 to coplanar ground" names GND zones and tracks only);
  - ADC_IP_T1 0.30 mm from USB_T2_N, both on B.Cu inside the outline of ESCAPE_U302: **reported** (the
    zones are L1 rule areas);
  - on a second copy (`negative_b1.kicad_pcb`, the space beside the pair is taken on the first): a
    T_SCL_T1 via straddling the border of ESCAPE_U302, 0.30 mm north of USB_T1_N: **reported** (a via at
    the zone edge is no way around the rule); a 0.71 mm VCMI_T1 arc entirely inside the zone, 0.30 mm
    south of USB_T1_P: **silent** (KiCad treats an arc as a track) and counted by `stats` (0.709 mm).
  Ruling B3: a third via on HUBA_P (DRC "USB90 via count" and `stats`: 3 vias, unequal counts), 4.5 mm of
  HUBB_P on L4 (`stats`: > 4 mm, not over L3 GND), 1 mm of HUBA_N on L4 over the +3V3 plane (`stats`: not
  over L3 GND), and the three vias of USB_T1_P are a `stats` PROBLEM too (only HUBA / HUBB are
  whitelisted). The test also fails if KiCad re-netted any planted copper.
- Determinism: two builds in fresh processes give byte-identical board files (zones filled) and
  identical `layout.json` (re-run after rulings V1-V4 / V11: sha256 2ab32404..., 1 198 688 bytes).
- Real board (`python3 -m octopcb.build skeleton`, from the B2 netlist): 961 footprints, 9 placed
  (holes, fiducials), planes poured, **0 errors, 0 parity differences**, `stats` PROBLEMS none; the
  build exits 1 only because of the unconnected items of the 952 parked parts (499 listed, KiCad's
  limit) and prints 199+ `silk_overlap` warnings of the parked parts. The L3 fill is one +3V3 piece
  (strip A, root, corridor x 200-204 down to y = 105, strip B: ruling L5), three VMID pieces (cells
  top, cells bottom, power) and GND elsewhere (fill areas identical to the board before B2). `netclasses`
  on the new board: Default 524, Power 99, RF75 39, RF50 5, USB90 24: PASS.
- Whole-cell router stress test (`python3 -m octopcb.build standalone cell_stress`, 6 minutes):
  all 86 parts of cell 1 in the 40 x 33 mm cell, the RTL2832U group as in `rtl_demo`, the other
  56 parts shelf-packed 0.7 mm apart with no electrical sense, every non-critical net given to
  the router. Result (router as left by the review): 51 nets tried, 36 complete, 15 not
  complete, 1070 mm of track, 149 vias, 96 rip-ups, 362 s for two passes, and **0 DRC errors** on
  what was routed (before the review: 33 complete, 364 s, and two acute corners at stub ends). Read it as: the
  router's output is clean even when it is cornered, it does not rescue a placement without
  escape lanes, and failures are what costs time (the 17 nets of the sensible `rtl_demo`
  placement take 8 s). A whole cell with a real placement has not been timed: nobody has laid one
  out yet. The target "a few minutes per cell" is plausible, not proved. **Not re-run** after
  rulings L2 / L3 (router r7: necks now keep the RF / USB track-to-track distances, which can only
  make it stricter near RF and USB tracks; the stress board has none) nor after ruling B1 (router r8:
  vias of other nets keep 0.60 / 0.50 mm from RF75 / USB90 tracks; the stress board has none either,
  and the proof board routes identically under r7 and r8).

### 12.1 Independent review (second engineer, scratch boards, own scripts)

- Board from the netlist: 961 footprints = 961 components; all 2732 numbered pads compared with
  the netlist by an independent parser (0 differences; 3 pad numbers occur twice on a
  footprint), every netlist node has a pad; value, footprint id, symbol path, LCSC, MPN, DNP, BOM
  and position-file attributes of every part; the 52 DNP parts equal `kicad/out/octotuner_dnp.csv`;
  stack-up and board rules read back from the file and through `pcbnew`. Parity on the full board
  is 0 and it reports a planted net change, value change, DNP change and a removed part.
- Transforms: `rtl_demo` built at rotation 0 and then at 90 / 180 / 270 and as cells 3, 5 and 8;
  the expected board is the rotation-0 board rotated by pcbnew's own `Rotate()`. Footprint
  positions and orientations, all 115 pads (position, orientation, extent, net) and all 298
  tracks, vias, necks and mask shapes match to the nanometre, router output included (after the
  `FROM_MM` fix; before it two instances differed in 21 routed items). The cell reference and net
  maps were checked on every pin of the 86 cell parts for all eight cells (2048 pins, 0 wrong).
- A harder router case: R860 U1101 with the 40 parts within two net hops, placed by a greedy
  placer of the reviewer (0402 parts at the pins, the rest nearest to what they connect to):
  27 nets tried, 26 complete in 10 s, 187 mm, 53 vias, DRC 0 errors. The open net is a pin whose
  stub end is fenced in by a Power track the router laid across the pin row - draw the rail by
  waypoints or give it `priority`. Geometry audit of every routed board (own script): no track
  through a foreign pad, no via in an SMD land other than the exposed-pad vias, every segment at
  0 / 45 / 90 degrees, no acute corner between two segments.
- Measured on the proof board: exposed-pad vias equal the `EP_VIAS` field (also on the rotated
  part), GND, 0.45 / 0.20, via centre 0.30 mm from the nearest paste window; ring copper free
  from x = 58.5 to 64.0 on the USB edge (decree: 18.5-24.0 local), ring vias 0.125 mm from the
  mask opening; fence vias 0.88 to 1.15 mm from the line centre for `offset=0.9` (grid snap);
  pair 0.28 / 0.20 with 2 x 1.02 mm of 0.20 mm neck, both nets 40.007 mm; the L2 rule area has
  0.000 mm2 of zone copper inside it after refill; the L1 pour stays 0.40 mm from the RF75 track.

## 13. What DRC does NOT check for you

DRC with the rule file is the arbiter for everything it can see. These things it cannot see; the
second column says who checks them.

| not checked by DRC | checked by |
|---|---|
| length of narrow Power track (> 3 mm below 0.30 mm at one pad) | `stats` (PROBLEM) |
| any track on L2 (In1.Cu must be unbroken GND); RF75 / RF50 / USB90 tracks off L1 or with vias; widths of RF / USB tracks against the allowed set | `stats` (PROBLEM) |
| net-tied copper lines (a `PCB_SHAPE` with a net): seen for clearance, invisible to every track rule | `stats` (PROBLEM) |
| the track-to-track distance of copper of another net (track, arc or via) inside a pin-escape zone (courtyard + 1.0 mm; waived, rulings L3 / B1) | `stats`: listed per IC and net with its length and gap; more than 1.5 mm per IC and net is a PROBLEM |
| that the waived copper belongs to the IC whose zone the RF / USB track touches (KiCad tests "A touches a zone, B inside a zone", not "the same zone") | `stats` counts B under every zone that encloses it |
| the hub-to-hub twist (B3): 0 or exactly 2 vias per line (DRC "USB90 via count" only caps at 2), equal counts on P and N, <= 4 mm of L4 per line, L4 pieces over L3 GND, vias within 10 mm of the leaf hub | `stats` (PROBLEM) |
| which cell sits where (B4: bottom row east to west) and whether the RF_Tk / USB_Tk / PWR_EN_k tracks of a block end at the port of cell k (parity sees nets, not positions) | `floorplan.cell_port(k, name)`; DRC unconnected items once both ends exist |
| copper re-netted by KiCad (a wrong net name that only touches other copper is silently renamed) | `layout` net check (section 5.1) |
| copper or courtyards outside the block region | `layout` region check |
| GND vias beside RF / USB tracks (exempt from the track-to-track rules since B1: fences, shunt vias; their anti-pads sit in the L2 reference) and any via beside an RF50 track (RF50 has no track-to-track rule); L3 split lines under RF / USB tracks (ARCHITECTURE 7.1). Vias of OTHER nets beside RF75 / USB90 tracks ARE checked by DRC since B1 (outside the zones) | router keeps GND vias 0.40 / 0.30 mm away; your own vias and splits: reviewers |
| RF_LINK50 length 85-100 mm (S25), branch lengths <= 100 mm (R4), pair length to the port | `stats` "controlled nets" lengths; the rf / usb author |
| stale zone fill: DRC checks the fill as it is | `fill` before `drc` (`all`, `standalone` and `demo` do) |
| placement rules of spec 05 4.6 (1.0 mm around a QFN, part gaps), crystal within 3 mm of the R860 clock pins, decoupling distance | the block author; reviewers (courtyards may touch, that is all DRC knows) |
| exposed-pad via positions (S3), two ground vias at every RF shunt capacitor (R4), fence and stitching pitch, ring geometry (T9 / L6) | the primitives (`ep_vias`, `fence`, `stitch`, `ring`) and the reviewers |
| a pour clearance to RF / USB **pads** (0.15 mm, the class value: the 0.40 mm rule is for tracks) and track-to-pad distances of RF / USB tracks (class clearance only) | by design (spec 05 3.2); reviewers where it matters |
| current capacity of Power copper, thermal relief of pads, silkscreen polarity marks (4.6) | the block author |
| more than 199 items of one violation type (KiCad stops listing) | the DRC summary prints `199+` |
| V1: parts (lands, courtyard) within 3.0 mm of the long edges y = 0 / 105 | `stats` (PROBLEM) |
| V2: a USB90 pair within 1.0 mm of the edge of its L2 GND plane (anti-pads excluded) | `stats` (PROBLEM; filled board) |
| V3: a via whose tented copper keeps less than 0.10 mm of mask to an SMD land's opening, own net included (KiCad's mask-bridge check sees only openings of different nets; vias are tented) | `stats` (PROBLEM); the router keeps 0.13 mm |
| V4: the GND return vias and L4 GND around the hub-to-hub twists | `stats` (PROBLEM; filled board) |
| V11: silkscreen strokes below 0.15 mm (DRC checks silk TEXT thickness only) | `stats` (PROBLEM); footprints are widened on load |

## 14. Known limitations and open points

- **Settled by ruling B1**: the boxed-in pins (USB2514B VDD33 pin 5 between two pairs, pins 29 / 32,
  RTL2832U pin 42) escape inside the grown zone; `stats` bounds the waived length (section 6.2).
- **Escape zones overlap** where two escape ICs sit within 2 mm of each other's courtyard; the rule
  file cannot tell the zones apart (section 13), `stats` counts the copper under each zone.
- **The block modules predate B2 / B4**: `blocks/usb.py` draws the upstream twists onto L301's old
  pads; `blocks/rf.py` computes the bottom-row RF ports with the old formula (`CELL_PORT`). Until their
  authors update them, `all` on the real board does not pass; `skeleton` does.
- **Rulings V1-V4, V11** (section 0.1) are measured approximations, stated so you can argue with them:
  V1 takes the courtyard for the body (stricter than the body by the library margin) and the long edges
  at y = 0 / 105 on every board; V2 closes every hole of the L2 fill that lies within 0.40 mm of a via or a
  plated hole (an anti-pad) and keeps every other hole and the outline as plane edges; V3 exempts a via
  only at an `EP_VIAS` position of a footprint (`blk.ep_vias(ref, positions=[...])` vias of a footprint
  WITHOUT the field are checked like any via); V4 samples the ring every 0.05 mm and needs the L4 GND pour
  within 0.50 mm of every L4 piece; V11 leaves filled silk shapes without a stroke alone.
- The twist primitive draws a fixed construction (spread 0.55 mm by default, L4 pieces 0.6 / 3.2 mm);
  with a larger spread the L4 piece grows by about 2.8 mm per mm of spread and `blk.twist` refuses more
  than 4 mm.
- **KiCad re-nets copper** (section 5.1): the net check of the build is what catches it.
- KiCad reports one clearance error per track unless asked; the toolkit asks
  (`--all-track-errors`). Counts are still capped at 199 per type.
- **In-process rebuilds are not byte-identical** (pcbnew keeps library state, the UUID sequence
  shifts); one build per process is (the `determinism` target uses fresh processes).
- **Rule file**: the deviations from spec 05 3.3 are the rulings L1-L4 and B1 (section 3); spec 05 itself
  still shows the verbatim text. Rules of spec 05 still not exercised by a planted violation:
  inner-layer track width, plated-hole-to-track and non-plated-hole rules, pad hole size / annulus,
  "JLC hole to hole, pads", silkscreen to pad.
- Removing an item through the pcbnew Python proxies (`board.Remove(track)` while Python still
  holds the object) can corrupt SWIG's type table: later calls return bare `SwigPyObject`s.
  Reshape items in place, or build a fresh board.
- The ring, tracks, vias and zones you draw by waypoints are not checked while drawing: DRC
  tells you. Only `fence`, `stitch`, the ring's vias and the router look at obstacles.
- `diffpair` handles pad pairs whose axis is the pair's axis (two neighbouring pads on one side
  of a package). Length compensation is a row of small 45 degree bumps on the longest straight.
  A pair cannot be routed by the router.
- `place_facing` is for two-terminal parts. Parts are top side only; bottom side placement is
  not implemented (ruling: all SMT on top).
- Thermal reliefs follow the board default (through-hole pads only) per zone; a per-pad override
  is not offered.
- Images are plotted from the A3 page of the board: a board must lie inside 0..420 x 0..297 mm
  (the real floorplan does). The `routes` view removes zone fills; the per-layer views show the
  real copper.
- `kicad-cli pcb render` (3D) works here without a display but shows no component bodies unless
  the 3D model libraries are installed.
- The PGA-103+ (U1) ground vias sit beside its lands (S19): `blk.ep_vias('U1')` makes them GND
  vias; the rf author must pour the GND copper under the mask that joins them to pad 2, as the
  footprint description says.
- Not verified: opening / saving the generated board in the KiCad GUI; Gerber, drill and
  position file export (the DNP and BOM attributes those need are set and were checked through
  the API only).
