# OctoTuner — project brief (read this first)

## What we are building
A single PCB carrying **8 independent RTL-SDR-class DVB-T tuners** (each: Realtek RTL2832U
demodulator/USB bridge + Rafael Micro R820T2/R860 silicon tuner), fed from **one antenna
coax input** through an on-board low-noise amplifier and 8-way distribution, and presented to
a **Linux host over one USB cable** through on-board USB 2.0 High-Speed hub(s).
Use case: 8 simultaneous DVB-T multiplexes on a Linux box (kernel driver `dvb_usb_rtl28xxu`,
tvheadend or similar). Not an SDR-mode product: DVB-T demodulated TS streams are the workload.

The board is fabricated and assembled by **JLCPCB (PCBA)**. It must be production-ready:
every part has a verified JLCPCB/LCSC C-number, the design passes ERC/DRC against JLCPCB
rules, and Gerbers + BOM + CPL are generated. Nothing is hand-waved.

## Decisions already made by the lead (judge) — do not relitigate without hard evidence
1. **Power**: 8 tuners draw far more than a USB 2.0 port can give (~2.5 A at 5 V class). The board
   is **self-powered from an external DC jack** (nominal 12 V); USB VBUS is only sensed, never
   used as the supply. USB cable carries data only.
2. **RF impedance**: TV antenna systems are 75 ohm. The chain from the input connector to the
   tuner inputs is designed as a **75 ohm system** (F-type female input connector).
3. **Bands**: UHF band IV/V 470–862 MHz is mandatory. VHF band III (174–230 MHz) is wanted if it
   costs little.
4. **PCB**: 4-layer, 1.6 mm, JLCPCB standard controlled-impedance stackup, all SMT parts on the
   top side where at all possible (single-side PCBA), through-hole only for connectors.
5. **Toolchain**: KiCad 9.0.9 (installed: `kicad-cli`, `pcbnew` Python module with
   `/usr/bin/python3`, stock symbol + footprint libraries under `/usr/share/kicad`). The design is
   generated/maintained as code where practical and verified with `kicad-cli sch erc` and
   `kicad-cli pcb drc`.

## Facts established so far (JLCPCB catalogue, checked 2026-12-01 with tools/jlc.py)
- RTL2832U: catalogue entry **C5151452** (QFN-48), **stock 0**, flagged not buyable.
- R860 (Rafael Micro, R820T2 successor): **C52043392** (QFN-24), **stock 0**.
  R820T2/R820T exist only as private consigned-part placeholders (C99…).
  => The two core ICs are NOT in JLCPCB stock; they will need JLCPCB pre-order / Global
  Sourcing / customer consignment. Everything else must be genuinely in stock.
- In stock: FE1.1s (C9359 SSOP-28, C6776948 QFN-24), FE2.1 (C39693), CH334 family
  (CH334F C5187527, CH334P C5373042 …), USB2514B (C16251), BGA2869 (C515583),
  28.8 MHz crystals (several, low stock each). SPF5189Z is not stocked.

## Tools available on this machine
- `python3 /home/user/chatClient/hardware/octotuner/tools/jlc.py [--instock] [-n N] [--json] KEYWORD…`
  live JLCPCB catalogue search (stock, price, basic/extended, datasheet URL). Always quote
  C-numbers from this tool, never from memory.
- `easyeda2kicad --full --lcsc_id=Cxxxx --output <existing_dir>/<libname>` converts the
  EasyEDA/LCSC symbol + footprint of a part into KiCad format (create the directory first).
  The EasyEDA symbol is a useful second source for pin numbering.
- `curl` works for jlcpcb.com, lcsc.com, datasheet.lcsc.com, easyeda.com, oshwlab.com,
  gitlab.com, kernel.org, rtl-sdr.com, bing.com, pypi. digikey, mouser, alldatasheet and
  archive.org are blocked. **GitHub is out of scope for this session: do not fetch, clone or
  download from github.com / raw.githubusercontent.com / GitHub release assets** - use
  kernel.org, gitlab or codeberg mirrors instead. Do not download and execute third-party
  binaries (no autorouter jars etc.); pip packages from PyPI are fine.
  Use WebSearch/WebFetch tools if you have them; otherwise curl + bing.
- Datasheet PDFs: download into `/home/user/chatClient/hardware/octotuner/docs/datasheets/`
  (create it) and read them with the Read tool (it reads PDFs) or `pdftotext` if present.

## Ground rules for every agent
- **No guessed pinouts, no remembered part numbers.** Every pin assignment cites a datasheet
  page or the EasyEDA symbol; every C-number comes from a jlc.py query you ran. If two sources
  disagree, say so. If you could not verify something, write "UNVERIFIED" next to it.
- Numbers (link budget, currents, impedances, thermal) are computed, with the script or formula
  shown, not asserted.
- Write only inside your own assigned file(s). Do not commit or push. Do not touch files
  outside `/home/user/chatClient/hardware/octotuner/`.
- Never put personal data, email addresses, hostnames or names of people in any file.
- State uncertainty plainly. A design that looks finished but hides a guess is a failure.
