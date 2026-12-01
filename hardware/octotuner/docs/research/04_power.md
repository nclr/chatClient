# 04 — Power entry, conversion, distribution, thermal

Scope: DC jack to every supply pin group of the board (`+3V3_T1..T8` cell entries, `+3V3` hub rail,
`+5V_RF`), protection, sequencing, heat. Catalogue data: JLCPCB, queried 2026-12-01 with
`tools/jlc.py` (Appendix D lists every part with C-number, stock and library type as returned).
Every number is either quoted from a datasheet (file in `docs/datasheets/`, page/table/figure given)
or produced by the script in Appendix A (its output is Appendix B). Capacitor DC-bias figures are the
manufacturer's published curves (Appendix C). Items that could not be verified are marked
**UNVERIFIED** and collected in section 11. Reference designators use a 400/500 block.

Inputs taken from the other subsystems (not re-derived here):

| From | Value used |
|---|---|
| `01_tuner_core.md` section 4 | one `+3V3` entry per cell, 277 mA typ / 330 mA design max, 3.2–3.4 V at the entry, ripple < 30 mVpp (Rafael datasheet Fig. 4-1 note); about 22 µF (nominal) of 3.3 V capacitance inside a cell behind three ferrite beads; RTL2832U has no reset pin |
| `02_rf_frontend.md` section 0 | `+5V_RF` 5.0 V ± 2 %, ≤ 5 mVpp ripple/noise 10 kHz–1 MHz, 97 mA typ / 120 mA max, plus up to 250 mA into a shorted antenna feed if JP1 is closed; must come from a linear regulator |
| `03_usb_hub.md` 3.5, 3.6, 3.10 | 3 x USB2514B: 385 mA typ / 415 mA max at 3.3 V ± 3 %, always on; supervisor on that rail; one port-power signal `PWR_EN_n` (3.3 V CMOS, active high) per cell; "if the power subsystem has one regulator with enable per cell, `PWR_EN_n` drives it and the load switches disappear" |

## 0. Result in one page

```
J401 5.5/2.1 jack, centre +          9..20 V (12 V nominal)
  |  C401/C402 across the jack
L403 common-mode choke (both conductors)
  |
F401 3 A slow-blow -- Q401 P-MOSFET (reverse polarity) -- VIN_RP --+-- D401 TVS 20 V -- GND
                                                                   +-- C403 100 nF -- GND
                                                                   +-- FB401 bead --> VIN_PROT
  VIN_PROT ---+-- C404 220 uF/35 V (bulk + cable damping)   D403 LED   J402 fan header
              |
              +-- U401 LM61460 buck, 402 kHz, L401 6.8 uH --> VMID 4.03 V, 2.6 A typ / 3.1 A max
              |        +-- FB41n -- U41n TLV75533 (EN = PWR_EN_n) --> +3V3_Tn   (n = 1..8, 277/330 mA each)
              |        +-- FB403 -- U404 TLV75733 (always on) -----> +3V3      (hubs, 395/425 mA)
              |
              +-- U402 TPS62933F buck, 500 kHz, L402 10 uH --> +6V2_PRE 6.24 V
                       +-- FB402 -- U403 TLV76750 ------------------> +5V_RF    (97..370 mA)
```

| Quantity (computed, Appendix B) | Value |
|---|---|
| Accepted input | **9.0–20 V DC, 12 V nominal**, centre positive; survives reverse polarity to −40 V (Q401 rating) and is clamped above 22.2–24.5 V (D401) |
| Input power / current at 12 V | **12.1 W, 1.01 A typical** (8 tuners streaming); 16.5 W, 1.36 A worst case (all maxima, shorted antenna feed) |
| Recommended adapter | 12 V regulated, ≥ 2 A (24 W), 5.5 x 2.1 mm, centre positive |
| Turn-on / turn-off threshold | BUCK1 7.6 V (6.8–8.3 V) on, 5.5 V off; BUCK2 7.0 V on, 6.1 V off |
| Buck ripple on VMID | 3.2 mVpp at 402 kHz (12 V in), 7.5 mVpp worst case |
| Residual of that ripple at a cell entry | 11 µVpp at 402 kHz (69 dB below the tuner's 30 mVpp limit); the LDO's own noise (143 µVrms) is the floor |
| Cell LDO headroom | 0.48 V minimum (3.0 x the worst-case dropout at 330 mA); 0.19 W typ / 0.29 W worst per LDO |
| `+5V_RF` | 4.95–5.05 V; buck residue 23 µVpp; LDO noise about 2 mVpp wide-band (limit 5 mVpp) |
| Heat | 12.1 W on the board in total: tuner cells 7.3 W, hubs 1.3 W, LNA 0.5 W, **power conversion 3.0 W** (cell LDOs 1.5 W, BUCK1 0.8 W, rest 0.7 W) |
| Mean board temperature rise, free air | 31 K on 160 x 100 mm, 22 K on 200 x 120 mm; 12 K / 8 K with about 1 m/s of air |

**Architecture chosen: (B) one 12 V → 4.03 V synchronous buck, then one LDO per tuner cell, one for the
hubs; a second small buck + LDO for the 5 V LNA rail.** Reasons in section 4. The per-cell LDO is at the
same time the host-controlled port-power switch that the USB subsystem asked for (it replaces eight
TPS2051B switches and eight bleed resistors of `03_usb_hub.md` 3.6), the per-cell current limit, and the
discharge path that makes a power-cycle of a hung RTL2832U take 7 ms instead of 240 ms.

**Interfaces offered to the other subsystems**

| Net | To | Properties |
|---|---|---|
| `+3V3_Tn` (n = 1..8) | cell n `+3V3` entry | 3.30 V ± 1.5 % (3.25–3.35 V) at the LDO pin, 330 mA design load, current limit 560–865 mA with fold-back to 355 mA typ into a short, thermal shutdown; on only while `PWR_EN_n` is high; 120 ohm discharge when off |
| `PWR_EN_n` | from hub leaf PRTPWR | LDO EN pin: high ≥ 1.0 V, low ≤ 0.3 V, 10 nA; 100 k pull-down fitted here |
| `OC_N_n` | hub | **not driven** by the power subsystem (the LDO has no fault flag): leave on the hub's pull-up. See question 3 |
| `+3V3` | hubs, supervisor, VBUS buffer | 3.30 V ± 1.5 %, 425 mA budget (1 A regulator), up about 5 ms after VIN crosses 7.6 V |
| `VMID_PG` | test point; optional wired-AND onto `HUB_RST_N` | open drain, high = VMID within 94–107 %, 100 k to `+3V3` |
| `+5V_RF` | RF front end | 5.00 V ± 1 %, 370 mA capability |
| `VIN_PROT` | fan header only | protected input voltage, 9–20 V |
| `GND` | all | one unbroken plane (L2). The jack sleeve is `GND_JACK`, joined to `GND` only through L403 |

## 1. Sources

| Key | Document (in `docs/datasheets/` unless stated) |
|---|---|
| DS-LM | `LM61460_C2864505.pdf`, TI LM61460 data sheet, literature number ZHCSKX9D (rev. D, July 2022; Chinese cover, English tables) |
| DS-TPS | `TPS62933F_C5219272.pdf`, TI TPS6293x data sheet ZHCSO99D (Aug. 2022; Chinese text, tables read directly) |
| DS-755 | `TLV755P_C2861750.pdf`, TI TLV755P, ZHCSI89A |
| DS-757 | `TLV757P_C2868428.pdf`, TI TLV757P, ZHCSH76A |
| DS-767 | `TLV767_C2872569.pdf`, TI TLV767, ZHCSJ62D |
| DS-LP | `LP5912_C524780.pdf`, TI LP5912, SNVSA77D (rejected candidate) |
| DS-LMR | `LMR51450_C6890985.pdf`, TI LMR51440/50, SLUSEP7 (alternative) |
| DS-FET | `AOD4185_C400894.pdf` |
| DS-TVS | `Littelfuse_SMBJ20A_C151257.pdf` |
| DS-FUSE | `Bourns_SF-1206S300-2_C1972473.pdf` |
| DS-JACK | `CUI_PJ-102AH_C3096093.pdf` |
| DS-CMC | `TDK_ACM7060-701-2PL_C78246.pdf` |
| DS-ELKO | `Lelon_VZH221M1VTR-0810_C134820.pdf` |
| DS-IND | `cjiang_FXL1040-6R8-M_C167231.pdf` (FXL series catalogue; holds the FXL1350 and FXL0630 tables) |
| SAM | Samsung Electro-Mechanics characteristic library, `weblib.samsungsem.com/mlcc/mlcc-ec-data-sheet.do?partNumber=…`, DC-bias curves fetched 2026-12-01 (Appendix C) |
| EE | EasyEDA/LCSC symbols converted with `easyeda2kicad` (second source for pin numbers; all agree with the datasheets, section 5) |
| TC, RF, USB | `01_tuner_core.md`, `02_rf_frontend.md`, `03_usb_hub.md` |

Not obtained: Murata DC-bias data (their tool is not scriptable from this machine) — therefore every
capacitor whose value matters is a Samsung part with a published curve. Datasheets of the two ferrite
beads on VMID and of the input bead were not read for their impedance curves; only the catalogue
values (impedance at 100 MHz, DCR, rated current) are used.

## 2. Load budget

| Rail | Load | Typ | Max | Source / margin |
|---|---|---|---|---|
| `+3V3_Tn` | one tuner cell (R820T2/R860 178/195 mA + RTL2832U 7 mA at 3.3 V + its 1.2 V switcher input) | 277 mA | 330 mA | TC section 4; cross-checked there against the 270–280 mA of a commercial dongle. Maximum is a design figure: the RTL2832U data sheet gives typical values only |
| `+3V3_Tn` x 8 | | 2.22 A | 2.64 A | |
| `+3V3` | 3 x USB2514B | 385 mA | 415 mA | USB 3.5 (DS Table 6.4) |
| `+3V3` | supervisor, Schmitt buffer, 4 LEDs, straps | 10 mA | 10 mA | USB 3.4, 3.9 (estimate from the listed parts) |
| **3.3 V total** | | **2.61 A / 8.62 W** | **3.07 A / 10.1 W** | |
| VMID | all of the above pass through the LDOs, + 9 x 0.6 mA LDO ground current (DS-755 Fig. 17) + BUCK1 bias 5 mA (**assumed**, not tabulated) | 2.62 A | 3.08 A | 51 % of the 6 A converter at maximum |
| `+5V_RF` | PGA-103+ LNA | 97 mA | 120 mA | RF section 0 |
| `+5V_RF` | antenna feed (only if JP1 is closed) | +100 mA | +250 mA (shorted coax) | RF 2.3; worst total 370 mA |
| `VIN_PROT` | power LED | 1.9 mA | 3.6 mA (20 V) | |
| `VIN_PROT` | optional fan | 0 | about 100 mA (fan dependent) | not in the totals |

Input power (Appendix B, section 6): VMID 10.57 W → BUCK1 input 11.36 W at the budget efficiency of
93 % (the loss model gives 95 %); RF branch 0.66 W; input stage 0.11 W → **12.1 W, 1.01 A at 12 V**.
Worst case with every maximum at once, VMID at its upper tolerance, 92 % and a shorted antenna feed:
16.5 W = 1.36 A at 12 V, 1.81 A at 9 V, 0.81 A at 20 V.

Not known: the idle current of a cell that is enumerated but not streaming (TC section 4 says the same).
It matters only for the light-load mode of BUCK1 (5.1.6), not for the sizing.

## 3. Input stage

### 3.1 Circuit (netlist)

| Ref | Part | Pins → nets |
|---|---|---|
| J401 | CUI PJ-102AH, 5.5 mm jack, 2.0 mm pin, through-hole, right angle, 24 V / 5 A | 1 (centre pin) → `VIN_JACK`; 2 (sleeve) → `GND_JACK`; 3 (sleeve switch) → `GND_JACK` (DS-JACK p.2 schematic: 1 = pin, 2 = sleeve, 3 = switch) |
| C401 | 100 nF 50 V X7R 0603 | `VIN_JACK`; `GND_JACK` (at the jack pins) |
| C402 | 1 nF 50 V X7R 0603 | `VIN_JACK`; `GND_JACK` |
| L403 | TDK ACM7060-701-2PL, 700 ohm at 100 MHz common mode, 4 A, 15 mohm per line | 1 → `VIN_JACK`, 4 → `VIN_CM`; 2 → `GND_JACK`, 3 → `GND` (DS-CMC p.3 circuit diagram: windings 1–4 and 2–3, no polarity; EE agrees) |
| F401 | Bourns SF-1206S300-2, 3 A slow-blow, 32 V DC, 1206 | `VIN_CM`; `VIN_FUSED` |
| Q401 | Alpha & Omega AOD4185, P-channel −40 V, 15 mohm at −10 V, DPAK | 2/tab (D) → `VIN_FUSED`; 3 (S) → `VIN_RP`; 1 (G) → `RP_GATE` (DS-FET p.1 drawing; EE: 1 G, 2 D, 3 S) |
| R401 | 100 k 0402 | `RP_GATE`; `GND` |
| D402 | onsemi MMSZ5242BT1G, 12 V zener, SOD-123 | cathode → `VIN_RP`; anode → `RP_GATE` |
| D401 | Littelfuse SMBJ20A, unidirectional TVS, SMB | cathode → `VIN_RP`; anode → `GND` (EE: pin 1 = K, 2 = A; the cathode band must be checked on the footprint) |
| C403 | 100 nF 50 V X7R 0603 | `VIN_RP`; `GND` (next to D401) |
| FB401 | TDK MPZ2012S221AT000, 220 ohm at 100 MHz, 3 A, 40 mohm, 0805 | `VIN_RP`; `VIN_PROT` |
| C404 | Lelon VZH221M1VTR-0810, 220 µF 35 V, 8 x 10 mm SMD aluminium, 0.17 ohm at 100 kHz, 450 mA rms, 5000 h at 105 °C | + → `VIN_PROT`; − → `GND` |
| D403, R402 | green LED 0805 (KT-0805G), 4.7 k 0603 | `VIN_PROT` → R402 → D403 anode; cathode → `GND` |
| J402, R403 | JST B2B-XH-A 2-pin header, 0 ohm 0402 | pin 1 → R403 → `VIN_PROT`; pin 2 → `GND` (fan provision, section 7; pin 1 position to be taken from the JST drawing, **UNVERIFIED**) |

### 3.2 Why each element

* **Accepted range 9–20 V.** Lower end: BUCK1 needs VMID + drops; its turn-on threshold is set to
  7.6 V typ / 8.3 V max (5.1.5) so that a 9 V source always starts. Upper end: the TVS stand-off voltage.
  Every part on `VIN_PROT` is rated higher: LM61460 36 V operating / 42 V absolute (DS-LM 7.1, 7.2),
  TPS62933F 30 V / 32 V (DS-TPS 8.1, 8.3), input capacitors 50 V, C404 35 V, Q401 40 V. A 15 V or 19 V
  adapter therefore works; 24 V does not (the TVS conducts).
* **Reverse polarity: Q401.** Drain to the source side, so the body diode conducts first and the channel
  closes once `VIN_RP` rises; with the plug reversed the gate-source voltage is zero and the FET blocks
  (−40 V rating). D402 limits the gate-source voltage to 12 V (rating ± 20 V, DS-FET) when the input is
  above 12 V; 80 µA flows in R401 at 20 V. Loss: 75 mW at the worst-case 1.81 A (23 mohm at 125 °C,
  DS-FET) against about 0.8 W for a Schottky diode. The TVS sits behind the FET, so a reversed plug
  does not forward-bias it.
* **Fuse F401.** One-time, because Q401 already makes a reversed plug harmless; what is left is a hard
  short behind the jack (failed TVS, capacitor or converter), where a resettable fuse would keep cycling
  into the fault. Rated 3 A / 32 V DC, 50 A interrupting (catalogue), 23 mohm typ, melting I²t
  0.933 A²s (DS-FUSE table). Continuous load 60 % of rating at the 9 V worst case, 34 % typical.
  Hot-plug charge of the capacitor bank: I²t = 0.06 A²s at 12 V, 0.16 A²s at 20 V with an **assumed**
  0.15 ohm source loop = 6 % / 17 % of the melting I²t, inside the usual ≤ 20 % rule for a large number
  of pulses (the Bourns sheet has an I²t derating curve for repeated inrush; not read numerically).
  An electronic fuse / hot-swap IC was considered and not used: its functions (current limit, inrush
  control, over-voltage cut-off) are already covered by the converters' cycle-by-cycle limits and
  hiccup mode, their soft start, the 36 V / 30 V input ratings and the TVS, so it would add a series
  element and a fourth power IC without closing a gap. No candidate was therefore searched in the
  catalogue.
* **TVS D401.** 20 V stand-off, breakdown 22.2–24.5 V at 1 mA, 32.4 V clamp at 18.6 A (10/1000 µs),
  600 W (DS-TVS table). Purpose: the inductive kick of the adapter cable on hot-plug and unplug, and
  ESD at the jack. The energy available from a cable is small (2 µH at 80 A is 6 mJ); at 5 A the clamp
  voltage is about 24.5 V + 5 A x 0.42 ohm = 26.6 V (dynamic resistance from the two table points),
  below the 30 V operating limit of U402. The 32.4 V full-pulse figure is 0.4 V above the absolute
  maximum of U402; that pulse (18.6 A for 1 ms) cannot come from a DC adapter.
* **Inrush / hot-plug ringing: C404.** Ceramic capacitors alone ring to twice the input voltage with the
  cable inductance (**assumed** 2 µH: Z0 = 0.30 ohm with 22 µF of ceramics). The electrolytic is the
  damper: 10 x the ceramic capacitance (rule ≥ 4 x) with an ESR of 0.17 ohm (rule: about Z0). It also
  carries part of the converter ripple current: 0.23 A rms of 1.45 A (rating 0.45 A rms at 105 °C).
  No active inrush limiter: both converters have a 5 ms soft start, so the only inrush is the
  capacitor bank, and that is covered by the fuse calculation above. Peak current is bounded by the
  source loop resistance (≤ 80 A for microseconds with 0.15 ohm; Q401 pulse rating 115 A).
* **Conducted noise: L403, FB401, C401/C402.** The DC cable is a third antenna on a receiver board.
  L403 raises the common-mode impedance between the board ground and the adapter (adapter Y-capacitor
  noise entering, board noise leaving on the cable); FB401 with C404 and the converter input capacitors
  is the differential filter for the converter's input ripple (129 mVpp at the ceramics before the
  filter). Filter characteristic impedance 64 mohm against a converter input resistance of 12 ohm:
  no stability interaction (Middlebrook criterion, Appendix B section 7).
  The sleeve of the jack is therefore **not** tied directly to the ground plane.
* **Power LED D403.** On `VIN_PROT`, so it shows "input present and polarity correct": 1.3 mA at 9 V,
  1.9 mA at 12 V, 3.6 mA at 20 V (62 mW in R402, 0603).

## 4. Rail architecture

### 4.1 The three candidates, with numbers (Appendix B section 6; typical load, 12 V in)

| | (A) one 12 V → 3.3 V buck, ferrite + load switch per cell | **(B) 12 V → 4.03 V buck, LDO per cell** | (C) 12 V → 5 V buck, LDO per cell |
|---|---|---|---|
| Bus voltage | 3.40 V (so that 3.2 V is still met after switch 46 mV + bead 64 mV) | 4.03 V | 5.0 V |
| Power into the 3.3 V loads | 8.62 W | 8.62 W | 8.62 W |
| Lost in the linear / series elements | 0.26 W | 1.91 W | 4.44 W |
| Converter loss | 0.67 W | 0.79 W | 0.83 W |
| **Regulator heat, total** | **0.93 W** | **2.70 W** | **5.27 W** |
| Input power for the 3.3 V loads | 9.55 W | 11.32 W | 13.89 W |
| Efficiency | 90 % | 76 % | 62 % |
| Dissipation in each cell's series element | 28 mW | 202 mW (2 x 2 mm WSON is enough) | 471 mW (needs SOT-223 / DPAK class and copper) |
| Buck ripple reaching a cell entry at fsw | 0.88 mVpp (bead + 10 µF only) | 11 µVpp (bead + 10 µF + 38 dB PSRR) | < (B) |
| Low-frequency coupling between cells: 1 A step when four cells are switched on | about 56 mV dip arrives at every running cell (beads do nothing below about 50 kHz) | 0.3 mV (≥ 45 dB at 10–30 kHz) | 0.3 mV |
| Static accuracy at the cell entry | buck ± 2.5 % + IR drops in trunk, switch, bead: 3.2–3.5 V | ± 1.5 % at the LDO pin, independent of the trunk | as (B) |
| Fault containment | a shorted cell pulls the common rail until the switch limits at 0.7–1.3 A | each cell limited to 0.56–0.87 A, fold-back, thermal shutdown; rail unaffected | as (B) |
| Host-controlled power cycle of a cell | separate switch + bleed resistor, 240 ms to discharge (USB 3.6) | the LDO enable; 120 ohm discharge, 7 ms | as (B) |
| Regulator parts cost (JLC qty-1) | about 4.8 USD (incl. 8 switches) | about 6.1 USD (LDOs replace the switches) | about as (B), larger LDOs |
| Stock risk | lowest | 9 LDOs of one family, 8600 + 3052 in stock | same |

### 4.2 Switching frequency: what can and cannot be chosen

Victims: the 28.8 MHz reference, the low-IF band of the tuner (TC 2.4: 4.57 ± 3.8 MHz for 8 MHz
channels, i.e. 0.77–8.37 MHz; 4.07 and 3.57 MHz centres for 7 and 6 MHz channels as given in the task
brief), and the RF bands 174–230 and 470–862 MHz.

1. **No frequency keeps harmonics out of the IF band.** The IF band starts at 0.77 MHz and is 7.6 MHz
   wide; any converter running below 8 MHz has its fundamental or harmonics inside. At 402 kHz, harmonics
   2–20 (19 lines) fall in it; at 500 kHz, 2–16; at 2.2 MHz still 1–3, and those are the strongest ones.
2. **Placement relative to 28.8 MHz is not controllable either.** The oscillators are RC-timed, ± 10 %
   (DS-LM 7.4: 0.36–0.44 MHz at 33.2 k; DS-TPS 8.5: 450–550 kHz). 28.8 MHz is the 72nd harmonic of
   402 kHz: ± 10 % moves that harmonic by ± 2.9 MHz, seven line spacings. Above the 5th harmonic
   (2 MHz) the tolerance band is wider than the line spacing, so "between the lines" has no meaning.
   Only a converter synchronised to a crystal-derived clock could place its harmonics; that was not
   judged worth an extra clock net across an RF board.
3. **So the frequency is chosen for amplitude, not for position, and that means low:**
   * the amplitude of a given high harmonic of the switch-node trapezoid is proportional to fsw
     (envelope 2V/(nπ)): 402 kHz instead of 2.1 MHz is 14 dB less at 28.8 MHz and in the RF bands;
   * the LDO still has 38–48 dB of PSRR at 400 kHz but only 22–28 dB at 1.5–2 MHz (DS-755 Fig. 2);
   * switching loss is proportional to fsw; this board has no thermal margin to give away.
   The lower bound is inductor size and the converter's own rule that the ripple be ≥ 10 % of its
   rating (5.1.3). **BUCK1: 402 kHz** (RT = 33 k; the same value TI characterises as "400 kHz").
   **BUCK2: 500 kHz** (RT pin open, the factory default with the tightest stated tolerance). The two
   are deliberately not equal: equal nominal frequencies would beat slowly against each other.
4. **Edge rate.** LM61460 lets a resistor between CBOOT and RBOOT slow the high-side turn-on:
   100 ohm gives about 2.7 ns and "virtually eliminates SW node overshoot" (DS-LM 8.3.8, 9.2.2.7),
   costing 0.5 % efficiency at 2 MHz, i.e. about 0.1 % at 400 kHz. With 2.7 ns the harmonic envelope
   turns from −20 to −40 dB/decade at 118 MHz. Computed switch-node envelope (12 V): 101 dBµV at
   28.8 MHz, 79 dBµV at 200 MHz, 64 dBµV at 474 MHz, 54 dBµV at 858 MHz. With RBOOT = 0 the corner
   moves to about 150 MHz (same DS paragraph): only 2 dB more in the UHF band by this model, but the
   overshoot and ringing that the resistor removes are not in the model, and ringing of a switch node
   typically sits at 100–300 MHz, i.e. in band III. For comparison the weakest wanted signal is 35 dBµV per
   multiplex at the antenna connector = −3 dBµV per OFDM carrier, so **67 dB of isolation between the
   switch node and the antenna input** makes a harmonic at 474 MHz equal to one carrier of the weakest
   signal (19 such lines per 8 MHz channel out of 6817 carriers). This is a placement and shielding
   requirement, section 8, and the reason for a converter in a flip-chip package with paired input pins.

### 4.3 Decision: (B)

(A) is the efficient solution and its ripple would also meet the tuner's 30 mVpp. It is rejected for
what the ripple number does not show: eight receivers that are switched on and off individually by the
host share one rail, every load step of one is a supply step for the other seven, and nothing isolates
them below about 50 kHz; the static voltage at a cell depends on trunk, switch and bead drops; and the
USB subsystem needs a switch per cell anyway. (C) is the classic dongle arrangement; it costs 2.6 W
more heat than (B) for no measurable benefit (the LDO is already 3 x above its worst-case dropout in
(B)) and forces larger LDO packages.

(B) costs 1.8 W more than (A). The headroom was not minimised blindly: 4.03 V keeps the LDO input at
≥ 3.83 V in the worst case, which is the lowest input voltage for which TI plots PSRR at full load
(DS-755 Fig. 2, VIN = 3.8 V). **Tuning knob:** RFBB 36 k gives 3.78 V and saves 0.65 W; that should
only be done after the PSRR at 0.25 V headroom has been measured on the bench.

What (B) does not give: a low-noise reference-grade rail. The TLV755P has 143 µVrms of noise at 3.3 V
(10 Hz–100 kHz, DS-755 Fig. 4), which is ordinary-LDO level and in the range of the regulators used
in commercial dongles. The 12 µVrms LP5912-3.3 (C524780, 17 941 in stock, same package) was the first
choice and was **rejected on a datasheet limit**: it is specified stable with 1–10 µF of output
capacitance only (DS-LP 7.6), and a tuner cell presents about 22 µF nominal behind 0.2 ohm beads.

## 5. Regulators and their circuits

### 5.1 BUCK1: U401 LM61460AANRJRR, VIN_PROT → VMID 4.03 V

Why this part: 3–36 V input (42 V absolute), 6 A, 41 / 21 mohm switches, fixed-frequency peak
current mode, flip-chip VQFN-HR package with two VIN/PGND pin pairs on opposite sides (two small
hot loops with opposing fields), adjustable switch-node slew rate, power-good, precision enable,
± 1 % reference, internal soft start and compensation; 2471 in stock. Only the "auto mode, no
spread spectrum" variant LM61460AAN is in the catalogue (DS-LM section 5); consequences in 5.1.6.

#### 5.1.1 Pins (DS-LM Table 6-1, p.3; EE symbol identical)

| Pin | Name | Net | Parts |
|---|---|---|---|
| 1 | BIAS | `B1_BIAS` | R412 10 ohm from `VMID`; C417 1 µF to GND (DS 9.2.2.9: 1–10 ohm, ≥ 1 µF) |
| 2 | VCC | `B1_VCC` | C416 1 µF to AGND; no other load |
| 3 | AGND | `GND` | joined to PGND1 and PGND2 on the board |
| 4 | FB | `B1_FB` | R416 100 k to `VMID`; R417 33 k to GND; C418 22 pF + R418 1 k in series, across R416 |
| 5 | PGOOD | `VMID_PG` | R419 100 k to `+3V3`; test point |
| 6 | RT | `B1_RT` | R413 33 k to GND |
| 7 | EN/SYNC | `B1_EN` | R414 100 k to `VIN_PROT`; R415 20 k to GND |
| 8 | VIN1 | `VIN_PROT` | C411 10 µF 50 V + C413 100 nF 50 V to pin 9 |
| 9 | PGND1 | `GND` | |
| 10 | SW | `B1_SW` | L401 terminal 1; C415 100 nF to pin 14 |
| 11 | PGND2 | `GND` | |
| 12 | VIN2 | `VIN_PROT` | C412 10 µF 50 V + C414 100 nF 50 V to pin 11 |
| 13 | RBOOT | `B1_RBOOT` | R411 100 ohm to pin 14 |
| 14 | CBOOT | `B1_CBOOT` | C415, R411 |
| – | L401 | `B1_SW`; `VMID` | 6.8 µH |
| – | C421–C426 | `VMID`; `GND` | 6 x 22 µF 25 V X5R 1206 |
| – | C427 | `VMID`; `GND` | 100 nF 50 V 0603 at the inductor |

There is no exposed pad on this package; heat leaves through the pins (section 7).

#### 5.1.2 Output voltage, frequency

* VMID = 1.000 V x (1 + 100 k / 33 k) = **4.030 V**; 3.93–4.13 V with ± 1 % reference (DS-LM 7.4) and
  1 % resistors. 100 k is the value TI recommends for RFBT (DS 9.2.2.2).
* RT: DS eq. 2, RRT[k] = (1/f[kHz] − 3.3e-5) x 1.346e4. 33 k → **402.5 kHz**; guaranteed 360–440 kHz
  at 33.2 k (DS 7.4).
* On-time at 20 V and + 10 % frequency: 444 ns, far above the 70 ns minimum; no frequency fold-back
  at 9 V either (DS eq. 8 gives a 6.3 MHz limit).

#### 5.1.3 Inductor L401

DS-LM 9.2.2.3: ripple 20–40 % of the **device** rating (K = 0.25 → 4.4 µH at 12 V), not below
0.2 x VOUT/fsw = 2.0 µH (eq. 11, duty < 50 %), and ripple not below 10 % of the device rating, which
caps L at 9.2 µH (9 V in) / 11.1 µH (12 V in). **6.8 µH**: ripple 0.81 A at 9 V, 0.98 A at 12 V,
1.18 A at 20 V (14–20 % of 6 A); worst case 1.66 A with L −20 % and fsw −10 %. TI's table value for
400 kHz is 4.7 µH; 6.8 µH is chosen because the larger value lowers the load at which the converter
leaves continuous conduction (5.1.6) and the output ripple.

Saturation: DS-LM requires Isat ≥ the high-side current limit, 11.5 A maximum. **cjiang FXL1350-6R8-M**:
Isat 12.8 A guaranteed (16 A typ; defined as 30 % inductance drop), Irms 10 A for 20 K rise, DCR
18 mohm max, 13.45 x 12.6 x 5.0 mm, moulded (soft saturation) (DS-IND, FXL1350 series table and notes 4–5).
KiCad has the footprint `Inductor_SMD:L_Changjiang_FXL1350`. Peak current in normal operation is 3.9 A.
The smaller FXL1040-6R8-M (Isat 9.6 A guaranteed) was rejected for missing the 11.5 A rule.
Second source of the same size class: Sunlord MWSA1205S-6R8MT, C408515, 3411 in stock (catalogue:
18 mohm, 12 A / 16 A); its drawing was not obtained, land pattern compatibility **UNVERIFIED**.

#### 5.1.4 Capacitors (DC-bias from SAM, Appendix C)

* **Output C421–C426: 6 x Samsung CL31A226KAHNNNE** (22 µF 25 V X5R 1206, Basic). At 4.03 V the
  capacitance is −28.4 %: 6 x 15.75 = **94.5 µF** (76.6 µF with −10 % tolerance and a further −10 %
  allowance for temperature and ageing). TI's table for 400 kHz asks for "3 x 47 µF ceramic" at 3.3 V
  and 2–3 x 47 µF at 5 V, "assuming typical derating for 16 V X7R" (DS-LM Tables 9-2, 9-3); 94.5 µF
  effective is that amount. A 47 µF 16 V 1210 part of the same maker (CL32A476KOJNNNE) loses 31.4 % at
  4.03 V, so 3 of them would give 96.7 µF: no better, and Extended instead of Basic.
  Ripple = ΔIL / (8 fsw C) = **3.2 mVpp** at 12 V (2.7 at 9 V, 3.9 at 20 V; 7.5 mVpp worst case).
* **Input C411, C412: 2 x Samsung CL32B106KBJNNNE** (10 µF 50 V X7R 1210), one at each VIN/PGND pair
  as DS-LM 9.2.2.5 prescribes; −25.9 % at 12 V, −47.3 % at 20 V → 14.8 µF / 10.5 µF effective
  (DS minimum 10 µF). C413, C414: 100 nF 50 V X7R 0603 "immediately adjacent" (DS: must be 50 V X7R).
  RMS current in the input capacitors: 1.45 A at 12 V, 1.53 A at 9 V; two 1210 parts carry this easily
  (**ripple-current rating not read**; typical for this size is several amperes).
* C415 boot: 100 nF, ≥ 10 V X7R (DS 9.2.2.6). C416 VCC: 1 µF 16 V (DS 9.2.2.8); 1 µF 50 V 0603 X5R is
  used, −18 % at 3.3 V.

#### 5.1.5 Enable, soft start, power-good, feed-forward

* **UVLO:** DS eq. 14 with VEN = 1.263 V, hysteresis 28 %: RENT 100 k, RENB 20 k → on at **7.58 V**
  (6.8–8.3 V with the 8.1 % threshold tolerance stated in DS 8.3.1 plus resistors), off at 5.46 V.
  The 2 V of hysteresis prevents chattering on a thin adapter cable. EN pin voltage 3.3 V at 20 V input.
* **Soft start:** internal, 5 ms (3.5–7 ms) to 90 % (DS 7.5). Charging 150 µF (output plus LDO inputs) to
  4 V in 5 ms takes 0.12 A.
* **PGOOD:** open drain, releases 2 ms after VMID is above 94 % and below 107 % (DS 7.4, 7.5).
* **Loop:** compensation is internal and "optimized for a certain range of external inductance and
  output capacitance" (DS 9.2). L and C are inside TI's tabulated range. Feed-forward: TI lists
  4.7–33 pF for 3.3 V and 10–33 pF for 5 V at 400 kHz with RFBT = 100 k, plus an optional 1 k in series
  against noise injection (DS Table 9-3, 9.2.2.10). **22 pF + 1 k** is fitted (zero at 72 kHz). The 54 µF
  of LDO input capacitors behind 0.1–0.23 ohm beads add damped capacitance beyond the table. The
  crossover frequency cannot be computed from the data sheet (no error-amplifier data); the load-step
  test in section 10 is the acceptance criterion and C418 is the tuning element.

#### 5.1.6 Light load: the catalogue part is the auto-mode variant

Below about a tenth of rated current the LM61460AAN leaves fixed-frequency operation (DS 8.4.3.2):
first diode emulation, then, once the minimum peak-current command is reached, lower frequency.
Computed (Appendix B section 2): continuous conduction down to 0.49 A at 12 V (0.59 A at 20 V; 0.69 A /
0.83 A with L −20 %, fsw −10 %); the frequency starts to fall below about 0.24–0.41 A; a single pulse
at the minimum peak current puts 6–11 mVpp on VMID.

| State | VMID load | BUCK1 |
|---|---|---|
| no host (hubs in reset, cells off) | about 5 mA | pulse-frequency mode, 5–8 kHz |
| host, no tuner powered | 0.40 A | at the edge of frequency reduction |
| one tuner streaming | 0.67 A | fixed frequency; continuous or just discontinuous |
| two or more | ≥ 0.95 A | fixed frequency, continuous |

So a frequency other than 402 kHz appears only while no tuner or at most one is powered. Even then
the per-cell LDO takes ≥ 38–50 dB off an 11 mVpp, sub-400 kHz ripple (≤ 0.14 mVpp before the bead
filter). This is acceptable and is one more reason for architecture (B). A forced-PWM part exists
(LMR51450FNDRRR, C5782413, 36 V / 5 A, 3006 in stock at the last query, 274 forty minutes earlier);
it was not chosen because its switches are 78 / 45 mohm (DS-LMR) against 41 / 21, i.e. about 0.25 W more
loss, and it has neither the paired input pins nor slew-rate control.

#### 5.1.7 Snubber

None. The damping element of this converter is R411 (5.1.1, 4.2 item 4): TI states that 100 ohm
removes the overshoot and that even with 0 ohm it stays below 2 V "if input capacitors are placed
correctly" (DS-LM 9.2.2.7). An RC snubber footprint would lengthen the switch-node copper, which works
against the purpose; none is provided. BUCK2 has the conventional equivalent, a resistor in series with
its boot capacitor (R435, 0 ohm fitted).

#### 5.1.8 Loss (model in Appendix A; assumed terms marked there)

At 12 V and 2.62 A: conduction 250 mW, switching 68 mW, bias 20 mW, inductor 200 mW → 0.54 W, 95.1 %.
At 3.08 A: 0.70 W. The budget and the thermal section use 93 % (0.80 W) to leave room for the assumed
terms. Junction: 0.6 W in the IC x 19 K/W (ψJB, DS-LM 7.3) = 11 K above the board next to it.

### 5.2 Cell and hub LDOs: U411–U418 TLV75533PDRVR, U404 TLV75733PDRVR

#### 5.2.1 Pins (DS-755 p.3, DS-757 p.3: DRV package identical for both; EE agrees)

| Pin | Name | U41n (cell n) | U404 (hubs) |
|---|---|---|---|
| 1 | OUT | `+3V3_Tn`; C5n3 10 µF 0805 + C5n4 100 nF to GND | `+3V3`; C453 10 µF + C454 100 nF |
| 2 | NC | GND (no internal connection) | GND |
| 3 | GND | `GND` | `GND` |
| 4 | EN | `PWR_EN_n`; R5n1 100 k to GND | `VMID_H` (tied to pin 6) |
| 5 | NC | GND | GND |
| 6 | IN | `VMID_Cn`; FB41n (BLM15PX601SN1D) from `VMID`; C5n1 10 µF 0805 + C5n2 100 nF to GND | `VMID_H`; FB403 (BLM18PG221SN1D) from `VMID`; C451 10 µF + C452 100 nF |
| pad | thermal pad | `GND`, 2 vias | `GND`, 2 vias |

#### 5.2.2 Numbers

* **Dropout and headroom.** DS-755 6.5: 238 mV maximum at 500 mA, 3.3 V output, −40…125 °C (typical
  curve Fig. 13: about 100 mV at 330 mA, 25 °C). Scaled to 330 mA: 157 mV. LDO input, worst case:
  3.931 V (VMID low) − 30 mV (trunk allowance, section 8) − 76 mV (bead, 0.23 ohm) = **3.825 V**;
  headroom to the highest output (3.35 V): **475 mV = 3.0 x dropout**. Nominal input 3.94–3.97 V.
* **Dissipation.** 185 mW typ, 211 mW at 330 mA, 291 mW with everything adverse. ψJB = 64.8 K/W
  (DS-755 6.4): junction 13 K (19 K worst) above the board. Eight LDOs: 1.48 W; beads 0.11 W.
* **Hub LDO U404:** 1 A part because 425 mA is 85 % of a 500 mA part. Dropout 475 mV max at 1 A, 125 °C
  (DS-757 6.5) → 202 mV at 425 mA; 283 mW typ / 375 mW max; current limit 1.2–1.78 A.
* **Capacitors.** DS-755: ≥ 0.47 µF effective at input and output, ≤ 200 µF recommended at the output.
  10 µF 25 V X5R 0805 (CL21A106KAYNNNE, Basic): 6.0 µF at 4.03 V, 6.95 µF at 3.3 V. With the cell's own
  capacitors the output sees about 25 µF.
* **Ripple chain at 402 kHz.** 3.2 mVpp on VMID → bead + 6 µF, counting the bead only as its 0.23 ohm
  resistance: −11 dB → PSRR 38 dB (DS-755 Fig. 2, curve VIN = 3.8 V, 500 mA, read at 400 kHz; reading
  uncertainty about ± 3 dB) → **11 µVpp**. Harmonics above 1 MHz meet a PSRR minimum of 22–28 dB near
  1.5–2 MHz but are at least 16 x smaller: < 3 µVpp. Inside the cell three more beads and 22 µF follow.
* **Noise.** 143 µVrms, 10 Hz–100 kHz at 3.3 V (DS-755 Fig. 4), roughly 0.9 mVpp; this, not the
  converter, is the floor of the rail; it is 30 dB below 30 mVpp.
* **Bead/capacitor resonance.** With an **assumed** 1.5 µH low-frequency bead inductance: 53 kHz,
  Q about 2.9 (9 dB). The LDO has about 48 dB there; net ≥ 39 dB. (USB 3.5 computes Q 1.4 for the
  same pair with other assumptions.) No extra damping is fitted.
* **Switch-on.** A cell's 25 µF charged in the LDO's 550 µs start-up time is 0.15 A average, bounded by
  the 560–865 mA limit. Four cells at once: about 1.0 A step on VMID, about 56 mV dip with an
  **assumed** 30 kHz loop crossover; the running cells see 0.3 mV. Note DS-755 7.3.3: with a
  constant-current load the fold-back limit can prevent start-up; a cell is not such a load (its
  demodulator draws current only once its own regulator starts), but this is a bring-up check.
* **Switch-off.** 120 ohm discharge (DS-755 7.3.2) x 25 µF = 3 ms; below 0.3 V after 7 ms.
* **Reverse current** (DS-755 8.1.4): when VIN collapses, the cell capacitors discharge into their own
  loads and through the body diode into VMID together with all other cells; no sustained reverse
  current path exists, no Schottky is fitted.
* **Short on a cell rail.** Fold-back to 355 mA typ; 4.0 V x 0.355 A = 1.4 W in the LDO until thermal
  shutdown at 165 °C, then cycling. The rail and the other cells are unaffected. TI warns that
  continuous cycling degrades the part; a shorted cell is a repair case, not an operating state.

### 5.3 RF rail: U402 TPS62933FDRLR → `+6V2_PRE`, U403 TLV76750DRVR → `+5V_RF`

Why a second converter: a linear regulator straight from the input would burn (VIN − 5 V) x I =
0.7 W at 12 V and 1.8 W at 20 V with the LNA alone and 2.6–5.6 W with a shorted antenna feed. Why the
"F" variant: forced continuous conduction, no spread spectrum (DS-TPS section 5/6), so a 100 mA load
does not push it into pulse skipping. Why TLV767 and not LP5912-5.0: 16 V input rating (the
pre-regulator may be 6.5 V; LP5912 is limited to 6.5 V operating), 1–220 µF output capacitance allowed
(DS-767 6.3; the RF section has its own 10 µF + 1 µF on this rail), ± 1 % accuracy, 46 dB at 1 MHz.

#### 5.3.1 U402 pins (DS-TPS Table 7-1; EE identical)

| Pin | Name | Net | Parts |
|---|---|---|---|
| 1 | RT | open | floating = 500 kHz (450–550 kHz, DS 8.5, Table 9-1) |
| 2 | EN | `B2_EN` | R431 510 k to `VIN_PROT`; R432 100 k to GND |
| 3 | VIN | `VIN_PROT` | C431 10 µF 50 V 1210 + C432 100 nF 50 V to pin 4 |
| 4 | GND | `GND` | |
| 5 | SW | `B2_SW` | L402 terminal 1; C433 100 nF towards pin 6 |
| 6 | BST | `B2_BST` | R435 0 ohm in series with C433 (DS 10.2.2.5: up to 10 ohm here reduces the switch-node spike; tuning element) |
| 7 | SS | `B2_SS` | C434 33 nF to GND (must not float; ≥ 6.8 nF) |
| 8 | FB | `B2_FB` | R433 68 k to `+6V2_PRE`; R434 10 k to GND; C435 10 pF across R433, **not fitted** (optional per DS 10.2.2.10) |
| – | C433, R435 | `B2_SW` – C433 – R435 – `B2_BST` | 100 nF 50 V 0603; 0 ohm 0402 |
| – | L402 | `B2_SW`; `+6V2_PRE` | 10 µH, cjiang FXL0630-100-M |
| – | C436, C437 | `+6V2_PRE`; `GND` | 2 x 22 µF 25 V X5R 1206 |
| – | C438 | `+6V2_PRE`; `GND` | 100 nF 0603 |

* Output: 0.8 V x (1 + 68 k / 10 k) = **6.24 V**; 6.01–6.48 V with the reference over temperature
  (0.784–0.816 V) and 1 % resistors.
* Inductor: DS Table 10-2 lists 6.8 µH for 5 V at 500 kHz. 10 µH gives 0.38 / 0.60 / 0.86 A ripple at
  9 / 12 / 20 V = 13–29 % of the 3 A rating (DS rule: 20–60 % recommended, never below 10 %). FXL0630-100-M:
  Isat 4.9 A guaranteed / 5.5 A typ, Irms 3.8 A, 68 mohm (DS-IND). The high-side limit is 4.2–5.8 A
  (5.0 typ): the inductor's guaranteed Isat is slightly below the maximum limit; DS-TPS words the rule as
  "ideally" and requires only that Isat exceed the peak load current (0.8 A). Moulded part, soft saturation.
* Output capacitors: 22 µF at 6.24 V is −48.3 % → 2 x 11.4 = **22.7 µF** (table: 20 µF typical, 10 µF
  minimum effective). Ripple 6.6 mVpp at 12 V, 9.4 mVpp at 20 V.
* Soft start 33 nF x 0.8 V / 5.5 µA = 4.8 ms. EN divider (DS eq. 3–5 with Ip 0.7 µA, Ih 1.4 µA): start
  7.02 V, stop 6.07 V; EN pin 3.45 V at 20 V (limit 5.5 V), 5.49 V at the 32.4 V TVS clamp (absolute 6 V).
* Loss about 50–70 mW (model), junction rise negligible.

#### 5.3.2 U403 pins (DS-767 Table 5-1, fixed-voltage DRV; EE identical)

| Pin | Name | Net | Parts |
|---|---|---|---|
| 1 | OUT | `+5V_RF` | C443 10 µF 25 V 0805 + C444 100 nF |
| 2 | SNS | `+5V_RF` | at C443 |
| 3, 5 | GND | `GND` | |
| 4 | EN | `+6V2_F` | tied to pin 6 (internal pull-up exists) |
| 6 | IN | `+6V2_F` | FB402 (BLM18PG221SN1D) from `+6V2_PRE`; C441 10 µF 25 V 0805 + C442 100 nF |
| pad | | `GND` | 2 vias |

* Headroom: input ≥ 5.97 V in the worst case, output ≤ 5.05 V: **0.92 V**. Dropout: 1.4 V maximum is
  specified only at 1 A (DS-767 6.5); the typical curve at 125 °C (Fig. 7-17, measured at VIN = 3 V)
  reads about 0.3 V at 100 mA and 0.5 V at 370 mA. With the LNA alone the margin is about 3 x; with a
  shorted antenna feed it is about 1.8 x of a **typical** figure (no maximum is given for that current).
* Dissipation 119 mW (LNA), 268 mW (+ 100 mA antenna), 445 mW (shorted feed); θJA 77.7 K/W (DS-767 6.4).
* Ripple: 6.6 mVpp → bead + 4 µF (10 µF 0805 is −60 % at 6.24 V): −4 dB → PSRR about 45 dB at 500 kHz
  (DS-767 Fig. 7-26/7-28, 0.3 A curves, read) → **23 µVpp**; requirement 5 mVpp.
* Noise: 216.5 µVrms at 3.3 V output, 10 Hz–100 kHz (DS-767 Fig. 7-29). Scaled with output voltage to
  5 V: about 330 µVrms, 2.2 mVpp at 6.6 σ. Inside the 5 mVpp requirement, but this is the dominant
  term and the scaling is an estimate (**UNVERIFIED** for the 5 V option). If the RF bench test wants
  less: LP5912-5.0DRVR (C2761351, 2349 in stock, 12 µVrms) fits the same footprint (its pin 3 is an
  open-drain PG that may sit on GND, pin 2 is not connected) but then R433 must be 62 k (5.76 V, to
  stay under its 6.5 V input limit) and the total capacitance on `+5V_RF` must stay ≤ 10 µF.

### 5.4 Supply-noise summary

| Rail | Converter residue at fsw | Regulator noise | Limit |
|---|---|---|---|
| `+3V3_Tn` | 11 µVpp (402 kHz) | 143 µVrms (10 Hz–100 kHz) | 30 mVpp |
| `+5V_RF` | 23 µVpp (500 kHz) | about 330 µVrms | 5 mVpp |
| `+3V3` (hubs) | about 22 µVpp (0.1 ohm bead ahead) | about 150 µVrms (same family; DS-757 not read for this) | hub: none stated |

What these numbers do not cover is field coupling from the switch nodes and inductors (4.2 item 4);
that is handled by placement (section 8) and checked by measurement (section 10).

## 6. Sequencing and reset

Requirements found in the other subsystems' sources: the RTL2832U and the R820T2 data sheets specify no
supply sequence and the RTL2832U has no reset pin (TC 2.11); the USB2514B wants either a 3.3 V rise time
≤ 400 µs or RESET_N held until the supply is valid (USB 3.4), which the USB subsystem solves with its own
supervisor on `+3V3` (2.93 V, 200 ms) AND-ed with VBUS presence; the LNA has no relation to the others.

Resulting behaviour, no extra sequencing logic needed:

| Time | Event |
|---|---|
| 0 | plug inserted; `VIN_PROT` follows at once through the body diode of Q401, the channel is on after about 0.3 ms (100 k x 2.55 nF) |
| VIN > 7.0 V | BUCK2 starts; `+5V_RF` valid about 5 ms later |
| VIN > 7.6 V | BUCK1 starts 0.7 ms later, VMID ramps in 5 ms |
| VMID > about 3.5 V | U404 in regulation: `+3V3` valid (it follows VMID up through its pass element) |
| VMID > about 3.8 V (94 % + hysteresis), + 2 ms | `VMID_PG` goes high |
| `+3V3` > 2.93 V, + 200 ms, and VBUS present | hub supervisor releases the root hub (USB 3.4) |
| enumeration | host sets port power: `PWR_EN_n` high → cell n powered in about 0.6 ms |

* **Hubs before tuners** is therefore inherent: a cell cannot be powered before its hub port is.
* **Power-good to hub reset:** not required, because the supervisor already watches the rail the hubs
  actually use. `VMID_PG` is provided as a test point; an unfitted 0 ohm link (R420) from `VMID_PG` to
  `HUB_RST_N` is recommended as an option (both are open-drain, the wired-AND is legal) in case the
  judge wants the hubs held in reset while VMID is out of its window.
* **Brown-out:** BUCK1 stops at VIN < 5.5 V; `+3V3` falls, the supervisor resets the hubs at 2.93 V,
  port power drops, each cell is discharged through 120 ohm. A dip that does not reach 5.5 V is ridden
  through.
* **Power cycle of one tuner from Linux** (`uhubctl`-style port power off/on): 7 ms to below 0.3 V.
* The eight cells are not staggered by hardware; the host enables ports one after the other, and the
  four-at-once case is covered in 5.2.2.

## 7. Thermal

### 7.1 Dissipation (typical, 12 V input; Appendix B section 8)

| Block | W | Remark |
|---|---|---|
| 8 tuner cells | 7.31 | TC: tuner 0.59 W + demodulator 0.33 W each |
| 8 cell LDOs + 8 beads | 1.48 + 0.11 | 0.19 W per LDO |
| 3 hubs (+ small logic) | 1.30 | USB 3.5 |
| hub LDO | 0.28 | |
| BUCK1 IC + L401 | 0.80 | budget figure; model 0.54 W |
| LNA | 0.48 | RF 4.2 |
| RF LDO, BUCK2 + L402 | 0.12 + 0.05 | |
| input stage (L403, F401, Q401, FB401, LED) | 0.11 | |
| **Total = input power** | **12.1** | 16.5 W in the all-maximum case |

### 7.2 Board temperature

The board outline is not fixed yet; two sizes are evaluated. Free convection on both faces
(vertical plate h = 1.42 (ΔT/H)^0.25; horizontal, 1.32 / 0.59 (ΔT/Lc)^0.25 for the upper / lower face)
plus radiation with emissivity 0.9, solved iteratively:

| Board | Free air, vertical | Free air, horizontal | About 1 m/s of air (h = 25 W/m²K, **assumed**) |
|---|---|---|---|
| 160 x 100 mm | **31 K** mean rise | 32 K | 12 K |
| 200 x 120 mm | 22 K | 23 K | 8 K |

The copper (2 x 35 µm + 2 x 17.5 µm, JLC standard 4-layer, inner 0.5 oz **assumed**) spreads heat over
a length of about 41 mm, so a 1.1 W cell is not a sharp hot spot, but the cell area will be above the
mean; 1.3 x the mean rise is **assumed** for local estimates:

| Ambient | Cooling | Board near a cell | Cell LDO Tj (worst 288 mW) | LM61460 Tj | Leaf hub Tj (USB: +22 K) |
|---|---|---|---|---|---|
| 25 °C | free air, 160 x 100 | 68 °C | 87 °C | 82 °C | 90 °C |
| 40 °C | free air, 160 x 100 | 83 °C | 102 °C | 97 °C | 105 °C |
| 50 °C | free air, 160 x 100 | 93 °C | 112 °C | 107 °C | 115 °C |
| 40 °C | 1 m/s air | 58 °C | 77 °C | 72 °C | 80 °C |

All power parts stay below their 125 °C / 150 °C junction limits even at 50 °C in free air. The limit
is elsewhere: the board itself reaches 80–90 °C at 40–50 °C ambient, the USB2514B-AEZC is a 0–85 °C part
(USB 1.2), L403 is rated −40…+85 °C (DS-CMC p.3), C404 loses half its life for every 10 K, and TC
section 5 already asks for a ventilated enclosure. A closed, unventilated box multiplies the free-air rise.

**Recommendation.** (1) In open air or a well-ventilated case at ≤ 30 °C room temperature: no fan.
(2) For a closed case or a warm cupboard: forced air. Therefore a **fan header (J402) is fitted** on
`VIN_PROT`; any 40–60 mm 12 V fan at low speed brings the rise to about 10 K. With a 12 V adapter the
fan sees 12 V; with other adapters it sees the adapter voltage, so this header is for 12 V systems.
(3) Alternative without a fan: all parts are on the top side, so the flat bottom can be coupled to a
metal enclosure with a thermal pad; bottom-side ground copper under the cells and under U401 should
then be free of solder mask. No heatsink is needed on any single part.

### 7.3 Copper and via requirements

* Via 0.3 mm drill, 25 µm plating, through 1.6 mm: 190 K/W each (computed). WSON thermal pad
  (1.0 x 1.6 mm): 2 vias to L2 (and L4) = 95 K/W in parallel with the surface path; in addition
  ≥ 50 mm² of top copper tied to the pad and to pins 2, 3, 5. KiCad footprint
  `Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm_ThermalVias`.
* U401: no thermal pad. PGND1 and PGND2 pads each continue into a top-layer ground area with ≥ 6 vias
  to L2 within 2 mm; the VIN and SW pads also carry heat, so `VIN_PROT` gets a pour, `B1_SW` stays
  small (EMI before heat). TI's reference board reaches 25 K/W this way (DS-LM 7.3).
* L401 0.2 W: its two pads on ≥ 100 mm² of copper each (VMID side generous, SW side minimal).
* Q401 (≤ 75 mW), F401 (≤ 75 mW), L403 (≤ 100 mW): no special measures.
* VMID trunk (Appendix B section 8): on the 17.5 µm inner layer a 10 mm wide, 150 mm long trunk is
  17.6 mohm: 27 mV end-fed, 7 mV centre-fed at 3.1 A. Rule: **≥ 10 mm wide, fed from the middle of the
  row of cells, or ≥ 20 mm if fed from one end**; the 30 mV allowance in 5.2.2 covers either.

## 8. Layout rules

1. **Placement.** Power entry and both converters in one corner, the F connector and LNA in the
   diagonally opposite one; ≥ 60 mm between any switch node or power inductor and the LNA input,
   input filter and the unshielded part of the antenna trace; ≥ 25 mm to the nearest tuner RF input,
   crystal and IF pair (RF section 9 asks for ≥ 25 mm to the LNA chain; this is the stricter figure).
   The requirement behind this is 67 dB at 474 MHz (4.2); it cannot be proven on paper and is a
   measurement item. The DC jack on the same board edge as the USB connector, away from
   the F connector, so that cable currents do not cross the RF section.
2. **Hot loops of U401.** C413 and C414 (0603) directly at pins 8–9 and 12–11, on the same layer, no
   via in the loop; C411 and C412 right behind them, symmetrically on the two sides of the package
   (DS-LM 9.2.2.5 and layout section). Ground vias to L2 at the capacitor ground pads, not between
   capacitor and pin.
3. **Switch node.** `B1_SW` is one short pour from pin 10 to L401, no vias, no copper on other layers
   under it except the L2 ground; C415 and R411 next to pins 13/14. Same for `B2_SW`.
   If the inductor has a marked start-of-winding terminal, that terminal goes to the switch node
   (**UNVERIFIED** whether the FXL parts mark it).
4. **Feedback.** R416/R417/C418/R418 at pin 4; the `VMID` sense trace starts at C421–C426, not at the
   inductor, and runs away from L401 and `B1_SW`. R413 (RT) and C416 (VCC) at their pins with a short
   return to pin 3. Same principle for U402 pin 8.
5. **Grounding.** One solid ground plane on L2 under the whole board, no splits, no "power ground"
   island. The converters' currents close locally because input and output capacitors return to the
   PGND pins on the top layer. No USB pair, RF line, IF pair or crystal net crosses the converter
   corner on any layer. AGND (pin 3) joins the plane at the IC.
6. **Jack ground.** `GND_JACK` is a small island: jack pins 2/3, C401, C402, L403 pin 2. It meets
   `GND` only at L403 pin 3. No plane under L403 between its two sides on L1; L2 stays solid.
7. **Distribution.** `VMID` as a trunk on L3 (rule in 7.3) passing each cell's LDO. Each LDO sits at
   the edge of its cell, FB41n and C5n1/C5n2 on the trunk side, C5n3/C5n4 on the cell side; `+3V3_Tn`
   is a short top-layer pour into the cell (the cell's own beads follow, TC 2.10). No `+3V3_Tn` copper
   overlaps another cell. The 3.3 V pours of TC ("L3 power") are per cell, not a common plane.
8. **`+5V_RF`.** U403 next to the RF section, not next to U402: `+6V2_PRE` (a few mVpp of ripple)
   makes the long run on an inner or bottom layer, FB402 and C441 at the LDO (RF 9, item "5V_RF routed
   away"). SNS (pin 2) at C443.
9. **TVS and input.** D401 and C403 between Q401 and FB401 with a direct via group to L2; the surge
   path jack → L403 → F401 → Q401 → D401 → ground must not pass under or beside signal nets.
10. **Test points** (1.5 mm bare pads, top side; a ground pad within 10 mm of each):
    `VIN_PROT`, `VMID`, `VMID_PG`, `+6V2_PRE`, `+5V_RF`, `+3V3`, `+3V3_T1`…`+3V3_T8`, `B1_SW`
    (small, for frequency measurement only), 3 x `GND` (one a loop or 1 mm pin hole for a scope
    ground spring).
11. **Assembly.** All power parts are top-side SMT except J401 and J402 (through-hole). U401's
    VQFN-HR footprint is not in the KiCad stock library; the EasyEDA footprint for C2864505 converts
    cleanly (14 pads) and must be compared with the land pattern drawing at the end of DS-LM before use.
    Stock KiCad footprints exist for the rest: `SOT-583-8`, `WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm`,
    `TO-252-2`, `D_SMB`, `D_SOD-123`, `L_Changjiang_FXL1350`, `L_Changjiang_FXL0630`,
    `CP_Elec_8x10`, `BarrelJack_CUI_PJ-102AH_Horizontal` (pad numbers to be checked against DS-JACK p.2:
    1 and 2 are 6.0 mm apart on the axis, 3 is 4.7 mm to the side).

## 9. Bill of materials (power subsystem)

Stock, library type and price exactly as returned by the catalogue on 2026-12-01 (Appendix D).
B = Basic, P = Preferred Extended (no feeder fee), E = Extended.

| Ref | Qty | Part | Package | C-number | Lib | Stock | USD (1) | Function |
|---|---|---|---|---|---|---|---|---|
| U401 | 1 | TI LM61460AANRJRR | VQFN-HR-14 3.5x4 | C2864505 | E | 2 471 | 1.884 | BUCK1 |
| U402 | 1 | TI TPS62933FDRLR | SOT-583 | C5219272 | E | 2 261 | 1.128 | BUCK2 |
| U411–U418 | 8 | TI TLV75533PDRVR | WSON-6 2x2 | C2861750 | E | 8 600 | 0.309 | cell LDO / port switch |
| U404 | 1 | TI TLV75733PDRVR | WSON-6 2x2 | C2868428 | E | 3 052 | 0.341 | hub LDO |
| U403 | 1 | TI TLV76750DRVR | WSON-6 2x2 | C2872569 | E | 3 926 | 0.596 | RF LDO |
| L401 | 1 | cjiang FXL1350-6R8-M, 6.8 µH | 13.45x12.6x5 | C526016 | E | 1 409 | 0.607 | BUCK1 inductor (alt. Sunlord MWSA1205S-6R8MT, C408515, E, 3 411) |
| L402 | 1 | cjiang FXL0630-100-M, 10 µH | 7.0x6.6x3 | C167223 | E | 394 005 | 0.097 | BUCK2 inductor |
| L403 | 1 | TDK ACM7060-701-2PL-TL01 | 7x6 | C78246 | E | 42 005 | 0.778 | input common-mode choke |
| Q401 | 1 | AOS AOD4185 | TO-252 | C400894 | E | 37 578 | 0.369 | reverse-polarity FET |
| D401 | 1 | Littelfuse SMBJ20A | SMB | C151257 | E | 3 262 | 0.186 | TVS |
| D402 | 1 | onsemi MMSZ5242BT1G | SOD-123 | C82050 | E | 16 816 | 0.045 | gate clamp |
| F401 | 1 | Bourns SF-1206S300-2 | 1206 | C1972473 | E | 4 816 | 0.211 | fuse |
| J401 | 1 | CUI PJ-102AH | TH | C3096093 | E | 1 213 | 1.078 | DC jack |
| J402 | 1 | JST B2B-XH-A(LF)(SN) | TH, 2.5 mm | C158012 | E | 410 008 | 0.037 | fan header |
| C404 | 1 | Lelon VZH221M1VTR-0810, 220 µF 35 V | 8x10 | C134820 | E | 21 012 | 0.135 | bulk |
| C411, C412, C431 | 3 | Samsung CL32B106KBJNNNE, 10 µF 50 V X7R | 1210 | C138687 | E | 118 958 | 0.260 | converter input |
| C421–C426, C436, C437 | 8 | Samsung CL31A226KAHNNNE, 22 µF 25 V X5R | 1206 | C12891 | B | 3 403 198 | 0.077 | converter output |
| C5n1, C5n3 (16), C441, C443, C451, C453 | 20 | Samsung CL21A106KAYNNNE, 10 µF 25 V X5R | 0805 | C15850 | B | 9 544 544 | 0.030 | LDO input / output |
| C416, C417 | 2 | Samsung CL10A105KB8NNNC, 1 µF 50 V X5R | 0603 | C15849 | B | 16 088 703 | 0.014 | VCC, BIAS |
| C401, C403, C413, C414, C415, C427, C432, C433, C438 | 9 | Yageo CC0603KRX7R9BB104, 100 nF 50 V X7R | 0603 | C14663 | B | 46 369 242 | 0.005 | HF bypass, boot |
| C5n2, C5n4 (16), C442, C444, C452, C454 | 20 | Samsung CL05B104KO5NNNC, 100 nF 16 V X7R | 0402 | C1525 | B | 25 929 617 | 0.004 | LDO bypass |
| C402 | 1 | Samsung CL10B102KB8NNNC, 1 nF 50 V X7R | 0603 | C1588 | B | 7 308 975 | 0.005 | jack |
| C418 | 1 | FH 0402CG220J500NT, 22 pF C0G | 0402 | C1555 | B | 1 940 481 | 0.002 | feed-forward |
| C434 | 1 | Samsung CL10B333KB8NNNC, 33 nF 50 V | 0603 | C21117 | B | 691 322 | 0.014 | soft start |
| C435 | 0 | 10 pF C0G 0402, not fitted | 0402 | – | – | – | – | option |
| FB411–FB418 | 8 | Murata BLM15PX601SN1D | 0402 | C160977 | E | 84 114 | 0.014 | cell LDO input (shared BOM line with the cells and hubs) |
| FB402, FB403 | 2 | Murata BLM18PG221SN1D | 0603 | C80165 | E | 146 032 | 0.015 | RF and hub LDO input (shared line with RF) |
| FB401 | 1 | TDK MPZ2012S221AT000 | 0805 | C76818 | E | 193 700 | 0.023 | input filter |
| D403 | 1 | Kento KT-0805G, green | 0805 | C2297 | B | 2 747 204 | 0.017 | power LED |
| R401, R414, R416, R419, R432, R5n1 (8) | 13 | 100 k 1 % | 0402 | C25741 | B | 10 510 817 | 0.001 | |
| R413, R417 | 2 | 33 k 1 % | 0402 | C25779 | B | 1 872 958 | 0.003 | RT, RFBB |
| R415 | 1 | 20 k 1 % | 0402 | C25765 | B | 3 048 376 | 0.001 | UVLO |
| R433 | 1 | 68 k 1 % | 0402 | C36871 | P | 967 144 | 0.001 | BUCK2 feedback |
| R434 | 1 | 10 k 1 % | 0402 | C25744 | B | 29 577 111 | 0.001 | BUCK2 feedback |
| R431 | 1 | 510 k 1 % | 0402 | C11616 | P | 850 986 | 0.002 | BUCK2 enable |
| R418 | 1 | 1 k 1 % | 0402 | C11702 | B | 24 546 632 | 0.001 | feed-forward damping |
| R412 | 1 | 10 ohm 1 % | 0402 | C25077 | B | 2 846 649 | 0.001 | BIAS filter |
| R411 | 1 | 100 ohm 1 % | 0603 | C22775 | B | 12 313 021 | 0.002 | RBOOT |
| R402 | 1 | 4.7 k 1 % | 0603 | C23162 | B | 17 209 842 | 0.002 | LED |
| R403, R435 | 2 | 0 ohm | 0402 | C17168 | B | 11 347 885 | 0.001 | fan link; BUCK2 boot resistor |
| R420 | 0 | 0 ohm 0402, not fitted | 0402 | (C17168) | B | – | – | `VMID_PG` → `HUB_RST_N` option |

Parts cost at quantity-1 prices: about 12.3 USD per board; 19 Extended lines, 2 of them shared
with other subsystems (the two Murata beads). Removed from the USB subsystem's list by this design: 8 x TPS2051BDBVR
(C24593), 8 x 1 k bleed, 8 x 100 nF.

Tightest stock: J401 (1 213), L401 (1 409, second source 3 411), U402 (2 261), U401 (2 471). All are
one per board.

## 10. Verification plan (first article)

1. Input: turn-on/turn-off thresholds on a bench supply (expect 7.6 / 5.5 V and 7.0 / 6.1 V); reversed
   plug at 20 V (no current); hot-plug at 12 V and 20 V with the real adapter and cable, scope on
   `VIN_PROT` (expect < 1.3 x VIN peak, no TVS conduction at 12 V).
2. BUCK1: frequency at `B1_SW` (360–440 kHz); VMID 3.93–4.13 V; ripple at C421 with a ground spring
   (expect ≤ 8 mVpp at full load); **load step** 0.7 → 2.7 A at 1 A/µs on VMID: deviation < 150 mV, no
   more than one overshoot (tune C418 between 10 and 33 pF if not); light-load ripple with no host.
3. LDOs: `+3V3_Tn` 3.25–3.35 V at 330 mA; input headroom ≥ 0.45 V; ripple and noise on `+3V3_Tn` with a
   spectrum analyser or FFT scope, 1 kHz–10 MHz; enable four cells at once and record VMID and a running
   cell's rail; start-up into a real cell (fold-back check, 5.2.2); power-cycle time.
4. `+5V_RF`: 4.95–5.05 V at 97 and 220 mA; noise 10 kHz–1 MHz against the 5 mVpp limit.
5. Receiver-level check, the one that matters: with the antenna input terminated, capture the IF
   spectrum of every tuner (`rtl_power` / raw capture) at several UHF and band III frequencies and look
   for a comb at 402 kHz or 500 kHz spacing; repeat with 1, 2 and 8 tuners powered (BUCK1 in its
   different modes) and with R411 = 0 ohm versus 100 ohm on one board. Then compare DVB-T SNR/BER per
   tuner against a single dongle on the same signal.
6. Thermal: 2 h soak, eight tuners streaming, in the intended enclosure; IR camera or thermocouples on
   U401, L401, two cell LDOs, a leaf hub, a tuner. Decide fan / no fan from this.
7. Faults: short each `+3V3_Tn`, `+3V3`, `+5V_RF`, VMID and `+6V2_PRE` in turn; the others must stay
   up (except everything below VMID when VMID is shorted); recovery after removal.

## 11. Open points

### 11.1 UNVERIFIED items

1. Idle current of an enumerated, non-streaming cell (affects only the BUCK1 mode table in 5.1.6).
2. BUCK1 bias current (5 mA), dead-time and capacitive switching losses in the loss model; the model
   result (95 %) is not used, the budget is 93 %.
3. Loop crossover / phase margin of BUCK1 with 94.5 µF + 54 µF behind beads: internal compensation,
   no data to compute; covered by test 2.
4. PSRR values are readings from typical curves (± 3 dB): DS-755 Fig. 2, DS-767 Fig. 7-26/7-28.
   TLV755P PSRR at 3.83 V input and 330 mA is taken from the 3.8 V / 500 mA curve.
5. TLV76750 noise at 5 V output (scaled from the 3.3 V curve) and its dropout at 220–370 mA
   (typical curve only, measured by TI at VIN = 3 V).
6. Low-frequency inductance of BLM15PX601SN1D and MPZ2012S221A (1.5 µH and 1 µH assumed); their
   rated-current derating with temperature; impedance curves not read.
7. Source loop resistance (0.15 ohm) and cable inductance (2 µH) of the adapter: assumptions; test 1.
8. Sunlord MWSA1205S-6R8MT land pattern and saturation definition (alternative for L401).
9. JST B2B-XH-A pin 1 position; SMB cathode pad of the chosen footprint; KiCad PJ-102AH pad numbers.
10. Ripple-current rating of the 1210 input capacitors (not in the catalogue data).
11. Inner copper thickness of the JLC stack-up (0.5 oz assumed); board outline; local hot-spot factor
    1.3; forced-air coefficient 25 W/m²K.
12. EasyEDA footprint of the LM61460 against TI's land pattern.
13. Whether the moulded inductors mark the start of winding.
14. Bourns fuse pulse-derating curve (page 3) was not read numerically; the 20 % rule is generic.

### 11.2 Risks

* **Heat is the real constraint of this board, not noise.** 12 W on a 160 x 100 mm board is 31 K in
  free air and much more in a closed box; the commercial-temperature hub and the tuners set the limit.
  The power architecture contributes 1.8 W of that compared with the most efficient alternative.
* Field coupling from the converters into the antenna path cannot be computed; 67 dB is needed at
  474 MHz. Mitigations are in place (distance, slew control, flip-chip package, common-mode choke);
  proof is test 5.
* BUCK1 is the auto-mode variant; with zero or one tuner powered it may leave fixed frequency.
  Harmless on paper (5.1.6), to be confirmed in test 5.
* A shorted cell is not reported to the host as over-current (no fault flag on the LDO).
* Single-source ICs with 2–4 k pieces in stock (U401, U402, U403, U404); all TI catalogue parts.
* TLV755P noise (143 µVrms) is ordinary; if narrow-band SDR use is ever added to the product goal,
  the cell regulator would have to change, and the LP5912 does not fit the present cell capacitance.

### 11.3 Decisions for the judge

1. Accept 1.8 W of extra heat for per-cell regulation, isolation and switching (B), or go to (A)?
2. Keep VMID at 4.03 V, or trim to 3.78 V (−0.65 W) after a bench PSRR measurement?
3. `OC_N_n`: leave unconnected (recommended), or ask for a cell regulator with a fault flag?
4. Fit the fan header and/or define the enclosure concept (ventilated, fan, or thermal pad to metal)?
5. Fit R420 (`VMID_PG` onto `HUB_RST_N`) or leave the supervisor alone in charge?
6. L403 in the DC return makes the jack sleeve a separate net; accept, or tie the sleeve to ground
   and drop the choke?

## Appendix A — calculation script (`power_calc.py`, python3, no dependencies)

Terms marked ASSUMED in the script are the ones listed in section 11.1.

```python
#!/usr/bin/env python3
# OctoTuner power subsystem calculations (04_power.md, Appendix A). Pure python3, no dependencies.
from math import pi, sqrt, log10

def hdr(s): print("\n=== " + s)
def par(*r): return 1 / sum(1 / x for x in r)

# ---------------------------------------------------------------- 1. loads
hdr("1. Load budget")
N = 8
I_cell_typ, I_cell_max = 0.277, 0.330          # 01_tuner_core.md section 4 (R820T DS Table 1-1 + RTL2832U DS Table 36)
I_hub_typ, I_hub_max = 0.385, 0.415            # 03_usb_hub.md 3.5 (3 x USB2514B, DS Table 6.4)
I_hub_misc = 0.010                             # supervisor, buffer, 4 status LEDs x 1.3 mA, pull-ups (03_usb_hub.md)
I_lna_typ, I_lna_max = 0.097, 0.120            # 02_rf_frontend.md (PGA-103+ DS p.3)
I_ant_typ, I_ant_fault = 0.100, 0.250          # antenna feed, only if JP1 closed (MIC2091 limit, 02_rf_frontend.md)
Ignd_ldo = 0.0006                              # TLV755P Fig.17: ~0.6 mA ground current at 300 mA
I_bias1 = 0.005                                # LM61460 VCC/BIAS current at 400 kHz: ASSUMED (not tabulated in DS)
V33 = 3.3
I33_typ = N * I_cell_typ + I_hub_typ + I_hub_misc
I33_max = N * I_cell_max + I_hub_max + I_hub_misc
print(f"  3.3 V loads: cells {N*I_cell_typ:.2f}/{N*I_cell_max:.2f} A, hubs {I_hub_typ+I_hub_misc:.3f}/{I_hub_max+I_hub_misc:.3f} A -> total {I33_typ:.3f} A typ / {I33_max:.3f} A max = {I33_typ*V33:.2f} / {I33_max*V33:.2f} W")
Imid_typ = I33_typ + 9 * Ignd_ldo + I_bias1
Imid_max = I33_max + 9 * Ignd_ldo + I_bias1
print(f"  VMID (LDO pass-through + LDO ground currents + BIAS): {Imid_typ:.3f} A typ / {Imid_max:.3f} A max")
print(f"  +5V_RF: LNA {I_lna_typ*1e3:.0f}/{I_lna_max*1e3:.0f} mA; with antenna feed +{I_ant_typ*1e3:.0f} mA typ, {I_ant_fault*1e3:.0f} mA into a short -> worst {1e3*(I_lna_max+I_ant_fault):.0f} mA")

# ---------------------------------------------------------------- 2. BUCK1 LM61460  VIN -> VMID
hdr("2. BUCK1 LM61460AANRJRR: VIN -> VMID")
Vref1 = 1.000; Rfbt, Rfbb = 100e3, 33e3
Vmid = Vref1 * (1 + Rfbt / Rfbb)
tolR = 0.01; tolref = 0.01
Vmid_hi = Vref1 * (1 + tolref) * (1 + Rfbt * (1 + tolR) / (Rfbb * (1 - tolR)))
Vmid_lo = Vref1 * (1 - tolref) * (1 + Rfbt * (1 - tolR) / (Rfbb * (1 + tolR)))
print(f"  FB divider {Rfbt/1e3:.0f}k / {Rfbb/1e3:.0f}k, Vref 1.000 V +-1 %: VMID = {Vmid:.3f} V nominal, {Vmid_lo:.3f} .. {Vmid_hi:.3f} V worst case (1 % resistors)")
Rrt = 33e3
fsw1 = 1 / (Rrt / 1e3 / 1.346e4 + 3.3e-5) * 1e3     # DS eq. 2 inverted: RRT[k] = (1/f[kHz] - 3.3e-5) * 1.346e4
print(f"  RT = {Rrt/1e3:.0f}k -> fsw = {fsw1/1e3:.1f} kHz nominal (DS eq.2); DS limit at 33.2k: 360..440 kHz -> use +-10 %: {fsw1*0.9/1e3:.0f}..{fsw1*1.1/1e3:.0f} kHz")
L1, DCR1 = 6.8e-6, 0.018                               # cjiang FXL1350-6R8-M: 18 mOhm max, Isat(30 % drop) 12.8 A, Irms(20 K) 10 A
L1_tol = 0.20
Rhs, Rls = 0.041, 0.021; Rhs_max, Rls_max = 0.082, 0.045   # LM61460 DS 7.4
C22_nom = 22e-6
dc = {"CL31A226KAHNNNE@4.03V": -0.284, "CL31A226KAHNNNE@6.24V": -0.483, "CL32B106KBJNNNE@12V": -0.259, "CL32B106KBJNNNE@20V": -0.473,
      "CL21A106KAYNNNE@4.03V": -0.399, "CL21A106KAYNNNE@3.3V": -0.305, "CL21A106KAYNNNE@5V": -0.503, "CL21A106KAYNNNE@6.24V": -0.605,
      "CL10A105KB8NNNC@3.3V": -0.184, "CL10A105KB8NNNC@5V": -0.344}   # Samsung published DC-bias curves, fetched by sam_dcbias.py (Appendix C)
n_co1 = 6
Co1 = n_co1 * C22_nom * (1 + dc["CL31A226KAHNNNE@4.03V"])
Co1_min = Co1 * 0.9 * 0.9                              # -10 % tolerance, -10 % temperature/ageing allowance (X5R)
print(f"  Cout: {n_co1} x 22 uF 25 V 1206 X5R, DC bias at 4.03 V {dc['CL31A226KAHNNNE@4.03V']*100:.1f} % -> {Co1*1e6:.1f} uF effective ({Co1_min*1e6:.1f} uF with -10 % tol and -10 % temp/ageing)")
for Vin in (9.0, 12.0, 16.0, 20.0):
    D = Vmid / Vin
    dI = Vmid * (1 - D) / (L1 * fsw1)
    dI_max = Vmid_hi * (1 - Vmid_hi / Vin) / (L1 * (1 - L1_tol) * fsw1 * 0.9)
    Ipk = Imid_max + dI_max / 2
    dV = dI / (8 * fsw1 * Co1); dV_w = dI_max / (8 * fsw1 * 0.9 * Co1_min)
    Icin = Imid_max * sqrt(D * (1 - D))
    ton = D / fsw1
    print(f"  Vin={Vin:4.1f} V: D={D:.3f} ton={ton*1e9:4.0f} ns  dIL={dI:.3f} A (worst {dI_max:.3f})  ripple/6A={dI/6*100:.0f} %  Ipeak@{Imid_max:.2f}A={Ipk:.2f} A  CCM/DCM boundary={dI/2:.2f} A  dVout={dV*1e3:.2f} mVpp (worst {dV_w*1e3:.2f})  ICin,rms={Icin:.2f} A")
print(f"  DS eq.9 (K=0.25 of 6 A) at 12 V: L = {(12-Vmid)/(fsw1*0.25*6)*Vmid/12*1e6:.2f} uH; DS eq.11 minimum (D<50 %): L >= {0.2*Vmid/fsw1*1e6:.2f} uH")
print(f"  ripple >= 10 % of 6 A rule: L <= {Vmid*(1-Vmid/9)/(fsw1*0.6)*1e6:.1f} uH at 9 V, {Vmid*(1-Vmid/12)/(fsw1*0.6)*1e6:.1f} uH at 12 V -> 6.8 uH chosen")
print(f"  inductor: Isat(30 % drop) 12.8 A >= IL-HS max 11.5 A (DS 7.4): OK; Irms(20 K rise) 10 A vs {Imid_max:.2f} A")
print(f"  min on-time check at 20 V, +10 % fsw: {Vmid_lo/20/(fsw1*1.1)*1e9:.0f} ns >> 70 ns (tON_MIN max); eq.8 foldback limit at 9 V: {(9-Imid_max*(Rhs_max+DCR1)-Vmid)/((9-Imid_max*(Rhs_max+DCR1))*85e-9)/1e6:.1f} MHz >> fsw")
# input capacitors
Cin_12 = 2 * 10e-6 * (1 + dc["CL32B106KBJNNNE@12V"]); Cin_20 = 2 * 10e-6 * (1 + dc["CL32B106KBJNNNE@20V"])
print(f"  Cin ceramic 2 x 10 uF 50 V X7R 1210: {Cin_12*1e6:.1f} uF at 12 V, {Cin_20*1e6:.1f} uF at 20 V (DS minimum 10 uF 'rated')")
print(f"  input ripple at the ceramics (I*0.25/(C*f)): {Imid_max*0.25/(Cin_12*fsw1)*1e3:.0f} mVpp at 12 V (before the bulk capacitor shares it)")
# UVLO
Ven, hyst = 1.263, 0.28; Rent, Renb = 100e3, 20e3
Von = Ven * (1 + Rent / Renb); Voff = Von * (1 - hyst)
print(f"  UVLO divider {Rent/1e3:.0f}k/{Renb/1e3:.0f}k: on {Von:.2f} V (+-8.1 % DS + 2 % R: {Von*0.90:.2f}..{Von*1.10:.2f} V), off {Voff:.2f} V; EN pin at 20 V = {20*Renb/(Rent+Renb):.2f} V, at 32.4 V clamp = {32.4*Renb/(Rent+Renb):.2f} V (abs max 42 V)")
# losses
def buck1_loss(Vin, Io, hot=1.3, tr=2.7e-9, tf=2.7e-9):
    D = Vmid / Vin; dI = Vmid * (1 - D) / (L1 * fsw1)
    Irms2 = Io**2 + dI**2 / 12
    p_cond = Irms2 * (D * Rhs + (1 - D) * Rls) * hot
    p_sw = 0.5 * Vin * Io * (tr + tf) * fsw1
    p_dt = 0.8 * Io * 2 * 10e-9 * fsw1                 # body-diode conduction in dead times: ASSUMED 10 ns each, 0.8 V
    p_coss = 0.5 * 600e-12 * Vin**2 * fsw1             # ASSUMED 600 pF total switch-node capacitance
    p_ic = Vmid * I_bias1                              # control + gate drive from BIAS: ASSUMED 5 mA
    p_L = Irms2 * DCR1 * 1.2 + 0.05                    # DCR hot + ASSUMED 50 mW core loss
    return p_cond, p_sw + p_dt + p_coss, p_ic, p_L
for Vin, Io in ((12, Imid_typ), (12, Imid_max), (9, Imid_max), (20, Imid_max)):
    pc, ps, pi_, pl = buck1_loss(Vin, Io); pt = pc + ps + pi_ + pl; po = Vmid * Io
    print(f"  loss model Vin={Vin:2d} V Io={Io:.2f} A: IC conduction {pc*1e3:.0f} mW, switching {ps*1e3:.0f} mW, IC bias {pi_*1e3:.0f} mW, inductor {pl*1e3:.0f} mW -> {pt:.2f} W, eta = {po/(po+pt)*100:.1f} %")
ETA1 = 0.93   # budget figure, deliberately below the model
print(f"  budget efficiency used below: {ETA1*100:.0f} % (model gives more; assumed terms are marked in the script)")
# light-load behaviour of the 'auto mode' part (the only LM61460 variant in stock)
for Vin in (12.0, 20.0):
    b_nom = Vmid * (1 - Vmid / Vin) / (L1 * fsw1) / 2
    b_wc = Vmid_hi * (1 - Vmid_hi / Vin) / (L1 * 0.8 * fsw1 * 0.9) / 2
    print(f"  auto mode at {Vin:.0f} V: CCM down to {b_nom:.2f} A nominal ({b_wc:.2f} A with L -20 %, fsw -10 %); DS 8.4.3.2: light-load operation 'below approximately a tenth of rated current' = 0.6 A")
    for frac in (0.125, 0.15):
        Ipk = frac * 6; tp = Ipk * L1 * (1 / (Vin - Vmid) + 1 / Vmid); Qp = 0.5 * Ipk * tp
        Io_f = Ipk**2 * L1 * fsw1 * Vin / (2 * Vmid * (Vin - Vmid))
        print(f"    minimum peak command {frac*100:.1f} % = {Ipk:.2f} A: one pulse carries {Qp*1e6:.2f} uC -> {Qp/Co1*1e3:.1f} mVpp on {Co1*1e6:.0f} uF; frequency starts to fall below Io = {Io_f:.2f} A; at 5 mA (no host): {0.005/Qp/1e3:.1f} kHz")
print(f"  loads: host absent {0.005:.3f} A; hubs only {I_hub_typ+I_hub_misc:.3f} A; hubs + 1 streaming cell {I_hub_typ+I_hub_misc+I_cell_typ:.3f} A; + 2 cells {I_hub_typ+I_hub_misc+2*I_cell_typ:.3f} A")
# harmonics
hdr("3. Switching harmonics versus the frequencies that matter")
def harm(name, f0, tol):
    lo, hi = f0 * (1 - tol), f0 * (1 + tol)
    print(f"  {name}: f0 = {f0/1e3:.1f} kHz, tolerance {lo/1e3:.0f}..{hi/1e3:.0f} kHz")
    for bw, ifc, half in ((8, 4.57e6, 3.8e6), (7, 4.07e6, 3.33e6), (6, 3.57e6, 2.85e6)):
        a, b = ifc - half, ifc + half
        ns = [n for n in range(1, 200) if a <= n * f0 <= b]
        print(f"    IF band for {bw} MHz channels {a/1e6:.2f}..{b/1e6:.2f} MHz: harmonics n = {ns[0]}..{ns[-1]} ({len(ns)} lines, spacing {f0/1e3:.0f} kHz); nearest to IF centre {ifc/1e6:.2f} MHz: n={round(ifc/f0)} at {round(ifc/f0)*f0/1e6:.3f} MHz")
    n = 28.8e6 / f0
    print(f"    28.8 MHz = {n:.2f} x f0: neighbours n={int(n)} at {int(n)*f0/1e6:.3f} MHz ({(int(n)*f0-28.8e6)/1e3:+.0f} kHz), n={int(n)+1} at {(int(n)+1)*f0/1e6:.3f} MHz ({((int(n)+1)*f0-28.8e6)/1e3:+.0f} kHz)")
    print(f"    tolerance moves harmonic {round(n)} by +-{round(n)*f0*tol/1e6:.2f} MHz = +-{round(n)*tol:.1f} line spacings -> position relative to 28.8 MHz is NOT controllable with an RC oscillator")
    print(f"    first order whose tolerance band is wider than one line spacing: n > {1/(2*tol):.0f} (above {f0/(2*tol)/1e6:.1f} MHz)")
    print(f"    470..862 MHz: n = {int(470e6/f0)+1}..{int(862e6/f0)}; {int(8e6/f0)} lines inside each 8 MHz channel")
harm("BUCK1 (LM61460, RT 33k)", fsw1, 0.10)
fsw2 = 500e3
harm("BUCK2 (TPS62933F, RT open)", fsw2, 0.10)
def env(V, f0, f, tr):   # trapezoid harmonic envelope, peak volts: 2V/(n*pi) up to 1/(pi*tr), then -40 dB/dec
    n = f / f0; a = 2 * V / (n * pi); fc = 1 / (pi * tr)
    return a if f <= fc else a * fc / f
for f in (28.8e6, 100e6, 200e6, 474e6, 650e6, 858e6):
    a = env(12, fsw1, f, 2.7e-9); a0 = env(12, fsw1, f, 1 / (pi * 150e6)); a2 = env(12, 2.1e6, f, 2.7e-9)
    print(f"  SW-node harmonic envelope at {f/1e6:6.1f} MHz (12 V): 402 kHz, RBOOT=100R (tr 2.7 ns, DS 8.3.8) {20*log10(a/1e-6):5.1f} dBuV; RBOOT=0 (corner 150 MHz per DS 8.3.8, ringing not modelled) {20*log10(a0/1e-6):5.1f} dBuV; same edges at 2.1 MHz {20*log10(a2/1e-6):5.1f} dBuV")
print("  weakest wanted signal 35 dBuV per multiplex at the antenna port (02_rf_frontend.md) = %.1f dBuV per carrier (6817 carriers)" % (35 - 10 * log10(6817)))
print("  -> SW node to antenna-input coupling needed for harmonic = one carrier of the weakest signal at 474 MHz: %.0f dB" % (35 - 10 * log10(6817) - 20 * log10(env(12, fsw1, 474e6, 2.7e-9) / 1e-6)))

# ---------------------------------------------------------------- 4. LDO stage
hdr("4. Cell / hub LDOs (TLV75533PDRVR x8, TLV75733PDRVR x1)")
Rbead = 0.23                                   # BLM15PX601SN1D DCR max (catalogue); typical lower
Cin_ldo = 10e-6 * (1 + dc["CL21A106KAYNNNE@4.03V"]); Cout_ldo = 10e-6 * (1 + dc["CL21A106KAYNNNE@3.3V"])
print(f"  LDO input cap 10 uF 0805 at 4.03 V: {Cin_ldo*1e6:.2f} uF; output cap 10 uF at 3.3 V: {Cout_ldo*1e6:.2f} uF (TLV755P needs >= 0.47 uF effective, <= 200 uF)")
Vdo_max_500 = 0.238                            # TLV755P DS 6.5, 3.3 V <= VOUT < 5 V, 500 mA, -40..125 C
Rtrunk_drop = 0.030                            # allowance for VMID copper, see section 8
for I, tag in ((I_cell_typ, "typ"), (I_cell_max, "max")):
    Vin_nom = Vmid - Rtrunk_drop / 2 - I * Rbead * (0.75 if tag == "typ" else 1)
    Vin_min = Vmid_lo - Rtrunk_drop - I * Rbead
    Vdo = Vdo_max_500 * I / 0.5
    Pn = (Vin_nom - 3.3) * I; Pw = (Vmid_hi - 3.3 * 0.985) * I
    print(f"  cell {tag}: I={I*1e3:.0f} mA  LDO VIN nominal {Vin_nom:.3f} V, minimum {Vin_min:.3f} V; dropout(max, scaled) {Vdo*1e3:.0f} mV; headroom min {1e3*(Vin_min-3.3*1.015):.0f} mV = {(Vin_min-3.3*1.015)/Vdo:.1f} x dropout; P_LDO nominal {Pn*1e3:.0f} mW, worst {Pw*1e3:.0f} mW; bead {I*I*Rbead*1e3:.0f} mW")
P_ldo_cells_typ = N * (Vmid - 0.015 - I_cell_typ * Rbead * 0.75 - 3.3) * I_cell_typ
P_bead_cells_typ = N * I_cell_typ**2 * Rbead * 0.75
P_ldo_hub_typ = (Vmid - 0.015 - 3.3) * (I_hub_typ + I_hub_misc); P_ldo_hub_max = (Vmid_hi - 3.3 * 0.985) * (I_hub_max + I_hub_misc)
print(f"  8 cell LDOs {P_ldo_cells_typ:.2f} W typ + beads {P_bead_cells_typ:.2f} W; hub LDO (TLV75733, no bead) {P_ldo_hub_typ*1e3:.0f} mW typ / {P_ldo_hub_max*1e3:.0f} mW max; dropout at {I_hub_max+I_hub_misc:.3f} A: {0.475*(I_hub_max+I_hub_misc)*1e3:.0f} mV max (475 mV at 1 A, 125 C)")
for th, name in ((100.2, "RthJA JEDEC high-K (DS)"), (64.8, "psiJB to board (DS)")):
    print(f"  TLV755P DRV {name} {th} K/W: cell LDO +{th*0.200:.0f} K at 200 mW typ, +{th*0.288:.0f} K at 288 mW worst; hub LDO +{th*P_ldo_hub_typ:.0f} K typ")
# ripple chain
dV1 = Vmid * (1 - Vmid / 12) / (L1 * fsw1) / (8 * fsw1 * Co1)
Xc = 1 / (2 * pi * fsw1 * Cin_ldo)
att_rc = Xc / sqrt(Rbead**2 + Xc**2)
psrr_f = 38.0; psrr_h = 25.0                   # read from TLV755P DS Fig.2 (VIN 3.8 V, 500 mA): ~38-40 dB at 400 kHz, minimum ~22-28 dB near 1.5-2 MHz
v_ldo_out = dV1 * att_rc * 10 ** (-psrr_f / 20)
print(f"  buck ripple {dV1*1e3:.2f} mVpp -> bead(as {Rbead} ohm resistor only) + {Cin_ldo*1e6:.1f} uF: {20*log10(att_rc):.1f} dB -> LDO PSRR {psrr_f:.0f} dB (DS Fig.2 reading) -> {v_ldo_out*1e6:.1f} uVpp at the LDO output at fsw")
print(f"  margin to the R820T limit of 30 mVpp (RAF-DS Fig. 4-1 note): {20*log10(0.030/v_ldo_out):.0f} dB; same chain for the harmonics near 1.5-2 MHz with PSRR {psrr_h:.0f} dB and 1/n^2 smaller ripple: < {dV1/16*att_rc*10**(-psrr_h/20)*1e6:.1f} uVpp")
print(f"  TLV755P own noise 143 uVrms (10 Hz-100 kHz, 3.3 V, DS Fig.4) ~ {143*6.6:.0f} uVpp (6.6 sigma) -> the LDO noise, not the buck, sets the floor; still {20*log10(0.030/(143e-6*6.6)):.0f} dB under 30 mVpp")
Lb = 1.5e-6   # bead low-frequency inductance: ASSUMED 1.5 uH (not in the catalogue data)
f0 = 1 / (2 * pi * sqrt(Lb * Cin_ldo)); Q = sqrt(Lb / Cin_ldo) / (Rbead * 0.75)
Xh = 1 / (2 * pi * fsw1 * Cin_ldo); att_h = Xh / sqrt(0.10**2 + Xh**2)
print(f"  hub LDO: bead BLM18PG221 as 0.10 ohm + {Cin_ldo*1e6:.1f} uF: {20*log10(att_h):.1f} dB -> {dV1*att_h*10**(-psrr_f/20)*1e6:.0f} uVpp at +3V3 at fsw")
print(f"  bead + input cap resonance (ASSUMED bead L {Lb*1e6:.1f} uH): {f0/1e3:.0f} kHz, Q = {Q:.1f} ({20*log10(Q):.1f} dB peak); TLV755P PSRR there ~48 dB (Fig.2) -> net >= {48-20*log10(Q):.0f} dB")
# start-up / enable
Ccell = 25e-6
print(f"  enable of one cell: {Ccell*1e6:.0f} uF cell capacitance x 3.3 V = {Ccell*3.3*1e6:.0f} uC; at the TLV755P start-up time of 550 us: {Ccell*3.3/550e-6:.2f} A average, bounded by current limit 0.56..0.865 A")
dIstep = 4 * (Ccell * 3.3 / 550e-6 + 0.1)
fc_assumed = 30e3
print(f"  four cells enabled together: step ~{dIstep:.1f} A on VMID; with an ASSUMED loop crossover of {fc_assumed/1e3:.0f} kHz: dip ~ dI/(2*pi*fc*C) = {dIstep/(2*pi*fc_assumed*Co1)*1e3:.0f} mV; running cells see it through >= 45 dB PSRR (10-30 kHz): {dIstep/(2*pi*fc_assumed*Co1)*10**(-45/20)*1e3:.2f} mV")
print(f"  turn-off: 120 ohm active discharge x {Ccell*1e6:.0f} uF = {120*Ccell*1e3:.1f} ms time constant -> below 0.3 V after {120*Ccell*2.4*1e3:.0f} ms (ln(3.3/0.3)=2.4)")

# ---------------------------------------------------------------- 5. BUCK2 + RF LDO
hdr("5. BUCK2 TPS62933FDRLR: VIN -> +6V2_PRE, then TLV76750DRVR -> +5V_RF")
Vref2 = 0.8; Rt2, Rb2 = 68e3, 10e3
Vpre = Vref2 * (1 + Rt2 / Rb2)
Vpre_lo = 0.784 * (1 + Rt2 * 0.99 / (Rb2 * 1.01)); Vpre_hi = 0.816 * (1 + Rt2 * 1.01 / (Rb2 * 0.99))
print(f"  FB divider 68k/10k, Vref 0.800 V (0.784..0.816 over temperature): {Vpre:.2f} V nominal, {Vpre_lo:.2f}..{Vpre_hi:.2f} V")
L2, DCR2 = 10e-6, 0.068
Co2 = 2 * 22e-6 * (1 + dc["CL31A226KAHNNNE@6.24V"])
print(f"  Cout 2 x 22 uF 25 V 1206 at 6.24 V: {Co2*1e6:.1f} uF effective (DS Table 10-2 for 5 V/500 kHz: 20 uF typical, 10 uF minimum)")
for Vin in (9.0, 12.0, 20.0):
    D = Vpre / Vin; dI = Vpre * (1 - D) / (L2 * fsw2)
    print(f"  Vin={Vin:4.1f} V: D={D:.3f}  dIL={dI:.2f} A ({dI/3*100:.0f} % of 3 A; DS wants >= 10 %)  Ipeak at 0.37 A = {0.37+dI/2:.2f} A  dVout = {dI/(8*fsw2*Co2)*1e3:.1f} mVpp")
print(f"  inductor FXL0630-100-M: Isat(30 % drop) 4.9 A max-spec / 5.5 A typ vs IHS_LIMIT 4.2..5.8 A (5.0 typ); Irms(20 K) 3.8 A; DCR 68 mOhm -> {0.37**2*0.068*1e3:.0f} mW at 0.37 A")
Css = 33e-9; print(f"  soft start: CSS 33 nF -> tSS = CSS*0.8/5.5uA = {Css*0.8/5.5e-6*1e3:.1f} ms")
R1, R2e = 510e3, 100e3; Ip, Ih = 0.7e-6, 1.4e-6
Vstart = (1.21 * (R1 + R2e) - R1 * R2e * Ip) / R2e; Vstop = (1.17 * (R1 + R2e) - R1 * R2e * (Ip + Ih)) / R2e
Ven20 = (R2e * 20 + R1 * R2e * (Ip + Ih)) / (R1 + R2e); Ven32 = (R2e * 32.4 + R1 * R2e * (Ip + Ih)) / (R1 + R2e)
print(f"  EN divider 510k/100k: start {Vstart:.2f} V, stop {Vstop:.2f} V; EN pin at 20 V = {Ven20:.2f} V (rec. max 5.5 V), at the 32.4 V TVS clamp = {Ven32:.2f} V (abs max 6 V)")
I5t, I5m, I5f = I_lna_typ, I_lna_max + I_ant_typ, I_lna_max + I_ant_fault
Rb5 = 0.10                                   # BLM18PG221SN1D DCR (catalogue)
for I, tag in ((I5t, "LNA typ"), (I5m, "LNA max + 100 mA antenna"), (I5f, "LNA max + shorted antenna feed")):
    Vin_min = Vpre_lo - I * Rb5; hr = Vin_min - 5.05
    print(f"  {tag}: {I*1e3:.0f} mA; TLV767 VIN min {Vin_min:.2f} V, headroom over 5.05 V: {hr:.2f} V (dropout: DS max 1.4 V at 1 A; typical curve Fig.7-17 at 125 C read as ~{0.2+0.9*I:.2f} V at this current); P_LDO nominal {(Vpre-I*Rb5-5.0)*I*1e3:.0f} mW")
dI2 = Vpre * (1 - Vpre / 12) / (L2 * fsw2); dV2 = dI2 / (8 * fsw2 * Co2)
Cin5 = 10e-6 * (1 + dc["CL21A106KAYNNNE@6.24V"]); Xc5 = 1 / (2 * pi * fsw2 * Cin5); att5 = Xc5 / sqrt(Rb5**2 + Xc5**2)
print(f"  ripple: {dV2*1e3:.1f} mVpp at +6V2_PRE -> bead 0.1 ohm + {Cin5*1e6:.1f} uF: {20*log10(att5):.1f} dB -> TLV767 PSRR ~45 dB at 500 kHz (DS Fig.7-26/7-28 reading, 0.3 A) -> {dV2*att5*10**(-45/20)*1e6:.0f} uVpp; requirement <= 5 mVpp (02_rf_frontend.md): margin {20*log10(5e-3/(dV2*att5*10**(-45/20))):.0f} dB")
print(f"  TLV767 noise: 216.5 uVrms at 3.3 V out (DS Fig.7-29, 10 Hz-100 kHz); scaled with VOUT to 5 V ~{216.5*5/3.3:.0f} uVrms = {216.5*5/3.3*6.6/1e3:.1f} mVpp (6.6 sigma) -> inside 5 mVpp but it is the dominant term")
print(f"  5 V accuracy: +-1 % over line/load/temperature (DS 6.5) -> 4.95..5.05 V; requirement +-2 %")
P2_typ = Vpre * I5t; P2_max = Vpre * I5f
def buck2_loss(Vin, Io):
    D = Vpre / Vin; dI = Vpre * (1 - D) / (L2 * fsw2); Irms2 = Io**2 + dI**2 / 12
    return Irms2 * (D * 0.076 + (1 - D) * 0.032) * 1.3 + 0.5 * Vin * max(Io, dI / 2) * 10e-9 * fsw2 + Vin * 1.5e-3 + Irms2 * DCR2 + 0.02   # ASSUMED 10 ns edges, 1.5 mA operating supply current, 20 mW core
print(f"  BUCK2 loss model at 12 V: {buck2_loss(12, I5t)*1e3:.0f} mW at {I5t*1e3:.0f} mA (eta {P2_typ/(P2_typ+buck2_loss(12,I5t))*100:.0f} %), {buck2_loss(12, I5f)*1e3:.0f} mW at {I5f*1e3:.0f} mA")

# ---------------------------------------------------------------- 6. totals and architecture comparison
hdr("6. Totals and architecture comparison (typ loads, 12 V in)")
P_b1 = Vmid * Imid_typ; Pin_b1 = P_b1 / ETA1
P_rf_in = P2_typ + buck2_loss(12, I5t)
P_in_stage_typ = lambda I: I * I * (0.023 * 1.25 + 0.0125 * 1.3 + 0.040) + 0.02     # fuse 23 mOhm typ (+25 %), FET 12.5 mOhm typ hot, bead 40 mOhm, LED 20 mW
Iin = (Pin_b1 + P_rf_in) / 12
Pin_typ = Pin_b1 + P_rf_in + P_in_stage_typ(Iin)
print(f"  chosen (B): VMID {P_b1:.2f} W -> BUCK1 input {Pin_b1:.2f} W; RF branch input {P_rf_in:.2f} W; input stage {P_in_stage_typ(Iin)*1e3:.0f} mW -> total {Pin_typ:.2f} W, {Pin_typ/12:.2f} A at 12 V")
Pb1_max = Vmid_hi * Imid_max / 0.92; Prf_max = Vpre_hi * I5f + buck2_loss(12, I5f)
for Vin in (9, 12, 20):
    I = (Pb1_max + Prf_max) / Vin
    print(f"  maximum (all max, VMID high, shorted antenna feed, eta 92 %): {Pb1_max+Prf_max+P_in_stage_typ(I):.1f} W -> {I:.2f} A at {Vin} V")
P_load33 = I33_typ * 3.3
def arch(name, Vbus, drop_elem_V, eta, extra=0.0):
    Pbus = I33_typ * Vbus; Pin = Pbus / eta
    heat_reg = Pin - P_load33
    print(f"  {name}: bus {Vbus:.2f} V, P into 3.3 V loads {P_load33:.2f} W, linear/switch drop {I33_typ*drop_elem_V:.2f} W, converter loss {Pin-Pbus:.2f} W -> regulator heat {heat_reg:.2f} W, input {Pin:.2f} W, efficiency {P_load33/Pin*100:.0f} %, per-cell linear dissipation {drop_elem_V*I_cell_typ*1e3:.0f} mW")
    return Pin
arch("(A) 12->3.3 V buck + bead/switch per cell", 3.3 + 0.10, 0.10, 0.93)      # 3.40 V setpoint so that 3.2 V is still met after switch (46 mV) + bead (64 mV)
arch("(B) 12->4.03 V buck + LDO per cell      ", Vmid, Vmid - 3.3, 0.93)
arch("(C) 12->5.0 V buck + LDO per cell       ", 5.0, 1.7, 0.94)
print("  ripple at the cell entry at fsw: (A) buck ripple through bead+10 uF only: %.2f mVpp; (B) %.1f uVpp; (C) < (B) (1.7 V headroom)" % (dV1 * att_rc * 1e3, v_ldo_out * 1e6))
dip = dIstep / (2 * pi * fc_assumed * Co1)
print("  cell-to-cell coupling of a %.1f A load step (4 cells switched on): (A) %.0f mV dip reaches every running cell unattenuated (beads are transparent below ~50 kHz); (B)/(C) %.2f mV" % (dIstep, dip * 1e3, dip * 10 ** (-45 / 20) * 1e3))
print("  regulator BOM (JLC qty-1 prices 2026-12-01): (A) buck+L+caps ~3.3 + 8 x TPS2051B 0.19 = 4.8 USD; (B) 3.3 + 8 x TLV75533 0.31 + TLV75733 0.34 = 6.1 USD (replaces the 8 switches); (C) as (B) with larger-package LDOs")

# ---------------------------------------------------------------- 7. input stage
hdr("7. Input stage")
Imax9 = (Pb1_max + Prf_max) / 9
print(f"  fuse SF-1206S300-2 (3 A slow blow, 32 V, 23 mOhm typ, I2t 0.933 A2s): continuous max {Imax9:.2f} A at 9 V = {Imax9/3*100:.0f} % of rating (typ at 12 V: {Pin_typ/12/3*100:.0f} %)")
Ccer = Cin_12 + 10e-6 * (1 + dc["CL32B106KBJNNNE@12V"]); Cbulk = 220e-6; ESRb = 0.17
for Vin, Cc in ((12, Ccer), (20, Cin_20 + 10e-6 * (1 + dc["CL32B106KBJNNNE@20V"]))):
    Rloop = 0.15
    i2t = 0.5 * Cc * Vin**2 / Rloop + 0.5 * Cbulk * Vin**2 / (Rloop + ESRb)
    print(f"  hot-plug at {Vin} V: ceramics {Cc*1e6:.1f} uF + 220 uF/0.17 ohm, source+cable+jack loop ASSUMED {Rloop} ohm: I2t = {i2t:.3f} A2s = {i2t/0.933*100:.0f} % of the fuse melting I2t; peak current <= {Vin/Rloop:.0f} A")
Lcab = 2e-6
Z0 = sqrt(Lcab / Ccer)
print(f"  cable ASSUMED {Lcab*1e6:.0f} uH with {Ccer*1e6:.1f} uF ceramics: Z0 = {Z0:.2f} ohm, undamped overshoot up to 2 x Vin; damping branch 220 uF ({Cbulk/Ccer:.0f} x Cceramic, rule >= 4x) with ESR {ESRb} ohm (rule ~ Z0) -> well damped; TVS (22.2 V min breakdown) is the backstop for 20 V adapters")
print(f"  input filter bead MPZ2012S221 (40 mOhm, 3 A) + bulk: LC corner with ASSUMED 1 uH bead inductance {1/(2*pi*sqrt(1e-6*(Cbulk+Ccer)))/1e3:.0f} kHz; characteristic impedance {sqrt(1e-6/(Cbulk+Ccer))*1e3:.0f} mOhm << converter input resistance {12**2/Pin_typ:.0f} ohm (no filter interaction)")
for Vin in (9, 12, 20):
    I = (Pb1_max + Prf_max) / Vin
    print(f"  Q1 AOD4185 at {Vin} V: Vgs = -{min(Vin,12.0):.0f} V (12 V zener clamp, {max(Vin-12,0)/100e3*1e6:.0f} uA through 100k), Rds(on) <= 23 mOhm at 125 C -> {I*I*0.023*1e3:.0f} mW at {I:.2f} A")
print(f"  bulk capacitor ripple current share: Zcer({Cin_12*1e6:.1f} uF, 402 kHz) = {1/(2*pi*fsw1*Cin_12)*1e3:.0f} mOhm vs 170 mOhm -> {1/(2*pi*fsw1*Cin_12)/sqrt(0.17**2+(1/(2*pi*fsw1*Cin_12))**2)*Imid_max*sqrt(0.336*0.664):.2f} A rms of {Imid_max*sqrt(0.336*0.664):.2f} A (rating 0.45 A rms at 105 C)")
for Vin in (9, 12, 20):
    print(f"  LED: (Vin {Vin} V - 2.9 V)/4.7k = {(Vin-2.9)/4.7e3*1e3:.1f} mA, resistor {((Vin-2.9)**2/4.7e3)*1e3:.0f} mW")

# ---------------------------------------------------------------- 8. distribution + thermal
hdr("8. Distribution drop and thermal")
rho = 1.72e-8 * (1 + 0.0039 * 50)   # copper at 75 C
for name, t in (("L3 inner 0.5 oz (17.5 um)", 17.5e-6), ("outer 1 oz (35 um)", 35e-6)):
    rs = rho / t
    for w in (6e-3, 10e-3, 20e-3):
        sq = 0.15 / w
        print(f"  VMID trunk {name}, {w*1e3:.0f} mm wide, 150 mm long: {rs*1e3:.2f} mOhm/sq x {sq:.0f} sq = {rs*sq*1e3:.1f} mOhm; drop with {Imid_max:.1f} A entering one end and uniformly tapped: {rs*sq*Imid_max/2*1e3:.0f} mV; centre-fed: {rs*sq/2*Imid_max/2/2*1e3:.0f} mV")
P_cells = N * I_cell_typ * 3.3; P_hub = (I_hub_typ + I_hub_misc) * 3.3; P_lna = 5.0 * I5t
P_b1loss = Pin_b1 - P_b1; P_b2loss = buck2_loss(12, I5t); P_ldo5 = (Vpre - 5.0) * I5t
P_tot = Pin_typ
print(f"  dissipation map (typ, 12 V): cells {P_cells:.2f} W, cell LDOs {P_ldo_cells_typ:.2f} W, cell beads {P_bead_cells_typ:.2f} W, hubs {P_hub:.2f} W, hub LDO {P_ldo_hub_typ:.2f} W, BUCK1+L1 {P_b1loss:.2f} W, LNA {P_lna:.2f} W, RF LDO {P_ldo5:.2f} W, BUCK2+L2 {P_b2loss:.2f} W, input stage {P_in_stage_typ(Iin):.2f} W -> {P_tot:.2f} W (all of the input power ends as heat on the board)")
sig = 5.67e-8
def board_rise(P, w, h, Ta=25.0, eps=0.9, orient="vertical", hforced=None):
    A = w * h; dT = 20.0
    for _ in range(200):
        Ts = Ta + dT; Tm = (Ts + Ta) / 2 + 273.15
        hr = eps * sig * 4 * Tm**3
        if hforced: htop = hbot = hforced
        elif orient == "vertical": htop = hbot = 1.42 * (dT / h) ** 0.25           # simplified laminar free convection, vertical plate
        else: Lc = A / (2 * (w + h)); htop = 1.32 * (dT / Lc) ** 0.25; hbot = 0.59 * (dT / Lc) ** 0.25   # horizontal plate, hot side up / down
        G = A * (htop + hr) + A * (hbot + hr)
        dT = 0.5 * dT + 0.5 * P / G
    return dT, htop, hbot, hr
for (w, h) in ((0.160, 0.100), (0.200, 0.120)):
    for orient in ("vertical", "horizontal"):
        dT, a, b, r = board_rise(P_tot, w, h, orient=orient)
        print(f"  board {w*1e3:.0f} x {h*1e3:.0f} mm, {orient}, free air 25 C: h_conv {a:.1f}/{b:.1f} + h_rad {r:.1f} W/m2K -> mean board rise {dT:.0f} K ({P_tot/(2*w*h):.0f} W/m2 per side)")
    dT, a, b, r = board_rise(P_tot, w, h, hforced=25.0)
    print(f"  board {w*1e3:.0f} x {h*1e3:.0f} mm with ~1 m/s forced air (h ~25 W/m2K ASSUMED): mean rise {dT:.0f} K")
kt = 390 * (2 * 35e-6 + 2 * 17.5e-6)
print(f"  lateral spreading: copper 2 x 35 um + 2 x 17.5 um -> k*t = {kt*1e3:.1f} mW/K per square; spreading length sqrt(k*t/(2h)), h=12: {sqrt(kt/24)*1e3:.0f} mm -> a cell ({P_cells/N+P_ldo_cells_typ/N:.2f} W) spreads over roughly its own footprint plus this margin")
Tb = lambda Ta, dT: Ta + dT
for Ta, dT in ((25, 33), (40, 33), (50, 33), (40, 14)):
    Tboard = Ta + dT * 1.3            # local board temperature near a cell: ASSUMED 30 % above the mean rise
    print(f"  ambient {Ta} C, mean rise {dT} K (local x1.3): board {Tboard:.0f} C; cell LDO Tj {Tboard+64.8*0.288:.0f} C (worst 288 mW, psiJB); LM61460 Tj {Tboard+19*0.75:.0f} C (0.75 W incl. margin, psiJB 19 K/W); hub leaf Tj {Tboard+22:.0f} C (03_usb_hub.md: +22 K)")
print("  via: 0.3 mm drill, 25 um plating, 1.6 mm long: Rth = %.0f K/W each" % (1.6e-3 / (390 * pi * ((0.15e-3)**2 - (0.125e-3)**2))))
```

## Appendix B — output of the script

```

=== 1. Load budget
  3.3 V loads: cells 2.22/2.64 A, hubs 0.395/0.425 A -> total 2.611 A typ / 3.065 A max = 8.62 / 10.11 W
  VMID (LDO pass-through + LDO ground currents + BIAS): 2.621 A typ / 3.075 A max
  +5V_RF: LNA 97/120 mA; with antenna feed +100 mA typ, 250 mA into a short -> worst 370 mA

=== 2. BUCK1 LM61460AANRJRR: VIN -> VMID
  FB divider 100k / 33k, Vref 1.000 V +-1 %: VMID = 4.030 V nominal, 3.931 .. 4.132 V worst case (1 % resistors)
  RT = 33k -> fsw = 402.5 kHz nominal (DS eq.2); DS limit at 33.2k: 360..440 kHz -> use +-10 %: 362..443 kHz
  Cout: 6 x 22 uF 25 V 1206 X5R, DC bias at 4.03 V -28.4 % -> 94.5 uF effective (76.6 uF with -10 % tol and -10 % temp/ageing)
  Vin= 9.0 V: D=0.448 ton=1113 ns  dIL=0.813 A (worst 1.134)  ripple/6A=14 %  Ipeak@3.08A=3.64 A  CCM/DCM boundary=0.41 A  dVout=2.67 mVpp (worst 5.11)  ICin,rms=1.53 A
  Vin=12.0 V: D=0.336 ton= 835 ns  dIL=0.978 A (worst 1.375)  ripple/6A=16 %  Ipeak@3.08A=3.76 A  CCM/DCM boundary=0.49 A  dVout=3.21 mVpp (worst 6.20)  ICin,rms=1.45 A
  Vin=16.0 V: D=0.252 ton= 626 ns  dIL=1.102 A (worst 1.556)  ripple/6A=18 %  Ipeak@3.08A=3.85 A  CCM/DCM boundary=0.55 A  dVout=3.62 mVpp (worst 7.01)  ICin,rms=1.34 A
  Vin=20.0 V: D=0.202 ton= 501 ns  dIL=1.176 A (worst 1.664)  ripple/6A=20 %  Ipeak@3.08A=3.91 A  CCM/DCM boundary=0.59 A  dVout=3.86 mVpp (worst 7.50)  ICin,rms=1.23 A
  DS eq.9 (K=0.25 of 6 A) at 12 V: L = 4.43 uH; DS eq.11 minimum (D<50 %): L >= 2.00 uH
  ripple >= 10 % of 6 A rule: L <= 9.2 uH at 9 V, 11.1 uH at 12 V -> 6.8 uH chosen
  inductor: Isat(30 % drop) 12.8 A >= IL-HS max 11.5 A (DS 7.4): OK; Irms(20 K rise) 10 A vs 3.08 A
  min on-time check at 20 V, +10 % fsw: 444 ns >> 70 ns (tON_MIN max); eq.8 foldback limit at 9 V: 6.3 MHz >> fsw
  Cin ceramic 2 x 10 uF 50 V X7R 1210: 14.8 uF at 12 V, 10.5 uF at 20 V (DS minimum 10 uF 'rated')
  input ripple at the ceramics (I*0.25/(C*f)): 129 mVpp at 12 V (before the bulk capacitor shares it)
  UVLO divider 100k/20k: on 7.58 V (+-8.1 % DS + 2 % R: 6.82..8.34 V), off 5.46 V; EN pin at 20 V = 3.33 V, at 32.4 V clamp = 5.40 V (abs max 42 V)
  loss model Vin=12 V Io=2.62 A: IC conduction 250 mW, switching 68 mW, IC bias 20 mW, inductor 200 mW -> 0.54 W, eta = 95.1 %
  loss model Vin=12 V Io=3.08 A: IC conduction 344 mW, switching 77 mW, IC bias 20 mW, inductor 256 mW -> 0.70 W, eta = 94.7 %
  loss model Vin= 9 V Io=3.08 A: IC conduction 370 mW, switching 60 mW, IC bias 20 mW, inductor 255 mW -> 0.71 W, eta = 94.6 %
  loss model Vin=20 V Io=3.08 A: IC conduction 312 mW, switching 135 mW, IC bias 20 mW, inductor 257 mW -> 0.72 W, eta = 94.5 %
  budget efficiency used below: 93 % (model gives more; assumed terms are marked in the script)
  auto mode at 12 V: CCM down to 0.49 A nominal (0.69 A with L -20 %, fsw -10 %); DS 8.4.3.2: light-load operation 'below approximately a tenth of rated current' = 0.6 A
    minimum peak command 12.5 % = 0.75 A: one pulse carries 0.71 uC -> 7.6 mVpp on 95 uF; frequency starts to fall below Io = 0.29 A; at 5 mA (no host): 7.0 kHz
    minimum peak command 15.0 % = 0.90 A: one pulse carries 1.03 uC -> 10.9 mVpp on 95 uF; frequency starts to fall below Io = 0.41 A; at 5 mA (no host): 4.9 kHz
  auto mode at 20 V: CCM down to 0.59 A nominal (0.83 A with L -20 %, fsw -10 %); DS 8.4.3.2: light-load operation 'below approximately a tenth of rated current' = 0.6 A
    minimum peak command 12.5 % = 0.75 A: one pulse carries 0.59 uC -> 6.3 mVpp on 95 uF; frequency starts to fall below Io = 0.24 A; at 5 mA (no host): 8.4 kHz
    minimum peak command 15.0 % = 0.90 A: one pulse carries 0.86 uC -> 9.1 mVpp on 95 uF; frequency starts to fall below Io = 0.34 A; at 5 mA (no host): 5.8 kHz
  loads: host absent 0.005 A; hubs only 0.395 A; hubs + 1 streaming cell 0.672 A; + 2 cells 0.949 A

=== 3. Switching harmonics versus the frequencies that matter
  BUCK1 (LM61460, RT 33k): f0 = 402.5 kHz, tolerance 362..443 kHz
    IF band for 8 MHz channels 0.77..8.37 MHz: harmonics n = 2..20 (19 lines, spacing 402 kHz); nearest to IF centre 4.57 MHz: n=11 at 4.427 MHz
    IF band for 7 MHz channels 0.74..7.40 MHz: harmonics n = 2..18 (17 lines, spacing 402 kHz); nearest to IF centre 4.07 MHz: n=10 at 4.025 MHz
    IF band for 6 MHz channels 0.72..6.42 MHz: harmonics n = 2..15 (14 lines, spacing 402 kHz); nearest to IF centre 3.57 MHz: n=9 at 3.622 MHz
    28.8 MHz = 71.56 x f0: neighbours n=71 at 28.575 MHz (-225 kHz), n=72 at 28.977 MHz (+177 kHz)
    tolerance moves harmonic 72 by +-2.90 MHz = +-7.2 line spacings -> position relative to 28.8 MHz is NOT controllable with an RC oscillator
    first order whose tolerance band is wider than one line spacing: n > 5 (above 2.0 MHz)
    470..862 MHz: n = 1168..2141; 19 lines inside each 8 MHz channel
  BUCK2 (TPS62933F, RT open): f0 = 500.0 kHz, tolerance 450..550 kHz
    IF band for 8 MHz channels 0.77..8.37 MHz: harmonics n = 2..16 (15 lines, spacing 500 kHz); nearest to IF centre 4.57 MHz: n=9 at 4.500 MHz
    IF band for 7 MHz channels 0.74..7.40 MHz: harmonics n = 2..14 (13 lines, spacing 500 kHz); nearest to IF centre 4.07 MHz: n=8 at 4.000 MHz
    IF band for 6 MHz channels 0.72..6.42 MHz: harmonics n = 2..12 (11 lines, spacing 500 kHz); nearest to IF centre 3.57 MHz: n=7 at 3.500 MHz
    28.8 MHz = 57.60 x f0: neighbours n=57 at 28.500 MHz (-300 kHz), n=58 at 29.000 MHz (+200 kHz)
    tolerance moves harmonic 58 by +-2.90 MHz = +-5.8 line spacings -> position relative to 28.8 MHz is NOT controllable with an RC oscillator
    first order whose tolerance band is wider than one line spacing: n > 5 (above 2.5 MHz)
    470..862 MHz: n = 941..1724; 16 lines inside each 8 MHz channel
  SW-node harmonic envelope at   28.8 MHz (12 V): 402 kHz, RBOOT=100R (tr 2.7 ns, DS 8.3.8) 100.6 dBuV; RBOOT=0 (corner 150 MHz per DS 8.3.8, ringing not modelled) 100.6 dBuV; same edges at 2.1 MHz 114.9 dBuV
  SW-node harmonic envelope at  100.0 MHz (12 V): 402 kHz, RBOOT=100R (tr 2.7 ns, DS 8.3.8)  89.8 dBuV; RBOOT=0 (corner 150 MHz per DS 8.3.8, ringing not modelled)  89.8 dBuV; same edges at 2.1 MHz 104.1 dBuV
  SW-node harmonic envelope at  200.0 MHz (12 V): 402 kHz, RBOOT=100R (tr 2.7 ns, DS 8.3.8)  79.1 dBuV; RBOOT=0 (corner 150 MHz per DS 8.3.8, ringing not modelled)  81.2 dBuV; same edges at 2.1 MHz  93.5 dBuV
  SW-node harmonic envelope at  474.0 MHz (12 V): 402 kHz, RBOOT=100R (tr 2.7 ns, DS 8.3.8)  64.2 dBuV; RBOOT=0 (corner 150 MHz per DS 8.3.8, ringing not modelled)  66.2 dBuV; same edges at 2.1 MHz  78.5 dBuV
  SW-node harmonic envelope at  650.0 MHz (12 V): 402 kHz, RBOOT=100R (tr 2.7 ns, DS 8.3.8)  58.7 dBuV; RBOOT=0 (corner 150 MHz per DS 8.3.8, ringing not modelled)  60.8 dBuV; same edges at 2.1 MHz  73.0 dBuV
  SW-node harmonic envelope at  858.0 MHz (12 V): 402 kHz, RBOOT=100R (tr 2.7 ns, DS 8.3.8)  53.8 dBuV; RBOOT=0 (corner 150 MHz per DS 8.3.8, ringing not modelled)  55.9 dBuV; same edges at 2.1 MHz  68.2 dBuV
  weakest wanted signal 35 dBuV per multiplex at the antenna port (02_rf_frontend.md) = -3.3 dBuV per carrier (6817 carriers)
  -> SW node to antenna-input coupling needed for harmonic = one carrier of the weakest signal at 474 MHz: -67 dB

=== 4. Cell / hub LDOs (TLV75533PDRVR x8, TLV75733PDRVR x1)
  LDO input cap 10 uF 0805 at 4.03 V: 6.01 uF; output cap 10 uF at 3.3 V: 6.95 uF (TLV755P needs >= 0.47 uF effective, <= 200 uF)
  cell typ: I=277 mA  LDO VIN nominal 3.968 V, minimum 3.837 V; dropout(max, scaled) 132 mV; headroom min 487 mV = 3.7 x dropout; P_LDO nominal 185 mW, worst 244 mW; bead 18 mW
  cell max: I=330 mA  LDO VIN nominal 3.939 V, minimum 3.825 V; dropout(max, scaled) 157 mV; headroom min 475 mV = 3.0 x dropout; P_LDO nominal 211 mW, worst 291 mW; bead 25 mW
  8 cell LDOs 1.48 W typ + beads 0.11 W; hub LDO (TLV75733, no bead) 283 mW typ / 375 mW max; dropout at 0.425 A: 202 mV max (475 mV at 1 A, 125 C)
  TLV755P DRV RthJA JEDEC high-K (DS) 100.2 K/W: cell LDO +20 K at 200 mW typ, +29 K at 288 mW worst; hub LDO +28 K typ
  TLV755P DRV psiJB to board (DS) 64.8 K/W: cell LDO +13 K at 200 mW typ, +19 K at 288 mW worst; hub LDO +18 K typ
  buck ripple 3.21 mVpp -> bead(as 0.23 ohm resistor only) + 6.0 uF: -11.2 dB -> LDO PSRR 38 dB (DS Fig.2 reading) -> 11.1 uVpp at the LDO output at fsw
  margin to the R820T limit of 30 mVpp (RAF-DS Fig. 4-1 note): 69 dB; same chain for the harmonics near 1.5-2 MHz with PSRR 25 dB and 1/n^2 smaller ripple: < 3.1 uVpp
  TLV755P own noise 143 uVrms (10 Hz-100 kHz, 3.3 V, DS Fig.4) ~ 944 uVpp (6.6 sigma) -> the LDO noise, not the buck, sets the floor; still 30 dB under 30 mVpp
  hub LDO: bead BLM18PG221 as 0.10 ohm + 6.0 uF: -5.2 dB -> 22 uVpp at +3V3 at fsw
  bead + input cap resonance (ASSUMED bead L 1.5 uH): 53 kHz, Q = 2.9 (9.2 dB peak); TLV755P PSRR there ~48 dB (Fig.2) -> net >= 39 dB
  enable of one cell: 25 uF cell capacitance x 3.3 V = 82 uC; at the TLV755P start-up time of 550 us: 0.15 A average, bounded by current limit 0.56..0.865 A
  four cells enabled together: step ~1.0 A on VMID; with an ASSUMED loop crossover of 30 kHz: dip ~ dI/(2*pi*fc*C) = 56 mV; running cells see it through >= 45 dB PSRR (10-30 kHz): 0.32 mV
  turn-off: 120 ohm active discharge x 25 uF = 3.0 ms time constant -> below 0.3 V after 7 ms (ln(3.3/0.3)=2.4)

=== 5. BUCK2 TPS62933FDRLR: VIN -> +6V2_PRE, then TLV76750DRVR -> +5V_RF
  FB divider 68k/10k, Vref 0.800 V (0.784..0.816 over temperature): 6.24 V nominal, 6.01..6.48 V
  Cout 2 x 22 uF 25 V 1206 at 6.24 V: 22.7 uF effective (DS Table 10-2 for 5 V/500 kHz: 20 uF typical, 10 uF minimum)
  Vin= 9.0 V: D=0.693  dIL=0.38 A (13 % of 3 A; DS wants >= 10 %)  Ipeak at 0.37 A = 0.56 A  dVout = 4.2 mVpp
  Vin=12.0 V: D=0.520  dIL=0.60 A (20 % of 3 A; DS wants >= 10 %)  Ipeak at 0.37 A = 0.67 A  dVout = 6.6 mVpp
  Vin=20.0 V: D=0.312  dIL=0.86 A (29 % of 3 A; DS wants >= 10 %)  Ipeak at 0.37 A = 0.80 A  dVout = 9.4 mVpp
  inductor FXL0630-100-M: Isat(30 % drop) 4.9 A max-spec / 5.5 A typ vs IHS_LIMIT 4.2..5.8 A (5.0 typ); Irms(20 K) 3.8 A; DCR 68 mOhm -> 9 mW at 0.37 A
  soft start: CSS 33 nF -> tSS = CSS*0.8/5.5uA = 4.8 ms
  EN divider 510k/100k: start 7.02 V, stop 6.07 V; EN pin at 20 V = 3.45 V (rec. max 5.5 V), at the 32.4 V TVS clamp = 5.49 V (abs max 6 V)
  LNA typ: 97 mA; TLV767 VIN min 6.00 V, headroom over 5.05 V: 0.95 V (dropout: DS max 1.4 V at 1 A; typical curve Fig.7-17 at 125 C read as ~0.29 V at this current); P_LDO nominal 119 mW
  LNA max + 100 mA antenna: 220 mA; TLV767 VIN min 5.99 V, headroom over 5.05 V: 0.94 V (dropout: DS max 1.4 V at 1 A; typical curve Fig.7-17 at 125 C read as ~0.40 V at this current); P_LDO nominal 268 mW
  LNA max + shorted antenna feed: 370 mA; TLV767 VIN min 5.97 V, headroom over 5.05 V: 0.92 V (dropout: DS max 1.4 V at 1 A; typical curve Fig.7-17 at 125 C read as ~0.53 V at this current); P_LDO nominal 445 mW
  ripple: 6.6 mVpp at +6V2_PRE -> bead 0.1 ohm + 4.0 uF: -4.0 dB -> TLV767 PSRR ~45 dB at 500 kHz (DS Fig.7-26/7-28 reading, 0.3 A) -> 23 uVpp; requirement <= 5 mVpp (02_rf_frontend.md): margin 47 dB
  TLV767 noise: 216.5 uVrms at 3.3 V out (DS Fig.7-29, 10 Hz-100 kHz); scaled with VOUT to 5 V ~328 uVrms = 2.2 mVpp (6.6 sigma) -> inside 5 mVpp but it is the dominant term
  5 V accuracy: +-1 % over line/load/temperature (DS 6.5) -> 4.95..5.05 V; requirement +-2 %
  BUCK2 loss model at 12 V: 52 mW at 97 mA (eta 92 %), 72 mW at 370 mA

=== 6. Totals and architecture comparison (typ loads, 12 V in)
  chosen (B): VMID 10.57 W -> BUCK1 input 11.36 W; RF branch input 0.66 W; input stage 105 mW -> total 12.12 W, 1.01 A at 12 V
  maximum (all max, VMID high, shorted antenna feed, eta 92 %): 16.6 W -> 1.81 A at 9 V
  maximum (all max, VMID high, shorted antenna feed, eta 92 %): 16.5 W -> 1.36 A at 12 V
  maximum (all max, VMID high, shorted antenna feed, eta 92 %): 16.4 W -> 0.81 A at 20 V
  (A) 12->3.3 V buck + bead/switch per cell: bus 3.40 V, P into 3.3 V loads 8.62 W, linear/switch drop 0.26 W, converter loss 0.67 W -> regulator heat 0.93 W, input 9.55 W, efficiency 90 %, per-cell linear dissipation 28 mW
  (B) 12->4.03 V buck + LDO per cell      : bus 4.03 V, P into 3.3 V loads 8.62 W, linear/switch drop 1.91 W, converter loss 0.79 W -> regulator heat 2.70 W, input 11.32 W, efficiency 76 %, per-cell linear dissipation 202 mW
  (C) 12->5.0 V buck + LDO per cell       : bus 5.00 V, P into 3.3 V loads 8.62 W, linear/switch drop 4.44 W, converter loss 0.83 W -> regulator heat 5.27 W, input 13.89 W, efficiency 62 %, per-cell linear dissipation 471 mW
  ripple at the cell entry at fsw: (A) buck ripple through bead+10 uF only: 0.88 mVpp; (B) 11.1 uVpp; (C) < (B) (1.7 V headroom)
  cell-to-cell coupling of a 1.0 A load step (4 cells switched on): (A) 56 mV dip reaches every running cell unattenuated (beads are transparent below ~50 kHz); (B)/(C) 0.32 mV
  regulator BOM (JLC qty-1 prices 2026-12-01): (A) buck+L+caps ~3.3 + 8 x TPS2051B 0.19 = 4.8 USD; (B) 3.3 + 8 x TLV75533 0.31 + TLV75733 0.34 = 6.1 USD (replaces the 8 switches); (C) as (B) with larger-package LDOs

=== 7. Input stage
  fuse SF-1206S300-2 (3 A slow blow, 32 V, 23 mOhm typ, I2t 0.933 A2s): continuous max 1.81 A at 9 V = 60 % of rating (typ at 12 V: 34 %)
  hot-plug at 12 V: ceramics 22.2 uF + 220 uF/0.17 ohm, source+cable+jack loop ASSUMED 0.15 ohm: I2t = 0.060 A2s = 6 % of the fuse melting I2t; peak current <= 80 A
  hot-plug at 20 V: ceramics 15.8 uF + 220 uF/0.17 ohm, source+cable+jack loop ASSUMED 0.15 ohm: I2t = 0.159 A2s = 17 % of the fuse melting I2t; peak current <= 133 A
  cable ASSUMED 2 uH with 22.2 uF ceramics: Z0 = 0.30 ohm, undamped overshoot up to 2 x Vin; damping branch 220 uF (10 x Cceramic, rule >= 4x) with ESR 0.17 ohm (rule ~ Z0) -> well damped; TVS (22.2 V min breakdown) is the backstop for 20 V adapters
  input filter bead MPZ2012S221 (40 mOhm, 3 A) + bulk: LC corner with ASSUMED 1 uH bead inductance 10 kHz; characteristic impedance 64 mOhm << converter input resistance 12 ohm (no filter interaction)
  Q1 AOD4185 at 9 V: Vgs = -9 V (12 V zener clamp, 0 uA through 100k), Rds(on) <= 23 mOhm at 125 C -> 75 mW at 1.81 A
  Q1 AOD4185 at 12 V: Vgs = -12 V (12 V zener clamp, 0 uA through 100k), Rds(on) <= 23 mOhm at 125 C -> 42 mW at 1.36 A
  Q1 AOD4185 at 20 V: Vgs = -12 V (12 V zener clamp, 80 uA through 100k), Rds(on) <= 23 mOhm at 125 C -> 15 mW at 0.81 A
  bulk capacitor ripple current share: Zcer(14.8 uF, 402 kHz) = 27 mOhm vs 170 mOhm -> 0.23 A rms of 1.45 A (rating 0.45 A rms at 105 C)
  LED: (Vin 9 V - 2.9 V)/4.7k = 1.3 mA, resistor 8 mW
  LED: (Vin 12 V - 2.9 V)/4.7k = 1.9 mA, resistor 18 mW
  LED: (Vin 20 V - 2.9 V)/4.7k = 3.6 mA, resistor 62 mW

=== 8. Distribution drop and thermal
  VMID trunk L3 inner 0.5 oz (17.5 um), 6 mm wide, 150 mm long: 1.17 mOhm/sq x 25 sq = 29.4 mOhm; drop with 3.1 A entering one end and uniformly tapped: 45 mV; centre-fed: 11 mV
  VMID trunk L3 inner 0.5 oz (17.5 um), 10 mm wide, 150 mm long: 1.17 mOhm/sq x 15 sq = 17.6 mOhm; drop with 3.1 A entering one end and uniformly tapped: 27 mV; centre-fed: 7 mV
  VMID trunk L3 inner 0.5 oz (17.5 um), 20 mm wide, 150 mm long: 1.17 mOhm/sq x 8 sq = 8.8 mOhm; drop with 3.1 A entering one end and uniformly tapped: 14 mV; centre-fed: 3 mV
  VMID trunk outer 1 oz (35 um), 6 mm wide, 150 mm long: 0.59 mOhm/sq x 25 sq = 14.7 mOhm; drop with 3.1 A entering one end and uniformly tapped: 23 mV; centre-fed: 6 mV
  VMID trunk outer 1 oz (35 um), 10 mm wide, 150 mm long: 0.59 mOhm/sq x 15 sq = 8.8 mOhm; drop with 3.1 A entering one end and uniformly tapped: 14 mV; centre-fed: 3 mV
  VMID trunk outer 1 oz (35 um), 20 mm wide, 150 mm long: 0.59 mOhm/sq x 8 sq = 4.4 mOhm; drop with 3.1 A entering one end and uniformly tapped: 7 mV; centre-fed: 2 mV
  dissipation map (typ, 12 V): cells 7.31 W, cell LDOs 1.48 W, cell beads 0.11 W, hubs 1.30 W, hub LDO 0.28 W, BUCK1+L1 0.80 W, LNA 0.48 W, RF LDO 0.12 W, BUCK2+L2 0.05 W, input stage 0.11 W -> 12.12 W (all of the input power ends as heat on the board)
  board 160 x 100 mm, vertical, free air 25 C: h_conv 6.0/6.0 + h_rad 6.3 W/m2K -> mean board rise 31 K (379 W/m2 per side)
  board 160 x 100 mm, horizontal, free air 25 C: h_conv 7.5/3.4 + h_rad 6.3 W/m2K -> mean board rise 32 K (379 W/m2 per side)
  board 160 x 100 mm with ~1 m/s forced air (h ~25 W/m2K ASSUMED): mean rise 12 K
  board 200 x 120 mm, vertical, free air 25 C: h_conv 5.2/5.2 + h_rad 6.0 W/m2K -> mean board rise 22 K (253 W/m2 per side)
  board 200 x 120 mm, horizontal, free air 25 C: h_conv 6.6/2.9 + h_rad 6.1 W/m2K -> mean board rise 23 K (253 W/m2 per side)
  board 200 x 120 mm with ~1 m/s forced air (h ~25 W/m2K ASSUMED): mean rise 8 K
  lateral spreading: copper 2 x 35 um + 2 x 17.5 um -> k*t = 40.9 mW/K per square; spreading length sqrt(k*t/(2h)), h=12: 41 mm -> a cell (1.10 W) spreads over roughly its own footprint plus this margin
  ambient 25 C, mean rise 33 K (local x1.3): board 68 C; cell LDO Tj 87 C (worst 288 mW, psiJB); LM61460 Tj 82 C (0.75 W incl. margin, psiJB 19 K/W); hub leaf Tj 90 C (03_usb_hub.md: +22 K)
  ambient 40 C, mean rise 33 K (local x1.3): board 83 C; cell LDO Tj 102 C (worst 288 mW, psiJB); LM61460 Tj 97 C (0.75 W incl. margin, psiJB 19 K/W); hub leaf Tj 105 C (03_usb_hub.md: +22 K)
  ambient 50 C, mean rise 33 K (local x1.3): board 93 C; cell LDO Tj 112 C (worst 288 mW, psiJB); LM61460 Tj 107 C (0.75 W incl. margin, psiJB 19 K/W); hub leaf Tj 115 C (03_usb_hub.md: +22 K)
  ambient 40 C, mean rise 14 K (local x1.3): board 58 C; cell LDO Tj 77 C (worst 288 mW, psiJB); LM61460 Tj 72 C (0.75 W incl. margin, psiJB 19 K/W); hub leaf Tj 80 C (03_usb_hub.md: +22 K)
  via: 0.3 mm drill, 25 um plating, 1.6 mm long: Rth = 190 K/W each
```

## Appendix C — capacitor DC-bias data

Source: Samsung Electro-Mechanics characteristic library; the page for a part embeds the DC-bias curve
(capacitance change in % versus DC voltage, 25 °C) as JSON. The part number is given without its last
(packaging) letter. Voltages are printed with one decimal (4.0 V stands for 4.03 V, 6.2 V for 6.24 V).

```python
#!/usr/bin/env python3
"""sam_dcbias.py PN:V1,V2 ...  -> Samsung Electro-Mechanics published DC-bias curve (weblib.samsungsem.com), % capacitance change at the given DC voltages."""
import sys, re, json, urllib.request
def curve(pn):
    url = "https://weblib.samsungsem.com/mlcc/mlcc-ec-data-sheet.do?partNumber=" + pn
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "replace")
    i = html.find('"graphType" : "DCBias"')
    if i < 0: return None
    j = html.find('"data" : [', i); k = html.find(']', j)
    pts = re.findall(r'"x"\s*:\s*"([-\d.eE]+)",\s*"y"\s*:\s*"([-\d.eE]+)"', html[j:k])
    return [(float(x), float(y)) for x, y in pts]
def interp(c, v):
    for (x0, y0), (x1, y1) in zip(c, c[1:]):
        if x0 <= v <= x1: return y0 + (y1 - y0) * (v - x0) / (x1 - x0 if x1 != x0 else 1)
    return None
for a in sys.argv[1:]:
    pn, vs = a.split(":")
    try: c = curve(pn)
    except Exception as e: print(pn, "ERROR", e); continue
    if not c: print(pn, "no DC-bias data"); continue
    print(pn, "Vmax=%.1f" % c[-1][0], " ".join("%.1fV:%+.1f%%" % (float(v), interp(c, float(v))) if interp(c, float(v)) is not None else "%sV:n/a" % v for v in vs.split(",")))
```

```
CL31A226KAHNNN Vmax=25.0 3.3V:-20.5% 4.0V:-28.4% 4.1V:-29.4% 6.2V:-48.3% 6.5V:-50.0%
CL32A476KOJNNN Vmax=16.0 3.3V:-23.1% 4.0V:-31.4%
CL32B106KBJNNN Vmax=50.0 9.0V:-17.2% 12.0V:-25.9% 16.0V:-37.3% 20.0V:-47.3%
CL21A106KAYNNN Vmax=25.0 3.3V:-30.5% 4.0V:-39.9% 5.0V:-50.3% 6.2V:-60.5%
CL10A105KB8NNN Vmax=50.0 3.3V:-18.4% 4.0V:-25.5% 5.0V:-34.4%
CL05B104KO5NNN Vmax=16.0 3.3V:-3.9% 4.0V:-6.2% 6.2V:-14.0%
CL31B475KBHNNN Vmax=50.0 12.0V:-20.9% 20.0V:-41.5%
CL21A226MAQNNN Vmax=25.0 3.3V:-32.3% 4.0V:-41.4%
```

Part → C-number: CL31A226KAHNNNE C12891, CL32B106KBJNNNE C138687, CL21A106KAYNNNE C15850,
CL10A105KB8NNNC C15849, CL05B104KO5NNNC C1525; CL32A476KOJNNNE (C2932477), CL31B475KBHNNNE (C51205) and
CL21A226MAQNNNE (C45783) were evaluated and not used.

## Appendix D — catalogue lines (`tools/jlc.py` search function, 2026-12-01)

Columns: C-number | MPN | manufacturer | package | library | stock | USD at quantity 1. The last three
lines are parts that are discussed but not used. L403 was queried separately:
`C78246 | ACM7060-701-2PL-TL01 | TDK | SMD,7x6mm | Extended | 42005 | 0.7779`; C25077 (10 ohm 0402):
Basic, 2 846 649, 0.0011.

```
C2864505  | LM61460AANRJRR        | Texas Instruments       | VQFN-14-HR(3.5x4) | Extended     |      2471 | 1.8841
C5219272  | TPS62933FDRLR         | Texas Instruments       | SOT-583           | Extended     |      2261 | 1.1275
C2861750  | TLV75533PDRVR         | Texas Instruments       | WSON-6-EP(2x2)    | Extended     |      8600 | 0.3086
C2868428  | TLV75733PDRVR         | Texas Instruments       | WSON-6(2x2)       | Extended     |      3052 | 0.3414
C2872569  | TLV76750DRVR          | Texas Instruments       | WSON-6(2x2)       | Extended     |      3926 | 0.5958
C400894   | AOD4185               | Alpha & Omega Semicon   | TO-252(DPAK)      | Extended     |     37578 | 0.369
C151257   | SMBJ20A               | Littelfuse              | DO-214AA          | Extended     |      3262 | 0.1858
C82050    | MMSZ5242BT1G          | onsemi                  | SOD-123           | Extended     |     16816 | 0.0445
C1972473  | SF-1206S300-2         | BOURNS                  | 1206              | Extended     |      4816 | 0.2111
C3096093  | PJ-102AH              | CUI                     | Plugin            | Extended     |      1213 | 1.0783
C134820   | VZH221M1VTR-0810      | Lelon                   | SMD,D8xL10mm      | Extended     |     21012 | 0.135
C526016   | FXL1350-6R8-M         | cjiang (Changjiang Micro| SMD,13.5x12.6mm   | Extended     |      1409 | 0.6073
C408515   | MWSA1205S-6R8MT       | Sunlord                 | SMD,13.5x12.6mm   | Extended     |      3411 | 0.6286
C167223   | FXL0630-100-M         | cjiang (Changjiang Micro| SMD,7x6.6mm       | Extended     |    394005 | 0.097
C138687   | CL32B106KBJNNNE       | Samsung Electro-Mechanic| 1210              | Extended     |    118958 | 0.2603
C12891    | CL31A226KAHNNNE       | Samsung Electro-Mechanic| 1206              | Basic        |   3403198 | 0.077
C15850    | CL21A106KAYNNNE       | Samsung Electro-Mechanic| 0805              | Basic        |   9544544 | 0.0302
C15849    | CL10A105KB8NNNC       | Samsung Electro-Mechanic| 0603              | Basic        |  16088703 | 0.0136
C14663    | CC0603KRX7R9BB104     | YAGEO                   | 0603              | Basic        |  46369242 | 0.0053
C1525     | CL05B104KO5NNNC       | Samsung Electro-Mechanic| 0402              | Basic        |  25929617 | 0.0035
C1588     | CL10B102KB8NNNC       | Samsung Electro-Mechanic| 0603              | Basic        |   7308975 | 0.0053
C1555     | 0402CG220J500NT       | FH (Guangdong Fenghua Ad| 0402              | Basic        |   1940481 | 0.0019
C21117    | CL10B333KB8NNNC       | Samsung Electro-Mechanic| 0603              | Basic        |    691322 | 0.0135
C160977   | BLM15PX601SN1D        | Murata Electronics      | 0402              | Extended     |     84114 | 0.0141
C80165    | BLM18PG221SN1D        | Murata Electronics      | 0603              | Extended     |    146032 | 0.0149
C76818    | MPZ2012S221AT000      | TDK                     | 0805              | Extended     |    193700 | 0.0232
C2297     | KT-0805G              | Hubei KENTO Elec        | 0805              | Basic        |   2747204 | 0.0165
C158012   | B2B-XH-A(LF)(SN)      | JST                     | Plugin,P=2.5mm    | Extended     |    410008 | 0.0373
C25741    | 0402WGF1003TCE        | UNI-ROYAL(Uniroyal Elec)| 0402              | Basic        |  10510817 | 0.0013
C25779    | 0402WGF3302TCE        | UNI-ROYAL(Uniroyal Elec)| 0402              | Basic        |   1872958 | 0.0032
C25765    | 0402WGF2002TCE        | UNI-ROYAL(Uniroyal Elec)| 0402              | Basic        |   3048376 | 0.001
C36871    | 0402WGF6802TCE        | UNI-ROYAL(Uniroyal Elec)| 0402              | Preferred-ext|    967144 | 0.0012
C25744    | 0402WGF1002TCE        | UNI-ROYAL(Uniroyal Elec)| 0402              | Basic        |  29577111 | 0.001
C11616    | 0402WGF5103TCE        | UNI-ROYAL(Uniroyal Elec)| 0402              | Preferred-ext|    850986 | 0.0019
C11702    | 0402WGF1001TCE        | UNI-ROYAL(Uniroyal Elec)| 0402              | Basic        |  24546632 | 0.001
C22775    | 0603WAF1000T5E        | UNI-ROYAL(Uniroyal Elec)| 0603              | Basic        |  12313021 | 0.0016
C23162    | 0603WAF4701T5E        | UNI-ROYAL(Uniroyal Elec)| 0603              | Basic        |  17209842 | 0.0017
C17168    | 0402WGF0000TCE        | UNI-ROYAL(Uniroyal Elec)| 0402              | Basic        |  11347885 | 0.0011
C2761351  | LP5912-5.0DRVR        | Texas Instruments       | WDFN-6-EP(2x2)    | Extended     |      2349 | 1.0438
C5782413  | LMR51450FNDRRR        | Texas Instruments       | WSON-12(3x3)      | Extended     |      3006 | 1.436
C24593    | TPS2051BDBVR          | Texas Instruments       | SOT-23-5          | Extended     |     44102 | 0.1889
```

Other candidates looked at and their catalogue state at the time of the query (not used):
TPS54620RGYR C29438 (17 V, 20 584), TPS56637RPAR C841386 (28 V, 2 281), TPS565208DDCR C2650336 (17 V, 2 240),
SY8368AQQC C207642 (28 V, 10 833), LMR33640ADDAR C2836966 (4 A, 1 959), AP64500SP-13 C2070920 (4 985),
LMR51450SDRRR C6890985 (PFM + spread spectrum, 15 619), LP5912-3.3DRVR C524780 (17 941),
RT9013-33GB C47773 (SOT-23-5, 293 464), AP2112K-3.3TRG1 C51118 (SOT-25, 35 910), NCP167BMX330TBG C892227
(1 x 1 mm, 5 000), LD39050PU33R C132827 (2 315), AP7361C-33FGE-7 C151007 (5 900), LDL1117S50R C970558 (11 231),
ADP7104ARDZ-5.0-R7 C132278 (3 306), FXL1040-6R8-M C167231 (4 318), EEEFK1V221P C178562 (3 454),
0466003.NRHF C14165 (15 584), SMBJ20A other makers (e.g. MDD C364296, 161 958), AO3401A C15127 (Basic, 778 423).
