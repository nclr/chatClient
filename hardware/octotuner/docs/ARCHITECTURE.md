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
- U3. Leaf PRTPWRn -> series 10 k -> PWR_EN_n, with a capacitor to GND at the PWR_EN side that
  staggers the four cells of a leaf: none, 100 nF, 220 nF, 470 nF (ports 1..4). The 100 k
  pull-down per PWR_EN stays. These parts live on the USB sheet, not in the cell.
- U4. Reset chain, VBUS sensing, USB-C connector, ESD array and common-mode choke as spec 03.
  Add 22 k across the VBUS sense capacitor for a fast cut-off on unplug.
- U5. Port map: leaf A (root port 1) ports 1-4 = T1-T4; leaf B (root port 2) ports 1-4 = T5-T8.
- U6. One High-Speed bus for eight multiplexes is accepted. PROTO-GATE: 24 h eight-stream soak.

### Power (spec 04)
- P1. Architecture B as specified: BUCK1 LM61460 -> VMID 4.03 V; TLV75533P per cell;
  TLV75733P for the hubs (+3V3); BUCK2 TPS62933F -> TLV76750 for +5V_RF.
- P2. BUCK2 feedback changes so the pre-regulator sits at **5.76 V** (R433 = 62 k), below the
  6 V absolute maximum of the LNA.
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
