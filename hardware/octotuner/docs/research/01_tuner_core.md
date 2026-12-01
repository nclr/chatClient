# 01 - Tuner cell core (RTL2832U + R820T2/R860), instantiated 8x

Status: research + netlist-grade specification. Date of all catalogue queries: 2026-12-01
(`tools/jlc.py`, LCSC product-detail API). Nothing in this file is taken from memory unless it is
explicitly tagged **UNVERIFIED** or "assumption".

## 0. Executive summary

| Topic | Decision | Confidence |
|---|---|---|
| Tuner part | **R860 (C52043392) primary**, R820T2 (consigned) alternate, same footprint/pinout/driver | pinout of R820T/R820T2: 3-4 sources. R860 itself: vendor statements only (no R860 document exists publicly) |
| Demod | RTL2832U (C5151452), QFN-48 6x6 mm, 0.4 mm pitch | pinout: 4 sources agree on all 49 pads |
| Clock | **One 28.8 MHz crystal per cell, on the tuner** (Xtal_I/Xtal_O). Tuner CLK_Out -> 10 nF -> RTL2832U XI, 1 Mohm XI-XO. No board-level clock distribution. Footprint doubles as a TCXO site (fallback) | topology: Rafael datasheet Fig. 6-1 + one working open design. Crystal ESR margin at 28.8 MHz: **UNVERIFIED** |
| 1.2 V | RTL2832U **internal 3.3->1.2 V switching regulator** (4.7 uH + 22 uF, FB to output, ENSWREG high), per datasheet Fig. 6 | datasheet + working open design; switching frequency not published |
| USB | HSDP/HSDM straight to the hub port, no series parts, no external pull-ups | Realtek app circuit + working open design |
| Reset / straps | No reset pin exists. GPIO1/GPIO5 (clock-select straps) and GPIO2 (ext-I2C strap) left open (internal 75 k pull-downs). No strap resistors | datasheet p.29-32 |
| EEPROM | **Fit** M24C02 (C7562). Not required for enumeration, but gives each of the 8 tuners a unique serial/product string | librtlsdr source + Realtek app circuit |
| LED | Optional "tuner in use" LED on GPIO4 (active low under the mainline Linux driver) | derived from datasheet reset table + driver source; **UNVERIFIED on hardware** |
| Cell supply | one +3V3 entry per cell, **277 mA typ / 330 mA design max**, ripple < 30 mVpp | datasheets + measured-dongle cross-check |
| Shield | Provide a stitched ground fence sized for a 38.1 x 25.4 mm can; **do not** put a can in the JLC BOM (no frame+cover pair in stock) | catalogue search |

Parts per cell: 73 placed + 3 DNP, 27 BOM lines. Everything except the two core ICs is in JLCPCB
stock today (lowest: the crystal, 418 pcs = 52 boards).

### Source keys used below

| Key | Source | Where |
|---|---|---|
| RTK-DS | Realtek RTL2832U datasheet Rev. 1.4 (2010-11-01), 53 pages | `docs/datasheets/RTL2832U_datasheet_v1.4.pdf` (mirror: https://homepages.uni-regensburg.de/%7Eerc24492/SDR/Data_rtl2832u.pdf) |
| RAF-DS | Rafael Micro R820T datasheet, preliminary rev 1.2 (2011-11-30), 26 pages | `docs/datasheets/R820T_datasheet.pdf` (https://www.rtl-sdr.com/wp-content/uploads/2013/04/R820T_datasheet-Non_R-20111130_unlocked1.pdf) |
| RAF-REG | Rafael Micro "R820T2 Register Description", 11 pages | `docs/datasheets/R820T2_Register_Description.pdf` |
| EE | EasyEDA/LCSC symbol + footprint of C5151452 through `easyeda2kicad` (run 2026-12-01) | regenerate with `easyeda2kicad --full --lcsc_id=C5151452` |
| FW | Open KiCad project "RTL-SDR expansion card": complete RTL2832U + R820T2 receiver. Its author reverse-engineered a cheap commercial receiver by desoldering and measuring every part, rebuilt it on a new 2-layer board and reports "it just worked" (commit f19d51c, 2024-02-03, CC-BY-4.0) | repository linked from https://community.frame.work/t/rtl-sdr-expansion-card/37098 ; netlist exported here with `kicad-cli sch export netlist` |
| EM | Open KiCad project "r820t2 breakout" (R820T2 + crystal/TCXO, built; commit c4956ba, 2018-09-30, MIT) | https://github.com/emeb/r820t2 (`r820t2_breakout/r820t2_breakout.net`) |
| AL | Altium project "RTL_mPCIE" (incomplete, symbols reverse-engineered by its author) - used **only** as a pin-number cross-check | https://github.com/2ftg/RTL_mPCIE (`Design/RTL_mPCIE.SchDoc`, parsed with `olefile`) |
| LNX | Linux mainline, fetched 2026-12-01: `drivers/media/usb/dvb-usb-v2/rtl28xxu.c`, `dvb_usb_core.c`, `drivers/media/tuners/r820t.c`, `drivers/media/dvb-frontends/rtl2832_priv.h` | https://raw.githubusercontent.com/torvalds/linux/master/... |
| OSMO | rtl-sdr (librtlsdr) master: `src/librtlsdr.c`, `src/rtl_eeprom.c`, `include/tuner_r82xx.h` | https://raw.githubusercontent.com/osmocom/rtl-sdr/master/... |
| V3-DS | RTL-SDR Blog V3 datasheet (8 pages) | `docs/datasheets/RTL-SDR-Blog-V3-Datasheet.pdf` (https://www.rtl-sdr.com/wp-content/uploads/2018/02/RTL-SDR-Blog-V3-Datasheet.pdf) |

Note: RTK-DS and RAF-DS carry vendor "confidential" watermarks. They are widely mirrored, but they
should not be redistributed with the project (see section 10).

---

## 1. Pin tables

### 1.1 RTL2832U - QFN-48, 6 x 6 mm, 0.40 mm pitch, exposed pad

Pin numbers and names: RTK-DS Fig. 2 (p.4) and Table 1 (p.5-6). Every row was cross-checked against
three further independent pin lists: EE (49 pins), FW (49 pins, hardware built from it works) and AL
(49 pins). **All 49 positions agree in all four sources**; only spellings differ (noted). Type codes
are RTK-DS: I, O, OD, I/OD, Tri, PS, GND.

| Pin | Name (RTK-DS) | Type | Function (RTK-DS) | Connects to in the cell (net) | Sources |
|---|---|---|---|---|---|
| 1 | VIP | I | Differential ADC input +, I path | `ADC_IP` <- C17 <- R6 <- tuner IF_P | DS EE FW AL |
| 2 | VIN | I | Differential ADC input -, I path | `ADC_IN` <- C18 <- R7 <- tuner IF_N | DS EE FW AL |
| 3 | GNDA | GND | Analog front-end ground | `GND` | DS EE FW AL |
| 4 | VQP | I | Differential ADC input +, Q path | **no connect** (no copper beyond the pad) | DS EE FW AL |
| 5 | VQN | I | Differential ADC input -, Q path | **no connect** | DS EE FW AL |
| 6 | VINR | I | Low-speed 7-bit ADC, single-ended (RF level) | no connect (NC in RTK-DS Fig. 9 and FW) | DS EE FW AL |
| 7 | VDDPLL | PS 1.2 V | PLL supply | `+1V2_PLL` (FB5 from +1V2; C37 1 uF, C38 100 nF) | DS EE FW AL |
| 8 | GNDPLL | GND | PLL ground | `GND` | DS EE FW AL |
| 9 | TP_CKO | I/O | ADC test pin for clock input | no connect (NC in RTK-DS Fig. 9 and FW) | DS EE FW AL |
| 10 | XO | O | Crystal oscillator output | `RTL_XO` -> R5 (1 Mohm) only | DS EE("CO") FW AL |
| 11 | XI | I | Crystal oscillator input | `RTL_XI` <- C16 (10 nF) <- tuner CLK_Out; R5 to pin 10 | DS EE FW AL |
| 12 | VDD1 | PS 1.2 V | Digital core supply | `+1V2`, C30 100 nF | DS EE FW AL |
| 13 | AGC_IF | OD (5 V tol.) | IF AGC sigma-delta output | `AGC_OD`: R9 4.7 k pull-up to +3V3_TUN, R10 10 k to tuner IF_AGC | DS EE FW AL |
| 14 | VDD3 | PS 3.3 V | Digital I/O supply | `+3V3_RTL`, C25 100 nF | DS EE FW AL |
| 15 | AGC_RF | OD (5 V tol.) | RF AGC sigma-delta output | no connect (R820T2 has its own RF AGC; NC in FW) | DS EE FW AL |
| 16 | I2C_SCLT | OD (5 V tol.) | Tuner I2C clock (repeater output) | `T_SCL` -> R11 220 R -> tuner SCL | DS EE FW AL |
| 17 | I2C_SDAT | I/OD (5 V tol.) | Tuner I2C data | `T_SDA` -> R12 220 R -> tuner SDA | DS EE("ISC_SDAT") FW AL |
| 18 | I2C_SCL | OD (5 V tol.) | Host/EEPROM I2C clock | `EE_SCL`: U3.6, R15 4.7 k pull-up | DS EE("ISC_SCL") FW AL |
| 19 | I2C_SDA | I/OD (5 V tol.) | Host/EEPROM I2C data | `EE_SDA`: U3.5, R16 4.7 k pull-up | DS EE("ISC_SDA") FW AL |
| 20 | VDD1 | PS 1.2 V | Digital core supply | `+1V2`, C31 100 nF | DS EE FW AL |
| 21 | GPIO7 | Tri | GPIO 7 ("reserved", int. pull-down at reset) | no connect | DS EE FW AL |
| 22 | GPIO6 | Tri | GPIO 6 ("reserved", int. pull-down at reset) | no connect | DS EE FW AL |
| 23 | FB | I | Switching-regulator feedback | `+1V2`, Kelvin-routed from C29 | DS EE FW("1.2V") AL |
| 24 | REG_OUT (Fig. 2/6: SW_VOUT1) | O | Switching-regulator switch node | `SW_LX` -> L4 4.7 uH -> +1V2 | DS EE FW AL |
| 25 | SW_VDD3 | PS 3.3 V | Switching-regulator power input | `+3V3_RTL`, C23 10 uF + C24 100 nF at the pins | DS EE FW AL |
| 26 | SW_VDD3 | PS 3.3 V | Switching-regulator power input | `+3V3_RTL` (same caps) | DS EE FW AL |
| 27 | ENSWREG | I | 3.3 V = regulator on (tied high internally), 0 V = off | `+3V3_RTL` (direct, as FW) | DS EE FW("3.3V") AL |
| 28 | VDD1 | PS 1.2 V | Digital core supply | `+1V2`, C32 100 nF | DS EE FW AL |
| 29 | GPIO5 | Tri | **Power-on strap**: clock-source select, 0 = 28.8 MHz; int. 75 k pull-down | no connect (strap reads 0) | DS EE FW AL |
| 30 | GPIO4 | Tri | "Antenna power control" output | `LED_K` (cathode of D2; optional LED) | DS EE FW AL |
| 31 | GPIO2 | Tri | **Power-on strap**: external-I2C mode, int. pull-down; LED after firmware start | no connect. Never pull high | DS EE FW AL |
| 32 | GPIO1 | Tri | **Power-on strap**: clock-source select, 0 = 28.8 MHz; int. 75 k pull-down | no connect (strap reads 0) | DS EE FW AL |
| 33 | VDD3 | PS 3.3 V | Digital I/O supply | `+3V3_RTL`, C26 100 nF | DS EE FW AL |
| 34 | VDD1 | PS 1.2 V | Digital core supply | `+1V2`, C33 100 nF | DS EE FW AL |
| 35 | M_ERR | O | MPEG error output | no connect | DS EE FW("NC") AL |
| 36 | GPIO3 | Tri | Strap: USB remote wake-up (0 = on), int. pull-up; later tuner-power output | no connect | DS EE FW AL |
| 37 | GPIO0 | Tri | Output at reset ("VDD1 power control") | no connect | DS EE FW AL |
| 38 | IRRC | I | IR receiver input | `IRRC`: R18 10 k pull-up to +3V3_RTL (design choice, see 2.8) | DS EE FW AL |
| 39 | SEGND | GND | Reference ground | `GND` | DS EE FW AL |
| 40 | HSDP | I/O | USB D+ | `USB_DP_n` (cell port) | DS EE FW AL |
| 41 | HSDM | I/O | USB D- | `USB_DM_n` (cell port) | DS EE FW AL |
| 42 | UVDDA | PS 1.2 V | USB analog supply | `+1V2_USB` (FB6; C39 1 uF, C40 100 nF) | DS EE FW AL |
| 43 | VDDA33 | PS 3.3 V | Analog front-end 3.3 V supply | `+3V3_ADC` (FB3; C27 1 uF, C28 100 nF) | DS EE FW AL |
| 44 | VDDA | PS 1.2 V | Analog front-end 1.2 V supply | `+1V2_ADC` (FB4; C34 1 uF, C35 100 nF) | DS EE FW AL |
| 45 | GNDA | GND | Analog front-end ground | `GND` | DS EE FW AL |
| 46 | VCMI | I | ADC reference for AC coupling | `VCMI`: C41 100 nF to GND | DS EE FW("C") AL |
| 47 | VDDA | PS 1.2 V | Analog front-end 1.2 V supply | `+1V2_ADC`, C36 100 nF | DS EE FW AL |
| 48 | R12K | I | "Connects a 10 k ohm resistor to ground" (value changed 12 k -> 10 k in DS rev 1.2) | `R12K`: R17 10 k 1 % to GND | DS EE FW("R") AL |
| 49 (EP) | - (not in Table 1) | GND | Exposed pad. The **only digital/switcher ground return**: Table 1 lists no DGND pin | `GND`, via array | RTK-DS Fig. 9 symbol ("GND", pin 49), EE("EP"), FW, AL |

Disagreements found: none in numbering. One loose secondary document (`RTL2832U_alt.pdf`, a
hobbyist summary) says "pins 11/12 crystal"; RTK-DS, EE, FW and AL all give XO = 10, XI = 11,
VDD1 = 12, so that summary is wrong and is not used.

RTK-DS itself is inconsistent about GPIO reset states (text p.29: "GPIO4 default value 0", register
Table 16: GPO bit 4 resets to 1; GPIO0 text "default 1", table 0). This only affects the optional
LED (section 2.9).

Package (RTK-DS p.45-46): body 6.00 x 6.00, pitch 0.40, lead width b 0.15/0.20/0.25, lead length L
0.30/0.40/0.50, exposed pad D2 = E2 = 4.05/4.30/4.55 mm, height 0.85 nom. KiCad stock footprint
that matches: `Package_DFN_QFN:QFN-48-1EP_6x6mm_P0.4mm_EP4.3x4.3mm` (EE footprint uses EP 4.4 mm
and 0.2 x 1.0 mm lands - also inside the datasheet range).

### 1.2 R820T2 / R860 - QFN-24, 4 x 4 mm, 0.50 mm pitch, exposed pad

Pin numbers and names: RAF-DS Fig. 2-1 and Table 2-1 (p.13-14) - that document is for the **R820T**.
No R820T2 or R860 datasheet could be obtained (LCSC has none for C52043392; the EasyEDA API answers
"Component not found" for C52043392, so the requested EasyEDA cross-check was **not possible** for the
tuner). The R820T2 pinout is confirmed by two independent R820T2 hardware designs: EM and FW, plus
AL. All four sources agree on all 25 pads.

| Pin | Name (RAF-DS) | Dir | Function (RAF-DS) | Connects to in the cell (net) | Sources |
|---|---|---|---|---|---|
| 1 | NC | - | Not connected | no connect | RAF EM FW AL |
| 2 | VCC | PS 3.3 V | Tuner supply | `+3V3_TUN`, C5 100 nF | RAF EM FW AL |
| 3 | LT | O | Loop-through RF output | no connect (driver powers LT down: init value R5 bit 7 = 1, LNX `r820t_init_array`) | RAF EM FW AL |
| 4 | Det1 | passive | Power-detector decoupling | `DET1`: C9 1 uF to GND | RAF EM FW AL |
| 5 | Det2 | passive | Power-detector decoupling | `DET2`: C10 100 nF to GND | RAF EM FW AL |
| 6 | SCL | I | I2C clock | `TUN_SCL`: R11 (220 R from T_SCL), R13 4.7 k pull-up, C20 33 pF | RAF EM FW AL |
| 7 | SDA | I/O | I2C data | `TUN_SDA`: R12 (220 R from T_SDA), R14 4.7 k pull-up, C21 33 pF | RAF EM FW AL |
| 8 | Xtal_I | I | Crystal oscillator input / external clock input (120-3300 mVpp, RAF-DS Table 6-1) | `XTAL_I`: Y1 pad 3, C13 27 pF | RAF EM FW AL |
| 9 | Xtal_O | O | Crystal oscillator output | `XTAL_O`: R3 (0 R) -> `XTAL_Y` -> Y1 pad 1, C14 27 pF | RAF EM FW AL |
| 10 | CLK_Out | O | Clock output for sharing the crystal (about 2 Vpp triangle into 16 pF // 10 Mohm, RAF-DS 6.2) | `TUN_CLK` -> C16 10 nF -> RTL2832U XI | RAF EM FW AL |
| 11 | VCC | PS 3.3 V | Tuner supply; RAF-DS note 8: dedicated supply of the crystal oscillator | `+3V3_TUN`, C6 100 nF directly at the pin | RAF EM FW AL |
| 12 | IF_N | O | IF output - | `IF_N` -> R7 220 R | RAF EM FW AL |
| 13 | IF_P | O | IF output + | `IF_P` -> R6 220 R | RAF EM FW AL |
| 14 | IF_AGC | I | IF VGA gain-control voltage | `TUN_VAGC`: R10 (10 k from AGC_OD), C19 100 nF | RAF EM FW AL |
| 15 | CP | passive | PLL charge pump / loop filter | `CP`: C11 330 pF to GND; R2 1.8 k -> `CP_RC` -> C12 6.8 nF to GND | RAF EM FW AL |
| 16 | GND | GND | Ground | `GND` | RAF EM FW AL |
| 17 | VDD_PLL | passive (O) | "PLL 2 V supply output decoupling" (internal LDO) | `VDD_PLL`: C8 100 nF to GND, nothing else | RAF EM FW AL |
| 18 | VCC | PS 3.3 V | Tuner supply | `+3V3_TUN`, C4 100 nF | RAF EM FW AL |
| 19 | TF2N | passive | Tracking filter | `TF2N`: L3 pad 2 | RAF EM FW AL |
| 20 | TF2P | passive | Tracking filter | `TF2P`: L2 pad 2 | RAF EM FW AL |
| 21 | TF1N | passive | Tracking filter | `TF1N`: L3 pad 1 | RAF EM FW AL |
| 22 | TF1P | passive | Tracking filter | `TF1P`: L2 pad 1 | RAF EM FW AL |
| 23 | VCC | PS 3.3 V | Tuner supply (pin next to RF_IN) | `TUN_VCC23`: R1 5.6 R from +3V3_TUN, C3 10 nF | RAF EM FW AL |
| 24 | RF_In | I | RF input, single-ended 75 ohm reference design | `TUN_RFIN` <- L1 8.2 nH | RAF EM FW AL |
| 25 (EP) | GND ("pin 0" in RAF-DS) | GND | Exposed pad | `GND`, via array | RAF EM FW AL |

Tracking-filter inductor hook-up (which pin pairs share an inductor) was checked separately because a
swap would be silent in ERC: RAF-DS Fig. 4-1 (L2 between pins 22 and 20, L6 between pins 21 and 19),
EM netlist (L102: 22-20, L103: 21-19) and FW netlist (L6: 22-20, L2: 21-19) agree:
**one 150 nH between TF1P and TF2P, one 150 nH between TF1N and TF2N.**

**R860: every row above is UNVERIFIED by an R860-specific document.** It rests on the statements in
section 3 (same silicon, renamed). Treat the R860 pinout as "R820T2 pinout, vendor-asserted".

Package (RAF-DS Fig. 5-1, p.22): body 4.00 x 4.00, pitch 0.50, lead width 0.18/0.25/0.30, lead
length 0.35/0.40/0.45. The drawing lists five exposed-pad options; the boxed row is "114 x 114 mil":
D2 = E2 = 2.60/2.70/2.75 mm. FW (built with an R820T2) uses a 2.7 x 2.7 mm pad. KiCad stock footprint:
`Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.7x2.7mm`. EP size of the R860: **UNVERIFIED**
(no drawing); 2.7 mm land is safe for 2.5-2.75 mm parts.
RAF-DS p.22 note: "Before soldering to system board, R820T need to be baked at 125 C for more than
8 hours" - relevant for consigned/pre-ordered tuner reels (section 5, rule 15).

---

## 2. Cell circuit

### 2.1 Block diagram and cell ports

```
 RF_IN_n (75 ohm) --C1--+--C2--L1--> [24 RF_In]   R820T2 / R860   [13 IF_P]--R6--C17--> [1 VIP]
                        D1 (BAV99)                  U1             [12 IF_N]--R7--C18--> [2 VIN]
                                                                   [14 IF_AGC]<-R10-+-- [13 AGC_IF]   RTL2832U
              Y1 28.8 MHz <-> [8 Xtal_I / 9 Xtal_O]                              R9 pull-up             U2
                                [10 CLK_Out]--C16--------------------------------------> [11 XI] (R5 1M to [10 XO])
                                [6 SCL / 7 SDA] <--R11/R12 (220R)----------------------- [16 SCLT / 17 SDAT]
                                                                    M24C02 U3 <--------- [18 SCL / 19 SDA]
 +3V3 --FB1--> +3V3_TUN (tuner, AGC and I2C pull-ups)               USB_DP_n/USB_DM_n <-- [40 HSDP / 41 HSDM]
 +3V3 --FB2--> +3V3_RTL (VDD3, SW_VDD3, EEPROM, LED) --[25/26]--[24]--L4--> +1V2 --FB4/5/6--> analog 1.2 V
 +3V3 --FB3--> +3V3_ADC (pin 43)
```

Cell ports (what the integrator sees):

| Port | Description |
|---|---|
| `RF_IN_n` | 75 ohm single-ended RF from the distribution network. DC: blocked inside the cell by C1 (no DC path, no bias on the port) |
| `USB_DP_n`, `USB_DM_n` | USB 2.0 HS pair to one hub downstream port, 90 ohm differential |
| `+3V3` | 3.3 V, 277 mA typ / 330 mA design max, ripple < 30 mVpp (RAF-DS Fig. 4-1 note), 3.2-3.4 V at the cell entry |
| `GND` | single solid ground |

There is no clock, reset, enable or I2C port: each cell is electrically self-contained.

Designators below are cell-local. On the board use `100 x cell_number + local` (cell 3: U301, U302 ...).

### 2.2 RF input (cell port -> tuner LNA)

Copied from the manufacturer reference (RAF-DS Fig. 4-1, "RF_IN single ended: 75 ohm", the variant
"NOT add notch filter"), which EM reproduces part for part:

`RF_IN_n -- C1 10 nF -- node RF_A -- C2 330 pF -- L1 8.2 nH -- pin 24`, with D1 (BAV99, both diodes
anti-parallel to ground) on RF_A.

* **DC block**: C1 isolates the port; C2 isolates the clamp node from the DC bias on RF_In.
* **Clamp / ESD**: D1 limits to about +-0.7 V peak = +5 dBm in 75 ohm (calc 8), below the +10 dBm
  maximum input of the tuner (RAF-DS Table 1-2). It is the manufacturer's part and also the
  secondary ESD clamp. The primary ESD device belongs at the F connector (front-end subsystem), not
  in the cell: the cell input is an internal node behind the LNA and splitter.
* **Matching**: L1 = 8.2 nH series is the complete matching network of the reference design; it
  works against the pin capacitance and the <= 3 pF of D1 (2 x 1.5 pF max at 0 V, Nexperia BAV99
  datasheet Table 7, `docs/datasheets/BAV99,215_C2500.pdf`). RAF-DS specifies S11 = -10 dB typ for
  this network (Table 1-2). No further matching is added. RAF-DS Table 7-1 requirements for L1:
  Q >= 8 (>= 10 at 100 MHz), SRF >= 3600 MHz, DCR <= 0.4 ohm -> LQG15HS8N2J02D (Q 8 at 100 MHz,
  SRF 3.7 GHz, 0.24 ohm) meets them.
* Not used from the reference: L3 180 nH / "ANT+5V" (active-antenna feed) and the optional
  L7/C9 notch. FW differs: clamp at the connector, one 10 nF, series inductor of unknown value
  (its schematic says the part could not be measured), so FW is **not** followed here.
* VHF band III and UHF IV/V need no change: the tuner covers 42-1002 MHz (RAF-DS Table 1-2) and
  the network is the one Rafael specifies for that whole range.

### 2.3 IF output -> demodulator ADC

`IF_P (13) -- R6 220 R -- IFP_F -- C17 100 nF -- VIP (1)` and the same for `IF_N (12) -- R7 -- C18 -- VIN (2)`;
R8 is an unpopulated 0402 site across IFP_F/IFN_F.

* Values are RAF-DS Fig. 4-1 "IF interface filter" (R12/R17 220 R, C33/C34 100 nF, R16 "NC");
  EM uses the same; FW uses 100 R + 100 nF. RTK-DS requires only "an external AC coupling
  capacitor" (section 8.2) and shows VCMI decoupled to ground.
* Tuner IF output: 1 Vpp typ, 2 Vpp max, differential 2 k // 5 pF source (RAF-DS Table 1-2).
  RTL2832U ADC input: "1 Vp-pk differential" (RTK-DS Fig. 3). The ADC input impedance is not
  published, so the corner frequencies are bounded rather than fixed (calc 6): high-pass below
  1.3 kHz for any input resistance >= 1 k, low-pass above 72 MHz for <= 10 pF. Wanted IF band for
  8 MHz DVB-T is 4.57 +- 3.8 MHz (LNX `r820t.c`: `if_khz = 4570`).
* No extra anti-alias filter: channel filtering is inside the tuner. R8 exists so a shunt R (swing
  reduction) or C can be fitted after measurement without a re-spin.
* The Q-path inputs (pins 4, 5) stay open, as in FW. The low-IF tuner uses the I path only.

### 2.4 Tuner control: I2C and AGC

**I2C** (RTK-DS 8.3, RAF-DS Fig. 4-1): RTL2832U pins 16/17 are open-drain repeater outputs that are
silent unless the driver opens the gate (LNX `req_gate_open`), which keeps bus edges away from the
tuner during reception. Network: 220 R series (R11, R12), 4.7 k pull-ups on the tuner side to
+3V3_TUN (R13, R14), 33 pF to ground at the tuner pins (C20, C21). RAF-DS uses 39 pF, EM 27 pF, FW
none; 33 pF is used because it is a JLC Basic part. Rise time 171 ns, low level raised by 154 mV
(calc 5). Tuner address 0x1A (7-bit), 100-400 kHz (RAF-REG p.2); RTL2832U two-wire limits
50-300 kHz (RTK-DS Table 37).

**IF AGC**: pin 13 is an open-drain sigma-delta output that "needs an external RC low-pass and
pull-high resistor" (RTK-DS 8.1). R9 4.7 k pull-up to +3V3_TUN, R10 10 k series, C19 100 nF at the
tuner pin. These are the FW values (taken from a commercial R820T2 receiver); RAF-DS shows 10 k +
100 nF, RTK-DS Fig. 9 shows 1 k / 10 k / 10 nF. Control range 0.23-3.3 V for 10-100 % duty covers
the 0.6-2.5 V the tuner VGA needs (calc 4, RAF-DS 4.4). The driver sets normal polarity
(LNX `rtl2832_tuner_init_r820t`: `DVBT_POLAR_IF_AGC = 0`). RF AGC is internal to the tuner; pin 15
is unused.

### 2.5 Clocking at 28.8 MHz - decision

**Decision: one crystal per cell, connected to the tuner; the tuner's CLK_Out drives the RTL2832U.**

Where the crystal sits and how the clock is passed:

* Rafael documents exactly this as "share crystal" (RAF-DS 6.3, Fig. 6-1): crystal on the tuner,
  `CLK_Out -> C3 (10 nF) -> demodulator XTALI`, optional ">100 k" across the demodulator's XI/XO.
* FW (working hardware cloned from a commercial TCXO receiver) does the same with a TCXO:
  `TCXO -> Xtal_I`, `CLK_Out -> 100 nF -> RTL2832U XI`, 1 Mohm from XI to XO.
* The alternative (crystal on the RTL2832U as in RTK-DS Fig. 9, tuner fed from XO) has no R820T-based
  reference that could be obtained. It would also hand the tuner PLL a second-hand reference, whereas
  the tuner's phase-noise figures are specified with its own oscillator.
* CLK_Out is enabled without any I2C traffic. Evidence: in FW the RTL2832U has no other clock source
  and must already run to enumerate on USB; the driver's init and standby values for R15 are both
  0x68, i.e. CLK_OUT_ENB = 0 = "clk output on" (RAF-REG p.9, LNX `r820t_init_array` and
  `r820t_standby`). So the clock survives tuner standby.
* The Linux driver selects "no internal load capacitance, high drive" for this chip
  (LNX `r820t_imr_callibrate`: `xtal_cap_sel = XTAL_HIGH_CAP_0P` for CHIP_R820T; register R16
  CAPX = 00, RAF-REG p.9). The external capacitors therefore set the load.

Crystal versus one shared TCXO with fan-out:

| Criterion | Crystal per cell (chosen) | One TCXO + 1:8 buffer |
|---|---|---|
| Phase noise | Tuner figures (-91/-98/-109 dBc/Hz at 1/10/100 kHz, RAF-DS Table 1-2) are specified with a crystal on the tuner. DVB-T needs nothing better | TCXO -135 dBc/Hz at 1 kHz (C52954961 datasheet, 19.2 MHz example); the tuner PLL still dominates. No benefit for DVB-T |
| Spurs | 28.8 MHz nets stay inside each cell (< 10 mm). Harmonics 17..29 fall at 489.6 ... 835.2 MHz and harmonic 7 at 201.6 MHz in both options. Eight slightly different crystals give eight narrow lines within about +-65 kHz instead of one | Adds eight clock traces across the board, next to an LNA that feeds all tuners. Same in-band harmonics, larger radiating structure |
| Frequency accuracy | +-75 ppm worst case = 65 kHz at 862 MHz (calc 3). RTL2832U accepts a +-100 ppm crystal and recovers +-800 kHz carrier offset (RTK-DS p.2) | +-2 ppm. Irrelevant for DVB-T |
| Robustness | A dead crystal loses one tuner | Single point of failure for all eight |
| Cost per board | 8 x (0.077 + 2 x 0.002) = 0.65 USD | 1.64 USD + buffer + passives; similar |
| JLC stock | C3034369: 418 (52 boards). Alternates: C2149114 (10 pF, 165), C2149117 (18 pF, 30) | C52954961: 239 |
| Risk | Start-up margin of the tuner oscillator with a 3225 crystal at 28.8 MHz is not documented (below) | Clock integrity over eight long nets |

The shared TCXO is rejected for this product (DVB-T, not coherent SDR). It would only be justified
if coherent multi-channel operation became a requirement.

Crystal: HCI XC32M4-28.800-F18JJHPL (C3034369), 3.2 x 2.5 mm, CL 18 pF, +-30/+-30 ppm, -20..+70 C.
Pads 1 and 3 = crystal, 2 and 4 = lid (datasheet drawing; EE symbol of C3034369 agrees).
Load capacitors: C13 = C14 = 27 pF gives CL 16.5-18.5 pF for 3-5 pF stray (calc 3) and is the value
both RAF-DS (27 pF) and EM (27 pF with a 28.8 MHz crystal) use.

**Open point (UNVERIFIED): oscillator margin.** RAF-DS specifies the crystal for 16 MHz only
(ESR <= 50 ohm, CL 16 pF) and says "contact Rafael" for 28.8 MHz. RTK-DS asks for ESR <= 30 ohm, but
that is for a crystal on the RTL2832U. The catalogue lists C3034369 at 40 ohm; its family datasheet
says "< 60 ohm" for 19-30 MHz. EM (built hardware) runs a 28.8 MHz crystal with 2 x 27 pF directly on
the tuner, but in HC-49 size; HC-49 parts are listed with lower ESR (30 ohm for C443561 and C18213347,
both through-hole) than any 3225 part in stock. Therefore:

* The crystal site doubles as a **TCXO site** with three option parts (R3, R4, C15). TCXO
  C52954961 (HCI 8132S, 3225, 3.3 V, clipped sine 0.8 Vpp min, +-1 ppm, 2 mA) has pad 1 = GND/NC,
  2 = GND, 3 = output, 4 = VCC. Its 0.8 Vpp is inside the 120-3300 mVpp the tuner accepts on Xtal_I
  (RAF-DS Table 6-1), and FW connects a TCXO to Xtal_I directly.

  | Build | Y1 | C13, C14 | R3 (Xtal_O link) | R4 (pad 4 to +3V3_TUN) | C15 |
  |---|---|---|---|---|---|
  | Crystal (default) | C3034369 | 27 pF | 0 R fitted | **DNP** (pad 4 is tied to the grounded lid: fitting R4 shorts 3.3 V) | DNP |
  | TCXO (fallback) | C52954961 | DNP | DNP | 0 R fitted | 100 nF |

* Prototype test before volume: add series resistance at R3 until the oscillator stops; require
  at least 5 x ESR of margin at 3.0 V and -20 C. If it fails, switch the BOM to the TCXO build.

### 2.6 Supplies, internal regulator, decoupling, isolation

Rails (RTK-DS Table 1, Table 36; RAF-DS Table 1-1):

| Rail | Voltage | Pins | Source | Parts |
|---|---|---|---|---|
| `+3V3` | 3.0-3.6 V (use 3.3 V +-3 %) | cell entry | board | star point for FB1, FB2, FB3 |
| `+3V3_TUN` | 3.3 V | U1: 2, 11, 18, (23 through R1); pull-ups R9, R13, R14 | FB1 | C7 10 uF bulk; 100 nF at pins 2, 11, 18; R1 5.6 R + C3 10 nF at pin 23 |
| `+3V3_RTL` | 3.3 V | U2: 14, 33 (VDD3), 25, 26 (SW_VDD3), 27 (ENSWREG); U3; R15, R16, R18, R19 | FB2 | C23 10 uF + C24 100 nF at 25/26; 100 nF at 14 and 33; C22 at U3 |
| `+3V3_ADC` | 3.3 V | U2: 43 (VDDA33) | FB3 | C27 1 uF + C28 100 nF |
| `+1V2` | 1.2 V (1.1-1.35 V) | U2: 12, 20, 28, 34 (VDD1), 23 (FB) | internal switcher: pin 24 -> L4 | C29 22 uF; 100 nF at each VDD1 pin |
| `+1V2_ADC` | 1.2 V | U2: 44, 47 (VDDA) | FB4 | C34 1 uF, 100 nF at each pin |
| `+1V2_PLL` | 1.2 V | U2: 7 (VDDPLL) | FB5 | C37 1 uF + C38 100 nF |
| `+1V2_USB` | 1.2 V | U2: 42 (UVDDA) | FB6 | C39 1 uF + C40 100 nF |
| `VDD_PLL` (tuner) | about 2 V, internal LDO output | U1: 17 | internal | C8 100 nF only; never load it |

Internal regulator (RTK-DS 8.4, Fig. 6): input 10 uF + 0.1 uF "close to pin, trace wide"; pin 24 ->
4.7 uH -> 22 uF "close to pin, trace wide"; FB (pin 23) to the 1.2 V output, routed "away from noisy
components"; ENSWREG "default 3.3 V, tie high internally". FW uses 4.7 uH + 47 uF with ENSWREG tied to
3.3 V. Evidence that commercial receivers really run on this regulator: with a linear 1.2 V supply the
3.3 V current would be 387 mA, but 270-280 mA is measured (V3-DS; calc 1), which implies a switcher
at 79-88 % efficiency.
The switching frequency is **not published**: L4 is sized for the whole plausible range (calc 2:
peak 364 mA at 0.5 MHz; chosen part saturates at 1.09 A). L4 is a magnetically shielded type because
eight of these sit near eight tuners.

RTK-DS Fig. 9 differs from RTK-DS Fig. 6: 10 uH + 10 uF, and a 0 R from ENSWREG to ground, which read
literally disables the regulator (the figure also has a VDD1_2 port). That figure is ambiguous;
Fig. 6 plus FW are followed. A footprint to disable the regulator
is deliberately not provided; see question Q2.

Isolation between domains (ferrite, one part type, BLM15PX601SN1D, 600 ohm at 100 MHz, 0.23 ohm, 900 mA):

* FB1: tuner 3.3 V. Not in RAF-DS (which only demands < 30 mVpp ripple) - added because eight cells
  share one rail. Drop 45 mV at 195 mA (calc 7).
* FB2: all RTL2832U 3.3 V digital and switcher input (RTK-DS Fig. 9 "L4 bead" on the regulator
  input; FW "L1"). Keeps switcher input ripple off the shared rail.
* FB3: VDDA33 (FW "L12"; RTK-DS has a separate VDDA3 port). Taken from the cell entry, not from
  +3V3_RTL.
* FB4/FB5/FB6: VDDA, VDDPLL, UVDDA from +1V2 (RTK-DS Fig. 9 L5/L6/L7 with 2.2 uF + 0.1 uF each;
  FW uses bead + 100 nF). Here 1 uF + 100 nF: 1 uF is a Basic part and still gives a 159 kHz
  corner with the bead.
* Bead + 10 uF resonance: 50 kHz, Q 1.4 (calc 7) - benign.

Decoupling rule: one capacitor per supply pin as listed in 2.10, each within 1.5 mm of its pin,
"so that the power goes through the capacitor before it reaches the via" (RAF-DS 4.2 note 13).

### 2.7 USB

HSDP (40) and HSDM (41) go straight to the hub downstream port. **No series resistors, no external
pull-up or pull-down, no ESD array, no common-mode choke** in the cell: RTK-DS Fig. 9 wires both pins
directly to the USB connector, FW does the same, and the device "passes USB-IF certification"
(RTK-DS p.2). The integrated termination/pull-up is inferred from these designs, not stated in RTK-DS.
The link is board-internal (hub to demodulator), so connector-grade ESD protection is not needed.
The RTL2832U has no VBUS pin.

System note for the hub subsystem: one full DVB-T multiplex is 19.9-31.7 Mbit/s, so eight are
159-253 Mbit/s on one high-speed upstream link (calc 11). The driver supports the chip's hardware PID
filter (LNX: `pid_filter_count = 32`), which host software can use to reduce this.

### 2.8 Reset, strapping pins, unused pins

* **Reset**: the RTL2832U has no reset pin (RTK-DS Table 1). Power-on reset is internal; the only
  hardware recovery is removing 3.3 V. Neither datasheet specifies supply sequencing. See Q3.
* **Straps** (RTK-DS 10.2, p.29-32): GPIO1 and GPIO5 are latched at power-on to select the clock
  source and must read 0 for 28.8 MHz; GPIO2 selects "external I2C mode" and must read 0. All three
  have 75 k internal pull-downs at reset (GP_CFG0/GP_CFG1 reset values). They are left open, as in FW
  and RTK-DS Fig. 9. Nothing may ever pull them high: an LED from 3.3 V to GPIO2 would change the
  strap. GPIO3 (remote-wakeup strap, internal pull-up) is left open.
* **Unused GPIO0, 3, 6, 7; M_ERR; AGC_RF; TP_CKO; VINR; VQP/VQN**: open, pad only, no stubs, no
  test points (they would be antennas next to the tuner).
* **IRRC (38)**: R18 10 k to +3V3_RTL. The references leave it open; the pull-up gives the idle
  level of an IR receiver so the mainline driver's IR polling (200 ms interval, LNX
  `rtl2832u_get_rc_config`) never sees noise. Necessity **UNVERIFIED**; it cannot harm (pure input).
  Host side: `options dvb_usb_rtl28xxu disable_rc=1` removes the polling altogether.
* **Tuner**: pin 1 (NC) and pin 3 (LT) open.

### 2.9 EEPROM and LED

**EEPROM: optional for function, recommended to fit.**

* Without it the RTL2832U enumerates with built-in defaults: VID 0x0BDA, PID 0x2832, IR disabled
  (OSMO `rtl_eeprom.c`, configuration "Realtek default (as without EEPROM)"). 0x0BDA:0x2832 is in the
  Linux `rtl28xxu_id_table` and in the librtlsdr device list, so DVB-T works with no EEPROM.
* With it (I2C address 0xA0, 256 bytes, header 0x28 0x32; OSMO `librtlsdr.c` `EEPROM_ADDR`) vendor
  ID, product ID, manufacturer/product strings, serial number and the IR and remote-wakeup flags are
  configurable ("Configurable vendor information via external EEPROM", RTK-DS p.2).
* Why fit it on this product: eight identical devices otherwise differ only by hub port number. A
  serial per tuner gives stable `/dev/dvb` naming through udev and lets host software address a
  specific tuner. Cost 8 x 0.125 USD.
* Part and circuit are those of RTK-DS Fig. 9 and FW: M24C02-W in SO-8, E0-E2 and VSS to ground,
  4.7 k pull-ups, WC to ground (writable - the only programming path is over USB with `rtl_eeprom`).
* R15/R16 stay fitted even if U3 is ever dropped, so the boot-time probe sees a clean NACK.
* Production step: JLC mounts blank EEPROMs; all eight tuners first appear with identical defaults
  and are programmed by device index after assembly. A blank (0xFF) EEPROM has no valid header;
  that the chip then falls back to defaults is expected but **UNVERIFIED**.

**LED: optional, on GPIO4, active low.** `+3V3_RTL -> R19 1 k -> D2 anode; D2 cathode -> GPIO4`,
about 1.2 mA (pin rated 8 mA, RTK-DS Table 36).

* GPIO4 is a driven output from reset (GPOE bit 4 = 1, GPD bit 4 = 0; RTK-DS Tables 18/19) and is not
  a strap.
* The mainline driver writes GPIO4 = 0 in `rtl2832u_power_ctrl(on)` and GPIO4 = 1 in `(off)`;
  `dvb_usb_core.c` calls these when a frontend is opened and when it goes to sleep. So the LED shows
  "this tuner is in use".
* **UNVERIFIED on hardware**; before the driver loads the LED state follows the (self-contradictory)
  datasheet reset value. If the judge prefers certainty over information, replace it by a plain
  power LED or delete D2/R19: nothing else depends on them.
* GPIO2 ("LED control after 8051 firmware runs") is not used: its behaviour under the Linux driver
  is undocumented, and it is a strap pin.

### 2.10 Netlist-grade component table (one cell)

Stock and library class are from `tools/jlc.py` on 2026-12-01. "Basic" = no feeder fee,
"Pref" = preferred extended, "Ext" = extended. Pin numbering of two-terminal parts is arbitrary
unless stated. IC pin-to-net assignments are in section 1.

Integrated circuits and crystal:

| Ref | Part | Package | LCSC | Class | Stock | Nets |
|---|---|---|---|---|---|---|
| U1 | R860 (alt. R820T2) | QFN-24 4x4, EP 2.7 | C52043392 | Ext | **0** | table 1.2 |
| U2 | RTL2832U | QFN-48 6x6, EP 4.3 | C5151452 | Ext | **0** (flag: "no longer manufactured") | table 1.1 |
| U3 | M24C02-WMN6TP, 2 kbit I2C EEPROM | SOIC-8 | C7562 | Pref | 219874 | 1 E0, 2 E1, 3 E2, 4 VSS, 7 WC -> GND; 5 SDA -> EE_SDA; 6 SCL -> EE_SCL; 8 VCC -> +3V3_RTL (pinout: ST datasheet Fig. 2, RTK-DS Fig. 9, FW) |
| Y1 | XC32M4-28.800-F18JJHPL, 28.8 MHz, CL 18 pF, +-30 ppm | SMD3225-4P | C3034369 | Ext | 418 | 3 -> XTAL_I; 1 -> XTAL_Y; 2 -> GND; 4 -> Y_P4 |

Inductors, beads, diodes:

| Ref | Value / part | Package | LCSC | Class | Stock | Pin 1 net | Pin 2 net | Note |
|---|---|---|---|---|---|---|---|---|
| L1 | 8.2 nH +-5 %, LQG15HS8N2J02D | 0402 | C98003 | Ext | 120153 | RF_B | TUN_RFIN | RAF-DS L9 |
| L2 | 150 nH +-2 %, LQW18ANR15G00D (DCR 1.5 R, wire-wound) | 0603 | C113131 | Ext | 19612 | TF1P | TF2P | RAF-DS L2/L6 spec: Q >= 8, SRF >= 550 MHz, DCR <= 3.2 R |
| L3 | 150 nH +-2 %, LQW18ANR15G00D | 0603 | C113131 | Ext | 19612 | TF1N | TF2N | |
| L4 | 4.7 uH +-20 %, SWPA3015S4R7MT, shielded, Isat 1.09 A, 0.163 R | 3x3x1.5 mm | C19398 | Ext | 25581 | SW_LX | +1V2 | RTK-DS Fig. 6 |
| FB1 | BLM15PX601SN1D, 600 R at 100 MHz, 0.23 R, 900 mA | 0402 | C160977 | Ext | 84114 | +3V3 | +3V3_TUN | |
| FB2 | same | 0402 | C160977 | Ext | - | +3V3 | +3V3_RTL | |
| FB3 | same | 0402 | C160977 | Ext | - | +3V3 | +3V3_ADC | |
| FB4 | same | 0402 | C160977 | Ext | - | +1V2 | +1V2_ADC | |
| FB5 | same | 0402 | C160977 | Ext | - | +1V2 | +1V2_PLL | |
| FB6 | same | 0402 | C160977 | Ext | - | +1V2 | +1V2_USB | |
| D1 | BAV99,215 dual switching diode | SOT-23 | C2500 | Basic | 1660595 | pins 1 (A1) and 2 (K2) -> GND | pin 3 (K1/A2) -> RF_A | pinning: Nexperia datasheet Table 2; same hook-up in EM and FW |
| D2 | KT-0603R red LED | 0603 | C2286 | Basic | 8191447 | A -> LED_A | K -> LED_K | optional |

Capacitors (0402 unless noted; X7R +-10 % or C0G +-5 % as listed):

| Ref | Value | Dielectric / V | LCSC | Class | Stock | Net A | Net B | Function |
|---|---|---|---|---|---|---|---|---|
| C1 | 10 nF | X7R 50 V | C15195 | Basic | 3524748 | RF_IN_n | RF_A | RF DC block (RAF-DS C12) |
| C2 | 330 pF | C0G 50 V | C13533 | Pref | 200454 | RF_A | RF_B | RF DC block (RAF-DS C13) |
| C3 | 10 nF | X7R 50 V | C15195 | Basic | - | TUN_VCC23 | GND | pin 23 |
| C4 | 100 nF | X7R 16 V | C1525 | Basic | 25937442 | +3V3_TUN | GND | pin 18 |
| C5 | 100 nF | X7R 16 V | C1525 | Basic | - | +3V3_TUN | GND | pin 2 |
| C6 | 100 nF | X7R 16 V | C1525 | Basic | - | +3V3_TUN | GND | pin 11 (oscillator supply) |
| C7 | 10 uF, 0603 | X5R 10 V | C19702 | Basic | 11842932 | +3V3_TUN | GND | bulk after FB1 |
| C8 | 100 nF | X7R 16 V | C1525 | Basic | - | VDD_PLL | GND | pin 17 |
| C9 | 1 uF | X5R 25 V | C52923 | Basic | 10418710 | DET1 | GND | pin 4 |
| C10 | 100 nF | X7R 16 V | C1525 | Basic | - | DET2 | GND | pin 5 |
| C11 | 330 pF | C0G 50 V | C13533 | Pref | - | CP | GND | loop filter |
| C12 | 6.8 nF | X7R 50 V | C1542 | Pref | 130822 | CP_RC | GND | loop filter |
| C13 | 27 pF | C0G 50 V | C1557 | Pref | 644877 | XTAL_I | GND | crystal load |
| C14 | 27 pF | C0G 50 V | C1557 | Pref | - | XTAL_Y | GND | crystal load |
| C15 | 100 nF **DNP** | X7R 16 V | C1525 | Basic | - | Y_P4 | GND | TCXO build only |
| C16 | 10 nF | X7R 50 V | C15195 | Basic | - | TUN_CLK | RTL_XI | clock coupling (RAF-DS Fig. 6-1 C3) |
| C17 | 100 nF | X7R 16 V | C1525 | Basic | - | IFP_F | ADC_IP | IF coupling |
| C18 | 100 nF | X7R 16 V | C1525 | Basic | - | IFN_F | ADC_IN | IF coupling |
| C19 | 100 nF | X7R 16 V | C1525 | Basic | - | TUN_VAGC | GND | AGC filter |
| C20 | 33 pF | C0G 50 V | C1562 | Basic | 1523682 | TUN_SCL | GND | I2C edge filter |
| C21 | 33 pF | C0G 50 V | C1562 | Basic | - | TUN_SDA | GND | I2C edge filter |
| C22 | 100 nF | X7R 16 V | C1525 | Basic | - | +3V3_RTL | GND | U3 pin 8 |
| C23 | 10 uF, 0603 | X5R 10 V | C19702 | Basic | - | +3V3_RTL | GND | switcher input, at pins 25/26 |
| C24 | 100 nF | X7R 16 V | C1525 | Basic | - | +3V3_RTL | GND | pins 25/26 |
| C25 | 100 nF | X7R 16 V | C1525 | Basic | - | +3V3_RTL | GND | pin 14 |
| C26 | 100 nF | X7R 16 V | C1525 | Basic | - | +3V3_RTL | GND | pin 33 |
| C27 | 1 uF | X5R 25 V | C52923 | Basic | - | +3V3_ADC | GND | pin 43 |
| C28 | 100 nF | X7R 16 V | C1525 | Basic | - | +3V3_ADC | GND | pin 43 |
| C29 | 22 uF, 0805 | X5R 25 V +-20 % | C45783 | Basic | 4155732 | +1V2 | GND | switcher output, at L4 |
| C30 | 100 nF | X7R 16 V | C1525 | Basic | - | +1V2 | GND | pin 12 |
| C31 | 100 nF | X7R 16 V | C1525 | Basic | - | +1V2 | GND | pin 20 |
| C32 | 100 nF | X7R 16 V | C1525 | Basic | - | +1V2 | GND | pin 28 |
| C33 | 100 nF | X7R 16 V | C1525 | Basic | - | +1V2 | GND | pin 34 |
| C34 | 1 uF | X5R 25 V | C52923 | Basic | - | +1V2_ADC | GND | after FB4 |
| C35 | 100 nF | X7R 16 V | C1525 | Basic | - | +1V2_ADC | GND | pin 44 |
| C36 | 100 nF | X7R 16 V | C1525 | Basic | - | +1V2_ADC | GND | pin 47 |
| C37 | 1 uF | X5R 25 V | C52923 | Basic | - | +1V2_PLL | GND | after FB5 |
| C38 | 100 nF | X7R 16 V | C1525 | Basic | - | +1V2_PLL | GND | pin 7 |
| C39 | 1 uF | X5R 25 V | C52923 | Basic | - | +1V2_USB | GND | after FB6 |
| C40 | 100 nF | X7R 16 V | C1525 | Basic | - | +1V2_USB | GND | pin 42 |
| C41 | 100 nF | X7R 16 V | C1525 | Basic | - | VCMI | GND | pin 46 |

Resistors (0402, 1 %, thick film):

| Ref | Value | LCSC | Class | Stock | Net A | Net B | Function |
|---|---|---|---|---|---|---|---|
| R1 | 5.6 R | C2998082 | Ext | 78172 | +3V3_TUN | TUN_VCC23 | pin-23 supply filter (FW: about 5.6 R measured; EM: 10 R; RAF-DS: none) |
| R2 | 1.8 k | C25871 | Ext | 279634 | CP | CP_RC | PLL loop filter (RAF-DS R8) |
| R3 | 0 R | C17168 | Basic | 11341010 | XTAL_Y | XTAL_O | crystal build: fitted. TCXO build: DNP |
| R4 | 0 R **DNP** | C17168 | Basic | - | +3V3_TUN | Y_P4 | TCXO build only. Never fit together with a crystal |
| R5 | 1 M | C26083 | Basic | 2916217 | RTL_XI | RTL_XO | bias for the RTL2832U clock input |
| R6 | 220 R | C25091 | Basic | 1356253 | IF_P | IFP_F | IF series |
| R7 | 220 R | C25091 | Basic | - | IF_N | IFN_F | IF series |
| R8 | **DNP** (0402 site) | - | - | - | IFP_F | IFN_F | tuning option (RAF-DS R16 "NC") |
| R9 | 4.7 k | C25900 | Basic | 11386496 | +3V3_TUN | AGC_OD | AGC pull-up |
| R10 | 10 k | C25744 | Basic | 29683202 | AGC_OD | TUN_VAGC | AGC filter |
| R11 | 220 R | C25091 | Basic | - | T_SCL | TUN_SCL | I2C series |
| R12 | 220 R | C25091 | Basic | - | T_SDA | TUN_SDA | I2C series |
| R13 | 4.7 k | C25900 | Basic | - | +3V3_TUN | TUN_SCL | pull-up |
| R14 | 4.7 k | C25900 | Basic | - | +3V3_TUN | TUN_SDA | pull-up |
| R15 | 4.7 k | C25900 | Basic | - | +3V3_RTL | EE_SCL | pull-up |
| R16 | 4.7 k | C25900 | Basic | - | +3V3_RTL | EE_SDA | pull-up |
| R17 | 10 k | C25744 | Basic | - | R12K | GND | ADC reference resistor, pin 48 |
| R18 | 10 k | C25744 | Basic | - | +3V3_RTL | IRRC | IR input idle level |
| R19 | 1 k | C11702 | Basic | 24524423 | +3V3_RTL | LED_A | LED current, optional |

Fallback part (not in the default BOM): TCXO 8132S-Y28.800NN33DT, C52954961, Ext, stock 239, 1.64 USD.

Quantities per board (8 cells): 100 nF x 176 (+8 DNP), 1 uF x 40, 10 nF x 24, 10 uF x 16, 22 uF x 8,
27 pF x 16, 33 pF x 16, 330 pF x 16, 6.8 nF x 8, beads x 48, 150 nH x 16, 8.2 nH x 8, 4.7 uH x 8,
4.7 k x 40, 10 k x 24, 220 R x 32, others x 8.

ERC notes for whoever draws the symbols: VDD_PLL (U1.17) is a regulator *output*; +1V2 is driven
only through L4 (needs a PWR_FLAG); the thirteen open RTL2832U pins (4, 5, 6, 9, 15, 21, 22, 29, 31, 32, 35, 36, 37) and the two open
tuner pins (1, 3) need no-connect flags; `Y_P4` and `IFP_F/IFN_F` carry DNP parts only.

---

## 3. Is the R860 a drop-in for the R820T2?

| Question | Finding | Evidence |
|---|---|---|
| Same silicon? | Stated to be identical, renamed | rtl-sdr.com, 2021-01-08 (https://www.rtl-sdr.com/the-r860-will-replace-the-r820t2-same-chip-different-name/): "there is no change in terms of silicon or performance between the R820T2 and the R860. It is just a change in name signifying a minor change in the manufacturing chain"; "In the future all R820T2 RTL-SDRs will transition to the R860". The same article quotes a second receiver vendor: "The R860 tuners were tested ... with identical performance" |
| Footprint / pinout | Same board, same position, in commercial production | Same article: buyers of the existing receivers are told to expect "R860 markings on future dongles", i.e. the same product continues with the new marking. A commenter in the FW thread says (paraphrased) that the R860 is electrically the same chip. JLC lists both as QFN-24. No R860 drawing exists publicly: **UNVERIFIED by document** |
| Register map | Same driver, no R860-specific code anywhere | `grep -i r860` over LNX `r820t.c`, `rtl28xxu.c`, `rtl2832.c` and OSMO sources: no match. The only register document is RAF-REG (R820T2) |
| Chip ID seen by Linux | Register 0x00 reads **0x96**, sent LSB first, so the host sees **0x69**; I2C address 0x1A (0x34 write / 0x35 read) | RAF-REG p.4 ("data of register 0 (0x96) is fixed as reference check point"); LNX `rtl2832u_read_config`: `req_r820t = {0x0034, CMD_I2C_RD, 1, buf}` and `buf[0] == 0x69` -> `TUNER_RTL2832_R820T`, `tuner_name = "R820T"`; OSMO `R82XX_CHECK_VAL 0x69`. The kernel log will say "R820T" whichever of the three chips is fitted. For the R860 this value is inferred (it must be 0x69, or R860-based receivers would not work with unmodified drivers); not read from an R860 document |
| Supply current | Assumed equal to the R820T figures | no R820T2/R860 DC table exists publicly: **UNVERIFIED** |

**Primary BOM part: R860 (C52043392).** It is the name under which the chip is produced now, and it
is a real JLCPCB catalogue entry (orderable through pre-order / global sourcing once stock exists),
whereas R820T2 exists only as a private consigned placeholder (C9900028231). R820T2 is the approved
alternate with no circuit change; the older R820T also fits the same footprint and driver.

Sourcing warning (outside this subsystem, but it decides whether the product can be built): the R860
shows stock 0, and the RTL2832U (C5151452) shows stock 0 **with the catalogue flag "This product is
no longer manufactured"**. The receiver vendor quoted above has moved its newest product to a different tuner (R828S,
`docs/datasheets/RTLSDR_V4L_Datasheet4.pdf`) and has written that the R828D is no longer produced
(https://www.rtl-sdr.com/?p=65937), which shows how thin this supply chain is.

---

## 4. Supply current per rail in DVB-T receive

| Device / rail | Current | Condition | Source |
|---|---|---|---|
| R820T, VCC 3.3 V | **178 mA typ, 195 mA max** | "after programming" | RAF-DS Table 1-1 (p.11) |
| R820T, standby | 64 mA | loop-through on | RAF-DS Table 1-1 |
| R820T, sleep | 9 mA | loop-through off | RAF-DS Table 1-1 |
| R820T2 / R860 | assumed as R820T | - | **UNVERIFIED** (no document) |
| RTL2832U, 3.3 V (VDD3 + VDDA33) | **7 mA typ** | average operating | RTK-DS Table 36 (p.41) |
| RTL2832U, 1.2 V (VDD1 + VDDA + VDDPLL + UVDDA) | **202 mA typ** | 64QAM, CR 2/3, GI 1/4, 8 MHz, internal switcher bypassed | RTK-DS Table 36 footnote |
| RTL2832U, maxima | not specified | - | RTK-DS gives typ only |
| Whole commercial receiver (RTL2832U + R820T2 + TCXO), at 5 V through a linear 3.3 V regulator | 270-280 mA | "typical current draw" | V3-DS p.1 |

Derived for one cell at the 3.3 V entry (calc 1): switcher input 82-113 mA for 90-65 % efficiency;
cell total **267-298 mA typ**; with the tuner at its 195 mA maximum 284-315 mA. The V3-DS measurement
(270-280 mA) lands inside this range, which cross-checks both datasheets.

Budget handed to the power subsystem: **277 mA typ, 330 mA design maximum per cell; 2.22 A typ,
2.64 A maximum for eight; 7.3 W typ.** Idle currents (driver loaded, no tuner open) are not
documented for the RTL2832U and were not measured.

---

## 5. Layout rules for the cell

Stack-up assumed: 4 layers, L1 parts and signals, L2 unbroken ground, L3 power, L4 ground and slow
signals. All cell parts on L1.

1. **Exposed pads.**
   RTL2832U: 4.3 x 4.3 mm land, 4 x 4 ground vias at about 1.1 mm pitch. The EP is the chip's only
   digital and switcher ground, so it carries about 0.2 A of return current: no thermal-relief
   spokes, direct connection to L2 and L4.
   R820T2/R860: 2.7 x 2.7 mm land, 3 x 3 vias at about 0.95 mm pitch; the ground return of the
   crystal load capacitors and of the CP filter must reach this pad by the shortest path
   (RAF-DS 4.2 notes 5 and 11).
   Via size 0.3 mm drill (KiCad's stock "_ThermalVias" variants use 0.2 mm - check JLC cost before
   using them). Paste in a window-pane pattern, 50-65 % coverage, apertures clear of the vias
   (FW does this with four 1.35 mm sub-pads). Vias tented on L4.
2. **RF input.** Port -> C1 -> D1 -> C2 -> L1 -> pin 24 in one straight line, total copper under
   10 mm (lambda/20 at 862 MHz = 9.8 mm, calc 9), so the chain behaves as a lumped network. Line
   width 0.15 mm for 75 ohm over a 0.21 mm prepreg (calc 9; **stack-up figures are assumptions -
   confirm with the JLC impedance calculator**). Ground fence vias both sides at <= 3 mm. Nothing
   else on L1 within 1.5 mm; L2 solid underneath. D1's ground pins get their own vias. RAF-DS 4.2
   notes 2-3.
3. **Tracking-filter inductors L2/L3.** Within 2 mm of pins 19-22, symmetric, equal track lengths,
   solid ground below. At least 8 mm from L4 and 4 mm from Y1.
4. **Crystal.** Within 3 mm of pins 8/9. These are on the package edge (pins 7-12) opposite the edge
   that carries the RF input and tracking filter (pins 19-24), so crystal and RF separate naturally.
   Guard ring tied to ground, no tracks under Y1 on any layer, load capacitors between crystal and
   chip. RAF-DS 4.2 notes 5-9. C6 (pin 11) touches the pin.
5. **Clock hand-over (TUN_CLK / RTL_XI).** The only 28.8 MHz net that leaves the tuner: place the
   RTL2832U so that its pins 10-13 face tuner pins 10-14; C16 next to the tuner, R5 at the RTL2832U;
   total length under 10 mm, ground guard on both sides, away from the RF chain and from L2/L3.
6. **IF pair.** R6/R7 at the tuner, C17/C18 at the RTL2832U, pair routed together with matched
   length (+-1 mm), under 15 mm, not parallel to TUN_CLK or SW_LX.
7. **Internal switcher.** C23/C24 within 2 mm of pins 25/26; L4 within 3 mm of pin 24; SW_LX copper
   no larger than the L4 pad; C29 at L4; the loop C23 -> 25/26 -> 24 -> L4 -> C29 -> ground closed
   directly on L1 with L2 beneath (RTK-DS Fig. 6 "close to pin, trace wide"). FB (pin 23) as a
   separate thin track from the C29 pad. L4 sits on the far side of the RTL2832U from the tuner:
   at least 10 mm from pin 24 of the tuner.
8. **1.2 V** never leaves the cell: a local L1/L3 island under the RTL2832U only.
9. **Decoupling.** Each 100 nF within 1.5 mm of its pin; supply reaches the capacitor before the pin.
10. **AGC and CP filters** (R10/C19, C11/R2/C12) at the tuner pins (RAF-DS 4.2 note 10).
11. **USB pair.** 90 ohm differential on L1 over unbroken L2, at most two vias per line, intra-pair
    skew under 0.15 mm, leaves the cell on the side opposite the RF port, never under Y1, L2/L3 or
    the RF chain.
12. **Ground.** One ground, no analog/digital split. A via fence at <= 5 mm pitch around the cell
    perimeter on an exposed 1.0 mm track (this is also the shield land, see "Shield can" below).
13. **Keep-outs.** No foreign nets through the cell on L1/L2. Hub crystals, USB traces of other cells
    and DC/DC switch nodes stay at least 15 mm from any RF_IN node.
14. **Cell size and orientation.** Target: all parts inside 35 x 22.5 mm, cell pitch 40 x 27.5 mm.
    Feasibility: FW places the same two ICs, an SO-8 EEPROM, a 3.3 V LDO, a USB plug and an SMA on
    a 26 x 30 mm two-layer single-sided board. RF port on one short edge, USB and +3V3 on the other,
    so RF and digital never cross.
15. **Assembly.** 0.4 mm pitch QFN-48 (0.2 mm lands, 0.2 mm gaps): solder-mask slivers of 0.1 mm are
    at the JLC limit - decide mask-defined or gang-relieved lands with JLC's DFM. Bake consigned
    tuners per RAF-DS before reflow.

**Shield can.** Electrically it is desirable: eight receivers, eight 1.2 V switchers, eight crystals
and a high-speed hub share a board whose input LNA amplifies whatever couples into it. It is not
needed for basic function - ordinary receivers of this type ship without a metal enclosure
(V3-DS p.1 describes its aluminium case as the exception).
Catalogue search (keywords "shield", "shielding cover", Laird BMI-S series, Harwin S0x, Chinese
"shielding can"): the only in-stock board-level shield is the Laird **BMI-S-205-F frame, C7429170,
64 pcs, 2.14 USD**; the matching cover BMI-S-205-C is not stocked, and 64 frames cover 8 boards.
Its drawing (`docs/datasheets/Laird_BMI-S-205_shield.pdf`): 38.10 x 25.40 mm, 6.0 mm high, 1.0 mm
land. Recommendation: lay out the perimeter fence of rule 12 on exactly that land pattern and leave
the can **unpopulated**. A can can then be hand-fitted if measurements call for it, and no
"everything in stock" rule is broken. The higher-value place for a shield is the LNA/input section.

Thermal (calc 10): tuner 0.59 W, RTL2832U 0.33 W, cell 0.91 W, eight cells 7.3 W. With an assumed
35-60 C/W junction-to-board for a via-stitched 4x4 QFN the tuner die runs 21-39 C above the board,
and the board itself rises about 30 C in still air at 7.3 W (120 x 100 mm assumed). V3-DS reports
that these tuners lose PLL lock when hot, though only above 1.5 GHz, outside our bands. The board
needs unobstructed copper on L2/L4 under the tuners and a ventilated enclosure; a fan header is
cheap insurance.

---

## 6. Reference designs used and how they differ

| | A: RTK-DS Fig. 9 + Fig. 6 (demod maker) | B: RAF-DS Fig. 4-1 + Fig. 6-1 (tuner maker) | C: FW (open, complete receiver, built) | D: EM (open, tuner only, built) | This cell |
|---|---|---|---|---|---|
| URL | datasheet mirror, see source keys | https://www.rtl-sdr.com/wp-content/uploads/2013/04/R820T_datasheet-Non_R-20111130_unlocked1.pdf | https://community.frame.work/t/rtl-sdr-expansion-card/37098 | https://github.com/emeb/r820t2 | - |
| Clock source | crystal on RTL2832U, 2 x 47 pF, 1 M | 16 MHz crystal on tuner, 2 x 27 pF | TCXO into tuner Xtal_I | 28.8 MHz crystal on tuner, 2 x 27 pF, or TCXO via 0 R | crystal on tuner, 2 x 27 pF, TCXO option |
| Clock to the other chip | not shown | CLK_Out -> 10 nF -> demod XI, > 100 k across XI/XO if needed | CLK_Out -> 100 nF -> XI, 1 M XI-XO | CLK_Out to a test pad | CLK_Out -> 10 nF -> XI, 1 M |
| 1.2 V | Fig. 6: 4.7 uH + 22 uF. Fig. 9: 10 uH + 10 uF and ENSWREG grounded through 0 R | - | 4.7 uH + 47 uF, ENSWREG = 3.3 V | - | 4.7 uH + 22 uF, ENSWREG = 3.3 V |
| Analog 1.2 V filters | bead + 2.2 uF + 0.1 uF (three rails) | - | bead + 0.1 uF (three rails) | - | bead + 1 uF + 0.1 uF |
| RF input | - | 10 nF, BAV99, 330 pF, 8.2 nH (75 ohm) | BAV99 at connector, 10 nF, L unknown | 10 nF, BAV99, 330 pF, 8.2 nH | as B |
| Tuner pin 23 | - | direct, 10 nF | about 5.6 R, 10 nF | 10 R, 100 nF | 5.6 R, 10 nF |
| IF coupling | 1 nF per leg | 220 R + 100 nF, shunt site | 100 R + 100 nF | 220 R + 100 nF, then a transformer | as B |
| Q inputs | wired out through 1 nF | - | open | - | open |
| AGC | 1 k pull-up (filtered), 10 k, 10 nF | 10 k, 100 nF | 4.7 k pull-up (filtered), 10 k, 100 nF | 10 k, 100 nF | as C |
| Tuner I2C | 4.7 k pull-ups (text says 10 k) | 220 R, 4.7 k, 39 pF | 220 R, 4.7 k | 220 R, 4.7 k, 27 pF | 220 R, 4.7 k, 33 pF |
| EEPROM | M24C02-W, 4.7 k | - | M24C02, 4.7 k, WC low | - | as A/C |
| USB | direct | - | direct | - | direct |
| GPIO / IR | GPIO0 to a port, IR through 0 R to nothing | - | all open | - | GPIO4 LED (optional), IR pull-up |

A fifth design (AL) is incomplete and was used only for pin numbers. A reverse-engineered schematic
of a commercial R820T receiver is referenced on rtl-sdr.com but its host is gone and the archive is
not reachable from this machine; it was **not** consulted.

---

## 7. Calculations

The script below (Python 3, standard library only) was run on 2026-12-01; its unedited output
follows. Assumptions are named in the lines that use them. "calc N" in the text refers to block N.

```python
#!/usr/bin/env python3
# OctoTuner tuner-cell calculations (01_tuner_core.md, section 7). Pure stdlib.
from math import pi, sqrt, log, log10
print("== 1. Supply current per cell (all at the 3.3 V cell rail)")
I_r820_typ, I_r820_max = 0.178, 0.195           # R820T DS Table 1-1 (3.3 V)
I33_rtl = 0.007                                 # RTL2832U DS Table 36 Icc33
I12_rtl = 0.202                                 # RTL2832U DS Table 36 Icc12 (64QAM 2/3 GI1/4 8MHz)
for eta in (0.90, 0.82, 0.80, 0.70, 0.65):
    I_sw = I12_rtl*1.2/(3.3*eta)
    tot = I_r820_typ + I33_rtl + I_sw
    print(f"  eta={eta:.2f}: switcher input {I_sw*1e3:5.1f} mA, cell typ {tot*1e3:5.1f} mA, cell max(R820T max) {(tot-I_r820_typ+I_r820_max)*1e3:5.1f} mA")
# back-solve eta from RTL-SDR Blog V3 datasheet 270-280 mA @5V via linear LDO, minus ~2 mA TCXO
for I_meas in (0.270, 0.280):
    I_sw = I_meas - 0.002 - I_r820_typ - I33_rtl
    print(f"  measured dongle {I_meas*1e3:.0f} mA -> implied switcher input {I_sw*1e3:.1f} mA -> eta = {I12_rtl*1.2/(3.3*I_sw):.2f}")
I_lin = I_r820_typ + I33_rtl + I12_rtl
print(f"  if 1.2 V were made by a linear regulator from 3.3 V: {I_lin*1e3:.0f} mA (does not match 270-280 mA -> dongles use the switcher)")
Icell_typ, Icell_budget = 0.277, 0.330
print(f"  budget: {Icell_typ*1e3:.0f} mA typ, {Icell_budget*1e3:.0f} mA design max per cell; x8 = {8*Icell_typ:.2f} A typ / {8*Icell_budget:.2f} A max; P = {8*Icell_typ*3.3:.2f} W typ")

print("== 2. Internal 3.3->1.2 V switcher: inductor ripple (f_sw is NOT in the datasheet: sweep)")
Vin, Vout, L = 3.3, 1.2, 4.7e-6
D = Vout/Vin
for f in (0.5e6, 1e6, 1.5e6, 2e6):
    dI = Vout*(1-D)/(L*f)
    dV = dI/(8*f*22e-6*0.8)      # 22 uF derated 20 %
    print(f"  f_sw={f/1e6:.1f} MHz: dI_pp={dI*1e3:5.0f} mA, I_peak={I12_rtl*1e3+dI*1e3/2:5.0f} mA, dV_pp(22uF)={dV*1e3:.2f} mV")
print(f"  duty D = {D:.3f}; chosen inductor SWPA3015S4R7MT Isat 1.09 A, DCR 0.163 ohm -> I2R = {I12_rtl**2*0.163*1e3:.1f} mW")

print("== 3. Crystal load capacitors (crystal on R820T2 Xtal_I/Xtal_O, internal caps 0 pF under Linux r820t driver)")
CL = 18e-12
for Cs in (3e-12, 4e-12, 4.5e-12, 5e-12):
    C = 2*(CL-Cs)
    print(f"  stray {Cs*1e12:.1f} pF -> ideal C1=C2 = {C*1e12:.1f} pF")
for C in (22e-12, 27e-12, 33e-12):
    for Cs in (3e-12, 5e-12):
        CLe = C/2+Cs
        # pulling sensitivity S = C1m/(2*(C0+CL)^2), assume C1m = 4 fF, C0 = 1.5 pF (typical 3225 AT fundamental; not in DS)
        S = 4e-15/(2*(1.5e-12+CL)**2)*1e-12*1e6   # ppm per pF
        print(f"  C={C*1e12:.0f} pF, stray {Cs*1e12:.0f} pF -> CL_eff={CLe*1e12:.1f} pF, error {(CLe-CL)*1e12:+.1f} pF ~ {-(CLe-CL)*1e12*S:+.1f} ppm (S~{S:.1f} ppm/pF, assumed motional C)")
print("  tolerance budget: +-30 ppm (25C) +-30 ppm (temp) +-10 ppm (load) +-5 ppm/yr ageing = +-75 ppm worst; RTL2832U DS: crystal +-100 ppm OK;")
print(f"  at 862 MHz 75 ppm = {862e6*75e-6/1e3:.1f} kHz carrier offset vs RTL2832U carrier-recovery range +-800 kHz (DS features)")

print("== 4. IF AGC network (RTL pin 13 open drain sigma-delta, Rp to 3V3, Rs + C to tuner pin 14)")
Rp, Rs, C = 4.7e3, 10e3, 100e-9
print(f"  tau_discharge = Rs*C = {Rs*C*1e3:.2f} ms (fc {1/(2*pi*Rs*C):.0f} Hz); tau_charge = (Rp+Rs)*C = {(Rp+Rs)*C*1e3:.2f} ms")
for Dh in (0.1, 0.25, 0.5, 0.75, 0.9, 1.0):
    Vc = 3.3*Dh*Rs/(Dh*Rs+(1-Dh)*(Rp+Rs))
    print(f"  high-Z duty {Dh:.2f} -> V_AGC = {Vc:.2f} V")
print(f"  pull-up sink current when low: {3.3/Rp*1e3:.2f} mA; R820T VGA range needs 0.6..2.5 V (R820T DS 4.4) -> covered")

print("== 5. Tuner I2C (4.7k pull-up at tuner side, 220R series, 33 pF shunt at tuner pins)")
Rpu, Rser, Cb = 4.7e3, 220.0, 33e-12+10e-12
print(f"  rise 30-70% = 0.847*Rpu*C = {0.847*Rpu*Cb*1e9:.0f} ns (C = 33 pF + ~10 pF pins/trace); I2C fast-mode limit 300 ns")
print(f"  V_low at tuner pin = Vol_rtl + Rser*3.3/Rpu = Vol + {Rser*3.3/Rpu*1e3:.0f} mV; RC corner of 220R/33pF = {1/(2*pi*Rser*33e-12)/1e6:.1f} MHz")

print("== 6. IF coupling R820T2 -> RTL2832U (220R series + 100 nF per leg)")
for Rin in (1e3, 2e3, 10e3):
    fhp = 1/(2*pi*(220+Rin)*100e-9)
    print(f"  assumed ADC input R per leg {Rin/1e3:.0f} k -> high-pass corner {fhp:.0f} Hz (lowest wanted IF = 4.57-3.8 = 0.77 MHz)")
for Cin in (3e-12, 5e-12, 10e-12):
    print(f"  assumed ADC+trace C per leg {Cin*1e12:.0f} pF -> low-pass corner {1/(2*pi*220*Cin)/1e6:.0f} MHz (highest wanted IF 8.4 MHz)")

print("== 7. Ferrite-bead drops (BLM15PX601SN1D: 0.23 ohm max, 900 mA)")
for name, I in (("FB tuner 3V3 (195 mA max)", 0.195), ("FB switcher input (115 mA)", 0.115), ("FB VDDA 1V2 (assume <=80 mA)", 0.080)):
    print(f"  {name}: {I*0.23*1e3:.0f} mV")
Lb, Cb2, Rb = 1e-6, 10e-6, 0.23
print(f"  bead(~1 uH)+10 uF resonance {1/(2*pi*sqrt(Lb*Cb2))/1e3:.0f} kHz, Q = sqrt(L/C)/R = {sqrt(Lb/Cb2)/Rb:.1f}")

print("== 8. RF input parts at band edges")
for f in (174e6, 470e6, 862e6):
    Xc330 = 1/(2*pi*f*330e-12); XL = 2*pi*f*8.2e-9; Xd = 1/(2*pi*f*3e-12)
    print(f"  {f/1e6:.0f} MHz: X(330 pF)={Xc330:.2f} ohm, X(8.2 nH)={XL:.1f} ohm, X(BAV99 pair <=3 pF)={Xd:.0f} ohm")
Vpk = 0.7
print(f"  BAV99 clamp ~+-{Vpk} V peak -> {10*log10(Vpk**2/(2*75)/1e-3):.1f} dBm in 75 ohm (R820T max input +10 dBm)")

print("== 9. 75-ohm microstrip width (Hammerstad, outer layer over L2 plane)")
def z0_ms(w, h, er, t=0.035):
    # thickness correction
    we = w + t/pi*(1+log(2*h/t))
    u = we/h
    eeff = (er+1)/2 + (er-1)/2/sqrt(1+12/u)
    if u <= 1: z = 60/sqrt(eeff)*log(8/u+u/4)
    else: z = 120*pi/sqrt(eeff)/(u+1.393+0.667*log(u+1.444))
    return z, eeff
for name, h, er in (("JLC04161H-7628 (prepreg 0.2104 mm, Dk 4.4)", 0.2104, 4.4), ("JLC04161H-3313 (prepreg 0.0994 mm, Dk 4.1)", 0.0994, 4.1)):
    for target in (75.0, 50.0):
        lo, hi = 0.03, 1.0
        for _ in range(60):
            mid = (lo+hi)/2
            if z0_ms(mid, h, er)[0] > target: lo = mid
            else: hi = mid
        z, ee = z0_ms(mid, h, er)
        print(f"  {name}: {target:.0f} ohm -> w = {mid:.3f} mm (eeff {ee:.2f}); lambda/20 at 862 MHz = {3e8/862e6/sqrt(ee)/20*1e3:.1f} mm")

print("== 10. Thermal")
P_r820 = 3.3*I_r820_typ; P_r820m = 3.3*I_r820_max
P_rtl = 1.2*I12_rtl + 3.3*I33_rtl + (1.2*I12_rtl/0.80 - 1.2*I12_rtl)
print(f"  R820T2/R860: {P_r820:.3f} W typ, {P_r820m:.3f} W max; RTL2832U incl. switcher loss (eta 0.8): {P_rtl:.3f} W; cell {3.3*Icell_typ:.2f} W; 8 cells {8*3.3*Icell_typ:.1f} W")
for th in (35, 45, 60):
    print(f"  assumed theta_JA(board) {th} C/W for QFN-24 4x4 with EP vias: Tj - Tboard = {P_r820*th:.0f} C typ / {P_r820m*th:.0f} C max")
A = 2*0.120*0.100
for Ptot in (7.3, 10.0):
    print(f"  board 120x100 mm both sides, h=10 W/m2K natural convection: {Ptot} W -> board rise {Ptot/(10*A):.0f} C")

print("== 11. DVB-T net bit rate per multiplex, 8 MHz, 8k (EN 300 744): 6048 carriers * bits * CR * 188/204 / Ts")
for name, m, c, g in (("64QAM 2/3 GI1/4", 6, 2/3, 1/4), ("64QAM 2/3 GI1/32", 6, 2/3, 1/32), ("64QAM 3/4 GI1/32", 6, 3/4, 1/32), ("64QAM 7/8 GI1/32", 6, 7/8, 1/32)):
    r = 6048*m*c*(188/204)/(896e-6*(1+g))/1e6
    print(f"  {name}: {r:.2f} Mbit/s, x8 = {8*r:.0f} Mbit/s")
```

Output:

```
== 1. Supply current per cell (all at the 3.3 V cell rail)
  eta=0.90: switcher input  81.6 mA, cell typ 266.6 mA, cell max(R820T max) 283.6 mA
  eta=0.82: switcher input  89.6 mA, cell typ 274.6 mA, cell max(R820T max) 291.6 mA
  eta=0.80: switcher input  91.8 mA, cell typ 276.8 mA, cell max(R820T max) 293.8 mA
  eta=0.70: switcher input 104.9 mA, cell typ 289.9 mA, cell max(R820T max) 306.9 mA
  eta=0.65: switcher input 113.0 mA, cell typ 298.0 mA, cell max(R820T max) 315.0 mA
  measured dongle 270 mA -> implied switcher input 83.0 mA -> eta = 0.88
  measured dongle 280 mA -> implied switcher input 93.0 mA -> eta = 0.79
  if 1.2 V were made by a linear regulator from 3.3 V: 387 mA (does not match 270-280 mA -> dongles use the switcher)
  budget: 277 mA typ, 330 mA design max per cell; x8 = 2.22 A typ / 2.64 A max; P = 7.31 W typ
== 2. Internal 3.3->1.2 V switcher: inductor ripple (f_sw is NOT in the datasheet: sweep)
  f_sw=0.5 MHz: dI_pp=  325 mA, I_peak=  364 mA, dV_pp(22uF)=4.62 mV
  f_sw=1.0 MHz: dI_pp=  162 mA, I_peak=  283 mA, dV_pp(22uF)=1.15 mV
  f_sw=1.5 MHz: dI_pp=  108 mA, I_peak=  256 mA, dV_pp(22uF)=0.51 mV
  f_sw=2.0 MHz: dI_pp=   81 mA, I_peak=  243 mA, dV_pp(22uF)=0.29 mV
  duty D = 0.364; chosen inductor SWPA3015S4R7MT Isat 1.09 A, DCR 0.163 ohm -> I2R = 6.7 mW
== 3. Crystal load capacitors (crystal on R820T2 Xtal_I/Xtal_O, internal caps 0 pF under Linux r820t driver)
  stray 3.0 pF -> ideal C1=C2 = 30.0 pF
  stray 4.0 pF -> ideal C1=C2 = 28.0 pF
  stray 4.5 pF -> ideal C1=C2 = 27.0 pF
  stray 5.0 pF -> ideal C1=C2 = 26.0 pF
  C=22 pF, stray 3 pF -> CL_eff=14.0 pF, error -4.0 pF ~ +21.0 ppm (S~5.3 ppm/pF, assumed motional C)
  C=22 pF, stray 5 pF -> CL_eff=16.0 pF, error -2.0 pF ~ +10.5 ppm (S~5.3 ppm/pF, assumed motional C)
  C=27 pF, stray 3 pF -> CL_eff=16.5 pF, error -1.5 pF ~ +7.9 ppm (S~5.3 ppm/pF, assumed motional C)
  C=27 pF, stray 5 pF -> CL_eff=18.5 pF, error +0.5 pF ~ -2.6 ppm (S~5.3 ppm/pF, assumed motional C)
  C=33 pF, stray 3 pF -> CL_eff=19.5 pF, error +1.5 pF ~ -7.9 ppm (S~5.3 ppm/pF, assumed motional C)
  C=33 pF, stray 5 pF -> CL_eff=21.5 pF, error +3.5 pF ~ -18.4 ppm (S~5.3 ppm/pF, assumed motional C)
  tolerance budget: +-30 ppm (25C) +-30 ppm (temp) +-10 ppm (load) +-5 ppm/yr ageing = +-75 ppm worst; RTL2832U DS: crystal +-100 ppm OK;
  at 862 MHz 75 ppm = 64.6 kHz carrier offset vs RTL2832U carrier-recovery range +-800 kHz (DS features)
== 4. IF AGC network (RTL pin 13 open drain sigma-delta, Rp to 3V3, Rs + C to tuner pin 14)
  tau_discharge = Rs*C = 1.00 ms (fc 159 Hz); tau_charge = (Rp+Rs)*C = 1.47 ms
  high-Z duty 0.10 -> V_AGC = 0.23 V
  high-Z duty 0.25 -> V_AGC = 0.61 V
  high-Z duty 0.50 -> V_AGC = 1.34 V
  high-Z duty 0.75 -> V_AGC = 2.21 V
  high-Z duty 0.90 -> V_AGC = 2.84 V
  high-Z duty 1.00 -> V_AGC = 3.30 V
  pull-up sink current when low: 0.70 mA; R820T VGA range needs 0.6..2.5 V (R820T DS 4.4) -> covered
== 5. Tuner I2C (4.7k pull-up at tuner side, 220R series, 33 pF shunt at tuner pins)
  rise 30-70% = 0.847*Rpu*C = 171 ns (C = 33 pF + ~10 pF pins/trace); I2C fast-mode limit 300 ns
  V_low at tuner pin = Vol_rtl + Rser*3.3/Rpu = Vol + 154 mV; RC corner of 220R/33pF = 21.9 MHz
== 6. IF coupling R820T2 -> RTL2832U (220R series + 100 nF per leg)
  assumed ADC input R per leg 1 k -> high-pass corner 1305 Hz (lowest wanted IF = 4.57-3.8 = 0.77 MHz)
  assumed ADC input R per leg 2 k -> high-pass corner 717 Hz (lowest wanted IF = 4.57-3.8 = 0.77 MHz)
  assumed ADC input R per leg 10 k -> high-pass corner 156 Hz (lowest wanted IF = 4.57-3.8 = 0.77 MHz)
  assumed ADC+trace C per leg 3 pF -> low-pass corner 241 MHz (highest wanted IF 8.4 MHz)
  assumed ADC+trace C per leg 5 pF -> low-pass corner 145 MHz (highest wanted IF 8.4 MHz)
  assumed ADC+trace C per leg 10 pF -> low-pass corner 72 MHz (highest wanted IF 8.4 MHz)
== 7. Ferrite-bead drops (BLM15PX601SN1D: 0.23 ohm max, 900 mA)
  FB tuner 3V3 (195 mA max): 45 mV
  FB switcher input (115 mA): 26 mV
  FB VDDA 1V2 (assume <=80 mA): 18 mV
  bead(~1 uH)+10 uF resonance 50 kHz, Q = sqrt(L/C)/R = 1.4
== 8. RF input parts at band edges
  174 MHz: X(330 pF)=2.77 ohm, X(8.2 nH)=9.0 ohm, X(BAV99 pair <=3 pF)=305 ohm
  470 MHz: X(330 pF)=1.03 ohm, X(8.2 nH)=24.2 ohm, X(BAV99 pair <=3 pF)=113 ohm
  862 MHz: X(330 pF)=0.56 ohm, X(8.2 nH)=44.4 ohm, X(BAV99 pair <=3 pF)=62 ohm
  BAV99 clamp ~+-0.7 V peak -> 5.1 dBm in 75 ohm (R820T max input +10 dBm)
== 9. 75-ohm microstrip width (Hammerstad, outer layer over L2 plane)
  JLC04161H-7628 (prepreg 0.2104 mm, Dk 4.4): 75 ohm -> w = 0.149 mm (eeff 3.15); lambda/20 at 862 MHz = 9.8 mm
  JLC04161H-7628 (prepreg 0.2104 mm, Dk 4.4): 50 ohm -> w = 0.367 mm (eeff 3.33); lambda/20 at 862 MHz = 9.5 mm
  JLC04161H-3313 (prepreg 0.0994 mm, Dk 4.1): 75 ohm -> w = 0.064 mm (eeff 2.97); lambda/20 at 862 MHz = 10.1 mm
  JLC04161H-3313 (prepreg 0.0994 mm, Dk 4.1): 50 ohm -> w = 0.171 mm (eeff 3.14); lambda/20 at 862 MHz = 9.8 mm
== 10. Thermal
  R820T2/R860: 0.587 W typ, 0.643 W max; RTL2832U incl. switcher loss (eta 0.8): 0.326 W; cell 0.91 W; 8 cells 7.3 W
  assumed theta_JA(board) 35 C/W for QFN-24 4x4 with EP vias: Tj - Tboard = 21 C typ / 23 C max
  assumed theta_JA(board) 45 C/W for QFN-24 4x4 with EP vias: Tj - Tboard = 26 C typ / 29 C max
  assumed theta_JA(board) 60 C/W for QFN-24 4x4 with EP vias: Tj - Tboard = 35 C typ / 39 C max
  board 120x100 mm both sides, h=10 W/m2K natural convection: 7.3 W -> board rise 30 C
  board 120x100 mm both sides, h=10 W/m2K natural convection: 10.0 W -> board rise 42 C
== 11. DVB-T net bit rate per multiplex, 8 MHz, 8k (EN 300 744): 6048 carriers * bits * CR * 188/204 / Ts
  64QAM 2/3 GI1/4: 19.91 Mbit/s, x8 = 159 Mbit/s
  64QAM 2/3 GI1/32: 24.13 Mbit/s, x8 = 193 Mbit/s
  64QAM 3/4 GI1/32: 27.14 Mbit/s, x8 = 217 Mbit/s
  64QAM 7/8 GI1/32: 31.67 Mbit/s, x8 = 253 Mbit/s
```

---

## 8. UNVERIFIED items (complete list)

1. R860 pinout, exposed-pad size, register map, chip ID and supply current: no R860-specific
   document found. Basis: vendor statements that it is the renamed R820T2.
2. R820T2 supply current and electrical limits: taken from the R820T datasheet.
3. EasyEDA cross-check of the tuner pinout: impossible (no EasyEDA model for C52043392). Replaced by
   two built R820T2 designs.
4. Oscillator start-up margin of the tuner with a 3225, 28.8 MHz, CL 18 pF crystal whose ESR is
   listed as 40 ohm (catalogue) but "< 60 ohm" (family datasheet).
5. Power-on state of tuner CLK_Out: inferred from working hardware and driver register values, not
   from a reset table.
6. RTL2832U XI input level requirement: not published. 10 nF + 1 M bias follows two references.
7. RTL2832U internal switcher: switching frequency, efficiency, maximum load not published.
8. RTL2832U maximum supply currents: only typical values published.
9. RTL2832U ADC input impedance: not published (bounded in calc 6).
10. USB D+ pull-up and termination being internal: inferred from two reference circuits.
11. GPIO4 LED behaviour; RTK-DS contradicts itself on the GPIO4 reset value.
12. Need for the IRRC pull-up.
13. Behaviour with a blank EEPROM (expected: defaults).
14. JLC stack-up thickness and Dk used for the 75 ohm width; JLC surcharge for 0.2 mm vias; JLC
    solder-mask capability between 0.4 mm pitch lands.
15. Junction-to-board thermal resistance of both QFNs (range assumed).
16. Dimensions of the shield frame are read from a drawing whose text layer is obfuscated (decoded by
    character shift; consistent: frame name, 38.10, 25.40, 6.00 mm).

## 9. Open risks

* **Core IC availability**: R860 stock 0; RTL2832U stock 0 and flagged "no longer manufactured".
  The whole product depends on consignment or pre-order of two parts with no second source.
* **Crystal margin** (item 4). Mitigated by the TCXO option on the same footprint; costs 13 USD per
  board if it has to be used.
* **Eight unsynchronised 1.2 V switchers** next to eight tuners; reference receivers accept this for
  DVB-T, but there is no fallback footprint (Q2).
* **Heat**: 7.3 W in the cells alone.
* **No hardware reset** on the demodulator (Q3).
* **Aggregate USB throughput** up to 253 Mbit/s on one high-speed link (hub subsystem).
* **Assembly**: 0.4 mm pitch QFN-48, exposed pad as the only ground, moisture bake for consigned
  tuners, DNP discipline on R4 (fitting it with a crystal shorts 3.3 V to ground through the lid).

## 10. Questions for the judge

* Q1. Keep the three TCXO option parts (R3, R4, C15) per cell, or commit to crystal-only and accept
  item 4 until the prototype?
* Q2. Should each cell get a way to disable the internal switcher (resistor option on ENSWREG) plus
  a board-level 1.2 V rail (1.6 A) as a fallback? Not included now: it adds a rail to every cell for
  a problem the reference designs do not have in DVB-T use.
* Q3. Should the hub's port-power outputs drive a load switch per cell (or one for all eight) so a
  hung demodulator can be power-cycled from software? The cell needs nothing but its +3V3 entry
  switched.
* Q4. LED: GPIO4 "in use" indicator as specified, a plain power LED, or none?
* Q5. The two core datasheets in `docs/datasheets/` are vendor-confidential copies from public
  mirrors. Keep them out of anything that is published or committed?
