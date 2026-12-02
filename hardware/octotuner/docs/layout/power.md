# Power block layout (zone "Power" x 204-240 / y 34-105)

Status: **done for the block** (continuation of the interrupted run, ruling B10). Everything is drawn by code
(pours, tracks and vias by waypoints relative to pads); the router is not used. Nothing is left open inside
the block; what crosses the zone border is published as PORTS (section 4).

Sources (all mine): `design/pcb/blocks/power.py` (placement, copper, silkscreen, PORTS),
`design/pcb/blocks/power_geo.py` (pours from rectangle unions, via groups, the overlap-checked silkscreen placer),
`design/pcb/blocks/power_check.py` (the measurements DRC does not make; quoted below).

```
cd hardware/octotuner/design/pcb
python3 -m octopcb.build standalone power          # build, fill, DRC + parity, stats, images (about 10 s)
python3 blocks/power_check.py                      # distances, hot loops, SW area, THT keep-away, hole, ports
```

What the earlier engineer left (`power.py` placement only, `power_geo.py` helpers, nothing proved) was kept where it
was right (BUCK1 in the data sheet orientation with the bank east of L401, the west input column, J401 / L403 /
C401 / C402) and changed where it was not: BUCK2 moved from the south-west to the south-east (farthest from the
cells), J402 / LED / C404 / test pads moved, the TP406 placement removed (rf block, B7), boot / signal parts
re-placed so that every pin can actually be escaped, and all copper, the VMID via block, the ties, silkscreen
and the checks are new.

## 1. Result of the last run (all numbers from that run)

| Check | Result |
|---|---|
| kicad-cli DRC, project rules, schematic parity | **0 errors, 0 unconnected items, 0 parity differences**, 6 warnings (199 "missing footprint" entries ignored: other blocks' parts) |
| warnings | 3 x `silk_edge_clearance`: J401's library silk outline ends 0.1 mm beyond x = 240 (the jack's front face is on the edge, as J1 / B7); 2 x `track_dangling`: the port ends +3V3 (204, 40) and +5V5_PRE (206, 103); 1 x `isolated_copper`: the usb +3V3 L3 plane piece inside the 3 mm margin of the standalone outline |
| silkscreen | no `silk_overlap`, no `silk_over_copper` |
| region check / net check | PASS / PASS |
| stats PROBLEMS | **none**; Power neck-downs: 1 pad, U404.4 (VMID_H) 1.61 mm at 0.20 mm (limit 3.0) |
| board | 77 footprints, 120 track segments, 158 vias (105 x 0.45/0.20, 53 x 0.60/0.30), 19 block zones |
| track length | Default 101.5 mm (L1 63.6, L4 37.9), Power 185.6 mm (L1 82.0, L4 103.6); no RF75 / RF50 / USB90 copper |
| nets changing layer | VIN_PROT (15 vias), +5V5_PRE (4), VMID_PG (2); no switch node off L1 |

Nets complete inside the block: every power net. Nets that end at a PORT or a plane: +3V3 (port), +5V5_PRE
(port), VMID (L3 plane + two L4 ties), GND (L2 plane). `ALLOW_UNCONNECTED` is empty.

I looked at: the composite, each copper layer, the routes view (L1 red over L4 blue, fills removed), a silk +
mask view and a silk + fab view of the whole zone, and zooms of 15-22 mm width (BUCK1, BUCK2, input column,
north row; `standalone/power/render/power_{buck1,buck2,input,north}_{top,routes}.png`) where 0402 lands are
clearly visible. Fixed after looking: the C404 reference had landed inside the jack outline (courtyards are now
silkscreen obstacles), D403's reference sat under the Q401 label, VMID_PG sat between two pads, the L1 GND pour
crept under the jack-side half of L403 (2.99 mm2, now 0.000), the L4 VIN strap covered U401's PGND via rows (now
notched so they reach the L4 ground), two GND vias lay inside the BUCK1 input loops (removed), C404's body was
2.65 mm from J401.3 (now 3.00).

## 2. Placement (board mm; LOCAL = BOARD, one instance at the origin)

```
 y 34  +--------------------------------------------------------------+
       | TP408 TP411   C427 TP404     C421..C424 (22 uF, VMID south)  |
       | U404 hub LDO   +-------------+                     VIA BLOCK  |
       | +3V3 -> (204,40)| L401 6.8uH |  C425..C429 (VMID north) 8x0.6 |
       | VMID_A tie(L4) |  VMID land N|                                |
       | TP402  D401    |  SW land  S |   (east edge: VMID sense, L1)  |
       | C403 FB401 C412 C414 U401 C413 C411                           |
       | D402 R401  TP409 boot  CVCC/BIAS/FB  TP405        TP410       |
       | Q401 (tab S)   LED      U401 ref   TP403      C404 220 uF     |
       |  VIN_FUSED     "12 V DC (9-20 V), centre +"                   |
       | F401  L403  C401 C402   J401 (axis y 78, front face on x 240) |
       | VMID_B tie(L4) TP401  TP422   EN/FB  U402  SS                  |
       | F  R403         C431 C432        L402 (10 uH, SW land north)  |
       | A  J402   TP412 C436/C437/C438   +5V5_PRE -> L4 -> (206,103)  |
 y105  +--------------------------------------------------------------+   hole H404 (236,101) r 4.5 kept clear
```

- **Input column (west)**: J401 -> L403 (rot 180, input pads east; C401 / C402 between it and the jack, lands
  3.0 mm from J401.1) -> F401 (vertical) -> Q401 (DPAK, tab = drain south towards F401, leads north) -> D402 /
  R401 at the leads -> VIN_RP strip north (x 204.3-207.3) -> D401 TVS (K west on the strip, A east with its own
  group of 4 power vias), C403 and FB401 east of the strip, TP402 at its north end. FB401's VIN_PROT pad drops
  into the L4 strap through 2 power vias.
- **BUCK1** (U401 at (221.3, 56.0) rot 90, L401 11.0 mm north of it): the orientation of the LM61460 data sheet
  figure 11-2 (SW pin 10 north into the inductor, VIN2/PGND2 west, VIN1/PGND1 east, signal pins south). Bank of
  2 x 4 x 22 uF east of L401's VMID land, VMID pads facing a strip between the rows.
- **Hub LDO** U404 in the north-west corner, OUT and IN on one line (y 40.0): C454 / C453 west, C452 / C451 east,
  FB403 north of the IN side, R419 (VMID_PG pull-up) between TP408 and U404.
- **BUCK2** (U402 at (225.5, 87.5) rot 0): the TPS62933 data sheet figure 12-2 arrangement, south-east, below the
  jack. Its centre is 25.5 mm from the nearest tuner cell box; U401's is 21.5 mm, L402 27.7 mm against L401
  21.3 mm (BUCK2 is the farther converter; the jack occupies the east edge between them).
- **J402** fan header in the south-west (pin 1 at (209.5, 96.5)), R403 above it, its ruling-S16 text along its
  west side. C404 (bulk, + west) north of the jack; the LED (R402, D403) between Q401 and BUCK1.
- Polarised parts: Q401 tab south, D401 / D402 cathode west, D403 cathode east, C404 + west, J401 / J402 pin 1
  marked by the footprints. 0402 parts on the 0.05 mm grid; every position is relative to an anchor (U401,
  L401, U402, U404, Q401, L403, J401) or a pad.

## 3. Data sheet layout guidelines (followed literally) and the distances achieved

Distances from `power_check.py` section 1 ("gap" = copper edge to copper edge of the two lands, "centres" =
land centre to land centre); the 100 nF input capacitors keep the 1.0 mm QFN body gap of spec 05 4.6.

LM61460 (DS 11.1 / fig. 11-2):

| Guideline | Done | Distance |
|---|---|---|
| CIN at both VIN/PGND pairs, smallest loop, symmetric | C414 at pins 12/11 (west), C413 at pins 8/9 (east), on L1, GND pad at PGND, VIN pad at VIN, **no via in either loop** | gap 0.725 to each pin; loop through the pad centres 6.25 mm, enclosed 2.30 / 2.29 mm2 |
| bulk input next to them, VIN strap on a lower layer joining both pairs | C412 / C411 (10 uF) beside them, joined by L1 VIN bands; both bulk caps drop into the L4 VIN_PROT strap (2 power vias each) | bulk VIN pad 4.0 mm from the VIN pin |
| CBOOT short, SW connection under the device between VIN2 and RBOOT, RBOOT at CBOOT/RBOOT pins | 0.30 mm SW trace leaves pad 10 under the package in the 0.75 mm gap between pins 12 and 13 to C415; R411 vertical at pins 13 / 14 | R411-pin 13 0.725, R411-pin 14 1.255, C415 SW pad 4.175 (via the under-package trace) |
| CVCC close to VCC and AGND, short wide traces | C416 directly south of pins 2/3, 0.25 / 0.30 mm traces | 1.668 / 1.525 |
| feedback divider at FB, VOUT sense away from SW / inductor | R417 (RFBB) straight below pin 4 (0.20 mm), R416 / R418 / C418 beside it; VMID sensed at the 8-via block after the capacitors, 0.30 mm L1 line along the east edge (8.57 mm from L401's courtyard at its nearest; the nearest SW copper is 3.61 mm away, at the divider end beside the IC) | R417-pin 4 3.02 (CVCC sits between, as in fig. 11-2) |
| GND plane under the IC, AGND/PGND to it next to the capacitors | L2 unbroken; 6 GND vias within 2 mm of each PGND land, none in a land; AGND via at C416's GND pad | 6 / 6 |
| SW area small | trapezoid pad 10 -> land, 1.55 mm long, 1.4 mm wide at the package; SW pour fill 3.67 mm2 (with the pad / land overlap) + 2.31 mm2 of boot trace (incl. 2.3 mm to TP409) | |
| RT, EN at their pins | R413 0.62 from pin 6; R414 / R415 east on the VIN band | 0.620 / 2.730 |
| thermal | no exposed pad: heat via the PGND / VIN pins into the L1 pours, PGND vias to L2 and L4 (the L4 strap is notched under the via rows) | |

TPS62933F (DS 12.1 / fig. 12-2):

| Guideline | Done | Distance |
|---|---|---|
| 0.1 uF as close as possible to VIN / GND | C432 under the west pins: pin 3 -> VIN pad, pin 4 -> GND pad, L1, no via in the loop | VIN 1.717 / GND 0.775; loop 6.21 mm, 1.57 mm2 |
| input / output capacitors, inductor, IC on one layer, wide VIN / GND with vias | C431 beside C432 (VIN pour, 2 power vias to L4), output pour joins L402's VOUT land to C436 / C437 / C438 with 2 power vias to L4 | C431 2.80 |
| SW short and wide | pin 5 straight down into L402's SW land (pour 1.1-1.4 mm wide, 2.35 mm long) + the 1 mm boot connection; fill 4.92 mm2 | |
| BST cap and resistor near BST and SW, > 10 mil | R435 at pin 6 (0.25 mm), C433 beside it, its SW pad joined to the land (0.30 mm / pour) | R435 0.495 |
| feedback divider near FB, separate VOUT trace, away from SW | R434 / R436 straight above pin 8 (0.67 / 0.94), R433 next to R436 (FBT node 1.17 mm), sense on L4 from the output pour's east end (at L402's VOUT land) up the east side of L402, 16.86 mm; in plan view 1.78 mm from the nearest SW copper (C433's SW pad on L1), with the L2 GND and L3 VMID planes between | |
| SS and RT near the IC | C434 east of pin 7 (beyond the boot parts), RT open (500 kHz) | 4.20 |

Hub LDO: C454 0.54 from OUT, C452 0.69 from IN, the 10 uF one land further; EP vias at the `EP_VIAS` positions (2,
in the masked street), GND pins 2 / 3 / 5 tied into the exposed pad.

## 4. PORTS (published in `blocks/power.py`)

| Name | Net | Board x, y | Layer | Dir | What is there |
|---|---|---|---|---|---|
| +3V3 | +3V3 | 204.0, 40.0 | F.Cu | W | 0.60 mm track end; meets the usb block's port `+3V3` (204.0, 40.0, F.Cu, E) exactly |
| +5V5_PRE | /Power/RF5V/+5V5_PRE | 206.0, 103.0 | B.Cu | W | 0.80 mm L4 track end (0.12 A); the rf block's port is (38, 100) B.Cu E |
| VMID_A | VMID | 204.0, 44.0 | B.Cu | W | 3.0 mm wide L4 VMID copper (x 204.0-207.6, y 42.5-45.5) with 6 power vias into the L3 VMID plane; level with the top cell row (y 13-46) |
| VMID_B | VMID | 204.0, 86.0 | B.Cu | W | the same at y 84.5-87.5, level with the bottom cell row (y 59-92) |
| VMID_PLANE | VMID | 222.0, 70.0 | In2.Cu | C | the L3 VMID plane under the whole zone (floorplan) |
| GND | GND | 222.0, 70.0 | In1.Cu | C | L2 |

## 5. Critical nets (by waypoints)

| Net | Layer | Width | Length | Vias | Remark |
|---|---|---|---|---|---|
| B1_SW | L1 | pour + 0.30 track | pour 1.55 mm long; track 7.71 mm | 0 | boot connection under the package; 2.3 mm of it reaches TP409 (the sheet's "frequency" pad); westmost copper x 214.10 |
| B1_CBOOT / B1_RBOOT | L1 | 0.25-0.30 | 5.30 / 1.55 mm | 0 | |
| B1_FB / B1_FF | L1 | 0.20 | 5.73 / 1.01 mm | 0 | |
| VMID sense (R416 / C418) | L1 | 0.30 | 39.03 mm | 0 | from the via block (after the capacitors) along x 239.35, then west at y 60.95 |
| B2_SW | L1 | pours | 2.35 mm pin to land | 0 | westmost copper x 225.75 |
| B2_BST / B2_BSTC | L1 | 0.25 / 0.30 | 1.10 / 1.52 mm | 0 | |
| B2_FB / B2_FBT | L1 | 0.20 | 3.62 / 1.17 mm | 0 | |
| +5V5_PRE sense | L4 | 0.30 | 16.86 mm | 2 | east of L402, under L2 / L3 |
| +5V5_PRE out | L4 | 0.80 | about 21.8 mm to the port | 2 power | |
| VMID out | L1 pour | 2.9-5.4 mm | land -> bank -> via block | 8 x 0.60/0.30 after the caps | + 12 tie vias, R412 BIAS feed via, FB403 feed via |
| VIN path | L1 pours | VIN_JACK 3.05, VIN_CM 2.5-3.3, VIN_FUSED 9 x 9 (+ L4 copy), VIN_RP 3.0 | | VIN_FUSED 8 x 0.60 to L4 | J401 pads: thermal reliefs 0.30 / 0.60 mm (hand soldering) |
| VIN_PROT | L4 strap + 0.80 mm L4 lines; L1 bands 0.87 mm (pin pitch) | strap 105 mm2 | 64.9 mm of L4 line | 15 power | |
| VMID_PG | L1 0.20 + L4 0.20 | | 4.1 + 37.9 mm | 2 | slow open drain, U401 -> TP405 -> R419 |

## 6. Other measurements (`power_check.py`)

- **10 mm rule**: switch-node copper westmost at x 214.10 (B1_SW, TP409 pad) and 225.75 (B2_SW); L401 courtyard
  from x 214.705, L402 from 223.905. No switch-node copper on L2-L4.
- **Through-hole keep-free (spec 05 4.4)**: nearest SMT land / assembled SMT body (F.Fab outline) to J401.1
  3.02 / 3.05 mm (C402), J401.2 4.34 / 4.42 (R433), J401.3 5.54 / 3.00 (C404), J402.1 3.50 / 3.52 (R403),
  J402.2 3.15 (TP412, bare pad) / 3.52 (R403). Courtyards come closer (down to 2.38 mm, the TP412 ring).
- **Mounting hole H404 (236, 101)**: nearest block copper or courtyard 4.81 mm (the +5V5_PRE L4 line).
- **GND_JACK island**: pads C401.2, C402.2, J401.2, J401.3, L403.2 only; board GND on L1 under the jack-side half
  of L403: 0.000 mm2. GND_JACK meets GND only through L403 2-3.
- **VMID**: 8 power vias after the capacitors (east of x 237.5), 6 per tie, 22 VMID vias in all.
- **Hot loops**: 0 vias inside any of the three input-loop polygons.

## 7. Silkscreen

- Ruling texts, exactly: "12 V DC (9-20 V), centre +" north of the jack body; "FAN = VIN (9-20 V)  1 = +  2 = -"
  along the west side of J402 (vertical, reading upwards; the 28.9 mm line does not fit horizontally between
  x 204 and the mounting-hole circle).
- References on silk: U401, U402, U404, J401, J402, L401, L402, L403, Q401, D401, D403, F401, C404, TP410, TP412,
  TP422. Net names at every test pad: VIN_JACK, VIN_RP, VIN_PROT, VMID, VMID_PG, +3V3, B1_SW, GND (TP410 / 411 /
  412 / 422).
- References kept on F.Fab only: all 0402 / 0603 passives (rule), FB401 and D402 (no free spot within reach;
  D402's cathode bar is on silk), and the references of TP401-TP405, TP408, TP409, TP411 (net name only, no room
  for a second line).
- The placer (`power_geo.Silk`) keeps every text 0.15 mm from pads, other silkscreen and courtyards (text over a
  part body would be hidden), inside the zone and outside the 4.5 mm hole circle.

## 8. Left for the integrator

1. **+3V3**: nothing to draw if the usb block keeps its port; both tracks end on (204.0, 40.0) on L1.
2. **VMID ties**: from VMID_A (L4, y 42.5-45.5) and VMID_B (L4, y 84.5-87.5) across the corridor x 200-204 to the
   cell rows' L3 VMID pieces (vias in a free spot of T4 / T5 or of the corridor's west edge). Carries up to about
   1.75 A per row: keep the L4 copper >= 3 mm wide. **Conflict**: LEAFB_EN runs down the corridor on L4 at
   x 202.3 (usb port (202.3, 44) S): each tie crossing needs LEAFB_EN to hop to L1 locally (it is a slow line; the
   HUBB pair is at x 200.2-200.7 on L1), or the tie must cross where LEAFB_EN is not.
3. **+5V5_PRE**: L4 from (206, 103) along strip B to the rf port (38, 100).
4. **H404** at (236, 101) and the fiducials; the block keeps 4.81 mm from the hole centre.
5. On the full board the L3 VMID piece of this zone is separate from the cell pieces until the ties exist
   (floorplan split at x 204).

## 9. Deviations from ARCHITECTURE sections 7 and 11 (and the brief), with reasons

1. **J402 is not right beside J401** (M4 "near the DC jack"): it is in the same corner of the board, 17 mm
   south-west of J401.1. Directly beside the jack there is no room for an 8.5 x 6.9 mm header with 3 mm SMT
   keep-free and a 28.9 mm text line; BUCK2 takes the space south of the jack because it has to be the
   converter farthest from the cells.
2. **The fan text runs vertically** (reason in section 7). The jack text is horizontal.
3. **Test pad references** are on silk for TP410, TP412, TP422 only; the others show the net name and keep the
   reference on F.Fab (section 7). FB401's and D402's references are on F.Fab only.
4. **J401's library silkscreen** overhangs the board edge by 0.1 mm (3 warnings), as accepted for J1 (B7).
5. **+3V3 port on L1**, not L3: it meets the usb block's L1 port at the same point (the usb block owns the
   corridor's L3 +3V3 plane).
6. **VMID feedback sense** is 39 mm long (L1, 0.30 mm): sensing after the capacitors at the via block is what the
   brief asks; the line runs along the east edge, 8.57 mm or more from L401's courtyard; only its last millimetres
   at the divider (beside U401's signal pins) come within 3.61 mm of SW copper.
7. **C434 (soft start) 4.2 mm from pin 7** and the bulk 10 uF capacitors 4.0 mm from the VIN pins: the space at
   the pins is taken by the 100 nF input capacitors and the boot parts, which the data sheets rank first.
8. **BUCK1 thermal copper on L4 is partial**: L4 under U401 is the VIN_PROT strap the data sheet asks for; the
   strap is notched so that the PGND via rows reach the L4 ground, and L2 is the main heat spreader.

## 10. Toolkit notes (nothing in `octopcb` was changed)

- The router does not see zones, so it would cut block pours; the block draws every connection itself instead.
- `blk.stitch()` checks clearances against tracks, pads and vias but not against zone outlines; stitching is
  limited to rectangles that hold no pour of another net (`STITCH` in power.py).
- Silkscreen placement: the toolkit has none; `power_geo.Silk` does it (pads, silk, courtyards as obstacles).
- Narrow Power copper: the two feedback sense lines are on Power-class nets (VMID, +5V5_PRE) and are therefore
  drawn 0.30 mm wide (ruling L2 limits 0.20-0.29 mm Power copper to 3 mm per pin).

## 11. What a reviewer should look at

- BUCK1 input loops and the under-package boot trace (`power_buck1_routes.png`): the 0.30 mm SW trace in the
  0.75 mm gap between pins 12 and 13 keeps 0.225 mm to both.
- The SW copper area of BUCK1 including the 2.3 mm extension to TP409 (the sheet wants the pad on the node).
- BUCK2's boot capacitor C433: its SW pad is joined to L402's land by a 1 mm pour beside the land.
- VMID path: L401 land -> strip between the capacitor rows -> 8 vias; the L3 plane then carries up to 3.5 A
  west to the ties (0.5 oz, about 30 mm wide).
- The fan text orientation and the J402 position (deviations 1-2).
- UNVERIFIED (from docs/footprints/power.md, unchanged by layout): J402 circuit-1 side, the TO-252 position on the
  AOS land pattern, the JLCPCB rotation of polarised parts (C404, D401, D402, D403, Q401, U401-U404).
