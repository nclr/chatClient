# 02 — RF front end: antenna connector to the eight tuner RF ports

Scope: F connector, protection, optional antenna power feed, out-of-band filtering, low-noise
amplifier, 8-way distribution. 75 ohm system. Catalogue data: JLCPCB, queried 2026-12-01 with
`tools/jlc.py`. Every number in this file is either quoted from a datasheet (file named), or produced
by the script in Appendix A (output in Appendix B). Items that could not be verified are marked
**UNVERIFIED** and collected in section 12.

## 0. Result in one page

**Chain:** F female (Amphenol 531-40047-3) → 90 V gas tube + 1 nF/1 kV series capacitor + 0.4 pF TVS →
5th-order LC high-pass (BOM variant: pass 174 MHz upward, or UHF only) → pi-pad footprint (0 dB default) →
PGA-103+ E-pHEMT gain block with input stabiliser → 6-element LC low-pass that also steps 50 ohm down to
the star impedance → **one star node with eight 75 ohm series resistors** ("source-terminated fan-out") →
eight DC-blocked 75 ohm lines to the tuner cells.

| Quantity (computed, variant VU, nominal parts) | 174–230 MHz | 470 MHz | 650 MHz | 862 MHz |
|---|---|---|---|---|
| Gain antenna connector → each tuner port | +10.1 … +11.7 dB | +8.4 dB | +6.0 dB | +3.8 dB |
| System noise figure seen by each tuner | 1.9 … 3.3 dB | 1.9 dB | 2.5 dB | 3.3 dB |
| Return loss at the antenna connector | 7.3 … 13.9 dB | 14.1 dB | 15.5 dB | 10.1 dB |
| Return loss looking back into a tuner port | ≥ 22 dB | 21.6 dB | 21.8 dB | 25.0 dB |
| Tuner-to-tuner isolation | ≥ 22 dB | 21.9 dB | 21.9 dB | 25.4 dB |
| Tuner port → antenna connector isolation | ≥ 41.9 dB | 38.9 dB | 37.5 dB | 35.8 dB |
| Rejection relative to 650 MHz gain | FM 108 MHz: 17 dB, 88 MHz: 25 dB | – | – | 1.8 GHz: 46 dB |

A single RTL-SDR-class tuner has NF 3.5 dB (R820T datasheet p.7). With this front end each of the
eight tuners sees 1.9–3.3 dB, i.e. the 8-way split costs no sensitivity. Antenna levels of 35–85 dBuV
per multiplex arrive at the tuners as 41–91 dBuV (650 MHz); the LNA stays ≥ 17.8 dB below its 1 dB
compression point with eight multiplexes at 85 dBuV.

**Why this split and not the others** (section 5): the resistive fan-out is within about 0.6 dB of the
system NF of a ferrite-hybrid tree or a Wilkinson tree, has the same or better isolation (≥ 21 dB), is
flat from DC to beyond 1 GHz (band III comes for free), needs eight 1 % resistors instead of seven
wound components at USD 2–3 each or 42 tolerance-sensitive L/C parts, and is the only candidate whose
behaviour is fully predictable from resistor tolerances.

**Interfaces to the other subsystems**

| Net | Direction | Requirement |
|---|---|---|
| `RF_T1` … `RF_T8` | to tuner cells | 75 ohm line each, any length (source-terminated; lengths need not match). Source impedance ≈ 85–90 ohm resistive, DC-blocked on my side (1 nF). Tuner cell must not add ESD diodes or > 0.5 pF shunt capacitance at its input and should place its own input parts at the far end of the line. |
| `+5V_RF` | from power | 5.0 V ± 2 %, ≤ 5 mV p-p ripple/noise 10 kHz–1 MHz (linear regulator after the buck, not the tuner 5 V/USB rail). Load: 97 mA typ / 120 mA max (PGA-103+ datasheet p.3) plus, only if the antenna feed is enabled, up to 250 mA into a shorted coax (MIC2091 limit, datasheet p.3). |
| `GND` | – | Solid layer-2 ground under the whole RF section. |

Board area of the whole subsystem: about 30 mm x 20 mm plus the connector (estimate from part count,
not from a layout).

## 1. Sources

| What | Source (in `docs/datasheets/` unless a URL is given) |
|---|---|
| PGA-103+ pins, gain, NF, P1dB, OIP3, current, thermal resistance, ESD class | `PGA-103+_C3008207.pdf` (LCSC copy of the Mini-Circuits datasheet, REV. A), pages 2–5 |
| PGA-103+ S-parameters, 9 files 4.75/5/5.25 V x −45/+25/+85 °C, 10 MHz–20 GHz | `PGA-103+_S2P.zip` from `https://www.minicircuits.com/pages/s-params/PGA-103+_S2P.zip` |
| PGA-103+ low-frequency instability and stabilising network | `PGA-103+_AN-60-064_stabilization.pdf` (Mini-Circuits AN-60-064 Rev D) |
| Tuner NF, S11, IIP3, max input, sensitivity | `R820T_datasheet.pdf` p.7 and p.12 |
| Ferrite splitter data | `TCP-2-10+_C879853.pdf`; clones `H2TCP-2-10+_C20416902.pdf`, `STCP210+_C5125529.pdf` |
| F connector | `F_Amphenol_531-40047-3_C3174829.pdf`; rejected alternative `F_DS803FPR0016_C2979612.pdf` |
| Gas tube | `Bourns_2051-09-SM_C719173.pdf` |
| TVS | `PESD5V0F1BL_C45961.pdf` (Nexperia) |
| Antenna-feed limiter | `MIC2091-1YM5_C148025.pdf` |
| Chokes | `LQW2BASR22J00L_C337958.pdf`, `LQW18ANR39J00D_C98096.pdf` (Murata) |
| Buffer amplifier used in the architecture comparison | `PSA4-5043+_C5240848.pdf` |
| Second source for pin numbers | EasyEDA symbols/footprints via `easyeda2kicad` for C3008207, C3174829, C148025, C45961, C719173, C8598 |

Unit convention: in 75 ohm, dBuV = dBm + 108.75. 35 dBuV = −73.75 dBm, 85 dBuV = −23.75 dBm.
DVB-T noise bandwidth 7.61 MHz → kTB = −105.2 dBm.

## 2. Input connector, protection, antenna power feed

### 2.1 Connector

| Candidate | C-number | Stock | USD (qty 1) | Verdict |
|---|---|---|---|---|
| Amphenol RF 531-40047-3, F female, right-angle, through-hole | C3174829 | 1950 | 2.86 | **Chosen.** Drawing states 3/8-32 UNEF-2A thread, DC–3 GHz, return loss 30 dB to 1 GHz. |
| Molex 73330-0030, right-angle | C3175112 | 995 | 1.70 | Not evaluated: the catalogue entry has no datasheet link. |
| dosinconn DS803FPR0016, right-angle | C2979612 | 3926 | 0.42 | Rejected: the drawing dimensions the thread as "ø9.70 metric" (公制牙), not 3/8-32 UNEF. Mating with standard F plugs is not assured. |
| dosinconn DOSIN-803-0182 | C5119715 | 2623 | 0.93 | Not evaluated in detail (same manufacturer, thread callout not checked). |

Assembly: through-hole, so it is a JLCPCB "extended / through-hole" placement (wave or hand solder by
JLCPCB); it is in the assembly catalogue, so no hand soldering by the user is needed.
Footprint (datasheet "recommended PCB footprint" and EasyEDA footprint `RF-TH_531-40047-3` agree):
centre contact hole ø1.19 mm at (0, 0); four body legs ø2.36 mm at (±3.81, ±3.81) mm.
EasyEDA pad numbers: 1 = centre contact, 2–5 = legs. The connector body overhangs the board edge; the
mechanical engineer must take the 7.78 mm contact-to-front dimension from the drawing.

### 2.2 Protection

Topology (signal order): `J1` → gas tube to ground → 1 nF / 1 kV series capacitor → low-capacitance
bidirectional TVS to ground → high-pass filter (two shunt inductors to ground) → LNA.

| Part | Why | Verified data |
|---|---|---|
| GDT1 Bourns 2051-09-SM-RPLF (C719173, 1812, stock 5044) | Crowbar for slow, energetic transients (induced lightning, static build-up on an ungrounded antenna) | DC sparkover 90 V ± 30 %; impulse sparkover < 600 V at 1 kV/µs; capacitance < 0.5 pF; 2 kA 8/20 µs x 10; arc voltage ≈ 10 V; glow-to-arc transition < 1 A (datasheet p.1) |
| C1 1 nF 1 kV X7R 0805, YAGEO CC0805KRX7RCBB102 (C309495) | DC block and the element that survives until the gas tube fires | – |
| D1 Nexperia PESD5V0F1BL (C45961, SOD882, stock 119 741) | Fast clamp for ESD, bidirectional so it never rectifies the RF | Cd 0.4 pF typ / 0.55 max; VRWM 5.5 V; VBR 6–10 V; IEC 61000-4-2 ±10 kV contact; 2.5 A 8/20 µs, clamp ≤ 15 V (datasheet p.1–4) |
| R1 1 Mohm 1206 (200 V) | Bleeds static charge from a DC-open antenna so the gas tube does not have to | – |
| R2 100 kohm | Defines the DC potential of the otherwise floating node between C1 and C2 | – |
| D3 (same TVS, **not fitted**) | Reserve footprint next to the LNA-side shunt inductor, to be fitted only if the ESD test of section 11 fails | – |

Computed (Appendix B, section 9):

- An IEC 61000-4-2 8 kV discharge (150 pF source) charge-shares onto C1: V(C1) = 8 kV x 150/(150+1000) = **1043 V**
  with 1 nF. With a 22 pF high-pass capacitor used directly as the first element it would be 6977 V. This is
  why the large high-voltage capacitor comes first and the small filter capacitors sit behind the TVS.
- Before the gas tube fires on a 1 kV/µs surge, C1 passes I = C dV/dt = **1.0 A** for less than 1 µs into
  D1 (rated 2.5 A 8/20 µs).
- The two parasitic capacitances on the 75 ohm line (connector pad + gas tube + jumper pad ≈ 0.8 pF, TVS + pad ≈
  0.5 pF) are included in every result of this file and are varied ± 0.3 pF in the tolerance run.

Limits, stated plainly: the gas tube is a secondary protector. A direct or near-direct strike on an
outdoor antenna needs the usual external measures (mast earthing, coax grounding block). PGA-103+ is ESD
class 1A (250–500 V HBM, datasheet p.5), so the amplifier depends entirely on D1 and on the high-pass
filter; ESD immunity at the connector must be tested on the prototype.

### 2.3 Antenna power feed (bias tee): included, default OFF

Included because it can be made without touching the main path: the only thing added to the RF line is
one pad of the open link `JP1` (included in the 0.8 pF node capacitance above).

`+5V_RF` → U2 MIC2091-1YM5 (fixed limit, auto-retry) → D2 Schottky → `ANT_BIAS` (100 nF + 100 pF, TVS D4,
10 kohm bleed) → L1 220 nH → `JP1` → `RF_ANT`.

- Voltage: **5 V only.** Set-top-box style active antennas are fed with 5 V. 12 V masthead amplifiers come
  with their own power inserter; putting 12 V behind a solder jumper risks destroying 5 V antennas, so it is
  deliberately not offered.
- Current limit: MIC2091 100 mA minimum continuous, limit 100/150/200 mA at Vout 4.5 V and 100/175/250 mA
  into a short (datasheet p.3). L1 is rated 400 mA.
- Voltage at the connector (computed): 4.51 V at 100 mA, 4.66 V at 30 mA (switch 0.7 ohm, Schottky ≈ 0.35 V,
  choke 0.7 ohm).
- RF cost when enabled (computed): the 220 nH choke shunts the 75 ohm line with 241 ohm at 174 MHz (return
  loss 16.2 dB, 0.10 dB loss), 650 ohm at 470 MHz (24.8 dB, 0.014 dB), 1192 ohm at 862 MHz (30 dB). Choke
  self-resonance ≥ 820 MHz (Murata datasheet), i.e. at or above the top of the band, where a choke is at its best.
- Gas tube hold-over: arc voltage ≈ 10 V is above the 5 V feed, so the tube cannot stay conducting from the feed.
- `JP1` is a two-pad link with a 0603 land pattern (≥ 0.6 mm gap), not a 0.2 mm-gap solder jumper: when open it
  must stand off the gas tube sparkover voltage (< 600 V). It is closed with a solder blob or a 0 ohm 0603.
- Consequence of enabling it: the choke is a DC path, so slow surges no longer fire the gas tube; they flow
  through L1 into D4 (SMF5.0A, 200 W 10/1000 µs). D2 keeps a positive surge out of the MIC2091 (absolute
  maximum 6 V on VOUT); a negative surge pulls VOUT about 0.7 V below ground through D2, limited by the switch's
  own current limit. This is a residual risk of the powered mode only.

## 3. Out-of-band rejection

**Below the band (FM broadcast, low VHF, HF): yes, a high-pass is needed, and it is always fitted.**
Reasons: (1) PGA-103+ gain rises to 26 dB at 100 MHz, more than in the wanted band; (2) second-order products
of FM stations (f1 + f2 = 176–216 MHz) fall exactly into band III; (3) below 100 MHz the amplifier is only
conditionally stable (section 4.3), and a filter that is reactive there would otherwise be its source.
The filter is a 5-element ladder C–L–C–L–C (series C2, shunt L2, series C3, shunt L3, series C4); C4 is at the
same time the LNA input DC block and the two shunt inductors tie the line to ground for static and for the
residue of an ESD pulse. Values were chosen on the E12 (C) / E24 (L) grids by coordinate descent on the
complete network including the measured LNA S-parameters and the protection parasitics (objective: mean plus
minimum UHF gain, antenna return loss ≥ 10 dB in UHF and ≥ 7 dB in band III, FM rejection, LNA load VSWR ≤ 2).

| Variant (same footprints) | C2 | L2 = L3 | C3 | C4 | Computed |
|---|---|---|---|---|---|
| **VU** (default: 174–230 and 470–862 MHz) | 22 pF | 30 nH | 10 pF | 47 pF | 88/98/108 MHz: −18.8/−14.8/−11.1 dB gain to the tuner (antenna-to-tuner gain is +6.0 dB at 650 MHz) |
| **U** (470–862 MHz only) | 12 pF | 13 nH | 3.3 pF | 6.8 pF | 88/98/108 MHz: −55/−51/−48 dB; 174/230 MHz: −31/−21 dB |

Dissipative loss of the whole input network ahead of the LNA (this adds directly to NF): 0.17–0.28 dB across
UHF for VU, 0.28–1.04 dB for U, 0.75–2.17 dB in band III for VU (worst at 174 MHz, the filter corner).

**Above the band (mobile networks): a low-pass after the LNA is fitted; it cannot solve the 700/800 MHz problem.**

- Far out (GSM/LTE 1800, UMTS 2100, LTE 2600, 2.4 GHz): a silicon tuner mixes with LO harmonics, so 3 x (470…862) =
  1.41–2.59 GHz maps onto UHF channels. The 6-element ladder between LNA and star node (Ca 5.6 pF, La 8.2 nH,
  Cb 6.8 pF, Lb 8.2 nH, Cc 8.2 pF, Lm 4.3 nH) gives, relative to the 650 MHz gain, 23 dB at 1.41 GHz, **46 dB at
  1.8 GHz**, 68 dB at 2.4 GHz. It sits after the LNA, so it costs no noise figure. The same six parts perform the
  50 → 18.75 ohm impedance step-down for the star (section 5), so they are needed anyway.
- Close in (5G/LTE 700 uplink 703–733 MHz, downlink 758–788 MHz; LTE 800 downlink 791–821 MHz, uplink 832–862 MHz):
  these lie inside the band the brief makes mandatory. Even if a site only needs 470–694 MHz, an LC filter
  cannot separate 694 from 703 MHz. Computed for a 7th-order 0.1 dB Chebyshev low-pass with fc = 700 MHz and
  inductor Q = 55: attenuation 1.4 dB at 694 MHz (already hurting the wanted band), 1.6–3.2 dB at 703–733 MHz,
  5.6–9.5 dB at 758–788 MHz, 9.8–13.8 dB at 791–821 MHz, 15–19 dB at 832–862 MHz. That is not protection.
  Stocked alternatives do not change this: the Mini-Circuits LTCC low-pass parts (LFCN-630+, C2683434, stock 1108,
  USD 2.84, 3 dB point 830 MHz per the catalogue; LFCN-900+, C2683433, 3 dB at 1075 MHz; LFCN-1000+, C879868) are
  50 ohm parts with skirts no steeper than the LC ladder, and the catalogue queries "SAW filter 698MHz",
  "SAW 470MHz", "low pass filter 700MHz" and "DVB-T filter" returned nothing (not an exhaustive search).
  A user with a real LTE problem fits an external F-connector LTE filter in front of the board.
- Therefore the defence against in-band mobile signals is linearity, not filtering (computed): a 100 dBuV
  (−8.8 dBm) base-station carrier drives the LNA to +8.6 dBm, 13.7 dB below P1dB; third-order products of two such
  carriers are equivalent to 35 dBuV at the input. A handset close to the antenna producing 110 dBuV leaves only
  3.7 dB to P1dB (products equivalent to 65 dBuV): reception of neighbouring channels is degraded for the duration
  of that transmission. The pad of section 7 is the remedy at such sites.

"Fitted or bypassable": both filters are plain 0402 L/C, and both bypass states were computed with the same model.

- Low-pass bypassed (0 ohm in La and Lb, Ca and Cb not fitted; Cc and Lm stay because they are the impedance
  step): UHF gain 8.7 → 3.8 dB (within 0.7 dB of the default), antenna return loss ≥ 12 dB in UHF, rejection at 1.8 GHz
  only 20 dB below the 650 MHz gain instead of 46 dB. The low-pass therefore costs nothing in the passband and is
  fitted by default.
- High-pass bypassed (1 nF in C2, C3, C4; L2 not fitted; L3 stays as DC return): UHF gain 8.4 → 4.0 dB, but the
  FM band then passes with +3…+5 dB gain. Not recommended. Stability is not affected (the computation in 4.3 is
  independent of the source network).

## 4. Low-noise amplifier

### 4.1 Candidates in stock (jlc.py, 2026-12-01)

Figures marked (ds) were read from the datasheet PDF; the others are the catalogue description strings and
were not checked against a datasheet.

| Part | C-number | Stock | USD | Gain | NF | OIP3 | P1dB | Supply | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| **Mini-Circuits PGA-103+** (SOT-89) | C3008207 | 467 | 2.77 | 22.1 dB @0.4 GHz, 16.2 dB @1 GHz (ds) | 0.5–0.6 dB (ds) | +39.0 dBm @0.4 GHz, +41.9 dBm @1 GHz (ds) | +21.5 / +22.5 dBm (ds) | 5 V, 97 mA (ds) | **Chosen** |
| Mini-Circuits PSA4-5043+ (SOT-343) | C5240848 | 3246 | 2.15 | 22.1 / 18.4 dB @0.5/1 GHz (ds) | 0.65–0.75 dB (ds) | +32.1 / +33.5 dBm (ds) | +19.3 / +19.8 dBm (ds) | 5 V 58 mA or 3 V 33 mA (ds) | Runner-up: 8 dB less OIP3 for 2 dB more gain |
| Analog Devices ADL5611 (SOT-89) | C208262 | 1409 | 6.08 | 22.2 dB | 2.1 dB | +40 dBm | +21 dBm | 5 V, 94 mA | NF 1.5 dB worse; candidate second source in the same package (pinout UNVERIFIED) |
| Analog Devices ADL5536 (SOT-89) | C207669 | 1504 | 5.30 | 19.4 dB | 2.7 dB | – | +19.7 dBm | 5 V, 105 mA | NF |
| Analog Devices ADL5545 (SOT-89) | C208550 | 934 | 3.87 | 24.1 dB | 2.9 dB | +36.4 dBm | +18.1 dBm | 5 V, 56 mA | NF |
| Qorvo TQP3M9028 (SOT-89) | C415711 | 718 | 6.74 | 14.5 dB | 2 dB | – | +20.7 dBm | 5 V, 85 mA | Too little gain for a 12 dB split |
| Qorvo TQP3M9036 (DFN 2x2) | C920261 | 737 | 4.01 | 19.8 dB | 0.45 dB | – | +20 dBm | 3.3–5.25 V | Band and stability not checked; DFN |
| Qorvo QPL9503 (DFN 2x2) | C470924 | 464 | 4.94 | 21.6 dB | 0.9 dB | +35.5 dBm | +19 dBm | 3.3–5.25 V | Starts at 600 MHz: no band III, not even 470 MHz |
| Qorvo SBB5089Z (SOT-89) | C19631614 | 785 | 7.72 | – | – | – | – | – | Price |
| Mini-Circuits GALI-74+ (SOT-89) | C879860 | 123 | 4.09 | 25.1 dB | 2.7 dB | +38 dBm | +19.2 dBm | ≈ 4.8 V via dropping resistor | Low stock, NF |
| NXP BGA2869 (SOT-363) | C515583 | 852 | 2.34 | 32 dB | 3.1 dB | +23 dBm | +10 dBm | 5 V, 24 mA | **Unsuitable:** 85 dBuV x 8 multiplexes x 32 dB = +17 dBm wanted output from a +10 dBm P1dB part |
| NXP BGA2817 / BGA2818 / BGA2867 | C2654187 / C440700 / C2654205 | 2761 / 4738 / 879 | 1.01 / 1.90 / 0.51 | – | 3.3–3.8 dB | – | – | 3.3 / 5 V, 17–20 mA | Same low-current family as BGA2869: NF and linearity |
| Infineon BFP740 / BFP640ESD, NXP BFU550A (discrete) | C439776 / C672126 / C3199902 | 1245 / 2474 / 3841 | 0.53 / 0.19 / 1.34 | – | – | – | – | – | Would need a custom bias, match and stability design with no S-parameter-verified margin; the stocked "BFU580Q/BFU590Q" are third-party copies (Slkor, Vollgo), not NXP |
| 75 ohm CATV MMICs (NXP BGA3012/3015/3018/3023) | – | 0 | – | – | – | – | – | – | Not stocked |
| SPF5189Z | – | 0 | – | – | – | – | – | – | Not stocked (brief); PGA-103+ is the pin-compatible Mini-Circuits equivalent (datasheet p.1) |

PGA-103+ is chosen because it combines the lowest NF with the highest third-order intercept and 1 dB
compression point of everything in stock, and because its manufacturer publishes S-parameters over voltage
and temperature, which allowed the stability and matching below to be computed instead of assumed.
Stock 467 limits one build to 467 boards.

### 4.2 Pins and bias (datasheet p.2, 4; EasyEDA symbol agrees)

| Pin | Name | Connection |
|---|---|---|
| 1 | RF-IN | `LNA_IN`; needs an external DC block (C4) |
| 2 and 4 (tab) | GND | Ground, with via holes directly at the tab ("use via holes ... to reduce ground path inductance") |
| 3 | RF-OUT and DC-IN | `LNA_OUT`; 5 V through the choke L5, RF through the DC block C9 |

- Supply: device voltage 4.8–5.2 V (datasheet p.3). `+5V_RF` → FB1 (BLM18PG221, 0.1 ohm) → `+5V_LNA`
  (10 µF + 100 nF + 100 pF) → L5 (220 nH, 0.70 ohm max) → pin 3. Computed drop 68 mV in the choke plus about
  10 mV in the bead: Vd ≈ 4.92 V from a 5.00 V rail.
- Dissipation 485 mW typ (600 mW at 120 mA); junction-to-ground-lead 36 °C/W → 17 °C (22 °C) above the lead.
  Absolute maximum 1 W / 200 mA.
- The choke is modelled with 0.16 pF self-capacitance (self-resonance ≥ 820 MHz per the Murata datasheet).

### 4.3 Stability

The bare device is **not** unconditionally stable: AN-60-064 states k < 1 below 100 MHz, and the S-parameters
confirm it (µ = 0.29 at 10 MHz, 0.81 at 50 MHz, 0.97 at 100 MHz, > 1 from 150 MHz; Appendix B section 2).
A high-pass filter is exactly the kind of source that provokes this, because it is purely reactive at 10–100 MHz.

Measures:

1. Shunt R-L-C at pin 1 as in the application note, values re-computed for this circuit:
   **L4 390 nH + R6 100 ohm + C5 1 nF** to ground. (The note uses 620 nH + 150 ohm + 330 pF. In the same
   computation 680 nH + 150 ohm + 330 pF gives a minimum µ of 1.09 at 30 MHz; 390 nH + 100 ohm + 1 nF gives 1.26.)
2. The resistive star: no tuner impedance, not even all seven other ports shorted or open, can present a
   reactive load to the amplifier.

Computed result: for the two-port "LNA pin 1 → any tuner port", including the output network and the star,
the minimum of µ and µ' over all nine S-parameter files (4.75/5.0/5.25 V x −45/+25/+85 °C) and three load cases
is **1.26** over 10 MHz–6 GHz (reached at 4.8 GHz; 1.32 at 50 MHz, 1.35 at 500 MHz). µ > 1 at this plane means: stable for every passive
impedance the filter, cable and antenna can present. Without the stabiliser the same computation gives
µ = −5.2 at 10 MHz.

Not covered by the data: below 10 MHz (the S-parameter files start there) and the validity of ideal lumped
models above about 3 GHz. Both must be checked on the prototype with a spectrum analyser (section 11).

### 4.4 Matching to 75 ohm

No separate matching parts. With a 50 ohm load the S-parameters give an LNA input impedance of 40 − j19 ohm at
470 MHz and 35 − j9 ohm at 862 MHz, and it moves with the load because of the amplifier's internal feedback. The
optimiser used the high-pass elements to bring the antenna port to a computed return loss of 10.1–15.5 dB across
470–862 MHz (variant VU; U: 11.4–28 dB). Noise parameters are not published, so the
NF with this non-50-ohm source is taken as the datasheet value plus a 0.15 dB allowance (**UNVERIFIED**).

On the output side the amplifier sees 28–45 ohm real with −j11…−j21 ohm (VSWR 1.6–2.0 referred to 50 ohm) in UHF
and 26–34 ohm +j15…+j18 ohm in band III (VSWR 1.8–2.2). The datasheet P1dB and OIP3 are for a 50 ohm load;
the effect of this moderate mismatch on linearity is **UNVERIFIED** and is the reason all linearity statements
below carry large margins.

## 5. The 8-way split

### 5.1 Candidates and their network behaviour

All were analysed with the same nodal solver in a 75 ohm system (Appendix A `split_models`, Appendix B section 4).

| | a1 matched resistive star | **a3 source-terminated fan-out (chosen)** | b1 lumped Wilkinson tree | b2 microstrip Wilkinson tree | c ferrite hybrid tree | d active (buffers) |
|---|---|---|---|---|---|---|
| Parts | 9 x 59 ohm | 8 x 75 ohm (+ 8 x 1 nF DC block), driven from a node matched to 18.75 ohm | 7 x (2 x 24 nH, 2 x 2.2 pF, 1 x 4.4 pF, 150 ohm) = 42 parts | 14 quarter-wave 106 ohm lines + 7 x 150 ohm | 7 x TCP-2-10+ class 2-way, each with 150 ohm and 2 x 1.5 pF = 28 parts | d1: 4 x PSA4-5043+ after a 4-way resistive split; d2: 8 x PSA4-5043+ |
| Split loss 470 / 650 / 862 MHz | 18.1 dB flat | **12.04 dB flat** (9.03 dB division + 3.01 dB in the series resistors) | 9.6 / 9.7 / 10.6 dB | 10.3 / 10.3 / 10.4 dB | 9.9 / 10.1 / 10.5 dB | net gain (see 5.2) |
| Split loss 174–230 MHz | 18.1 dB | **12.04 dB** | 11.8–12.4 dB | 11.9–12.6 dB | 9.6 dB | – |
| Port-to-port isolation, worst pair | 18.1 dB | **24.1 dB** ideal source; 21.4–25.4 dB with the real LNA network | 12.2 dB (470), 25 dB (650), 13.6 dB (862); 5.6 dB in band III | 16.1 / 36 / 14.6 dB; 6.7 dB in band III | 17.9–19.1 dB UHF, 21–22 dB band III (pairs on different hybrids: 35+ dB) | very high between buffers; 6 dB inside a resistive pair |
| Output port return loss | > 40 dB | **24.1 dB** ideal; 21.2–25.0 dB real | ≥ 17 dB UHF, 9.7 dB at 174 MHz | ≥ 33 dB UHF, 12.5 dB at 174 MHz | ≈ 20 dB (assumed from the 50 ohm VSWR curves) | amplifier S22 |
| Bandwidth | DC to several GHz | **DC to several GHz** | about 470–860 MHz at best: the pi-section equivalent is a low-pass with cutoff √2 x f0 | 470–862 MHz with isolation falling to 15 dB at the edges | 5–1000 MHz | amplifier |
| Tolerance sensitivity (Monte Carlo) | 1 % resistors: ± 0.05 dB | **1 % resistors: 12.04 → 12.09 dB worst case** | L ± 5 %, C ± 0.1 pF: loss up to 11.6 dB at 862 MHz, isolation down to 11.3 dB at 470 MHz | trace-width etch tolerance on a 0.09 mm line (not simulated) | wound part, unit-to-unit spread per datasheet min/typ (isolation min 16 dB) | gain spread of 8 amplifiers, ± 1.5 dB each |
| Board area (estimate) | 5 x 5 mm | **6 x 6 mm hub** | 7 cells of about 4 x 4 mm plus routing ≈ 150 mm² | 14 x 67.7 mm = 0.95 m of line; not buildable (below) | 7 x (4.1 x 3.8 mm + 3 parts) ≈ 280 mm² | 4–8 x 30 mm² plus supply filtering |
| BOM cost at JLC qty-1 prices | USD 0.01 | **USD 0.09** | ≈ USD 0.9 | USD 0.01 | USD 14.8 (Sunltech STCP210+, C5125529, 1005 in stock), 17.9 (HenryTech H2TCP-2-10+, C20416902, 904), 21.5 (Mini-Circuits TCP-2-10+, C879853, 280) | d1 ≈ USD 9, d2 ≈ USD 18, plus 0.4–0.8 W |
| What goes wrong in production | Nothing electrical; but needs 6 dB more LNA gain than exists (5.2) | Wrong resistor value on the reel is the only failure mode; tombstoned 0402 opens one tuner only | Inductor value/Q spread shifts the band; a single wrong value degrades four or eight outputs; band III lost | 106 ohm needs < 0.09 mm trace on the JLC 0.21 mm prepreg (computed: 0.09 mm gives 101 ohm), i.e. below the fabrication limit | Stock of a single-source wound part (280–1005 pieces = 40–143 boards); hand-wound parts have the widest spread; 50 ohm part used at 75 ohm is uncharacterised | 8 more ESD-sensitive actives, 8 more bias networks, oscillation risk per stage, worst linearity |

Notes on individual candidates:

- **a3** is not the textbook matched star. The amplifier output is transformed to 18.75 ohm (= 150 ohm / 8) and
  each tuner is fed through a 75 ohm series resistor. Half of the power is burnt in the resistors (3 dB), which buys
  a reflection-free source end for every tuner line and isolation that follows from the low node impedance:
  S(tuner i → tuner j) = 2 x [Zn / (150 + Zn)] x (75 / 150) with Zn = 18.75 ohm ∥ (150/7) ohm = 10.0 ohm → 24.1 dB.
- **c**: the TCP-2-10+ needs an external isolation resistor (100 ohm between pins 3 and 4 in a 50 ohm system,
  datasheet p.1), so it can be adapted to 75 ohm with 150 ohm; its transformer is still a 50 ohm design, and the
  numbers used here are its 50 ohm typical data (total loss 3.19–3.63 dB, isolation 27.5 dB at 200 MHz falling to
  20.9 dB at 800 MHz). A 75 ohm version exists in the catalogue (H3-TCP-2-10-75+, C55549412) with 4 pieces in stock.
  Other stocked ferrite parts: SBTC-2-10+ (C879888, 73), HT-SBTC-2-10L (C5333357, 329), 4-way HT-SCA-4-10+ (C5333371, 86, USD 13.80).
- **b2**: with the outer prepreg of the standard JLC 4-layer stack (0.2104 mm, εr 4.4 assumed) a 0.09 mm trace is
  101 ohm, 0.20 mm is 73 ohm (Hammerstad formula, Appendix B section 9). The 106 ohm arms are therefore not
  manufacturable without ground cut-outs.
- **LTCC splitters**: the stocked ones (Mini-Circuits SCN-2-xx, SP-2xx, WP4xx; MEGSINE MPD0306S2 300–600 MHz,
  MPD0710W2 700–1000 MHz) are all narrow-band parts for other bands. None covers 470–862 MHz.

### 5.2 Cascade analysis (Appendix B section 5)

Common to all rows: 0.45 dB input loss, PGA-103+ (gain 19.3 / 17.4 dB at 650 / 862 MHz from the S-parameters;
OIP3 +40.2 / +41.2 dBm interpolated from the datasheet), 1.0 dB loss in the post-LNA filter, then the split, then a
tuner with NF 3.5 dB. "Minimum level" is the antenna level for 64-QAM 3/4: −105.2 dBm + NFsys + 20.2 dB, where
20.2 dB is what the R820T datasheet sensitivity (−81.5 dBm, p.12) implies at its 3.5 dB NF.
IIP3fe is the input-referred intercept of everything ahead of the tuner.

| Architecture | Net gain 650 / 862 MHz | NFsys 650 / 862 MHz | IIP3fe 650 / 862 MHz | Min. level 650 / 862 MHz |
|---|---|---|---|---|
| a1 LNA + matched star | −0.3 / −2.2 dB | 5.6 / 6.9 dB | +21.4 / +24.3 dBm | 29.3 / 30.7 dBuV |
| **a3 LNA + fan-out (chosen)** | **+5.8 / +3.9 dB** | **2.6 / 3.35 dB** | **+21.4 / +24.3 dBm** | **26.4 / 27.1 dBuV** |
| b1 LNA + lumped Wilkinson tree | +8.1 / +5.4 dB | 2.0 / 2.8 dB | +21.4 / +24.3 dBm | 25.8 / 26.5 dBuV |
| b2 LNA + microstrip Wilkinson tree | +7.5 / +5.6 dB | 2.15 / 2.7 dB | +21.4 / +24.3 dBm | 25.9 / 26.5 dBuV |
| c LNA + ferrite hybrid tree | +7.7 / +5.5 dB | 2.1 / 2.75 dB | +21.4 / +24.3 dBm | 25.9 / 26.5 dBuV |
| d1 LNA + 4-way + 4 pair buffers | +10.5 / +8.6 dB | 3.1 / 4.0 dB | **+5.6 / +7.6 dBm** | 26.9 / 27.7 dBuV |
| d2 LNA + 8-way + 8 buffers | +15.4 / +13.5 dB | 2.1 / 2.6 dB | **+2.7 / +4.6 dBm** | 25.8 / 26.4 dBuV |
| e two LNAs with 12 dB pad between + fan-out | +13.1 / +9.3 dB | 2.0 / 2.7 dB | +13.3 / +17.7 dBm | 25.8 / 26.5 dBuV |
| p no LNA, ferrite tree only | −10.6 / −10.9 dB | 14.1 / 14.4 dB | (passive) | 37.8 / 38.1 dBuV |

Reading of the table:

- An amplifier is required: without one the 35 dBuV requirement is missed by about 3 dB (row p).
- All passive splits behind the same LNA have the same linearity; they differ by at most 0.6 dB in noise figure
  (a3 against b/c). The matched star (a1) loses 3 dB of sensitivity and is rejected for that reason.
- Every buffer amplifier after the split lowers the front-end intercept by 16–20 dB and buys nothing in
  sensitivity (d1, d2). Active distribution is rejected.
- A second LNA stage (e) gains 0.6 dB NF at the cost of 8 dB of intercept, 0.5 W and more gain than the tuners
  want. Rejected.
- With the tuner included the system intercept is set by the tuner at maximum gain; whatever value that has
  (the datasheet gives only +35 dBm at minimum LNA gain; the −10 dBm used for the IIP3sys column in Appendix B is
  an **assumption**), each dB of net gain ahead of it costs one dB. This argues for moderate net gain (4–8 dB),
  which is what a3 delivers.

### 5.3 Signal levels, 35–85 dBuV (Appendix B section 6; 650 MHz, eight equal multiplexes)

In-band third-order distortion of a noise-like multi-carrier load is computed as
NPR = 2 x (OIP3 − Ptotal,out) − 1.76 dB. Derivation: for y = a1 x + a3 x³ and Gaussian x of power S, the distortion
term has power (8/3) S³/OIP3² (two-tone OIP3 definition), i.e. S/D = 2 (OIP3 − S) − 4.26 dB in total. 3/4 of it lies
around the fundamental band (the rest around the third harmonic), and for a flat occupied band 2/3 of that lies inside
the band, with a density at band centre 9/8 of the in-band average: S/D = 2 (OIP3 − S) − 1.76 dB at band centre.
Scattered multiplexes spread the products over more spectrum, so this is the pessimistic case.

| Antenna, per mux | At each tuner, per mux | At each tuner, total | LNA output, total | Below LNA P1dB | NPR (LNA) | Thermal C/N |
|---|---|---|---|---|---|---|
| 35 dBuV | 40.8 dBuV | −58.9 dBm | −45.9 dBm | 67.8 dB | > 100 dB | 28.8 dB |
| 45 dBuV | 50.8 dBuV | −48.9 dBm | −35.9 dBm | 57.8 dB | > 100 dB | 38.8 dB |
| 55 dBuV | 60.8 dBuV | −38.9 dBm | −25.9 dBm | 47.8 dB | > 100 dB | 48.8 dB |
| 65 dBuV | 70.8 dBuV | −28.9 dBm | −15.9 dBm | 37.8 dB | > 100 dB | 58.8 dB |
| 75 dBuV | 80.8 dBuV | −18.9 dBm | −5.9 dBm | 27.8 dB | 90.4 dB | 68.8 dB |
| 85 dBuV | 90.8 dBuV | −8.9 dBm | +4.1 dBm | 17.8 dB | 70.4 dB | 78.8 dB |

64-QAM needs about 20 dB. The LNA is never the limit. The tuner maximum input is +10 dBm (R820T datasheet p.12);
the highest total here is −8.9 dBm at 650 MHz (about −6.5 dBm at 470 MHz, where the gain is 2.4 dB higher). Whether
the R820T2 automatic gain control behaves well with eight multiplexes at 91 dBuV is a tuner property that this
subsystem cannot compute; the pad of section 7 exists for that case.

Second order (variant VU only): the difference frequency of two UHF multiplexes can fall into band III. With two
multiplexes at 85 dBuV the LNA output is −4.8 dBm each; with an **assumed** OIP2 of +50 dBm (not in the
datasheet) the product is 55 dB down.

### 5.4 Isolation in practice (Appendix B section 7)

- A tuner whose input return loss changes from perfect to 6 dB, at any phase, changes the level at a
  neighbour by at most **0.36 dB**; a tuner input that is open or shorted (unpowered cell) by at most 0.73 dB.
  The R820T input return loss is specified as 10 dB (p.12): effect ≤ 0.22 dB.
- If all seven other tuners present the same 6 dB mismatch with the worst common phase, the level shifts by up to
  2.9 dB. That is a static offset inside the tuner's gain-control range, not an interaction that varies with what
  the neighbours are doing.
- Local-oscillator leakage: the R820T datasheet gives no figure (**UNVERIFIED**). In DVB-T mode the LO sits a few
  MHz from the wanted channel, i.e. inside the adjacent channel, which another tuner may be receiving. With the
  computed 21.4 dB minimum isolation, a leakage of −70 dBm at one tuner's pin arrives at its neighbours at −92 dBm
  (17 dBuV), and −50 dBm arrives at −72 dBm (37 dBuV); the wanted signal there is ≥ 39 dBuV (35 dBuV at the antenna plus 3.8 dB at 862 MHz). Towards the antenna
  the reverse isolation is 35.8–44 dB: −70 dBm → 3 dBuV, −50 dBm → 23 dBuV at the connector.
  The leakage must be measured on the first tuner cell; if it exceeds about −55 dBm, the fix is in the tuner cell
  (a 3 dB pad at its input raises the isolation by 6 dB).
- A 75 ohm line of any length between star and tuner: the source end has 21.6 dB return loss or better, the
  tuner 10 dB, so the gain ripple versus frequency is ± 0.22 dB. Line lengths therefore need no matching.

### 5.5 Tolerances of the chosen design (Appendix B section 8)

400 Monte Carlo runs: inductors ± 2 %, capacitors ± 5 % (at least ± 0.25 pF), resistors ± 1 %, node parasitics
± 0.3 pF, LNA file drawn at random from the nine voltage/temperature files.

| Variant VU | 174 MHz | 200 MHz | 230 MHz | 470 MHz | 560 MHz | 650 MHz | 740 MHz | 862 MHz | 1800 MHz |
|---|---|---|---|---|---|---|---|---|---|
| Gain min / median / max, dB | 8.6 / 10.0 / 10.9 | 11.2 / 11.6 / 11.8 | 10.4 / 10.9 / 11.3 | 8.0 / 8.3 / 8.6 | 6.5 / 7.0 / 7.3 | 5.4 / 6.0 / 6.3 | 4.5 / 5.1 / 5.5 | 3.0 / 3.7 / 4.3 | −42 / −40 / −37 |
| Antenna return loss, min, dB | 4.9 | 9.5 | 5.7 | 11.2 | 11.6 | 12.6 | 9.4 | 7.7 | – |
| Tuner-port return loss, min, dB | 21.4 | 21.8 | 21.4 | 21.0 | 20.5 | 20.8 | 22.1 | 23.4 | – |
| Tuner-tuner isolation, min, dB | 21.7 | 22.3 | 21.8 | 21.5 | 21.0 | 21.3 | 22.5 | 24.0 | – |

Variant U: gain 6.6–8.0 dB at 470 MHz, 3.4–4.5 dB at 862 MHz; antenna return loss ≥ 7.3 dB; isolation ≥ 20.9 dB.
The device-to-device gain spread of the LNA itself (14.7–18.0 dB at 1 GHz, datasheet p.3, i.e. ± 1.6 dB) is not
contained in the S-parameter files and adds directly to these gain figures.

The band-edge antenna return loss (4.9 dB at 174 MHz, 7.7 dB at 862 MHz in the worst run) is the weakest computed
figure of the design. It costs up to 1.7 dB of mismatch loss at 174 MHz, which is already inside the gain row.

## 6. Chosen design: performance summary

Nominal values, all from Appendix B sections 1–3.

| Variant VU | 88 | 108 | 174 | 200 | 230 | 470 | 560 | 650 | 740 | 862 | 950 | 1410 | 1800 | 2400 MHz |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gain antenna → tuner, dB | −18.8 | −11.1 | 10.1 | 11.7 | 11.0 | 8.4 | 7.0 | 6.0 | 5.1 | 3.8 | 2.6 | −16.6 | −39.6 | −61.6 |
| RL antenna, dB | – | – | 7.4 | 13.9 | 7.3 | 14.1 | 14.3 | 15.5 | 12.5 | 10.1 | – | – | – | – |
| System NF, dB | – | – | 3.27 | 2.25 | 1.91 | 1.93 | 2.21 | 2.49 | 2.78 | 3.31 | – | – | – | – |

| Variant U | 88 | 108 | 174 | 230 | 470 | 560 | 650 | 740 | 862 | 950 | 1410 | 1800 | 2400 MHz |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gain antenna → tuner, dB | −55.3 | −47.9 | −31.4 | −21.2 | 7.5 | 6.7 | 5.6 | 5.0 | 4.1 | 2.8 | −16.3 | −39.1 | −61.9 |
| RL antenna, dB | – | – | – | – | 11.4 | 15.6 | 12.2 | 14.6 | 28.4 | – | – | – | – |
| System NF, dB | – | – | – | – | 2.70 | 2.51 | 2.73 | 2.91 | 3.26 | – | – | – | – |

The gain falls by 4.6 dB from 470 to 862 MHz because the amplifier's own gain does (21.3 → 17.4 dB). It is left
uncorrected: equalising it would mean throwing away gain, and therefore noise figure, at the low end.
GSM/LTE 900 downlink (925–960 MHz) is not attenuated (+2.6 dB at 950 MHz); it is too close to 862 MHz for LC parts.

Noise budget at 650 MHz (VU): input network 0.20 dB, LNA 0.55 + 0.15 dB, and the 12.9 dB loss between LNA output
and tuner port together with the 3.5 dB tuner contribute the remaining 1.6 dB after division by the 19.1 dB
available LNA gain.

## 7. Gain reduction for strong-signal sites

`ATT1`: a 75 ohm pi-pad footprint (R3 shunt, R4 series, R5 shunt, 0402) between the high-pass filter and the LNA
DC-block capacitor C4. It is placed there, and not directly at the LNA pin, because pin 1 carries the device's
gate bias and must not see a DC path to ground; the pad's shunt resistors sit on the node that L3 already holds
at 0 V. A pad in front of the LNA protects both the LNA and all eight tuners.

| Attenuation | R3 = R5 (shunt) | R4 (series) | Nearest E24 | System NF at 650 MHz (VU) |
|---|---|---|---|---|
| 0 dB (default) | not fitted | 0 ohm | – | 2.5 dB |
| 3 dB | 438.6 ohm | 26.4 ohm | 430 / 27 ohm | about 5.5 dB (not run; 0 dB value plus pad) |
| 6 dB | 225.7 ohm | 56.0 ohm | 220 / 56 ohm | 8.75 dB |
| 10 dB | 144.4 ohm | 106.7 ohm | 150 / 110 ohm | 12.8 dB |
| 15 dB | 107.4 ohm | 204.2 ohm | 110 / 200 ohm | about 17.5 dB (not run) |

With 10 dB fitted, a 60 dBuV multiplex still has 43 dB thermal C/N, and 85 dBuV x 8 arrives at the tuners as
81 dBuV per multiplex. The default build ships with 0 dB; the resistor values are not placed by JLCPCB (only R4 =
0 ohm is). An LNA bypass path was considered and not included: it needs two extra links with stubs on the
most sensitive node, and a 10–15 dB pad achieves the same protection.

## 8. Netlist-grade component table

Net names are proposals. "Pin → net" uses the pin numbers verified in section 1 sources; two-terminal passives are
unpolarised (pin 1 listed first). Stock and price: JLCPCB 2026-12-01, qty 1. Library: B = basic,
P = preferred extended, E = extended.

### 8.1 Always fitted (variant VU values; variant U differences in 8.3)

| Ref | Part / value | Package | C-number | Lib | Stock | USD | Pin → net |
|---|---|---|---|---|---|---|---|
| J1 | Amphenol RF 531-40047-3, F female right-angle | THT | C3174829 | E | 1950 | 2.8556 | 1 (centre) → `RF_ANT`; 2, 3, 4, 5 (legs) → `GND` |
| GDT1 | Bourns 2051-09-SM-RPLF, 90 V gas tube | 1812 | C719173 | E | 5044 | 0.5252 | 1 → `RF_ANT`; 2 → `GND` |
| R1 | 1 Mohm 1 % 200 V | 1206 | C17927 | B | 2 367 807 | 0.0034 | `RF_ANT`; `GND` |
| C1 | 1 nF 1 kV X7R, YAGEO CC0805KRX7RCBB102 | 0805 | C309495 | E | 263 891 | 0.0343 | `RF_ANT`; `RF_B` |
| D1 | Nexperia PESD5V0F1BL,315 | SOD882 (DFN1006-2) | C45961 | E | 119 741 | 0.0672 | 1 (K1) → `RF_B`; 2 (K2) → `GND` (symmetrical device) |
| R2 | 100 kohm 1 % | 0402 | C25741 | B | 10 505 782 | 0.0013 | `RF_B`; `GND` |
| C2 | 22 pF C0G 50 V, Samsung CL05C220JB5NNNC | 0402 | C70464 | E | 219 330 | 0.0111 | `RF_B`; `HPF_N1` |
| L2 | 30 nH ± 2 %, Murata LQW15AN30NG00D | 0402 | C91623 | E | 5681 | 0.0444 | `HPF_N1`; `GND` |
| C3 | 10 pF C0G 50 V, Samsung CL05C100JB5NNNC | 0402 | C32949 | B | 1 378 918 | 0.0058 | `HPF_N1`; `HPF_N2` |
| L3 | 30 nH ± 2 %, Murata LQW15AN30NG00D | 0402 | C91623 | E | 5681 | 0.0444 | `HPF_N2`; `GND` |
| R4 | 0 ohm (ATT1 series position) | 0402 | C17168 | B | 11 341 010 | 0.0011 | `HPF_N2`; `ATT_N` |
| C4 | 47 pF C0G 50 V, Samsung CL05C470JB5NNNC | 0402 | C84706 | E | 54 001 | 0.0077 | `ATT_N`; `LNA_IN` |
| L4 | 390 nH ± 5 %, Murata LQW18ANR39J00D (SRF ≥ 800 MHz) | 0603 | C98096 | E | 3634 | 0.0480 | `LNA_IN`; `STAB_A` |
| R6 | 100 ohm 1 % | 0402 | C25076 | B | 8 740 610 | 0.0011 | `STAB_A`; `STAB_B` |
| C5 | 1 nF C0G 50 V, Samsung CL05C102JB5NNNC | 0402 | C307441 | E | 213 306 | 0.0104 | `STAB_B`; `GND` |
| U1 | Mini-Circuits PGA-103+ | SOT-89 | C3008207 | E | 467 | 2.7735 | 1 (RF-IN) → `LNA_IN`; 2 and tab 4 (GND) → `GND`; 3 (RF-OUT & DC-IN) → `LNA_OUT` |
| L5 | 220 nH ± 5 %, 400 mA, 0.70 ohm, Murata LQW2BASR22J00L (SRF ≥ 820 MHz) | 0805 | C337958 | E | 7123 | 0.1379 | `LNA_OUT`; `+5V_LNA` |
| FB1 | Murata BLM18PG221SN1D, 220 ohm @100 MHz, 1.4 A, 0.1 ohm | 0603 | C80165 | E | 146 032 | 0.0149 | `+5V_RF`; `+5V_LNA` |
| C6 | 100 pF C0G 50 V, Samsung CL05C101JB5NNNC | 0402 | C26409 | E | 415 877 | 0.0062 | `+5V_LNA`; `GND` (closest to L5) |
| C7 | 100 nF X7R 16 V, Samsung CL05B104KO5NNNC | 0402 | C1525 | B | 25 937 442 | 0.0035 | `+5V_LNA`; `GND` |
| C8 | 10 µF X5R 25 V, Samsung CL21A106KAYNNNE | 0805 | C15850 | B | 9 543 184 | 0.0302 | `+5V_LNA`; `GND` |
| C9 | 1 nF C0G 50 V | 0402 | C307441 | E | 213 306 | 0.0104 | `LNA_OUT`; `LPF_0` |
| C10 (Ca) | 5.6 pF ± 0.25 pF C0G 50 V, FH 0402CG5R6C500NT | 0402 | C1574 | E | 87 037 | 0.0045 | `LPF_0`; `GND` |
| L6 (La) | 8.2 nH ± 2 %, Murata LQW15AN8N2G00D | 0402 | C84404 | E | 37 625 | 0.0619 | `LPF_0`; `LPF_1` |
| C11 (Cb) | 6.8 pF ± 0.25 pF C0G 50 V, Samsung CL05C6R8CB5NNNC | 0402 | C318598 | E | 16 592 | 0.0140 | `LPF_1`; `GND` |
| L7 (Lb) | 8.2 nH ± 2 %, Murata LQW15AN8N2G00D | 0402 | C84404 | E | 37 625 | 0.0619 | `LPF_1`; `LPF_2` |
| C12 (Cc) | 8.2 pF ± 0.25 pF C0G 50 V, Samsung CL05C8R2CB5NNNC | 0402 | C318599 | E | 11 633 | 0.0114 | `LPF_2`; `GND` |
| L8 (Lm) | 4.3 nH ± 0.1 nH, Murata LQW15AN4N3B00D | 0402 | C91625 | E | 51 375 | 0.0537 | `LPF_2`; `RF_STAR` |
| R11…R18 | 75 ohm 1 %, UNI-ROYAL 0402WGF750JTCE (8 pcs) | 0402 | C25133 | P | 467 832 | 0.0011 | `RF_STAR`; `BR1`…`BR8` |
| C21…C28 | 1 nF C0G 50 V (8 pcs) | 0402 | C307441 | E | 213 306 | 0.0104 | `BR1`…`BR8`; `RF_T1`…`RF_T8` |

### 8.2 Antenna power feed (fitted; inactive until JP1 is closed) and reserve footprints

| Ref | Part / value | Package | C-number | Lib | Stock | USD | Pin → net |
|---|---|---|---|---|---|---|---|
| JP1 | Link, **open by default**, closed with solder or 0 ohm | 0603 land pattern, gap ≥ 0.6 mm | – | – | – | – | `RF_ANT`; `BIAS_HOT` |
| L1 | 220 nH, Murata LQW2BASR22J00L | 0805 | C337958 | E | 7123 | 0.1379 | `BIAS_HOT`; `ANT_BIAS` |
| C14 | 100 nF X7R | 0402 | C1525 | B | 25 937 442 | 0.0035 | `ANT_BIAS`; `GND` |
| C15 | 100 pF C0G | 0402 | C26409 | E | 415 877 | 0.0062 | `ANT_BIAS`; `GND` (closest to L1) |
| R7 | 10 kohm 1 % | 0402 | C25744 | B | 29 563 406 | 0.0010 | `ANT_BIAS`; `GND` |
| D4 | Littelfuse SMF5.0A, 5 V unidirectional TVS | SOD-123FL | C151296 | E | 98 505 | 0.1180 | cathode → `ANT_BIAS`; anode → `GND`. Pad numbering **UNVERIFIED** (EasyEDA symbol names the pins only "1" and "2"; the Littelfuse PDF was not read) |
| D2 | B5819W Schottky 40 V 1 A, Changjing | SOD-123 | C8598 | B | 1 529 975 | 0.0237 | 2 ("+", anode) → `ANT_PWR`; 1 ("−", cathode) → `ANT_BIAS` (EasyEDA symbol; manufacturer datasheet not read) |
| U2 | Microchip MIC2091-1YM5-TR, 100 mA limit, auto-retry | SOT-23-5 | C148025 | E | 1180 | 0.7386 | 1 (VIN) → `+5V_RF`; 2 (GND) → `GND`; 3 (EN, must not float) → `+5V_RF`; 4 (FAULT/, open drain) → not connected; 5 (VOUT) → `ANT_PWR` |
| C13 | 1 µF X5R 25 V, Samsung CL05A105KA5NQNC (datasheet asks for ≥ 1 µF at VIN) | 0402 | C52923 | B | 10 422 915 | 0.0047 | `+5V_RF`; `GND` |
| C16 | 100 nF X7R | 0402 | C1525 | B | 25 937 442 | 0.0035 | `ANT_PWR`; `GND` |
| R3, R5 | ATT1 shunt positions, **not fitted** | 0402 | – | – | – | – | R3: `HPF_N2`; `GND`. R5: `ATT_N`; `GND` |
| D3 | Reserve TVS (PESD5V0F1BL), **not fitted** | SOD882 | (C45961) | E | – | – | 1 → `HPF_N2`; 2 → `GND` |

### 8.3 Variant U (UHF only): four values change

| Ref | Value | C-number | Lib | Stock | USD |
|---|---|---|---|---|---|
| C2 | 12 pF C0G, Samsung CL05C120JB5NNNC | C26406 | E | 57 403 | 0.0077 |
| L2, L3 | 13 nH ± 2 %, Murata LQW15AN13NG00D | C341684 | E | 5915 | 0.0406 |
| C3 | 3.3 pF ± 0.25 pF C0G, FH 0402CG3R3C500NT | C1565 | P | 91 642 | 0.0025 |
| C4 | 6.8 pF ± 0.25 pF C0G, Samsung CL05C6R8CB5NNNC | C318598 | E | 16 592 | 0.0140 |

Totals (variant VU): 53 placed parts, parts cost USD 7.97 per board at qty-1 prices, of which the connector and
the LNA are USD 5.63. About 20 distinct extended part numbers; JLCPCB charges a one-off feeder fee per distinct
extended part per order.

## 9. Layout rules

Trace widths are the DFM engineer's; the electrical requirements are:

1. **Impedances.** `RF_ANT` and `RF_T1…8`: 75 ohm. Everything between J1 and `RF_STAR` is electrically short
   (keep the whole chain J1 → U1 under 25 mm and U1 → `RF_STAR` under 20 mm), so its trace impedance is uncritical;
   use the 75 ohm width up to C4 and the same or a wider trace after U1. For orientation only (Hammerstad, 0.2104 mm
   prepreg, εr 4.4 assumed): 0.20 mm ≈ 73 ohm, 0.16 mm ≈ 81 ohm. A 0.2 mm trace 100 mm long has noticeable
   conductor loss (order of 0.5–0.8 dB at 862 MHz, estimate, not computed); if the DFM engineer can reference the
   tuner lines to layer 3 through a layer-2 cut-out, the wider trace is preferable.
2. **Component pads on 75 ohm lines.** 0402 pads are wider than the trace; remove layer-2 copper under the pads of
   C1, D1 and the J1 centre pin only if the DFM engineer's calculation shows more than 0.3 pF excess. The model
   already contains 0.8 pF at `RF_ANT` and 0.5 pF at `RF_B`.
3. **Protection order is physical order.** J1 pin → GDT1 (its ground pad straight to the J1 leg copper and to
   layer 2 with ≥ 4 vias) → C1 → D1. The surge current path J1 → GDT1 → J1 shell must not cross the LNA ground.
   Keep ≥ 1.0 mm clearance between `RF_ANT` copper and everything else except ground (600 V impulse before the
   tube fires); JP1 pad on the trace itself, no stub. R1 (1206) bridges `RF_ANT` to ground at the connector.
4. **Shunt inductors L2, L3 and stabiliser L4** at right angles to each other and to the signal path, ≥ 1.5 mm apart
   (unshielded wire-wound parts couple). Same for L6, L7, L8: alternate their orientation by 90°.
5. **LNA.** Ground tab on a copper area with at least 6 vias (0.3 mm drill) directly under and beside the tab, as
   the datasheet layout PL-313 asks; pin 2 joined to the tab copper. Input (`LNA_IN`) and output (`LNA_OUT`)
   traces leave in opposite directions; no copper of the output network closer than 3 mm to `LNA_IN`.
   C6 (100 pF) within 1 mm of the cold end of L5. The stabiliser branch L4–R6–C5 leaves `LNA_IN` with zero stub
   (L4 pad on the trace).
6. **Star node.** `RF_STAR` is one copper island of at most 3 mm diameter. The eight resistors R11–R18 sit radially
   (or in two rows of four) with one pad each on the island; each is followed immediately by its capacitor and
   then by its 75 ohm line. No trace between island and resistor. L8 lands on the island.
7. **Branch routing.** The eight lines need not be equal in length or symmetric (section 5.4). Requirements:
   adjacent lines ≥ 3 trace-widths apart or separated by a grounded guard with stitching vias; a via fence
   (pitch ≤ 5 mm, i.e. < λ/20 at 862 MHz on FR-4) along both sides of each line where it runs beside another line
   or beside digital circuitry; layer changes only with an adjacent ground via; no line under or within 5 mm of a
   28.8 MHz crystal, an RTL2832U, the hub or a regulator inductor.
8. **Ground.** Unbroken layer-2 plane under the entire front end and under every tuner line. No split between
   "RF ground" and the rest; the J1 shell is bonded to the plane at all four legs.
9. **Placement relative to noise sources.** Anything that couples in ahead of U1 is amplified by 17–25 dB before
   it reaches all eight tuners. Harmonics of 28.8 MHz (e.g. 17 x 28.8 = 489.6 MHz) and USB high-speed spectral
   lines fall in band. Therefore: J1 and the chain up to U1 in a board corner, ≥ 25 mm from the nearest switching
   regulator inductor and its switch node, ≥ 20 mm from the USB hub, its crystal and the upstream USB connector,
   and ≥ 15 mm from the nearest tuner crystal. `+5V_RF` routed as a trace on an inner or bottom layer away from
   the buck converter, entering the area at FB1.
10. **Shield provision.** A via-stitched ground ring (1 mm wide, solder-mask opening) around the area J1…`RF_STAR`
    so that a shield can may be soldered on if the prototype shows pick-up. No stocked can was selected.
11. **Single-side assembly.** All parts of this subsystem are on the top side; J1 is the only through-hole part.

## 10. What can go wrong in production (chosen design)

| Risk | Consequence | Mitigation |
|---|---|---|
| PGA-103+ stock (467) runs out | No build | Order the full quantity with the first batch; ADL5611 (C208262) is a candidate in the same package after its pinout and stability are verified |
| PGA-103+ damaged by ESD in handling (class 1A) | Dead or noisy front end, all eight tuners affected | JLC ESD handling; functional test of gain at one tuner port per board |
| Wrong or mixed 0402 inductor reel (ten similar values) | Shifted filter corner, gain dip in part of the band | Only four distinct inductor values in 0402 (30 nH, 8.2 nH, 4.3 nH; variant U 13 nH); production test at 474, 650 and 858 MHz |
| F connector thread or centre contact out of spec | Intermittent input | Amphenol part with dimensioned drawing chosen over the cheaper metric-thread part |
| Gas tube pad or JP1 clearance bridged by solder or flux residue | Leakage or flash-over path | 1.0 mm clearance rule; JP1 0603 gap |
| Variant mix-up VU / U | Band III missing or FM rejection lower than expected | Variant is four BOM lines; mark the variant on the silkscreen |

## 11. To be confirmed by measurement on the prototype

These cannot be established by computation with the data available.

1. Gain and return loss J1 → each tuner port, 50 MHz–3 GHz (75 ohm network analyser or 50 ohm with minimum-loss
   pads): confirms section 6 and the parasitic assumptions (0.8 pF / 0.5 pF).
2. Stability: spectrum at a tuner port, 100 kHz–6 GHz, with J1 open, shorted, and connected to 1 m and 10 m of
   unterminated coax, at 4.75 V and 5.25 V, cold and warm. Covers the region below 10 MHz where no S-parameters exist.
3. System noise figure at a tuner port (noise source at J1), in particular the 0.15 dB allowance for the
   non-50-ohm source.
4. LNA linearity into the actual 28–45 ohm load: two-tone OIP3 and P1dB at 500 and 800 MHz.
5. R820T2 LO leakage at its RF pin and the resulting level at a neighbouring tuner and at J1.
6. R820T2 behaviour with eight multiplexes at 85–90 dBuV at its input (AGC, bit error rate) to decide whether
   strong-signal sites need ATT1.
7. ESD: IEC 61000-4-2 contact discharge to the J1 centre pin, ± 2/4/8 kV, LNA gain and noise checked afterwards.
   If it fails, fit D3.
8. Antenna feed: voltage at J1 with 30 and 100 mA load, behaviour into a short, and RF loss with JP1 closed.
9. Pick-up of 28.8 MHz harmonics and USB noise at the tuner ports with J1 terminated (decides on the shield can).
10. Insertion loss of the 75 ohm tuner lines as routed.

## 12. UNVERIFIED items and assumptions (complete list)

- LNA noise figure with a non-50-ohm source: datasheet typical + 0.15 dB assumed.
- LNA OIP3 / P1dB into a VSWR ≤ 2 load: datasheet 50 ohm values used.
- LNA OIP2: +50 dBm assumed (not specified).
- Tuner IIP3 at maximum gain: −10 dBm assumed (datasheet states only +35 dBm at minimum LNA gain).
- Tuner LO leakage: not specified; −70 and −50 dBm used as examples.
- Inductor Q: 35 at 500 MHz, scaling with √f, used for all 0402 inductors (Murata specifies Q at one frequency only).
- Parasitic capacitances at `RF_ANT` (0.8 pF) and `RF_B` (0.5 pF): estimates until the footprints are drawn.
- Ferrite splitter behaviour in a 75 ohm system (comparison only; not used in the design).
- Stackup figures used for the microstrip feasibility numbers (0.2104 mm, εr 4.4).
- Pin 1 / pin 2 polarity of D4 (SMF5.0A) and the manufacturer datasheet of D2 (B5819W): taken from EasyEDA / package convention.
- ADL5611 pin compatibility: not checked.
- Catalogue-description figures in the LNA candidate table for parts other than PGA-103+ and PSA4-5043+.
- C/N requirement: derived from the R820T datasheet sensitivity, not from the DVB-T standard text.
- Stability below 10 MHz and model validity above 3 GHz.

## Appendix A — analysis script

Save as `octo_rf.py` and run `python3 octo_rf.py docs/datasheets/PGA-103+_S2P.zip` (numpy only; about 20 s).
The component values in `DESIGN` were found with the same network functions by coordinate descent over E12
capacitor and E24 inductor values (optimiser not included; the script evaluates the result).

```python
#!/usr/bin/env python3
"""octo_rf.py - OctoTuner RF front-end analysis (numpy only).
usage: python3 octo_rf.py [path/to/PGA-103+_S2P.zip]
Everything is computed from: Mini-Circuits PGA-103+ S-parameters (zip from minicircuits.com),
datasheet numbers quoted in section 3 of 02_rf_frontend.md, and the component values in DESIGN below."""
import sys, zipfile, io
import numpy as np
ZIP = sys.argv[1] if len(sys.argv) > 1 else "/home/user/chatClient/hardware/octotuner/docs/datasheets/PGA-103+_S2P.zip"
db = lambda x: 20*np.log10(np.maximum(np.abs(x), 1e-12))
db10 = lambda x: 10*np.log10(np.maximum(x, 1e-30))
lin = lambda d: 10**(d/10.0)
DBUV = 90 + 10*np.log10(75)            # dBuV(75 ohm) = dBm + 108.75
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- nodal solver
class Net:
    def __init__(s, f): s.f = np.asarray(f, float); s.w = 2*np.pi*s.f; s.idx = {}; s.st = []
    def n(s, name):
        if name == 'gnd': return -1
        return s.idx.setdefault(name, len(s.idx))
    def y(s, a, b, y): s.st.append(((s.n(a), s.n(b)), np.broadcast_to(np.asarray(y, complex), s.f.shape)))
    def R(s, a, b, r): s.y(a, b, 1.0/r)
    def L(s, a, b, l, q=35.0, fq=500e6, cp=0.0):   # ESR = wL/Q at fq, ~sqrt(f); cp = parallel self-capacitance
        esr = (2*np.pi*fq*l/q)*np.sqrt(s.f/fq); s.y(a, b, 1.0/(esr + 1j*s.w*l) + 1j*s.w*cp)
    def C(s, a, b, c, esr=0.15, esl=0.0): s.y(a, b, 1.0/(esr + 1j*s.w*esl + 1.0/(1j*s.w*c)))
    def nport(s, nodes, Y): s.st.append((tuple(s.n(x) for x in nodes), np.asarray(Y, complex)))
    def tline(s, a, b, z0, length, eeff, loss_db_m=0.0):
        g = (loss_db_m/8.686 + 1j*s.w*np.sqrt(eeff)/299792458.0)*length
        Y = np.empty((len(s.f), 2, 2), complex); Y[:, 0, 0] = Y[:, 1, 1] = 1/(z0*np.tanh(g)); Y[:, 0, 1] = Y[:, 1, 0] = -1/(z0*np.sinh(g))
        s.nport((a, b), Y)
    def sblock(s, nodes, S, z0=50.0):
        I = np.eye(S.shape[1]); s.nport(nodes, np.array([np.linalg.solve((I+x).T, (I-x).T).T for x in S])/z0)
    def sparams(s, ports, z0s):
        N = len(s.idx); Y = np.zeros((len(s.f), N, N), complex)
        for nodes, y in s.st:
            if y.ndim == 1:
                a, b = nodes
                if a >= 0: Y[:, a, a] += y
                if b >= 0: Y[:, b, b] += y
                if a >= 0 and b >= 0: Y[:, a, b] -= y; Y[:, b, a] -= y
            else:
                for i, ni in enumerate(nodes):
                    for j, nj in enumerate(nodes):
                        if ni >= 0 and nj >= 0: Y[:, ni, nj] += y[:, i, j]
        pi = [s.idx[p] for p in ports]; z = np.asarray(z0s, float); rhs = np.zeros((len(s.f), N, len(pi)), complex)
        for k, p in enumerate(pi): Y[:, p, p] += 1.0/z[k]; rhs[:, p, k] = 1.0/z[k]
        V = np.linalg.solve(Y, rhs); S = np.empty((len(s.f), len(pi), len(pi)), complex)
        for i in range(len(pi)):
            for k in range(len(pi)): S[:, i, k] = 2*V[:, pi[i], k]*np.sqrt(z[k]/z[i]) - (i == k)
        return S

def read_s2p(member, f_out):
    rows = [[float(x) for x in l.split()[:9]] for l in io.TextIOWrapper(zipfile.ZipFile(ZIP).open(member)) if l.strip() and l[0] not in '!#']
    a = np.array(rows); cx = lambda i: 10**(a[:, i]/20)*np.exp(1j*np.deg2rad(a[:, i+1]))
    ip = lambda v: np.interp(f_out, a[:, 0], v.real) + 1j*np.interp(f_out, a[:, 0], v.imag)
    S = np.empty((len(f_out), 2, 2), complex); S[:, 0, 0], S[:, 1, 0], S[:, 0, 1], S[:, 1, 1] = ip(cx(1)), ip(cx(3)), ip(cx(5)), ip(cx(7))
    return S, a[:, 0]
def mu(S):      # Edwards-Sinsky: mu>1 (and mu'>1) <=> unconditionally stable
    s11, s12, s21, s22 = S[:, 0, 0], S[:, 0, 1], S[:, 1, 0], S[:, 1, 1]; d = s11*s22 - s12*s21
    return (1-abs(s11)**2)/(abs(s22-d*np.conj(s11))+abs(s12*s21)), (1-abs(s22)**2)/(abs(s11-d*np.conj(s22))+abs(s12*s21))
def gav(S, gs):  # available gain and output reflection for source reflection gs (same ref impedance)
    s11, s12, s21, s22 = S[:, 0, 0], S[:, 0, 1], S[:, 1, 0], S[:, 1, 1]
    go = s22 + s12*s21*gs/(1-s11*gs); return (1-abs(gs)**2)*abs(s21)**2/(abs(1-s11*gs)**2*(1-abs(go)**2)), go

# ---------------------------------------------------------------- the chosen design (values in pF / nH / ohm)
DESIGN = {
 'VU': dict(C2=22, L2=30, C3=10,  L3=30, C4=47,  Ca=5.6, La=8.2, Cb=6.8, Lb=8.2, Cc=8.2, Lm=4.3),   # 174-230 + 470-862 MHz
 'U':  dict(C2=12, L2=13, C3=3.3, L3=13, C4=6.8, Ca=5.6, La=8.2, Cb=6.8, Lb=8.2, Cc=8.2, Lm=4.3),   # 470-862 MHz only
}
PAR = dict(Cant=0.8, Ctvs=0.5, Lst=390, Rst=100.0, Cst=1000, Rb=75.0, Lch=220)   # parasitic C at connector/GDT node [pF], TVS+pad [pF], stabiliser nH/ohm/pF, branch R, bias choke nH
S2P_NOM = "PGA-103+_5V_Plus25DegC.s2p"
S2P_ALL = lambda: [m for m in zipfile.ZipFile(ZIP).namelist() if any(v in m for v in ('_4.75V_', '_5V_', '_5.25V_'))]
def b_in(n, q, pad_db=0.0):       # antenna connector .. LNA input node 'lin' (protection, HPF, optional ATT1 pad)
    n.C('ant', 'gnd', q['Cant']*1e-12, esr=0.5)                 # F connector pad + GDT (<=0.5 pF) + JP1 pad
    n.C('ant', 'rfb', 1e-9, esr=0.3, esl=0.7e-9)                # C1 1 nF 1 kV 0805
    n.C('rfb', 'gnd', q['Ctvs']*1e-12, esr=0.5)                 # D1 0.4 pF + pad
    n.C('rfb', 'n1', q['C2']*1e-12); n.L('n1', 'gnd', q['L2']*1e-9); n.C('n1', 'n2', q['C3']*1e-12); n.L('n2', 'gnd', q['L3']*1e-9)
    if pad_db > 0:                                               # ATT1 pi pad (75 ohm) between the HPF and the LNA DC-block C4
        k = 10**(pad_db/20); rs = 75*(k*k-1)/(2*k); rp = 75*(k+1)/(k-1); n.R('n2', 'gnd', rp); n.R('n2', 'n3', rs); n.R('n3', 'gnd', rp)
    else: n.R('n2', 'n3', 1e-3)
    n.C('n3', 'lin', q['C4']*1e-12)
def b_stab(n, q):                 # low-frequency stabiliser at the LNA input pin
    n.L('lin', 's1', q['Lst']*1e-9, q=30, fq=100e6, cp=0.2e-12); n.R('s1', 's2', q['Rst']); n.C('s2', 'gnd', q['Cst']*1e-12)
def b_out(n, q):                  # LNA output pin 'lout' .. star node: bias choke, DC block, LPF + impedance step-down
    n.L('lout', 'vdd', q['Lch']*1e-9, q=30, fq=300e6, cp=0.16e-12); n.R('vdd', 'gnd', 0.3); n.C('lout', 'f0', 1e-9, esl=0.4e-9)
    n.C('f0', 'gnd', q['Ca']*1e-12); n.L('f0', 'f1', q['La']*1e-9); n.C('f1', 'gnd', q['Cb']*1e-12); n.L('f1', 'f2', q['Lb']*1e-9); n.C('f2', 'gnd', q['Cc']*1e-12); n.L('f2', 'node', q['Lm']*1e-9)
def b_star(n, q, term=()):        # 8 branches: series R at the node, DC block, tuner port t0..t7; term = {index: impedance} for non-port branches
    for i in range(8):
        n.R('node', 'b%d' % i, q['Rb']*q.get('rtol', np.ones(8))[i]); n.C('b%d' % i, 't%d' % i, 1e-9, esl=0.4e-9)
        if i in term: n.y('t%d' % i, 'gnd', 1.0/term[i])
def frontend(f, p, S_lna, pad_db=0.0, term=()):
    q = dict(PAR, **p); n = Net(f); b_in(n, q, pad_db); b_stab(n, q); n.sblock(('lin', 'lout'), S_lna); b_out(n, q); b_star(n, q, term); return n
def S9(f, p, S_lna, **kw):        # 9-port S: antenna + 8 tuner ports, all 75 ohm
    return frontend(f, p, S_lna, **kw).sparams(['ant'] + ['t%d' % i for i in range(8)], [75.0]*9)
FK = np.array([88, 98, 108, 174, 200, 230, 470, 560, 650, 740, 862, 950, 1410, 1800, 2400])*1e6
def row(name, v, fmt='%7.1f'): print('  %-26s' % name + ''.join(fmt % x for x in v))

def sec_response():
    print("\n=== 1. chosen design: small-signal response (PGA-103+ 5 V 25 C S-parameters, all 8 tuner ports terminated 75 ohm)")
    S_l, _ = read_s2p(S2P_NOM, FK)
    for var, p in DESIGN.items():
        S = S9(FK, p, S_l); q = dict(PAR, **p)
        print(" variant %s  %s" % (var, p)); row('f [MHz]', FK/1e6, '%7.0f'); row('gain ant->tuner [dB]', db(S[:, 1, 0]))
        row('RL antenna port [dB]', -db(S[:, 0, 0])); row('RL tuner port [dB]', -db(S[:, 1, 1])); row('isol tuner-tuner [dB]', -db(S[:, 2, 1])); row('isol tuner->antenna [dB]', -db(S[:, 0, 1]))
        n = Net(FK); b_out(n, q); b_star(n, q, {i: 75.0 for i in range(8)}); g = n.sparams(['lout'], [50.0])[:, 0, 0]; zl = 50*(1+g)/(1-g)
        row('LNA load Re(Z) [ohm]', zl.real); row('LNA load Im(Z) [ohm]', zl.imag); row('LNA load VSWR (50 ohm)', (1+abs(g))/(1-abs(g)), '%7.2f')

def sec_stability():
    print("\n=== 2. stability at the LNA input plane: min(mu, mu') of the 2-port [LNA pin 1 -> one tuner port] (output network + star included),")
    print("     minimum over 9 S2P files (4.75/5/5.25 V x -45/+25/+85 C) x other 7 tuner ports {75 ohm, short, open}; mu > 1 = stable for ANY passive source")
    _, fall = read_s2p(S2P_NOM, FK); f = fall[fall <= 6e9]; SS = [read_s2p(m, f)[0] for m in S2P_ALL()]
    fs = [10e6, 20e6, 30e6, 50e6, 70e6, 100e6, 150e6, 300e6, 500e6, 900e6, 1.5e9, 3e9, 6e9]; ix = [int(np.argmin(abs(f-x))) for x in fs]
    row('f [MHz]', f[ix]/1e6, '%7.0f')
    for tag, stab in (('no stabiliser', False), ('390nH+100R+1nF (chosen)', True)):
        m = np.full(len(f), 99.0); q = dict(PAR, **DESIGN['VU'])
        for S_l in SS:
            for tz in (75.0, 1e-3, 1e9):
                n = Net(f)
                if stab: b_stab(n, q)
                n.sblock(('lin', 'lout'), S_l); b_out(n, q); b_star(n, q, {i: tz for i in range(1, 8)})
                m1, m2 = mu(n.sparams(['lin', 't0'], [50.0, 75.0])); m = np.minimum(m, np.minimum(m1, m2))
        row(tag, m[ix], '%7.2f'); print("    -> minimum %.3f at %.0f MHz (data range 10 MHz .. 6 GHz)" % (m.min(), f[m.argmin()]/1e6))

def nf_chain(var, f, pad_db=0.0, nf_tuner=3.5):
    """Friis with available gains. A = antenna..LNA pin 1 (passive), B = LNA, C = LNA pin 3..tuner port (passive, other 7 ports in 75 ohm)."""
    q = dict(PAR, **DESIGN[var]); S_l, _ = read_s2p(S2P_NOM, f)
    nf_lna = np.interp(f, [50e6, 400e6, 1e9, 2e9], [0.5, 0.5, 0.6, 0.9]) + 0.15      # datasheet typ. (50 ohm) + 0.15 dB allowance for the non-50-ohm source: UNVERIFIED
    nA = Net(f); b_in(nA, q, pad_db); b_stab(nA, q); SA = nA.sparams(['ant', 'lin'], [50, 50])
    nC = Net(f); b_out(nC, q); b_star(nC, q, {i: 75.0 for i in range(1, 8)}); SC = nC.sparams(['lout', 't0'], [50, 50])
    GA, g1 = gav(SA, np.full(len(f), 0.2, complex)); GB, g2 = gav(S_l, g1); GC, g3 = gav(SC, g2)     # 75 ohm antenna seen from a 50 ohm reference: gamma = 0.2
    F = 1/GA + (lin(nf_lna)-1)/GA + (1/GC-1)/(GA*GB) + (lin(nf_tuner)-1)/(GA*GB*GC)
    return db10(F), -db10(GA), db10(GB), -db10(GC)

def sec_nf():
    print("\n=== 3. chosen design: system noise figure at a tuner port (tuner NF 3.5 dB [R820T datasheet], LNA NF = datasheet typ + 0.15 dB)")
    f = np.array([174, 200, 230, 470, 560, 650, 740, 862])*1e6
    for var in DESIGN:
        fx = f if var == 'VU' else f[3:]; F, LA, GB, LC = nf_chain(var, fx)
        print(" variant", var); row('f [MHz]', fx/1e6, '%7.0f'); row('input loss (available)', LA, '%7.2f'); row('LNA available gain', GB); row('post-LNA loss (available)', LC); row('SYSTEM NF [dB]', F, '%7.2f')
        for pad in (6, 10): row('SYSTEM NF with %d dB ATT1' % pad, nf_chain(var, fx, pad_db=pad)[0], '%7.2f')

# ---------------------------------------------------------------- splitter architectures, all in a 75 ohm system
def split_models(f):
    out = {}
    n = Net(f)                                                  # (a1) matched 9-port resistive star, 59.0 ohm (E96; ideal 58.33)
    for i in range(9): n.R('c', 'p%d' % i, 59.0)
    out['a1 matched R star'] = n.sparams(['p%d' % i for i in range(9)], [75]*9)
    n = Net(f)                                                  # (a3) source-terminated fan-out from a matched 18.75 ohm source
    for i in range(8): n.R('node', 't%d' % i, 75.0)
    out['a3 fan-out 8x75R'] = n.sparams(['node'] + ['t%d' % i for i in range(8)], [18.75] + [75]*8)
    def tree(build2):                                           # 3-level binary tree of 2-way splitters
        n = Net(f); names = ['in']
        for lvl in range(3):
            nxt = []
            for k, a in enumerate(names):
                o1, o2 = '%s_%da' % (a, lvl), '%s_%db' % (a, lvl); build2(n, a, o1, o2); nxt += [o1, o2]
            names = nxt
        return n.sparams(['in'] + names, [75]*9)
    f0 = 650e6; zc = 75*np.sqrt(2)
    def wil_lumped(n, a, o1, o2, Lv=24e-9, Cv=2.2e-12, tol=None):      # pi-section equivalent of 106 ohm quarter-wave at 700 MHz
        t = tol if tol is not None else np.ones(7)
        n.C(a, 'gnd', 2*Cv*t[0]); n.L(a, o1, Lv*t[1]); n.L(a, o2, Lv*t[2]); n.C(o1, 'gnd', Cv*t[3]); n.C(o2, 'gnd', Cv*t[4]); n.R(o1, o2, 150.0*t[5])
    out['b1 lumped Wilkinson'] = tree(wil_lumped)
    def wil_line(n, a, o1, o2):
        l = 299792458.0/f0/4/np.sqrt(3.0); n.tline(a, o1, zc, l, 3.0, 6.0); n.tline(a, o2, zc, l, 3.0, 6.0); n.R(o1, o2, 150.0)
    out['b2 microstrip Wilkinson'] = tree(wil_line)
    def ferrite(n, a, o1, o2):                                  # TCP-2-10+ datasheet typical data (50 ohm), assumed to hold in 75 ohm with 150 ohm Rext
        tl = np.interp(f, [5e6, 200e6, 400e6, 600e6, 800e6, 900e6, 1e9], [3.17, 3.26, 3.34, 3.43, 3.54, 3.59, 3.67])
        iso = np.interp(f, [5e6, 200e6, 400e6, 600e6, 800e6, 900e6, 1e9], [32.4, 27.5, 23.8, 21.8, 20.9, 21.1, 21.7])
        S = np.zeros((len(f), 3, 3), complex); t = 10**(-tl/20); S[:, 0, 1] = S[:, 1, 0] = S[:, 0, 2] = S[:, 2, 0] = t
        S[:, 1, 2] = S[:, 2, 1] = 10**(-iso/20); S[:, 0, 0] = 0.07; S[:, 1, 1] = S[:, 2, 2] = 0.06
        n.sblock((a, o1, o2), S, z0=75.0)
    out['c  ferrite hybrid tree'] = tree(ferrite)
    return out, wil_lumped, tree

def sec_arch():
    print("\n=== 4. 8-way split architectures: network results (75 ohm system; port 0 = common)")
    f = np.array([174, 200, 230, 470, 560, 650, 740, 862])*1e6; mods, wil, tree = split_models(f)
    res = {}
    for name, S in mods.items():
        il = -db(S[:, 1:, 0]); iso = np.array([[-db(S[:, i, j]) for j in range(1, 9) if j != i] for i in range(1, 9)])
        rl_in = -db(S[:, 0, 0]); rl_out = np.min([-db(S[:, i, i]) for i in range(1, 9)], axis=0)
        print(" " + name); row('f [MHz]', f/1e6, '%7.0f'); row('loss max over ports', il.max(axis=1), '%7.2f'); row('isolation min', iso.min(axis=(0, 1))); row('isolation max', iso.max(axis=(0, 1)))
        row('RL common port', np.minimum(rl_in, 60)); row('RL output ports (min)', np.minimum(rl_out, 60))
        res[name] = dict(loss=il.max(axis=1), iso=iso.min(axis=(0, 1)))
    # tolerance Monte Carlo: lumped Wilkinson tree (L +-5 %, C +-0.1 pF, R 1 %) vs resistive fan-out (R 1 %)
    N = 300; lw = np.zeros((N, len(f))); iw = np.zeros((N, len(f))); la = np.zeros((N, len(f)))
    for t in range(N):
        def w2(n, a, o1, o2):
            tol = np.concatenate([[1 + rng.uniform(-0.1, 0.1)/4.4], 1 + rng.uniform(-0.05, 0.05, 2), 1 + rng.uniform(-0.1, 0.1, 2)/2.2, [1 + rng.uniform(-0.01, 0.01)], [1.0]])
            wil(n, a, o1, o2, tol=tol)
        S = tree(w2); lw[t] = (-db(S[:, 1:, 0])).max(axis=1); iw[t] = np.min([[-db(S[:, i, j]) for j in range(1, 9) if j != i] for i in range(1, 9)], axis=(0, 1))
        n = Net(f)
        for i in range(8): n.R('node', 't%d' % i, 75.0*(1 + rng.uniform(-0.01, 0.01)))
        la[t] = (-db(n.sparams(['node'] + ['t%d' % i for i in range(8)], [18.75] + [75]*8)[:, 1:, 0])).max(axis=1)
    print(" Monte Carlo (300 runs): worst-port loss / worst isolation, [min .. max]")
    row('b1 loss worst-case', lw.max(axis=0), '%7.2f'); row('b1 isolation worst-case', iw.min(axis=0)); row('a3 loss worst-case', la.max(axis=0), '%7.2f')
    return res

def sec_cascade(res):
    print("\n=== 5. cascade comparison at 650 / 862 MHz. LNA = PGA-103+ (gain from S2P, NF/OIP3 from datasheet), tuner NF 3.5 dB.")
    print("     IIP3fe = input IP3 of everything ahead of the tuner; 'min level' = antenna level for 64-QAM 3/4 = -105.2 dBm + NFsys + 20.2 dB")
    print("     (20.2 dB = R820T datasheet sensitivity -81.5 dBm referred to its 3.5 dB NF); IIP3sys assumes tuner IIP3 = -10 dBm at max gain (ASSUMPTION)")
    lna = {650e6: dict(g=19.3, nf=0.55, oip3=40.2), 862e6: dict(g=17.4, nf=0.6, oip3=41.2)}
    buf = dict(g=19.6, nf=0.7, oip3=28.2)                     # PSA4-5043+ at 3 V / 33 mA (datasheet: G 21.2/17.5 dB, OIP3 28.0/28.7 dBm at 0.5/1 GHz)
    def casc(stages):                                          # stages: (gain dB, NF dB, OIP3 dBm or None)
        G = 0.0; F = 1.0; inv = 0.0
        for g, nf, oip3 in stages:
            F += (lin(nf)-1)/lin(G)
            if oip3 is not None: inv += lin(G)/lin(oip3-g)
            G += g
        return G, db10(F), (-db10(inv) if inv > 0 else float('inf'))
    P = lambda l: (-l, l, None)                               # passive stage
    IN, POST = 0.45, 1.0                                      # dissipative input loss; LPF+match loss/mismatch after the LNA (section 3: ~13.0 dB - 12.04 dB)
    archs = [
      ('a1 LNA + matched R star',          lambda L, a: [P(IN), (a['g'], a['nf'], a['oip3']), P(POST), P(L['a1'])]),
      ('a3 LNA + 8x75R fan-out  [CHOSEN]', lambda L, a: [P(IN), (a['g'], a['nf'], a['oip3']), P(POST), P(L['a3'])]),
      ('b1 LNA + lumped Wilkinson tree',   lambda L, a: [P(IN), (a['g'], a['nf'], a['oip3']), P(POST), P(L['b1'])]),
      ('b2 LNA + microstrip Wilkinson',    lambda L, a: [P(IN), (a['g'], a['nf'], a['oip3']), P(POST), P(L['b2'])]),
      ('c  LNA + ferrite hybrid tree',     lambda L, a: [P(IN), (a['g'], a['nf'], a['oip3']), P(POST), P(L['c '])]),
      ('d1 LNA + 4-way R + 4 pair buffers', lambda L, a: [P(IN), (a['g'], a['nf'], a['oip3']), P(POST), P(9.0), P(6.0), (buf['g'], buf['nf'], buf['oip3']), P(6.0), P(6.0)]),
      ('d2 LNA + 8-way R + 8 buffers',     lambda L, a: [P(IN), (a['g'], a['nf'], a['oip3']), P(POST), P(L['a3']), (buf['g'], buf['nf'], buf['oip3']), P(10.0)]),
      ('e  2 x LNA, 12 dB interstage pad', lambda L, a: [P(IN), (a['g'], a['nf'], a['oip3']), P(12.0), (a['g'], a['nf'], a['oip3']), P(POST), P(L['a3'])]),
      ('p  no LNA, ferrite tree only',     lambda L, a: [P(IN), P(L['c '])]),
    ]
    print("  %-34s| %s" % ('architecture', ' | '.join('%d MHz: Gnet  NFsys  IIP3fe IIP3sys  min dBuV' % fx for fx in (650, 862)))); table = {}
    for name, fn in archs:
        cells = []
        for fx, k in ((650e6, 5), (862e6, 7)):
            L = {nm[:2]: r['loss'][k] for nm, r in res.items()}; st = fn(L, lna[fx]); G, NF0, IIP3 = casc(st); _, NF, IIP3s = casc(st + [(0.0, 3.5, -10.0)])
            cells.append('       %5.1f  %5.2f  %6.1f  %6.1f   %5.1f ' % (G, NF, IIP3, IIP3s, -105.2+NF+20.2+DBUV)); table[(name[:2], fx)] = (G, NF, IIP3)
        print("  %-34s| %s" % (name, ' | '.join(cells)))
    return table

def sec_levels(table, res):
    print("\n=== 6. levels for 35..85 dBuV per multiplex at the antenna connector, 8 equal multiplexes, 650 MHz, noise bandwidth 7.61 MHz")
    print("  NPR = 2*(OIP3 - Ptot at LNA output) - 1.76 dB : in-band IM3 'noise' of a noise-loaded 3rd-order nonlinearity (derivation in the text); C/N = Pin + 105.2 - NFsys")
    oip3, p1 = 40.2, 21.9
    for key, post in (('a1', 1.0), ('a3', 1.0), ('c ', 1.0)):
        G, NF, _ = table[(key, 650e6)]; split = res[[k for k in res if k[:2] == key][0]]['loss'][5] + post
        print(" %s: net gain %.1f dB, NFsys %.2f dB, loss LNA-out -> tuner %.1f dB" % ({'a1': 'a1 matched R star', 'a3': 'a3 8x75R fan-out [CHOSEN]', 'c ': 'c ferrite tree'}[key], G, NF, split))
        print("   ant dBuV | tuner dBuV/mux  tuner dBm total | LNA out dBm total  below P1dB | NPR dB | thermal C/N dB | limiting")
        for lv in range(35, 90, 5):
            pin = lv - DBUV; pt = pin + G; ptot = pt + db10(8); pl = ptot + split; npr = 2*(oip3-pl) - 1.76; cn = pin + 105.2 - NF
            print("     %3d    |     %5.1f           %6.1f      |     %6.1f           %5.1f    | %6.1f |     %5.1f      | %s" % (lv, pt+DBUV, ptot, pl, p1-pl, npr, cn, 'thermal' if cn < npr else 'LNA IM3'))
    print("  with ATT1 = 10 dB fitted every level above shifts down 10 dB and NFsys rises to ~13 dB (section 3): still C/N = %.1f dB at 60 dBuV" % (60-DBUV+105.2-13.3))

def sec_isolation():
    print("\n=== 7. chosen design (VU): influence of one tuner on the others, full 9-port network incl. LNA")
    f = np.array([200, 470, 650, 862])*1e6; p = DESIGN['VU']; S_l, _ = read_s2p(S2P_NOM, f); S0 = S9(f, p, S_l); row('f [MHz]', f/1e6, '%7.0f')
    def gain_with(zmap):                                       # gain ant -> tuner 0 when other tuner ports present impedance z instead of 75 ohm
        q = dict(PAR, **p); n = Net(f); b_in(n, q); b_stab(n, q); n.sblock(('lin', 'lout'), S_l); b_out(n, q); b_star(n, q)
        for i, z in zmap.items(): n.y('t%d' % i, 'gnd', 1.0/z - 1.0/75.0)
        return db(n.sparams(['ant'] + ['t%d' % i for i in range(8)], [75.0]*9)[:, 1, 0])
    for rl, who in ((10.0, (1,)), (6.0, (1,)), (0.0, (1,)), (10.0, range(1, 8)), (6.0, range(1, 8))):
        g = min(10**(-rl/20), 0.999); dev = np.zeros(len(f))
        for ph in np.linspace(0, 2*np.pi, 16, endpoint=False):
            z = 75*(1+g*np.exp(1j*ph))/(1-g*np.exp(1j*ph)); dev = np.maximum(dev, abs(gain_with({i: z for i in who}) - db(S0[:, 1, 0])))
        row('%d other tuner(s) RL %2.0f dB' % (len(who), rl), dev, '%7.2f')
    iso = -db(S0[:, 2, 1]); rev = -db(S0[:, 0, 1]); row('tuner-tuner isolation', iso); row('tuner->antenna isolation', rev)
    print("  closed-form check, matched source: |S(tuner i -> tuner j)| = 2*(Zn/(150+Zn))*(75/150), Zn = 18.75 || 150/7 = 10.0 ohm -> %.1f dB" % (-db(2*(10/160.0)*0.5)))
    for lo in (-70.0, -50.0):
        print("  if LO leakage at a tuner RF pin = %.0f dBm (ASSUMPTION, not in the R820T datasheet): %.0f dBm = %.0f dBuV at a neighbour tuner, %.0f dBm = %.0f dBuV at the antenna connector"
              % (lo, lo-iso.min(), lo-iso.min()+DBUV, lo-rev.min(), lo-rev.min()+DBUV))
    rls = (-db(S0[:, 1, 1])).min(); print("  75 ohm line to a tuner with RL 10 dB, source end RL %.1f dB: gain ripple along frequency = +-%.2f dB" % (rls, db(1+10**(-rls/20)*10**(-10/20.0))))

def sec_tolerance():
    print("\n=== 8. chosen design Monte Carlo, 400 runs: L +-2 %, C +-5 % (min +-0.25 pF), R +-1 %, node parasitics +-0.3 pF, random LNA file out of 9 (4.75..5.25 V, -45..+85 C)")
    for var, p in DESIGN.items():
        f = np.array([174, 200, 230, 470, 560, 650, 740, 862, 1800])*1e6 if var == 'VU' else np.array([108, 230, 470, 560, 650, 740, 862, 1800])*1e6
        SS = [read_s2p(m, f)[0] for m in S2P_ALL()]; G = []; RLa = []; RLt = []; ISO = []
        for t in range(400):
            q = {k: (v + rng.uniform(-1, 1)*max(0.25, 0.05*v) if k[0] == 'C' else v*(1 + rng.uniform(-0.02, 0.02))) for k, v in p.items()}
            q.update(Cant=0.8 + rng.uniform(-0.3, 0.3), Ctvs=0.5 + rng.uniform(-0.2, 0.3), rtol=1 + rng.uniform(-0.01, 0.01, 8))
            S = S9(f, q, SS[rng.integers(len(SS))]); G.append(db(S[:, 1:, 0]).min(axis=1)); RLa.append(-db(S[:, 0, 0])); RLt.append(-db(S[:, 1, 1])); ISO.append(-db(S[:, 2, 1]))
        G, RLa, RLt, ISO = map(np.array, (G, RLa, RLt, ISO)); print(" variant", var); row('f [MHz]', f/1e6, '%7.0f')
        row('gain min', G.min(axis=0)); row('gain median', np.median(G, axis=0)); row('gain max', G.max(axis=0)); row('RL antenna min', RLa.min(axis=0)); row('RL tuner port min', RLt.min(axis=0)); row('tuner-tuner isolation min', ISO.min(axis=0))

def sec_misc():
    print("\n=== 9. protection / bias / thermal / filters: closed-form numbers")
    for cs in (1e-9, 470e-12, 22e-12): print("  IEC 61000-4-2 8 kV (150 pF source) charge-shared onto series C1 = %4.0f pF -> V(C1) = %.0f V" % (cs*1e12, 8000*150e-12/(150e-12+cs)))
    print("  surge 1 kV/us through C1 = 1 nF before GDT fires: I = C dV/dt = %.1f A into D1 (rated 2.5 A 8/20 us), duration < 1 us" % (1e-9*1e9))
    for fx in (174e6, 470e6, 862e6):
        xl = 2*np.pi*fx*220e-9; print("  bias-T choke 220 nH at %3.0f MHz: X = %4.0f ohm -> shunt mismatch RL = %.1f dB (75 ohm line), added loss %.3f dB" % (fx/1e6, xl, -db(75/np.hypot(75, 2*xl)), -db10(1-(75/np.hypot(75, 2*xl))**2)))
    print("  LNA: 5.0 V x 97 mA = %.0f mW (120 mA max: %.0f mW); theta_j-gnd 36 C/W -> Tj rise %.0f C (%.0f C max) above the ground lead" % (485, 600, 0.485*36, 0.6*36))
    print("  choke DCR 0.7 ohm x 97 mA = %.0f mV drop -> Vd = %.2f V (datasheet range 4.8..5.2 V)" % (68, 5.0-0.068))
    def ms(w, h=0.2104, er=4.4):                               # Hammerstad microstrip, zero-thickness; JLC04161H-7628 outer prepreg h = 0.2104 mm, er 4.4 = ASSUMPTION (DFM engineer owns the real numbers)
        u = w/h; ee = (er+1)/2 + (er-1)/2*((1+12/u)**-0.5 + (0.04*(1-u)**2 if u < 1 else 0)); return (60/np.sqrt(ee)*np.log(8/u + u/4) if u < 1 else 120*np.pi/np.sqrt(ee)/(u+1.393+0.667*np.log(u+1.444))), ee
    for w in (0.09, 0.127, 0.16, 0.2, 0.35): print("  microstrip on 0.21 mm prepreg, w = %.3f mm: Z0 = %5.1f ohm, eeff = %.2f" % ((w,) + ms(w)))
    print("  quarter wave at 650 MHz with eeff 2.9: %.1f mm; x14 lines for a 3-level microstrip Wilkinson tree = %.2f m of 106 ohm line" % (299792.458/650/4/np.sqrt(2.9), 14*299792.458/650/4/np.sqrt(2.9)/1000))
    pout = 10.0; print("  star resistors: LNA delivering +%.0f dBm total -> each 75R dissipates %.2f mW (0402 rated 62.5 mW)" % (pout, 10**(pout/10)/8/2))
    print("  pi pads for ATT1 (75 ohm): " + "; ".join("%d dB: shunt %.1f / series %.1f / shunt %.1f ohm" % (a, 75*(10**(a/20)+1)/(10**(a/20)-1), 75*(10**(a/10)-1)/(2*10**(a/20)), 75*(10**(a/20)+1)/(10**(a/20)-1)) for a in (3, 6, 10, 15)))
    # can an LC low-pass protect 470-694 MHz TV against 703+ MHz mobile uplinks? 7th-order 0.1 dB Chebyshev, fc = 700 MHz, 50 ohm, inductor Q 55 at 700 MHz
    g = [1.1812, 1.4228, 2.0967, 1.5734, 2.0967, 1.4228, 1.1812]; fc = 700e6; f = np.array([470, 600, 650, 694, 703, 733, 758, 788, 791, 821, 832, 862, 925])*1e6
    n = Net(f); node = 'p1'
    for i, gi in enumerate(g):
        if i % 2 == 0: n.C(node, 'gnd', gi/(2*np.pi*fc*50))
        else: nxt = 'x%d' % i; n.L(node, nxt, gi*50/(2*np.pi*fc), q=55, fq=700e6); node = nxt
    S = n.sparams(['p1', node], [50, 50]); print("  7th-order 0.1 dB Chebyshev LC low-pass, fc = 700 MHz, Q_L = 55:"); row('f [MHz]', f/1e6, '%7.0f'); row('attenuation [dB]', -db(S[:, 1, 0]))
    # blocker handling of the LNA itself
    for nm, pb in (('LTE/5G base station 100 dBuV', 100-DBUV), ('handset nearby 110 dBuV', 110-DBUV)):
        g_l = 17.4; oip3 = 41.2; p1 = 22.3; print("  %s = %.1f dBm at antenna: LNA output %.1f dBm, %.1f dB below P1dB; IM3 of two such carriers = %.0f dBm at input = %.0f dBuV" % (nm, pb, pb+g_l, p1-(pb+g_l), 3*pb-2*(oip3-g_l), 3*pb-2*(oip3-g_l)+DBUV))
    v = 5.0 - 0.1*0.7 - 0.35 - 0.1*0.7; print("  bias-T at 100 mA: 5.0 V - MIC2091 Ron 0.7 ohm - Schottky ~0.35 V - choke 0.7 ohm = %.2f V at the F connector (at 30 mA: %.2f V)" % (v, 5.0-0.03*0.7-0.30-0.03*0.7))
    pm = 85 - DBUV - 0.3 + 19.3; oip2 = 50.0; print("  2nd order (VU variant, f2-f1 of two UHF muxes lands in band III): two muxes at 85 dBuV -> %.1f dBm each at LNA output; with OIP2 = +%.0f dBm (ASSUMPTION, not in datasheet) IM2 = %.0f dBc" % (pm, oip2, pm-oip2))

if __name__ == "__main__":
    sec_response(); sec_stability(); sec_nf(); res = sec_arch(); table = sec_cascade(res); sec_levels(table, res); sec_isolation(); sec_tolerance(); sec_misc()
```

## Appendix B — script output (run 2026-12-01)

```text
=== 1. chosen design: small-signal response (PGA-103+ 5 V 25 C S-parameters, all 8 tuner ports terminated 75 ohm)
 variant VU  {'C2': 22, 'L2': 30, 'C3': 10, 'L3': 30, 'C4': 47, 'Ca': 5.6, 'La': 8.2, 'Cb': 6.8, 'Lb': 8.2, 'Cc': 8.2, 'Lm': 4.3}
  f [MHz]                        88     98    108    174    200    230    470    560    650    740    862    950   1410   1800   2400
  gain ant->tuner [dB]        -18.8  -14.8  -11.1   10.1   11.7   11.0    8.4    7.0    6.0    5.1    3.8    2.6  -16.6  -39.6  -61.6
  RL antenna port [dB]          0.2    0.3    0.4    7.4   13.9    7.3   14.1   14.3   15.5   12.5   10.1   11.1   10.9    4.1    2.3
  RL tuner port [dB]           19.2   19.1   19.1   22.6   22.7   22.0   21.6   21.2   21.8   23.1   25.0   24.6   19.8   18.1   17.4
  isol tuner-tuner [dB]        19.3   19.2   19.2   22.8   22.8   22.2   21.9   21.4   21.9   23.1   25.4   25.5   21.4   19.3   18.7
  isol tuner->antenna [dB]     74.9   70.7   66.7   44.0   42.0   41.9   38.9   38.2   37.5   36.6   35.8   35.6   48.9   68.2   85.8
  LNA load Re(Z) [ohm]         19.1   19.6   20.1   25.6   28.9   33.6   44.7   32.3   28.2   30.5   36.1   29.7    1.7    0.5    0.4
  LNA load Im(Z) [ohm]          8.3    9.0    9.8   14.9   16.5   17.8  -20.7  -20.1  -14.8  -11.2  -17.9  -24.1  -29.9  -15.1   -7.2
  LNA load VSWR (50 ohm)       2.70   2.65   2.60   2.18   2.00   1.79   1.57   1.93   1.99   1.76   1.69   2.22  39.26 113.45 145.22
 variant U  {'C2': 12, 'L2': 13, 'C3': 3.3, 'L3': 13, 'C4': 6.8, 'Ca': 5.6, 'La': 8.2, 'Cb': 6.8, 'Lb': 8.2, 'Cc': 8.2, 'Lm': 4.3}
  f [MHz]                        88     98    108    174    200    230    470    560    650    740    862    950   1410   1800   2400
  gain ant->tuner [dB]        -55.3  -51.4  -47.9  -31.4  -26.4  -21.2    7.5    6.7    5.6    5.0    4.1    2.8  -16.3  -39.1  -61.9
  RL antenna port [dB]          0.0    0.1    0.1    0.2    0.2    0.2   11.4   15.6   12.2   14.6   28.4   17.7   22.2    5.3    2.1
  RL tuner port [dB]           23.3   22.2   21.5   19.6   19.6   19.7   21.7   21.9   21.3   22.0   26.2   24.9   19.8   18.1   17.4
  isol tuner-tuner [dB]        23.1   22.1   21.3   19.7   19.7   19.8   21.9   22.1   21.5   21.9   26.3   26.2   21.4   19.3   18.7
  isol tuner->antenna [dB]    111.3  107.2  103.5   85.6   80.1   74.1   39.7   38.5   37.9   36.7   35.5   35.4   48.6   67.7   86.2
  LNA load Re(Z) [ohm]         19.1   19.6   20.1   25.6   28.9   33.6   44.7   32.3   28.2   30.5   36.1   29.7    1.7    0.5    0.4
  LNA load Im(Z) [ohm]          8.3    9.0    9.8   14.9   16.5   17.8  -20.7  -20.1  -14.8  -11.2  -17.9  -24.1  -29.9  -15.1   -7.2
  LNA load VSWR (50 ohm)       2.70   2.65   2.60   2.18   2.00   1.79   1.57   1.93   1.99   1.76   1.69   2.22  39.26 113.45 145.22

=== 2. stability at the LNA input plane: min(mu, mu') of the 2-port [LNA pin 1 -> one tuner port] (output network + star included),
     minimum over 9 S2P files (4.75/5/5.25 V x -45/+25/+85 C) x other 7 tuner ports {75 ohm, short, open}; mu > 1 = stable for ANY passive source
  f [MHz]                        10     20     30     50     70    100    150    300    500    900   1500   3000   6000
  no stabiliser               -5.24  -2.41  -0.23   1.03   1.23   1.25   1.32   1.59   1.34   2.74   2.71   1.66   1.06
    -> minimum -5.241 at 10 MHz (data range 10 MHz .. 6 GHz)
  390nH+100R+1nF (chosen)      2.46   1.79   1.37   1.32   1.63   1.47   1.44   1.62   1.35   2.78   2.67   1.59   1.33
    -> minimum 1.261 at 4775 MHz (data range 10 MHz .. 6 GHz)

=== 3. chosen design: system noise figure at a tuner port (tuner NF 3.5 dB [R820T datasheet], LNA NF = datasheet typ + 0.15 dB)
 variant VU
  f [MHz]                       174    200    230    470    560    650    740    862
  input loss (available)       2.17   1.20   0.75   0.28   0.23   0.20   0.18   0.17
  LNA available gain           25.7   25.4   24.4   21.6   20.3   19.1   18.0   16.7
  post-LNA loss (available)    13.3   12.4   12.7   13.0   13.1   12.9   12.7   12.8
  SYSTEM NF [dB]               3.27   2.25   1.91   1.93   2.21   2.49   2.78   3.31
  SYSTEM NF with 6 dB ATT1    11.61   8.70   8.12   8.52   8.60   8.75   8.94   9.33
  SYSTEM NF with 10 dB ATT1   15.75  12.75  12.14  12.57  12.63  12.78  12.96  13.33
 variant U
  f [MHz]                       470    560    650    740    862
  input loss (available)       1.04   0.53   0.38   0.32   0.28
  LNA available gain           21.7   20.0   19.1   18.5   17.5
  post-LNA loss (available)    13.1   12.7   13.1   13.1   13.1
  SYSTEM NF [dB]               2.70   2.51   2.73   2.91   3.26
  SYSTEM NF with 6 dB ATT1    10.86   8.91   9.14   9.53   9.97
  SYSTEM NF with 10 dB ATT1   15.03  12.97  13.19  13.61  14.06

=== 4. 8-way split architectures: network results (75 ohm system; port 0 = common)
 a1 matched R star
  f [MHz]                       174    200    230    470    560    650    740    862
  loss max over ports         18.11  18.11  18.11  18.11  18.11  18.11  18.11  18.11
  isolation min                18.1   18.1   18.1   18.1   18.1   18.1   18.1   18.1
  isolation max                18.1   18.1   18.1   18.1   18.1   18.1   18.1   18.1
  RL common port               46.1   46.1   46.1   46.1   46.1   46.1   46.1   46.1
  RL output ports (min)        46.1   46.1   46.1   46.1   46.1   46.1   46.1   46.1
 a3 fan-out 8x75R
  f [MHz]                       174    200    230    470    560    650    740    862
  loss max over ports         12.04  12.04  12.04  12.04  12.04  12.04  12.04  12.04
  isolation min                24.1   24.1   24.1   24.1   24.1   24.1   24.1   24.1
  isolation max                24.1   24.1   24.1   24.1   24.1   24.1   24.1   24.1
  RL common port               60.0   60.0   60.0   60.0   60.0   60.0   60.0   60.0
  RL output ports (min)        24.1   24.1   24.1   24.1   24.1   24.1   24.1   24.1
 b1 lumped Wilkinson
  f [MHz]                       174    200    230    470    560    650    740    862
  loss max over ports         12.39  12.14  11.82   9.58   9.62   9.72   9.87  10.55
  isolation min                 5.6    5.7    5.9   12.2   16.4   25.2   26.4   13.6
  isolation max                19.9   20.6   21.2   25.0   28.7   37.3   39.1   28.9
  RL common port                3.1    3.4    3.9   22.0   21.5   22.9   22.4   17.8
  RL output ports (min)         9.7   11.4   13.6   26.2   27.4   31.9   31.8   17.3
 b2 microstrip Wilkinson
  f [MHz]                       174    200    230    470    560    650    740    862
  loss max over ports         12.64  12.29  11.87  10.33  10.32  10.30  10.32  10.35
  isolation min                 6.7    7.0    7.6   16.1   22.3   36.0   22.3   14.6
  isolation max                24.6   25.1   25.5   30.5   36.1   49.8   36.1   29.2
  RL common port                4.6    5.2    6.2   29.5   25.3   37.0   25.3   30.8
  RL output ports (min)        12.5   14.1   16.1   36.6   47.9   60.0   47.9   33.5
 c  ferrite hybrid tree
  f [MHz]                       174    200    230    470    560    650    740    862
  loss max over ports          9.57   9.60   9.63   9.88   9.99  10.12  10.26  10.45
  isolation min                21.8   21.5   21.2   19.1   18.5   18.2   17.9   17.9
  isolation max                40.9   40.3   39.8   36.3   35.5   35.1   34.9   35.0
  RL common port               13.9   13.9   14.0   14.1   14.2   14.3   14.4   14.5
  RL output ports (min)        19.8   19.8   19.8   19.9   19.9   20.0   20.0   20.1
 Monte Carlo (300 runs): worst-port loss / worst isolation, [min .. max]
  b1 loss worst-case          12.73  12.51  12.22  10.11  10.17  10.26  10.45  11.57
  b1 isolation worst-case       5.4    5.5    5.7   11.3   14.7   21.2   20.6   11.8
  a3 loss worst-case          12.09  12.09  12.09  12.09  12.09  12.09  12.09  12.09

=== 5. cascade comparison at 650 / 862 MHz. LNA = PGA-103+ (gain from S2P, NF/OIP3 from datasheet), tuner NF 3.5 dB.
     IIP3fe = input IP3 of everything ahead of the tuner; 'min level' = antenna level for 64-QAM 3/4 = -105.2 dBm + NFsys + 20.2 dB
     (20.2 dB = R820T datasheet sensitivity -81.5 dBm referred to its 3.5 dB NF); IIP3sys assumes tuner IIP3 = -10 dBm at max gain (ASSUMPTION)
  architecture                      | 650 MHz: Gnet  NFsys  IIP3fe IIP3sys  min dBuV | 862 MHz: Gnet  NFsys  IIP3fe IIP3sys  min dBuV
  a1 LNA + matched R star           |         -0.3   5.59    21.4    -9.7    29.3  |         -2.2   6.93    24.3    -7.8    30.7 
  a3 LNA + 8x75R fan-out  [CHOSEN]  |          5.8   2.63    21.4   -15.8    26.4  |          3.9   3.35    24.3   -13.9    27.1 
  b1 LNA + lumped Wilkinson tree    |          8.1   2.01    21.4   -18.1    25.8  |          5.4   2.78    24.3   -15.4    26.5 
  b2 LNA + microstrip Wilkinson     |          7.5   2.15    21.4   -17.5    25.9  |          5.6   2.72    24.3   -15.6    26.5 
  c  LNA + ferrite hybrid tree      |          7.7   2.10    21.4   -17.7    25.9  |          5.5   2.75    24.3   -15.5    26.5 
  d1 LNA + 4-way R + 4 pair buffers |         10.5   3.12     5.6   -20.5    26.9  |          8.6   3.98     7.6   -18.6    27.7 
  d2 LNA + 8-way R + 8 buffers      |         15.4   2.08     2.7   -25.4    25.8  |         13.5   2.62     4.6   -23.5    26.4 
  e  2 x LNA, 12 dB interstage pad  |         13.1   2.01    13.3   -23.1    25.8  |          9.3   2.74    17.7   -19.3    26.5 
  p  no LNA, ferrite tree only      |        -10.6  14.07     inf     0.6    37.8  |        -10.9  14.40     inf     0.9    38.1 

=== 6. levels for 35..85 dBuV per multiplex at the antenna connector, 8 equal multiplexes, 650 MHz, noise bandwidth 7.61 MHz
  NPR = 2*(OIP3 - Ptot at LNA output) - 1.76 dB : in-band IM3 'noise' of a noise-loaded 3rd-order nonlinearity (derivation in the text); C/N = Pin + 105.2 - NFsys
 a1 matched R star: net gain -0.3 dB, NFsys 5.59 dB, loss LNA-out -> tuner 19.1 dB
   ant dBuV | tuner dBuV/mux  tuner dBm total | LNA out dBm total  below P1dB | NPR dB | thermal C/N dB | limiting
      35    |      34.7            -65.0      |      -45.9            67.8    |  170.4 |      25.9      | thermal
      40    |      39.7            -60.0      |      -40.9            62.8    |  160.4 |      30.9      | thermal
      45    |      44.7            -55.0      |      -35.9            57.8    |  150.4 |      35.9      | thermal
      50    |      49.7            -50.0      |      -30.9            52.8    |  140.4 |      40.9      | thermal
      55    |      54.7            -45.0      |      -25.9            47.8    |  130.4 |      45.9      | thermal
      60    |      59.7            -40.0      |      -20.9            42.8    |  120.4 |      50.9      | thermal
      65    |      64.7            -35.0      |      -15.9            37.8    |  110.4 |      55.9      | thermal
      70    |      69.7            -30.0      |      -10.9            32.8    |  100.4 |      60.9      | thermal
      75    |      74.7            -25.0      |       -5.9            27.8    |   90.4 |      65.9      | thermal
      80    |      79.7            -20.0      |       -0.9            22.8    |   80.4 |      70.9      | thermal
      85    |      84.7            -15.0      |        4.1            17.8    |   70.4 |      75.9      | LNA IM3
 a3 8x75R fan-out [CHOSEN]: net gain 5.8 dB, NFsys 2.63 dB, loss LNA-out -> tuner 13.0 dB
   ant dBuV | tuner dBuV/mux  tuner dBm total | LNA out dBm total  below P1dB | NPR dB | thermal C/N dB | limiting
      35    |      40.8            -58.9      |      -45.9            67.8    |  170.4 |      28.8      | thermal
      40    |      45.8            -53.9      |      -40.9            62.8    |  160.4 |      33.8      | thermal
      45    |      50.8            -48.9      |      -35.9            57.8    |  150.4 |      38.8      | thermal
      50    |      55.8            -43.9      |      -30.9            52.8    |  140.4 |      43.8      | thermal
      55    |      60.8            -38.9      |      -25.9            47.8    |  130.4 |      48.8      | thermal
      60    |      65.8            -33.9      |      -20.9            42.8    |  120.4 |      53.8      | thermal
      65    |      70.8            -28.9      |      -15.9            37.8    |  110.4 |      58.8      | thermal
      70    |      75.8            -23.9      |      -10.9            32.8    |  100.4 |      63.8      | thermal
      75    |      80.8            -18.9      |       -5.9            27.8    |   90.4 |      68.8      | thermal
      80    |      85.8            -13.9      |       -0.9            22.8    |   80.4 |      73.8      | thermal
      85    |      90.8             -8.9      |        4.1            17.8    |   70.4 |      78.8      | LNA IM3
 c ferrite tree: net gain 7.7 dB, NFsys 2.10 dB, loss LNA-out -> tuner 11.1 dB
   ant dBuV | tuner dBuV/mux  tuner dBm total | LNA out dBm total  below P1dB | NPR dB | thermal C/N dB | limiting
      35    |      42.7            -57.0      |      -45.9            67.8    |  170.4 |      29.3      | thermal
      40    |      47.7            -52.0      |      -40.9            62.8    |  160.4 |      34.3      | thermal
      45    |      52.7            -47.0      |      -35.9            57.8    |  150.4 |      39.3      | thermal
      50    |      57.7            -42.0      |      -30.9            52.8    |  140.4 |      44.3      | thermal
      55    |      62.7            -37.0      |      -25.9            47.8    |  130.4 |      49.3      | thermal
      60    |      67.7            -32.0      |      -20.9            42.8    |  120.4 |      54.3      | thermal
      65    |      72.7            -27.0      |      -15.9            37.8    |  110.4 |      59.3      | thermal
      70    |      77.7            -22.0      |      -10.9            32.8    |  100.4 |      64.3      | thermal
      75    |      82.7            -17.0      |       -5.9            27.8    |   90.4 |      69.3      | thermal
      80    |      87.7            -12.0      |       -0.9            22.8    |   80.4 |      74.3      | thermal
      85    |      92.7             -7.0      |        4.1            17.8    |   70.4 |      79.3      | LNA IM3
  with ATT1 = 10 dB fitted every level above shifts down 10 dB and NFsys rises to ~13 dB (section 3): still C/N = 43.1 dB at 60 dBuV

=== 7. chosen design (VU): influence of one tuner on the others, full 9-port network incl. LNA
  f [MHz]                       200    470    650    862
  1 other tuner(s) RL 10 dB    0.20   0.22   0.22   0.15
  1 other tuner(s) RL  6 dB    0.32   0.35   0.36   0.24
  1 other tuner(s) RL  0 dB    0.65   0.72   0.73   0.48
  7 other tuner(s) RL 10 dB    1.50   1.69   1.70   1.10
  7 other tuner(s) RL  6 dB    2.51   2.84   2.86   1.82
  tuner-tuner isolation        22.8   21.9   21.9   25.4
  tuner->antenna isolation     42.0   38.9   37.5   35.8
  closed-form check, matched source: |S(tuner i -> tuner j)| = 2*(Zn/(150+Zn))*(75/150), Zn = 18.75 || 150/7 = 10.0 ohm -> 24.1 dB
  if LO leakage at a tuner RF pin = -70 dBm (ASSUMPTION, not in the R820T datasheet): -92 dBm = 17 dBuV at a neighbour tuner, -106 dBm = 3 dBuV at the antenna connector
  if LO leakage at a tuner RF pin = -50 dBm (ASSUMPTION, not in the R820T datasheet): -72 dBm = 37 dBuV at a neighbour tuner, -86 dBm = 23 dBuV at the antenna connector
  75 ohm line to a tuner with RL 10 dB, source end RL 21.6 dB: gain ripple along frequency = +-0.22 dB

=== 8. chosen design Monte Carlo, 400 runs: L +-2 %, C +-5 % (min +-0.25 pF), R +-1 %, node parasitics +-0.3 pF, random LNA file out of 9 (4.75..5.25 V, -45..+85 C)
 variant VU
  f [MHz]                       174    200    230    470    560    650    740    862   1800
  gain min                      8.6   11.2   10.4    8.0    6.5    5.4    4.5    3.0  -42.0
  gain median                  10.0   11.6   10.9    8.3    7.0    6.0    5.1    3.7  -39.7
  gain max                     10.9   11.8   11.3    8.6    7.3    6.3    5.5    4.3  -37.2
  RL antenna min                4.9    9.5    5.7   11.2   11.6   12.6    9.4    7.7    2.5
  RL tuner port min            21.4   21.8   21.4   21.0   20.5   20.8   22.1   23.4   17.8
  tuner-tuner isolation min    21.7   22.3   21.8   21.5   21.0   21.3   22.5   24.0   19.2
 variant U
  f [MHz]                       108    230    470    560    650    740    862   1800
  gain min                    -49.3  -23.1    6.6    6.1    5.0    4.4    3.4  -41.5
  gain median                 -48.0  -21.3    7.5    6.7    5.6    5.0    4.0  -39.2
  gain max                    -46.8  -19.8    8.0    7.1    6.1    5.4    4.5  -36.3
  RL antenna min                0.1    0.2    7.3   11.2    9.5   11.1   16.1    3.2
  RL tuner port min            20.9   19.2   20.9   20.9   20.5   21.2   24.4   17.8
  tuner-tuner isolation min    21.1   19.5   21.5   21.5   20.9   21.5   24.8   19.2

=== 9. protection / bias / thermal / filters: closed-form numbers
  IEC 61000-4-2 8 kV (150 pF source) charge-shared onto series C1 = 1000 pF -> V(C1) = 1043 V
  IEC 61000-4-2 8 kV (150 pF source) charge-shared onto series C1 =  470 pF -> V(C1) = 1935 V
  IEC 61000-4-2 8 kV (150 pF source) charge-shared onto series C1 =   22 pF -> V(C1) = 6977 V
  surge 1 kV/us through C1 = 1 nF before GDT fires: I = C dV/dt = 1.0 A into D1 (rated 2.5 A 8/20 us), duration < 1 us
  bias-T choke 220 nH at 174 MHz: X =  241 ohm -> shunt mismatch RL = 16.2 dB (75 ohm line), added loss 0.104 dB
  bias-T choke 220 nH at 470 MHz: X =  650 ohm -> shunt mismatch RL = 24.8 dB (75 ohm line), added loss 0.014 dB
  bias-T choke 220 nH at 862 MHz: X = 1192 ohm -> shunt mismatch RL = 30.0 dB (75 ohm line), added loss 0.004 dB
  LNA: 5.0 V x 97 mA = 485 mW (120 mA max: 600 mW); theta_j-gnd 36 C/W -> Tj rise 17 C (22 C max) above the ground lead
  choke DCR 0.7 ohm x 97 mA = 68 mV drop -> Vd = 4.93 V (datasheet range 4.8..5.2 V)
  microstrip on 0.21 mm prepreg, w = 0.090 mm: Z0 = 101.0 ohm, eeff = 3.04
  microstrip on 0.21 mm prepreg, w = 0.127 mm: Z0 =  88.7 ohm, eeff = 3.08
  microstrip on 0.21 mm prepreg, w = 0.160 mm: Z0 =  80.6 ohm, eeff = 3.12
  microstrip on 0.21 mm prepreg, w = 0.200 mm: Z0 =  72.8 ohm, eeff = 3.16
  microstrip on 0.21 mm prepreg, w = 0.350 mm: Z0 =  54.5 ohm, eeff = 3.29
  quarter wave at 650 MHz with eeff 2.9: 67.7 mm; x14 lines for a 3-level microstrip Wilkinson tree = 0.95 m of 106 ohm line
  star resistors: LNA delivering +10 dBm total -> each 75R dissipates 0.62 mW (0402 rated 62.5 mW)
  pi pads for ATT1 (75 ohm): 3 dB: shunt 438.6 / series 26.4 / shunt 438.6 ohm; 6 dB: shunt 225.7 / series 56.0 / shunt 225.7 ohm; 10 dB: shunt 144.4 / series 106.7 / shunt 144.4 ohm; 15 dB: shunt 107.4 / series 204.2 / shunt 107.4 ohm
  7th-order 0.1 dB Chebyshev LC low-pass, fc = 700 MHz, Q_L = 55:
  f [MHz]                       470    600    650    694    703    733    758    788    791    821    832    862    925
  attenuation [dB]              0.6    0.8    1.0    1.4    1.6    3.2    5.6    9.5    9.8   13.8   15.2   18.8   25.5
  LTE/5G base station 100 dBuV = -8.8 dBm at antenna: LNA output 8.6 dBm, 13.7 dB below P1dB; IM3 of two such carriers = -74 dBm at input = 35 dBuV
  handset nearby 110 dBuV = 1.2 dBm at antenna: LNA output 18.6 dBm, 3.7 dB below P1dB; IM3 of two such carriers = -44 dBm at input = 65 dBuV
  bias-T at 100 mA: 5.0 V - MIC2091 Ron 0.7 ohm - Schottky ~0.35 V - choke 0.7 ohm = 4.51 V at the F connector (at 30 mA: 4.66 V)
  2nd order (VU variant, f2-f1 of two UHF muxes lands in band III): two muxes at 85 dBuV -> -4.8 dBm each at LNA output; with OIP2 = +50 dBm (ASSUMPTION, not in datasheet) IM2 = -55 dBc
```
