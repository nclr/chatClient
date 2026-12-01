# OctoTuner research 03 - USB subsystem (8 x RTL2832U -> one USB 2.0 upstream)

Status: research deliverable, 2026-12-01. Scope: everything between the upstream USB connector and
the `USB_DP_n` / `USB_DM_n` pins of the eight tuner cells, plus the port-power control interface.
All catalogue data are from `tools/jlc.py` runs on 2026-12-01. Reference designators use a 300 block
so they cannot collide with the cells; the integrator may renumber.

## 0. Decisions in one table

| Topic | Decision | Section |
|---|---|---|
| Topology | One root 4-port hub + two leaf 4-port hubs (2 of 4 root ports used, 2 disabled). All eight tuners sit behind exactly two on-board hubs | 1 |
| Hub IC | 3 x Microchip **USB2514B-AEZC-TR, C16251** (QFN-36 6x6, stock 15 630, Extended) | 1 |
| Clock | One 24 MHz crystal per hub: **X322524MOB4SI, C70590** (CL 12 pF) + 2 x 18 pF + 1 M | 3.3 |
| Upstream connector | USB-C 2.0 16-pin receptacle **TYPE-C-31-M-12, C165948**, CC1/CC2 5.1 k to GND | 2 |
| VBUS | Sensed only: 68 k / 100 k divider -> Schmitt buffer (IOFF) -> `VBUS_OK`. No current path from the board into VBUS | 3.4 |
| Host absent | All three hubs held in reset, all eight tuner rails off, upstream PHY high-impedance | 3.4 |
| Hub configuration | Pin straps only (CFG_SEL = 00): self-powered, individual port power, individual over-current. No EEPROM, no firmware | 3.2 |
| Tuner power | **Yes, switch each cell from its own hub port** (PRTPWR -> TPS2051BDBVR, C24593; fault flag -> OCS_N) | 5 |
| Bandwidth | 8 tuners on one HS bus: 159-199 Mbit/s in the modes broadcasters use, 253 Mbit/s at the theoretical DVB-T maximum, against 360-426 Mbit/s of bulk capacity. Adequate, not generous; must be closed by a soak test | 4 |
| Routing | 90 ohm pairs on L1 over unbroken L2 ground, no layer change, each segment < 120 mm, intra-pair mismatch <= 0.25 mm | 6 |

Sources are keyed as: **DS-2514** = `docs/datasheets/USB2514B_C16251.pdf` (SMSC USB251xB/xBi
datasheet rev. 2.2, 02-17-12, 63 pages); **DS-FE11** = `FE1.1s_SSOP28_C9359.pdf` (rev. B12.13);
**DS-FE21** = `FE2.1_C39693.pdf` (rev. 1.50); **DS-CH334** = `CH334_CH335_C3034270.pdf` (V2.91,
Chinese); **DS-CH338** = `CH338_C42380708.pdf` (V1.2, Chinese); **DS-2517** =
`USB2517_C1521556.pdf`; **DS-GL850** = `GL850G_C136617.pdf`; **DS-2051** =
`TPS2051BDBVR_C24593.pdf`; **DS-2171** = `AP2171WG-7_C110466.pdf`; **DS-LVC** =
`74LVC1G17GW_C426705.pdf`; **DS-803** = `TLV803SDBZR_C132016.pdf`; **DS-USBC** =
`TYPE-C-31-M-12_C165948.pdf`; **DS-ESD** = `USBLC6-2SC6_C7519.pdf`; **DS-XTAL** =
`X322524MOB4SI_C70590.pdf`; **DS-CMC** = `ACM2012-900-2P_C307642.pdf`; **EE** = EasyEDA symbol
converted with `easyeda2kicad`; **KI** = KiCad 9 stock library; **LNX** = Linux mainline
(Makefile says 7.4-rc5) fetched 2026-12-01 from the gitlab.com `linux-kernel/stable` mirror
(git.kernel.org answers scripted requests with a bot challenge); **TC** =
`docs/research/01_tuner_core.md`.

---

## 1. Topology and hub IC

### 1.1 What the hub tree has to do

1. Eight High-Speed-only devices (RTL2832U) to one upstream port. A 4-port hub nets three extra
   ports when cascaded, so eight devices need **either three 4-port hubs or one 7-port plus one
   4-port hub**; two 4-port hubs give only seven ports.
2. **Report itself as self-powered.** Linux gives every port of a bus-powered hub a 100 mA budget
   and refuses device configurations that ask for more (LNX `drivers/usb/core/hub.c`:
   `hub->mA_per_port = unit_load` for a hub without the SELF_POWERED status bit;
   `generic.c`: `if (usb_get_max_power(udev, c) > udev->bus_mA) insufficient_power++`).
   RTL2832U sticks declare far more than 100 mA (exact bMaxPower of the default descriptor
   **UNVERIFIED**, 500 mA from memory of `lsusb` listings). A hub that reports bus-powered would
   therefore make all eight tuners unusable. This is a hard selection criterion.
3. Not connect to the host (no D+ pull-up) while upstream VBUS is absent, although the board
   stays powered from its DC jack.
4. Let the host switch each tuner's supply (section 5): needs **individual** port-power outputs
   and over-current inputs.
5. Radiate as little as possible into 174-230 / 470-862 MHz.

Transaction translators do not matter here. Every downstream device is High-Speed, so each hub
works purely as a High-Speed repeater; single-TT versus multi-TT only affects full/low-speed
devices. A hub is not a bandwidth bottleneck for HS traffic, it only adds delay (section 4).

### 1.2 Hub ICs in JLC stock (jlc.py, 2026-12-01)

| Part | C-number | Stock | USD qty 1 / 100 | Ports | Package | Crystal | Port power control in this package | VBUS-detect pin | Self-power select | I(4 HS ports) | Temp | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **USB2514B-AEZC-TR** | **C16251** | 15 630 | 1.81 / 1.18 | 4 | QFN-36 6x6, 0.5 mm | 24 MHz + 2 caps | **individual** power (4 x PRTPWR) and **individual** OC (4 x OCS_N), default in strap mode | yes, VBUS_DET | strap (CFG_SEL) | 145 typ / 155 max mA | 0..85 C | DS-2514 Table 5.1, 6.4 |
| USB2514BI-AEZG-TR | C58940 | 4 452 | 2.28 / 1.46 | 4 | same footprint | same | same | yes | same | 145 / 160 mA | -40..85 C | same datasheet |
| USB2517-JZX | C1521556 | 2 639 | 4.14 / 3.19 | 7 | QFN-64 9x9 | 24 MHz | individual (7 x PRTPWR, 7 x OCS_N) | yes | strap/EEPROM | not extracted | 0..70 C | DS-2517 |
| FE1.1s (SSOP-28, tape) | C42383361 | 8 128 | 0.71 / 0.43 | 4 | SSOP-28 | 12 MHz, load caps internal | **ganged only** (one PWRJ, one OVCJ) | yes, VBUSM | pin BUSJ | 84 mA typ | 0..70 C | DS-FE11 p.7-9, 17 |
| FE1.1s (SSOP-28, tube) | C9359 | 21 289 | 0.68 / 0.38 | 4 | SSOP-28 | same | same | yes | same | same | 0..70 C | catalogue flags it "no longer manufactured" |
| FE1.1s (QFN-24) | C6776948 | 9 956 | 0.82 / 0.48 | 4 | WQFN-24 4x4 | same | ganged only | yes | same | same | 0..70 C | DS-FE11 |
| FE2.1-CQFP48A | C39693 | 2 807 | 1.86 / 1.43 | 7 | LQFP-48 | 12 MHz, caps internal | **"multiple gangs" only** in 48 pins (one PWRJ; OVCJ1 + OVCJ5). Individual mode needs the 64-pin part, stock 0 | yes, VBUSM | self-powered only | 158 mA (7 HS) | 0..70 C | DS-FE21 p.2, 14, 23 |
| CH334F | C5187527 | 28 472 | 0.63 / 0.42 | 4 | QFN-24 4x4 | 12 MHz (caps internal; crystal-less operation "optional") | ganged only | **none** | pin PSELF | 85 mA typ | -40..85 C | DS-CH334 Table 1-1, 1-3, 4.2 |
| CH334H | C3034270 | 3 416 | 0.76 / 0.50 | 4 | QFN-28 5x5 | 12 MHz | ganged power, individual OC | none | PSELF | 85 mA | -40..85 C | DS-CH334; datasheet says "not recommended for new designs" |
| CH335F | C5137013 | 2 865 | 1.12 / 0.70 | 4 | QFN-28 4x4, **0.4 mm** | 12 MHz | individual / ganged | none | strap on LED pin | 85 mA | -40..85 C | DS-CH334 |
| CH334X | C55020696 | 238 | 1.43 / 0.91 | 4 | QFN-36 6x6 | 24 MHz | individual | none | - | - | -40..85 C | stock too thin |
| CH338L | C42380708 | 2 265 | 1.68 / 1.26 | 7 | LQFP-48 | yes | ganged only (CH338L/F); individual only in CH338X, stock 46 | yes, VBUS_DET | strap | - | -40..85 C | DS-CH338 |
| CH338F | C42387425 | 7 803 | 1.70 / 1.08 | 7 | QFN-32 4x4 | yes | ganged only | - | - | - | -40..85 C | DS-CH338 |
| GL850G-HHY22 | C136617 | 13 718 | 0.62 / 0.37 | 4 | SSOP-28 | 12 MHz | ganged only ("individual mode is not supported by SSOP 28 package") | - | auto | "below 100 mA" | 0..70 C | DS-GL850 p.8 |
| GL852G-OHY60 | C7501404 | 24 662 | 1.11 / 0.69 | 4 | QFN-28 | - | not evaluated (catalogue has no datasheet link) | - | - | - | - | catalogue only |
| SL2.1A | C6798314 | 30 475 | 0.24 / 0.19 | 4 | SOP-16 | - | none (16 pins); catalogue: supply 4-5.25 V | - | - | - | 0..70 C | catalogue only, not evaluated |

Not stocked in useful quantity: USB2513B (<= 86), USB2512B (<= 99), TUSB4041 (<= 50), TUSB2077
(full-speed only), FE2.1 64-pin (0), CH334Q (0).

**Only three stocked parts offer per-port power switching: USB2514B (15 630, plus 12 557 across
three other order codes on the same footprint), USB2517 (2 639 + 3 038) and CH335F (2 865).**

### 1.3 Topologies compared

| # | Topology | ICs | Tuners per tier (host root port = tier 1) | Per-tuner power control possible with stocked parts | Crystals | Symmetry of layout | Notes |
|---|---|---|---|---|---|---|---|
| A | root 4-port + 2 leaf 4-port | 3 | all 8 at tier 4 | yes (3 x USB2514B, or 3 x CH335F) | 3 | two identical 4-cell banks, each with its hub in the middle; pairs short and alike | **chosen** |
| B | 7-port + 4-port leaf, 4 + 4 | 2 | 4 at tier 3, 4 at tier 4 | only USB2517 + USB2514B | 2 | one bank fed from a 9x9 QFN-64 far from its cells or with long pairs | 5.95 USD vs 5.44 USD for A; thinner stock; two different hub types |
| C | 7-port + 4-port leaf, 6 + 2 | 2 | 6 / 2 | as B | 2 | worst: six pairs fan out from one chip across the board | - |
| D | FE2.1 (7) + FE1.1s (4) | 2 | 4 / 4 or 6 / 2 | **no** (gang / multi-gang only) | 2 (12 MHz) | as B | cheapest 2-chip option, 2.54 USD |
| E | 3 x FE1.1s or 3 x CH334F as in A | 3 | all at tier 4 | **no** (gang of four per leaf) | 3 (12 MHz) | as A | 1.9-2.1 USD |
| F | chain of three 4-port hubs (3 + 3 + 2) | 3 | tiers 3 / 4 / 5 | - | 3 | no benefit | rejected |
| G | two independent 4-port hubs, two USB cables | 2 | - | - | 2 | - | violates "one USB cable"; halves bus load. Kept only as the fallback discussed in Q1 |
| H | USB 3.x hub | - | - | - | - | - | no help: HS devices still share the single USB 2.0 pair of the cable; adds 5 Gbit/s noise |

Tier depth is not a functional problem for any option. USB allows five hubs between host and
device; Linux refuses hubs at level 6 (LNX `include/linux/usb/hcd.h`: `MAX_TOPO_LEVEL 6`,
`hub.c`: "hub nested too deep"). In option A the leaf hubs are at Linux level 2 and the tuners at
level 3 when the board is plugged into a root port, so three more external hubs could still be in
front of it (not recommended, section 4). Device count: 3 hubs + 8 tuners = 11 USB addresses; each
RTL2832U uses the control endpoint and one bulk IN endpoint (0x81, LNX `rtl28xxu.c`).

"Equal treatment" matters for layout and fault isolation rather than for protocol: an extra hub
tier costs about 80 ns of delay per direction (36 bit times + 4 ns, USB 2.0 hub repeater limit),
nothing else. Option A gives every tuner the same electrical path (connector - root - leaf -
tuner), two mirror-image banks, and lets the host reset one bank without touching the other.

### 1.4 Choice: option A with three USB2514B

Reasons, in order of weight:

1. **Per-port power switching and over-current sensing** without EEPROM or firmware: strap mode
   CFG_SEL[1:0] = 00 is "self-powered, individual power switching, individual over-current
   sensing" (DS-2514 Table 5.1). FE1.1s, FE2.1-48, CH334F/H, CH338L/F and GL850G-SSOP cannot do
   it in the stocked packages. Section 5 explains why this is wanted on a board whose
   demodulators have no reset pin.
2. **Documented host-absent behaviour.** VBUS_DET pin (DS-2514 Table 3.3); RESET_N explicitly
   removes port power, disables the PHYs, tri-states the pairs and stops the oscillator
   (DS-2514 5.5.1); a USB bus reset negates all PRTPWR (5.5.2). The CH334/CH335 have no VBUS
   detect pin; their datasheet's self-powered circuit feeds the hub's own V5 pin from upstream
   VBUS (DS-CH334 Fig. 3-6-1/3-6-2), which contradicts brief decision 1 (VBUS only sensed).
3. **Self-powered status is a strap default**, not a pin that can be mis-strapped per assembly
   variant.
4. **Fewer in-band clock spurs.** A 24 MHz crystal has 16 harmonics in 470-862 MHz (one in every
   third 8 MHz channel, appendix A calc 11); the 12 MHz crystal of the FE1.1s / FE2.1 / CH334 /
   GL850G has 32 (two of every three channels).
5. **Stock and second sources on one footprint**: C16251 15 630; C58940 (industrial) 4 452;
   C510949 5 545; C220679 2 560. One BOM line, one footprint, three placements.
6. **Linux standing.** No entry for 0424:2514 in `drivers/usb/core/quirks.c`; the kernel's
   on-board hub driver lists it (`onboard_usb_dev.h`: `"usb424,2514"`). For comparison the
   Terminus ID 1a40:0101 carries `USB_QUIRK_HUB_SLOW_RESET` in mainline (that this ID is the
   FE1.1s default is from `lsusb` listings, not from DS-FE11). No measured data on any of these
   hubs under sustained 200 Mbit/s bulk load was found; see section 4 for what that means.

What it costs compared with the cheapest tree (3 x FE1.1s): +3.4 USD per board at qty 1
(+2.2 USD at qty 100), three crystals with six load capacitors instead of three bare crystals,
385 mA instead of about 230 mA of 3.3 V supply current (appendix A calc 4; FE1.1s figures from
DS-FE11 p.17: 62 mA with two HS ports, 84 mA with four), 0..85 C instead of 0..70 C.

Rejected with reasons: option B (USB2517 + USB2514B) saves one IC and one crystal but costs more,
uses a 9x9 mm part with 5 677 pieces of total stock, and breaks the two-identical-banks layout;
CH335F is the only cheap part with individual switching but has 0.4 mm pitch, 2 865 pieces of
stock, no VBUS detect, a strap scheme multiplexed onto LED pins that needs a resistor (or a
two-transistor timing circuit) between LED pins to select individual mode (DS-CH334 3.3.2), and a
Chinese-only datasheet.

---

## 2. Upstream connector

**Recommendation: USB Type-C receptacle, USB 2.0, 16 contacts: Korean Hroparts TYPE-C-31-M-12,
C165948, stock 379 641, Extended, 0.19 USD.** KiCad has the footprint
(`Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12`) and symbol
(`Connector:USB_C_Receptacle_USB2.0_16P`).

| | USB-C 16P (C165948) | USB-B (SOFNG USB-B01, C498173, stock 30 797, 0.22 USD) |
|---|---|---|
| Assembly | SMT signal pads + four shell pegs in slots, top side | through-hole, wave/hand step |
| Cables the user owns | A-to-C and C-to-C | A-to-B (printer cable), increasingly rare |
| Works on a host with only Type-C ports | yes (needs the two 5.1 k) | only with an adapter cable |
| Retention | moderate | strong |
| Board height / edge area | 3.3 mm high, 8.9 mm wide (DS-USBC) | roughly 11 mm high, 12 mm wide (typical for the type, not checked for this part) |
| Extra parts | 2 x 5.1 k (and CC ESD) | none |

USB-C is recommended because it is single-side SMT (brief decision 4) and matches current hosts.
USB-B is the sturdier jack for a box that is cabled once and left alone; it is a drop-in
alternative electrically (no CC resistors). See Q4.

Pin assignment of C165948 (DS-USBC pin table and EE symbol agree):

| Contact | Signal | Net |
|---|---|---|
| A1, B12, A12, B1 | GND | `GND` |
| A4, B9, A9, B4 | VBUS | `VBUS_UP` |
| A5 | CC1 | `CC1` |
| B5 | CC2 | `CC2` |
| A6, B6 | D+ (DP1, DP2) | `USB_CONN_DP` (both tied at the connector) |
| A7, B7 | D- (DN1, DN2) | `USB_CONN_DM` (both tied at the connector) |
| A8, B8 | SBU1, SBU2 | not connected |
| shell (4 pegs) | shield | `GND` (section 3.7) |

CC1 and CC2 each get **their own** 5.1 k 1 % to GND (Rd). The board needs them even though it
draws no power: a Type-C source applies VBUS only after it has detected Rd, and VBUS is what
tells the hubs that a host is present. A shared resistor for both CC pins is a known error (it
fails with electronically marked cables). VBUS carries no load current on this board, so the four
VBUS contacts need no power-width copper; one 0.3 mm trace to the sense divider is enough.

---

## 3. Circuit, netlist grade

### 3.1 USB2514B pin table (36-pin QFN + exposed pad)

Pin numbers and names: DS-2514 Fig. 3.3 (p.13) and Tables 3.1-3.3 (p.14-21). Cross-checked
against the EE symbol of C16251 and the KI symbol `Interface_USB:USB2514B_Bi`: all 37 pin numbers
agree. One naming difference: KI calls pin 36 "VDDA33", DS-2514 Table 3.2 and Fig. 3.3 call it
VDD33; both are 3.3 V supply pins on the same net here, so it has no effect. Footprint:
`Package_DFN_QFN:QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm` (DS-2514 Fig. 8.1: body 6.0, pitch 0.5,
exposed pad 3.70 nominal); use the `_ThermalVias` variant or add 9 vias in the pad.

Instances: **U301 = root** (upstream to J301; port 1 -> leaf A, port 2 -> leaf B, ports 3/4
disabled). **U302 = leaf A** (tuners T1-T4). **U303 = leaf B** (tuners T5-T8).

| Pin | Name (DS-2514) | Type | Function | Net at U301 (root) | Net at U302 (leaf A) | Net at U303 (leaf B) |
|---|---|---|---|---|---|---|
| 1 | USBDM_DN1 / PRT_DIS_M1 | IO-U | port 1 D- | `HUBA_DM` | `USB_DM_1` | `USB_DM_5` |
| 2 | USBDP_DN1 / PRT_DIS_P1 | IO-U | port 1 D+ | `HUBA_DP` | `USB_DP_1` | `USB_DP_5` |
| 3 | USBDM_DN2 / PRT_DIS_M2 | IO-U | port 2 D- | `HUBB_DM` | `USB_DM_2` | `USB_DM_6` |
| 4 | USBDP_DN2 / PRT_DIS_P2 | IO-U | port 2 D+ | `HUBB_DP` | `USB_DP_2` | `USB_DP_6` |
| 5 | VDDA33 | P | 3.3 V analog | `+3V3_HUB0` | `+3V3_HUB1` | `+3V3_HUB2` |
| 6 | USBDM_DN3 / PRT_DIS_M3 | IO-U | port 3 D- / disable strap | R312 10 k to `+3V3_HUB0` (disabled) | `USB_DM_3` | `USB_DM_7` |
| 7 | USBDP_DN3 / PRT_DIS_P3 | IO-U | port 3 D+ / disable strap | R313 10 k to `+3V3_HUB0` | `USB_DP_3` | `USB_DP_7` |
| 8 | USBDM_DN4 / PRT_DIS_M4 | IO-U | port 4 D- / disable strap | R314 10 k to `+3V3_HUB0` | `USB_DM_4` | `USB_DM_8` |
| 9 | USBDP_DN4 / PRT_DIS_P4 | IO-U | port 4 D+ / disable strap | R315 10 k to `+3V3_HUB0` | `USB_DP_4` | `USB_DP_8` |
| 10 | VDDA33 | P | 3.3 V analog | `+3V3_HUB0` | `+3V3_HUB1` | `+3V3_HUB2` |
| 11 | TEST | IPD | factory test | `GND` | `GND` | `GND` |
| 12 | PRTPWR1 / BC_EN1 | O12 / IPD strap | port 1 power enable, active high | `LEAFA_PWR` (R322 10 k to GND) | `PWR_EN_1` | `PWR_EN_5` |
| 13 | OCS_N1 | IPU | port 1 over-current, active low | open | `OC_N_1` | `OC_N_5` |
| 14 | CRFILT | - | core regulator filter | C317 100 nF to GND | C337 | C357 |
| 15 | VDD33 | P | 3.3 V digital | `+3V3_HUB0` | `+3V3_HUB1` | `+3V3_HUB2` |
| 16 | PRTPWR2 / BC_EN2 | O12 / IPD | port 2 power enable | `LEAFB_PWR` (R323 10 k to GND) | `PWR_EN_2` | `PWR_EN_6` |
| 17 | OCS_N2 | IPU | port 2 over-current | open | `OC_N_2` | `OC_N_6` |
| 18 | PRTPWR3 / BC_EN3 | O12 / IPD | port 3 power enable | open | `PWR_EN_3` | `PWR_EN_7` |
| 19 | OCS_N3 | IPU | port 3 over-current | open | `OC_N_3` | `OC_N_7` |
| 20 | PRTPWR4 / BC_EN4 | O12 / IPD | port 4 power enable | open | `PWR_EN_4` | `PWR_EN_8` |
| 21 | OCS_N4 | IPU | port 4 over-current | open | `OC_N_4` | `OC_N_8` |
| 22 | SDA / SMBDATA / NON_REM1 | I/OSD12 | strap NON_REM1 | R316 47 k to `+3V3_HUB0` (1) | R336 47 k to `+3V3_HUB1` (1) | R356 47 k to `+3V3_HUB2` (1) |
| 23 | VDD33 | P | 3.3 V digital | `+3V3_HUB0` | `+3V3_HUB1` | `+3V3_HUB2` |
| 24 | SCL / SMBCLK / CFG_SEL0 | I/OSD12 | strap CFG_SEL0 | R318 10 k to GND (0) | R338 10 k to GND (0) | R358 10 k to GND (0) |
| 25 | HS_IND / CFG_SEL1 | I/O12 | strap CFG_SEL1, then "upstream is HS" output | R319 47 k to GND (0); R320 1 k -> D310 -> GND | R339 47 k to GND (0) | R359 47 k to GND (0) |
| 26 | RESET_N | IS | reset, active low, >= 1 us | `HUB_RST_N` | `LEAFA_EN` | `LEAFB_EN` |
| 27 | VBUS_DET | I | upstream VBUS present | `VBUS_OK` | `LEAFA_EN` | `LEAFB_EN` |
| 28 | SUSP_IND / LOCAL_PWR / NON_REM0 | I/O | strap NON_REM0, then "configured and active" output | R317 47 k to GND (0); R321 1 k -> D311 -> GND | R337 47 k to `+3V3_HUB1` (1); `+3V3_HUB1` -> D331 -> R341 1 k -> pin | R357 47 k to `+3V3_HUB2` (1); `+3V3_HUB2` -> D351 -> R361 1 k -> pin |
| 29 | VDDA33 | P | 3.3 V analog | `+3V3_HUB0` | `+3V3_HUB1` | `+3V3_HUB2` |
| 30 | USBDM_UP | IO-U | upstream D- | `USB_UP_DM` | `HUBA_DM` | `HUBB_DM` |
| 31 | USBDP_UP | IO-U | upstream D+ | `USB_UP_DP` | `HUBA_DP` | `HUBB_DP` |
| 32 | XTALOUT | OCLKx | crystal out, 1.2 V p-p | `X0_OUT` | `X1_OUT` | `X2_OUT` |
| 33 | XTALIN / CLKIN | ICLKx | crystal in | `X0_IN` | `X1_IN` | `X2_IN` |
| 34 | PLLFILT | - | PLL regulator filter | C318 100 nF to GND | C338 | C358 |
| 35 | RBIAS | I-R | transceiver bias | R311 12.0 k 1 % to GND | R331 | R351 |
| 36 | VDD33 | P | 3.3 V digital | `+3V3_HUB0` | `+3V3_HUB1` | `+3V3_HUB2` |
| 37 (EP) | VSS | P | the only ground of the device | `GND`, >= 9 vias | same | same |

There is no series resistor, pull-up or pull-down on any D+/D- pin: termination and pull
resistors are integrated ("fully integrated USB termination and pull-up/pull-down resistors",
DS-2514 p.1), and TC 2.7 specifies the same for the RTL2832U side.

### 3.2 Strap configuration

All straps are sampled when RESET_N rises (DS-2514 5.5.1.1). Mode CFG_SEL[1:0] = 00 enables them.

| Strap | Pin | Root U301 | Leaves U302 / U303 | Effect | Source |
|---|---|---|---|---|---|
| CFG_SEL1 | 25 | 0 | 0 | with CFG_SEL0 = 0: internal default configuration, straps enabled, **self-powered**, **individual power switching**, **individual over-current sensing** | Table 5.1 |
| CFG_SEL0 | 24 | 0 | 0 | | Table 5.1 |
| NON_REM1 | 22 | 1 | 1 | root 10: ports 1 and 2 non-removable. Leaves 11: ports 1, 2, 3 non-removable | Table 3.3 |
| NON_REM0 | 28 | 0 | 1 | sets the polarity of the pin-28 LED: root active high, leaves active low | Table 3.3 |
| PRT_DIS_P/M 3, 4 | 6-9 | all four pulled up 10 k | not strapped (ports in use) | root reports a 2-port hub | Table 3.3, 5.1.11 |
| BC_EN1-4 | 12, 16, 18, 20 | 0 | 0 | battery charging off; ports are powered only on host command | 3.3.1.2, 4.1 |

Notes.

* The straps can mark at most three ports non-removable, so **port 4 of each leaf is reported
  as removable** although it is soldered down. Marking all four needs the I2C EEPROM or SMBus
  configuration path, which is not used (a blank EEPROM fitted by the assembler would load
  garbage, and SMBus needs a microcontroller). The consequence in Linux is cosmetic: sysfs
  `removable` reads "removable" instead of "fixed" for T4 and T8 (LNX `hub.c`
  `set_usb_port_removable`). Declaring non-removable ports makes the hub report itself as a
  compound device (DS-2514 5.1.8 note).
* Resistor values. DS-2514 Table 3.4 allows 47-100 k on the I/O-type strap pins. With the
  +-10 uA input leakage of Table 6.1, 100 k leaves no margin (1.00 V against VIL 0.8 V; 2.00 V
  against VIH 2.0 V at VDD 3.0 V), so **47 k** is used (0.47 V / 2.53 V, appendix A calc 7).
  CFG_SEL0 is on an open-drain pin without LED: 10 k to ground. Port disable: 10 k as the
  datasheet states.
* PRTPWR pins have an internal pull-down that gives strap 0 with nothing connected (DS-2514
  3.3.1.2). On the root, pins 12 and 16 also drive two CMOS inputs of a leaf (RESET_N and
  VBUS_DET, +-10 uA each); against the weakest internal pull-down (35 uA at 3.3 V, about 94 k)
  20 uA of leakage would lift the pin to 1.9 V during strap sampling, so an external **10 k
  pull-down** (R322, R323) is added. A PRTPWR pin that reads 1 at reset would enable battery
  charging on that port and power it permanently.
* Leaf PRTPWR pins drive only the EN input of a TPS2051B (+-0.5 uA, DS-2051): no resistor.
* OCS_N pins have internal pull-ups (IPU, 35-90 uA) and are driven by open-drain fault outputs;
  no external pull-up. Unused OCS_N pins on the root stay open (inactive).

### 3.3 Clock

DS-2514 7.1: parallel-resonant fundamental crystal, 24 MHz +-350 ppm, with the circuit of
Fig. 7.1 (crystal, C1, C2, and a 1 M resistor across the crystal).

Per hub (x = 0, 1, 2; Y301/Y302/Y303):

```
Xx_IN  (pin 33) --+-- Y30n pin 1 (OSC1)        Y30n pins 2, 4 = case -> GND
                  +-- C 18 pF C0G -> GND
                  +-- R 1 M --+
Xx_OUT (pin 32) --+-- Y30n pin 3 (OSC2)       |
                  +-- C 18 pF C0G -> GND      |
                  +---------------------------+
```

* Crystal: YXC X322524MOB4SI, C70590, 3.2 x 2.5 mm, 24 MHz, CL 12 pF, +-10 ppm, ESR <= 50 ohm
  (16-31 MHz row), C0 <= 3 pF, drive level 100 uW typ (DS-XTAL). Pins 1 and 3 are the crystal,
  2 and 4 the grounded lid (DS-XTAL "Top View Crystal Connection"; EE symbol agrees). KiCad
  footprint `Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm`.
* Load capacitors: DS-2514 Fig. 7.2, C1 = C2 = 2 x CL - CS with C0 set to 0 (Note 7.1).
  CL = 12 pF and CS = 6 pF (pin capacitance up to 6 pF per Table 6.8, plus trace) give 18 pF,
  the value Note 7.2 calls typical. A stray of 3-9 pF moves the frequency by about +-22 ppm
  (appendix A calc 6, pulling sensitivity of 15 ppm/pF assumed) against a +-350 ppm allowance.
* DS-2514 gives no ESR or drive-level requirement for the crystal (**UNVERIFIED** margin; the
  24 MHz / 50 ohm / 12 pF class is the usual companion of this hub).
* Why not one oscillator for three hubs: CLKIN is specified for 1.2 V CMOS levels (DS-2514 7.2,
  VIH 0.9 V, XTALIN absolute maximum 4.0 V), so a 3.3 V oscillator would need level conditioning
  and a three-way clock tree across the board. Three crystals at 0.09 USD are the lower risk.
  Their harmonics fall within a few tens of kHz of each other (+-20 ppm at 800 MHz = +-16 kHz).
* The oscillator is halted while RESET_N is low (DS-2514 5.5.1), i.e. whenever no host is
  connected.

### 3.4 Reset, VBUS detection, behaviour without a host

Requirements: (a) never drive anything into the upstream cable when the host is off; (b) hold the
hubs in reset until 3.3 V is valid, because DS-2514 6.2 demands a 3.3 V rise time of at most
400 us, which a switching regulator with soft start will not meet, and 5.5.1 defines a valid reset
as RESET_N asserted for >= 1 us after the supplies are within range; (c) switch the tuners off
when no host is there; (d) give the host a way to hard-reset a leaf hub.

```
J301 VBUS (A4,A9,B4,B9) = VBUS_UP --+-- C301 1 uF 50 V -> GND
                                    +-- U304 pin 5 (USBLC6-2SC6 VBUS)
                                    +-- R303 68 k --+-- VBUS_SENSE --> U305 pin 2 (A)
                                                    +-- R304 100 k -> GND
                                                    +-- C302 100 nF -> GND

U305 74LVC1G17GW (Schmitt buffer, IOFF):  pin 5 VCC = +3V3 (C303 100 nF), pin 3 GND, pin 1 n.c.
                                          pin 4 (Y) = VBUS_OK

VBUS_OK --+--> U301 pin 27 (VBUS_DET)
          +-- R305 10 k --+-- HUB_RST_N --> U301 pin 26 (RESET_N)
                          +-- C305 100 nF -> GND
                          +-- U306 pin 2 (TLV803S RESET, open drain)
U306 TLV803SDBZR: pin 3 VDD = +3V3 (C304 100 nF), pin 1 GND

U301 pin 12 (PRTPWR1) = LEAFA_PWR --+-- R322 10 k -> GND
                                    +-- R324 1 k --+-- LEAFA_EN --> U302 pins 26 (RESET_N) and 27 (VBUS_DET)
                                                   +-- C321 100 nF -> GND   (at U302)
U301 pin 16 (PRTPWR2) = LEAFB_PWR --+-- R323 10 k -> GND
                                    +-- R325 1 k --+-- LEAFB_EN --> U303 pins 26 and 27
                                                   +-- C322 100 nF -> GND   (at U303)
```

Pin numbers: U305 from DS-LVC Table 3 (TSSOP5: 1 n.c., 2 A, 3 GND, 4 Y, 5 VCC) and EE; U306 from
DS-803 pin table (TLV803 DBZ: 1 GND, 2 RESET, 3 VDD) and EE.

How it works.

* `VBUS_OK` is a clean 3.3 V logic copy of "host VBUS present". Thresholds (appendix A calc 5):
  guaranteed high above VBUS = 3.31 V, guaranteed low below 1.48 V; a host port delivers
  4.40-5.5 V. Filter time constant 4.0 ms. The divider loads VBUS with 30 uA.
* U306 holds `HUB_RST_N` low until +3V3 has been above 2.93 V (2.87-2.99 V) for 200 ms
  (120-280 ms) (DS-803 7.5/7.6). Its open-drain output and the 10 k pull-up **to VBUS_OK** form a
  wired AND: the root hub leaves reset only if 3.3 V is good **and** the host supplies VBUS.
  The TLV803S threshold is slightly below the hub's 3.0 V minimum; the 200 ms delay covers the
  rest of the ramp.
* The root hub's port-power outputs are used as "branch enable": a leaf hub leaves reset and
  sees "VBUS present" only while the host has powered the corresponding root port. DS-2514
  recommends tying VBUS_DET of a hub behind a permanently attached host to a host control output
  (Table 3.3); here that output is the root's PRTPWR.

Resulting states:

| Situation | VBUS_OK | Root U301 | Leaves | Tuner rails | Board draws from the cable | Driven into the cable |
|---|---|---|---|---|---|---|
| DC on, cable unplugged or host off (VBUS 0 V) | 0 | reset: PHY off, pairs high-Z, oscillator stopped, PRTPWR low (DS-2514 5.5.1) | reset | all off | 0 | nothing |
| Host on, DC off | - (U305 unpowered) | unpowered | unpowered | off | 30 uA (divider) | nothing; U305 input is rated 6.5 V at VCC = 0 with IOFF (DS-LVC), no hub pin sees voltage |
| Host on, DC on, before enumeration | 1 | attached, unconfigured, PRTPWR low | reset | off | 30 uA | D+ pull-up only |
| Root configured, root ports powered | 1 | active | attached, then configured | on when the host powers each leaf port | 30 uA | normal traffic |
| Host suspends the bus, VBUS stays on | 1 | suspended (550 uA typ) | suspended | **stay on** (port power is not removed by suspend) | 30 uA | idle |
| Host removes VBUS (S5, cable pulled) | 0 after about 5 ms | reset | reset | off | 0 | nothing |
| USB bus reset (re-enumeration, host reboot) | 1 | PRTPWR negated (DS-2514 5.5.2) | reset | off until re-enumerated | - | - |
| 3.3 V brown-out below 2.93 V | - | reset | reset | off | - | - |

Consequences worth knowing:

* **Back-powering is excluded by construction**: the only parts on `VBUS_UP` are a capacitor, the
  ESD array's rail pin and a 168 k divider; nothing on the board can source current into it, and
  the upstream PHY is in reset whenever VBUS is absent.
* Every enumeration starts with all tuner rails off. The tuners receive power only after the
  host has configured the root, then the leaf, then set PORT_POWER on the leaf port. Each host
  reboot therefore power-cycles all demodulators, which is welcome (they have no reset pin).
* The power subsystem sees load steps: 0 -> four cells -> eight cells within some hundred ms.
* What the USB2514B does by itself when VBUS_DET falls (without the reset gating) is not
  described in DS-2514 beyond removing the D+ pull-up; DS-2517 7.1.2 says of the 7-port sibling
  that this can take "within 10 seconds". The reset gating makes the behaviour immediate and
  documented. If the judge prefers the plain datasheet circuit: tie RESET_N of all three hubs to
  the supervisor alone and VBUS_DET of the leaves to +3V3; the tuners then stay powered after
  the host disappears until the next enumeration (**UNVERIFIED** either way on hardware).
* A noise pulse on `LEAFx_EN` longer than 1 us would reset a leaf; hence R324/C321 (0.1 ms) at
  the leaf and the 10 k pull-down at the source. RESET_N is a Schmitt input (type IS).

### 3.5 Supply pins and decoupling

DS-2514: single 3.3 V supply (3.0-3.6 V), internal regulators for the 1.2 V core and PLL.

Per hub (root shown; leaves use the 33x / 35x numbers):

```
+3V3 -- FB301 (BLM15PX601SN1D) -- +3V3_HUB0 --+-- C310 10 uF 0603
                                              +-- C311..C316 100 nF, one at each of pins 5, 10, 15, 23, 29, 36
pin 14 CRFILT  -- C317 100 nF -- GND
pin 34 PLLFILT -- C318 100 nF -- GND
pin 35 RBIAS   -- R311 12.0 k 1 % -- GND
pin 11 TEST    -- GND
EP             -- GND
```

* CRFILT / PLLFILT: this datasheet revision says each pin "can have up to a 0.1 uF low-ESR
  capacitor to VSS, or be left unconnected". 100 nF is fitted. Older USB251x documents asked for
  1 uF; the 0402 pad takes either. **Check against the current Microchip document before the
  layout is frozen (UNVERIFIED which value the latest revision asks for).**
* Ferrite bead per hub: keeps the hub's 480 Mbit/s switching noise off the 3.3 V rail it shares
  with the tuner cells. Same part as the cells use (C160977, 600 ohm at 100 MHz, 900 mA,
  230 mohm per the catalogue). Drop at 155 mA: 36 mV. The rail must therefore stay above
  3.04 V at the bead input; with a 3.3 V +-3 % rail that holds (3.20 V). Bead plus 10 uF
  resonates near 50 kHz with Q about 1.4 (TC calc 7 for the identical combination).
* Supply current (appendix A calc 4): root 95 / 105 mA, each leaf 145 / 155 mA (typ / max),
  **385 mA typ, 415 mA max for the three hubs = 1.27 W typ.** In reset (no host) 2.3 mA typ,
  4.2 mA max in total. Leaf junction temperature rise 22 K at 0.56 W (theta-JA 40.1 K/W, DS-2514
  Table 6.9, pad soldered to thermal vias).
* U305 and U306 are supplied from +3V3 ahead of the beads.

### 3.6 Port power and over-current (leaf hubs)

One current-limited switch per tuner cell on the 3.3 V feed of the cell (TC Q3: "the cell needs
nothing but its +3V3 entry switched"). n = 1..8, U311..U318:

```
+3V3 ---------- U31n pin 5 (IN)  -- C 100 nF at the pin
PWR_EN_n ------ U31n pin 4 (EN, active high)
OC_N_n -------- U31n pin 3 (OC, open drain, active low)
+3V3_Tn ------- U31n pin 1 (OUT) --> +3V3 entry of cell n;  R 1 k from +3V3_Tn to GND (bleed)
GND ----------- U31n pin 2
```

* Part: TI **TPS2051BDBVR, C24593**, SOT-23-5, stock 44 102. Pinout DBV: 1 OUT, 2 GND, 3 OC,
  4 EN, 5 IN (DS-2051 terminal table; EE symbol agrees). 2.7-5.5 V, 500 mA continuous, current
  limit 0.75-1.25 A (0.7-1.3 A over temperature), 95 / 140 mohm, fault flag deglitched 8 ms
  (4-15), enable VIH 2.0 V / VIL 0.8 V, UVLO 2.0-2.5 V.
* Pin-compatible second source: Diodes **AP2171WG-7, C110466**, stock 92 020 (SOT25: 1 OUT,
  2 GND, 3 FLG, 4 EN, 5 IN; DS-2171). 1.5 A typical limit (1.1-1.9 A), 120 / 170 mohm at
  3.3 V. Its higher limit makes a shorted cell pull more from the rail; TPS2051B is preferred.
* Numbers (appendix A calc 9): drop at the 330 mA design maximum of a cell (TC section 4)
  31 mV typ / 46 mV max; dissipation 15 mW. Charging 100 uF of cell capacitance at the minimum
  current limit while the cell already draws 330 mA takes 0.9 ms, well below the 4 ms minimum
  flag deglitch plus the hub's 8 ms over-current filter (default OC_TIMER, DS-2514 5.1.8), so
  switch-on does not raise a false over-current.
* Neither switch has an output discharge. The 1 k bleed resistor (3.3 mA, 11 mW) pulls a rail
  with 100 uF below 0.3 V within 240 ms even if the hung chip draws nothing. Without the
  resistor the demodulator's internal power-on reset might not be re-armed by a short off time.
  A power cycle from software should hold the port off for at least 1 s (uhubctl's default
  delay is 2 s, from memory).
* The 100 uF used in these figures is an assumed upper bound for the capacitance behind one
  switch; the real sum of the cell's 3.3 V capacitors must be put into appendix A calc 9 once
  the cell and power designs are merged.
* Rail inrush: the switch output rises in about 0.6 ms (0.4-1 ms at 2.7 V). C x dV/dt for
  100 uF is 0.55 A per cell; the host powers the four ports of a leaf within a few milliseconds
  (four control requests in a row, LNX `hub_power_on`), so in the worst case the ramps overlap and
  the 3.3 V source sees up to about 2.2 A (four cells) of extra transient current, bounded by
  4 x 1.3 A. The power subsystem must provide that or accept the dip.
* If the power subsystem ends up with one regulator per cell that has an enable pin, `PWR_EN_n`
  can drive that pin directly and U311-U318 disappear; `OC_N_n` then stays open or takes the
  regulator's power-good/fault output if it is open-drain and active-low on fault. This is the
  power subsystem's call; the interface (3.10) is the same.

### 3.7 Upstream port: ESD, common-mode choke, CC, shield

```
J301 A6+B6 -- USB_CONN_DP --+-- U304 pins 3+4 (I/O2) --- L301 pin 1 ... pin 4 --- USB_UP_DP --> U301 pin 31
J301 A7+B7 -- USB_CONN_DM --+-- U304 pins 1+6 (I/O1) --- L301 pin 2 ... pin 3 --- USB_UP_DM --> U301 pin 30
U304 pin 2 -> GND, pin 5 -> VBUS_UP
J301 A5 (CC1) --+-- R301 5.1 k -> GND        J301 B5 (CC2) --+-- R302 5.1 k -> GND
                +-- D301 PESD5V0F1BL -> GND                  +-- D302 PESD5V0F1BL -> GND
J301 shell (4 pegs) -> GND plane directly
```

* **U304 USBLC6-2SC6, C7519** (ST, SOT-23-6L): pins 1/6 = I/O1, 3/4 = I/O2, 2 = GND, 5 = VBUS
  (DS-ESD Fig. 1). 3.5 pF max line-to-ground, IEC 61000-4-2 level 4, stated for "USB 2.0 ports
  up to 480 Mb/s". Each line is routed **through** its pad pair (in at pin 1, out at pin 6; in
  at pin 3, out at pin 4), no stub. Placed within 5 mm of J301, before the choke.
* **L301 ACM2012-900-2P-T001, C307642** (TDK, 2.0 x 1.2 mm): windings 1-4 and 2-3 (DS-CMC circuit
  diagram), 90 ohm typ / 65 min common-mode at 100 MHz, 0.19 ohm, 400 mA, listed for USB 2.0.
  Purpose: the USB cable leaves the board next to a TV antenna feed; common-mode current on it
  radiates in exactly the band being received. Its effect on the High-Speed eye was not
  measured (**UNVERIFIED**; the part family is sold for this use). If it is not wanted, the
  footprint is bridged by routing; do not leave a DNP option with stubs.
* **CC**: R301, R302 5.1 k 1 %. D301, D302 (PESD5V0F1BL, C45961, 0.4 pF, 5.5 V stand-off,
  bidirectional) protect the two contacts that otherwise face the outside world through a
  0402 resistor only. They are optional; cost 0.13 USD.
* **VBUS**: C301 1 uF 50 V (within the 1-10 uF a USB device may present on VBUS); the ESD
  array's pin 5 clamps VBUS transients. A fault that puts more than about 6 V on VBUS (a
  misbehaving power-delivery source) would stress U304; a sink that only presents Rd is never
  offered more than 5 V by a compliant source.
* **Shield**: connect the receptacle shell straight to the ground plane at all four pegs, with
  vias at each peg. Reasons: (1) the board is a receiver, so shield current picked up by the
  cable must return to the plane at the connector instead of finding its way through the
  board; (2) signal ground and shield are joined at the host end anyway, and the antenna
  coax ground is bonded to the same plane through the F connector, so an R-C "isolated" shield
  would not break any ground loop, it would only add impedance at UHF. No ferrite, no R-C
  network. Ground loops between the antenna installation and the PC are a system matter (a
  galvanic isolator in the coax), not something the USB shield can fix.

### 3.8 Status LEDs

Four red 0603 LEDs (KT-0603R, C2286, Basic, VF 1.8-2.4 V), 1 k series, about 1.3 mA each:

| LED | Pin | Wiring | Meaning (DS-2514 Table 3.3) |
|---|---|---|---|
| D310 "HS" | U301 pin 25 HS_IND | pin -> R320 1 k -> anode; cathode -> GND; strap R319 47 k to GND | lit = upstream link is High-Speed. Dark with a host connected = full-speed fallback: nothing will work, check cable/port |
| D311 "HOST" | U301 pin 28 SUSP_IND | pin -> R321 1 k -> anode; cathode -> GND; strap R317 47 k to GND (active high because NON_REM = 10) | lit = root hub configured and not suspended |
| D331 "A" | U302 pin 28 | +3V3_HUB1 -> anode; cathode -> R341 1 k -> pin; strap R337 47 k to +3V3_HUB1 (active low because NON_REM = 11) | lit = leaf A configured and active |
| D351 "B" | U303 pin 28 | as D331 on +3V3_HUB2, R361, R357 | lit = leaf B configured and active |

The LED branches cannot disturb the strap levels: below the LED forward voltage they carry no
current, so the 47 k resistor alone defines the level during sampling. Green LEDs in stock
(C12624, C965804) have 3.1-3.3 V forward voltage and would hardly light from 3.3 V, hence red.
The LEDs are DC-driven; no multiplexing, no EMI. Per-tuner LEDs are the cell's business (TC 2.9).

### 3.9 Component list of the USB subsystem

"B" = Basic, "P" = Preferred Extended (no feeder fee), "E" = Extended. Stock in section 8.

| Ref | Value / part | Pkg | C-number | Lib | Net A | Net B | Note |
|---|---|---|---|---|---|---|---|
| J301 | TYPE-C-31-M-12 | SMD | C165948 | E | see section 2 | | upstream |
| U301-U303 | USB2514B-AEZC-TR | QFN-36 | C16251 | E | see 3.1 | | root, leaf A, leaf B |
| U304 | USBLC6-2SC6 | SOT-23-6 | C7519 | E | see 3.7 | | ESD |
| U305 | 74LVC1G17GW,125 | TSSOP-5 / SOT-353 | C426705 | E | see 3.4 | | VBUS buffer |
| U306 | TLV803SDBZR | SOT-23-3 | C132016 | E | see 3.4 | | 2.93 V supervisor, open drain |
| U311-U318 | TPS2051BDBVR | SOT-23-5 | C24593 | E | see 3.6 | | port switches (alt. AP2171WG-7 C110466) |
| L301 | ACM2012-900-2P-T001 | 2012 | C307642 | E | see 3.7 | | common-mode choke |
| Y301-Y303 | X322524MOB4SI 24 MHz 12 pF | 3225-4 | C70590 | E | Xn_IN | Xn_OUT | pins 2, 4 to GND |
| FB301, FB331, FB351 | BLM15PX601SN1D | 0402 | C160977 | E | +3V3 | +3V3_HUBn | shared BOM line with the cells |
| D301, D302 | PESD5V0F1BL,315 | DFN1006-2 | C45961 | E | CC1 / CC2 | GND | optional |
| D310, D311, D331, D351 | KT-0603R | 0603 | C2286 | B | see 3.8 | | |
| C301 | 1 uF 50 V X5R | 0603 | C15849 | B | VBUS_UP | GND | |
| C302 | 100 nF 16 V X7R | 0402 | C1525 | B | VBUS_SENSE | GND | |
| C303, C304 | 100 nF | 0402 | C1525 | B | +3V3 | GND | at U305, U306 |
| C305 | 100 nF | 0402 | C1525 | B | HUB_RST_N | GND | |
| C310, C330, C350 | 10 uF 10 V X5R | 0603 | C19702 | B | +3V3_HUBn | GND | |
| C311-C316, C331-C336, C351-C356 | 100 nF | 0402 | C1525 | B | +3V3_HUBn | GND | one per supply pin |
| C317, C337, C357 | 100 nF | 0402 | C1525 | B | pin 14 | GND | CRFILT |
| C318, C338, C358 | 100 nF | 0402 | C1525 | B | pin 34 | GND | PLLFILT |
| C319, C320, C339, C340, C359, C360 | 18 pF 50 V C0G | 0402 | C1549 | B | Xn_IN / Xn_OUT | GND | |
| C321, C322 | 100 nF | 0402 | C1525 | B | LEAFA_EN / LEAFB_EN | GND | at the leaf |
| C341-C348 | 100 nF | 0402 | C1525 | B | +3V3 | GND | at pin 5 of U311-U318 |
| R301, R302 | 5.1 k 1 % | 0402 | C25905 | B | CC1 / CC2 | GND | Rd |
| R303 | 68 k 1 % | 0402 | C36871 | P | VBUS_UP | VBUS_SENSE | |
| R304 | 100 k 1 % | 0402 | C25741 | B | VBUS_SENSE | GND | |
| R305 | 10 k | 0402 | C25744 | B | VBUS_OK | HUB_RST_N | |
| R310, R330, R350 | 1 M | 0402 | C26083 | B | Xn_IN | Xn_OUT | DS-2514 Fig. 7.1 |
| R311, R331, R351 | 12.0 k 1 % | 0402 | C25752 | B | pin 35 | GND | RBIAS |
| R312-R315 | 10 k | 0402 | C25744 | B | U301 pins 6, 7, 8, 9 | +3V3_HUB0 | port 3/4 disable |
| R316, R336, R356 | 47 k | 0402 | C25792 | B | pin 22 | +3V3_HUBn | NON_REM1 = 1 |
| R317 | 47 k | 0402 | C25792 | B | U301 pin 28 | GND | NON_REM0 = 0 |
| R337, R357 | 47 k | 0402 | C25792 | B | U302 / U303 pin 28 | +3V3_HUBn | NON_REM0 = 1 |
| R318, R338, R358 | 10 k | 0402 | C25744 | B | pin 24 | GND | CFG_SEL0 = 0 |
| R319, R339, R359 | 47 k | 0402 | C25792 | B | pin 25 | GND | CFG_SEL1 = 0 |
| R320, R321, R341, R361 | 1 k | 0402 | C11702 | B | see 3.8 | | LED series |
| R322, R323 | 10 k | 0402 | C25744 | B | LEAFA_PWR / LEAFB_PWR | GND | strap-safe pull-down |
| R324, R325 | 1 k | 0402 | C11702 | B | LEAFx_PWR | LEAFx_EN | |
| R371-R378 | 1 k | 0402 | C11702 | B | +3V3_Tn | GND | bleed |

Totals: 3 hubs, 11 small ICs, 3 crystals, 1 connector, 1 choke, 3 beads, 2 ESD diodes, 4 LEDs,
48 capacitors, 43 resistors. Catalogue cost at qty-1 prices about 8.7 USD per board, of which
5.44 USD are the hubs and 1.51 USD the port switches. Nine or ten Extended part types
(USB2514B, crystal, USB-C, USBLC6, PESD, 74LVC1G17, TLV803S, TPS2051B, ACM2012, and the bead
already used by the cells).

### 3.10 Interface to the other subsystems

| Net | Direction | Counterpart | Requirement |
|---|---|---|---|
| `+3V3` | in | power | 3.3 V +-3 %, always on while DC is present; 415 mA max for the hubs plus the eight cells through U311-U318; rise time arbitrary (supervisor) |
| `+3V3_Tn` (n = 1..8) | out | cell n `+3V3` entry | switched, <= 46 mV below +3V3 at 330 mA; off (0 V, 1 k to GND) unless the host powers the port; current-limited 0.7-1.3 A |
| `USB_DP_n`, `USB_DM_n` | bidir | cell n, RTL2832U pins 40 (HSDP) / 41 (HSDM) | 90 ohm pair, section 6 |
| `GND` | - | all | single plane |
| `PWR_EN_n`, `OC_N_n` | internal | U311-U318 | 3.3 V CMOS / open drain |

---

## 4. USB bandwidth

### 4.1 Transfer type and driver behaviour (verified in LNX)

* `rtl28xxu.c`: `.stream = DVB_USB_STREAM_BULK(0x81, 6, 8 * 512)`: **bulk IN** on endpoint
  0x81, six URBs of 4096 bytes each, resubmitted from the completion handler (`usb_urb.c`).
  No isochronous transfers, so **no bandwidth is reserved**: the stream gets whatever the host
  controller schedules, and a late poll means an overflowing FIFO in the demodulator.
* `dvb_usb_core.c`: on a High-Speed link the driver logs "will pass the complete MPEG2 transport
  stream to the software demuxer"; the chip's 32-entry hardware PID filter
  (`DVB_USB_ADAP_HAS_PID_FILTER | ..._CAN_BE_TURNED_OFF`) is used only at full speed or with
  the module parameter `dvb_usb_v2.force_pid_filter_usage=1`. So by default **each tuner sends
  the whole multiplex, null packets included, at the constant channel bit rate**, whether one
  service or all are being recorded.

### 4.2 Bit rate of one DVB-T multiplex

Formula of EN 300 744 (useful bit rate), computed in appendix A calc 1:

| Mode (8 MHz channel) | Mbit/s | 7 MHz channel (VHF III) |
|---|---|---|
| 64-QAM, 7/8, GI 1/32 (highest the standard allows) | **31.67** | 27.71 |
| 64-QAM, 3/4, GI 1/8 | 24.88 | 21.77 |
| 64-QAM, 2/3, GI 1/32 | 24.13 | 21.11 |
| 64-QAM, 3/4, GI 1/4 | 22.39 | 19.59 |
| 64-QAM, 2/3, GI 1/4 | 19.91 | 17.42 |
| 16-QAM, 2/3, GI 1/4 | 13.27 | 11.61 |
| QPSK, 1/2, GI 1/4 (lowest) | 4.98 | 4.35 |

Networks are planned for coverage, not for maximum rate; the modes in public use lie between
about 13 and 25 Mbit/s (which country uses which mode is from memory and **UNVERIFIED**; the
target network's actual mode should be put into the table). 31.67 Mbit/s is the bound the
hardware must not fall over at.

### 4.3 Capacity of a High-Speed bus for bulk IN

* USB 2.0 Table 5-10: a 512-byte bulk transaction costs 512 + 55 bytes of bus time; 13 fit in a
  125 us microframe: **53.25 MB/s = 426 Mbit/s**, the theoretical ceiling.
* With the two on-board hub tiers, a 5 m cable and every turnaround at its permitted maximum
  (192 bit times), one transaction takes 5059 bit times: **11 packets per microframe =
  45.1 MB/s = 360 Mbit/s** (appendix A calc 2). One more external hub in front still gives 11.
  With typical turnarounds: 12 packets, 393 Mbit/s.
* xHCI and EHCI controllers serve the active bulk endpoints in turn; an endpoint without data
  answers NAK, which costs about 0.6 us (token, gap, handshake, gap = 288 bit times). No hub in
  the path buffers or reschedules HS data. (Round-robin service is the general behaviour of these
  controllers; it was not checked per controller model.)

### 4.4 Demand against capacity

| 8 tuners, each receiving | Sum | Packets per microframe | Load on 360 Mbit/s (conservative) | Load on 426 Mbit/s (spec table) | Headroom factor (conservative) |
|---|---|---|---|---|---|
| 64-QAM 7/8 1/32 (standard maximum) | **253.3 Mbit/s** = 31.67 MB/s | 7.73 | **70 %** | 59 % | 1.42 |
| 64-QAM 3/4 1/8 | 199.1 Mbit/s | 6.07 | 55 % | 47 % | 1.81 |
| 64-QAM 2/3 1/32 | 193.0 Mbit/s | 5.89 | 54 % | 45 % | 1.87 |
| 64-QAM 2/3 1/4 | 159.2 Mbit/s | 4.86 | 44 % | 37 % | 2.26 |
| 16-QAM 2/3 1/4 | 106.2 Mbit/s | 3.24 | 29 % | 25 % | 3.40 |

Per tuner at the maximum: 7 732 packets/s, i.e. 0.97 packets per microframe; one URB every
1.03 ms; 7 732 URB completions per second for eight tuners; the six queued URBs hold 6.2 ms of
stream.

Reference points for the same bus:

* A single RTL2832U in SDR mode delivers 38.4 Mbit/s at 2.4 MS/s and 51.2 Mbit/s at 3.2 MS/s
  over the same endpoint, more than any DVB-T multiplex. The per-device rate is therefore not
  the question; only the sum is.
* A commercial five-receiver RTL-SDR board with an on-board USB 2.0 hub is stated by its vendor
  to run all five at 2.56 MS/s over one cable: 204.8 Mbit/s. (Web search result, vendor FAQ;
  the page itself could not be fetched, so this is **second-hand**.)
* One HackRF streams 20 MS/s = 320 Mbit/s over High-Speed bulk (common knowledge, **UNVERIFIED**
  here), which shows that hosts can come close to the ceiling for a single device.

### 4.5 Is eight on one bus safe? Honest margins

* **In the modes actually broadcast (up to about 25 Mbit/s): yes, with a factor 1.8 or more of
  headroom on the conservative capacity.** The load (159-199 Mbit/s) is about that of the
  vendor-stated working point of the five-receiver board (205 Mbit/s).
* **At the theoretical maximum (253 Mbit/s): the arithmetic leaves a factor 1.4 (conservative)
  to 1.7 (spec table), and I know of no measurement of eight bulk streams at this sum.** It
  should work on a healthy xHCI port; it is not proven.
* What can eat the margin, in order of likelihood:
  1. **Sharing the High-Speed bus.** The figures assume the board is alone on its root port.
     Behind a dock, a monitor hub or a front-panel hub it competes with disks, cameras and
     network adapters, and an old single-TT hub with full-speed traffic can stall the bus for
     whole microframes. Rule for the user: plug into a port on the machine itself.
  2. **Host controller and CPU.** Each xHCI root port is its own HS bus, so two boards need two
     ports but nothing else. Small ARM boards with a software-heavy controller (the kind that
     takes an interrupt per microframe) and hosts already saturated by 7 700 URB completions and
     250 Mbit/s of software demultiplexing per second are the realistic failure cases. An x86
     machine is not.
  3. **Demodulator FIFO depth.** Unknown (**UNVERIFIED**, not in the Realtek datasheet). At the
     maximum each tuner must be polled about once per microframe on average; a round of eight
     endpoints takes less than one microframe at 11 packets per microframe, so only host stalls
     longer than the FIFO depth cause loss.
  4. **Signal integrity.** Every corrupted packet is retried and costs a slot; a marginal link
     turns headroom into continuity errors long before it fails outright. Hence section 6.
* Levers if a particular host is too slow, none of which needs hardware:
  `force_pid_filter_usage=1` makes each tuner send only the selected PIDs (up to 32 per tuner;
  two HD services per tuner would be about 128 Mbit/s in total; it is a load-time parameter of
  the `dvb_usb_v2` module), and `dvb_usb_rtl28xxu.disable_rc=1` removes the 200 ms infrared
  polling of eight devices from the control traffic (the driver's own comment: "disable IR
  interrupts in order to avoid SDR sample loss").
* **Close this on the prototype, not on paper**: tune eight tuners to the densest available
  multiplex, record the full transport stream from all eight for 24 h, and count continuity
  errors (pass: zero attributable to USB; `usbmon` shows NAK/timeouts if in doubt). Repeat on
  the weakest host the product is meant for.

I do not recommend a second upstream connector as a default (it contradicts the one-cable
requirement, and the numbers do not call for it), but see Q1.

---

## 5. Switching each tuner's supply from its hub port

**Recommendation: yes, per tuner, as specified in 3.6.**

| | Per-port switching (recommended) | Ganged per leaf (4 tuners at once) | No switching |
|---|---|---|---|
| Recover one hung demodulator from software | yes, the other seven keep recording | interrupts three healthy tuners | no; someone has to pull the DC plug |
| Tuners off when no host is connected | yes (3.4) | yes | no: eight cells stay powered (7.3 W typ in receive, TC section 4; idle draw of the RTL2832U is undocumented) |
| A shorted cell | isolated, limited to 1.3 A, reported to the host as over-current on that port | takes its bank down | takes the 3.3 V rail down |
| Extra parts | 8 x SOT-23-5, 8 x 100 nF, 8 x 1 k | 2 switches | none |
| Cost (qty 1) | 1.51 USD + one Extended part type | 0.4 USD | 0 |
| Hub requirement | individual PRTPWR / OCS_N: USB2514B | any | any |
| Supply drop | <= 46 mV at 330 mA | larger current per switch | 0 |

Why it is worth it here specifically:

1. The RTL2832U has **no reset pin**; TC 2.8 states that removing 3.3 V is the only hardware
   recovery. A product meant to run unattended with eight of them needs that recovery without
   a visit. Consumer demodulators do hang now and then in continuous service (general
   experience; no failure rate is known for this chip, **UNVERIFIED**).
2. The board is self-powered. Without port switching it would dissipate the full tuner power
   around the clock even with the PC off.
3. The incremental cost is 1.5 USD on a board whose hub ICs were chosen partly for this.

How Linux uses it (hub paths are examples for a board on port 4 of bus 1):

* Kernel 6.0 and later, no extra tool: `echo 1 > /sys/bus/usb/devices/1-4.1:1.0/1-4.1-port3/disable`
  then `echo 0 > ...` (LNX `drivers/usb/core/port.c`: `disable_store` calls
  `usb_hub_set_port_power`). This cycles tuner T3.
* `uhubctl -l 1-4.1 -p 3 -a cycle -d 2`. uhubctl lists 0424:2514 hubs as compatible (seen in a
  web search of its compatibility list; the list itself could not be fetched: **second-hand**).
  A reported case where a 0424:2514 hub "switched" without cutting power concerned a product
  whose board had no switch behind PRTPWR; this board has one per port.
* Cycling root port 1 or 2 (`1-4-port1`) hard-resets a whole leaf hub and its four tuners.
* Over-current events appear in the kernel log ("over-current condition" on the port) and in
  `over_current_count` in sysfs; the hub driver re-powers the port after 100 ms (LNX `hub.c`
  `port_event`).

Caveats: the strap sharing on PRTPWR (3.2); the power-up transient on the 3.3 V rail (3.6); a
tuner that is powered off disappears from `/dev/dvb` and reappears with a new adapter number
unless udev rules pin the numbering by port path or by the EEPROM serial (TC 2.9).

---

## 6. Routing, placement, port map

### 6.1 Port number -> tuner number

| Tuner | Hub | Hub port | D- / D+ pins | PRTPWR pin | OCS_N pin | Switch | Linux path below the board's root hub `R` |
|---|---|---|---|---|---|---|---|
| leaf A | U301 | 1 | 1 / 2 | 12 (`LEAFA_PWR`) | - | - | `R.1` |
| leaf B | U301 | 2 | 3 / 4 | 16 (`LEAFB_PWR`) | - | - | `R.2` |
| T1 | U302 | 1 | 1 / 2 | 12 | 13 | U311 | `R.1.1` |
| T2 | U302 | 2 | 3 / 4 | 16 | 17 | U312 | `R.1.2` |
| T3 | U302 | 3 | 6 / 7 | 18 | 19 | U313 | `R.1.3` |
| T4 | U302 | 4 | 8 / 9 | 20 | 21 | U314 | `R.1.4` |
| T5 | U303 | 1 | 1 / 2 | 12 | 13 | U315 | `R.2.1` |
| T6 | U303 | 2 | 3 / 4 | 16 | 17 | U316 | `R.2.2` |
| T7 | U303 | 3 | 6 / 7 | 18 | 19 | U317 | `R.2.3` |
| T8 | U303 | 4 | 8 / 9 | 20 | 21 | U318 | `R.2.4` |

`R` is the path of U301, e.g. `1-4`; then T3 is `1-4.1.3`. **The tuner number is defined by this
table and the silkscreen follows it**, not the other way round: all four downstream ports leave
the package on one edge in pin order (pins 1-9), so the cell nearest pin 1 of a leaf is its
port 1. The layout must take the four pairs straight off that edge in order; it must not cross
pairs to obtain a nicer numbering. If the floorplan makes the physical order of a bank run the
other way, renumber the tuners of that bank in this table and in the udev rules.

D+/D- cannot be swapped by strap (the hub's Port Swap register 0xFA exists only in the
EEPROM/SMBus configuration modes, DS-2514 5.1.29). At the hub D- is the lower pin number of each
pair; at the RTL2832U D+ is pin 40 and D- pin 41. Orient the cells so the pair arrives without
a twist; if one is unavoidable it costs one layer change of both lines (6.2 rule 4).

### 6.2 Rules

1. **Geometry.** 90 ohm differential (USB 2.0 allows +-15 %), microstrip on L1 referenced to the
   unbroken L2 ground. For the stack-up TC assumes (JLC04161H-7628: L1-L2 prepreg 0.2104 mm,
   Dk 4.4, 35 um copper) a 2-D field solution (appendix B, checked against a 50 ohm single
   line) gives **w = 0.28 mm, gap = 0.20 mm: 90.6 ohm** with solder mask (95 ohm bare),
   common-mode impedance 32 ohm (USB asks for 30 ohm +-30 %). On the thin-prepreg stack
   (JLC04161H-3313, 0.0994 mm, Dk 4.1): w = 0.14 mm, gap = 0.15 mm, 90.1 ohm. **These are my
   numbers, not JLC's; the PCB engineer must take the final width/gap from JLC's impedance
   calculator for the ordered stack-up and order impedance control.** Any of the tabulated
   candidates stays within 76.5-103.5 ohm even with +-10 % fabrication tolerance.
2. **Reference plane.** L2 solid ground under the full length of every pair, no slot, no plane
   edge within 2 mm, no routing in L2. HS pairs run on **L1 only**. L4 is referenced to the L3
   power layer in a standard 4-layer build and is not acceptable for these pairs unless L3 is
   ground under them.
3. **Lengths.** Connector to U301: <= 50 mm including ESD array and choke (this segment adds to
   a 5 m cable). U301 to each leaf: <= 120 mm. Leaf to tuner: <= 100 mm. No matching between
   pairs is needed. Loss is negligible at these lengths (<= 0.5 dB per 100 mm at 240 MHz,
   appendix A calc 10); the limits exist to keep the pairs out of the RF area.
4. **Vias.** None is the target. At most two per line per segment (one layer change), both
   lines changing at the same place, with a ground via within 1 mm of each signal via.
5. **Intra-pair mismatch.** <= 0.25 mm from hub pin to device pin (1.4 ps, 0.07 % of a bit; TC
   section 5 item 11 allots 0.15 mm of it to the part inside the cell); never more than 1.25 mm. Compensate where the mismatch arises (at the bend or the pin escape), with bumps of
   at most 3 w.
6. **Coupling.** Gap between the two lines constant; >= 0.9 mm (3 w) to another pair, >= 1.0 mm
   (5 h) to any other signal, >= 2 mm to crystals, to the cells' 1.2 V switcher nodes and to
   the 28.8 MHz clock nets. Nothing crosses a pair on L1; crossings on L4 only, with L2 in
   between.
7. **No stubs, no test points, no series parts** on any pair. The ESD array is routed through
   its pads; the choke sits in line. Pads of unused port pins on U301 carry only their strap
   resistor, placed at the pin.
8. **Bends** 45 degrees or arcs, no 90 degree corners; pin escapes from the 0.5 mm pitch QFN
   may neck down to 0.2 mm lines for at most 2 mm.
9. **Ground.** Exposed pad of each hub: 3 x 3 vias (0.3 mm drill) into L2. A row of ground vias
   at <= 5 mm pitch (lambda/20 in FR-4 at 862 MHz is about 8 mm) between the digital strip and
   the RF section.
10. **Decoupling.** Each 100 nF within 1.5 mm of its supply pin, current path pin - capacitor -
    via; RBIAS resistor at the pin with its own ground via, nothing routed near it; crystal and
    its two capacitors within 5 mm of pins 32/33 on a small local ground island tied to L2 by
    vias, no other net under the crystal on L1.

### 6.3 Placement

* The pin-out of the USB2514B suits a strip layout: downstream ports on one edge (pins 1-9),
  upstream port and crystal on the next (pins 28-36), power-control pins on the other two
  (pins 10-27).
* **Digital strip** along the board edge opposite the antenna input and the splitter: J301 in
  the middle of that edge, U301 within 30 mm of it, U302 centred on its four cells (T1-T4) on one
  side, U303 centred on T5-T8 on the other. Each leaf's pin 1-9 edge faces its cells; the cells
  present their USB/power edge to the strip (TC section 5 item 14: "RF port on one short edge,
  USB and +3V3 on the other").
* With the cell pitch of 27.5 mm that TC section 5 item 14 targets (cells side by side, USB edge
  towards the strip) a bank of four spans 110 mm; the four pairs of a bank are then roughly 20-25,
  20-25, 45-55 and 45-55 mm long and the two root-to-leaf pairs 60-70 mm. (Estimate; depends on
  the floorplan.)
* Distances demanded by the other subsystems: hub crystals and USB traces of other cells at
  least 15 mm from any RF_IN node (TC section 5 item 13); hubs, their crystals and J301 at least
  20 mm from the antenna input chain (`02_rf_frontend.md`, layout rules).
* Port switches U311-U318 next to the +3V3 entry of their cell; `PWR_EN_n` / `OC_N_n` are slow
  signals and may run on L4.
* Crystals on the side of each hub that faces away from the cells and the RF input.
* U304, L301, R301/R302, D301/D302 within 10 mm of J301. U305, U306 anywhere near U301.
* LEDs at the board edge next to J301.

---

## 7. EMI notes specific to this board

* High-Speed data is broadband noise: NRZI at 480 Mbit/s has a sinc-squared spectrum with nulls
  at multiples of 480 MHz; 470-862 MHz lies in its second lobe (peak near 720 MHz, 13 dB below
  the main lobe). With eight streams the bus is busy most of the time. Differential routing
  over an unbroken plane, the via fence, the cell shields (TC) and the choke at the cable are
  the countermeasures; none is optional.
* Crystal harmonics of 24 MHz inside 470-862 MHz: 480, 504, ... 840 MHz (16 lines), each 2 MHz
  above the lower edge of UHF channels 22, 25, 28, ... 67; inside VHF III: 192 and 216 MHz
  (appendix A calc 11). They are narrow carriers; COFDM loses at most a few of 6 817 carriers
  to each. Their level at the tuner inputs depends on layout and cannot be predicted here; the
  prototype must be checked channel by channel with the hubs running against the hubs in reset
  (unplug USB, tuners are then off too, so this test needs the rails forced on: provide a
  test pad on each `PWR_EN_n`, or compare signal-to-noise figures with one tuner active against
  eight active).
* With no host connected the three oscillators and all PHYs are stopped (3.4).

---

## 8. Parts with catalogue data (jlc.py, 2026-12-01)

| Role | MPN | C-number | Stock | Library | USD qty 1 | USD qty 100 | Qty/board |
|---|---|---|---|---|---|---|---|
| Hub (root, 2 x leaf) | USB2514B-AEZC-TR | C16251 | 15 630 | Extended | 1.8135 | 1.1751 | 3 |
| Hub, alternates on the same footprint | USB2514BI-AEZG-TR / USB2514BT-I/M2 / USB2514B-I/M2 | C58940 / C510949 / C220679 | 4 452 / 5 545 / 2 560 | Extended | 2.28 / 2.39 / 2.46 | 1.46 / 1.53 / 1.62 | (3) |
| Crystal 24 MHz 12 pF 3225 | X322524MOB4SI | C70590 | 335 212 | Extended | 0.0898 | 0.0706 | 3 |
| USB-C receptacle 16P | TYPE-C-31-M-12 | C165948 | 379 641 | Extended | 0.1875 | 0.1481 | 1 |
| USB-B alternative | USB-B01 | C498173 | 30 797 | Extended | 0.2208 | 0.1745 | (1) |
| ESD array D+/D-/VBUS | USBLC6-2SC6 | C7519 | 30 416 | Extended | 0.1525 | 0.1154 | 1 |
| ESD diode CC (optional) | PESD5V0F1BL,315 | C45961 | 119 721 | Extended | 0.0672 | 0.0527 | 2 |
| Common-mode choke | ACM2012-900-2P-T001 | C307642 | 8 520 | Extended | 0.4448 | 0.3135 | 1 |
| Schmitt buffer | 74LVC1G17GW,125 | C426705 | 23 231 | Extended | 0.089 | 0.07 | 1 |
| Supervisor 2.93 V open drain | TLV803SDBZR | C132016 | 30 475 | Extended | 0.1904 | 0.1548 | 1 |
| Port power switch | TPS2051BDBVR | C24593 | 44 102 | Extended | 0.1889 | 0.1458 | 8 |
| Port power switch, alternate | AP2171WG-7 | C110466 | 92 020 | Extended | 0.197 | 0.1573 | (8) |
| Ferrite bead | BLM15PX601SN1D | C160977 | 84 114 | Extended | 0.0141 | 0.0141 | 3 |
| LED red 0603 | KT-0603R | C2286 | 8 208 699 | Basic | 0.0077 | 0.0077 | 4 |
| 12 k 1 % 0402 | 0402WGF1202TCE | C25752 | 819 166 | Basic | 0.0013 | - | 3 |
| 10 k 1 % 0402 | 0402WGF1002TCE | C25744 | 29 572 487 | Basic | 0.001 | - | 10 |
| 47 k 1 % 0402 | 0402WGF4702TCE | C25792 | 4 618 462 | Basic | 0.0019 | - | 9 |
| 100 k 1 % 0402 | 0402WGF1003TCE | C25741 | 10 510 717 | Basic | 0.0013 | - | 1 |
| 68 k 1 % 0402 | 0402WGF6802TCE | C36871 | 967 144 | Preferred Extended | 0.0012 | - | 1 |
| 5.1 k 1 % 0402 | 0402WGF5101TCE | C25905 | 4 825 117 | Basic | 0.0008 | - | 2 |
| 1 k 1 % 0402 | 0402WGF1001TCE | C11702 | 24 540 793 | Basic | 0.001 | - | 14 |
| 1 M 1 % 0402 | 0402WGF1004TCE | C26083 | 2 916 767 | Basic | 0.0011 | - | 3 |
| 100 nF 16 V X7R 0402 | CL05B104KO5NNNC | C1525 | 25 931 453 | Basic | 0.0035 | - | 38 |
| 18 pF 50 V C0G 0402 | 0402CG180J500NT | C1549 | 879 726 | Basic | 0.0018 | - | 6 |
| 10 uF 10 V X5R 0603 | CL10A106KP8NNNC | C19702 | 11 846 118 | Basic | 0.0111 | - | 3 |
| 1 uF 50 V X5R 0603 | CL10A105KB8NNNC | C15849 | 16 083 297 | Basic | 0.0136 | - | 1 |

Hub ICs considered and not used are listed with C-number, stock and price in section 1.2.

---

## 9. Not verified

1. Behaviour of the USB2514B's PRTPWR outputs when VBUS_DET alone goes low (made irrelevant by
   the reset gating, 3.4).
2. CRFILT / PLLFILT capacitor value in the latest Microchip revision of the datasheet (this copy
   is the 2012 SMSC revision 2.2).
3. Whether a 3.3 V rise slower than 400 us is acceptable when RESET_N is held low throughout
   (the design assumes yes, on the wording of DS-2514 5.5.1; the datasheet does not say so in
   one sentence).
4. Crystal ESR / drive-level requirement of the USB2514B (not in the datasheet).
5. bMaxPower of the RTL2832U default descriptor (affects only the argument in 1.1, not the
   design: the hubs are self-powered either way).
6. RTL2832U bulk FIFO depth and its behaviour when polled late.
7. All throughput figures are computed; none is measured. The five-receiver reference and the
   uhubctl compatibility entry are second-hand (search result summaries).
8. Effect of the common-mode choke and of the USBLC6 on the High-Speed eye; no eye-diagram
   simulation was made.
9. Differential-pair geometry: own field solver with assumed stack-up data, not JLC's calculator.
10. Which DVB-T mode the target network uses.
11. Idle and suspend current of the tuner cells (decides how much power is saved when the host
    suspends with VBUS on).
12. EasyEDA / KiCad footprints of the chosen parts were not compared pad by pad with the
    datasheet land patterns (only pin numbering was cross-checked).
13. GL852G and SL2.1A were not evaluated beyond the catalogue line.
14. Linux facts were read from a mirror of mainline at 7.4-rc5; distribution kernels differ in
    age (the sysfs `disable` attribute needs 6.0 or later).

## 10. Open risks

* **Throughput at the standard's maximum bit rate** (253 Mbit/s on a 360-426 Mbit/s bus) is
  unproven with eight bulk streams; hosts with shared or weak USB will lose packets. Needs the
  soak test of 4.5 and a clear statement in the user documentation (own root port, no docks).
* **In-band interference** from three hubs and their crystals a few centimetres from eight
  UHF front ends; only measurable on the prototype.
* **Strap pins that double as outputs** (PRTPWR/BC_EN, HS_IND/CFG_SEL1, SUSP_IND/NON_REM0): a
  wrong resistor or a leaky load flips a hub into bus-powered mode (tuners rejected by Linux),
  SMBus mode (hub never attaches) or battery-charging mode (port permanently on). First-article
  check: `lsusb -v` must show three hubs, "Self Powered", "Per-port power switching",
  "Per-port overcurrent protection", 2 / 4 / 4 ports.
* **Root PRTPWR used as leaf reset/VBUS_DET** is my construction, not a datasheet application
  circuit. Each step uses documented pin behaviour, but the combination is untested.
* **3.3 V transient** when a leaf powers four cells at once (up to about 2.2 A for a
  millisecond, bounded by 5.2 A).
* **Single 0..85 C commercial hub grade** next to 7 W of tuners; the industrial order codes fit
  the same footprint if the enclosure runs hot.
* **Port 4 of each leaf reported as removable**: cosmetic, but it will be noticed.
* Datasheet of the hub is a 2012 revision obtained through the distributor; a newer errata
  sheet may exist.

## 11. Questions for the judge

* Q1. Accept one High-Speed bus for eight full multiplexes on the basis of section 4 (factor 1.8
  in broadcast modes, 1.4-1.7 at the standard's maximum, to be proven by a soak test)? The
  alternative is a second upstream connector that feeds leaf B directly (selected by a pair of
  0402 links, no stub), which doubles the margin and costs a connector, an ESD array, a choke and
  a VBUS sense; it contradicts "one cable" and is not in this design.
* Q2. Per-tuner power switching as recommended (8 x TPS2051B on the 3.3 V cell feeds), or should
  `PWR_EN_n` drive per-cell regulators if the power design has them?
* Q3. Keep the VBUS-gated reset chain (hubs in reset and tuners off without a host), or the plain
  datasheet circuit (3.4, last-but-one bullet)?
* Q4. USB-C (recommended) or USB-B upstream?
* Q5. Keep the common-mode choke in the upstream pair? It is there for the receiver's sake and
  its effect on the eye is unmeasured.
* Q6. Is "port 4 shows as removable" acceptable, or is an EEPROM-configured hub (all four
  non-removable, own product strings, port swap available) wanted? That adds one programmed
  24C02-class EEPROM per leaf and a production programming step.
* Q7. Four status LEDs (HS, HOST, A, B): keep, reduce to one, or none?

---

## Appendix A. Calculation script and its output

Run with `python3 usb_calc.py` (standard library only). Output below is verbatim, 2026-12-01.

```python
#!/usr/bin/env python3
"""OctoTuner USB subsystem calculations (03_usb_hub.md). Pure stdlib + numpy."""
import math

print("== 1. DVB-T useful TS bitrate (EN 300 744): Rb = N_data*log2(M)*CR*(188/204) / (Tu*(1+GI))")
def dvbt(M_bits, cr, gi, bw=8):
    Tu = 896e-6 * 8.0 / bw            # 8k mode useful symbol time; N_data(8k)=6048 (2k gives same rate)
    return 6048 * M_bits * cr * (188 / 204) / (Tu * (1 + gi)) / 1e6
modes = [("64QAM 7/8 GI1/32 (absolute max)", 6, 7/8, 1/32),
         ("64QAM 3/4 GI1/8", 6, 3/4, 1/8),
         ("64QAM 2/3 GI1/32", 6, 2/3, 1/32),
         ("64QAM 3/4 GI1/4", 6, 3/4, 1/4),
         ("64QAM 2/3 GI1/4", 6, 2/3, 1/4),
         ("16QAM 2/3 GI1/4", 4, 2/3, 1/4),
         ("QPSK 1/2 GI1/4 (absolute min)", 2, 1/2, 1/4)]
rates = {}
for n, m, cr, gi in modes:
    r8, r7 = dvbt(m, cr, gi, 8), dvbt(m, cr, gi, 7)
    rates[n] = r8
    print(f"  {n:34s} 8 MHz: {r8:6.2f} Mbit/s   7 MHz: {r7:6.2f} Mbit/s")

print("\n== 2. USB 2.0 high-speed bulk capacity")
BIT = 1 / 480e6
UF_BITS = 60000                         # 125 us microframe = 7500 bytes
spec_overhead_bytes = 55                # USB 2.0 Table 5-10: HS bulk protocol overhead
n_spec = (7500) // (512 + spec_overhead_bytes)
print(f"  USB 2.0 Table 5-10 model: (512+55) bytes per transaction -> {n_spec} transactions/uframe "
      f"= {n_spec*512*8000/1e6:.2f} MB/s = {n_spec*512*8*8000/1e6:.1f} Mbit/s")
def txn_bits(dev_turn_bits, host_gap_bits, hubs, cable_m, trace_m, stuff=1/126):
    token = 32 + 8 + 16 + 8
    data = 32 + 8 + 512 * 8 * (1 + stuff) + 16 + 8
    ack = 32 + 8 + 8
    one_way_ns = hubs * (36 * BIT * 1e9 + 4) + cable_m * 5.2 + trace_m * 6.0   # hub: 36 bit + 4 ns (USB2 11.7 / 7.1.14.2)
    rt_bits = 2 * one_way_ns * 1e-9 / BIT
    return token + dev_turn_bits + rt_bits + data + host_gap_bits + ack + host_gap_bits, rt_bits
sof_bits = 32 + 8 + 16 + 40 + 88        # SOF packet with 40-bit EOP + gap
for label, dev, host, hubs, cable in [
        ("best case : device turnaround 8 bits, host gaps 88, direct, 1 m cable", 8, 88, 0, 1.0),
        ("spec-like : device turnaround 88 bits, host gaps 88, 2 hub tiers, 2 m cable", 88, 88, 2, 2.0),
        ("worst case: device turnaround 192 bits, host gaps 192, 2 hub tiers, 5 m cable", 192, 192, 2, 5.0),
        ("worst case + one more external hub tier (3 tiers, 5 m + 5 m)", 192, 192, 3, 10.0)]:
    b, rt = txn_bits(dev, host, hubs, cable, 0.25)
    n = (UF_BITS - sof_bits) / b
    nf = math.floor(n)
    print(f"  {label}:\n     {b:7.0f} bit times/transaction (round trip {rt:5.1f} bits) -> {n:5.2f} -> {nf} full packets/uframe"
          f" = {nf*512*8000/1e6:5.2f} MB/s = {nf*512*8*8000/1e6:5.1f} Mbit/s")
cap_cons = 11 * 512 * 8 * 8000 / 1e6
cap_spec = 13 * 512 * 8 * 8000 / 1e6
print(f"  capacities used below: conservative {cap_cons:.1f} Mbit/s (11 pkt/uframe), spec table {cap_spec:.1f} Mbit/s (13 pkt/uframe)")

print("\n== 3. Demand of 8 tuners vs capacity")
for n in ["64QAM 7/8 GI1/32 (absolute max)", "64QAM 3/4 GI1/8", "64QAM 2/3 GI1/32", "64QAM 2/3 GI1/4", "16QAM 2/3 GI1/4"]:
    r = rates[n]; tot = 8 * r
    pk = tot * 1e6 / 8 / 512 / 8000
    print(f"  8 x {n:32s}: {tot:6.1f} Mbit/s = {tot/8:5.2f} MB/s = {pk:4.2f} pkt/uframe"
          f" | load {100*tot/cap_cons:4.0f}% of conservative, {100*tot/cap_spec:4.0f}% of spec-table capacity"
          f" | headroom x{cap_cons/tot:4.2f}")
r = rates["64QAM 7/8 GI1/32 (absolute max)"]
print(f"  per tuner at max: {r*1e6/8/512:6.0f} packets/s = {r*1e6/8/512/8000:4.2f} packets/uframe;"
      f" one 4096-byte URB every {4096*8/(r*1e6)*1e3:4.2f} ms -> {r*1e6/8/4096:5.0f} URB completions/s per tuner,"
      f" {8*r*1e6/8/4096:5.0f}/s for eight; 6 URBs queued = {6*4096*8/(r*1e6)*1e3:4.1f} ms of stream")
print(f"  reference loads on one HS link: 5 x RTL-SDR at 2.56 MS/s (8-bit I/Q) = {5*2.56*2*8:.1f} Mbit/s;"
      f" 1 x RTL-SDR at 2.4 MS/s = {2.4*2*8:.1f} Mbit/s, at 3.2 MS/s = {3.2*2*8:.1f} Mbit/s; HackRF 20 MS/s = {20*2*8:.0f} Mbit/s")
print(f"  PID-filtered fallback: e.g. 8 x 2 HD services at 2 x 8 Mbit/s = {8*16} Mbit/s")

print("\n== 4. Hub supply current (USB2514B DS Tables 6.2-6.7; configured HS = base(1 port) + 25 mA per extra port)")
def hub_i(ports, typ=True):
    return (70 if typ else 80) + 25 * (ports - 1)
root_t, root_m = hub_i(2), hub_i(2, False)
leaf_t, leaf_m = hub_i(4), hub_i(4, False)
tot_t, tot_m = root_t + 2 * leaf_t, root_m + 2 * leaf_m
print(f"  root (2 ports HS): {root_t} typ / {root_m} max mA; leaf (4 ports HS): {leaf_t} typ / {leaf_m} max mA")
print(f"  three hubs configured: {tot_t} mA typ / {tot_m} mA max = {tot_t*3.3/1e3:.2f} W typ / {tot_m*3.6/1e3:.2f} W max (at 3.6 V)")
print(f"  three hubs in reset (host absent): 3 x 0.75 = {3*0.75:.2f} mA typ, 3 x 1.4 = {3*1.4:.1f} mA max; suspend 3 x 0.55 = {3*.55:.2f} typ / {3*1.2:.1f} max mA")
print(f"  leaf junction rise: P = {leaf_m*3.6/1e3:.2f} W x 40.1 K/W = {leaf_m*3.6/1e3*40.1:.0f} K above ambient (DS Table 6.9, still air)")

print("\n== 5. VBUS sense divider and thresholds (74LVC1G17 Nexperia Table 8, VCC 3.0 V: VT+ 1.29..1.71, VT- 0.88..1.24 V)")
Rt, Rb = 68e3, 100e3
k = Rb / (Rt + Rb)
print(f"  divider {Rt/1e3:.0f}k/{Rb/1e3:.0f}k: ratio {k:.3f}; VBUS 5.0 -> {5*k:.2f} V, 4.40 -> {4.4*k:.2f} V, 5.5 -> {5.5*k:.2f} V; load on VBUS {5/(Rt+Rb)*1e6:.0f} uA")
# VT+ at VCC=3.6 V extrapolated linearly between the 3.0 V and 4.5 V rows
vtp36 = 1.71 + (2.36 - 1.71) * (3.6 - 3.0) / 1.5
print(f"  'present' guaranteed above VBUS = VT+max/ratio = {1.71/k:.2f} V (VCC 3.0) .. {vtp36/k:.2f} V (VCC 3.6, interpolated VT+max {vtp36:.2f} V)")
print(f"  'absent' guaranteed below VBUS = VT-min/ratio = {0.88/k:.2f} V")
C = 100e-9; Rth = Rt * Rb / (Rt + Rb)
print(f"  filter: Rth {Rth/1e3:.1f}k x 100 nF = {Rth*C*1e3:.1f} ms; rise to VT+max(1.71 V) from 0 with 5 V: "
      f"{-Rth*C*math.log(1-1.71/(5*k))*1e3:.1f} ms; fall from {5*k:.2f} V to VT-min 0.88 V: {-Rth*C*math.log(0.88/(5*k))*1e3:.1f} ms")
print(f"  current into an unpowered input worst case: 5.5 V / {Rt/1e3:.0f}k = {5.5/Rt*1e6:.0f} uA (74LVC1G17 has IOFF, input rated to 6.5 V at VCC = 0)")

print("\n== 6. Crystal load capacitors (USB2514B DS Fig. 7.2: C1 = 2*(CL-C0) - CS1, C0 := 0 per Note 7.1)")
for CL in (12, 18):
    for CS in (4, 6, 8):
        print(f"  CL {CL} pF, stray CS {CS} pF -> C1 = C2 = {2*CL-CS} pF")
print("  chosen: CL 12 pF crystal, C1 = C2 = 18 pF (CS assumed 6 pF: pin <= 6 pF per DS Table 6.8 minus margin, plus ~1-2 pF trace)")
for CS in (3, 6, 9):
    cl_eff = (18 + CS) / 2
    print(f"    actual CS {CS} pF -> effective CL {cl_eff:.1f} pF (error {cl_eff-12:+.1f} pF; at ~15 ppm/pF pulling = {15*(cl_eff-12):+.0f} ppm, limit +/-350 ppm)")

print("\n== 7. Strap levels with pin leakage 10 uA (DS Table 6.1)")
for R in (10e3, 47e3, 100e3):
    print(f"  {R/1e3:.0f}k: strap-low level {10e-6*R:.2f} V (VIL max 0.8 V); strap-high level {3.0-10e-6*R:.2f} V at VDD 3.0 (VIH min 2.0 V)")

print("\n== 8. LED currents (3.3 V, VF green ~2.0 V, red ~1.9 V assumed)")
for R in (1e3, 2.2e3):
    print(f"  R {R/1e3:.1f}k: {(3.3-2.0)/R*1e3:.2f} mA")

print("\n== 9. Port power switch on a tuner cell (TPS2051BDBVR DS: rDS(on) 95 typ / 140 max mOhm, IOS 0.7..1.3 A)")
for I in (0.277, 0.330):
    print(f"  I = {I*1e3:.0f} mA: drop {I*0.095*1e3:.0f} mV typ / {I*0.140*1e3:.0f} mV max; dissipation {I*I*0.140*1e3:.0f} mW max")
print(f"  bleed resistor 1 k on each switched rail: {3.3/1e3*1e3:.1f} mA, {3.3**2/1e3*1e3:.0f} mW; with 100 uF cell capacitance tau = {1e3*100e-6*1e3:.0f} ms,"
      f" 3.3 V -> 0.3 V in {-1e3*100e-6*math.log(0.3/3.3)*1e3:.0f} ms (no other load)")
print(f"  eight cells shorted simultaneously (not credible): 8 x 1.3 A = {8*1.3:.1f} A; one shorted cell: <= 1.3 A until thermal shutdown")

print(f"  inrush: time to charge the cell capacitance at the 0.7 A minimum current limit with the full 0.33 A load already drawn:")
for C in (47e-6, 100e-6, 220e-6):
    print(f"    C = {C*1e6:.0f} uF: {C*3.3/(0.7-0.33)*1e3:.2f} ms (OC flag deglitch 4 ms min + hub OC filter 8 ms)")

print("\n== 10. Skew and length budget")
v = 3e8 / math.sqrt(3.0)                # mm: microstrip eeff ~3.0 from the field solver (with mask)
ps_per_mm = 1e12 / v / 1e3
print(f"  propagation: eeff 3.0 -> {ps_per_mm:.2f} ps/mm; UI = {BIT*1e12:.0f} ps")
for mm in (0.25, 0.5, 1.25, 3.8):
    print(f"  intra-pair mismatch {mm} mm = {mm*ps_per_mm:.1f} ps = {100*mm*ps_per_mm/(BIT*1e12):.2f}% UI")
for L in (50, 100, 150):
    print(f"  length {L} mm: delay {L*ps_per_mm/1e3:.2f} ns; loss at 240 MHz <= ~{0.05*L/10:.2f} dB (0.05 dB/cm assumed, FR-4 outer layer)")
print(f"  one-way delay budget hub-to-device used in section 2: 0.25 m trace = {250*ps_per_mm/1e3:.2f} ns (actual plan < 0.12 m)")
print(f"  stub rule: lambda/20 in the dielectric at 1.2 GHz (5th harmonic of the 240 MHz fundamental) = {v/1.2e9/20*1e3:.1f} mm -> keep stubs < 2 mm")

print("\n== 11. Spectrum notes")
print("  HS NRZI data: sinc^2 envelope, nulls at n x 480 MHz; band 470-862 MHz lies in the 2nd lobe (peak near 720 MHz, -13 dB re main lobe)")
h = [n for n in range(1, 40) if 470 <= 24 * n <= 862]
print(f"  24 MHz crystal harmonics inside 470-862 MHz: n = {h[0]}..{h[-1]} -> {', '.join(str(24*n) for n in h)} MHz")
ch = lambda f: 21 + int((f - 470) // 8)
print("  UHF channels hit (8 MHz raster, ch21 = 470-478 MHz): " + ", ".join(f"{24*n}->ch{ch(24*n)}" for n in h))
h2 = [n for n in range(1, 10) if 174 <= 24 * n <= 230]
print(f"  24 MHz harmonics inside VHF III 174-230 MHz: {', '.join(str(24*n) for n in h2)} MHz")
```

```text
== 1. DVB-T useful TS bitrate (EN 300 744): Rb = N_data*log2(M)*CR*(188/204) / (Tu*(1+GI))
  64QAM 7/8 GI1/32 (absolute max)    8 MHz:  31.67 Mbit/s   7 MHz:  27.71 Mbit/s
  64QAM 3/4 GI1/8                    8 MHz:  24.88 Mbit/s   7 MHz:  21.77 Mbit/s
  64QAM 2/3 GI1/32                   8 MHz:  24.13 Mbit/s   7 MHz:  21.11 Mbit/s
  64QAM 3/4 GI1/4                    8 MHz:  22.39 Mbit/s   7 MHz:  19.59 Mbit/s
  64QAM 2/3 GI1/4                    8 MHz:  19.91 Mbit/s   7 MHz:  17.42 Mbit/s
  16QAM 2/3 GI1/4                    8 MHz:  13.27 Mbit/s   7 MHz:  11.61 Mbit/s
  QPSK 1/2 GI1/4 (absolute min)      8 MHz:   4.98 Mbit/s   7 MHz:   4.35 Mbit/s

== 2. USB 2.0 high-speed bulk capacity
  USB 2.0 Table 5-10 model: (512+55) bytes per transaction -> 13 transactions/uframe = 53.25 MB/s = 426.0 Mbit/s
  best case : device turnaround 8 bits, host gaps 88, direct, 1 m cable:
        4495 bit times/transaction (round trip   6.4 bits) -> 13.31 -> 13 full packets/uframe = 53.25 MB/s = 426.0 Mbit/s
  spec-like : device turnaround 88 bits, host gaps 88, 2 hub tiers, 2 m cable:
        4732 bit times/transaction (round trip 163.1 bits) -> 12.64 -> 12 full packets/uframe = 49.15 MB/s = 393.2 Mbit/s
  worst case: device turnaround 192 bits, host gaps 192, 2 hub tiers, 5 m cable:
        5059 bit times/transaction (round trip 178.1 bits) -> 11.82 -> 11 full packets/uframe = 45.06 MB/s = 360.4 Mbit/s
  worst case + one more external hub tier (3 tiers, 5 m + 5 m):
        5159 bit times/transaction (round trip 278.9 bits) -> 11.59 -> 11 full packets/uframe = 45.06 MB/s = 360.4 Mbit/s
  capacities used below: conservative 360.4 Mbit/s (11 pkt/uframe), spec table 426.0 Mbit/s (13 pkt/uframe)

== 3. Demand of 8 tuners vs capacity
  8 x 64QAM 7/8 GI1/32 (absolute max) :  253.3 Mbit/s = 31.67 MB/s = 7.73 pkt/uframe | load   70% of conservative,   59% of spec-table capacity | headroom x1.42
  8 x 64QAM 3/4 GI1/8                 :  199.1 Mbit/s = 24.88 MB/s = 6.07 pkt/uframe | load   55% of conservative,   47% of spec-table capacity | headroom x1.81
  8 x 64QAM 2/3 GI1/32                :  193.0 Mbit/s = 24.13 MB/s = 5.89 pkt/uframe | load   54% of conservative,   45% of spec-table capacity | headroom x1.87
  8 x 64QAM 2/3 GI1/4                 :  159.2 Mbit/s = 19.91 MB/s = 4.86 pkt/uframe | load   44% of conservative,   37% of spec-table capacity | headroom x2.26
  8 x 16QAM 2/3 GI1/4                 :  106.2 Mbit/s = 13.27 MB/s = 3.24 pkt/uframe | load   29% of conservative,   25% of spec-table capacity | headroom x3.40
  per tuner at max:   7732 packets/s = 0.97 packets/uframe; one 4096-byte URB every 1.03 ms ->   966 URB completions/s per tuner,  7732/s for eight; 6 URBs queued =  6.2 ms of stream
  reference loads on one HS link: 5 x RTL-SDR at 2.56 MS/s (8-bit I/Q) = 204.8 Mbit/s; 1 x RTL-SDR at 2.4 MS/s = 38.4 Mbit/s, at 3.2 MS/s = 51.2 Mbit/s; HackRF 20 MS/s = 320 Mbit/s
  PID-filtered fallback: e.g. 8 x 2 HD services at 2 x 8 Mbit/s = 128 Mbit/s

== 4. Hub supply current (USB2514B DS Tables 6.2-6.7; configured HS = base(1 port) + 25 mA per extra port)
  root (2 ports HS): 95 typ / 105 max mA; leaf (4 ports HS): 145 typ / 155 max mA
  three hubs configured: 385 mA typ / 415 mA max = 1.27 W typ / 1.49 W max (at 3.6 V)
  three hubs in reset (host absent): 3 x 0.75 = 2.25 mA typ, 3 x 1.4 = 4.2 mA max; suspend 3 x 0.55 = 1.65 typ / 3.6 max mA
  leaf junction rise: P = 0.56 W x 40.1 K/W = 22 K above ambient (DS Table 6.9, still air)

== 5. VBUS sense divider and thresholds (74LVC1G17 Nexperia Table 8, VCC 3.0 V: VT+ 1.29..1.71, VT- 0.88..1.24 V)
  divider 68k/100k: ratio 0.595; VBUS 5.0 -> 2.98 V, 4.40 -> 2.62 V, 5.5 -> 3.27 V; load on VBUS 30 uA
  'present' guaranteed above VBUS = VT+max/ratio = 2.87 V (VCC 3.0) .. 3.31 V (VCC 3.6, interpolated VT+max 1.97 V)
  'absent' guaranteed below VBUS = VT-min/ratio = 1.48 V
  filter: Rth 40.5k x 100 nF = 4.0 ms; rise to VT+max(1.71 V) from 0 with 5 V: 3.5 ms; fall from 2.98 V to VT-min 0.88 V: 4.9 ms
  current into an unpowered input worst case: 5.5 V / 68k = 81 uA (74LVC1G17 has IOFF, input rated to 6.5 V at VCC = 0)

== 6. Crystal load capacitors (USB2514B DS Fig. 7.2: C1 = 2*(CL-C0) - CS1, C0 := 0 per Note 7.1)
  CL 12 pF, stray CS 4 pF -> C1 = C2 = 20 pF
  CL 12 pF, stray CS 6 pF -> C1 = C2 = 18 pF
  CL 12 pF, stray CS 8 pF -> C1 = C2 = 16 pF
  CL 18 pF, stray CS 4 pF -> C1 = C2 = 32 pF
  CL 18 pF, stray CS 6 pF -> C1 = C2 = 30 pF
  CL 18 pF, stray CS 8 pF -> C1 = C2 = 28 pF
  chosen: CL 12 pF crystal, C1 = C2 = 18 pF (CS assumed 6 pF: pin <= 6 pF per DS Table 6.8 minus margin, plus ~1-2 pF trace)
    actual CS 3 pF -> effective CL 10.5 pF (error -1.5 pF; at ~15 ppm/pF pulling = -22 ppm, limit +/-350 ppm)
    actual CS 6 pF -> effective CL 12.0 pF (error +0.0 pF; at ~15 ppm/pF pulling = +0 ppm, limit +/-350 ppm)
    actual CS 9 pF -> effective CL 13.5 pF (error +1.5 pF; at ~15 ppm/pF pulling = +22 ppm, limit +/-350 ppm)

== 7. Strap levels with pin leakage 10 uA (DS Table 6.1)
  10k: strap-low level 0.10 V (VIL max 0.8 V); strap-high level 2.90 V at VDD 3.0 (VIH min 2.0 V)
  47k: strap-low level 0.47 V (VIL max 0.8 V); strap-high level 2.53 V at VDD 3.0 (VIH min 2.0 V)
  100k: strap-low level 1.00 V (VIL max 0.8 V); strap-high level 2.00 V at VDD 3.0 (VIH min 2.0 V)

== 8. LED currents (3.3 V, VF green ~2.0 V, red ~1.9 V assumed)
  R 1.0k: 1.30 mA
  R 2.2k: 0.59 mA

== 9. Port power switch on a tuner cell (TPS2051BDBVR DS: rDS(on) 95 typ / 140 max mOhm, IOS 0.7..1.3 A)
  I = 277 mA: drop 26 mV typ / 39 mV max; dissipation 11 mW max
  I = 330 mA: drop 31 mV typ / 46 mV max; dissipation 15 mW max
  bleed resistor 1 k on each switched rail: 3.3 mA, 11 mW; with 100 uF cell capacitance tau = 100 ms, 3.3 V -> 0.3 V in 240 ms (no other load)
  eight cells shorted simultaneously (not credible): 8 x 1.3 A = 10.4 A; one shorted cell: <= 1.3 A until thermal shutdown
  inrush: time to charge the cell capacitance at the 0.7 A minimum current limit with the full 0.33 A load already drawn:
    C = 47 uF: 0.42 ms (OC flag deglitch 4 ms min + hub OC filter 8 ms)
    C = 100 uF: 0.89 ms (OC flag deglitch 4 ms min + hub OC filter 8 ms)
    C = 220 uF: 1.96 ms (OC flag deglitch 4 ms min + hub OC filter 8 ms)

== 10. Skew and length budget
  propagation: eeff 3.0 -> 5.77 ps/mm; UI = 2083 ps
  intra-pair mismatch 0.25 mm = 1.4 ps = 0.07% UI
  intra-pair mismatch 0.5 mm = 2.9 ps = 0.14% UI
  intra-pair mismatch 1.25 mm = 7.2 ps = 0.35% UI
  intra-pair mismatch 3.8 mm = 21.9 ps = 1.05% UI
  length 50 mm: delay 0.29 ns; loss at 240 MHz <= ~0.25 dB (0.05 dB/cm assumed, FR-4 outer layer)
  length 100 mm: delay 0.58 ns; loss at 240 MHz <= ~0.50 dB (0.05 dB/cm assumed, FR-4 outer layer)
  length 150 mm: delay 0.87 ns; loss at 240 MHz <= ~0.75 dB (0.05 dB/cm assumed, FR-4 outer layer)
  one-way delay budget hub-to-device used in section 2: 0.25 m trace = 1.44 ns (actual plan < 0.12 m)
  stub rule: lambda/20 in the dielectric at 1.2 GHz (5th harmonic of the 240 MHz fundamental) = 7.2 mm -> keep stubs < 2 mm

== 11. Spectrum notes
  HS NRZI data: sinc^2 envelope, nulls at n x 480 MHz; band 470-862 MHz lies in the 2nd lobe (peak near 720 MHz, -13 dB re main lobe)
  24 MHz crystal harmonics inside 470-862 MHz: n = 20..35 -> 480, 504, 528, 552, 576, 600, 624, 648, 672, 696, 720, 744, 768, 792, 816, 840 MHz
  UHF channels hit (8 MHz raster, ch21 = 470-478 MHz): 480->ch22, 504->ch25, 528->ch28, 552->ch31, 576->ch34, 600->ch37, 624->ch40, 648->ch43, 672->ch46, 696->ch49, 720->ch52, 744->ch55, 768->ch58, 792->ch61, 816->ch64, 840->ch67
  24 MHz harmonics inside VHF III 174-230 MHz: 192, 216 MHz
```

Model notes for calc 2. Packet lengths are those of USB 2.0 chapter 8 (32-bit SYNC, 8-bit PID,
16 bits of address/endpoint/CRC5 or CRC16, 8-bit EOP); bit stuffing 1/126 for random payload;
hub delay 36 bit times + 4 ns per tier per direction; cable 5.2 ns/m; inter-packet gaps 88 bit
times (the value implied by the 55-byte overhead of Table 5-10) or 192 bit times (the maximum a
device may take). One SOF per microframe is subtracted. The result is rounded down to whole
packets, which also covers the end-of-microframe guard.

## Appendix B. Differential-pair field solver and its output

Quasi-static 2-D finite-difference solution of the odd and even mode of an edge-coupled
microstrip (5 um grid, half structure with an electric or magnetic wall, energy method;
needs numpy and scipy). The first output line is a self-check against a 50 ohm single line whose
width TC obtained from the Hammerstad formula.

```python
#!/usr/bin/env python3
"""Edge-coupled microstrip differential impedance by 2-D finite differences (quasi-static, odd mode).
Half domain x >= 0 with V = 0 on the symmetry plane; trace at V = 1.
C = eps0 * sum(eps_edge * dV^2); Zodd = 1/(c0*sqrt(C*C_air)); Zdiff = 2*Zodd; eeff = C/C_air."""
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spl, sys
E0, C0 = 8.8541878128e-12, 299792458.0

def solve(w, s, h, t, er, mask_t=0.0, mask_er=3.8, d=0.005, even=False):
    r = lambda v: int(round(v / d))
    nh, nt, nw, ns2, nm = r(h), max(1, r(t)), r(w), r(s / 2), r(mask_t)
    nx = ns2 + nw + 12 * nh
    ny = nh + nt + 12 * nh
    def field(with_diel):
        eps = np.ones((nx, ny))                      # cell permittivity
        if with_diel:
            eps[:, :nh] = er
            if nm:
                eps[:, nh:nh + nm] = mask_er                                   # mask on the laminate
                x0, x1 = max(0, ns2 - nm), ns2 + nw + nm
                eps[x0:x1, nh:nh + nt + nm] = mask_er                          # conformal over the trace
        N = (nx + 1) * (ny + 1)
        idx = lambda i, j: i * (ny + 1) + j
        V = np.full((nx + 1, ny + 1), np.nan)
        V[:, 0] = 0; V[:, ny] = 0; V[nx, :] = 0
        if not even: V[0, :] = 0
        V[ns2:ns2 + nw + 1, nh:nh + nt + 1] = 1.0
        # edge permittivities
        ex = np.zeros((nx, ny + 1)); ex[:, 1:ny] = 0.5 * (eps[:, :-1] + eps[:, 1:]); ex[:, 0] = eps[:, 0]; ex[:, ny] = eps[:, ny - 1]
        ey = np.zeros((nx + 1, ny)); ey[1:nx, :] = 0.5 * (eps[:-1, :] + eps[1:, :]); ey[0, :] = eps[0, :]; ey[nx, :] = eps[nx - 1, :]
        if even: ey[0, :] *= 0.5                       # half cell on the magnetic wall
        rows, cols, vals = [], [], []
        b = np.zeros(N)
        known = ~np.isnan(V)
        I, J = np.meshgrid(np.arange(nx + 1), np.arange(ny + 1), indexing="ij")
        diag = np.zeros((nx + 1, ny + 1))
        def couple(i0, j0, i1, j1, wgt):
            # i0,j0 arrays of unknown nodes; neighbours i1,j1
            nonlocal rows, cols, vals, b, diag
            m = ~known[i0, j0]
            i0, j0, i1, j1, wgt = i0[m], j0[m], i1[m], j1[m], wgt[m]
            np.add.at(diag, (i0, j0), wgt)
            kn = known[i1, j1]
            np.add.at(b, idx(i0[kn], j0[kn]), wgt[kn] * V[i1[kn], j1[kn]])
            rows.append(idx(i0[~kn], j0[~kn])); cols.append(idx(i1[~kn], j1[~kn])); vals.append(-wgt[~kn])
        # x-direction edges between (i,j) and (i+1,j)
        ii, jj = np.meshgrid(np.arange(nx), np.arange(ny + 1), indexing="ij"); ii, jj = ii.ravel(), jj.ravel()
        wx = ex[ii, jj]
        couple(ii, jj, ii + 1, jj, wx); couple(ii + 1, jj, ii, jj, wx)
        ii, jj = np.meshgrid(np.arange(nx + 1), np.arange(ny), indexing="ij"); ii, jj = ii.ravel(), jj.ravel()
        wy = ey[ii, jj]
        couple(ii, jj, ii, jj + 1, wy); couple(ii, jj + 1, ii, jj, wy)
        unk = np.where(~known.ravel())[0]
        rows.append(unk); cols.append(unk); vals.append(diag.ravel()[unk])
        A = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N, N))
        A = A[unk][:, unk]
        x = spl.spsolve(A.tocsc(), b[unk])
        Vf = V.copy().ravel(); Vf[unk] = x; Vf = Vf.reshape(nx + 1, ny + 1)
        W = (ex * (Vf[1:, :] - Vf[:-1, :]) ** 2).sum() + (ey * (Vf[:, 1:] - Vf[:, :-1]) ** 2).sum()
        return E0 * W                                   # F/m, capacitance of one trace in this mode
    C, Ca = field(True), field(False)
    return 1 / (C0 * np.sqrt(C * Ca)), C / Ca

if __name__ == "__main__":
    print("check: single 50-ohm microstrip, w 0.367 h 0.2104 er 4.4 t 0.035 (Hammerstad says 50): ", end="")
    zo, ee = solve(0.367, 6.0, 0.2104, 0.035, 4.4, even=False)   # far apart -> odd ~ single
    print(f"Z0 = {zo:.1f} ohm, eeff {ee:.2f}")
    for name, h, er in (("JLC04161H-7628 L1-L2 prepreg 0.2104 mm Dk 4.4", 0.2104, 4.4), ("JLC04161H-3313 L1-L2 prepreg 0.0994 mm Dk 4.1", 0.0994, 4.1)):
        print(name)
        cands = [(0.20, 0.15), (0.22, 0.15), (0.25, 0.15), (0.25, 0.20), (0.28, 0.20), (0.30, 0.20), (0.30, 0.25)] if h > 0.15 else [(0.11, 0.13), (0.127, 0.15), (0.14, 0.15), (0.15, 0.20), (0.16, 0.20)]
        for w, s in cands:
            zo, ee = solve(w, s, h, 0.035, er)
            zm, em = solve(w, s, h, 0.035, er, mask_t=0.02)
            ze, _ = solve(w, s, h, 0.035, er, mask_t=0.02, even=True)
            print(f"  w {w:.3f} s {s:.3f} mm: Zdiff bare {2*zo:5.1f} ohm (eeff {ee:.2f}); with 20 um mask {2*zm:5.1f} ohm (eeff {em:.2f}); Zcm (even/2) {ze/2:4.1f} ohm")
```

```text
check: single 50-ohm microstrip, w 0.367 h 0.2104 er 4.4 t 0.035 (Hammerstad says 50): Z0 = 50.1 ohm, eeff 3.17
JLC04161H-7628 L1-L2 prepreg 0.2104 mm Dk 4.4
  w 0.200 s 0.150 mm: Zdiff bare 102.7 ohm (eeff 2.58); with 20 um mask  95.9 ohm (eeff 2.96); Zcm (even/2) 39.4 ohm
  w 0.220 s 0.150 mm: Zdiff bare  99.0 ohm (eeff 2.60); with 20 um mask  92.7 ohm (eeff 2.97); Zcm (even/2) 37.7 ohm
  w 0.250 s 0.150 mm: Zdiff bare  94.1 ohm (eeff 2.63); with 20 um mask  88.5 ohm (eeff 2.98); Zcm (even/2) 35.3 ohm
  w 0.250 s 0.200 mm: Zdiff bare 100.2 ohm (eeff 2.69); with 20 um mask  94.9 ohm (eeff 3.00); Zcm (even/2) 34.2 ohm
  w 0.280 s 0.200 mm: Zdiff bare  95.3 ohm (eeff 2.72); with 20 um mask  90.6 ohm (eeff 3.01); Zcm (even/2) 32.3 ohm
  w 0.300 s 0.200 mm: Zdiff bare  92.4 ohm (eeff 2.74); with 20 um mask  87.9 ohm (eeff 3.02); Zcm (even/2) 31.1 ohm
  w 0.300 s 0.250 mm: Zdiff bare  96.1 ohm (eeff 2.78); with 20 um mask  91.9 ohm (eeff 3.05); Zcm (even/2) 30.4 ohm
JLC04161H-3313 L1-L2 prepreg 0.0994 mm Dk 4.1
  w 0.110 s 0.130 mm: Zdiff bare 104.9 ohm (eeff 2.45); with 20 um mask  95.8 ohm (eeff 2.94); Zcm (even/2) 33.6 ohm
  w 0.127 s 0.150 mm: Zdiff bare 102.2 ohm (eeff 2.52); with 20 um mask  94.3 ohm (eeff 2.96); Zcm (even/2) 31.2 ohm
  w 0.140 s 0.150 mm: Zdiff bare  97.3 ohm (eeff 2.55); with 20 um mask  90.1 ohm (eeff 2.97); Zcm (even/2) 29.5 ohm
  w 0.150 s 0.200 mm: Zdiff bare  98.3 ohm (eeff 2.64); with 20 um mask  91.9 ohm (eeff 3.01); Zcm (even/2) 27.7 ohm
  w 0.160 s 0.200 mm: Zdiff bare  95.2 ohm (eeff 2.66); with 20 um mask  89.3 ohm (eeff 3.02); Zcm (even/2) 26.8 ohm
```

Limits: ideal rectangular traces, mask modelled as a 20 um conformal layer with Dk 3.8, Dk of
the prepreg taken as frequency-independent, no etch factor. Expect +-5 % against a commercial
solver; JLC adds +-10 % fabrication tolerance.

## Appendix C. Sources

| Key | Document | Where from |
|---|---|---|
| DS-2514 | SMSC USB251xB/xBi datasheet rev. 2.2 (02-17-12) | LCSC datasheet link of C16251, `docs/datasheets/USB2514B_C16251.pdf` |
| DS-2517 | Microchip USB2517/USB2517I datasheet | LCSC link of C1521556 |
| DS-FE11 | Terminus FE1.1s data sheet rev. B12.13 | LCSC link of C9359 |
| DS-FE21 | Terminus FE2.1 data sheet rev. 1.50 | LCSC link of C39693 |
| DS-CH334 | WCH CH334/CH335 datasheet V2.91 (Chinese) | LCSC link of C3034270 |
| DS-CH338 | WCH CH338 datasheet V1.2 (Chinese) | LCSC link of C42380708 |
| DS-GL850 | Genesys GL850G datasheet | LCSC link of C136617 |
| DS-2051 | TI TPS2041B..TPS2054B, SLVS514L | LCSC link of C24593 |
| DS-2171 | Diodes AP2161/AP2171, DS31564 rev. 9-2 | LCSC link of C110466 |
| DS-LVC | Nexperia 74LVC1G17 product data sheet (12 July 2024) | LCSC link of C426705 |
| DS-803 | TI TLV803/TLV853/TLV863, ZHCS187C (SBVS157) | LCSC link of C132016 |
| DS-USBC | HRO TYPE-C-31-M-12 drawing | LCSC link of C165948 |
| DS-ESD | ST USBLC6-2 datasheet | LCSC link of C7519 |
| DS-XTAL | YXC YSX321SL crystal unit | LCSC link of C70590 |
| DS-CMC | TDK ACM2012 type (cmf_automotive_signal_acm2012_en, 20241023) | LCSC link of C307642 |
| EE | EasyEDA symbols of C16251, C165948, C24593, C110466, C132016, C426705, C7519, C70590, C307642 | `easyeda2kicad --full` |
| KI | KiCad 9 `Interface_USB:USB2514B_Bi`, `Package_DFN_QFN:QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm`, `Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12` | `/usr/share/kicad` |
| LNX | `drivers/media/usb/dvb-usb-v2/{rtl28xxu.c,dvb_usb.h,dvb_usb_core.c,usb_urb.c}`, `drivers/usb/core/{hub.c,port.c,generic.c,quirks.c}`, `drivers/usb/misc/onboard_usb_dev.h`, `include/linux/usb/hcd.h` at 7.4-rc5 | `https://gitlab.com/linux-kernel/stable/-/raw/master/...` |
| USB 2.0 | Universal Serial Bus Specification rev. 2.0: Table 5-10 (HS bulk limits), 7.1.14 / 11.7 (hub delay), 7.2.4.1 (VBUS capacitance), 11.11 (port power) | quoted from memory of the specification; the figures used are in appendix A and should be re-checked against the text (**UNVERIFIED** first-hand) |
| EN 300 744 | DVB-T framing, channel coding and modulation: useful bit rate formula | from memory; appendix A calc 1 reproduces the published 31.67 / 24.13 / 19.91 / 4.98 Mbit/s table values |
| TC | `docs/research/01_tuner_core.md` | this project |
| web | vendor FAQ of a five-receiver RTL-SDR board (2.56 MHz per receiver over one USB 2.0 hub); uhubctl compatibility list (0424:2514) | search-result summaries only, pages not retrievable from this machine |
