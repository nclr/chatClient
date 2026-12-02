# USB block layout (zones USB root, USB corridor, USB strip A, USB strip B)

Status: **partial**. The USB root zone is laid out and routed in full, with the trunks of the
two hub-to-leaf pairs taken to open ends. The two leaf hubs, their parts and the ten pairs and
eight PWR_EN lines into the cells are **not** laid out. Four findings below (F2 to F5) need a
judge's decision before that work can be finished without breaking ARCHITECTURE 7.1 or ruling U5.
F1 explains the 11 DRC errors that remain in this build. README 6.2 already says these errors
need a ruling.

Sources: `design/pcb/blocks/usb.py` (placement, hand-drawn critical nets, router calls, PORTS),
`design/pcb/blocks/usb_geo.py` (USB2514B pin geometry, pair chirality and the P/N twist).
Standalone build: `design/pcb/standalone/usb/`.

```
cd hardware/octotuner/design/pcb
python3 -m octopcb.build standalone usb
python3 -m octopcb.build --board standalone/usb/usb.kicad_pcb render --zoom 199,8,241,35
```

## 1. Result of the last run (all numbers from that run)

| Check | Result |
|---|---|
| kicad-cli DRC (project rules) | **11 errors, 5 warnings, 0 unconnected, 0 parity differences** (199 "missing footprint" entries ignored: parts not on this board) |
| errors | 11 x `clearance`, all rule "USB90 to other nets" (0.50 mm), all at the boxed-in U301 pins 5, 29 and 32 (F1) |
| warnings | 5 x `track_dangling`: the open ends HUBA_P, HUBA_N, HUBB_P, HUBB_N and the +3V3 port stub (ports, expected) |
| silkscreen | clean: no silk_overlap and no silk_over_copper |
| region check | PASS |
| net check (copper re-netted by KiCad) | PASS |
| stats PROBLEMS | 8, all caused by the two upstream twists (F2): USB_CONN_P/N and USB_UP_P/N "change layer / have vias" and "have tracks on B.Cu" |
| Power neck-downs (L2) | 11 pads, longest 2.67 mm at U301.36 (limit 3.0 mm) |
| build exit | `BUILD FAILED` (because of the DRC errors and the stats PROBLEMS above) |
| router | 30 nets routed, 1 reported "partial" (/USB/CC1: "J301.A5 escape stub blocked"). The net is still complete, because CC1 from J301.A5 to R301 is hand-drawn on L1, and DRC reports 0 unconnected. 260.5 mm, 62 vias |
| board | 57 footprints, 455 track segments, 92 vias (74 x 0.45/0.20, 18 x 0.60/0.30) |
| track length | Default 280.4 mm, Power 66.0 mm, USB90 139.7 mm (L1 132.1, L4 7.6) |

I inspected the renders in `standalone/usb/render/` (composite, L1 to L4, routes, 3D, and zoom
box 199-241 / 8-35 mm where 0402 pads are clearly visible). After the last silkscreen pass I
found no acute angles, no vias in pads, and no silk on pads or over other silk.

## 2. Placement (root zone x 200-240, y 0-34)

Signal flow runs right to left along y = 20.5: **J301 -> U304 -> L301 -> U301**. Each part is
placed relative to the anchors in `usb.py`.

- **J301** (USB-C, rot 90, mouth east) at (236.81, 21.0). The footprint's PCB-edge line falls on
  x = 240, the mouth overhangs by 0.49 mm (docs/footprints/usb.md 5.2), and the courtyard reaches
  x = 240.78. The region therefore carries a tab x 240-241, y 15.5-26.5. The centre is at y = 21,
  not y = 14 (deviation D1): at y = 14 the receptacle would sit in the 4.5 mm keep-out of the
  mounting hole (236, 4) and on the fiducial near (232, 12), which needs 3 mm clear of copper.
  At y = 21 the courtyard starts at y = 15.78.
- The D+ contacts (B6 to A6) and D- contacts (A7 to B7) of the receptacle are joined on L1 with
  0.20 mm links in front of and behind the land row. **CC1/CC2** leave their lands on the side away
  from the pair. CC2 goes to a via; CC1 stays on L1 to R301. **R301/R302** (5k1) and **D301/D302**
  (CC TVS) sit right behind the land row. The **VBUS** lands drop through 0.60/0.30 vias, and the
  two VBUS vias are joined on L4.
- **U304** (USBLC6-2SC6, rot 180) at (229.3, 20.5) is flow-through: the pair passes under the
  body (pads 3 -> 4 and 1 -> 6). Pin 5 is on its own net, ESD_VCLAMP, with **C306** (100 nF) 1.4 mm
  west of it (ruling S11). GND pin 2 has its own via to L2.
- **VBUS_UP parts at the connector** (rulings U4, S11): C301 (1 uF 50 V) and R307 (22 k bleed
  across C301) sit at (229.0, 25.6/27.2), directly south of U304, followed by the divider R303/R304
  and C302. The sense chain continues westwards: **U305** (Schmitt buffer, VBUS_OK) with C303 at
  its VCC pin, **U306** (supervisor) with C304, then R305/C305 (HUB_RST_N).
- **L301** (ACM2012 choke, rot 180) at (218.1, 20.5). Upstream twist 1 sits between U304 and L301,
  twist 2 between L301 and U301 (F2).
- **U301** (root hub, rot 0) at (208.3, 26.5). Its UP pins 30/31 face north, DN1 (pins 1/2) and
  DN2 (pins 3/4) face west towards the corridor, and the unused ports 3/4 (pins 6-9) are strapped
  off. The hub lies wholly in the root zone, x 204.8-211.8.
  - **Decoupling at the pins**, in the sheet's order: C311 pin 5 (west), C312 pin 10 and C313 pin
    15 (south row), C314 pin 23 (east), C315 pin 29 (north-east), C316 pin 36 (north-west): six
    100 nF. C317 (CRFILT) is in the south row and C318 (PLLFILT) in the north-west fan. **FB301 +
    C310 (10 uF)** sit east of the hub. The bead input takes +3V3 from the L3 plane through a
    0.60/0.30 via.
  - **RBIAS R311** is the second part of the north-west 45-degree fan (pins 34/35/36 -> C318 /
    R311 / C316, verticals 1.1 mm apart). The RBIAS track is 0.15 mm wide and 4.1 mm long, and is
    kept 0.2 mm from the VDDA33 land beside it.
  - **Straps** sit at the pins:
    - west column (x 202.45): C311 and the four PRT_DIS straps R312-R315;
    - east column: R316 (NON_REM1), R318 (CFG_SEL0), R319 (HS_IND);
    - north-east: R317 (SUSP_IND), R321 (LED);
    - south row: R322/R323 (2.2 k at PRTPWR1/2, ruling S12), R326/R327 (OCS_N 10 k, S13),
      R324/R325 (22 k series, S12).
  - **Y301** (24 MHz, 3225) north of the hub at (208.0, 17.2), with load capacitors C319 (X_IN, west)
    and C320 (X_OUT, east). The L1 GND pour and both GND pads of the crystal surround it, and no
    pair runs under it. X_IN is 4.7 mm from its pin (land end to pad edge). X_OUT is **6.4 mm**
    (deviation D4): the X pads of a 3225 crystal are diagonal, and the crystal cannot move closer
    than the PLLFILT/RBIAS/VDDA33 fan row at y 19-21.
  - The **EP** uses the footprint's EP_VIAS (masked-street QFN-36 footprint).
- **LEDs** D310 (HS) and D311 (HOST) are at the board edge south of J301, with function labels
  on silk. **Test pads** TP301-TP305 (ruling S17, 1.0 mm) form a row along the zone's south edge at
  y = 32.6, 2.35 mm apart and more than 2 mm from every taller part. Their silk labels read
  upwards from each pad. West to east: **RST** (TP303, HUB_RST_N), **VOK** (TP302, VBUS_OK),
  **ENA** (TP304, LEAFA_EN), **ENB** (TP305, LEAFB_EN), **VBUS** (TP301, VBUS_UP).
- **Silkscreen**: references of ICs, the connector, the crystal, the choke and the LEDs only. The
  0402/0603 references are on Fab (policy). LED and test-pad function labels are 1.0 mm text.

## 3. PORTS

| Name | Net | Board x, y | Layer | Dir | Meaning |
|---|---|---|---|---|---|
| +3V3 | +3V3 | 204.0, 40.0 | F.Cu | E | **integrator**: +3V3 from the hub LDO (power block). 0.50 mm L1 stub with two 0.60/0.30 vias into the L3 plane |
| +3V3_PLANE | +3V3 | 202.0, 60.0 | In2.Cu | C | the L3 +3V3 region of the usb zones (strip A, root, corridor, strip B, ruling L5) |
| GND | GND | 210.0, 10.0 | In1.Cu | C | L2 ground |
| HUBA_P / HUBA_N | /USB/HUBA_P, _N | 201.76 / 202.24, 11.0 | F.Cu | N | open end of the root -> leaf A pair (internal to this block; leaf A not laid out) |
| HUBB_P / HUBB_N | /USB/HUBB_P, _N | 200.69 / 200.21, 44.0 | F.Cu | S | open end of the root -> leaf B pair in the corridor (internal; leaf B not laid out) |

Nets of the root parts that continue to parts outside this build (all other nets are complete):

| Net | Continues to | State in this build |
|---|---|---|
| +3V3 | U404 (hub LDO), C453, C454, R419, TP408 (power block); FB331, FB351 (leaf beads) | port at (204, 40) and the L3 plane |
| HUBA_P/N | U302 pins 31/30 | open end at y = 11.0 |
| HUBB_P/N | U303 pins 31/30 | open end at y = 44.0 |
| LEAFA_EN | U302 RESET_N, C321 | ends at TP304 / R324 pad 2 (root zone south row) |
| LEAFB_EN | U303 RESET_N, C322 | ends at TP305 / R325 pad 2 |

`ALLOW_UNCONNECTED = []`: none is needed, because the parts on the far side are not on this
board.

## 4. Critical nets

All are USB90 (0.28 / 0.20 mm) on L1 over solid L2, except the twist pieces. "Length" is the sum of
L1 and L4 track. Skew is from the toolkit report and the stats, measured over the whole net.

| Net pair | From -> to | Layers | Length P / N (mm) | Skew | Vias per line |
|---|---|---|---|---|---|
| USB_CONN_P / _N | J301 (B6/A6, A7/B7) -> U304 -> L301 | L1, L4 at twist 1 (P 0.60 / N 3.19 mm) | 16.688 / 16.688 | 0.000 | 2 |
| USB_UP_P / _N | L301 -> U301 pins 31/30 | L1, L4 at twist 2 (P 3.19 / N 0.60 mm) | 12.200 / 12.200 | 0.000 | 2 |
| HUBA_P / _N | U301 pins 2/1 -> port (y 11.0), north along x = 202 | L1 | 16.848 / 16.848 (4 bumps) | 0.000 | 0 |
| HUBB_P / _N | U301 pins 4/3 -> port (y 44.0), down the corridor at x = 200.45 | L1 | 24.089 / 24.089 (4 bumps) | 0.000 | 0 |

- Connector to U301: 28.9 mm (spec 03 6.2 rule 3: <= 50 mm). The receptacle links are 0.20 mm
  over 3.355 mm in total (stats: "USB90 0.2 mm: 3.355 mm").
- **Each twist** (usb_geo.twist_geometry) changes layer once per line, which is the most spec 03
  6.2 rule 4 allows: one via down and one via up per line, with equal via counts on P and N. Both
  lines are length-compensated inside the twist with 45-degree bumps of at most 0.55 mm. Two GND
  stitching vias sit beside each twist, and an **L3 GND island** (In2.Cu, priority 12) lies under
  each twist because the L4 pieces are referenced to L3 (spec 03 6.2 rule 2).
- **Spacing to other signals.** The DRC rule is 0.50 mm. Outside the U301 courtyard every
  other-net track keeps at least 0.50 mm, except at the boxed-in pins of F1. Measured minima
  (scratch script, shapely): USB_UP to +3V3_HUB0 0.34 mm (pin 29, F1). USB_CONN to J301 pads
  0.22 mm (SBU1 A8) and 0.33 mm (CC1 A5): this is the receptacle's 0.5 mm contact pitch, so it is
  unavoidable. **Pair to pair:** HUBA_P to HUBB_N has 0.16 mm over about 0.7 mm just outside the
  U301 courtyard (x 204.2-204.8), where the two pairs fan out together from the 0.5 mm pitch pins
  1-4 (0.22 mm at the pins themselves). From x 203.7 westward they are 0.60 mm apart. The task's
  0.6 mm is therefore met everywhere except the pin fan-outs. DRC does not check USB90-to-USB90
  spacing beyond the class clearance.
- Crystal: X0_IN 6.9 mm and X0_OUT 9.3 mm of L1 track, including the load-capacitor branches.
  RBIAS 4.1 mm. PLLFILT 3.9 mm.
- The +3V3_HUB0 rail (after FB301) is tracked on L1/L4 at 0.30 mm with 0.20 mm necks at the pins
  (L2 table above). +3V3 is taken from the L3 plane with 0.60/0.30 vias.

## 5. Findings that need a ruling

**F1. Boxed-in U301 pins 5, 29 and 32 (the 11 DRC errors).** USB2514B pin 5 (VDDA33) sits between
pair DN2 (pins 3/4) and the strap pins. Pins 29 (VDDA33) and 32 (XTALOUT) flank the upstream
pair (pins 30/31) on both sides. All are at 0.5 mm pitch. The ESCAPE_U301 waiver covers only track
pieces entirely inside the courtyard, and the courtyard ends 0.245 mm beyond the lands. The first
segment that leaves the courtyard is then 0.27 mm (pin 5), 0.34 mm (pin 29) and 0.40 mm (pin 32)
from the pair, against the 0.50 mm required.
- Pin 32 analysis: a diagonal 0.15 mm X0_OUT escape cut at the courtyard would still sit 0.45 mm
  from USB_UP_P. Starting the diagonal inside the land brings it within 0.08 mm of pin 33's land.
- The README (6.2, "Consequence for the usb author") predicted this and asks for a decision.
- Options:
  - (a) extend the L3 waiver to the first track piece leaving the courtyard, up to the 45-degree
    turn (about 0.3 mm);
  - (b) escape these three pins through a via at the courtyard edge. The rule checks only
    track-to-track, so DRC would pass, but this puts two vias on the crystal net and between
    VDDA33 and its capacitor;
  - (c) for pin 5 only, let DN2 leave the hub diagonally (the README's "pairs leave at an angle").
    That alone still leaves pins 29/32.
- I recommend (a). The 11 errors are listed in section 1.

**F2. Upstream twists: L301's pin assignment forces two P/N twists.** On a single layer a pair
cannot swap sides. Analysis by pad chirality (usb_geo.pad_side / needs_twist): J301 -> U304 ->
L301 needs a twist, and so does L301 -> U301, because of the winding/pin assignment of L301 in the
netlist.
- Both twists are built to spec 03 6.2 rule 4 (one layer change per line, equal vias, L3 GND under
  the L4 piece). They break ARCHITECTURE 7.1 ("no layer change"), and stats lists them as 8
  PROBLEMS.
- Swapping the two windings' pin assignment of L301 in the schematic would remove both twists.
  That needs the judge, because S27 freezes the schematic.

**F3. Hub-to-hub pairs need a twist (HUBA, HUBB).** Every USB2514B port has D- on the lower pin
number, so D+ comes after D- in counter-clockwise pin order on every port, upstream and
downstream. Leaving a pad pair, D+ is therefore always on the left of travel. Arriving at the other
hub's pads it must be on the right. A single-layer link from a root DN port to a leaf UP port (both
parts on top) therefore always needs one twist. D+/D- cannot be swapped by strap (spec 03 6.1;
register 0xFA exists only in EEPROM/SMBus mode).
- The HUBA and HUBB trunks in this build are clean L1 pairs up to the open ends. The twist belongs
  near the leaf hub.
- Ruling needed: allow one spec 03 rule 4 twist per hub-to-hub link (as in F2), or another remedy.

**F4. Strip B bank order versus ruling U5.** The four downstream pairs leave on one package edge in
pin order (pins 1-9, counter-clockwise).
- Strip A: with the cells above the strip and the leaf's downstream edge facing them, port 1
  comes out at the west end. T1-T4 are then in order west to east, as U5 wants.
- Strip B: the bottom-row cells are on the strip's north side. With the downstream edge facing
  them, counter-clockwise order puts **port 1 at the east end**, so a planar fan gives port 1 ->
  cell at x 180 and port 4 -> cell at x 60. That is the reverse of U5 (ports 1-4 = T5-T8 with T5
  at x 60).
- The package cannot be mirrored, because all parts are on top. Crossing pairs on one layer is
  impossible, and spec 03 6.1 forbids crossing pairs to get the order.
- Spec 03 6.1 says "renumber the tuners of that bank in this table and in the udev rules", but U5
  is binding. Ruling needed: renumber bank B (T5 <-> T8, T6 <-> T7 in the port map), or accept a
  different floorplan for leaf B.

**F5. Space beside the mounting hole (120, 4.5) in strip A.** Strip A is 13 mm high, and the hole's
4.5 mm keep-out leaves only y 9.0-13.0 (4.0 mm) at x = 120. Wherever leaf A sits, either two
cell pairs plus two PWR_EN lines, or HUBA plus two cell pairs plus two PWR_EN lines, must pass
there. At 0.76 mm per pair and the 0.6 mm spacing of the task, three pairs and two 0.20 mm lines
need about 5.1 mm, which does not fit. Two pairs and two lines need about 3.9 mm, which is
marginal. Leaf A should therefore sit east of the hole (the HUBA trunk already runs north at x = 202
to y = 11). That makes T1 the longest leaf-to-tuner run: about 80 mm to the cell edge plus the
cell-internal route, against spec 03's <= 100 mm. Strip B with the hole at (120, 100.5) is the
same. Ruling or check needed before the leaves are laid out: confirm this or widen the strips
near the holes.

## 6. Left for the integrator, and not laid out (exact list)

For the integrator:
- Bring +3V3 from the hub LDO (power block) to the port at (204, 40) on L1. The two 0.60/0.30 vias
  there feed the L3 +3V3 region of all four usb zones.

Not laid out (my block, blocked by F3-F5; 78 parts):
- Leaf hub A: U302, Y302, FB331, D331 and the leaf-A capacitors and straps C321, C330-C340,
  R331, R336-R339, R341-R345.
- Leaf hub B: U303, Y303, FB351, D351, C322, C350-C360, R351, R356-R359, R361-R365.
- PWR_EN / stagger network: C382-C384, C386-C388, R381-R388, R391-R398.
- S17 test pads TP381, TP384, TP385, TP388 (PWR_EN_1/4/5/8).
- The leaf ends of HUBA and HUBB (twist of F3), USB_T1..T8 (eight pairs), PWR_EN_1..8, and the
  LEAFA_EN / LEAFB_EN runs from the root zone (TP304/TP305) to U302/U303.

## 7. Deviations from ARCHITECTURE section 7

| # | Deviation | Reason |
|---|---|---|
| D1 | J301 centre at y = 21, not "about y = 14" | the hole (236, 4) keep-out and the fiducial near (232, 12) occupy y < 15 at the edge |
| D2 | J301 courtyard 0.78 mm beyond x = 240 (region tab x 240-241, y 15.5-26.5) | receptacle mouth overhangs the edge by design (footprints/usb.md 5.2) |
| D3 | USB_CONN and USB_UP change layer (2 vias per line, L4 pieces of 0.60 / 3.19 mm) | F2: P/N order forced by L301's pin assignment. Built to spec 03 6.2 rule 4 with L3 GND under the twists |
| D4 | Crystal X_OUT 6.4 mm from its pin (task: within 5 mm). X_IN 4.7 mm | diagonal X pads of the 3225 crystal, plus the fan row of pins 34-36 |
| D5 | 11 "USB90 to other nets" violations at U301 pins 5 / 29 / 32 | F1, needs the L3 decision |
| D6 | Pair-to-pair 0.16 mm for about 0.7 mm at the DN1/DN2 fan-out | pins 1-4 at 0.5 mm pitch; both pairs jog to their 0.6 mm spacing just outside the courtyard |
| D7 | Leaves, cell pairs and PWR_EN not laid out | F3-F5 |

## 8. For the reviewer

- **F1 options (a)/(b).** Option (b), vias at the courtyard edge, would make DRC pass only because
  "USB90 to other nets" checks tracks and not vias. I did not use it, so the violation stays
  visible.
- **Twist construction (usb_geo.twist_geometry).** The two lines spread to +-0.55 mm and drop to
  L4 together. Line X crosses under Y on L4, and Y returns to L1 after 0.6 mm. The geometry is
  arranged so that no two P/N L1 segments face each other at a non-pair gap: KiCad's coupling test
  treats them as coupled at any distance and reported `diff_pair_gap` errors in earlier
  iterations. Please check the L4 rendering at (224, 20.5) and (216.7, 20.5).
- **Router routes.** The router drew the LED lines LED_HS_A / LED_HOST_A (20.7 / 26.8 mm), and they
  run diagonally across the zone from R320/R321 to D310/D311. They are legal but long, and could
  be hand-drawn later. LEAFA_EN runs 30 mm on L4 from R324 to TP304.
- **Supervisor/reset chain.** The chain is U305/U306 -> R305/C305 -> HUB_RST_N, to U301 RESET_N
  and TP303 (RST). Its GND and VCC pins go to their planes and rails through short vias.
- **Test pads.** The order of the S17 pads differs from their reference numbers: RST, VOK, ENA,
  ENB, VBUS from west to east. The silk labels give the function, and the references are in Fab.
