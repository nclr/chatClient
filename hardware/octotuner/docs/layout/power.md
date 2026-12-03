# Power block layout (zone "Power" x 204-240 / y 34-105)

Status: **done for the block** (continuation of the interrupted run, ruling B10), and **phase 3d fixes done**
(rulings V1, V3, V9, V10, V14, V16 power part, V23; section 12). Everything is drawn by code
(pours, tracks and vias by waypoints relative to pads); the router is not used. Nothing is left open inside
the block; what crosses the zone border is published as PORTS (section 4, unchanged in phase 3d).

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
| kicad-cli DRC, project rules, schematic parity | **0 errors, 0 unconnected items, 0 parity differences**, 9 warnings (199 "missing footprint" entries ignored: other blocks' parts) |
| warnings | 3 x `silk_edge_clearance`: J401's library silk outline ends 0.1 mm beyond x = 240 (the jack's front face is on the edge, as J1 / B7); 3 x `silk_overlap` between 0402 library outlines widened by V11 (R416 / R418, R431 / R432, R434 / R436, 0.14 mm; accepted by V11); 2 x `track_dangling`: the port ends +3V3 (204, 40) and +5V5_PRE (206, 103); 1 x `isolated_copper`: the usb +3V3 L3 plane piece inside the 3 mm margin of the standalone outline |
| silkscreen | no text overlap, no `silk_over_copper`; V11: 186 strokes widened to 0.15 mm, 0 thinner |
| region check / net check | PASS / PASS |
| stats PROBLEMS | **none** (V1 0 parts, V3 0 vias below 0.10 mm, V11 0); Power neck-downs: 3 pads, longest U404.4 (VMID_H) 1.61 mm (limit 3.0); C415.1 / TP409.1 0.95 mm (the 0.25 mm TP409 stub) |
| board | 79 footprints, 114 track segments, 171 vias (114 x 0.45/0.20, 57 x 0.60/0.30), 24 zones poured |
| track length | Default 105.1 mm (L1 67.3, L4 37.9), Power 179.5 mm (L1 77.8, L4 101.7); no RF75 / RF50 / USB90 copper |
| nets changing layer | VIN_PROT (19 vias), +5V5_PRE (4), VMID_PG (2); no switch node off L1 |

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
  R401 at the leads -> VIN_RP strip north (x 204.3-207.3; x 204.85-207.3 north of y 48.5, ruling V23) -> D401
  TVS (K west on the strip, A east with its own group of 4 power vias), C403 and FB401 east of the strip, TP402
  at its north end. FB401's VIN_PROT pad sits on a 2.5 x 2.65 mm L1 island that drops into the L4 strap through
  6 power vias (V14).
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
| bulk input next to them, VIN strap on a lower layer joining both pairs | C412 / C411 (10 uF) beside them, turned so the GND pad is on the PGND row and the VIN pad on the VIN band (V14), joined by L1 VIN bands; both bulk caps drop into the L4 VIN_PROT strap | VIN pad 4.70 and GND pad 4.70 mm from the VIN / PGND pins |
| CBOOT short, SW connection under the device between VIN2 and RBOOT, RBOOT at CBOOT/RBOOT pins | 0.30 mm SW trace leaves pad 10 under the package in the 0.75 mm gap between pins 12 and 13 straight into C415.1; C415 vertical directly west of pins 13 / 14 (V14); RBOOT runs under C415 between its pads to R411 west of it | C415.2-pin 14 1.227, C415.1-pin 13 1.025; R411-pin 13 4.627 (deviation 9) |
| CVCC close to VCC and AGND, short wide traces | C416 directly south of pins 2/3, 0.25 / 0.30 mm traces | 1.668 / 1.525 |
| feedback divider at FB, VOUT sense away from SW / inductor | R417 (RFBB) straight below pin 4 (0.20 mm), R416 / R418 / C418 beside it; VMID sensed at the 8-via block after the capacitors, 0.30 mm L1 line along the east edge (8.57 mm from L401's courtyard at its nearest; the nearest SW copper is 3.61 mm away, at the divider end beside the IC) | R417-pin 4 3.02 (CVCC sits between, as in fig. 11-2) |
| GND plane under the IC, AGND/PGND to it next to the capacitors | L2 unbroken; 7 GND vias within 2 mm of each PGND land (5 within 1.5 mm), none in a land; AGND via at C416's GND pad | 7 / 7 |
| SW area small | trapezoid pad 10 -> land, 1.55 mm long, 1.4 mm wide at the package; SW pour fill 3.67 mm2 (with the pad / land overlap) + 1.71 mm2 of SW track (4.15 mm to C415.1, 1.85 mm stub to TP409) | |
| RT, EN at their pins | R413 0.62 from pin 6; R414 / R415 east on the VIN band | 0.620 / 2.730 |
| thermal | no exposed pad: heat via the PGND / VIN pins into the L1 pours, PGND vias to L2 and L4 (the L4 strap is notched under the via rows) | |

TPS62933F (DS 12.1 / fig. 12-2):

| Guideline | Done | Distance |
|---|---|---|
| 0.1 uF as close as possible to VIN / GND | C432 vertical directly across pins 3 / 4 (VIN pad level with pin 3, GND pad level with pin 4; V14), L1, no via in the loop; GND vias at pin 4 and C432.2 | VIN 0.600 / GND 0.600; loop 5.06 mm, 1.45 mm2 |
| input / output capacitors, inductor, IC on one layer, wide VIN / GND with vias | C431 beside C432 in the same orientation, GND pad towards pin 4 (V14); VIN pour 1.15 mm wide from C431.1 to C432.1 with 2 power vias to L4; output pour joins L402's VOUT land to C436 / C437 / C438 with 2 power vias to L4 | C431 VIN 2.175, GND 2.534 |
| SW short and wide | pin 5 straight down into L402's SW land (pour 1.1-1.4 mm wide, 2.35 mm long) + the 1 mm boot connection; fill 4.92 mm2 | |
| BST cap and resistor near BST and SW, > 10 mil | R435 at pin 6 (0.25 mm), C433 beside it, its SW pad joined to the land (0.30 mm / pour) | R435 0.495 |
| feedback divider near FB, separate VOUT trace, away from SW | R434 / R436 straight above pin 8 (0.67 / 0.94), R433 next to R436 (FBT node 1.17 mm), sense on L4 from the output pour's east end (at L402's VOUT land) up the east side of L402, 16.86 mm; in plan view 1.78 mm from the nearest SW copper (C433's SW pad on L1), with the L2 GND and L3 VMID planes between | |
| SS and RT near the IC | C434 east of pin 7 (beyond the boot parts), RT open (500 kHz) | 4.20 |

Hub LDO: C454 0.740 from OUT, C452 0.740 from IN (1.0 mm body ring, V9), the 10 uF one land further (1.875);
EP vias at the `EP_VIAS` positions (2, in the masked street), GND pins 2 / 3 / 5 tied into the exposed pad.

## 4. PORTS (published in `blocks/power.py`)

| Name | Net | Board x, y | Layer | Dir | What is there |
|---|---|---|---|---|---|
| +3V3 | +3V3 | 204.0, 40.0 | F.Cu | W | 0.60 mm track end; meets the usb block's port `+3V3` (204.0, 40.0, F.Cu, E) exactly |
| +5V5_PRE | /Power/RF5V/+5V5_PRE | 206.0, 103.0 | B.Cu | W | 1.00 mm L4 track end (0.12 A; V16, was 0.80); the rf block's port is (38, 100) B.Cu E |
| VMID_A | VMID | 204.0, 44.0 | B.Cu | W | 3.0 mm wide L4 VMID copper (x 204.0-207.6, y 42.5-45.5) with 6 power vias into the L3 VMID plane; level with the top cell row (y 13-46) |
| VMID_B | VMID | 204.0, 86.0 | B.Cu | W | the same at y 84.5-87.5, level with the bottom cell row (y 59-92) |
| VMID_PLANE | VMID | 222.0, 70.0 | In2.Cu | C | the L3 VMID plane under the whole zone (floorplan) |
| GND | GND | 222.0, 70.0 | In1.Cu | C | L2 |

## 5. Critical nets (by waypoints)

| Net | Layer | Width | Length | Vias | Remark |
|---|---|---|---|---|---|
| B1_SW | L1 | pour + 0.30 track | pour 1.55 mm long; track 4.15 mm (was 7.71) | 0 | under the package into C415.1; 0.25 mm stub of 1.85 mm to TP409 (the sheet's "frequency" pad); westmost copper x 215.50 (TP409) |
| B1_CBOOT / B1_RBOOT | L1 | 0.25-0.30 / 0.20 | 3.10 (pin 14 -> C415.2) + 1.73 (R411.2 -> C415.2) / 7.00 mm | 0 | RBOOT passes under C415 between its pads, 0.225 mm to each (deviation 9) |
| B1_FB / B1_FF | L1 | 0.20 | 5.73 / 1.01 mm | 0 | |
| VMID sense (R416 / C418) | L1 | 0.30 | 39.03 mm | 0 | from the via block (after the capacitors) along x 239.35, then west at y 60.95 |
| B2_SW | L1 | pours | 2.35 mm pin to land | 0 | westmost copper x 225.75 |
| B2_BST / B2_BSTC | L1 | 0.25 / 0.30 | 1.10 / 1.52 mm | 0 | |
| B2_FB / B2_FBT | L1 | 0.20 | 3.62 / 1.17 mm | 0 | |
| +5V5_PRE sense | L4 | 0.30 | 16.86 mm | 2 | east of L402, under L2 / L3 |
| +5V5_PRE out | L4 | 1.00 (V16) | 21.83 mm to the port (10.7 mOhm, 1.6 mV at 150 mA) | 2 power | |
| VMID out | L1 pour | 2.9-5.4 mm | land -> bank -> via block | 8 x 0.60/0.30 after the caps | + 12 tie vias, R412 BIAS feed via, FB403 feed via |
| VIN path | L1 pours | VIN_JACK 3.05, VIN_CM 2.5-3.3, VIN_FUSED 9 x 9 (+ L4 copy), VIN_RP 3.0 | | VIN_FUSED 8 x 0.60 to L4 | J401 pads: thermal reliefs 0.30 / 0.60 mm (hand soldering) |
| VIN_PROT | L4 strap + 0.80 mm L4 lines; L1 bands 0.87 mm (pin pitch); BUCK2 VIN pour 1.15 mm | strap 83 mm2 fill (was 105: it now ends at the turned bulk capacitors' VIN pads, y 54.0-57.4) | 64.9 mm of L4 line | 19 power | 6 of them at FB401.2 (V14) |
| VMID_PG | L1 0.20 + L4 0.20 | | 4.1 + 37.9 mm | 2 | slow open drain, U401 -> TP405 -> R419 |

## 6. Other measurements (`power_check.py`)

- **10 mm rule**: switch-node copper westmost at x 215.50 (B1_SW, TP409 pad) and 225.75 (B2_SW); L401 courtyard
  from x 214.705, L402 from 223.905. No switch-node copper on L2-L4.
- **Through-hole keep-free (spec 05 4.4)**: nearest SMT land / assembled SMT body (F.Fab outline) to J401.1
  3.02 / 3.05 mm (C402), J401.2 4.34 / 4.42 (R433), J401.3 5.54 / 3.00 (C404), J402.1 3.50 / 3.52 (R403),
  J402.2 3.50 / 3.52 (R403). Courtyards come closer (down to 2.73 mm, C402 at J401.1).
- **Mounting hole H404 (236, 101)**: nearest block copper or courtyard 4.81 mm (the +5V5_PRE L4 line).
- **GND_JACK island**: pads C401.2, C402.2, J401.2, J401.3, L403.2 only; board GND on L1 under the jack-side half
  of L403: 0.000 mm2. GND_JACK meets GND only through L403 2-3.
- **VMID**: 8 power vias after the capacitors (east of x 237.5), 6 per tie, 22 VMID vias in all.
- **Hot loops**: the C414 / C413 loop polygons (pad centres) each contain one GND via: the V14 PGND via at
  (219.0 / 223.6, 54.35), 0.135 mm from the PGND land on the GND side of the loop; it adds no loop area (the
  loop stays on L1) and takes the PGND current to L2 at the pin (DS 11.1.1). The C432 loop contains none.

## 7. Silkscreen

- Ruling texts, exactly: "12 V DC (9-20 V), centre +" north of the jack body; "FAN = VIN (9-20 V)  1 = +  2 = -"
  along the west side of J402 (vertical, reading upwards; the 28.9 mm line does not fit horizontally between
  x 204 and the mounting-hole circle).
- References on silk: U401, U402, U404, J401, J402, L401, L402, L403, Q401, D401, D403, F401, C404, TP410, TP422.
  Net names at every test pad: VIN_JACK, VIN_RP, VIN_PROT, VMID, VMID_PG, +3V3, B1_SW, GND (TP410 / 411 / 412 /
  413 / 414 / 422).
- References kept on F.Fab only: all 0402 / 0603 passives (rule), FB401 and D402 (no free spot within reach;
  D402's cathode bar is on silk), and the references of TP401-TP405, TP408, TP409, TP411-TP414 (net name only, no
  room for a second line). Fixed spots (`TP_LABEL_AT`) where the 5 mm scan finds none: B1_SW vertical at
  (214.35, 61.75) south-west of TP409; GND at (213.0, 44.0) east of TP414; GND at (217.0, 63.95) south-west of
  TP413, between C417 and D403.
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
3. **Test pad references** are on silk for TP410 and TP422 only; the others show the net name and keep the
   reference on F.Fab (section 7). FB401's and D402's references are on F.Fab only.
4. **J401's library silkscreen** overhangs the board edge by 0.1 mm (3 warnings), as accepted for J1 (B7).
5. **+3V3 port on L1**, not L3: it meets the usb block's L1 port at the same point (the usb block owns the
   corridor's L3 +3V3 plane).
6. **VMID feedback sense** is 39 mm long (L1, 0.30 mm): sensing after the capacitors at the via block is what the
   brief asks; the line runs along the east edge, 8.57 mm or more from L401's courtyard; only its last millimetres
   at the divider (beside U401's signal pins) come within 3.61 mm of SW copper.
7. **C434 (soft start) 4.2 mm from pin 7** and the bulk 10 uF capacitors 4.70 mm from the VIN and PGND pins: the
   space at the pins is taken by the 100 nF input capacitors and the boot parts, which the data sheets rank first.
8. **BUCK1 thermal copper on L4 is partial**: L4 under U401 is the VIN_PROT strap the data sheet asks for; the
   strap is notched so that the PGND via rows reach the L4 ground, and L2 is the main heat spreader.
9. **R411 (RBOOT, 100 R) is not at pins 13 / 14** (DS 11.1: "if an RBOOT resistor is used, place as close as
   possible to CBOOT and RBOOT pins"). V14 puts C415 there, and with the pin order SW exit / RBOOT / CBOOT
   a planar layout cannot also have R411 there: C415 must straddle RBOOT, and a 0603 R411 does not fit in the
   1.0 mm between C415 and the pins. RBOOT therefore runs 0.20 mm wide under C415 between its pads (0.225 mm
   to each) to R411 west of it: R411-pin 13 4.627 mm, RBOOT track 7.00 mm (phase 3c: 0.725 / 1.55 mm). The
   RBOOT pin carries only the driver's control current (DS 8.3.8); a few nH in series with 100 R add
   about 0.05 ns to the 2.7 ns SW rise. The gate-drive loop (C415 - pins 14 / 10) is the one that was made short.
   Moving R411 nearer needs TP409 out of the way, and TP409 has no other spot on the SW node.
10. **U401 pin 2 VCC to C416** stays 1.668 mm (V13's 1.5 mm target names no power pin; FIXLIST
    power_thermal-1 lists it). Moving C416 0.2 mm north would also mean re-routing BIAS, which passes C416.1's corner
    at 0.152 mm today.

## 10. Toolkit notes (nothing in `octopcb` was changed)

- The router does not see zones, so it would cut block pours; the block draws every connection itself instead.
- `blk.stitch()` checks clearances against tracks, pads and vias but not against zone outlines; stitching is
  limited to rectangles that hold no pour of another net (`STITCH` in power.py).
- Silkscreen placement: the toolkit has none; `power_geo.Silk` does it (pads, silk, courtyards as obstacles).
- Narrow Power copper: the two feedback sense lines are on Power-class nets (VMID, +5V5_PRE) and are therefore
  drawn 0.30 mm wide (ruling L2 limits 0.20-0.29 mm Power copper to 3 mm per pin).

## 11. What a reviewer should look at

- BUCK1 input loops and the under-package SW trace (`power_buck1_routes.png`): the 0.30 mm SW trace in the
  0.75 mm gap between pins 12 and 13 keeps 0.225 mm to both, then runs straight into C415.1.
- The SW copper area of BUCK1 including the 1.85 mm stub to TP409 (the sheet wants the pad on the node), and the
  RBOOT line under C415 (deviation 9).
- BUCK2's boot capacitor C433: its SW pad is joined to L402's land by a 1 mm pour beside the land.
- VMID path: L401 land -> strip between the capacitor rows -> 8 vias; the L3 plane then carries up to 3.5 A
  west to the ties (0.5 oz, about 30 mm wide).
- The fan text orientation and the J402 position (deviations 1-2).
- UNVERIFIED (from docs/footprints/power.md, unchanged by layout): J402 circuit-1 side, the TO-252 position on the
  AOS land pattern, the JLCPCB rotation of polarised parts (C404, D401, D402, D403, Q401, U401-U404).

## 12. Phase 3d fixes

Rulings V1, V3, V9, V10, V14, V23 (brief) and the power part of V16 (FIXLIST 5, power_thermal-6). "Before" is
`power_check.py` run on the phase 3c board at 161d6c0 (a copy of `kicad/octotuner.kicad_pcb`, read only); "now" is
the standalone build after these fixes. `power_check.py` gained sections 12-16, one per ruling.
Acceptance (standalone): DRC 0 errors, 0 unconnected, 0 parity; region check PASS; stats PROBLEMS none.

| Ruling | What changed | Measured (before -> now) |
|---|---|---|
| V14 FB401 | FB401.2 copper is a 2.50 x 2.65 mm L1 island (x 209.5-212.0, y 54.2-56.85) that runs into C412.1. It holds 6 power vias (0.60/0.30, 2 x 3 at x 210.75 / 211.5, y 54.65 / 55.45 / 56.25), all inside the L4 VIN_PROT strap | island 2.94 -> **6.42 mm2**; vias 2 -> **6** (0.58 A each at 3.5 A, was 1.75 A) |
| V14 BUCK1 bulk | C412 / C411 at U1(-/+8.00, -1.10) rot 90: GND pad north on the PGND row, VIN pad south on the VIN band | GND pad to PGND 6.95 -> **4.70 mm**; VIN pad to VIN 4.00 -> 4.70 mm |
| V14 BUCK1 PGND vias | one more GND via per side at (U1 x -/+ 2.31, 54.35), 0.135 mm from the PGND land | within 1.5 mm of each PGND land 4 -> **5**; within 2.0 mm 6 -> 7; nearest 0.175 -> 0.135 mm |
| V14 BUCK1 CBOOT | C415 vertical directly west of pins 13 / 14 (U1(-3.45, +1.60) rot 270). SW leaves pad 10 under the package between pins 12 and 13 (DS 11.1) straight into C415.1; pin 14 to C415.2; TP409 on a 1.85 mm stub. R411 west of C415 (section 9, deviation 9) | C415.2-pin 14 2.471 -> **1.227 mm**; C415.1-pin 13 2.425 -> **1.025**; SW track 7.71 -> **4.15 mm**; B1_SW track area 2.31 -> **1.71 mm2**; RBOOT 1.55 -> 7.00 mm |
| V14 BUCK2 | C432 vertical directly across pins 3 / 4 (U2(-2.15, +0.50) rot 270). VIN copper is a pour 1.15 mm wide from C431.1 to C432.1 (was a 0.30 mm track). C431 in the same orientation with its GND pad towards pin 4. GND vias at pin 4 and C432.2 | C432 VIN / GND 1.717 / 0.775 -> **0.600 / 0.600 mm**; C431 GND to pin 4 5.725 -> **2.534**; GND vias within 1.0 mm: U402.4 none -> **1** (0.325), C432.2 2 -> 2 (0.175, 0.50) |
| V3 | FB401 vias redone (above). FB403's VMID via 0.45 mm beyond the land edge. C431 turned: its VIN vias moved to x 218.85 (web 0.38 mm). The 10 VMID bank GND vias moved out of the 0.60 mm gaps between the 22 uF GND pads to y 34.45 / 43.55, outside the pad rows (web 0.184 mm) | 15 vias below 0.10 mm -> **0**; 169 checked, smallest web 0.104 mm (a GND via at C453.2); FB401 / FB403 vias 0.150 mm copper gap to their land |
| V9 | C454 / C452 at U404 x -/+ 2.25 (0.20 / 0.05 mm further out); R411 left U401's ring | U404: C454 0.800 -> **1.000**, C452 0.950 -> **1.000**; U401: smallest 0.988 (R411) -> **1.000** (C413 / C414). Decoupling cost: C454 0.54 -> 0.74 mm, C452 0.69 -> 0.74 mm from the pin |
| V10 | TP413 placed at (219.80, 62.50), TP414 at (210.20, 44.00), each with a GND via. TP404 moved west to (222.60, 35.70); TP410 to (235.50, 57.60); TP412 to (216.90, 92.00); TP409 to (216.00, 56.45) | TP410 to C404 1.05 -> **2.30 mm**; TP412 to J402 1.37 -> **2.51**; TP404 to L401 2.05 -> 2.10; GND within 10 mm: TP402 12.65 -> **4.65** (TP414), TP403 13.48 -> **6.10** (TP413), TP404 12.50 -> **9.70** (TP411), TP405 10.51 -> **6.11**, TP409 20.94 -> **7.14**; smallest body gap 0.85 mm (TP402 to D401), >= 0.8 |
| V1 | nothing needed (the C424 / C429 rows are about 2.5 mm from x = 240, the short edge V1 does not cover, like C404 at 1.4 mm) | parts within 3.0 mm of y = 105: **0**; closest J402 4.555 mm |
| V23 | VIN_RP L1 pour pulled back to x >= 204.85 for y <= 48.5 (`RP_NORTH_X / RP_NORTH_Y`); the wider part south of y 48.5 is unchanged | VIN_RP L1 to LEAFB_EN copper (usb constants: L1 hop, via, port) 0.955 -> **1.505 mm**; westmost fill north of y 48.5 204.30 -> 204.85; VIN_FUSED L4 1.600, L1 10.9 mm |
| V16 (power part) | +5V5_PRE output run on L4 widened from 0.80 to 1.00 mm (`PRE_W`) | 21.83 mm: 13.4 -> **10.7 mOhm**, 2.01 -> **1.61 mV** at 150 mA |

Hot-loop figures after the fixes (pad-centre loop, area enclosed):

| Loop | Before | Now |
|---|---|---|
| C414 -> U401 pins 12 / 11 | 6.25 mm, 2.30 mm2, 0 vias inside | 6.25 mm, 2.30 mm2; 1 GND via inside (the new PGND via, on the GND side) |
| C413 -> U401 pins 8 / 9 | 6.25 mm, 2.29 mm2, 0 vias | 6.25 mm, 2.29 mm2; 1 GND via inside |
| C432 -> U402 pins 3 / 4 | 6.21 mm, 1.57 mm2 | **5.06 mm, 1.45 mm2**, 0 vias |
| CBOOT: pin 14 -> C415.2 / SW pad 10 -> C415.1 | 3.10 / 7.71 mm of track | 3.10 / **4.15 mm** |

Silkscreen: TP413 and TP414 have "GND" labels at fixed spots (section 7). The TP409 label moved 0.25 mm west to
make room for TP413's. New `silk_overlap` warnings: 3, between widened 0402 outlines (V11 accepts them).

Looked at (zooms, 0402 lands visible): the north-west corner with the V23 step, TP414 and the U404 ring;
FB401's island with its 6 vias (L1 and the routes view); BUCK1 boot area; the TP413 corner; BUCK2 at pins 3 / 4
(silk and L1); the L4 strap and the 1.0 mm +5V5_PRE run to the port. The U404 reference sits over the tented
VMID_A tie vias; that is accepted (vias are tented in the project rules).

Not done (not named by a ruling for power): U401 pin 2 to C416 stays 1.668 mm (deviation 10). R411 is 4.6 mm
from pin 13 (deviation 9).
