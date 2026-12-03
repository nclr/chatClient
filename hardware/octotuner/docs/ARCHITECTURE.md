# OctoTuner — architecture and binding design rulings

This file is the judge's ruling after the research round (docs/research/01..06) and the
adversarial review of those specs. **Where this file and a research spec disagree, this file
wins.** Where this file is silent, the research spec for that subsystem is the authority.
Anything marked PROTO-GATE is accepted for the first-article build only and must be measured
before a production batch.

## 1. System summary

```
F (75R) -> gas tube / HV cap / TVS -> HPF -> pi-pad (0 dB) -> PGA-103+ LNA -> 50R line ->
LPF + 50->18.75R step -> star node -> 8 x 75R series -> 8 x 75R lines -> 8 tuner cells
tuner cell = R860 (alt R820T2) + RTL2832U + 28.8 MHz crystal + own 3.3 V LDO
USB: USB-C (data only) -> root USB2514B -> 2 x leaf USB2514B -> 8 tuners
Power: DC jack 12 V (9-20 V) -> protection -> BUCK1 4.03 V (VMID) -> per-cell 3.3 V LDO
       (enabled by the hub port-power pin) + hub 3.3 V LDO; BUCK2 -> 5 V LDO for the LNA
```

## 2. Rulings on conflicts and review findings

### Tuner cell (spec 01)
- T1. Tuner input keeps the Rafael reference network exactly: 10 nF, BAV99 clamp, 330 pF,
  8.2 nH. Spec 02's "no diode / <= 0.5 pF at the cell input" sentence is void.
- T2. L1 (8.2 nH) is **LQW15AN8N2G00D, C84404** (wire-wound, meets Rafael's Q column), the same
  part spec 02 uses. C98003 is dropped.
- T3. Clock: one 28.8 MHz crystal per cell on the tuner, CLK_Out -> 10 nF -> RTL2832U XI, as
  spec 01. Add one series 0402 site between crystal pad and XTAL_I (0 ohm fitted; 1 nF for a
  TCXO build). Keep the TCXO option parts. PROTO-GATE: oscillator start-up margin at 3.0 V and
  cold; the 18 pF crystal's stock (about 50 boards) and +70 C rating are known limits.
- T4. ENSWREG (RTL2832U pin 27): 0402 0 ohm to +3V3 (fitted) plus an unpopulated 0402 site to
  GND, because the vendor datasheet contradicts itself on polarity.
- T5. The three 1.2 V analog rails use bead + 2.2 uF + 100 nF (vendor values; C326606).
- T6. EEPROM: SOIC-8 footprint and its parts on every cell, **DNP in the default BOM** (the
  kernel never reads it; a blank EEPROM's effect on enumeration is unverified). If fitted it
  must be a single-address 24C02.
- T7. Per-tuner LED on GPIO4 (active low) is fitted on every cell.
- T8. Each cell contains its own 3.3 V LDO (TLV75533PDRVR per spec 04), input VMID, EN driven by
  PWR_EN_n. Cell ports: RF_IN, USB_DP, USB_DM, VMID, PWR_EN, GND. Nothing else crosses the
  cell boundary.
- T9. Shield: a continuous stitched ground ring with solder-mask opening around each cell,
  1.0 mm wide; no clips, no can in the BOM.
- T10. R860 (C52043392) is the BOM part; its pinout is vendor-asserted identical to R820T2.
  PROTO-GATE: confirm on first article (chip ID 0x69 at I2C 0x1A under Linux).

### RF front end (spec 02)
- R1. Default BOM variant is VU (band III + UHF).
- R2. The antenna DC feed (bias tee, MIC2091 limiter and associated parts) is **deleted**.
- R3. Branch DC-block capacitors C21-C28 are deleted. One 10 k bleed from RF_STAR to GND is
  added. C9 at the LNA output and the cell's own C1/C2 stay.
- R4. Placement: connector, protection, high-pass, pad and LNA sit at the antenna edge. The LNA
  output runs as a **50 ohm** line to the low-pass/impedance-step network, which sits with the
  star node at the centroid of the eight cells. Branch lines are 75 ohm, <= 100 mm each.
  Every shunt capacitor in the RF path gets two ground vias at its pad.
- R5. Pi-pad footprint stays, 0 dB default (series link fitted, shunts DNP).
- R6. +5V_RF is 5.0 V +/-1 % as spec 04 provides.
- R7. PGA-103+ pin 2 includes the tab (3-pad SOT-89 footprint).
- R8. Honest performance statement: no sensitivity cost versus a single tuner up to about
  700 MHz; up to 0.5-1.5 dB worse at 862 MHz worst case. Strong-signal limit about
  78-80 dBuV x 8 multiplexes without the pad. PROTO-GATE: gain/NF/return loss sweep.

### USB (spec 03)
- U1. Three USB2514B, industrial grade **USB2514BI-AEZG-TR, C58940** (same footprint), strap
  configured as spec 03. One 24 MHz crystal per hub; the external 1 M resistors across the
  crystals are deleted (internal).
- U2. Per-cell power switching is done by the cell LDO enable (ruling T8). All TPS2051B
  switches, their bleed resistors and capacitors are **deleted** from spec 03. Leaf OCS_N1..4
  each get 10 k to that hub's 3.3 V. Linux gets no over-current event for a shorted cell;
  the LDO current limit protects the board.
- U3. (re-ruled after capture, see S2) Each leaf PRTPWRn pin has **10 k to GND directly at the
  hub pin** (this is the BC_EN strap, = 0). PRTPWRn -> series **100 k** -> PWR_EN_n, with a
  capacitor to GND at the PWR_EN side that staggers the four cells of a leaf: none, 100 nF,
  220 nF, 470 nF (ports 1..4; values per S14). No other pull-down on PWR_EN_n. These parts live on the USB
  sheet, not in the cell.
- U4. Reset chain, VBUS sensing, USB-C connector, ESD array and common-mode choke as spec 03.
  A 22 k bleed (R307) sits from VBUS_UP to GND, across the VBUS input capacitor C301 (not
  across the sense-node capacitor, where it would keep the root hub in reset).
- U5. Port map: leaf A (root port 1) ports 1-4 = T1-T4; leaf B (root port 2) ports 1-4 = T5-T8.
- U6. One High-Speed bus for eight multiplexes is accepted. PROTO-GATE: 24 h eight-stream soak.

### Power (spec 04)
- P1. Architecture B as specified: BUCK1 LM61460 -> VMID 4.03 V; TLV75533P per cell;
  TLV75733P for the hubs (+3V3); BUCK2 TPS62933F -> TLV76750 for +5V_RF.
- P2. (superseded by S15/S23: 5.52 V, nets +5V5_PRE / +5V5_F) BUCK2 feedback changes so the
  pre-regulator sits below the 6 V absolute maximum of the LNA.
- P3. VMID gets **8 x 22 uF** output capacitor positions. The feed-forward capacitor stays as a
  tunable part.
- P4. The VMID power-good link onto the hub reset (R420) is deleted. VMID_PG goes to a test
  point only.
- P5. Input range is 9-20 V, 12 V nominal, centre positive. No over-voltage cut-off is added
  (the reverse-protection FET's body diode makes the proposed gate trick ineffective). The
  silkscreen at the jack reads "12 V DC (9-20 V), centre +" and the user guide repeats it.
- P6. Fan header (2-pin, on the protected input rail) stays. Thermal statement for the user
  guide: free air up to 35 C ambient; a fan or metal-case coupling is required in a closed
  box. PROTO-GATE: thermal soak with all eight tuners streaming.

### Manufacturing (spec 05)
- M1. Stack-up JLC04161H-7628, 1.6 mm, 1 oz outer / 0.5 oz inner, ENIG, impedance control.
  L1 parts + RF + USB; L2 unbroken GND; L3 VMID plane + GND fill + local power; L4 GND and
  slow signals. All SMT on top; through-hole only for connectors.
- M2. The only valid geometries: RF75 = 0.14 mm on L1 over L2, pour >= 0.40 mm away;
  RF50 = 0.35 mm; USB90 = 0.28 mm / 0.20 mm gap. Other widths quoted in specs 01-03 are void.
- M3. QFN exposed-pad policy, via sizes, mask expansion, net classes and the .kicad_dru rule
  file are as spec 05.
- M4. Connectors: **F connector on one short edge; USB-C and DC jack on the opposite short
  edge.** Fan header near the DC jack.
- M5. Outline target **240 x 105 mm** (may shrink if the layout allows, never below
  200 x 100 mm because of heat). 6 x M3 mounting holes.
- M6. No impedance coupon and no coax test landing on revision A.

## 3. Floorplan (top view, F connector on the left)

```
 x: 0        40                                   200        240
    +---------+-------------------------------------+----------+  y=0
    |         |  USB strip A: leaf hub A, 90R pairs |          |
    |         +---------+---------+---------+-------+  root    |
    |  RF     |   T1    |   T2    |   T3    |  T4   |  hub,    |
    |  front  +---------+---------+---------+-------+  USB-C,  |
 F >|  end,   |  RF spine: 50R line -> LPF -> STAR  |  DC jack,|
    |  LNA    +---------+---------+---------+-------+  bucks,  |
    |         |   T5    |   T6    |   T7    |  T8   |  fan hdr |
    |         +---------+---------+---------+-------+          |
    |         |  USB strip B: leaf hub B, 90R pairs |          |
    +---------+-------------------------------------+----------+  y=105
```
- Cells in the top row have their RF port facing down (towards the spine) and their USB/LDO
  side facing up; the bottom row is the mirror image.
- Switching converters stay in the right-hand zone, >= 60 mm from the LNA input.

## 4. Naming conventions (schematic, netlist, PCB)

- Reference designators: RF front end 1-99; USB 300-399; power 400-499; tuner cell k (1..8)
  uses 1000 + 100*k + n (cell 1: U1101 tuner, U1102 RTL2832U, ...; cell 8: U1801, ...).
- Global nets: GND, VIN_JACK, VIN_PROT, VMID, +3V3 (hubs), +5V_RF, VBUS_UP.
- Cell interface nets: RF_T1..RF_T8, USB_T1_P/USB_T1_N .. USB_T8_P/USB_T8_N, PWR_EN_1..8.
  Nets inside cell k carry the suffix _Tk (e.g. +3V3_T1, IF_P_T1).
- Net classes: RF75, RF50, USB90, Power, Default.
- Every symbol carries the fields: Value, Footprint, LCSC (C-number), MPN, and DNP status.

## 5. What cannot be closed on paper (first-article gates)

1. R860 behaves as an R820T2 under the mainline Linux driver.
2. Tuner oscillator start-up with the chosen crystal, over voltage and temperature.
3. Front-end gain, noise figure, return loss; spurs from the bucks, hub crystals and USB.
4. Eight simultaneous full multiplexes over one High-Speed bus for 24 h.
5. Thermal soak; four-cell power-on transient on VMID while four cells stream.
6. Sourcing: RTL2832U and R860 are at zero stock at JLCPCB and need pre-order, global
   sourcing or consignment through the customer's own account.
7. The RTL2832U demodulates DVB-T only, not DVB-T2.

## 6. Rulings after schematic capture

- S1. Antenna-node capacitance. With the manufacturer land patterns RF_ANT carries about 2.6 pF
  over a solid layer 2 (0.8 pF was modelled). Layout: **layer-2 copper cut-out under the lands
  of J1 centre contact, the gas tube, R1 and C1** (layer 3 stays solid ground there and layer 1
  ground keeps >= 0.5 mm from those lands). The high-pass values are re-tuned for the as-built
  capacitance and the result stated in docs/footprints/rf.md. PROTO-GATE: input return loss.
- S2. PRTPWR/BC_EN strap. The first U3 network could leave a tuner permanently powered after a
  short leaf reset (a charged stagger capacitor was read as BC_EN = 1). U3 above is the fix:
  a charged capacitor now puts at most 3.3 V x 10k/110k = 0.30 V on the strap pin against
  VIL = 0.8 V. (Capacitor values and time constants: see S14.)
- S3. Exposed-pad vias are real GND vias placed by the layout at the positions in each
  footprint's EP_VIAS field (0.45 mm pad / 0.20 mm drill, in the masked streets). They are not
  footprint pads.
- S4. Regulator thermal pads (WSON-6) keep the masked-street pattern (62.5 % soldered area):
  the cell LDO dissipates about 0.20-0.24 W, the hub LDO 0.31 W, the RF LDO 0.09 W.
  PROTO-GATE: temperature reading on the first article.
- S5. Murata wire-wound inductors use Murata's own land patterns; ferrite beads stay on KiCad
  stock lands. One C-number always uses one footprint name on every sheet.
- S6. EEPROM pull-ups R15/R16 stay fitted (they are the I2C pull-ups); only the EEPROM and its
  decoupling capacitor are DNP.
- S7. 2.2 uF stays C326606 (10 V, +-10 %), not the 6.3 V Basic alternative.
- S8. Mounting holes connect directly to GND. The +5V_RF LDO (TLV76750) may be placed in the RF
  front-end zone next to the LNA, fed by the pre-regulator rail (+5V5_PRE) from the power zone.
- S9. The bottom row of cells (T5-T8) is the top-row cell layout **rotated 180 degrees**, not
  mirrored (all parts stay on the top side). Section 3's "mirror image" wording is void.
- S10. Net classes are applied in the PCB project from the patterns printed by
  design/standalone/rf/netclasses.py plus USB90 for USB_* pairs and Power for the supply rails.


## 7. PCB floorplan decree (binding for the layout)

Board coordinates: origin at the top-left board corner, x to the right, y **down**, millimetres,
top view. Outline 240 x 105 mm, corner radius 2 mm. All parts on the top side.

### 7.1 Zones

| Zone | x | y | Owner block | Layer 3 under it |
|---|---|---|---|---|
| RF front end | 0-40 | 0-105 | rf | GND |
| RF spine (50R link, low-pass, star, 75R branches) | 40-200 | 46-59 | rf | GND |
| Tuner cells T1..T4 (left to right) | 40-200, 40 mm each | 13-46 | cell | VMID |
| Tuner cells T8..T5 (left to right, ruling B4) | 40-200, 40 mm each | 59-92 | cell | VMID |
| USB strip A (leaf hub A, pairs and PWR_EN to T1-T4) | 40-200 | 0-13 | usb | +3V3 |
| USB strip B (leaf hub B, pairs and PWR_EN to T5-T8) | 40-200 | 92-105 | usb | +3V3 |
| USB root (USB-C, ESD, choke, root hub, reset logic) | 200-240 | 0-34 | usb | +3V3 |
| USB corridor (root hub -> leaf B pair, +3V3 link) | 200-204 | 34-105 | usb | +3V3 |
| Power (jack, protection, bucks, hub LDO, fan header) | 204-240 | 34-105 | power | VMID |

- Connectors: F connector on the left edge centred at y = 52.5; USB-C on the right edge at
  about y = 14; DC jack on the right edge at about y = 78; fan header in the power zone.
- Mounting holes (M3, 6.0 mm pad, GND): (4, 4), (236, 4), (4, 101), (236, 101), (120, 4.5),
  (120, 100.5). Keep 4.5 mm radius free of parts around each.
- Fiducials: three, near (8, 12), (232, 12), (8, 93), 3 mm clear of other copper.
- Layer use: L1 parts, RF, USB, short local routes; L2 unbroken GND everywhere (the only
  openings allowed are via anti-pads and the S1 cut-out); L3 planes as in the table, split
  lines at the zone borders; L4 GND pour plus slow signals and power links. No RF75, RF50 or
  USB90 track may cross a split in its reference plane (L2 has none) nor change layer
  (single exception: the one twist per hub-to-hub link of ruling B3).
- Vias: through-hole only, 0.45 mm pad / 0.20 mm drill (spec 05); power vias 0.60 / 0.30.

### 7.2 Tuner cell block (40 x 33 mm)

Cell-local frame: origin at the cell's corner, x 0..40, y 0..33, drawn for a **top-row** cell:
local y = 0 is the USB edge (towards strip A), local y = 33 is the spine edge. Board position
of top-row cell k (1..4): local (x, y) -> board (40*k + x, 13 + y). Bottom-row cell k (5..8) is
the same block rotated 180 degrees: local (x, y) -> board (400 - 40*k - x, 92 - y), so T5 sits
at x 160-200 and T8 at x 40-80 (ruling B4; numbering runs clockwise round the board).

Ports (cell-local, all on L1; the 1.0 mm stitched ground ring of ruling T9 is interrupted there):

| Port | Local position | Direction and geometry |
|---|---|---|
| RF_IN | (20.00, 33.0) | RF75 0.14 mm track leaving the cell towards +y; ring gap x 18.5-21.5 |
| USB_N | (19.76, 0.0) | USB90 pair 0.28 / 0.20 leaving towards -y, centred on x = 20.00 |
| USB_P | (20.24, 0.0) | the natural order with U?02 at rotation 0 (pad 40 right of pad 41) |
| PWR_EN | (23.00, 0.0) | 0.20 mm track leaving towards -y; ring gap x 18.5-24.0 |
| VMID | anywhere | vias from the cell's FB7 input down to the L3 VMID plane |
| GND | everywhere | L2 plane, ring and stitching vias |

- The cell is laid out once (cell 1) and replicated by code with the reference map
  n -> n + 100*(k-1) and the net map _T1 -> _Tk, RF_T1 -> RF_Tk, USB_T1_x -> USB_Tk_x,
  PWR_EN_1 -> PWR_EN_k.
- Inside the cell: tuner input network and R860 nearest the spine edge, RTL2832U nearest the
  USB edge, the 1.2 V switcher inductor and the cell LDO away from the tuner input and the
  crystal. Crystal within 3 mm of the R860 clock pins with a guard of ground vias.

### 7.3 Block interfaces

Every block module publishes a `PORTS` table (net, board x, y, layer, direction). Tracks that
join two blocks (50R link at (40, 52.5), +5V5_PRE or +5V_RF to the RF zone, +3V3 from the hub
LDO to the USB zones, VMID plane, PWR_EN and USB pairs at the cell ports) are owned as follows:
the usb block routes up to the cell ports; the rf block routes the spine up to the cell RF
ports; everything else that crosses a zone border is routed by the integrator from PORTS to
PORTS.

## 8. Rulings on the schematic audit (three independent auditors, as-built netlist)

No blocker. One major circuit finding (S11), accepted; the rest are robustness and record
items. After these fixes the component count is no longer 939; **the exported netlist
kicad/out/octotuner.net is always the truth for counts.**

- S11. VBUS-absent latch (major, accepted). With U304 pin 5 on VBUS_UP the root hub's D+
  pull-up back-feeds VBUS_UP through the ESD array and the board never sees the cable being
  pulled. Fix: **U304 pin 5 goes to its own net with only 100 nF to GND**, not to VBUS_UP.
  C301, R307 and the sense divider stay on VBUS_UP. First-article check: pull the cable while
  enumerated; VBUS_UP must fall below 0.8 V and the host LED go dark within about 50 ms.
- S12. Root-hub PRTPWR1/2 (BC_EN straps) get the S2 recipe: R322/R323 = 2.2 k at the pin,
  R324/R325 = 22 k in series (strap pin sees at most 0.30 V from a charged C321/C322).
- S13. Root-hub OCS_N1 and OCS_N2 each get 10 k to the root hub's 3.3 V.
- S14. Stagger capacitors go back to **none / 100 nF / 220 nF / 470 nF** with the 100 k series
  resistor and the 10 k strap pull-down of U3 (the strap hazard is gone, so real separation of
  about 1 ms or more per cell is wanted). Every cell gets **1 nF from its LDO EN pin to GND,
  inside the cell**, against coupled edges on the high-impedance enable line.
- S15. BUCK2 pre-regulator target becomes **5.50 V +/-0.05 V nominal** from Basic 1 % resistors
  (replaces P2's 5.76 V): worst case stays below 5.8 V and the RF LDO keeps >= 0.3 V headroom.
- S16. Fan header: silkscreen "FAN = VIN (9-20 V)"; the series link R403 becomes an 0805 0 ohm.
- S17. Test pads (1.0 mm) on VBUS_UP, VBUS_OK, HUB_RST_N, LEAFA_EN, LEAFB_EN and PWR_EN_1,
  PWR_EN_4, PWR_EN_5, PWR_EN_8.
- S18. Antenna match. A high-pass ladder cannot absorb the as-built node capacitance. The
  layer-2 cut-out of S1 is extended under C1 pad 2, D1, R2 and C2 pad 1, and a **series 0402
  site is added in RF_ANT** for a small compensating inductor (value from simulation, 0 ohm
  if it does not help). The as-built return loss and gain are recorded in docs/footprints/rf.md.
- S19. The PGA-103+ uses the plain three-land footprint; its ground vias are placed by the
  layout from an EP_VIAS-style field like every other part (S3 has no exception).
- S20. Net classes on the board: USB90 for USB_T*_P/N and for the HUBA, HUBB, USB_CONN and
  USB_UP pairs; RF75 also for the cell-internal RF_A_Tk, RF_B_Tk and TUN_RFIN_Tk; RF50 for
  LNA_OUT, RF_LINK50, LPF_1, LPF_2, RF_STAR.
- S21. Duplicate footprint files in two project libraries stay (the build proves the copies
  identical); the TCXO build is a named variant documented in the user guide, never an
  ad-hoc DNP edit.
- S22. Additions to the first-article gates: measure the R860 package (outline, exposed pad)
  on received parts before assembly; the PCBA order asks for a 0.10 mm stencil; VMID dip with
  four cells of one leaf switched on together.
- S23. Accepted as built after the fix round: the pre-regulator is 5.52 V (47 k + 12 k over
  10 k; nets +5V5_PRE / +5V5_F); R436 is the tuning part if the first-article PSRR
  measurement wants more LDO headroom. The stagger order of ports 2-4 is typical, not
  guaranteed across the LDO enable-threshold window (first-article gate with S22). The leaf
  enable high level behind 22 k is accepted on the interpolated hub output characteristic.

## 9. Schematic freeze (after the fix round and its independent verification)

The schematic is **frozen for layout**: 961 components, ERC 0 errors / 0 warnings, model equal
to the exported netlist, every ruling S11-S19 verified pin by pin by an independent engineer.
From here on only values on existing footprints may change.

- S24. Antenna match, as built and as honest as the model allows: L9 = 13 nH sits **behind C1**
  (between C1 and the D1/R2/C2 node, net RF_DCB) - position accepted, it is where it works.
  Modelled input return loss 9.7 dB at the worst point of 470-862 MHz, 7.5 dB worst case over
  tolerances; the original 10 dB objective is not guaranteed. First-article gate: **>= 8 dB in
  470-862 MHz and >= 7 dB in 174-230 MHz** measured at J1; L9 (10-15 nH on the same land) is
  the tuning part. L9 is added to the ESD test (inductance and resistance after the strikes).
- S25. **RF_LINK50 routed length 85-100 mm (target 90 mm), never under 80 mm** - the match
  depends on it because the LNA input follows its load. After routing, antenna_match.py is
  re-run with the routed length; L9 and, if it makes the match robust, the low-pass values
  C10/L6/C11/L7/C12/L8 may be re-picked from stocked values (value-only change, authorised).
- S26. The layer-2 cut-out is the one specified in docs/footprints/rf.md section 7: nine lands
  (GDT1.1, R1.1, C1.1, C1.2, L9.1, L9.2, D1.1, R2.1, C2.1) each grown by 0.75 mm, no L1 pour
  inside, L3 solid ground beneath, stitching vias around it at <= 2.5 mm pitch.
- S27. Schematic generation and PCB generation are never run at the same time (both write
  kicad/octotuner.kicad_pro). During layout the schematic is not regenerated except by the
  integrator for an authorised value change.
- S28. Further first-article gates: the S11 unplug test and a High-Speed eye check at the
  root port (the ESD clamp rail floats); PWR_EN timing at TP381/384/385/388; LEAFA_EN /
  LEAFB_EN high level at TP304/305; +5V_RF ripple with R436 as the headroom tuning part;
  R403 acts as the fusible link of the fan branch.

## 10. Rulings on the PCB toolkit (design/pcb, reviewed independently: ready for block authors)

- L1. The USB90 skew rule carries `(within_diff_pairs)`; the verbatim spec-05 rule compared
  every USB90 net with the longest one. Confirmed.
- L2. Power-class tracks may neck down to the pad width at fine-pitch pins: the rule file's
  Power minimum track width becomes 0.20 mm and the toolkit's stats target fails the build if
  any Power net has more than 3 mm of track below 0.30 mm per pin. Necks are then ordinary
  tracks (visible to every track rule), not net-tied copper lines.
- L3. Clearance of RF75 / RF50 / USB90 tracks to copper **pours** is >= 0.40 mm, in the rule
  file. Clearance of those tracks to other nets' tracks and pads is waived only inside the
  courtyard of the IC they start or end on (pin escapes; the zone is grown by 1.0 mm and bounded by ruling B1); if KiCad cannot express that, the
  escapes stay as the toolkit does them today and the reviewers measure them.
- L4. RF50 width (0.35 mm) is enforced in the rule file like RF75.
- L5. The USB corridor zone is x 200-204, y 34-105 (table in 7.1 corrected), so the +3V3
  layer-3 region joins strip B over the full corridor width.
- L6. Ground ring (T9) as the toolkit draws it: 1.0 mm copper band, stitching vias on the
  inner half, 0.4 mm solder-mask opening on the outer half. It is a shielding fence and a
  rework provision for a soldered frame; no can is fitted.
- L7. Generated boards and images of the standalone and demo builds are not committed; the
  block sources and the main board are.


## 11. Rulings on the first block layouts (phase 3b: rf done, cell and USB root partial, power cut off)

Accepted as delivered: the **rf block** (standalone DRC 0 errors, parity 0, RF_LINK50 routed
90.4 mm). The match model re-run with 90.4 mm gives worst input return loss 10.03 dB over
470-862 MHz, 8.54 dB over 174-230 MHz and 7.76 dB in the tolerance run, so **L9 stays 13 nH**
and the low-pass values stay as they are (the S25 re-pick is not needed); 15 nH (C98055) is
the first tuning step at the first article. The cell block's placement and replication and the
USB root zone's placement are accepted; the rulings below unblock what is left.

- B1. **Pin-escape zone** (refines L3; settles cell pin 42 and root-hub pins 5/29/32). The
  waiver area ESCAPE_<ref> of every IC with an RF75, RF50 or USB90 pad becomes that IC's
  courtyard **grown by 1.0 mm**. Inside it another net's track (or via) only has to meet the
  general clearance. The waiver is bounded: per IC and per other net, the length of that net's
  copper lying inside the zone and closer to an RF75/RF50/USB90 track than the class rule
  must not exceed **1.5 mm**, and the toolkit's stats target fails the build above that.
  Outside the zones, vias of other nets count like tracks in the four controlled-impedance
  clearance rules (GND exempt, so fences and shunt vias are unaffected); a via at the zone
  edge is no longer a way around the rule. Reason: at 0.4/0.5 mm pitch the first 0.3 mm
  outside a courtyard cannot meet 0.5 mm, and a decoupled supply pin or a crystal pin running
  beside a pair for at most 1.5 mm couples nothing measurable at 480 Mb/s; the package pins
  themselves sit that close. Consequence: RTL2832U pin 42 (+1V2_USB) is connected with C1140
  moved next to it; U301 pins 5, 29 and 32 escape as ordinary tracks.
- B2. **Upstream path without twists** (USB F2). Authorised schematic amendment, pin
  assignment only (exception to S27, done before any PCB generation and never at the same
  time): L301's windings are swapped, D+ (USB_CONN_P -> USB_UP_P) on winding B (pins 2 -> 3)
  and D- on winding A (pins 1 -> 4). Both lines still enter on the pin 1/2 side and leave on
  the 3/4 side, so the part stays a common-mode choke (TDK: "no polarity"); a winding is never
  connected in reverse. If the pad geometry shows that this alone does not make the path
  J301 -> U304 -> L301 -> U301 planar, U304's two symmetric channels (I/O1 = 1/6, I/O2 = 3/4)
  may be swapped as well. Result required: USB_CONN and USB_UP with zero vias. ERC, the netlist
  checks (updated for the new pins), parity, BOM and the PDF are regenerated and must pass;
  docs/footprints/usb.md and the usb.py header text follow.
- B3. **Hub-to-hub twist** (USB F3). The chirality argument is right: every USB2514B port has
  D- on the lower pin number, so a root-downstream to leaf-upstream link between two hubs on
  the same side cannot be planar, and the pin-strap mode cannot swap polarity. Exactly **one
  twist per hub-to-hub link** (HUBA, HUBB) is allowed, built per spec 03 section 6.2 rule 4:
  both lines change layer, the same number of vias on each line (2), the L4 pieces at most
  4 mm long with an L3 GND island beneath them, placed within 10 mm of the leaf hub. The
  stats target whitelists exactly that on HUBA_P/N and HUBB_P/N and nothing else. Hub to cell
  links need no twist (the cell ports were decreed in the matching order) and get none.
- B4. **Bottom-row order** (USB F4). Ruling U5 stays (leaf B ports 1-4 = T5-T8); the cells
  move instead of the nets: bottom-row cell k is placed at local (x, y) -> board
  (400 - 40k - x, 92 - y), so T5 sits at x 160-200 and T8 at x 40-80, and the tuner numbers
  run clockwise round the board (T1-T4 top row west to east, T5-T8 bottom row east to west).
  With leaf B's downstream edge facing the cells, port 1 then leaves towards T5 without a
  crossing. No schematic change; the rf block re-assigns RF_T5..RF_T8 to the branch ends at
  (180, 59), (140, 59), (100, 59), (60, 59) (branch geometry unchanged, T5/T8 and T6/T7 are
  equal pairs); silkscreen and the udev documentation follow the positions.
- B5. **Strip space at the middle mounting holes** (USB F5). The holes stay at (120, 4.5) and
  (120, 100.5). Each leaf hub sits east of its hole; only the two farthest pairs (T1, T2 in
  strip A; T7, T8 in strip B) pass the hole on L1, and their PWR_EN lines may pass on L4
  (slow enable lines; L2 GND stays between them and the pairs). Leaf-pin to RTL-pin length per
  pair: target <= 100 mm, hard limit 130 mm (stated per pair; USB 2.0 High-Speed on this
  stack-up tolerates far more, the limit keeps margin for the twist and the choke).
- B6. **RF and cell node joins.** Joins between adjacent series 0402 parts of an RF chain may
  be small net zones as wide as the smaller land and at most 1 mm long (the RF75-to-RF75 1.5 mm
  rule cannot be met between adjacent 0402 nodes); the pour keeps 0.40 mm from them (0.75 mm
  inside the S26 cut-out). Accepted in both blocks.
- B7. **RF block deviations accepted**: J1 off the 0.05 mm grid with its library silk on the
  edge (2 silk_edge_clearance warnings); SMT parts within 3 mm of J1's legs (J1 is soldered
  after reflow; the DFM review checks access); C1's own 0805 land gap of 0.91 mm; star island
  3.56 mm; the 1.4 mm RF_LINK50 excursion; unequal branch lengths (equal treatment, not equal
  length). TP406, TP407 and TP421 are assigned to the rf block (free room x 24-39, y 78-96).
- B8. **Cell deviations accepted**: ring band 0.5-1.5 mm inside the cell edge; switcher
  feedback sensed at the pin-20 capacitor; IF pair 2.35 mm length difference (IF of a few MHz);
  short L4 supply hops on the power via. Crystal guard: at least six GND vias within 3 mm of
  the crystal outline; C1113/C1114 may move by up to 1 mm to make room.
- B9. **USB root deviations accepted**: J301 centred at y = 21; its courtyard 0.78 mm beyond the
  edge (mid-mount mouth); the 0.16 mm pair-to-pair stretch at the DN1/DN2 fan-out (inside the
  B1 zone). Root crystal: X_OUT within 5 mm of its pin preferred, at most 6.5 mm accepted with
  a GND guard. The long router-drawn LED lines should be redrawn short by hand.
- B10. **Power block**: continues from the partial files of the interrupted run
  (blocks/power.py, power_geo.py); its brief is unchanged.

## 12. Rulings on the layout reviews (phase 3c)

State reviewed: all 961 parts placed, kicad-cli DRC 0 errors / 0 unconnected / parity 0
(57 warnings: 47 silk_overlap of 0402 library outlines, 10 lib_footprint_mismatch from silk
edits), stats PROBLEMS none. Three independent reviewers (findings in
docs/layout/REVIEWS_phase3c.md) found **no blocker**, two majors (DFM) and nineteen minors.
Rail drops measured by a DC solve: VMID 17.5 mV to the farthest cell (allowance 30 mV), +3V3
7.1 mV, +5V5_PRE 33 mV. The integration deviations I1-I14 of docs/layout/BOARD.md are
accepted (the fiducial clear area is a 3 mm diameter, the usual reading for a 1 mm fiducial),
except where a ruling below changes them.

- V1. **Parts keep 3.0 mm from the long edges** (DFM major; spec 05 4.3/6: the board is
  delivered with JLCPCB-added rails, which can only go on the long edges because J1, J301 and
  J401 overhang the short ones). Every part's lands and body stay >= 3.0 mm from y = 0 and
  y = 105; the stats target fails the build otherwise. C404 at 1.4 mm from x = 240 is accepted
  (no rail there). Order notes (phase 4): mouse-bite rails on the long edges, never V-cut.
- V2. **High-Speed pairs near the board edge** (SI). On this stack-up the L1-L2 dielectric is
  0.21 mm, so the field is contained within about 5h: the outer line of a pair keeps >= 1.0 mm
  from the L2 plane edge (replacing spec 03 rule 2's generic 2 mm), with an L1 GND strip
  stitched at <= 3 mm pitch between pair and edge where it fits. The V1 band is part-free, so
  the hub-to-hub lanes live there.
- V3. **No via in or at a pad** (DFM major). Except the EP_VIAS of exposed pads, every via's
  copper keeps a solder-mask web of >= 0.10 mm to the mask opening of any SMD land; the stats
  target checks it. To fix: C335/C355 pad 1, U302/U303 pin 5, FB401, C431, FB403, Y302/Y303.
- V4. **Twist return path** (completes B3). Each twist signal via has a GND via within 1.0 mm
  (centre >= 0.60 mm from it) landing on the L3 GND island; each island has >= 4 GND vias; no
  other net may encircle a twist on L4 (the L4 GND pour must be continuous around the L4
  pieces). The stats target checks the 1 mm condition.
- V5. **S26 cut-out stitching**: no gap along the cut-out outline over 2.5 mm, in particular
  either side of the point where LNA_IN leaves it.
- V6. **Star island in the match model**: the RF match model includes the island copper
  (about +1.6 pF, computed from the board). Restated figures: worst return loss 9.83 dB over
  470-862 MHz, 8.35 dB over 174-230 MHz, 7.79 dB in the tolerance run. The S24 gates
  (>= 8 dB UHF, >= 7 dB band III) stand; L9 stays 13 nH, 15 nH is the first tuning step.
- V7. **Cell ring**: the ring via missing beside the ADC decouplers (cell-local (14.0, 0.25))
  is added in the cell, so all eight get it; the silk references move off the ring.
- V8. **Spec 03 deviations accepted** with the reviewer's estimates: T1/T2 and T7/T8 at a
  0.60 mm edge gap over about 36 mm (NEXT about -45 dB, 2 mV on 400 mV); HUBA/HUBB at 0.24 mm
  for 2.35 mm at the root fan-out; hub crystals 0.72-0.97 mm from a pair; HUBB 148.5 mm (about
  0.75 dB at 240 MHz); leaf X_IN 7.95 mm from its pin (about 0.85 pF stray, pulling far inside
  the USB +-500 ppm budget). Pairs spread to 0.9 mm where V1/V2 leave room. Covered at the first
  article by High-Speed enumeration of all eight tuners and the S28 eye check.
- V9. **Leadless-package body ring** (spec 05 4.6, AOI and rework): the cell LDO neighbours
  C1x43/C1x45/C1x46 move to >= 1.0 mm (one cell edit, all eight); at U404, U301 and U401 the
  same where it costs under 0.5 mm of decoupling distance, otherwise >= 0.65 mm is accepted.
- V10. **Test pads**: access is by hand probe, not bed-of-nails, so >= 0.8 mm pad-to-body is
  accepted, except beside parts taller than 3 mm (C404, J402, the power inductors): >= 2.0 mm.
  Authorised schematic amendment (test pads only; bare pads with no BOM line, like S17): one
  pad on +3V3_T1 at the cell LDO output (the cell copy gives all eight) and two GND pads in the
  power zone so that every power test pad has GND within 10 mm (about (219, 62) and (215, 40)).
- V11. **Silkscreen strokes** >= 0.15 mm (JLCPCB minimum): the toolkit widens the 0.12 mm
  footprint strokes on the board and checks it in stats; the lib_footprint_mismatch warnings
  this causes are accepted as a class. The 0402 silk_overlap warnings are accepted (library
  outlines only, no text).
- V12. **Stencil**: the F.Paste output omits every DNP pad (phase 4).
- V13. **Decoupling at the pin** (target <= 1.5 mm pad edge to pad edge): C1k05/C1k06 at R860
  pins 2/11, C1k28/C1k35 at RTL2832U pins 43/44/47, C316 at root pin 36, C336/C356 at leaf
  pin 5 where V1/V2 leave room. The optional PLLFILT/CRFILT capacitors come last.
- V14. **Power stages**: FB401.2 copper extended with >= 4 vias of 0.60/0.30 into the L4
  strap; BUCK1: C411/C412 turned so their GND terminals face PGND, one more GND via per PGND
  side within 1.5 mm, CBOOT C415 next to pins 13/14 (SW under the device per the datasheet);
  BUCK2: C432 directly across pins 3/4, VIN copper >= 1.0 mm wide, two GND vias at pin 4 /
  C432.2, C431 turned with its GND pad towards pin 4.
- V15. **Cell LDO exposed pad**: two more GND vias at the exposed pad; in cells 2, 3, 5 and 6
  the integration copper (VMID ties, PWR_EN) pulled back about 0.5 mm to open the GND island.
  The 50 mm2 copper rule is waived at the estimated Tj <= 86 C worst case.
- V16. **+5V5_PRE link**: widened to >= 1.0 mm on L4 wherever the route allows (target drop
  <= 20 mV at 150 mA). Headroom budget: 5.345 V minimum - link - FB402 - 5.05 V maximum
  >= 0.25 V worst case, 0.48 V typical; R436 stays the tuning part (S28).
- V17. **Surge path beside HUBB** accepted with the stitched GND strip and solid L2 between
  them (minimum gap 1.92 mm); LEAFB_EN moves >= 1.5 mm from VIN_RP / VIN_FUSED copper.
- V18. **Thermal**: P6 holds at typical load with about 9 K margin at the hottest crystals
  (cells 4 and 5). First-article gate: thermocouples on Y1401 and Y1501 at 35 C ambient with
  all eight tuners streaming must read <= 65 C; otherwise the free-air statement becomes 30 C
  or the fan becomes mandatory.
- V19. **Stitching**: gaps along the hub-to-hub lanes close with V2; around J1, J301 and J401
  the footprints set the gaps; elsewhere <= 5 mm.

Addendum after the cell and USB fix rounds (phase 3d):

- V20. **Decoupling distances waived at the measured values**, each capacitor with its own GND
  via: RTL2832U pins 43/44 (C1128 2.70 mm, C1135 2.89 mm; B1's pin-42 feed and the 0.4 mm fan
  leave no 0402 slot nearer), R860 pin 11 (C1106 3.30 mm, boxed in by the clock, IF fan and
  the B8 crystal guard), leaf-hub pin 5 (3.81 mm, between two port escapes under the B1
  bound) and leaf-hub pin 23 (3.56 mm through its via and the L3 rail island, forced by V1).
  These rails also carry their bead and bulk capacitor; no BOM change (no 0201 parts). The
  optional PLLFILT/CRFILT capacitors stay where they are.
- V21. **Cell test pads**: the cell ring's exposed GND strip, 1.25 mm from each TP1k01, is the
  probe ground; this satisfies the GND-within-10-mm rule of V10 for the cells.
- V22. **Accepted as measured**: T7/T8 at 0.60 mm for 1.7 mm beside the PWR_EN_6 port via
  (the rest of the pair is spread to 0.91 mm); C315 0.80 mm from U301's body.
- V23. **LEAFB_EN clearance (completes V17)**: the power block pulls its VIN_RP L1 pour back to
  x >= 204.85 for y <= 48.5, which gives LEAFB_EN's via, L1 hop and port >= 1.5 mm.

Addendum after the phase 3d verification (full board: DRC 0 errors / 0 unconnected / parity 0,
stats PROBLEMS none with all V-checks; independent verifier: no blocker, no major):

- V24. **Accepted as measured**: R411 (100R, the deliberate slow-edge resistor) 4.6 mm from
  RBOOT pin 13 on a 7 mm 0.20 mm track. With 100 ohm in series the track inductance adds about
  70 ps, nothing against the intended slow edges, and C415 now sits at pins 10/14 as the
  datasheet asks. The track stays on L1 over solid L2 under the switch-node distance rules.
  U401 pin 2 to C416 1.67 mm accepted. Cell 6's LDO GND island (20.6 mm2, six GND vias within
  1.5 mm of the exposed pad) falls under the V15 waiver. C334/C335/C354/C355 at 0.95 mm from
  the leaf hub bodies fall under V9's 0.65 mm floor (moving them outward would break V1).
- V25. **Mounting holes** H401-H406 are exempt from V1: they are plated GND holes, not
  assembled parts, and see no depanelling stress.
- V26. **+5V5_PRE headroom**: V16's 0.25 V worst-case budget replaces S15's 0.3 V figure; it is
  0.318 V over 0-85 C and 0.291 V only in the -40..150 C reference corner. R436 unchanged.
- V27. **Probe ground**: the GND-within-10-mm rule of V10 applies to rail test pads (ripple
  and noise measurements). The USB-zone pads carry slow logic (VBUS, reset, enables) and use
  any GND point: the test loops TP421-TP424, the mounting holes or the USB-C shell.
- V28. **Pads near High-Speed lines**: outside the B1 zones, pads of other nets (GND exempt)
  keep >= 0.5 mm from USB90 tracks and >= 0.6 mm from RF75 tracks, like tracks and vias; the
  rule file's controlled-impedance clearance rules are extended to pads, and every hit is
  fixed or listed. To fix now: C339.1 (leaf crystal input X1_IN, 0.47 mm from USB_T1_N) and
  C350.1 (0.225 mm from USB_T8_P).
- V29. **L2 web at via rows**: vias whose anti-pads would merge into an L2 slot within 1 mm of
  a USB90 or RF track are spaced so an L2 web >= 0.15 mm survives between anti-pads: the leaf A
  strap-via row (x 137.4-141.6, y 2.45-3.72, now a 4.26 x 1.27 mm slot 0.35 mm from HUBA_P) is
  staggered or moved.
- V30. **Last stitching gaps**: GND vias at the board edge x = 240, y 38-40 (or the VMID via
  block moved 1.2 mm west), around the L401 body perimeter, near (231.25, 94.25), and one in
  the HUBB south strip at about (200.75, 104.27) so its pitch is <= 3 mm.
