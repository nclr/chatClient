# USB subsystem - symbols, footprints and strap checks against the drawings

Scope: every symbol and every non-generic footprint used by `design/sheets/usb.py` (references
300-399; library `octo_usb`: `lib/octo_usb.kicad_sym`, `lib/octo_usb.pretty/`), the strap
configuration of the three hubs, the D+/D- polarity chain, and the numbers behind the notes on the
schematic. Date of all checks: 2026-12-02, KiCad 9.0.9.

**Amended 2026-12-02 for the audit rulings S11-S14 and S17 (ARCHITECTURE section 8):** U304 pin 5 on
its own net `ESD_VCLAMP` with C306 (S11); root strap network R322 / R323 2.2 k, R324 / R325 22 k (S12);
R326 / R327 10 k on the root's OCS_N1 / OCS_N2 (S13); stagger capacitors none / 100 n / 220 n / 470 n
behind 100 k with the 10 k strap pull-down at the hub pin, 1 nF at every LDO EN pin inside the cell
(S14); nine 1.0 mm test pads (S17). Sections 3.2, 4.1, 6, 7, 8, 9 and 10 describe the circuit after
these changes. The footprints (sections 2 and 5) did not change.

**Amended 2026-12-02 for ruling B2 (ARCHITECTURE section 11, pin assignment only):** L301's windings are
swapped. D+ (`USB_CONN_P` -> `USB_UP_P`) now runs through winding B (pin 2 in, pin 3 out), D-
(`USB_CONN_N` -> `USB_UP_N`) through winding A (pin 1 in, pin 4 out). Both lines still enter on the
1/2 side and leave on the 3/4 side: the part is still a common-mode choke, no winding is reversed.
U304's channels are unchanged. Reason and proof: section 4.3. Sections 4.1, 4.2, 7 and 8 follow; the
footprints, the BOM and every other net are unchanged.

Verdict vocabulary: **MATCH** (inside the drawing's figures), **MATCH (derived)** (the datasheet gives
a package outline but no land pattern; fillets computed), **DEVIATES - accepted** (reason given),
**UNVERIFIED** (no drawing for this exact part). Nothing in this subsystem is UNVERIFIED at footprint
level; what could not be closed is listed in section 9.

## 0. Summary

| Ref | Part (C-number) | Footprint | Library | Checked against | Verdict |
|---|---|---|---|---|---|
| U301-U303 | USB2514BI-AEZG-TR (C58940) | `QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm_Microchip_MaskedStreets` | octo_usb (own) | Microchip DS00001692E Fig. 9-2 (p.49): outline and "recommended PCB land pattern" of the 36-pin QFN (legacy) = package of the -AEZG order code (p.55) | lands MATCH; exposed pad per spec 05 3.6 (5.1) |
| J301 | TYPE-C-31-M-12 (C165948) | `USB_C_Receptacle_HRO_TYPE-C-31-M-12_2020` | octo_usb (own) | HRO drawing dated 2020.12.08, "RECOMMEND P.C.B LAYOUT (COMPONENT SIDE)" and the four views | MATCH, with one **accepted deviation**: land shortened by 0.06 mm at the peg end (5.2) |
| L301 | ACM2012-900-2P-T001 (C307642) | `L_CommonModeChoke_TDK_ACM2012-2P` | octo_usb (own) | TDK ACM2012 catalogue (20241023) p.3: shape, land pattern, circuit diagram | MATCH (exact) (5.3) |
| Y301-Y303 | X322524MOB4SI (C70590) | `Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm` | KiCad stock | YXC YSX321SL data sheet, "Top View Suggested Layout" | MATCH (exact) (5.4) |
| U304 | USBLC6-2SC6 (C7519) | `Package_TO_SOT_SMD:SOT-23-6` | KiCad stock | ST USBLC6-2 Doc ID 11265 rev 5, Table 4 and Fig. 22 (p.12) | MATCH (stock lands contain ST's lands) (5.5) |
| U305 | 74LVC1G17GW,125 (C426705) | `Package_TO_SOT_SMD:SOT-353_SC-70-5` | KiCad stock | Nexperia 74LVC1G17 rev. 16, Fig. 10 SOT353-1 outline (p.10); no land pattern in the data sheet | MATCH (derived) (5.6) |
| U306 | TLV803SDBZR (C132016) | `Package_TO_SOT_SMD:SOT-23` | KiCad stock | TI DBZ0003A outline and "example board layout" (TLV803 data sheet p.20-21) | MATCH (5.7) |
| D301, D302 | PESD5V0F1BL,315 (C45961) | `Diode_SMD:D_SOD-882` | KiCad stock | Nexperia PESD5V0F1BL, 14 April 2023, Fig. 7 and Fig. 8 (p.7-8) | MATCH (exact; the stock footprint is the Nexperia reflow footprint) (5.8) |
| FB301, FB331, FB351 | BLM15PX601SN1D (C160977) | `Inductor_SMD:L_0402_1005Metric` | KiCad stock | Murata reference spec JENF243A-0018AJ-01, section 4 (p.4) and 10-1 "For BLM15P[]" (p.8) | **DEVIATES - accepted**, same footprint as the tuner cell uses for the same C-number (5.9) |
| D310, D311, D331, D351 | KT-0603R (C2286) | `LED_SMD:LED_0603_1608Metric` | KiCad stock | KENTO data sheet section 2 (p.2) | MATCH; polarity note for the placement file (5.10) |
| R, C | chip 0402 / 0603 | `Resistor_SMD:R_0402_1005Metric`, `Capacitor_SMD:C_0402_1005Metric`, `C_0603_1608Metric` | KiCad stock | generic passives: not compared (task rule) | - |
| TP301-TP305, TP381, TP384, TP385, TP388 | bare test pad, no part, not in the BOM (ruling S17) | `TestPoint:TestPoint_Pad_D1.0mm` | KiCad stock | read back with pcbnew: one round SMD pad 1.0 mm, F.Cu + F.Mask, no paste | as ruled (1.0 mm) |

Symbol pin numbers equal footprint pad numbers for every part: `fpcheck` reports
"14 symbol/footprint pair(s) over 159 components: 0 error(s), 0 warning(s)" (section 7).

## 1. Sources and method

| Key | File in `docs/datasheets/` | What was read |
|---|---|---|
| MCHP | `USB2514B_DS00001692E_microchip.pdf` | Microchip DS00001692**E** (2023), 57 pages. Fetched again today from ww1.microchip.com (`.../UNG/ProductDocuments/DataSheets/USB251xB-xBi-Data-Sheet-DS00001692.pdf`, HTTP 200, 2 537 833 bytes): SHA-256 identical to the stored file, so revision E is still the current one. Fig. 3-3 (p.9), Table 3-1 (p.10-11), Table 3-2 (p.12-14), Table 3-3 and Fig. 3-4..3-6 (p.14-15), Table 5-1 (p.19), register defaults (p.19-20), 5.1.7 / 5.1.8, 5.5 (p.35-38), Table 6-1, Note 6-2, Table 6-4, 6.2.1, 7.1, Fig. 9-1 / 9-2, product identification system (p.55) |
| MCHP-C | `USB2514B_DS00001692C_microchip.pdf` | revision C (2015), kept for comparison; superseded by E |
| SMSC | `USB2514B_C16251.pdf` | SMSC rev. 2.2 (2012), the revision spec 03 was written from |
| HRO | `TYPE-C-31-M-12_C165948.pdf` | one-page drawing, 2020.12.08 (no text layer: rendered at 600 dpi and read from the image) |
| TDK | `ACM2012-900-2P_C307642.pdf` | p.1 part table (ACM2012-900-2P-T001 listed), p.3 drawings |
| YXC | `X322524MOB4SI_C70590.pdf` | one page (image only, rendered) |
| ST | `USBLC6-2SC6_C7519.pdf` | Fig. 1 (p.1), Table 4, Fig. 22 (p.12) |
| NXP | `74LVC1G17GW_C426705.pdf` | Table 3 (p.3), Table 8 (p.6), Fig. 10 (p.10) |
| TI | `TLV803SDBZR_C132016.pdf` | pin table (p.3), DBZ0003A (p.20-21) |
| NXP-ESD | `PESD5V0F1BL_C45961.pdf` | Fig. 7, Fig. 8 |
| MUR | `BLM15PX601SN1D_C160977.pdf` | sections 4 and 10-1 |
| KENTO | `KENTO_KT-0603R_C2286.pdf` | section 2 |
| DFM | `docs/research/05_jlcpcb_dfm.md` | 1.3 (holes), 3.3 (rule file), 3.5 (vias), 3.6 (exposed-pad policy) |

* "Datasheet" columns: read from the PDF named in the row. Drawings without a text layer were
  rendered with `pdftoppm` and read from the image; for the USB-C land drawing every dimension was
  additionally checked against the pixel positions of its extension lines (scale 101.7 px/mm from the
  6.40 mm dimension, cross-checked on 8.65 mm: 881 px measured, 880 px expected).
* "Footprint" columns: read back from the `.kicad_mod` through `pcbnew` with
  `design/standalone/usb/tools/fpdump.py` (stock and own footprints alike, not copied from the
  generator); the hub's exposed pad and the USB-C clearances are additionally measured on a test board
  and in KiCad's Gerber output by `design/standalone/usb/tools/fpverify.py` (section 7).
* The library is generated by `design/standalone/usb/tools/mk_octo_usb_lib.py`; regenerating today
  gave byte-identical files (`sha256sum -c`: 4 of 4 OK).
* EasyEDA conversions (`easyeda2kicad --full --lcsc_id=C58940 / C165948 / C307642 / C70590`, into a
  scratch directory, not into the project) were used as a second source for pin numbers only. Two of
  the four EasyEDA footprints disagree with the manufacturer drawings (5.2, 5.3); none is used.

## 2. Exposed pad of the hub QFN (spec 05 3.6, ARCHITECTURE M3)

Policy: the copper land is full size; a solder-mask cross of 0.60 mm streets divides it into 2 x 2
windows; one paste aperture per window; vias 0.45 / 0.20 mm sit only in the cross, covered by mask on
L1 and tented on L4; no via under paste. For the USB2514B spec 05 prescribes windows 1.55 mm, paste
1.35 mm squares (53 %), 9 vias (centre plus two per arm).

| Element | KiCad object in the footprint | Figure (read back with pcbnew / measured in the Gerber) |
|---|---|---|
| copper land | pad "37", SMD, 3.70 x 3.70, layer `F.Cu` only, solid zone connection, heat-sink property | 3.70 x 3.70; no `F.Mask`, so the land is covered by mask |
| mask windows | 4 un-numbered SMD pads on `F.Mask` only, 1.55 x 1.55 at (+-1.075, +-1.075) | Gerber: 4 openings 1.550 x 1.550; street 0.600 / 0.600; windows end at +-1.850 = land edge (a pad without copper gets no mask expansion) |
| paste | 4 un-numbered SMD pads on `F.Paste` only, 1.35 x 1.35, centred in the windows | Gerber: 4 apertures 1.350 x 1.350 = 53.3 % of the land (policy 53 %, window 50-65 %) |
| vias | **not pads**: 9 positions in the hidden footprint field `EP_VIAS` = `0,0;-0.7,0;0.7,0;-1.4,0;1.4,0;0,-0.7;0,0.7;0,-1.4;0,1.4` (mm, footprint coordinates) and as circles on `Cmts.User` | placed as real 0.45 / 0.20 mm vias on the test board: mask beyond the via pad 0.075 mm minimum (policy 0.075); outermost via-pad edge at 1.625 of 1.850; DRC with the binding rule file and a filled L2 ground plane: 0 violations |

The vias are not footprint pads for the same reason as in `lib/octo_tuner.pretty` (docs/footprints/
tuner.md section 1): the binding rule file wants >= 0.30 mm holes and >= 0.20 mm annulus for
through-hole *pads* and 0.45 mm hole-to-hole between pads, which a 0.45 / 0.20 mm thermal-via pad
violates. The layout step places the nine vias from `EP_VIAS` (same field name and format as the tuner
QFNs, so one script serves all).

The stock footprint `Package_DFN_QFN:QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm` is **not used**: its pad 37
is open in the mask over the whole land with nine 0.99 mm paste squares (no streets for vias), and its
signal lands (0.825 long, inner edge at 2.525) are shorter towards the centre than Microchip's pattern
(inner edge at GD/2 = 2.30), see 5.1.

## 3. USB2514BI: symbol and strap check

### 3.1 Pin numbers: datasheet against the two symbols

Symbol used: KiCad stock `Interface_USB:USB2514B_Bi` (37 pins). Second source: EasyEDA symbol of
C58940. "MCHP" = Fig. 3-3 (pin diagram, p.9), cross-read against Table 3-1 (alphabetical pin list,
column USB2514B/USB2514Bi, p.10-11). All three agree on every one of the 37 numbers.

| Pin | MCHP Fig. 3-3 / Table 3-1 | KiCad stock symbol (name, type) | EasyEDA C58940 | Verdict |
|---|---|---|---|---|
| 1 | USBDM_DN1 / PRT_DIS_M1 | USBDM_DN1/PRT_DIS_M1, bidirectional | same | MATCH |
| 2 | USBDP_DN1 / PRT_DIS_P1 | USBDP_DN1/PRT_DIS_P1, bidirectional | same | MATCH |
| 3 | USBDM_DN2 / PRT_DIS_M2 | USBDM_DN2/PRT_DIS_M2, bidirectional | same | MATCH |
| 4 | USBDP_DN2 / PRT_DIS_P2 | USBDP_DN2/PRT_DIS_P2, bidirectional | same | MATCH |
| 5 | VDDA33 | VDDA33, power_in | same | MATCH |
| 6 | USBDM_DN3 / PRT_DIS_M3 | USBDM_DN3/PRT_DIS_M3, bidirectional | same | MATCH |
| 7 | USBDP_DN3 / PRT_DIS_P3 | USBDP_DN3/PRT_DIS_P3, bidirectional | same | MATCH |
| 8 | USBDM_DN4 / PRT_DIS_M4 | USBDM_DN4/PRT_DIS_M4, bidirectional | same | MATCH |
| 9 | USBDP_DN4 / PRT_DIS_P4 | USBDP_DN4/PRT_DIS_P4, bidirectional | same | MATCH |
| 10 | VDDA33 | VDDA33, power_in | same | MATCH |
| 11 | TEST | TEST, input | same | MATCH |
| 12 | PRTPWR1 / BC_EN1 | PRTPWR1/BC_EN1, bidirectional | same | MATCH |
| 13 | OCS_N1 | OCS_N1, input | same | MATCH |
| 14 | CRFILT | CRFILT, input | same | MATCH |
| 15 | VDD33 | VDD33, power_in | same | MATCH |
| 16 | PRTPWR2 / BC_EN2 | PRTPWR2/BC_EN2, bidirectional | same | MATCH |
| 17 | OCS_N2 | OCS_N2, input | same | MATCH |
| 18 | PRTPWR3 / BC_EN3 | PRTPWR3/BC_EN3, bidirectional | same | MATCH |
| 19 | OCS_N3 | OCS_N3, input | same | MATCH |
| 20 | PRTPWR4 / BC_EN4 | PRTPWR4/BC_EN4, bidirectional | same | MATCH |
| 21 | OCS_N4 | OCS_N4, input | same | MATCH |
| 22 | SDA / SMBDATA / NON_REM1 | SDA/SMBDATA/NON_REM1, bidirectional | "SDA/SMBBATA/NON_REM1" (typing error in the EasyEDA name) | MATCH |
| 23 | VDD33 | VDD33, power_in | same | MATCH |
| 24 | SCL / SMBCLK / CFG_SEL0 | SCL/SMBCLK/CFG_SEL0, bidirectional | same | MATCH |
| 25 | HS_IND / CFG_SEL1 | HS_IND/CFG_SEL1, bidirectional | same | MATCH |
| 26 | RESET_N | RESET_N, input | same | MATCH |
| 27 | VBUS_DET | VBUS_DET, input | same | MATCH |
| 28 | SUSP_IND / LOCAL_PWR / NON_REM0 | SUSP_IND/LOCAL_PWR/NON_REM0, bidirectional | same | MATCH |
| 29 | VDDA33 | VDDA33, power_in | same | MATCH |
| 30 | USBDM_UP | USBDM_UP, bidirectional | same | MATCH |
| 31 | USBDP_UP | USBDP_UP, bidirectional | same | MATCH |
| 32 | XTALOUT | XTALOUT, output | same | MATCH |
| 33 | XTALIN / CLKIN | XTALIN/CLKIN, input | same | MATCH |
| 34 | PLLFILT | PLLFILT, input | same | MATCH |
| 35 | RBIAS | RBIAS, input | same | MATCH |
| 36 | VDDA33 | VDDA33, power_in | same | MATCH |
| 37 (ePad) | Ground Pad (VSS), "must be connected to VSS" | VSS, power_in | "EP" | MATCH |

Differences between datasheet revisions that touch the circuit:

| Item | SMSC rev. 2.2 (spec 03) | DS00001692E (today) | Effect here |
|---|---|---|---|
| Pin 36 name | VDD33 | **VDDA33** (Fig. 3-3; Table 3-1 lists VDDA33 at 5, 10, 29, 36 and VDD33 at 15, 23) | none: all six supply pins are on the hub's one filtered rail, each with its own 100 nF |
| Crystal | external 1 M across the crystal in Fig. 7.1 | "contains an internal 1 M resistor between the XTALIN and XTALOUT pins" (7.1 note; revision history: figure updated "to remove external 1 M") | ruling U1 confirmed: no external resistor |
| CRFILT / PLLFILT | "up to a 0.1 uF low-ESR capacitor to VSS, or be left unconnected" | same sentence (Table 3-2) | 100 nF stays; closes item 2 of spec 03 section 9 |
| 3.3 V rise time | <= 400 us | Note 6-2: "can be extended to 100 ms max if RESET_N is actively driven low ... until 1 us after all supplies are within operating range" | root: U306 holds RESET_N low for 200 ms after 2.93 V. Leaves: RESET_N is held low through R324 / R325 (22 k) by the root pin or, with the root in reset, by R322 / R323 (2.2 k). **Requirement on the power sheet: +3V3 rises in <= 100 ms.** Closes item 3 of spec 03 section 9 |
| Strap resistor table | Table 3.4 | Table 3-3: Non-Removable 47-100 k, LED 47-100 k, internal pull-down strap-high 10 k | values unchanged |
| Supply current, industrial part | 70 / 80 mA (commercial) | Table 6-4, USB2514Bi: 70 typ / **85 max** with one port, +25 mA per further port | three hubs: 385 mA typ / **430 mA max** (spec 03 said 415 mA for the commercial part); section 6.8 |

### 3.2 Straps against the strap tables

All straps are read when RESET_N rises (MCHP 5.5.1 and Fig. 5-1). `tools/netcheck.py` proves each
row from the exported KiCad netlist (section 7).

| Strap | Pin | Buffer (Table 3-2) | Table that defines it | Root U301 | Leaf A U302 / leaf B U303 | Result |
|---|---|---|---|---|---|---|
| CFG_SEL1 | 25 (HS_IND) | I/O12 | Table 5-1; resistor Table 3-3 "LED 47-100 k"; Fig. 3-6 | R319 47k to GND; LED branch R320 1k + D310 to GND ("strap low" circuit) | R339 / R359 47k to GND, no LED | 0 |
| CFG_SEL0 | 24 (SCL) | I/OSD12 | Table 5-1 | R318 10k to GND | R338 / R358 10k to GND | 0 |
| => CFG_SEL[1:0] | | | Table 5-1 | 00 | 00 | "Default configuration: strap options enabled, self-powered operation enabled, individual power switching, individual over-current sensing". (01 = SMBus slave, hub never attaches; 10 = bus-powered; 11 = I2C EEPROM) |
| NON_REM1 | 22 (SDA) | I/OSD12 | Table 3-2; resistor Table 3-3 "Non-Removable 47-100 k"; Fig. 3-4 | R316 47k to +3V3_HUB0 | R336 / R356 47k to +3V3_HUB1 / 2 | 1 |
| NON_REM0 | 28 (SUSP_IND) | I/O | Table 3-2; Fig. 3-6 | R317 47k to GND; LED branch R321 1k + D311 to GND | R337 / R357 47k to the hub rail; LED branch rail -> D331 / D351 -> R341 / R361 1k -> pin ("strap high" circuit) | root 0, leaves 1 |
| => NON_REM[1:0] | | | Table 3-2 | 10: "ports 1 and 2 are non-removable; LED is active high" | 11: "ports 1, 2, and 3 are non-removable; LED is active low" | port 4 of each leaf is reported removable (cosmetic, spec 03 3.2) |
| PRT_DIS_M3/P3, M4/P4 | 6, 7, 8, 9 | IO-U | Table 3-2: "To disable, use a 10 k pull-up resistor to 3.3 V ... pull up both PRT_DIS_M and PRT_DIS_P" | R312-R315 10k to +3V3_HUB0, one per pin | no resistor (ports in use) | root: ports 3, 4 disabled; leaves: 4 ports |
| PRT_DIS_M1/P1, M2/P2 | 1, 2, 3, 4 | IO-U | same | no resistor (ports in use) | no resistor | enabled |
| BC_EN1, BC_EN2 | 12, 16 | IPD | Table 3-2, 3.3.1.2, Fig. 3-5 ("strap low": nothing needed; "strap high": 10 k pull-up) | R322 / R323 2.2k to GND at the pin; R324 / R325 22k in series to the two CMOS inputs of a leaf and C321 / C322 (ruling S12) | R391-R398 10k to GND at the pin; R381-R388 100k in series to PWR_EN_n (+ stagger capacitor, + 1 nF in the cell; rulings S2, S14) | 0: no battery charging. A charged capacitor behind the series resistor puts at most 0.30 V on the pin (6.5, 6.6) |
| BC_EN3, BC_EN4 | 18, 20 | IPD | same | open (internal pull-down; ports disabled, nothing on the pins) | as BC_EN1/2 | 0 |
| LOCAL_PWR function of pin 28 | 28 | - | 5.1.8: only "when dynamic power switching is enabled"; default register 07h = 20h, DYNAMIC = 0 (p.20) | not active | not active | pin 28 low on the root does **not** select bus power |
| Register defaults in mode 00 | - | - | p.19-20: 06h = 9Bh (SELF_BUS_PWR = 1, CURRENT_SNS = 01 individual, PORT_PWR = 1 individual), 07h = 20h (OC_TIMER = 8 ms), D0h = 00 (no battery charging), FAh = 00 (no port swap) | | | consistent with Table 5-1 |

Other pins with a defined external part: RBIAS (35) 12.0 k 1 % to GND (Table 3-2) = R311 / R331 /
R351; TEST (11) "treat as a no connect pin or connect to ground" = GND; VBUS_DET (27): root =
`VBUS_OK`; leaves = their enable net (Table 3-2: for a permanently attached host "connected to a
dedicated host control output", here the root's port power); OCS_N (IPU): leaves OCS_N1-4 10k to the hub
rail (ruling U2, R342-R345 / R362-R365); root OCS_N1 / OCS_N2 10k to `+3V3_HUB0` (ruling S13, R326 /
R327); root OCS_N3 / OCS_N4 open with a no-connect flag (ports 3 and 4 are disabled; internal pull-up).

## 4. Other symbols and the D+ / D- chain

### 4.1 Pin checks

| Ref | Symbol | Pins as used | Source | Second source | Verdict |
|---|---|---|---|---|---|
| J301 | `Connector:USB_C_Receptacle_USB2.0_16P` (stock) | A1, A12, B1, B12 GND; A4, A9, B4, B9 VBUS; A5 CC1; B5 CC2; A6, B6 D+; A7, B7 D-; A8 SBU1, B8 SBU2 (no-connect); S1 shell | HRO pin table: A1 GND, A4 VBUS, A5 CC1, A6 DP1, A7 DN1, A8 SBU1, A9 VBUS, A12 GND; B12 GND, B9 VBUS, B8 SBU2, B7 DN2, B6 DP2, B5 CC2, B4 VBUS, B1 GND | EasyEDA C165948: A5 CC1, A6 DP1, A7 DN1, A8 SBU1, B5 CC2, B6 DP2, B7 DN2, B8 SBU2, A4B9 / B4A9 VBUS, A1B12 / B1A12 GND | MATCH (16 of 16 contacts) |
| U304 | `Power_Protection:USBLC6-2SC6` (stock) | 1 and 6 I/O1, 3 and 4 I/O2, 2 GND, 5 VBUS = clamp rail, on the local net `ESD_VCLAMP` with C306 100 nF to GND and nothing else (ruling S11; **not** on VBUS_UP, see 6.2) | ST Fig. 1 "functional diagram (top view)": I/O1 1 - 6 I/O1, GND 2 - 5 VBUS, I/O2 3 - 4 I/O2; a diode from each I/O to pin 5, the clamp between pin 5 and GND | - | MATCH |
| U305 | `74xGxx:74LVC1G17` (stock) | 1 n.c., 2 input, 3 GND, 4 output, 5 VCC | NXP Table 3, column TSSOP5: n.c. 1, A 2, GND 3, Y 4, VCC 5 | - | MATCH |
| U306 | `octo_usb:TLV803S` (own) | 1 GND (power_in), 2 RESET (open_collector), 3 VDD (power_in) | TI "TLV803: DBZ package" pin drawing and pin functions table: GND 1, RESET 2, VDD 3 (the TLV853 and TLV863 in the same data sheet have other pin-outs; the part is the TLV803**S**) | - | MATCH |
| L301 | `octo_usb:ACM2012_2P` (own) | winding A = 1-4 (D-: 1 in, 4 out), winding B = 2-3 (D+: 2 in, 3 out), ruling B2 | TDK circuit diagram p.3: 1 o-coil-o 4, 2 o-coil-o 3, "no polarity"; shape drawing: 1 top-left, 4 top-right, 2 bottom-left, 3 bottom-right | EasyEDA C307642 footprint: same pad numbering | MATCH |
| Y301-Y303 | `Device:Crystal_GND24` (stock) | 1 and 3 crystal, 2 and 4 case / GND | YXC "Top View Crystal Connection": crystal between #1 and #3, GND at #2 and #4 | EasyEDA C70590: 1 OSC1, 2 GND, 3 OSC2, 4 GND | MATCH |
| D310... | `Device:LED` (stock) | 1 K, 2 A | KENTO: terminal 1 "+" (anode), terminal 2 cathode (corner mark) | - | electrically MATCH; **pad 1 of the KiCad footprint is the cathode = KENTO terminal 2**: check the rotation in JLCPCB's placement preview (section 8) |
| D301, D302 | `Device:D_TVS` (stock) | 1, 2 | bidirectional, symmetrical (Nexperia) | - | orientation irrelevant |

### 4.2 D+ / D- polarity, connector to tuner port

"_P" is D+, "_N" is D- everywhere. Traced in the exported netlist by `netcheck.py` (28 checks in its
section 2, all ok); a deliberately swapped pair in a copy of the netlist is caught (section 7).

| Stage | D+ | D- | Source of the pin function |
|---|---|---|---|
| J301 | A6 (DP1) + B6 (DP2) -> `USB_CONN_P` | A7 (DN1) + B7 (DN2) -> `USB_CONN_N` | HRO pin table |
| U304 | pins 3 + 4 (I/O2), line routed through the pad pair | pins 1 + 6 (I/O1) | ST Fig. 1; the two channels are identical, so the assignment is free |
| L301 (ruling B2) | terminal 2 in, terminal 3 out (winding B) -> `USB_UP_P` | terminal 1 in, terminal 4 out (winding A) -> `USB_UP_N` | TDK circuit diagram: each line stays in its own winding, both enter on the same side (1, 2) and leave on the other (3, 4): common-mode choke, no crossover. Before ruling B2: D+ on 1 -> 4, D- on 2 -> 3 (section 4.3) |
| U301 upstream | pin 31 USBDP_UP | pin 30 USBDM_UP | MCHP Fig. 3-3 |
| U301 port 1 -> U302 | pin 2 USBDP_DN1 -> `HUBA_P` -> U302 pin 31 | pin 1 USBDM_DN1 -> `HUBA_N` -> U302 pin 30 | MCHP |
| U301 port 2 -> U303 | pin 4 USBDP_DN2 -> `HUBB_P` -> U303 pin 31 | pin 3 USBDM_DN2 -> `HUBB_N` -> U303 pin 30 | MCHP |
| leaf port 1 / 2 / 3 / 4 | pins 2 / 4 / 7 / 9 -> `USB_Tn_P` | pins 1 / 3 / 6 / 8 -> `USB_Tn_N` | MCHP; n = 1..4 on U302, 5..8 on U303 (ruling U5) |
| tuner cell | port `USB_DP` = RTL2832U pin 40 HSDP | port `USB_DM` = RTL2832U pin 41 HSDM | `design/sheets/tuner_cell.py`, mapped by the root to `USB_Tk_P` / `USB_Tk_N` |

No strap can swap a pair (the Port Swap register FAh exists only in the EEPROM / SMBus modes), so a
swap in the layout cannot be repaired by configuration.

### 4.3 Ruling B2: L301 winding swap, proof that the upstream path is planar

On one copper layer the line on the left of the direction of travel can never become the line on the
right (it would have to cross the other line). Each part on the path fixes the side: leaving its exit
pads D+ is on one side of travel, entering the next part's pads it must be on a given side. A link is
planar iff the two agree. Inside U304 the lines run straight under the body from one pad row to the
other (3 -> 4, 1 -> 6) and keep their order; L301's windings are inside the part (no copper).

Pad centres as placed by the USB root layout (`design/pcb/blocks/usb.py` `place_root`; board mm, y down),
read back from the built proof board:

| Part | Position, rotation | Pads |
|---|---|---|
| J301 | (236.810, 21.000), 90 | B6 D+ (233.110, 20.250), A7 D- (233.110, 20.750), A6 D+ (233.110, 21.250), B7 D- (233.110, 21.750) |
| U304 | (229.300, 20.500), 180 | east row: 3 (230.438, 19.550), 2 (230.438, 20.500), 1 (230.438, 21.450); west row: 4 (228.162, 19.550), 5 (228.162, 20.500), 6 (228.162, 21.450) |
| L301 | (218.100, 20.500), 180 | east (1/2 side): 2 (219.025, 20.100), 1 (219.025, 20.900); west (3/4 side): 3 (217.175, 20.100), 4 (217.175, 20.900) |
| U301 | (208.300, 26.500), 0 | 31 USBDP_UP (208.800, 23.750), 30 USBDM_UP (209.300, 23.750) |

The pair travels west from J301 (leaving at the inner contacts B6 / A7, as the layout does) through
U304 and L301, then turns left (south) into U301's north row. Side of D+ (L / R of travel) leaving
each part and required arriving at the next (`design/standalone/usb/tools/b2_proof.py`, chirality part):

| L301 swapped | U304 swapped | J301 -> U304 | U304 -> L301 | L301 -> U301 | twists |
|---|---|---|---|---|---|
| no (as first captured) | no | R / R planar | R / L **twist** | L / R **twist** | 2 (docs/layout/usb.md F2) |
| no | yes | R / L **twist** | L / L planar | L / R **twist** | 2 |
| **yes (ruling B2)** | **no** | R / R planar | R / R planar | R / R planar | **0** |
| yes | yes | R / L **twist** | L / R **twist** | R / R planar | 2 |

The swap of L301 alone removes both twists; swapping U304's channels as well would bring one back on
each side of U304. The minimal combination is therefore **L301 swapped, U304 unchanged** (which is what
the schematic now has).

Constructive check (same tool, layout part): the five parts placed by `usb.place_root` on a scratch
board with the floorplan planes, both pairs drawn on L1 only with the 0.28 / 0.20 mm geometry, the
receptacle links and the run through U304 exactly as `blocks/usb.py` draws them, then straight into
L301 pads 2 / 1 and from pads 3 / 4 round one left turn into U301 pins 31 / 30, one 45 degree bump on
each N line for length. `kicad-cli` DRC with the project rule file on the B2 netlist: **0 errors**, 0
unconnected items on the four pair nets, 0 parity differences; `stats`: USB_CONN_P / N 16.232 / 16.232
mm, USB_UP_P / N 11.488 / 11.488 mm, **0 vias** on all four nets, L1 only, PROBLEMS none (the 4 warnings
are library silkscreen overlaps of J301 / U304 on the scratch board; the unconnected items are the
+3V3_HUB0 and VBUS_UP pins the proof does not route). Connector to U301: 27.7 mm (spec 03 6.2 rule 3:
<= 50 mm). The twists of the first USB root layout (blocks/usb.py `draw_upstream`, twist 1 and twist 2)
are now wrong for the netlist and must be removed by the USB author.

## 5. Footprints against the drawings

Coordinates are footprint coordinates in mm (KiCad: x to the right, y downwards, seen from the top).

### 5.1 U301-U303 - USB2514BI-AEZG-TR, own `QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm_Microchip_MaskedStreets`

Which package: the product identification system of DS00001692E (p.55) lists USB2514Bi-AEZG under
"36-Pin QFN (Legacy), 36-QFN, 6x6 mm, -40 to 85 C" (add -TR for tape and reel); the SQFN is the /M2
order code. Drawing: Fig. 9-2 (p.49). JLCPCB's catalogue calls the package "TQFN-36-EP(6x6)".

| Item | Datasheet Fig. 9-2 | Footprint (pcbnew) | Verdict |
|---|---|---|---|
| Terminals | 36 + exposed pad | 36 lands "1".."36" + pad "37" | MATCH |
| Body D / E | 5.85 / 6.00 / 6.15 | Fab outline 6.00 x 6.00 | MATCH |
| Pitch e | 0.50 BSC | 0.50, 9 lands per side at -2.0 .. +2.0 | MATCH |
| Land width | land pattern X: 0.28 max; terminal b 0.18 / 0.25 / 0.30 | 0.25 | MATCH (<= X max; copper gap 0.25, mask web 0.20 at 0.025 expansion, JLCPCB minimum 0.10) |
| Land length | land pattern Y: 0.90 max; terminal L 0.50 / 0.60 / 0.75 | 0.90 | MATCH |
| Inner distance between opposite land rows | land pattern GD / GE: 4.60 min | 4.60 (inner land edge at 2.30) | MATCH |
| Outer end of the lands | follows from GD + 2 Y = 6.40 | +-3.20 | toe beyond the body edge 0.125 / 0.20 / 0.275 (body max / nom / min) |
| Heel | terminal inner end at body/2 - L = 2.40 nominal (2.175 .. 2.575) | land inner edge 2.30 | covers the nominal terminal with 0.10 to spare; a longest terminal on a smallest body reaches 0.125 past the land. This is Microchip's own pattern, not changed |
| Exposed pad | D2 / E2 3.55 / 3.70 / 3.85; land D2' / E2' 3.70 nom | copper land 3.70 x 3.70 | MATCH |
| Terminal to exposed pad | 0.2 min (package) | land to EP land 0.45 | MATCH |
| Pin 1 | top view: terminal #1 identifier in the top-left quadrant, "1 2 3" down the left side, "36" at the left end of the top side; Fig. 3-3 (drawn rotated by 90 degrees): counter-clockwise | pad 1 at (-2.75, -2.00), pads 1-9 down the left side, 10-18 along the bottom left to right, 19-27 up the right side, 28-36 along the top right to left; pad 36 at (-2.00, -2.75) | MATCH |
| Pin-1 mark | - | filled silk triangle outside pad 1 (visible with the part fitted), chamfer on the Fab outline | - |
| Courtyard | - | +-3.45 along the land rows (lands + 0.25), +-3.25 at the four corners (nominal body + 0.25) | largest body (6.15) inside by 0.375 at the rows, 0.175 at the corners |
| Exposed-pad mask / paste / vias | not specified by Microchip ("the user may modify the PCB land pattern") | section 2 | per spec 05 3.6 |
| 36-pin SQFN (Fig. 9-1, the /M2 parts C510949, C220679) | same land pattern table: GD / GE 4.60 min (4.70 max), D2' 3.70, X 0.28, Y 0.90, e 0.50 | same footprint | the footprint serves both packages (second source without a layout change) |

For comparison (not used): KiCad stock `QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm`: lands 0.825 x 0.25 at
+-2.9375 (inner edge 2.525, outer 3.35), i.e. 0.225 short of Microchip's inner land edge; EasyEDA
C58940 `TQFN-36_L6.0-W6.0-P0.50-BL-EP3.7`: lands 0.905 x 0.28 at +-2.88 (inner edge 2.43), exposed pad
fully open with full paste.

### 5.2 J301 - HRO TYPE-C-31-M-12, own `USB_C_Receptacle_HRO_TYPE-C-31-M-12_2020`

Origin and orientation as the KiCad stock footprint of the same part: locating pegs on y = -2.60,
mouth towards +y, A1 on the left. "Behind the pegs" = towards -y (into the board). All datasheet
figures are from the land drawing ("RECOMMEND P.C.B LAYOUT (COMPONENT SIDE)", tolerance +-0.05)
unless a view is named.

| Item | HRO drawing 2020.12.08 | Footprint (pcbnew) | Verdict |
|---|---|---|---|
| Contact order, left to right, PCB edge at the bottom | A1/B12, A4/B9, B8, A5, B7, A6, A7, B6, A8, B5, B4/A9, B1/A12 (land drawing and top view) | A1 B12, A4 B9, B8, A5, B7, A6, A7, B6, A8, B5, A9 B4, A12 B1 at increasing x | MATCH |
| Narrow lands | "8-0.30" wide; "0.50" pitch; A6-A7 0.50, B7-B6 "1.50", A5-A8 "2.50", B8-B5 "3.50" | 8 x 0.30 wide at +-0.25, +-0.75, +-1.25, +-1.75 | MATCH |
| Wide lands | "4-0.60" wide; A4/B9 - B4/A9 "4.80"; A1/B12 - B1/A12 "6.40" | 0.60 wide at +-2.40 and +-3.20; each is two coincident pads carrying both contact names | MATCH |
| Contact tails under the wide lands (bottom view) | 16 tails "16-0.20+-0.05" wide; the outer ones at 4.55, 5.05, 6.15, 6.65 across, i.e. +-2.275, +-2.525, +-3.075, +-3.325 | lands span 2.10..2.70 and 2.90..3.50 | both tails of each pair lie inside their land with 0.075 to spare each side |
| Land far end / near end, measured from the peg axis | "1.64" / "0.50" behind it (length 1.14) | far end 1.64, near end **0.56** behind it (length 1.08, pad centre y = -3.70) | far end MATCH; near end **DEVIATES - accepted**, see below |
| Contact tail tips (top and bottom view) | body 7.35 deep, peg axis 6.28 behind the front face, tails 0.40 +-0.10 beyond the rear face: tips 1.37 .. 1.57 behind the peg axis | land far end at 1.64 | toe 0.07 .. 0.27 (manufacturer's figure, unchanged) |
| Locating pegs | 2 holes dia 0.60 (pegs "2-dia 0.50", front view), "5.78" apart | 2 NPTH 0.60 at (+-2.89, -2.60), no copper | MATCH (JLCPCB minimum NPTH 0.50) |
| Shell slots, spacing | "8.65" | x = +-4.325 | MATCH |
| Rear shell slots | hole 0.60 x 1.70, copper 0.90 x 2.00; centre 0.50 behind the peg axis (on the line of the land near ends) | plated slot 0.60 x 1.70 at y = -3.10, pad 1.20 x 2.30 | hole MATCH; pad larger: annulus 0.30 instead of 0.15 (spec 05 1.3: connector pads >= 0.30) |
| Front shell slots | hole 0.60 x 1.40, copper 0.90 x 1.70; "4.18" in front of the rear pair | plated slot 0.60 x 1.40 at y = +1.08, pad 1.20 x 2.00 | hole MATCH; annulus 0.30 |
| Shell legs (side view) | front legs "2-0.80" wide, centre 2.60 behind the front face (= 3.68 in front of the pegs); rear legs "2-1.10" wide, centre 6.77 behind it (= 0.49 behind the pegs); "4-1.01" long below the seating plane | slot centres 3.68 in front of / 0.50 behind the pegs | legs sit centred in the slots with 0.30 at each end; legs (1.01) do not come through a 1.6 mm board: solder from the top or paste-in-hole, as spec 05 4.4 notes |
| PCB edge | "5.79" in front of the peg axis | line on `Dwgs.User` at y = +3.19 with the text "PCB edge" | MATCH; the mouth overhangs the board by 6.28 - 5.79 = 0.49 |
| Body | 8.94 wide, 7.35 deep | Fab outline x +-4.47, y -3.67 .. +3.68 | MATCH |
| Courtyard | - | x +-5.175, y -4.49 .. +3.93 (lands, slot pads and body + 0.25) | - |
| Plated slot rules (spec 05 1.3) | >= 0.35 wide (0.5 by the other text), length >= 2 x width | 0.60 wide, 1.40 and 1.70 long (2.3 x and 2.8 x) | within the rule |

The one deviation: on the drawing the near end of every land is 0.50 behind the peg axis and the
0.60 mm peg hole touches that line 0.20 away (hole edge to the corner of land A1/B12: dx 0.01,
dy 0.50, minus radius 0.30 = 0.20). JLCPCB's limit for a non-plated hole to copper is 0.20, the
project rule file asks for 0.25. The lands are therefore pulled back by 0.06 at that end: hole to
land 0.260 (fpverify), DRC clean. The solder joint is not affected: the contact tails end 1.37 to
1.57 behind the peg axis and the land still reaches from 0.56 to 1.64.

For comparison (not used): KiCad stock `Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12`: wide
lands at +-2.45 / +-3.25 (0.05 further out than this drawing, they still cover the tails), lands
1.45 long reaching 2.17 behind the peg axis and ending 0.72 short of it, peg holes 0.65, front slots
0.60 x 1.20 (drawing 1.40), slot pads 1.00 wide (annulus 0.20). It follows an older drawing and does
not give the 0.30 annulus. EasyEDA C165948: lands at the drawing's positions but 1.30 long, shell
slots 0.80 x 1.50 / 0.80 x 1.20 (drawing 0.60 x 1.70 / 1.40), pegs drawn as plated holes.

### 5.3 L301 - TDK ACM2012-900-2P-T001, own `L_CommonModeChoke_TDK_ACM2012-2P`

| Item | TDK catalogue p.3 | Footprint (pcbnew) | Verdict |
|---|---|---|---|
| Body | 2.0 +-0.2 x 1.2 +-0.2, height 1.2 +-0.1 | Fab 2.0 x 1.2 | MATCH |
| Terminals | 4; electrodes (0.4) long, (0.3) wide, 0.5 between the rows | 4 lands | MATCH |
| Land size ("recommended land pattern") | 0.75 (along the 2.0 mm side) x 0.4 | 0.75 x 0.40 | MATCH |
| Gap between left and right lands | 1.1 | 1.85 - 0.75 = 1.10 (centres at x = +-0.925) | MATCH |
| Gap between the rows | 0.4 | 0.80 - 0.40 = 0.40 (centres at y = +-0.40) | MATCH |
| Terminal numbering, top view | 1 top-left, 4 top-right, 2 bottom-left, 3 bottom-right | 1 (-0.925, -0.40), 4 (+0.925, -0.40), 2 (-0.925, +0.40), 3 (+0.925, +0.40) | MATCH |
| Windings | 1-4 and 2-3, "no polarity" | symbol: A = 1-4, B = 2-3 | MATCH |
| Courtyard | - | +-1.55 x +-0.95 (lands and largest body + 0.25) | - |
| Mark | - | silk dot at terminal 1 | - |

EasyEDA C307642 (not used) has the four lands turned by 90 degrees (0.45 x 0.75, the long side across
the body), which leaves 0.05 between the two rows: it contradicts the TDK drawing.

### 5.4 Y301-Y303 - YXC X322524MOB4SI, stock `Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm`

| Item | YXC YSX321SL sheet | Footprint (pcbnew) | Verdict |
|---|---|---|---|
| Body | 3.20 +-0.1 x 2.50 +-0.1 x 0.7 +-0.1 | Fab 3.2 x 2.5 | MATCH |
| Lands ("top view suggested layout") | 4 x 1.4 x 1.2; 0.8 between the columns, 0.5 between the rows | 4 x 1.40 x 1.20 at (+-1.10, +-0.85): 0.80 and 0.50 between them | MATCH (exact) |
| Numbering, top view | #1 bottom-left, #2 bottom-right, #3 top-right, #4 top-left | 1 (-1.10, +0.85), 2 (+1.10, +0.85), 3 (+1.10, -0.85), 4 (-1.10, -0.85) | MATCH |
| Connection | crystal #1 - #3, GND #2 and #4 | symbol `Crystal_GND24`: 1, 3 crystal; 2, 4 G | MATCH |
| Courtyard | - | +-2.10 x +-1.75 | - |

The sheet is the series data sheet (CL "10 pF, 20 pF, or specify"); that the ordered part is the
12 pF / 24 MHz / +-10 ppm / 50 ohm version is the catalogue line of C70590, not this PDF.

### 5.5 U304 - ST USBLC6-2SC6, stock `Package_TO_SOT_SMD:SOT-23-6`

| Item | ST Table 4 / Fig. 22 | Footprint (pcbnew) | Verdict |
|---|---|---|---|
| Body D x E | 2.80-3.05 x 1.50-1.75 | Fab 2.90 x 1.60 | MATCH |
| Lead span H, foot L, width b | 2.60-3.00, 0.10-0.60, 0.35-0.50 | - | - |
| Pitch | 0.95 | 0.95 | MATCH |
| Land (Fig. 22) | 0.60 wide x 1.20 long | 0.60 x 1.325 | contains ST's land |
| Over all / between the rows (Fig. 22) | 3.50 / 1.10 (row centres 2.30) | 3.60 / 0.95 (row centres 2.275) | 0.05 more toe, 0.075 more heel per side |
| Toe at the longest lead span | - | (3.60 - 3.00) / 2 = 0.30 | ok |
| Pin 1 | top view: 1, 2, 3 on one side, 6, 5, 4 opposite (Fig. 1); dot at pin 1 (Fig. 23) | pads 1-3 on the left top to bottom, 4-6 on the right bottom to top | MATCH |
| Courtyard | - | +-2.05 x +-1.70 | - |

### 5.6 U305 - Nexperia 74LVC1G17GW (TSSOP5, SOT353-1), stock `Package_TO_SOT_SMD:SOT-353_SC-70-5`

The data sheet has the package outline only (Fig. 10); lands are checked by computing the fillets.

| Item | Nexperia Fig. 10 (SOT353-1) | Footprint (pcbnew) | Verdict |
|---|---|---|---|
| Body D x E | 1.8-2.2 x 1.15-1.35 | Fab 2.00 x 1.25 | MATCH |
| Pitch e (e1) | 0.65 (1.3) | 0.65; pads 1-3 at y = -0.65, 0, +0.65; 4, 5 at +0.65, -0.65 | MATCH |
| Lead width bp | 0.15-0.30 | land 0.40 | 0.05 side fillet at the widest lead; 0.25 copper gap |
| Lead span HE | 1.8-2.4 | lands 1.325 long at x = +-0.8875: over all 3.10 | toe 0.35 .. 0.65 |
| Foot Lp | 0.26-0.46 | inner land edges at +-0.225 | heel >= 0.215 (lead inner end at HE/2 - Lp >= 0.44) |
| Pin 1 | "pin 1 index", 1-2-3 on one side, 5-4 opposite (Fig. 10 and pinning 6.1) | pads 1-3 left, 4 bottom-right, 5 top-right | MATCH |
| Courtyard | - | +-1.80 x +-1.25 | - |
| Verdict | | | MATCH (derived) |

### 5.7 U306 - TI TLV803SDBZR (SOT-23, DBZ0003A), stock `Package_TO_SOT_SMD:SOT-23`

| Item | TI DBZ0003A (p.20-21) | Footprint (pcbnew) | Verdict |
|---|---|---|---|
| Body | 2.80-3.04 x 1.2-1.4, height 1.12 max | Fab 2.90 x 1.30 | MATCH |
| Lead span / lead width / foot | 2.10-2.64 / 0.3-0.5 / 0.2-0.6 | - | - |
| Pitch | 0.95 (1.9 between pins 1 and 2) | pads 1, 2 at y = -0.95, +0.95; pad 3 at y = 0 | MATCH |
| Land (example board layout) | 3 x (1.3) x (0.6) | 1.475 x 0.60 | 0.175 longer |
| Column distance | (2.1) between the land centres: over all 3.40, inner gap 0.80 | centres 1.875 apart: over all 3.35, inner gap 0.40 | toe 0.025 less per side than TI's example (still 0.355 at the longest lead span), 0.20 more heel |
| Pin 1 | 1 and 2 on one side, 3 alone opposite; pin 1 index top-left | pad 1 (-0.9375, -0.95), pad 2 (-0.9375, +0.95), pad 3 (+0.9375, 0) | MATCH |
| Pin functions | TLV803: 1 GND, 2 RESET, 3 VDD | symbol pins 1, 2, 3 | MATCH |
| Courtyard | - | +-1.93 x +-1.70 | - |

### 5.8 D301, D302 - Nexperia PESD5V0F1BL (DFN1006-2, SOD882), stock `Diode_SMD:D_SOD-882`

| Item | Nexperia Fig. 7 / Fig. 8 | Footprint (pcbnew) | Verdict |
|---|---|---|---|
| Body E x D | 0.95-1.02 x 0.55-0.62, height 0.46-0.50 | Fab 1.00 x 0.60 | MATCH |
| Terminals | 2; L 0.22-0.30, b 0.47-0.55, pitch e1 0.65 | - | - |
| Solder lands (Fig. 8) | 2 x 0.4 x 0.7, centres 0.7 apart | 2 x 0.40 x 0.70 at x = +-0.35 (`F.Cu`, `F.Mask`) | MATCH (exact) |
| Solder paste (Fig. 8) | 2 x 0.3 x 0.6 | 2 x 0.30 x 0.60 (separate `F.Paste` pads) | MATCH (exact) |
| Occupied area (Fig. 8) | 1.3 x 0.9 | courtyard 1.60 x 1.20 | contains it |

Same part, footprint and verdict as `docs/footprints/rf.md` 2.3 (shared BOM line C45961).

### 5.9 FB301, FB331, FB351 - Murata BLM15PX601SN1D, stock `Inductor_SMD:L_0402_1005Metric`

| Item | Murata JENF243A-0018AJ-01 | Footprint (pcbnew) | Verdict |
|---|---|---|---|
| Body (section 4) | 1.0 +-0.05 x 0.5 +-0.05 x 0.5 +-0.05, electrodes 0.25 +-0.1 | Fab 1.00 x 0.50 | MATCH |
| Land pattern for BLM15P[] (10-1, p.8) | gap a 0.4, over all b 1.2 to 1.4, width c 0.5 | 2 x 0.59 x 0.64 at x = +-0.485: gap 0.38, over all 1.56, width 0.64 | **DEVIATES**: 0.16 longer over all, 0.14 wider |
| Rated current / land thickness (same table) | 1.5 A max row: d 0.5 at 35 um | 0.9 A part, 160 mA load | not relevant |

Accepted: the tuner cell places the same C-number on this footprint (docs/footprints/tuner.md 6.3,
accepted there), and one C-number must have one footprint or the board BOM check fails. The larger
land only adds solder fillet; the part carries 160 mA DC in a supply line, so no RF property depends
on the land. If the judge wants Murata's land for this bead, both catalogues have to change together.

### 5.10 D310, D311, D331, D351 - KENTO KT-0603R, stock `LED_SMD:LED_0603_1608Metric`

| Item | KENTO section 2 | Footprint (pcbnew) | Verdict |
|---|---|---|---|
| Body | 1.60 x 0.80 x 0.60 | Fab 1.60 x 0.80 | MATCH |
| Suggested lands | two lands 0.70 long with 0.70 between them (over all 2.10); width not dimensioned (drawn about as wide as the body) | 2 x 0.875 long x 0.95 wide at x = +-0.7875: gap 0.70, over all 2.45 | gap MATCH; 0.175 more toe per side |
| Polarity | terminal 1 = "+" (anode), terminal 2 = cathode, green corner mark on the cathode side | pad 1 = K, pad 2 = A (KiCad convention) | see section 8 |

## 6. Numbers behind the schematic notes

Script: `design/standalone/usb/tools/usb_calc.py` (standard library only; the datasheet figures it
uses are listed in its header). Output of the run of 2026-12-02 **after the audit rulings S11-S14**,
verbatim; its item n is section 6.n here (2a belongs to 6.2).

```
1. VBUS sense: R303 68k / R304 100k -> U305 74LVC1G17 (rail +3V3 = 3.3 V +-3 %: 3.20..3.40 V)
   divider ratio 0.5952; VT+ 1.36..1.88 V, VT- 0.94..1.40 V (interpolated)
   VBUS_OK = 1 guaranteed for VBUS >= 3.16 V; = 0 guaranteed for VBUS <= 1.58 V (host port: 4.40..5.50 V)
   over the hub's full supply range 3.0..3.6 V (figures on the schematic): = 1 for VBUS >= 3.31 V, = 0 for VBUS <= 1.48 V
   VBUS_SENSE at VBUS 4.40 / 5.00 / 5.50 V: 2.62 / 2.98 / 3.27 V (U305 input max 5.5 V)
   filter: (R303 || R304) x C302 = 4.05 ms
2. Ruling U4, "22 k across the VBUS sense capacitor": the two possible places for R307
   (a) across C302 (VBUS_SENSE - GND): divider becomes 68k / 18.03k = 0.2096;
       VBUS_SENSE at VBUS 4.40 / 5.00 / 5.50 V = 0.92 / 1.05 / 1.15 V, all below the minimum VT+ of 1.36 V
       -> VBUS_OK never goes high, the root hub never leaves reset.  NOT USABLE.
       (and C301 would still discharge through 68k + 18k: tau = 86 ms)
   (b) across C301 (VBUS_UP - GND), as built: divider unchanged; C301 discharges through R307 || (R303 + R304)
       tau = 19.45 ms with R307 (19.45 k x 1 uF), 168 ms without it; timing of the unplug: item 2a
       load on VBUS: 5 V / 22k + 5 V / 168k = 0.257 mA (USB suspend allowance 2.5 mA); R307 dissipates 1.38 mW at 5.5 V
2a. Unplug (ruling S11): U304 pin 5 is on ESD_VCLAMP (C306 100 nF only), so nothing feeds VBUS_UP once the cable is out
   history, the circuit as first captured (pin 5 on VBUS_UP): hub D+ pull-up -> L301 -> U304 I/O2 -> diode -> pin 5
      diode drop 0.5 V (assumed, not a datasheet figure at 0.1 mA): VBUS_UP held at 2.60 V, VBUS_SENSE 1.55 V; VT- of U305 is at most 1.36 V (3.3 V) -> VBUS_OK stays 1
      diode drop 0.7 V (assumed, not a datasheet figure at 0.1 mA): VBUS_UP held at 2.41 V, VBUS_SENSE 1.44 V; VT- of U305 is at most 1.36 V (3.3 V) -> VBUS_OK stays 1
   as built: VBUS_UP decays from the host voltage through R307 || (R303 + R304); VBUS_SENSE follows behind C302
      exact time constants (two capacitors): 20.31 ms and 3.88 ms
      time until VBUS_SENSE crosses VT- of the 74LVC1G17 (VBUS_OK falls), VBUS 5.0 V, nominal parts, VCC 3.3 V:
         VT- max 1.360 V:  20.2 ms
         VT- typ 1.100 V:  24.5 ms
         VT- min 0.968 V:  27.1 ms
      envelope: 15.1 ms (VBUS 4.40 V, C -10 %, R -1 %, VT- max 1.40 V at VCC 3.40 V) .. 33.0 ms (VBUS 5.50 V, C +10 %, R +1 %, VT- min 0.94 V at VCC 3.20 V)
         (C301 is 1 uF 50 V X5R 0603 with 5 V across it: its DC-bias loss, not in the tolerance, only shortens the times)
      then HUB_RST_N: R305 10k x C305 100 nF = 1.00 ms, below VIL 0.8 V of RESET_N after 1.42 ms more: root hub in reset 25.9 ms typ, 34.5 ms worst case after the unplug
      VBUS_UP below 0.8 V (first-article criterion of S11): 37.0 ms from 5.0 V nominal, 43.3 ms worst case (5.5 V, C +10 %, R +1 %)
3. Strap levels at RESET_N negation (hub input leakage +-10 uA, VDD33 3.0..3.6 V)
   47k to GND (CFG_SEL1, NON_REM0 root): <= 0.47 V (VIL 0.8 V)
   47k to the hub rail (NON_REM1, NON_REM0 leaf): >= 2.53 V at VDD 3.0 V (VIH 2.0 V)
   100k instead of 47k would give 1.00 V / 2.00 V: no margin, hence 47k
   10k to GND (CFG_SEL0): <= 0.10 V
   root PRTPWR1/2 (BC_EN strap) with R322/R323 2.2k to GND at the pin and two leaf inputs (RESET_N, VBUS_DET, +-10 uA each) behind 22k: <= 44 mV -> 0  (C321 / C322 discharged; charged: item 6)
   leaf PRTPWRn (BC_EN strap): 10k to GND at the pin (the pin's own +-10 uA: <= 0.10 V) plus the internal pull-down; TLV755P EN 10 nA behind 100k: 0.1 mV -> 0  (capacitor discharged; charged: item 5)
   OCS_Nn with 10k to the hub rail (leaves OCS_N1-4, root OCS_N1/2 = R326 / R327, ruling S13): >= 2.90 V -> inactive;
      the IPU pull-up alone (35..90 uA) is what held the root pins before S13; root OCS_N3/4 (disabled ports) still rely on it
4. PWR_EN_n as built (rulings S2 + S14): leaf PRTPWRn -> 100k -> PWR_EN_n; 10k strap pull-down at the hub pin;
   stagger capacitor PWR_EN_n - GND none / 100 n / 220 n / 470 n (ports 1..4) plus 1 nF at the LDO EN pin in the cell
   high level at EN: hub VOH - 100k x 10 nA = VOH - 1 mV (3.3 V nominal); EN needs >= 1.0 V
   turn-on delay after PRTPWR rises: t = tau x ln(3.3 / (3.3 - Vth)), Vth = 0.3 .. 1.0 V (the two guaranteed limits;
   the real threshold of one LDO is one value in between, typical not specified as a number)
   port  C + 1 nF    tau       nominal C, Vth 0.3 .. 1.0 V    with C +-10 %, R +-1 %: earliest .. latest
    1       1 nF    0.10 ms    0.010 ..  0.036 ms              0.008 ..  0.040 ms
    2     101 nF   10.10 ms    0.963 ..  3.646 ms              0.858 ..  4.051 ms
    3     221 nF   22.10 ms    2.106 ..  7.978 ms              1.877 ..  8.864 ms
    4     471 nF   47.10 ms    4.489 .. 17.004 ms              4.000 .. 18.891 ms
   separation between consecutive ports of one leaf when all four PRTPWR pins rise together:
      equal thresholds 0.30 V, nominal parts: 1->2 0.95 ms, 2->3 1.14 ms, 3->4 2.38 ms
      equal thresholds 0.65 V, nominal parts: 1->2 2.19 ms, 2->3 2.63 ms, 3->4 5.48 ms
      equal thresholds 1.00 V, nominal parts: 1->2 3.61 ms, 2->3 4.33 ms, 3->4 9.03 ms
      guaranteed order (earliest of the later port after the latest of the earlier one, thresholds anywhere in 0.3..1.0 V):
        1->2: yes (+0.82 ms), 2->3: NO (-2.17 ms), 3->4: NO (-4.86 ms)
      i.e. port 1 is always first by >= 0.8 ms; ports 2-4 are separated by >= 1 ms only if their LDO thresholds are alike
      (same part type, same lot, same temperature: likely, not guaranteed).  The host powers the ports one request apart anyway.
   hub rail 3.0 / 3.6 V instead of 3.3 V: delays x 1.12 / 0.90 (at Vth 1.0 V)
   turn-off after PRTPWR goes low (pin drives low: C discharges through 100k; leaf in reset and pin released: 100k + 10k):
   port   EN below 1.0 V (may be off)   EN below 0.3 V (off), nominal   worst case (C +10 %, R +1 %, 3.6 V, 110k)
    1           0.12 ms                     0.24 ms                         0.30 ms
    2          12.06 ms                    24.22 ms                        30.67 ms
    3          26.39 ms                    52.99 ms                        67.11 ms
    4          56.23 ms                   112.94 ms                       143.03 ms
   (470 nF is X5R 10 V in 0402: its DC-bias loss at 3.3 V shortens the turn-off; the turn-on happens below 1 V bias)
5. BC_EN strap of a leaf against a stagger capacitor that is still charged (short leaf reset)
   The strap is read when RESET_N rises (DS00001692E 5.5.1.1).  With the pull-down AT THE PIN and the capacitor behind
   100k, the pin sees at most V_C x 10k / (10k + 100k), whatever the capacitor value and however short the reset:
      capacitor at 3.3 V: 0.300 V at the pin (VIL 0.8 V); the internal pull-down (35..90 uA at 3.3 V = 37..94 k) lowers it further
      capacitor at 3.6 V: 0.327 V at the pin (VIL 0.8 V); the internal pull-down (35..90 uA at 3.3 V = 37..94 k) lowers it further
   history: ruling U3 as first written (10k series, 100k and up to 470 nF on the PWR_EN side) put V_C x Rpd / (Rpd + 10k)
   = up to 2.96 V on the pin and could latch a tuner on; S2 swapped the two resistors, S14 then restored the large capacitors.
   Rule for software (unchanged, now for the turn-off times of item 4 only): keep a tuner port off for >= 1 s when cycling it.
6. Leaf enable network (ruling S12) and LEDs
   root PRTPWR1/2 -> R324/R325 22k -> EN (leaf RESET_N + VBUS_DET, C321/C322 100 nF); R322/R323 2.2k to GND at the root pin
   time constant: 22k x 100 nF = 2.20 ms driven (was 1k x 100 nF = 0.10 ms); root pin released: (22k + 2.2k) x 100 nF = 2.42 ms
   strap: C321/C322 charged to 3.3 / 3.6 V puts 0.30 / 0.33 V on the root BC_EN pin (VIL 0.8 V)
   high level at the leaf inputs, hub rail 3.3 V: pin load 3.3 V / 2.2k + 20 uA = 1.52 mA; VOH >= 3.19 V if the output is ohmic (75 ohm from the 12 mA point);
      minus 22k x 2 x 10 uA worst-case leakage (RESET_N IS + VBUS_DET I) = 0.44 V -> EN >= 2.75 V; VIH 2.0 V: margin 0.75 V
   high level at the leaf inputs, hub rail 3.0 V: pin load 3.0 V / 2.2k + 20 uA = 1.38 mA; VOH >= 2.90 V if the output is ohmic (75 ohm from the 12 mA point);
      minus 22k x 2 x 10 uA worst-case leakage (RESET_N IS + VBUS_DET I) = 0.44 V -> EN >= 2.46 V; VIH 2.0 V: margin 0.46 V
      (with the guaranteed point taken literally, VOH = 2.4 V as if 12 mA flowed: 1.96 V, -0.04 V. The pin carries 1.5 mA, not 12 mA;
       VOH at 1.5 mA is not a datasheet figure: UNVERIFIED, first-article measurement at TP304 / TP305.  Typical leakage is nA: drop ~0.)
   leaf release after the root port is powered: EN reaches VIH 2.0 V after 2.05 ms; leaf in reset (EN below VIL 0.8 V) 3.12 ms after the root pin goes low
   RESET_N is a Schmitt input (IS, 250..350 mV hysteresis); VBUS_DET is a plain I input that Microchip itself feeds from a
   resistive divider, i.e. slow edges are its normal use.
   LED current at VF 1.8 V with 1k from 3.3 V: 1.50 mA;   LED current at VF 2.0 V with 1k from 3.3 V: 1.30 mA;   LED current at VF 2.4 V with 1k from 3.3 V: 0.90 mA;
   HS_IND / SUSP_IND strap resistor load when driven: 3.3 V / 47k = 0.070 mA (pin rated 12 mA)
7. Crystal load: C1 = C2 = 2 x CL - CS (DS00001692E Fig. 7-2, C0 := 0, Note 7-1)
   CL 12 pF, CS 4 pF -> 20 pF;   CL 12 pF, CS 6 pF -> 18 pF;   CL 12 pF, CS 8 pF -> 16 pF;  fitted 18 pF ("typically around 18 pF", Note 7-2)
   with 18 pF fitted and CS 4 pF the crystal sees 11.0 pF;   with 18 pF fitted and CS 6 pF the crystal sees 12.0 pF;   with 18 pF fitted and CS 8 pF the crystal sees 13.0 pF;  allowance of the hub: +-350 ppm
8. Supply current of the three hubs (DS00001692E Table 6-4, USB2514Bi: 70 typ / 85 max mA with one port,
   +25 mA per additional active Hi-Speed port)
   root (2 ports) 95 / 110 mA; leaf (4 ports) 145 / 160 mA; total 385 typ / 430 max mA at 3.3 V
   bead drop at 160 mA x 0.23 ohm = 37 mV; leaf dissipation 0.53 W, rise 21 K at theta-JA 40.1 K/W
```

### 6.2 R307, the VBUS-absent latch of the first capture, and the unplug timing (rulings U4, S11)

**R307.** Ruling U4 (as amended after capture) puts the 22 k bleed from VBUS_UP to GND, across the VBUS
input capacitor C301, not across the sense-node capacitor C302: across C302 it would be in parallel
with R304, turn the divider into 68 k / 18 k and keep the root hub in reset for ever (item 2 of the
script). Across C301 the divider is untouched and C301 discharges through R307 || (R303 + R304) =
19.45 k. R307 loads the host's VBUS with 0.23 mA more (0.26 mA in total, 2.5 mA suspend allowance).

**What was wrong (ruling S11).** The first capture had U304 pin 5 on VBUS_UP, as the ST application
circuit draws it, and this report stated that R307 "cannot source anything into the cable" and that
VBUS_OK falls 19 ms after the unplug, as if nothing on the board could hold VBUS_UP up. That was wrong
for the unplugged state. The USBLC6-2 has a diode from each I/O pin to pin 5 (ST Fig. 1). With the
cable out, the root hub is still attached as far as it knows: its D+ pull-up (1.5 k to 3.3 V) holds
`USB_UP_P` high, the current runs through L301 and the I/O2 diode of U304 into pin 5 and from there
into R307 || (R303 + R304). VBUS_UP settles at (3.3 V - V_F) x 19.45 k / (19.45 k + 1.5 k) = 2.4 ..
2.6 V, VBUS_SENSE at 1.44 .. 1.55 V, above the highest VT- of U305 (1.36 V at 3.3 V): **VBUS_OK never
fell, the hubs never went into reset, the eight tuners stayed powered with no host.** (The diode drop
of 0.5 .. 0.7 V at 0.1 mA is an assumption, not a datasheet figure; the result does not depend on it
within that range.)

**The fix.** Pin 5 of U304 is the local net `ESD_VCLAMP` with C306 (100 nF, at pins 5 / 2) to GND and
nothing else. The clamp rail floats up to the data-line level through the same diodes and stays there;
the ESD current path (I/O diode -> pin 5 -> internal clamp -> GND, C306 for the fast edge) does not
need VBUS. VBUS_UP now carries the four VBUS contacts of J301, C301, R307, R303 and the test pad TP301
only: no semiconductor, nothing that could feed it (checked in the exported netlist, section 7).
Consequence that is accepted: VBUS itself is no longer clamped by U304 (it is not a supply here;
C301 is a 50 V part and R307 / R303 are the only loads). Not verified: the effect of the floating clamp
rail on the capacitance the data lines see (ST specifies the line capacitance with VBUS at 5 V).

**Timing of the unplug, as built** (item 2a): VBUS_UP decays from the host voltage with 19.45 k x 1 uF
(exactly: 20.3 ms and 3.9 ms, the second capacitor is C302).

| Event after the cable is pulled | min | typ | max | Conditions |
|---|---|---|---|---|
| VBUS_SENSE crosses VT- of U305, VBUS_OK falls (nominal parts, VBUS 5.0 V, VCC 3.3 V) | 20.2 ms | 24.5 ms | 27.1 ms | VT- max 1.36 V / typ 1.10 V / min 0.97 V (Nexperia Table 8, interpolated to 3.3 V) |
| the same over tolerances | 15.1 ms | - | 33.0 ms | VBUS 4.40 .. 5.50 V, C301 / C302 +-10 %, resistors +-1 %, VT- at VCC 3.40 / 3.20 V |
| root hub in reset (HUB_RST_N below VIL through R305 / C305) | - | 25.9 ms | 34.5 ms | 1.42 ms after VBUS_OK |
| VBUS_UP below 0.8 V | - | 37.0 ms | 43.3 ms | from 5.0 V nominal / from 5.5 V with C +10 %, R +1 % |

First-article check of ruling S11 (pull the cable while enumerated; VBUS_UP at TP301 below 0.8 V and
the host LED D311 dark within about 50 ms): the computed figures are 37 ms and 26 ms. The DC-bias loss
of C301 (1 uF 50 V X5R 0603 at 5 V) is not in the tolerance band and only shortens the times.

### 6.4 PWR_EN: stagger capacitors and the 1 nF at the LDO EN pin (rulings S2, S14)

As built: leaf PRTPWRn - R39x 10 k to GND at the hub pin (the BC_EN strap) - R38x 100 k in series -
PWR_EN_n, with the stagger capacitor C38x to GND on the PWR_EN side (none / 100 nF / 220 nF / 470 nF
for leaf ports 1..4, both leaves alike) and C46 of the cell (1 nF, at U4 pin 4) to GND.
Turn-on delay after the hub raises PRTPWR: t = tau x ln(3.3 V / (3.3 V - Vth)), tau = 100 k x
(C38x + 1 nF). Vth is the LDO's enable threshold: TI guarantees "off" below 0.3 V and "on" above 1.0 V,
so 0.3 V gives the earliest and 1.0 V the latest possible turn-on.

| Leaf port (tuners) | C38x + C46 | tau | Delay, nominal parts, Vth 0.3 V .. 1.0 V | Delay with C +-10 %, R +-1 %: earliest .. latest | Off: EN below 0.3 V, nominal / worst case |
|---|---|---|---|---|---|
| 1 (T1, T5) | 0 + 1 nF | 0.10 ms | 0.010 .. 0.036 ms | 0.008 .. 0.040 ms | 0.24 / 0.30 ms |
| 2 (T2, T6) | 100 nF + 1 nF | 10.1 ms | 0.96 .. 3.65 ms | 0.86 .. 4.05 ms | 24.2 / 30.7 ms |
| 3 (T3, T7) | 220 nF + 1 nF | 22.1 ms | 2.11 .. 7.98 ms | 1.88 .. 8.86 ms | 53.0 / 67.1 ms |
| 4 (T4, T8) | 470 nF + 1 nF | 47.1 ms | 4.49 .. 17.00 ms | 4.00 .. 18.89 ms | 112.9 / 143.0 ms |

* Separation between consecutive ports of a leaf whose four PRTPWR pins rise together, if the four LDOs
  have the same threshold: 0.95 / 1.14 / 2.38 ms (ports 1->2, 2->3, 3->4) at 0.3 V, 3.61 / 4.33 /
  9.03 ms at 1.0 V. That is the "about 1 ms or more per cell" of ruling S14.
* What is **not** guaranteed: the order of ports 2, 3 and 4 if their thresholds sit at opposite ends of
  the 0.3 .. 1.0 V window (port 2 latest 4.05 ms, port 3 earliest 1.88 ms). Port 1 is always first, by
  at least 0.8 ms. Parts of one type and lot at one temperature have similar thresholds; TI gives no
  typical value as a number. In practice the host raises the four ports with separate control requests.
* A hub rail of 3.0 / 3.6 V instead of 3.3 V scales the delays by 1.12 / 0.90.
* Off times: the worst case is computed for a leaf in reset with the pin released (100 k + 10 k), C
  +10 %, 3.6 V. The rule "hold a port off for >= 1 s when power-cycling a tuner" covers it seven times.
* The 470 nF part is X5R, 10 V, 0402 (C47339, Preferred Extended; no Basic 470 nF 0402 exists): its
  DC-bias loss matters at 3.3 V (turn-off gets shorter), not below 1 V where the turn-on happens.
* High level at the EN pin: the hub's VOH minus 1 mV (10 nA through 100 k).

History, two lines: ruling U3 as first written was 10 k in series and 100 k + 100 / 220 / 470 nF on the
PWR_EN side (a charged capacitor could be read as BC_EN = 1); S2 moved the 10 k to the hub pin, put
100 k in series and shrank the capacitors to 10 / 22 / 100 nF; S14 restored 100 / 220 / 470 nF.

### 6.5 Leaf BC_EN straps against a charged stagger capacitor (rulings S2, S14)

PRTPWRn of a hub is also the strap BC_ENn, read when RESET_N rises (MCHP Table 3-2, 5.5.1.1); a port
strapped BC_EN = 1 keeps its power on whatever the host does (MCHP 4.1). With the strap pull-down at
the pin and the capacitor behind 100 k, the pin sees at most V_C x 10 k / 110 k = 0.30 V for a capacitor
at 3.3 V (0.33 V at 3.6 V) against VIL = 0.8 V, for any capacitor value and any length of the leaf
reset; the internal pull-down (37 .. 94 k) lowers it further. The strap therefore always reads 0, and
the rule "keep a root port off for >= 100 ms" of the first capture is no longer needed.

History, two lines: with the first network the pin saw up to 2.96 V from a charged 470 nF capacitor
and a leaf reset shorter than 10 .. 35 ms could latch a tuner on until the next power cycle (the
analysis of 2026-12-01 is removed here; it is in the repository history of this file).
Still **UNVERIFIED**: whether a leaf PRTPWR pin drives low or is released while RESET_N is low (not
stated in DS00001692E). It no longer matters for the strap; it changes the turn-off time by 10 %.

### 6.6 Root BC_EN straps and the leaf enable network (ruling S12)

The same recipe on the root: R322 / R323 2.2 k from U301 pin 12 / 16 to GND at the pin, R324 / R325
22 k in series to the leaf's RESET_N + VBUS_DET with C321 / C322 (100 nF, at the leaf).

| Quantity | Value | Limit | Margin |
|---|---|---|---|
| Strap pin with C321 / C322 charged to 3.3 V (3.6 V) | 0.30 V (0.33 V) | VIL 0.8 V | 0.50 V (0.47 V) |
| Strap pin, capacitor empty, 2 x 10 uA leaf leakage | 44 mV | VIL 0.8 V | 0.76 V |
| Leaf RESET_N / VBUS_DET high level, rail 3.3 V | >= 2.75 V | VIH 2.0 V | 0.75 V |
| Leaf RESET_N / VBUS_DET high level, rail 3.0 V | >= 2.46 V | VIH 2.0 V | 0.46 V |
| Filter time constant | 22 k x 100 nF = 2.2 ms (was 1 k x 100 nF = 0.1 ms) | - | leaf released 2.05 ms after the root port is powered, in reset 3.12 ms after it is switched off |

The high level is the root pin's VOH minus 22 k x 20 uA = 0.44 V, the worst-case input leakage of the
two leaf pins (RESET_N is an IS input, VBUS_DET an I input, +-10 uA each, Table 6-1; typical leakage is
nanoamperes). VOH itself: the pin carries 1.5 mA (2.2 k to GND). Microchip gives one point, 2.4 V at
-12 mA and 3.3 V; taken as an ohmic output that is at most 75 ohm, i.e. 0.11 V at 1.5 mA. **That
interpolation is not a datasheet guarantee (UNVERIFIED)**: with the 12 mA figure taken literally the
level would be 1.96 V, 40 mV under VIH. First-article measurement at TP304 / TP305 (expected: about
3.25 V). The 2.2 ms edge is slow; RESET_N is a Schmitt input, VBUS_DET is the input Microchip itself
feeds from a 100 k / 100 k divider.

### 6.9 Remarks on the other items

* 6.1: the schematic note quotes the thresholds for the hub's whole supply range (3.31 V / 1.48 V).
* 6.3: every resistor strap has at least 0.33 V of margin to VIL / VIH with the datasheet's worst
  leakage; 100 k (the upper end of Microchip's 47-100 k range) would have none. Root OCS_N1 / OCS_N2
  now have 10 k to the hub rail (ruling S13) like the leaf pins; before, only the internal pull-up
  (35 .. 90 uA) held them, which the datasheet allows but which leaves an input that reports
  over-current open to coupled noise.
* 6.7: 18 pF is correct for CL = 12 pF if the stray capacitance per pin is 6 pF; +-2 pF of stray
  moves the load by +-1 pF, far inside the hub's +-350 ppm allowance. The datasheet gives no ESR or
  drive-level limit for the crystal (UNVERIFIED, as in spec 03).
* 6.8: 430 mA is the worst-case load of the three hubs on +3V3 with the industrial part. R322 / R323
  add 2 x 1.5 mA while both leaves are enabled.

## 7. Verification runs (2026-12-02)

All commands from `hardware/octotuner/design/`.

| Command | Result |
|---|---|
| `python3 -m octo.build --design standalone/usb/design.py all` (re-run after S11-S17) | `gen: wrote 8 files ... (159 components, 101 nets, 5 sheet instances)`; `ERC: 0 error(s), 0 warning(s)`; `parity: 159 components, 101 nets, 414 connected pins, 7 no-connects compared: PASS`; `fpcheck: 14 symbol/footprint pair(s) over 159 components: 0 error(s), 0 warning(s)`; `bom: 126 fitted parts in 25 lines ...; 0 DNP`; PDF plotted (5 pages) |
| `python3 standalone/usb/tools/netcheck.py standalone/usb/kicad/out/usb_standalone.net` (expectations updated to the as-built circuit) | 134 checks ok, 0 failed: 30 (hub pins, supply, filter, bias, crystal), 28 (D+ / D- chain, U304 pin 5 on `ESD_VCLAMP`), 60 (straps, OCS_N), 16 (reset chain, VBUS_UP members, branch enables, port power, test pads) |
| same, on a copy of the netlist with `USB_T3_P` / `USB_T3_N` exchanged | `[FAIL] U302 port 3: pin 7 USBDP_DN3 = USB_T3_N, pin 6 USBDM_DN3 = USB_T3_P`, exit 1 |
| same, on a copy with U304 pin 5 moved back onto VBUS_UP (the fault of ruling S11) | `[FAIL] U304 pin 2 GND; pin 5 on its own net ...` and `[FAIL] VBUS_UP carries only ... ALSO ['U304']`, exit 1 |
| same, on a copy with R322 set back to 10k | `[FAIL] U301.12 LEAFA_PWR: 2k2 to GND at the pin, 22k -> LEAFA_EN ...`, exit 1 |
| board level: `python3 -m octo.build all`, `python3 tools/netlist_check.py` (design/README.md section 10) | 960 components; ERC 0 / 0; parity PASS; fpcheck 0 errors; netlist check 1645 ok, 0 failed, of which section 8 proves S11-S17 pin by pin; the same checker on the netlist of the first capture: 63 failures, exit 1 |
| ruling B2 (L301 windings): `python3 -m octo.build all` | `gen: wrote 13 files ... (961 components, 563 nets, 17 sheet instances)`, only `usb.kicad_sch` changed; ERC 0 errors / 0 warnings; parity PASS (961 components, 563 nets, 2601 connected pins, 128 no-connects); fpcheck 0 / 0; BOM 879 fitted parts in 99 lines and the DNP list byte-identical to the files before; PDF regenerated; netlist against the one before: exactly the four nets USB_CONN_P / _N and USB_UP_P / _N differ, each by its L301 pin |
| ruling B2: `python3 tools/netlist_check.py` | 1663 checks ok, 0 failed (L301 expectations updated, new check "B2: L301 inputs on the 1/2 side"); the same checker on the netlist before B2: 5 failed, exit 1 |
| ruling B2: `python3 -m octo.build --design standalone/usb/design.py gen erc netlist parity bom`, `netcheck.py` | ERC 0 / 0, parity PASS, BOM unchanged; netcheck ALL CHECKS PASSED; on the standalone netlist before B2: 3 checks failed |
| ruling B2: `python3 tools/bom_verify.py --offline` | 99 lines, 0 mismatches (BOM unchanged) |
| ruling B2: `standalone/usb/tools/b2_proof.py` (section 4.3) | chirality: 0 twists only for L301 swapped / U304 unchanged; constructive route: DRC 0 errors, 0 vias on the upstream pairs |
| `python3 standalone/usb/tools/mk_octo_usb_lib.py`, then `sha256sum -c` against the files before | run of the first capture: symbol library and the three footprints 4 of 4 OK (byte-identical); not repeated for the amendment, `lib/` is unchanged |
| `python3 standalone/usb/tools/fpverify.py` | run of the first capture, output below, `ALL CHECKS PASSED`; not repeated, the footprints are unchanged |
| `python3 standalone/usb/tools/usb_calc.py` | section 6 |

The 159 components are 135 of the USB subsystem (126 BOM parts and the nine test pads of ruling S17)
plus 24 stand-in test pads (one per interface net: USB_T1..8_P / _N, PWR_EN_1..8) that exist only in
the standalone root and carry `bom: false`. The 1 nF capacitors of ruling S14 are inside the tuner
cells and appear only in the board-level netlist.
ERC is clean without exclusions; there is no warning to explain. Four PWR_FLAG symbols are part of
the USB sheets and stay on the real board: one on VBUS_UP (fed by the connector, so no other sheet
may flag that net) and one on each of the three hub rails behind its bead. The flags on GND and +3V3
are on the standalone root only (on the board they belong to the power sheet). `ESD_VCLAMP` needs no
flag: pin 5 of the stock symbol is passive.

`fpverify.py` (test board: the three own footprints, nine vias from `EP_VIAS`, filled ground plane
on L2, rule file = section 3.3 of spec 05 copied verbatim, mask expansion 0.025):

```
test board: hardware/octotuner/design/standalone/usb/kicad/out/fpverify/fpverify.kicad_pcb  (rule file: section 3.3 of 05_jlcpcb_dfm.md, 156 lines)
$ kicad-cli pcb drc ...: Found 0 violations | Found 5 unconnected items | Saved DRC Report to hardware/octotuner/design/standalone/usb/kicad/out/fpverify/drc.json
  [ok] DRC with the binding rule file: 0 violation(s), 0 that are not test-board artefacts (lib_footprint_issues, lib_footprint_mismatch)
      unconnected: Pad A1 [GND] of X3 on F.Cu <-> PTH pad S1 [GND] of X3
      unconnected: PTH pad S1 [GND] of X3 <-> Pad B1 [GND] of X3 on F.Cu
      unconnected: Pad A4 [VBUS] of X3 on F.Cu <-> Pad B4 [VBUS] of X3 on F.Cu
      unconnected: Pad B7 [DM] of X3 on F.Cu <-> Pad A7 [DM] of X3 on F.Cu
      unconnected: Pad A6 [DP] of X3 on F.Cu <-> Pad B6 [DP] of X3 on F.Cu
  [ok] unconnected items: 5, of which 5 are SMD contact lands of the USB-C footprint that the track-less test board does not wire (GND lands to the shell / plane, VBUS, D+ and D- pairs); vias and shell slots are all connected through the L2 plane
Gerbers: fpverify-F_Cu.gtl, fpverify-F_Mask.gts, fpverify-F_Paste.gtp; flashes/regions F.Cu 70, F.Mask 62, F.Paste 60
QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm_Microchip_MaskedStreets
  [ok] F.Mask Gerber over the exposed pad: 4 openings, sizes [(1.55, 1.55)] (policy: 4 x 1.55 x 1.55; no expansion on copper-less aperture pads)
  [ok] masked street width 0.600 / 0.600 mm (policy 0.6)
  [ok] mask windows end at +-1.850 mm = edge of the 3.7 mm copper land
  [ok] F.Paste Gerber: 4 apertures [(1.35, 1.35)], coverage 53.3 % of the land (policy 53 %, window 50-65 %)
  [ok] every paste aperture is centred in a mask window
  [ok] 9 vias, all in the cross; mask beyond the 0.45 mm via pad: min 0.075 mm (policy 0.075)
  [ok] via pads inside the copper land (outermost pad edge at 1.625 of 1.85)
  [ok] pad 37 itself is copper only (mask and paste come from the aperture pads)
  [ok] solder-mask web between adjacent lands: 0.50 - 0.25 - 2 x 0.025 = 0.200 mm (JLCPCB minimum 0.10)
  [ok] land inner edge at 2.300 (GD/2 = 2.30); gap to the EP land 0.450 mm
  [ok] pin 1 at (-2.75, -2) top-left, pin 36 at (-2, -2.75): counter-clockwise from the pin-1 corner as in DS Fig. 3-3
USB_C_Receptacle_HRO_TYPE-C-31-M-12_2020
  [ok] contact order left to right (mouth towards +y): A1 B12 A4 B9 B8 A5 B7 A6 A7 B6 A8 B5 A9 B4 A12 B1
  [ok] locating-peg hole (NPTH 0.6) to the nearest land (A1): 0.260 mm (rule file: >= 0.25)
  [ok] land-to-land gaps [0.2] mm -> mask web 0.15 mm
  [ok] shell slot pads: holes [(0.6, 1.4), (0.6, 1.7)], annular ring 0.30 mm (project: >= 0.30)
  [ok] front slot pad to the board edge: 1.11 mm (rule: copper to edge >= 0.30)
  [ok] shell pad to the outer GND land (same net): 0.225 mm

ALL CHECKS PASSED
```

## 8. Notes for the layout and the assembly files

1. **Hub exposed-pad vias**: place nine 0.45 / 0.20 mm GND vias per hub at the `EP_VIAS` positions
   (footprint coordinates, rotate with the footprint); tented on both sides. The footprint itself
   contains none.
2. **J301 at the board edge**: the board outline must pass through the `Dwgs.User` line of the
   footprint (5.79 mm in front of the peg axis); the connector mouth then overhangs by 0.49 mm.
   Front shell-slot pad to the edge: 1.11 mm.
3. **D+ / D- at J301**: the land order is B7 (D-), A6 (D+), A7 (D-), B6 (D+). A6-B6 and A7-B7 must be
   joined at the connector; the two links (1.0 mm each) interleave, so one runs behind the land row
   and one in front of it, both on L1 (no via, ruling M2 geometry from there on). Then through U304
   pad pairs 3-4 / 1-6 and L301 2 -> 3 (D+) / 1 -> 4 (D-) without a stub (spec 03 6.2 rule 7; L301
   pins per ruling B2: with L301 at rotation 180 the whole path J301 -> U301 is planar, section 4.3).
4. **Shell**: the four S1 slot pads go straight to the ground plane (solid, no thermal relief on L2).
5. **LED rotation**: KiCad pad 1 is the cathode; KENTO numbers the anode as terminal 1. JLCPCB's
   placement preview must show the cathode mark of D310, D311, D331, D351 on pad 1. D310 / D311
   (root, active high): anode towards the series resistor, cathode to GND. D331 / D351 (leaves,
   active low): anode on the hub rail, cathode towards the 1k and pin 28.
6. **Net classes** (ARCHITECTURE section 4): USB90 = `USB_CONN_P/N`, `USB_UP_P/N`, `HUBA_P/N`,
   `HUBB_P/N`, `USB_T1..8_P/N`; everything else on these sheets Default. The toolchain does not
   write net classes.
7. **Placement fields**: the 100 nF capacitors carry a `Place` field ("at hub pin n", "at U305", ...)
   so the netlist tells the layout which capacitor belongs to which pin; C321 / C322 sit at the leaf
   (pins 26 / 27), R324 / R325 at the root. **R322 / R323 (2.2 k) sit directly at U301 pins 12 / 16 and
   R391-R398 (10 k) directly at the leaf PRTPWR pins**: they are the BC_EN straps, the series resistor
   comes after them. C306 sits at U304 pins 5 / 2 with its own via to the ground plane; the net
   `ESD_VCLAMP` is those two pads and must not be joined to VBUS_UP "for tidiness" (ruling S11).
   C38x (stagger) sit at the hub end of PWR_EN_n behind R38x; the 1 nF C46 of each cell sits at the
   LDO EN pin (U4 pin 4), i.e. at the far end of the line.
9. **Test pads (ruling S17)**: TP301 VBUS_UP, TP302 VBUS_OK, TP303 HUB_RST_N, TP304 LEAFA_EN, TP305
   LEAFB_EN (USB root zone); TP381 PWR_EN_1, TP384 PWR_EN_4 (strip A), TP385 PWR_EN_5, TP388 PWR_EN_8
   (strip B). 1.0 mm round pads, top side, mask open, no paste, each carries its net in the field
   `Net`. PWR_EN_n and LEAFx_EN are 100 k / 22 k nodes: a 10 M probe reads 1 % / 0.2 % low, a 1 M
   probe 9 % / 2 %. No test pad on any USB data pair.
8. **J301 temperature rating**: the catalogue lists the receptacle for -30 .. +80 C, below the 85 C
   of the hubs. It sits at the board edge, away from the tuners; noted for the thermal gate (P6).

## 9. Not verified, open, and deviations

Deviations from the texts (all reported in the hand-over):

1. R307 (22 k) is across C301, not across C302 (6.2): as ruling U4 now reads.
2. J301 lands end 0.56 instead of 0.50 mm behind the peg axis (5.2): project rule NPTH to copper
   >= 0.25 mm.
3. J301 shell-slot pads are 1.20 mm wide instead of the drawing's 0.90 mm (5.2): project rule
   annulus >= 0.30 mm for connector pads.
4. The bead uses the stock 0402 land instead of Murata's (5.9): shared BOM line with the tuner cell.
5. Hub exposed pad: mask streets, four paste windows, vias outside the footprint (section 2): spec 05
   3.6, Microchip gives no paste or via pattern.

Not verified:

1. Behaviour of a leaf PRTPWR pin during reset (driven low or high-impedance). After rulings S2 / S14
   it no longer decides a strap (6.5); it changes the tuner turn-off time by 10 %.
1a. VOH of the root PRTPWR pins at 1.5 mA (6.6): interpolated from the one datasheet point; measure
   LEAFA_EN / LEAFB_EN at TP304 / TP305 (>= 2.0 V required, about 3.25 V expected).
1b. USBLC6-2 with pin 5 on a capacitor instead of VBUS (6.2): line capacitance and clamping voltage
   are specified by ST with VBUS connected; the High-Speed eye and an ESD test are first-article items.
1c. The unplug behaviour itself (ruling S11): pull the cable while enumerated, TP301 below 0.8 V and
   D311 dark within about 50 ms (computed 37 ms / 26 ms).
1d. Order of the four LDO enables of a leaf is guaranteed only for port 1 (6.4); VMID dip with four
   cells switched together is the gate of ruling S22.
2. Crystal ESR / drive-level margin of the USB2514B oscillator (not in the datasheet). The crystal
   PDF is the series sheet; CL = 12 pF comes from the catalogue line only.
3. Effect of L301 and U304 on the High-Speed eye; no simulation, no measurement (spec 03 item 8).
4. Root PRTPWR used as reset and VBUS_DET of a leaf is a construction of spec 03, not a Microchip
   application circuit. `lsusb -v` on the first article must show three hubs, "Self Powered",
   "Per-port power switching", "Per-port overcurrent protection", 2 / 4 / 4 ports.
5. How JLCPCB solders the four shell legs of J301 (paste-in-hole or by hand), spec 05 4.4.
6. No Basic-library 470 nF 0402 capacitor was found (two searches, 40 in-stock hits each); C47339 is
   Preferred Extended.
7. The standalone build proves this sheet alone; for the amendment the board-level build was run as
   well (section 7, row "board level"; `design/README.md` section 10). The tuner cell's C46 and the
   power sheet are outside this report.

Requirements this sheet puts on others:

* Power: `+3V3` = 3.3 V +-3 %, **430 mA max** for the three hubs (385 mA typ) plus a few mA for U305,
  U306 and LEDs; rise time <= 100 ms (MCHP Note 6-2); always on while DC is present.
* Tuner cell: no pull-up, no pull-down and no other driver on `PWR_EN`; exactly one capacitor, the
  1 nF of ruling S14 at the LDO EN pin (C46). The 10 k strap pull-down, the 100 k series resistor and
  the stagger capacitor are here. EN high level is the hub rail (3.3 V; EN current 10 nA).
* Root sheet: `PWR_FLAG` on VBUS_UP is on the USB sheet; do not add a second one.
* Software / user guide: keep a tuner port off for >= 1 s when power-cycling (turn-off of port 4 takes
  up to 143 ms). The 100 ms rule for root ports of the first capture is no longer needed.

## 10. Catalogue check (tools/jlc.py, 2026-12-02 04:08 UTC)

BOM of the USB subsystem after rulings S11-S14, S17, taken from the standalone BOM
(`design/standalone/usb/kicad/out/usb_standalone_bom.csv`); every row was fetched by C-number today by
`design/tools/bom_verify.py` (answers in `kicad/out/octotuner_jlc.json`), which asserts for each line
that JLCPCB's MPN equals the catalogue MPN and that the package matches the footprint. The new or
changed lines (C25879, C16772, C47339, C1525, C25744, C25768) were also queried one by one with
`tools/jlc.py` while the catalogue was edited. 25 part types, 126 placements: 14 Basic,
2 Preferred Extended, 9 Extended (hub, USB-C, ESD array, Schmitt buffer, supervisor,
choke, crystal, bead, CC ESD diode; the bead and the CC diode are lines the tuner cell and the RF front
end already carry). Sum at qty-1 prices: 8.48 USD per board, of which 6.69 USD are the three hubs.
Not in the BOM: the nine test pads (`usb_tp_1mm0`, `bom: false`).

Against the first capture: new C25879 (2.2 k, R322 / R323); C16772 (220 nF) and C47339 (470 nF) are
back; the 22 nF line C1532 is gone and the USB sheets no longer use the 10 nF line C15195 (the tuner
cell still does); 100 nF 32 -> 33 (C306 added; C382 / C386 are 100 nF again, C384 / C388 no longer);
10 k unchanged at 26 (R326 / R327 added, R322 / R323 left); 22 k 1 -> 3 (R324 / R325); 1 k 6 -> 4.

| Catalogue key | C-number | MPN (as JLCPCB lists it) | Manufacturer | Package | Library | Stock | USD qty 1 | Used as (qty) |
|---|---|---|---|---|---|---|---|---|
| `usb_hub_usb2514bi` | C58940 | USB2514BI-AEZG-TR | Microchip Tech | TQFN-36-EP(6x6) | Extended | 4 162 | 2.2316 | U301-U303 (3) |
| `usb_conn_usbc_16p` | C165948 | TYPE-C-31-M-12 | Korean Hroparts Elec | SMD | Extended | 374 136 | 0.1872 | J301 (1) |
| `usb_esd_usblc6` | C7519 | USBLC6-2SC6 | STMicroelectronics | SOT-23-6L | Extended | 14 337 | 0.1523 | U304 (1) |
| `usb_buf_74lvc1g17` | C426705 | 74LVC1G17GW,125 | Nexperia | TSSOP-5 | Extended | 23 093 | 0.0882 | U305 (1) |
| `usb_sup_tlv803s` | C132016 | TLV803SDBZR | Texas Instruments | SOT-23 | Extended | 30 523 | 0.1981 | U306 (1) |
| `usb_cmc_acm2012` | C307642 | ACM2012-900-2P-T001 | TDK | SMD,2x1.2mm | Extended | 8 324 | 0.4441 | L301 (1) |
| `usb_xtal_24m` | C70590 | X322524MOB4SI | YXC Crystal Oscillators | SMD3225-4P | Extended | 330 900 | 0.0925 | Y301-Y303 (3) |
| `usb_fb_600r` | C160977 | BLM15PX601SN1D | Murata Electronics | 0402 | Extended | 82 808 | 0.0141 | FB301, FB331, FB351 (3) |
| `usb_tvs_pesd5v0f1bl` | C45961 | PESD5V0F1BL,315 | Nexperia | DFN1006-2 | Extended | 99 150 | 0.0671 | D301, D302 (2) |
| `usb_led_red` | C2286 | KT-0603R | Hubei KENTO Elec | 0603 | Basic | 8 081 960 | 0.0077 | D310, D311, D331, D351 (4) |
| `usb_c_18p` | C1549 | 0402CG180J500NT | FH (Guangdong Fenghua Advanced Tech) | 0402 | Basic | 856 399 | 0.0018 | C319, C320, C339, C340, C359, C360 (6) |
| `usb_c_100n` | C1525 | CL05B104KO5NNNC | Samsung Electro-Mechanics | 0402 | Basic | 36 840 039 | 0.0021 | 33 |
| `usb_c_220n` | C16772 | CL05B224KO5NNNC | Samsung Electro-Mechanics | 0402 | Basic | 397 697 | 0.0045 | C383, C387 (2) |
| `usb_c_470n` | C47339 | CL05A474KP5NNNC | Samsung Electro-Mechanics | 0402 | Preferred Extended | 466 707 | 0.0132 | C384, C388 (2) |
| `usb_c_10u_0603` | C19702 | CL10A106KP8NNNC | Samsung Electro-Mechanics | 0603 | Basic | 11 478 406 | 0.0111 | C310, C330, C350 (3) |
| `usb_c_1u_50v_0603` | C15849 | CL10A105KB8NNNC | Samsung Electro-Mechanics | 0603 | Basic | 15 632 387 | 0.0087 | C301 (1) |
| `usb_r_1k` | C11702 | 0402WGF1001TCE | UNI-ROYAL(Uniroyal Elec) | 0402 | Basic | 26 408 673 | 0.001 | R320, R321, R341, R361 (4) |
| `usb_r_2k2` | C25879 | 0402WGF2201TCE | UNI-ROYAL(Uniroyal Elec) | 0402 | Basic | 3 703 892 | 0.0011 | R322, R323 (2) |
| `usb_r_5k1` | C25905 | 0402WGF5101TCE | UNI-ROYAL(Uniroyal Elec) | 0402 | Basic | 4 611 403 | 0.0008 | R301, R302 (2) |
| `usb_r_10k` | C25744 | 0402WGF1002TCE | UNI-ROYAL(Uniroyal Elec) | 0402 | Basic | 28 078 153 | 0.001 | 26 |
| `usb_r_12k` | C25752 | 0402WGF1202TCE | UNI-ROYAL(Uniroyal Elec) | 0402 | Basic | 783 101 | 0.0013 | R311, R331, R351 (3) |
| `usb_r_22k` | C25768 | 0402WGF2202TCE | UNI-ROYAL(Uniroyal Elec) | 0402 | Basic | 1 475 572 | 0.001 | R307, R324, R325 (3) |
| `usb_r_47k` | C25792 | 0402WGF4702TCE | UNI-ROYAL(Uniroyal Elec) | 0402 | Basic | 4 753 619 | 0.0019 | 9 |
| `usb_r_68k` | C36871 | 0402WGF6802TCE | UNI-ROYAL(Uniroyal Elec) | 0402 | Preferred Extended | 962 873 | 0.0012 | R303 (1) |
| `usb_r_100k` | C25741 | 0402WGF1003TCE | UNI-ROYAL(Uniroyal Elec) | 0402 | Basic | 10 332 451 | 0.0013 | 9 |
