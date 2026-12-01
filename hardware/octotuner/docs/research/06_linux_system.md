# 06 - Linux system integration: how the kernel will actually use the board

Status: research deliverable, 2026-12-01. Scope: the Linux driver stack for RTL2832U + R820T2/R860,
what it requires from the hardware, what it will never do, and how a user brings the board up.
Everything about driver behaviour below was read from source fetched on 2026-12-01 (file and line
given); everything that could not be read at first hand is tagged **UNVERIFIED** or **second-hand**
and collected in section 8. Numbers come from the script in Appendix A (output in Appendix B).

## 0. Result in one page

| Topic | Finding | Evidence |
|---|---|---|
| Driver | In-tree `dvb_usb_rtl28xxu` + `dvb_usb_v2` + `rtl2832` + `r820t`. No firmware, no out-of-tree code. Source identical in function between v6.12 and mainline 7.4-rc5 | 1.1, 1.13 |
| USB IDs | Board works only as **0bda:2832** (chip default without EEPROM according to the rtl_eeprom source; not confirmed on a device) or **0bda:2838** (usual EEPROM content). The driver sets `no_dynamic_id`, so a private VID:PID cannot be bound without patching the kernel | 1.1, 2.1 |
| Tuner detection | I2C address 0x1A, register 0 must read 0x96 (driver compares the bit-reversed 0x69). The tuner driver itself checks no ID. An R860 is accepted if, and only if, it answers like an R820T2; the log will say "R820T" | 1.2, 1.3 |
| Clock | 28.8 MHz is hard-coded in two places with no override (module parameter, EEPROM or otherwise) | 1.4 |
| IF / AGC | Low IF 4.57 MHz (7 and 8 MHz channels), 3.57 MHz (6 MHz), high-side LO. **The DVB driver leaves the tuner VGA under control of the analogue AGC pin**, so the RTL2832U IF-AGC line to the tuner is functionally required (SDR software does not use it) | 1.4, 1.5 |
| GPIO | Driver drives GPIO3 (high), GPIO4 (low = in use, high = idle) and makes GPIO6 an output; GPIO0/GPIO5 are driven only if no tuner is found. Nothing has to be wired; nothing may load these pins | 1.6 |
| Streaming | Bulk IN endpoint 0x81, 6 URBs of 4096 bytes, only while a demux feed is open. Whole multiplex is sent (hardware PID filter off at High Speed) | 1.7, 1.8 |
| Device buffer | Datasheet Table 34: endpoint FIFO is counted in 188-byte blocks, valid 1 to 10; the driver writes 0x14. Depth is therefore 0.19 to 0.95 ms of stream at the DVB-T maximum: each active tuner must be polled every 1 to 7 microframes | 1.7, 3.3 |
| EEPROM | **Never read by the kernel.** It only changes the USB descriptors the chip presents. Blank-EEPROM behaviour is undocumented and there is a field report of an unrecognisable dongle after an EEPROM was left all-zero | 2.1 to 2.3 |
| Identity of 8 tuners | The USB port path (`<bus>-<root port>.<leaf>.<port>`) is fixed by the PCB and is the reliable identity. Adapter numbers are first-free in probe order and cannot be pinned per port by the kernel | 2.4 to 2.6 |
| Throughput | 8 x 24.13 Mbit/s = 193 Mbit/s (5.9 packets per microframe) is inside the envelope a commercial 5-tuner RTL2832U board is stated to run at (204.8 Mbit/s, 6.25 packets per microframe). 8 x 31.67 = 253 Mbit/s (7.7 packets per microframe) is outside any envelope I could find evidence for | 3 |
| Hard limits | DVB-T only (`.delsys = { SYS_DVBT }`), 6/7/8 MHz, 174 to 862 MHz, no CI, relative signal-strength only | 4 |
| Hardware requirements | 18 numbered requirements, section 5. New relative to files 01 to 04: AGC line is mandatory; EEPROM must be a single-address 2 kbit part and its population should be decided on the first article; the hub driver powers the four cells of a leaf in one loop; a power cycle must really reset the chip; the thermal design must assume all eight tuners active permanently; USB and PWR specify two different per-cell switches | 5 |

### Source keys

| Key | Source | How obtained |
|---|---|---|
| K612 | Linux v6.12, files under `drivers/media/usb/dvb-usb-v2/`, `drivers/media/dvb-frontends/`, `drivers/media/tuners/`, `drivers/media/dvb-core/`, `drivers/usb/core/`, `drivers/usb/host/` | `https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/plain/<path>?h=v6.12` (line numbers below are v6.12) |
| KMAIN | Same files at mainline head (Makefile: 7.4-rc5), diffed against K612 | same host, no `h=` |
| KLOG | Commit messages and diffs | `.../linux.git/patch/?id=<hash>` and `.../log/<path>` |
| OSMO | rtl-sdr (librtlsdr) master, commit 797f8143: `src/rtl_eeprom.c`, `src/librtlsdr.c`, `src/tuner_r82xx.c`, `rtl-sdr.rules`, `include/tuner_r82xx.h` | `https://cgit.osmocom.org/rtl-sdr/plain/<path>` |
| DEB | Debian packaging of rtl-sdr 2.0.2-2 and v4l-utils 1.30.1-1 | `https://sources.debian.org/data/main/...` |
| RTK-DS | Realtek RTL2832U datasheet rev 1.4 | `docs/datasheets/RTL2832U_datasheet_v1.4.pdf` |
| RAF-REG | Rafael Micro R820T2 register description | `docs/datasheets/R820T2_Register_Description.pdf` |
| ST-DS | ST M24C02 datasheet | `docs/datasheets/M24C02-WMN6TP_C7562.pdf` |
| LSUSB | `lsusb -v` dump of a 0bda:2838 device attached to a public mailing-list post | lists.osmocom.org, hyperkitty archive of the list "osmocom-sdr", message `UQZTIGSQHV7M6J4DHJEEILWJ3YBS7JYU`, attachment 3 (`lsusb-v.txt`) |
| TC, RF, USB, PWR | `docs/research/01_tuner_core.md`, `02_rf_frontend.md`, `03_usb_hub.md`, `04_power.md` | this repository |

Pages that answered scripted requests with a bot challenge or HTTP 403 and could therefore not be
read at first hand: gitea.osmocom.org, git.linuxtv.org, bugzilla.kernel.org, lore.kernel.org,
crowdsupply.com. Where their content is used it is marked **second-hand** (search-engine summary).

---

## 1. Driver stack and exact behaviour

### 1.1 Modules and binding

| Layer | Module (Kconfig) | File | Role |
|---|---|---|---|
| USB bridge | `dvb_usb_rtl28xxu` (`CONFIG_DVB_USB_RTL28XXU`) | `drivers/media/usb/dvb-usb-v2/rtl28xxu.c` | ID table, control messages, tuner probing, GPIO, power control, IR |
| Framework | `dvb_usb_v2` (`CONFIG_DVB_USB_V2`) | `dvb_usb_core.c`, `usb_urb.c` | probe sequence, URB streaming, adapter and frontend registration, suspend/resume |
| Demodulator | `rtl2832` (`CONFIG_DVB_RTL2832`) | `drivers/media/dvb-frontends/rtl2832.c` | DVB-T frontend, I2C gate to the tuner, PID filter, statistics |
| Tuner | `r820t` (`CONFIG_MEDIA_TUNER_R820T`) | `drivers/media/tuners/r820t.c` | PLL, filters, gain mode, standby |
| Optional | `rtl2832_sdr` (`CONFIG_DVB_RTL2832_SDR`) | `drivers/media/dvb-frontends/rtl2832_sdr.c` | one extra `/dev/swradioN` per tuner; not needed for TV |
| Core | `dvb_core`, `i2c_mux`, `regmap_i2c`, `rc_core` | | |

`CONFIG_DVB_USB_RTL28XXU` depends on `DVB_USB_V2 && I2C_MUX` and selects `DVB_RTL2832`; it selects
`MEDIA_TUNER_R820T` only under `MEDIA_SUBDRV_AUTOSELECT` (K612 `dvb-usb-v2/Kconfig` lines 147-166).
Distribution kernels have all of this as modules; a self-built kernel must enable the tuner by hand
if auto-select is off. No firmware file is involved: `rtl28xxu_identify_state()` always returns
`WARM` and the properties contain no `download_firmware` (K612 `rtl28xxu.c` 641-672, 1882-1913).

**USB IDs.** `rtl28xxu_id_table` (K612 `rtl28xxu.c` 1915-1993) has 35 entries: 3 for the older
RTL2831U, 30 for RTL2832U products and 2 for RTL2832P combinations. The two that matter here:

```
{ DVB_USB_DEVICE(USB_VID_REALTEK, 0x2832, &rtl28xxu_props, "Realtek RTL2832U reference design", NULL) },
{ DVB_USB_DEVICE(USB_VID_REALTEK, 0x2838, &rtl28xxu_props, "Realtek RTL2832U reference design", NULL) },
```

`USB_VID_REALTEK` is 0x0bda (`include/media/dvb-usb-ids.h` line 76). Both entries have no IR keymap.

The `usb_driver` sets `.no_dynamic_id = 1` (line 2004). `usb_create_newid_files()` returns early
for such drivers (K612 `drivers/usb/core/driver.c` 188-189), so there is **no
`/sys/bus/usb/drivers/dvb_usb_rtl28xxu/new_id`**. A board that enumerates with any VID:PID outside
the table is unusable with a stock kernel. Consequence for the hardware: do not invent a product ID.

**Interfaces.** The device has two vendor-class interfaces; interface 0 carries the single bulk IN
endpoint, interface 1 has no endpoints (LSUSB). `dvb_usbv2_probe()` rejects every interface whose
number differs from `props->bInterfaceNumber`, which is 0 here (K612 `dvb_usb_core.c` 920-924), so
interface 1 stays unbound. That is normal and shows as an empty `Driver=` in `lsusb -t`.

Descriptor facts from LSUSB (a 0bda:2838 device with EEPROM): `bcdUSB 2.00`, `bMaxPacketSize0 64`,
one configuration, `bmAttributes 0x80` (bus powered), **`MaxPower 500mA`**, endpoint `0x81 Bulk IN
wMaxPacketSize 512`. This settles the item USB 1.1(2) left open: Linux refuses a configuration
whose `bMaxPower` exceeds the port budget (K612 `drivers/usb/core/generic.c` 132-133, 194-197) and
gives ports of a hub without the self-powered status bit only 100 mA (`hub.c` 1643-1661). The
on-board hubs must therefore report themselves as self-powered, as USB already specifies.

### 1.2 What happens at plug-in, in order

Per tuner, from K612 `dvb_usb_core.c` `dvb_usbv2_probe()` 889-1003 and `dvb_usbv2_init()` 849-887:

1. **Chip type.** A zero-length "new style" I2C read to address 0x10; success means RTL2832U,
   `-EPIPE` means RTL2831U (`rtl28xxu.c` 645-661). I2C retries are set to 3 with a 10 ms timeout
   (665-666; history in KLOG 4c7cad4bbf71 and 734fd634a67e: "Sometimes i2c transfer fails ...
   it is busy i2c bus issue").
2. **`power_ctrl(on)`** (`rtl2832u_power_ctrl`, 1538-1572): GPIO3 = 1, GPIO4 = 0, clear
   `SYS_DEMOD_CTL1` bit 4, enable the demodulator PLL (`SYS_DEMOD_CTL` bit 7), release its reset
   (bit 5), clear stall/reset on endpoint A, `usb_clear_halt()` on 0x81.
3. **`rtl2832u_read_config()`** (379-629):
   * `SYS_GPIO_DIR` bit 6 cleared, `SYS_GPIO_OUT_EN |= 0x48`: **GPIO3 and GPIO6 become outputs**.
   * The I2C gate to the tuner is opened (demodulator page 1 register 0x01 = 0x18).
   * Tuner ID registers are read one after another until one matches. The order and addresses
     (8-bit write address, register, expected value): FC0012 0xC6/0x00/0xA1, FC0013 0xC6/0x00/0xA3,
     MT2266 0xC0/0x00/0x85, **FC2580 0xAC/0x01/0x56**, MT2063 0xC0/0x00/0x9E or 0x9C, MAX3543
     0xC0/0x00/0x38, TUA9001 0xC0/0x7E/0x2328, MXL5007T 0xC0/0xD9/0x14, E4000 0xC8/0x02/0x40,
     TDA18272 0xC0/0x00/0xC7.., **R820T 0x34/0x00/0x69**, R828D 0x74/0x00/0x69.
   * On this board the first ten reads are not acknowledged and the eleventh returns 0x69:
     `dev->tuner = TUNER_RTL2832_R820T`, `tuner_name = "R820T"` (510-516).
   * Only if nothing matched: GPIO0 and GPIO5 are driven low for 50 ms and then high (Si2157 reset,
     526-545) and a last probe is made. A cell whose tuner does not answer therefore ends with
     GPIO0 and GPIO5 driven high and the error "unknown tuner NONE" (942).
   * The gate is closed (0x10).
4. **I2C adapter, DVB adapter, demodulator.** `dvb_register_adapter()` allocates the adapter
   number (2.4). The `rtl2832` I2C client is created at 0x10 with platform data
   `{ .clk = 28800000, .tuner = TUNER_RTL2832_R820T }` (780-783, 947-957). Address 0x10 is not a
   bus device: `rtl28xxu_i2c_xfer()` turns it into demodulator register requests (172-194).
5. **Tuner attach** (`rtl2832u_tuner_attach`, 1197-1406): `r820t_attach()` with
   `{ .i2c_addr = 0x1a, .xtal = 28800000, .max_i2c_msg_len = 2, .rafael_chip = CHIP_R820T }`
   (1183-1188). `r820t_attach()` reads five bytes from register 0 "to check if the tuner is
   there", **does not compare them with anything**, puts the tuner in standby and logs
   `Rafael Micro r820t successfully identified, chip type: R820T` (`r820t.c` 2369-2380; the chip
   type in that line is the configured enum, not something read from the chip; KLOG 3da3ee3f0d50,
   present from v5.17).
6. **`rtl28xxu_init()`** (1442-1474): `USB_SYSCTL_0 |= 0x09` (DMA on, full-packet mode),
   endpoint A maximum packet 0x0200, `USB_EPA_FIFO_CFG = 14 00 00 00`.
7. **IR** (1.10), then **`power_ctrl(off)`**: GPIO4 = 1, demodulator PLL off, endpoint A stalled
   and reset (1573-1588). The tuner is idle from here until a program opens the frontend.

The whole sequence uses only control transfers. Nothing is streamed and no bus time is used until
a program opens a demux feed (1.7).

**Does an R860 pass as an R820T2?** The only identity check anywhere is the single byte in step 3
(`buf[0] == 0x69`). RAF-REG p.4 gives register 0 of the R820T2 as 0x96, read out LSB first, which
is 0x69 on the wire (`r820t.c` reverses bytes it reads, line 458; `rtl28xxu.c` compares the raw
byte). There is no R860-specific code in K612, KMAIN or OSMO (`grep -i r860`: no match), and
librtlsdr uses the same constant (`R82XX_CHECK_VAL 0x69`, `R820T_I2C_ADDR 0x34`). So:

* if the R860 returns 0x96 in register 0 at address 0x1A and has the R820T2 register map, it is
  indistinguishable to Linux and is driven as `CHIP_R820T`;
* if it does not, the kernel will report "unknown tuner NONE" and there is no way to force the
  tuner type (no module parameter exists for it).

That the R860 does answer like an R820T2 rests on the vendor statement quoted in TC section 3
("same chip, different name"); I found no kernel log from R860 hardware. **UNVERIFIED on
hardware; this is the first thing to check on the first article** (section 7, test S1).

### 1.3 I2C topology as the driver sees it

* One I2C master inside the RTL2832U, reached through USB control requests (`CMD_I2C_RD/WR`,
  `CMD_I2C_DA_RD/WR`, `rtl28xxu.h` 55-58). It drives pins 18/19 directly; pins 16/17 repeat it
  to the tuner only while the gate bit (demodulator register 0x101 bit 3) is set
  (`rtl2832_select()` / `rtl2832_deselect()`, `rtl2832.c` 800-826; the gate is closed 100 us
  after the last tuner message).
* Message limits: reads up to 24 bytes, writes up to 22 (`rtl28xxu.c` 174, 223). The tuner driver
  is configured for 2-byte messages, i.e. one register per transfer.
* **The EEPROM sits on the master side of the gate (TC pin table: pins 18/19) and therefore sees
  every probe address of step 3.** An M24C02 with E2..E0 = 000 answers only 0xA0/0xA1 (ST-DS
  Table 2) and none of the probes hits it. Larger parts of the 24Cxx family use address bits as
  memory-block bits: a 16 kbit part answers 0xA0 to 0xAF whatever its pins say, which includes
  the **FC2580 probe at 0xAC**; if the byte it returned for offset 1 of that block were 0x56
  the cell would be taken for an FC2580 design. A part with E2..E0 strapped to 110 would do the
  same. Requirement HR-10 follows from this.
* The kernel never addresses 0xA0. There is no EEPROM access of any kind in `rtl28xxu.c`,
  `rtl2832.c`, `r820t.c` or `dvb_usb_core.c` (`grep -i eeprom`: no match). The EEPROM is read by
  the chip itself at power-on and, from the host, only by librtlsdr (2.2).

### 1.4 Clock and IF assumptions

* **28.8 MHz is hard-coded twice:** `rtl2832_r820t_platform_data.clk = 28800000` and
  `rtl2832u_r820t_config.xtal = 28800000` (`rtl28xxu.c` 780-783, 1183-1188). The only other value
  in the file is 16 MHz for the R828D. There is no module parameter, no EEPROM field and no
  sysfs knob for the reference frequency or for a ppm correction.
* The demodulator derives everything from it (`rtl2832.c` 211-243, 484-507; values in Appendix B
  section 5): 8 MHz channel: resampling to 64/7 = 9.142857 MS/s, `RSAMP_RATIO` 0x0c99999,
  `PSET_IFFREQ` 0x35d82e. A crystal that is off by e ppm shifts both the sampling rate and the
  tuner LO by e ppm; the demodulator's own tracking has to absorb it (RTK-DS feature list: +-100 ppm
  timing, +-800 kHz carrier offset; TC 2.5 calc 3 shows the chosen crystal is inside this).
* **IF** (`r820t_set_tv_standard()`, `r820t.c` 998-1056): bandwidth 8 MHz and 7 MHz: 4570 kHz;
  6 MHz: 3570 kHz. The LO is on the high side: `lo_freq = freq + priv->int_freq` (line 1325),
  and the demodulator is told the spectrum is inverted (`DVBT_SPEC_INV = 1`,
  `rtl2832_priv.h` line 387). `rtl2832_set_if()` sets `EN_BBIN = 0` for a non-zero IF, i.e. real
  low-IF sampling on one ADC, not zero-IF I/Q. RTK-DS p.1 lists low-IF 4.57 MHz as a supported
  mode. Hardware consequence: the tuner's differential IF output goes to the I-channel inputs
  only (TC already does this); any IF filtering must pass roughly 0.7 to 8.4 MHz.
* **LO position relative to the channel raster** (Appendix B section 6): for a wanted channel N
  the LO lies 4.57 MHz above its centre, which is **0.37 MHz inside the occupied bandwidth of
  channel N+1** on the 8 MHz raster (0.90 MHz inside on the 7 MHz raster). If one tuner receives
  channel N and another channel N+1, the first tuner's LO leakage is a narrow-band interferer
  inside the second tuner's channel. RF 5.4 already budgets for LO leakage through the splitter
  (isolation at least 21.4 dB) and lists the leakage level itself as unverified; the exact offset
  is given here so that the measurement in RF section 11 can be made on the worst pair of
  channels.
* Three frequencies get special PLL settings in the driver: 506, 666 and 818 MHz
  (`r820t_sysfreq_sel()`, 731-736). No hardware action; noted because a channel on exactly these
  centre frequencies behaves differently and is a useful test point.

### 1.5 What the tuner driver does to the R820T2 that matters for the board

All from K612 `r820t.c`, register meanings from RAF-REG.

| Driver action | Register evidence | Hardware consequence |
|---|---|---|
| **IF VGA is left in "pin" mode.** The shadow image sets R12 = 0xf5 (`r820t_init_array`, 117-124); R12 bit 4 "VGA_MODE 1: IF vga gain controlled by vagc pin" (RAF-REG p.8). The only write in the DVB path touches bits 3:0 (`r820t_write_reg_mask(priv, 0x0c, val, 0x0f)`, line 1067). The function that would select a fixed VGA code, `r820t_set_gain_mode()`, is compiled out (`#if 0`, 1216-1303) | R12[4] = 1 while receiving | **The RTL2832U IF-AGC output must reach the tuner's VAGC pin through its RC network.** Under librtlsdr the VGA runs from a fixed code (OSMO `tuner_r82xx.c` lines 1003 and 1040 clear bit 4; `librtlsdr.c` line 650 "disable RF and IF AGC loop") and a broken AGC line goes unnoticed; under the kernel DVB driver it means wrong IF level on every channel. The demodulator side is configured to match: `DVBT_POLAR_IF_AGC = 0`, IF AGC limits 0x80..0x7f (`rtl2832_priv.h` 365-387). The RF AGC output is not used by the tuner (LNA and mixer run from the tuner's own detectors, "auto" mode: R5[4] = 0, R7[4] = 1 in the init image) |
| **Clock output stays on.** R15 = 0x68 in the init image and R15 = 0x68 written in `r820t_standby()` (line 1382); bit 4 "CLK_OUT_ENB 0: clk output on" (RAF-REG p.9). Other writes to R15 use masks 0x04, 0x08 and 0x80 only | CLK_OUT never disabled | The "crystal on the tuner, CLK_OUT feeds the RTL2832U" topology of TC 2.5 survives tuner standby under this driver. (TC reached the same conclusion; confirmed independently here.) |
| **Internal crystal load capacitors off.** For `CHIP_R820T` the driver skips the crystal-capacitor search and sets `xtal_cap_sel = XTAL_HIGH_CAP_0P` (2068-2071); `r820t_set_mux()` then writes R16[1:0] = 00 "no cap" and clears bit 3 (502-518). During filter calibration R16[1:0] is also forced to 00 (line 1110) | CAPX = 00 in operation | The external load capacitors define the whole crystal load; the value seen before the driver has run (power-on default of CAPX) is not documented, so the frequency may step slightly when the tuner is first opened. Harmless for DVB-T |
| **Loop-through output enabled.** `loop_through = 0x00; /* r5[7], lt on */` in every branch (970-1052) and R5 = 0x03 in standby (1364): bit 7 "PWD_LT 0: on" | LT amplifier on while tuned and while in standby (the init image itself has R5 = 0x83, LT off, until the first tune) | The LT pin carries amplified RF. Leaving it open with a bare pad, as TC does, is correct; it must not be routed anywhere |
| **Standby keeps LNA 1 powered.** Standby image: R5 = 0x03 (PWD_LNA1 = 0), R6 = 0xb1, R7 = 0x3a, R8 = 0x40, R9 = 0xc0, R10 = 0x36, R12 = 0x35, R15 = 0x68, R17 = 0x03, R23 = 0xf4, R25 = 0x0c (1353-1397) | mixer, filters, VGA and PLL regulators down; LNA 1 and loop-through up | A sleeping tuner still presents an active LNA input to the splitter. A cell whose port power is off does not (HR-13). The current saved in standby is not documented (**UNVERIFIED**; PWR must not count on it) |
| **Filter calibration at every wake-up.** `r820t_standby()` sets `priv->type = -1`, so the next tune recalibrates: PLL to 68.5 MHz (8 MHz), 63 MHz (7 MHz) or 56 MHz (6 MHz), 1 to 2 ms trigger (1096-1147) | LO briefly at 56 to 68.5 MHz | Below the board's pass band; no action |
| **Image-rejection calibration once per driver bind**, at the first frontend open (`r820t_imr_callibrate()`, 2059-2128): internal ring oscillator and mixer, several hundred I2C writes | first open of each tuner takes visibly longer | Can be skipped with `r820t.no_imr_cal=1` (read-only parameter, set at module load). Not a hardware matter |
| Tuning sequence: standard, mux, PLL (two lock attempts 10 ms apart), then `msleep(250)` inside `r820t_sysfreq_sel()` (line 885) | about 0.3 s of I2C traffic per tune | I2C traffic stops once tuned: the gate closes 100 us after the last message, so bus edges do not reach the tuner during reception |

### 1.6 GPIO usage: what must be wired, what must stay free

Register names: `SYS_GPIO_OUT_VAL` 0x3001, `SYS_GPIO_OUT_EN` 0x3003, `SYS_GPIO_DIR` 0x3004
(`rtl28xxu.h` 222-226).

| GPIO | What the driver does on an R820T design | Line | Requirement |
|---|---|---|---|
| 0 | Nothing, unless tuner detection fails: then driven low 50 ms, then high | 526-545 | Leave open. (librtlsdr uses GPIO0 for a bias tee on some retail receivers; this board has none per cell) |
| 1 | Nothing (only touched for TUA9001 tuners). Power-on strap | 1285-1290 | Leave open (TC 2.8) |
| 2 | Nothing on RTL2832U. Power-on strap | - | Leave open, never pull high (TC 2.8) |
| 3 | Made an output at probe; set **high** in `power_ctrl(on)` and again by the IR initialisation; never driven low | 414, 1546, 1750-1752 | Leave open. It is a strap at power-on (remote wake-up) and a driven-high output afterwards |
| 4 | **Low while the device is "powered" (probe, and from frontend open to frontend sleep), high otherwise.** The driver writes only the output value; it does not set the output-enable bit for GPIO4 on this tuner type, so the pin drives only if its reset default is "output" (TC 2.9 cites RTK-DS for that default) | 1546, 1575 | Optional LED, active low, to the cell's own 3.3 V. Nothing else |
| 5 | Nothing, unless tuner detection fails (same sequence as GPIO0). Power-on strap | 526-545 | Leave open |
| 6 | Made an output at probe; its value is never written for this tuner (it is the VHF/UHF switch of FC0012 designs) | 410-414 | Leave open; it will actively drive an undefined level |
| 7 | Nothing | - | Leave open |

Nothing has to be wired for the driver to work. The only useful connection is the GPIO4 LED:
it lights for about a second at enumeration (steps 2 to 7 of 1.2) and whenever a program holds the
frontend open, which makes it both a user indicator and a production test (section 7, S3).

### 1.7 Streaming: transfer type, URBs, device buffer

* `.stream = DVB_USB_STREAM_BULK(0x81, 6, 8 * 512)` (`rtl28xxu.c` 1910): **bulk IN**, six URBs,
  4096 bytes each = eight 512-byte packets = 21.8 transport-stream packets per URB. There is no
  isochronous alternative in the driver (the chip supports one, RTK-DS Table 31, but nothing
  selects it).
* URBs exist only while streaming: they are submitted in `dvb_usb_start_feed()` when the first
  demux filter is opened and killed in `dvb_usb_stop_feed()` when the last one closes
  (`dvb_usb_core.c` 241-386). The completion handler passes the data to the software demux and
  resubmits the same URB (`usb_urb.c` 19-77). **An idle tuner generates no IN tokens at all.**
* The completion handler runs in the host controller's bottom half (xHCI, EHCI and dwc2 all set
  `HCD_BH`; K612 `xhci.c` 5346, `ehci-hcd.c` 1249, `dwc2/hcd.c` 5000). Demultiplexing of the full
  stream therefore happens in softirq context; see 3.5 for the kernel versions where this hurt.
* **Device-side buffer.** RTK-DS Table 34 (`USB_EPA_FIFO_CFG`, 0x2160): bits 3:0 "EPA FIFO size,
  in 188-byte blocks. Valid data range is 1~10", reset value 10; bits 31:24 `BLK_DROP_COUNTER`
  "counts blocks dropped (each is 188 bytes) due to full FIFO". Table 30: "Full Packet Mode: SIE
  will send maximum packet size packets only." The driver writes the bytes `14 00 00 00`
  (little-endian, as shown by `USB_EPA_MAXPKT = 00 02 00 00` for 0x0200). By the datasheet that
  is a size of 4 blocks = 752 bytes with an undocumented bit 4 set; if the field is really five
  bits wide it is 20 blocks = 3760 bytes. Either way the buffer in front of the endpoint is of
  the order of **one to seven 512-byte packets**. At the DVB-T maximum (3.96 MB/s) it fills in
  0.19 ms (4 blocks), 0.47 ms (10) or 0.95 ms (20); at 24.13 Mbit/s in 0.25 / 0.62 / 1.25 ms
  (Appendix B section 10). The true depth is **UNVERIFIED**; the order of magnitude is not in
  doubt and it is what makes host scheduling the critical resource (section 3).
* The drop counter is not exposed by the kernel driver, and the driver overwrites the register at
  every initialisation. Lost blocks appear only as continuity-counter errors in the application.

### 1.8 The hardware PID filter

* Declared: `DVB_USB_ADAP_HAS_PID_FILTER | DVB_USB_ADAP_PID_FILTER_CAN_BE_TURNED_OFF`,
  `pid_filter_count = 32` (`rtl28xxu.c` 1903-1908). Implemented in `rtl2832_pid_filter()` /
  `rtl2832_pid_filter_ctrl()` (`rtl2832.c` 946-1022): enable bit in demodulator register 0x061,
  32-bit enable mask at 0x062, PID values from 0x066 (matches RTK-DS 9.11).
* **Off by default at High Speed.** `dvb_usbv2_adapter_init()` turns it on only for a Full-Speed
  link, or when `dvb_usb_v2` is loaded with `force_pid_filter_usage=1` (`dvb_usb_core.c` 763-795;
  the parameter is read-only after load, line 17). Otherwise the log says "will pass the complete
  MPEG2 transport stream to the software demuxer" and each active tuner sends the whole multiplex
  at its constant bit rate, null packets included.
* If forced on: at most 32 PIDs per tuner (`max_feed_count`), and a request for "all PIDs"
  (0x2000) is silently ignored (`if (pid > 0x1fff || index >= 32) return 0;`), so full-multiplex
  capture stops working. It is a fallback for a weak host, not a normal operating mode.
* A log line "will use the device's hardware PID filter (table count: 32)" without the parameter
  means the device enumerated at **Full Speed**: a link fault, not a feature.

### 1.9 Power management

| State | Trigger | What the driver does | Source |
|---|---|---|---|
| Idle after probe | end of `dvb_usbv2_init()` | GPIO4 high, demodulator PLL off, endpoint stalled, tuner in standby, no URBs. USB link stays active | `rtl28xxu.c` 1573-1588; `dvb_usb_core.c` 880 |
| Active | program opens `/dev/dvb/adapterN/frontend0` | `dvb_usb_fe_init()`: `power_ctrl(on)`, ADC enable (`SYS_DEMOD_CTL |= 0x48`), `rtl2832_init()`, later `r820t_init()` and tuning | `dvb_usb_core.c` 553-590; `rtl28xxu.c` 1606-1640 |
| Back to idle | frontend closed; the frontend thread exits `dvb_shutdown_timeout` seconds later (default 0) and, with `dvb_powerdown_on_sleep=1` (default), calls tuner sleep then demodulator sleep | `r820t_standby()`, `rtl2832_sleep()` (soft reset asserted), ADC off, `power_ctrl(off)` | `dvb_frontend.c` 40-55, 624-637, 782-793; `dvb_usb_core.c` 592-630 |
| USB autosuspend | never while the driver is bound | the `usb_driver` does not set `supports_autosuspend`; the USB core then keeps the interface runtime-active and the device cannot autosuspend. In addition autosuspend is forbidden by default for every non-hub device | `rtl28xxu.c` 1996-2006; `drivers/usb/core/driver.c` 262-263, 366-367; `hub.c` 2616-2619 |
| System suspend | host sleeps | `dvb_usbv2_suspend()`: stop IR polling, kill URBs, `dvb_frontend_suspend()` (tuner and demodulator sleep) | `dvb_usb_core.c` 1032-1061 |
| Resume | host wakes, device kept power | `dvb_usbv2_resume()`: frontend and tuner re-initialised, URBs resubmitted. The retune is done by the frontend thread (`DVB_FE_DEVICE_RESUME`) | 1063-1101; `dvb_frontend.c` 2972-3002 |
| Reset-resume | host wakes, device lost power or was reset | `dvb_usbv2_reset_resume()`: `power_ctrl(on)`, `rtl28xxu_init()` (endpoint set-up), then as resume | 1103-1120 |

Consequences:

* How much time the tuners spend in the active state is decided by the application, not by the
  driver. A TV server that keeps every frontend open, or scans idle tuners for programme-guide
  data, holds all eight cells in the active state permanently. **The thermal and supply design
  must assume eight active tuners continuously** (HR-16).
* The idle state is a register-level standby, not a power-down: the RTL2832U core, its USB PHY
  and the tuner's LNA and oscillator stay on. Only the hub port switch (USB section 5) removes
  power, and it is the only reset the RTL2832U has.
* The RTL2832U datasheet describes remote wake-up through the IR receiver. Nothing on this board
  can generate it, and the Linux driver does not arm it.

### 1.10 Infrared: on by default, eight times

`rtl2832u_get_rc_config()` (`rtl28xxu.c` 1817-1835): unless the module parameter `disable_rc` is
set, the driver registers a raw-IR remote-control device with an empty keymap for every tuner and
polls it every 200 ms (`rc->interval = 200`). Each poll is at least one control read
(`IR_RX_IF`); the first poll also programmes the IR block and drives GPIO3 high (1744-1773). For
this board that is eight `rcN` input devices, eight polling work items and 40 control transfers
per second for hardware that does not exist (Appendix B section 4).

* With `disable_rc=1` the driver writes `IR_RX_IE = 0` and registers nothing. The source comment
  gives the reason: "disable IR interrupts in order to avoid SDR sample loss" (line 1820).
  Recommended for this board (section 6.2).
* Because the default is "on", the IR input pin must sit at a defined level or the raw-IR decoder
  is fed noise on eight inputs. This turns TC's R18 (10 k pull-up on IRRC, marked there as
  "necessity UNVERIFIED") into a justified part: HR-11.
* Historical note that explains a class of old bug reports: before v4.3 the IR polling could
  overwrite the shared control-message buffer and corrupt tuner I2C traffic ("Without the lock
  there may be remote control polling which messes the buffer causing IO errors", KLOG
  d18ca5b7ceca, which names kernel bug 103391). Fixed since v4.3 by `usb_mutex` in
  `rtl28xxu_ctrl_msg()`.

### 1.11 The SDR companion device

If `rtl2832_sdr` is available the driver registers a platform device for R820T tuners
(`rtl28xxu.c` 1374-1397) and each tuner also appears as `/dev/swradioN` (V4L2 SDR API; the driver
itself logs "SDR API is still slightly experimental"). It shares the hardware with the DVB
frontend and is not needed for TV. It is harmless; a host that wants a clean device list can
blacklist `rtl2832_sdr` alone.

### 1.12 What the user will see as signal statistics

`rtl2832_read_status()` (`rtl2832.c` 637-753):

* Lock: demodulator state machine value 11 = full lock, 10 = signal/carrier/Viterbi only.
* **Strength: relative only** (`FE_SCALE_RELATIVE`), derived from the inverted digital AGC value;
  there is no dBm or dBuV reading. (The tuner driver has an LNA-gain-based estimate,
  `r820t_signal()`, but `rtl28xxu.c` hooks tuner strength only for FC0012/FC0013.)
* C/N: in dB (`FE_SCALE_DECIBEL`, 0.001 dB units), from a per-constellation formula.
* Bit errors: post-Viterbi error count per 10^6 bits. No uncorrected-block counter is provided.
* `get_tune_settings`: minimum 1000 ms per tuning step (line 397).

For acceptance tests this means: compare C/N and BER between tuners, not "strength".

### 1.13 Kernel version notes

| Version | Change | Evidence |
|---|---|---|
| v3.10 | R820T support in `rtl28xxu.c` | file at tag v3.9 has no `TUNER_RTL2832_R820T`, v3.10 has |
| v4.3 | control-message lock (IR polling no longer corrupts I2C) | KLOG d18ca5b7ceca; file at v4.2 / v4.3 |
| v4.6 to v4.8 | I2C retry (1, then 3) | KLOG 4c7cad4bbf71, 734fd634a67e |
| v4.10 | `DVB_MAX_ADAPTERS` default raised from 8 to 16 | `dvb-core/Kconfig` at v4.9 / v4.10; KLOG 90866b3a8011 |
| v4.9 to v4.17 | softirq deferral caused "excessive USB URB latencies" for DVB; fixed by "Mark HI and TASKLET softirq synchronous" in v4.18, original change reverted in 2023 | KLOG 3c53776e29f8, d15121be7485; `kernel/softirq.c` at v4.17 / v4.18 |
| v5.17 | tuner log line gains "chip type: R820T" | KLOG 3da3ee3f0d50 |
| v6.0 | per-port `disable` attribute in sysfs (port power from the shell without extra tools) | `drivers/usb/core/port.c` at v5.19 / v6.0 |
| v6.12 to 7.4-rc5 | no functional change in `rtl28xxu.c`, `rtl2832.c`, `r820t.c`, `dvb_usb_core.c`, `usb_urb.c` (diff: a module-reference fix for the SDR device, allocation-macro renames, an IR free) | KMAIN diff |

Recommendation for the user guide: any distribution kernel 5.10 or newer; 6.0 or newer if the
sysfs port-power control is wanted. The drivers are in maintenance mode (the tuner driver's last
functional change is from 2015; later commits are robustness fixes), which for this product is an
advantage: behaviour is stable.

---

## 2. Eight identical devices

### 2.1 What distinguishes one tuner from another

| Property | Same for all eight? | Notes |
|---|---|---|
| VID:PID | yes | must be 0bda:2832 or 0bda:2838 (1.1) |
| Manufacturer / product strings | yes unless the EEPROM is programmed per cell | never read by the DVB stack; visible in `lsusb`, sysfs, udev |
| Serial string | yes unless programmed per cell | the kernel does not need it; udev exposes it as `ATTRS{serial}` |
| **USB port path** | **no, unique and fixed by the PCB** | 2.5 |
| DVB adapter number | no, but assigned at run time | 2.4 |
| Frontend name | yes: "Realtek RTL2832 (DVB-T)" | `rtl2832.c` line 831 |

**Without an EEPROM** the chip uses built-in descriptors. The rtl_eeprom source labels its
`realtek` preset "Realtek default (as without EEPROM)": VID 0x0bda, **PID 0x2832**, IR disabled,
remote wake-up flag set (OSMO `rtl_eeprom.c` `gen_default_conf()`); the udev rules shipped with
rtl-sdr call 0bda:2832 the "original RTL2832U vid/pid". The preset `realtek_oem`, "Realtek
default OEM with EEPROM", is **0bda:2838**, strings "Realtek" / "RTL2838UHIDIR" / "00000001", IR
enabled, which is exactly what LSUSB shows for a retail device. (The task statement assumed
0bda:2838 without EEPROM; the tool source says 2832. Both are in the kernel table, so the
difference does not matter functionally. The strings a chip without EEPROM reports are
**UNVERIFIED**.) That EEPROM-less devices exist and work is also implied by rtl_eeprom having a
dedicated "No EEPROM has been found." path for devices it has already opened by known ID.

### 2.2 What the EEPROM holds and who reads it

Format, from OSMO `rtl_eeprom.c` `gen_eeprom_from_conf()` / `parse_eeprom_to_conf()`:

| Offset | Content |
|---|---|
| 0, 1 | 0x28 0x32 (header) |
| 2, 3 | VID, little-endian |
| 4, 5 | PID, little-endian |
| 6 | 0xA5 = a serial string is present |
| 7 | 0x14, plus bit 0 = remote wake-up, bit 1 = IR enabled |
| 8 | 0x02 |
| 9 ... 77 | three USB string descriptors in sequence: manufacturer, product, serial (UTF-16LE) |
| 78 | length of IR configuration (0) |

* The tool writes 128 bytes; the M24C02 has 256. The three strings share bytes 9 to 77: **31
  characters in total** (Appendix B section 7). "Realtek" + "OctoTuner" + "OT0001T1" fits;
  long descriptive strings do not.
* **Who reads it:** the RTL2832U itself at power-up (to build its descriptors), and librtlsdr on
  request (`rtlsdr_read_eeprom()` / `rtlsdr_write_eeprom()`, I2C address 0xA0, one byte per
  transfer, 5 ms per written byte). **The Linux DVB driver reads none of it**: not the strings,
  not the IR flag, not a keymap (the keymap comes from the ID table and is NULL for both Realtek
  IDs).
* rtl_eeprom cannot set VID or PID individually; they change only through `-g <preset>` or a raw
  image with `-w`. `-g` and `-m/-p/-s` cannot be combined in one call: the preset is applied
  after the strings and overwrites them (`main()`: strings are copied first, then
  `gen_default_conf()` runs). Programming is therefore two calls (6.6).
* "Please replug the device for changes to take effect": the chip reads the EEPROM at power-up
  only. On this board "replug" is a hub port power cycle.

### 2.3 Is a unique serial needed? Is the EEPROM needed at all?

**For the DVB use case: no to both.** Reasons:

1. The kernel identifies and drives the tuners without it (2.2).
2. The eight tuners are equivalent by construction: same antenna, same signal, same driver. A TV
   server treats them as a pool and it does not matter which physical cell records which
   multiplex. The only time a specific cell must be found is fault isolation, and the USB port
   path does that (2.5) without anybody having to program anything.
3. A serial number is only as reliable as the programming step that wrote it; the port path is
   wired.

**What the EEPROM costs in risk** (this is new information relative to TC 2.9):

* The assembler mounts the parts blank: every byte 0xFF (ST-DS section 6, "Initial delivery
  state"). What the RTL2832U does with a blank EEPROM is not documented. TC lists it as
  unverified; I can add only indirect evidence, and it points both ways: (a) the header check in
  rtl_eeprom suggests the chip validates 0x28 0x32 and would ignore a blank part; (b) a published
  repair report (blog post "Un-bricking an RTL-SDR dongle after EEPROM ...", 2018-02; URL not
  reproduced because it embeds a personal call sign) describes a dongle whose EEPROM read back
  **all zero** after a failed write: it was no longer recognised by the Linux tools, shorting the
  EEPROM bus lines at plug-in did not help, and only reprogramming the chip out of circuit did.
  A zeroed part is not a blank part, but it shows that "invalid content" does not necessarily
  mean "defaults".
* A second report (`https://discussions.flightaware.com/t/bricked-pro-stick-just-from-setting-serial-numbers/72408`)
  shows a serial-number write that corrupted the ID bytes: the device came back as **41a0:28a0**.
  With `no_dynamic_id` (1.1) such a device cannot be bound by the DVB driver at all; it was
  recovered only by rebuilding librtlsdr with that ID added and writing a known-good image.
* If all eight cells of a freshly assembled board enumerated with an unknown ID, there would be
  no software path to fix them.

**Recommendation.** Keep the footprint and the two pull-ups on every cell (TC already keeps the
pull-ups so that the boot-time probe sees a clean NACK). Decide the population on evidence:

* First article: populate the EEPROM on **four cells only** (for example T1 to T4) and leave it
  off T5 to T8. One board then answers both open questions: what a blank part does, and what the
  no-EEPROM descriptors are (section 7, test S2).
* Production default, pending that test: **not populated**. If the blank part proves harmless
  and per-tuner strings are wanted, populate and program (6.6); the BOM line must be separable
  without touching anything else (HR-10).
* If populated, the content must keep VID:PID 0bda:2838, IR flag 0, remote wake-up 0.

This differs from TC's "fit" recommendation; it is put to the judge as Q1.

### 2.4 Adapter numbering inside the kernel

* `dvb_register_adapter()` (K612 `dvbdev.c` 893-940): for each entry of the driver's
  `adapter_nr` array, use that number if it is free; at the first unset entry take the lowest
  free number. `dvb_usb_rtl28xxu` exposes the array as the module parameter `adapter_nr`
  (`DVB_DEFINE_MOD_OPT_ADAPTER_NR`, `rtl28xxu.c` line 15).
* The array is consulted in **probe order**, not per device: `adapter_nr=0,1,2,3,4,5,6,7` only
  reserves those eight numbers for this driver; it does not say which tuner gets which.
* Probe order is the order in which the hub driver enumerates ports. Within one leaf hub that is
  normally port 1 to 4; between the two leaves, and after any re-enumeration (port power cycle,
  cable replug, resume with power loss), it is not guaranteed.
* A tuner that disappears and returns takes the lowest free number, which is its old number as
  long as it was the only one missing.
* Limit: `DVB_MAX_ADAPTERS`, default 16 since v4.10 and 8 before; distributions may set their own
  value. Eight tuners use eight. Two boards fill a default kernel completely (Appendix B
  section 9). Check with `grep DVB_MAX_ADAPTERS /boot/config-$(uname -r)`.
* Device nodes: `/dev/dvb/adapter<N>/{frontend0,demux0,dvr0,net0}` (`dvb_devnode()`, 1079-1085).
  Each node's uevent carries `DVB_ADAPTER_NUM`, `DVB_DEVICE_TYPE`, `DVB_DEVICE_NUM` (1068-1076),
  and its parent in sysfs is the USB device, which is what the udev rules in 6.4 use.

**Is a stable number needed?** For a pool of equivalent tuners all attached to the same network
in the TV server: no. A permutation of numbers among the eight changes nothing the user can see.
It matters only (a) when other DVB hardware shares the machine, and (b) for diagnostics. For (a)
reserve a block with `adapter_nr=`; for (b) use the port path. A deterministic order can be forced
by binding the driver to the eight interfaces in sequence before the TV server starts (6.4,
optional).

### 2.5 Port-path naming for the hub tree

Rule, from K612 `drivers/usb/core/usb.c` 683-717: a device under a root-hub port is named
`<busnum>-<port>`; every hub tier below appends `.<port>`; ports are one-based ("match any labeling
on the hubs; it's one-based"). Interfaces append `:<config>.<interface>`. The kernel's own comment
says which part is stable: "dev->devpath will be stable until USB is re-cabled ... The name isn't
as stable: bus->busnum changes easily from modprobe order, cardbus or pci hotplugging".

With the port map of USB 6.1 (root hub U301 port 1 = leaf A, port 2 = leaf B; leaf ports 1 to 4 =
tuners in order), and `R` = the name of U301 as seen by the host:

| Tuner | USB device | DVB interface | `devpath` suffix (fixed by the PCB) |
|---|---|---|---|
| root hub U301 | `R` | `R:1.0` | - |
| leaf A / leaf B | `R.1` / `R.2` | | `.1` / `.2` |
| T1 | `R.1.1` | `R.1.1:1.0` | `.1.1` |
| T2 | `R.1.2` | `R.1.2:1.0` | `.1.2` |
| T3 | `R.1.3` | `R.1.3:1.0` | `.1.3` |
| T4 | `R.1.4` | `R.1.4:1.0` | `.1.4` |
| T5 | `R.2.1` | `R.2.1:1.0` | `.2.1` |
| T6 | `R.2.2` | `R.2.2:1.0` | `.2.2` |
| T7 | `R.2.3` | `R.2.3:1.0` | `.2.3` |
| T8 | `R.2.4` | `R.2.4:1.0` | `.2.4` |

Example: board on host port 4 of bus 1: `R` = `1-4`, T3 = `1-4.1.3`, its DVB interface
`1-4.1.3:1.0`, its port-power control `/sys/bus/usb/devices/1-4.1:1.0/1-4.1-port3/`. Moving the
cable to another host port changes `R` and nothing else. The suffix is what rules must match;
the bus number must never appear in a rule.

Hub tiers: host root hub, U301, leaf: the tuners sit on tier 4 of the 7 that USB 2.0 allows (hub
nesting limit in Linux: `MAX_TOPO_LEVEL 6`, `include/linux/usb/hcd.h`). At most three more
external hubs could sit between the PC and the board; section 3 explains why there should be none.

Sysfs attributes available per tuner for rules and scripts (`drivers/usb/core/sysfs.c`):
`idVendor`, `idProduct`, `manufacturer`, `product`, `serial`, `devpath`, `busnum`, `devnum`,
`bMaxPower`, `removable`. USB 3.2 notes that the straps can mark only three ports per leaf as
non-removable, so `removable` reads "fixed" for six tuners and "removable" for T4 and T8: do not
use that attribute to recognise the board.

### 2.6 What udev can and cannot do

* It **cannot rename** `/dev/dvb/adapterN`; the node name comes from the kernel.
* It **can add symlinks** per tuner (6.4), set ownership, and export environment variables.
  Programs that take an adapter number (`dvbv5-*`, most TV servers) do not follow such symlinks;
  the symlinks are for scripts and for humans ("which adapter is T3 right now?").
* It can recognise the board without any EEPROM content: parent chain = RTL2832U (0bda:2832 or
  2838) below a hub 0424:2514 (the USB2514B default ID, USB section 1) with a path ending in
  `.1.1` to `.2.4`. The match must be made on the node's own path (udev `ID_PATH`), not with
  `KERNELS==`, which also tries every ancestor: behind an additional external hub the name of a
  leaf hub can end in the same two numbers as another tuner.

---

## 3. USB throughput reality

### 3.1 Bit rate of one multiplex

The demodulator outputs the complete transport stream at the constant useful bit rate of the
transmission mode. EN 300 744, 8K mode (2K gives the same rate), computed in Appendix A section 1:

| 8 MHz channel, Mbit/s | GI 1/4 | GI 1/8 | GI 1/16 | GI 1/32 |
|---|---|---|---|---|
| QPSK 1/2 | 4.98 | 5.53 | 5.85 | 6.03 |
| QPSK 2/3 | 6.64 | 7.37 | 7.81 | 8.04 |
| QPSK 3/4 | 7.46 | 8.29 | 8.78 | 9.05 |
| QPSK 5/6 | 8.29 | 9.22 | 9.76 | 10.05 |
| QPSK 7/8 | 8.71 | 9.68 | 10.25 | 10.56 |
| 16-QAM 1/2 | 9.95 | 11.06 | 11.71 | 12.06 |
| 16-QAM 2/3 | 13.27 | 14.75 | 15.61 | 16.09 |
| 16-QAM 3/4 | 14.93 | 16.59 | 17.56 | 18.10 |
| 16-QAM 5/6 | 16.59 | 18.43 | 19.52 | 20.11 |
| 16-QAM 7/8 | 17.42 | 19.35 | 20.49 | 21.11 |
| 64-QAM 1/2 | 14.93 | 16.59 | 17.56 | 18.10 |
| 64-QAM 2/3 | 19.91 | 22.12 | 23.42 | 24.13 |
| 64-QAM 3/4 | 22.39 | 24.88 | 26.35 | 27.14 |
| 64-QAM 5/6 | 24.88 | 27.65 | 29.27 | 30.16 |
| 64-QAM 7/8 | 26.13 | 29.03 | 30.74 | **31.67** |

7 MHz channels (VHF band III) carry 7/8 of these values (full table in Appendix B). The mode in
use is printed by `dvbv5-scan` / `dvb-fe-tool -g` and should be entered here for the target
network; which country uses which mode is not asserted in this file.

### 3.2 Eight at once

Appendix B sections 2 and 10. "Packets per microframe" is the number of 512-byte bulk
transactions the host must complete in every 125 us on average; USB 4.3 computes a capacity of
11 (conservative, two hub tiers, 5 m cable, worst-case turnarounds) to 13 (specification table).

| Each tuner receives | Per tuner | 8 tuners | Packets per microframe (8 tuners) | Share of 360 Mbit/s | URB completions per second (8 tuners) | TS packets per second (8 tuners) |
|---|---|---|---|---|---|---|
| 64-QAM 7/8 GI 1/32 (maximum) | 31.67 Mbit/s | **253.3 Mbit/s** | 7.73 | 70 % | 7 732 | 168 448 |
| 64-QAM 3/4 GI 1/8 | 24.88 | 199.1 | 6.07 | 55 % | 6 075 | 132 352 |
| 64-QAM 2/3 GI 1/32 | 24.13 | 193.0 | 5.89 | 54 % | 5 891 | 128 344 |
| 64-QAM 2/3 GI 1/4 | 19.91 | 159.2 | 4.86 | 44 % | 4 860 | 105 880 |
| 16-QAM 2/3 GI 1/4 | 13.27 | 106.2 | 3.24 | 29 % | 3 240 | 70 592 |

These figures apply only to tuners that are streaming. With the PID filter off the load does not
depend on how many services are being recorded from a multiplex.

### 3.3 Why the average is not the whole story

USB already showed that the sum fits on paper. Two driver-level facts decide whether it works:

1. **Bulk gets no reservation.** The streams are scheduled best-effort; any other High-Speed
   traffic on the same bus (disk, camera, network adapter behind the same root port or hub) takes
   transaction slots away.
2. **The device buffers almost nothing** (1.7): 0.19 to 0.95 ms at the maximum rate. Each of the
   eight endpoints must get a transaction at least every 1.5 to 7.6 microframes, every time. With
   7.73 of 11 to 13 slots per microframe in use there is little room for a microframe in which
   the controller serves something else.

For comparison, one RTL2832U in SDR mode needs 1.17 packets per microframe at 2.4 MS/s and 1.56
at 3.2 MS/s; a single DVB-T tuner needs at most 0.97. So per device, DVB-T is the lighter of the
two uses of this endpoint. The question is only the sum.

### 3.4 Host-controller limits

* **Endpoints and slots** (Appendix B section 3): the board needs 22 xHCI endpoint contexts
  (8 x [control + bulk IN] + 3 x [control + interrupt IN]) and 11 device slots. The only
  endpoint-count limit in the Linux source is the Intel Panther Point (7-series) quirk,
  `limit_active_eps = 64` (K612 `xhci-pci.c` 329-333), enough for two boards on that controller.
  Limits of other controllers are not in the source and were not checked.
* **"Not enough bandwidth for new device state"** (`xhci.c` 2046-2051) is the controller refusing
  a Configure Endpoint command; it concerns periodic (interrupt and isochronous) endpoints. This
  board has three periodic endpoints, the hubs' status-change pipes; the eight stream endpoints
  are bulk and reserve nothing. The message is therefore not expected from this board; if it
  appears, something else on the controller is the cause.
* **usbfs memory limit** (`usbfs_memory_mb`, default 16; K612 `devio.c` 134): affects libusb
  programs only. librtlsdr asks for 15 x 262 144 bytes per device, so the fifth device fails with
  "Failed to submit transfer" (OSMO `librtlsdr.c` 1905-1921; the upstream answer on the project
  list is `echo 0 > /sys/module/usbcore/parameters/usbfs_memory_mb`,
  `https://lists.osmocom.org/pipermail/osmocom-sdr/2018-January/001645.html`). **It does not
  affect the kernel DVB driver**, which allocates 24 576 bytes per tuner itself. Relevant only
  when all eight are used as SDRs.

### 3.5 CPU load and the softirq history

The work per second at 8 x 24.13 Mbit/s is 24 MB copied and parsed, 5 900 URB completions and
128 000 transport packets through the software demultiplexer, all in bottom-half context (1.7).
I have no measurement of the CPU share this takes on any machine: **UNVERIFIED**; it has to be
measured in the soak test (section 7, S6). What is documented is the failure mechanism when the
bottom half is late: between v4.9 and v4.17 the kernel deferred tasklets to a thread under load,
and "the DVB people ... complained that the commit causes excessive USB URB latencies"; the fix
(v4.18) names DVB explicitly (KLOG 3c53776e29f8). The reports behind it came from small ARM boards
running a TV server (second-hand, mailing-list thread "dvb usb issues since kernel 4.9"). The
lesson for this product: on a slow host, late URB resubmission is what loses data, long before
the average bus load is reached. The mitigations are a current kernel, a host with processing
headroom, and as a last resort the PID filter (1.8).

### 3.6 Field experience with several RTL2832U on one bus

| Evidence | What it shows | Quality |
|---|---|---|
| The mainline ID table contains "DigitalNow Quad DVB-T Receiver" (0413:6680). The patch that added it describes four RTL2832U with four tuners on one PCIe card behind an on-card USB host controller | Four RTL2832U DVB-T tuners on one controller is a shipped product configuration with mainline support | ID entry first-hand (K612 `rtl28xxu.c` 1943-1944); hardware description second-hand |
| A commercial five-receiver RTL2832U board with an on-board USB 2.0 hub (a 7-port part of the same family as the USB2514B), self-powered through a separate connector, is stated by its vendor to run all five receivers at 2.56 MS/s over one cable, with a small ARM single-board computer as the recommended host | 5 x 5.12 MB/s = 204.8 Mbit/s = 6.25 packets per microframe through one hub tier is a vendor-supported working point | second-hand (vendor FAQ, page not retrievable) |
| "Patching rtl_fm for use with 15+ RTL-SDR dongles" (`https://www.rtl-sdr.com/patching-rtl_fm-use-15-rtl-sdr-dongles/`): up to 15 dongles on one server; the wall hit was the usbfs memory limit at the fifth device, not bus bandwidth | Many devices per host are practical at low sample rates; the first limit met is a libusb one that does not apply to the DVB driver | first-hand read of the article; rates were narrow-band FM, far below DVB-T |
| "Fixing a locked-up RTL-SDR 700 km away using uhubctl USB power cycling" (`https://www.rtl-sdr.com/?p=65831`, 2026): a remote RTL2832U receiver stopped answering although still listed by `lsusb`; a host reboot did not help because the port stayed powered; cutting power to its hub port recovered it | The RTL2832U can hang in a way only a power cycle clears. Direct support for per-port power switching (USB section 5) | first-hand read of the article |
| TV-server forum threads on continuity errors with several USB tuners | Causes reported: weak or unpowered hubs, marginal RF level after passive splitting, slow hosts. No thread isolates "one bus" as the cause | second-hand, anecdotal |

Position of this board relative to that evidence: with the transmission modes at or below
64-QAM 2/3 GI 1/32 the total (193 Mbit/s, 5.9 packets per microframe) is **below** the
five-receiver working point (204.8 Mbit/s, 6.25). At the standard maximum (253 Mbit/s, 7.7) it
is **24 % above** it. Nobody, as far as I could find, has published eight RTL2832U streaming
full DVB-T multiplexes over one High-Speed bus. USB's conclusion stands and is sharpened by the
buffer depth found in 1.7: adequate on paper, to be closed by measurement, and sensitive to
anything else on the bus.

### 3.7 Known failure modes, and whether this board is exposed

| Failure mode | Mechanism | Exposure of this board |
|---|---|---|
| Hub or host port cannot supply the current; tuners drop out under load | bus-powered hubs, 500 mA per stick | Not applicable: self-powered (brief decision 1). The equivalent here is a sagging DC input: all eight disconnect together |
| Linux refuses the device: "rejected 1 configuration due to insufficient available bus power" | hub reports bus-powered, port budget 100 mA, device declares 500 mA | Only if a hub strap is wrong (1.1) |
| Stream errors when the bus is shared | best-effort bulk plus a sub-millisecond device buffer | Exposed. Rule: nothing else on that root port |
| Stream errors on slow hosts | late bottom-half processing (3.5) | Exposed on weak hosts and on kernels v4.9 to v4.17 |
| A tuner stops answering (I2C errors, no lock, or no response at all) until power-cycled | chip-level hang; no reset pin | Exposed; mitigated by per-port power switching |
| Another program takes a tuner away | librtlsdr-based software detaches the kernel driver: SDR tools, and reported for an entropy daemon that uses RTL-SDR devices as a noise source (`https://old.tvheadend.org/boards/4/topics/42916`: adapter "successfully deinitialized and disconnected" 20 s after boot) | Host configuration; in the troubleshooting table |
| DVB driver never loads | rtl-sdr packages may install a modprobe blacklist for `dvb_usb_rtl28xxu` (DEB `README.Debian`, `rtl-sdr-blacklist.conf`) | Host configuration; in the guide |
| Device enumerates with an unknown ID | corrupted EEPROM (2.3) | Only if EEPROMs are fitted and written |
| Full-Speed fallback | marginal upstream link; the tuner then runs through the PID filter at 12 Mbit/s shared | Layout and cable quality; recognisable in the log (1.8) |
| Broadband noise from USB 3 equipment | SuperSpeed signalling radiates across UHF; reported in the SDR community mainly through cable shields and cheap hubs | The board is a USB 2.0 device and uses only the High-Speed pair; the noise source would be other SuperSpeed devices and cables near the antenna input. Magnitude **UNVERIFIED** |
| Tuner-to-tuner interference | LO of the tuner on channel N inside channel N+1 (1.4) | RF 5.4; to be measured |
| "Ran out of USB bandwidth" (`-ENOSPC`) | periodic-endpoint reservation | Not applicable to bulk (3.4) |

---

## 4. Hard limitations the user must be told

1. **DVB-T only. No DVB-T2.** The frontend registers exactly one delivery system:
   `.delsys = { SYS_DVBT }` (K612 `rtl2832.c` line 829), and the chip is a DVB-T COFDM
   demodulator (RTK-DS p.1). A multiplex broadcast in DVB-T2 cannot be received by any software
   means: not with this driver, not with another driver, not in SDR mode in any practical sense.
   Before building, the user must confirm that the multiplexes they want are DVB-T. The codec
   (MPEG-2, H.264, HEVC) is irrelevant to the board; it only passes the transport stream on.
2. **No DVB-C, ISDB-T, ATSC, DTMB.** The tuner driver contains settings for some of these, but
   the demodulator on this board cannot demodulate them.
3. **Channel bandwidth 6, 7 or 8 MHz only** (`rtl2832_set_frontend()`: anything else returns
   "invalid bandwidth_hz"). Frequency range offered to applications: **174 to 862 MHz**
   (`frequency_min_hz` / `frequency_max_hz`, lines 832-833). This matches the board's RF design
   (band III plus UHF); VHF band I cannot be tuned even though the tuner chip could.
4. **Eight tuners = eight multiplexes, not eight channels.** One tuner delivers every service of
   the multiplex it is tuned to. Conversely, services on nine different multiplexes cannot be
   recorded at once.
5. **All eight tuners share one antenna input.** One aerial, one polarisation, one direction.
6. **No common interface, no descrambling.** Free-to-air services, or encrypted services with a
   separate software solution that is outside this project.
7. **Signal statistics are coarse** (1.12): relative strength only, C/N in dB, bit-error count.
   The board is not a measuring receiver.
8. **Consumer-grade demodulator.** Realtek states compliance with NorDig Unified 1.0.3 and
   D-Book 5.0 (RTK-DS p.1) and publishes no sensitivity figure. Computed thermal-limit estimates
   (Appendix B section 11; C/N requirements quoted from memory of EN 300 744 Annex A and a 2.5 dB
   implementation loss assumed, both **UNVERIFIED**): 64-QAM 2/3 needs about -83 dBm (26 dBuV on
   75 ohm) at the system noise figure RF computes for this board (1.9 to 3.3 dB), against about
   -79 dBm for a reference receiver with a 7 dB noise figure. So in sensitivity the board should
   be at least as good as a typical set-top box, thanks to its LNA. Where single-chip RTL2832U
   receivers are known to be weaker than dedicated tuner cards is in strong-signal handling and
   adjacent-channel selectivity; I found no measured comparison and make no numeric claim.
9. **One program per tuner, and one driver per tuner.** While the DVB driver owns a tuner, SDR
   tools cannot use it, and the reverse (6.6).
10. **USB 2.0 High Speed is required**, on a port not shared with other busy devices. The board
    presents itself to the host as three hubs and eight tuners, eleven USB devices in all.
11. **No reset other than power.** A hung tuner is recovered by switching its hub port off and on
    from the host (6.7). A watchdog script is the user's responsibility.
12. **Kernel limit on the number of adapters**: 16 by default (8 on kernels before v4.10 or where
    the distribution chose so). Two boards fill a default kernel.
13. **Supply chain** (from the brief and TC, repeated because it is the largest practical limit):
    the two core ICs are not in JLCPCB stock.

---

## 5. Hardware requirements derived from the driver

"MUST" = the mainline driver does not work, or the product cannot be serviced, without it.
"SHOULD" = strong recommendation. The right-hand column says whether files 01 to 04 already
satisfy it.

| No. | Requirement | Why (section) | Status in 01-04 |
|---|---|---|---|
| HR-1 | MUST. Each cell: one R820T2/R860 on the RTL2832U tuner-side I2C pins, 7-bit address 0x1A, register 0 reading 0x96. No other device on that bus | 1.2, 1.3 | TC 2.4 satisfies it. R860 behaviour to be proven on the first article (S1) |
| HR-2 | MUST. Reference frequency 28.800 MHz nominal for both the tuner PLL and the demodulator, from the same source. No other frequency can be configured in software | 1.4 | TC 2.5 satisfies it |
| HR-3 | MUST. The clock path may rely on the tuner's CLK_OUT (never disabled by the driver), and the external capacitors must provide the whole crystal load (driver sets internal capacitance to zero) | 1.5 | TC 2.5 satisfies it |
| HR-4 | MUST. Tuner differential IF output to the RTL2832U I-channel ADC inputs, pass band at least 0.7 to 8.4 MHz (IF 4.57 MHz +- 3.8 MHz); Q inputs unused | 1.4 | TC 2.3 satisfies it |
| HR-5 | **MUST. RTL2832U IF-AGC output wired to the tuner VAGC pin through the RC filter and pull-up. Not optional, not DNP, in any build variant.** | 1.5 | TC 2.4 has the network (R9, R10, C19). This file adds that it is functionally required by the DVB driver; it must be covered by a test (S4) because SDR-mode tests do not exercise it |
| HR-6 | MUST. GPIO0, 1, 2, 3, 5, 6, 7 unconnected (pad only). No pull-ups, no LEDs, no links between cells. GPIO3 and GPIO6 are actively driven after probe; GPIO0 and GPIO5 are driven if a tuner fails to answer | 1.6 | TC 2.8 satisfies it |
| HR-7 | SHOULD. One LED per cell on GPIO4, active low, fed from that cell's own switched 3.3 V, labelled with the tuner number. It is the only per-tuner indication the driver provides and it is a production test | 1.6 | TC 2.9 has it as optional (D2/R19). Recommend making it standard (Q3) |
| HR-8 | MUST. Hubs report self-powered and offer 500 mA per port in the host's accounting (the tuner declares 500 mA) | 1.1 | USB 3.2 satisfies it by strap |
| HR-9 | MUST. Port map fixed as USB 6.1: root port 1 = leaf A, root port 2 = leaf B, leaf ports 1 to 4 = T1 to T4 and T5 to T8. Silkscreen at each cell: tuner number and path suffix (for example "T3 .1.3"). Any change to the map changes the udev rules and the user guide | 2.5 | USB 6.1 defines it; the silkscreen suffix is new |
| HR-10 | MUST, if an EEPROM is fitted: a 2 kbit single-address part (24C02 class, E2..E0 = 000, answers only 0xA0/0xA1) on the RTL2832U master-side I2C pins. Never a multi-address part (24C16 answers the FC2580 probe address 0xAC), never address straps other than 000. Pull-ups stay fitted when the EEPROM is not. The EEPROM must be its own BOM line so that it can be set to "do not place" without any other change. Content, if programmed: VID:PID 0bda:2838, IR off | 1.3, 2.2, 2.3 | TC uses M24C02 (C7562, catalogue line in Appendix D) and keeps the pull-ups: satisfied. Population default is Q1 |
| HR-11 | MUST. IR input pin held at its idle level by a resistor (pull-up) | 1.10 | TC 2.8 R18 satisfies it; its "necessity UNVERIFIED" tag can be removed |
| HR-12 | MUST. Per-tuner power switching from the hub port, and the switch must remove the cell's entire 3.3 V supply (RTL2832U, its 1.2 V regulator input, tuner, EEPROM, LED) | 1.9, 3.6, 3.7 | Satisfied twice over, and the two files differ: USB section 5 uses a TPS2051B switch per cell with a fault flag to the hub; PWR section 0 replaces switch and bleed resistor by a per-cell LDO whose enable pin is driven by the hub's port-power pin and which has no fault flag. Either meets this requirement. With the PWR variant Linux receives no over-current event for a shorted cell (the cell simply fails to enumerate). One variant must be chosen at integration (Q4) |
| HR-13 | MUST. A cell that is switched off must not disturb the other seven: RF port isolation with an unpowered tuner input, no back-feeding through I2C, AGC, clock or LED nets (all of them stay inside the cell), and no shared net between cells other than ground, the RF feed and the supply ahead of the switches | 1.5, 1.9 | RF 5.4 computes at most 0.73 dB for an open or shorted tuner input. Cell-internal nets per TC. Integration check |
| HR-14 | MUST. After a port is switched off, the cell rail must fall low enough to reset the RTL2832U within the off-time tools use (uhubctl's default cycle delay is 2 s, quoted from memory; the kernel's over-current recovery re-sends port power after `msleep(100)`, K612 `hub.c` 5749-5750). Target: below 0.3 V within 1 s; the brown-out level of the chip is not documented, so the rail should go essentially to zero | 6.7 | Satisfied: PWR 5.2.2 computes 7 ms to below 0.3 V (120 ohm active discharge, 25 uF); the USB 3.6 variant with a 1 k bleed resistor gives 240 ms. Both are inside the target. To be measured in S5 |
| HR-15 | MUST. The supply must tolerate four cells switching on together, twice in quick succession: `hub_power_on()` sends SetPortFeature(PORT_POWER) for every port of a hub in one loop (K612 `hub.c` 959-982), so the four cells of a leaf switch on within a few milliseconds of each other, and the second leaf follows as soon as it has been enumerated. The same function runs again after any over-current event (line 5750) | 1.2 | Satisfied: PWR 5.2.2 computes the four-at-once step (about 1.0 A, 56 mV dip on the intermediate rail). This file supplies the source for "four at once" |
| HR-16 | MUST. Thermal and supply design for eight tuners active continuously. The driver's idle state saves an unknown amount and the application may never enter it | 1.9 | PWR section 2 budgets all eight in receive: satisfied; stated here as a rule not to relax |
| HR-17 | SHOULD. Loop-through pin of each tuner: bare pad only. The driver switches the loop-through amplifier on while tuned and in standby | 1.5 | TC 2.8 satisfies it |
| HR-18 | SHOULD. Test access that does not need SDR software: hub "configured" LEDs (USB 3.8), the GPIO4 LEDs, and one probe point on each cell's switched 3.3 V outside the RF fence. No test pads on I2C, AGC, clock or IF nets (the 220 ohm series resistors and the AGC resistors are probe points enough) | 7 | LEDs exist; the 3.3 V probe point per cell is new |

Not required by the software, for the record: a unique serial per tuner; any EEPROM content; an
IR receiver; an isochronous-capable path; a second upstream connector.

---

## 6. User guide (draft)

Text below is written for the end user. Bus and port numbers in examples are placeholders.

### 6.1 Before you start

* The board receives **DVB-T** only (not DVB-T2). Check what your transmitter broadcasts.
* Connect the DC supply, the antenna, and one USB cable to a USB port **on the computer itself**
  (not a dock, monitor or front-panel hub), with nothing else demanding on that port. A USB 3 port
  is fine; the board uses its USB 2.0 pair.
* Linux kernel 5.10 or newer is recommended (6.0 or newer for the power-control commands in 6.7).
  No driver has to be installed and no firmware file is needed.

### 6.2 One-time host configuration

1. **Make sure the DVB driver is not blacklisted.** Packages for SDR use (`rtl-sdr`,
   `librtlsdr0` and similar) may install a file that disables it:

   ```
   grep -rs rtl28xxu /etc/modprobe.d /usr/lib/modprobe.d /lib/modprobe.d
   ```

   If a line `blacklist dvb_usb_rtl28xxu` is found, comment it out and replug the board.

2. **Driver options** (recommended), file `/etc/modprobe.d/octotuner.conf`:

   ```
   # the board has no infrared receiver: do not create 8 remote-control devices and poll them
   options dvb_usb_rtl28xxu disable_rc=1
   # only for hosts that lose data with 8 tuners active (see troubleshooting); limits each tuner to 32 PIDs
   # options dvb_usb_v2 force_pid_filter_usage=1
   # optional: skip the one-off tuner image calibration (faster first tune, slightly worse image rejection)
   # options r820t no_imr_cal=1
   ```

   Options are read when the modules load: replug the board or reboot afterwards.

3. **Check the adapter limit** if you have other TV hardware or a second board:
   `grep DVB_MAX_ADAPTERS /boot/config-$(uname -r)` must be at least the total number of tuners.

4. **Services that grab RTL2832U devices** must leave the board alone: SDR daemons, and entropy
   daemons with an "rtlsdr" source (disable that source in the daemon's options).

### 6.3 Check enumeration

```
lsusb -t
```

Expected shape (format varies with the usbutils version): one 2-port hub, below it two 4-port
hubs, below each four devices with `Driver=dvb_usb_rtl28xxu` on interface 0 (interface 1 of each
has no driver; that is normal), everything at `480M`.

```
/:  Bus 01.Port 1: Dev 1, Class=root_hub, Driver=xhci_hcd/..p, 480M
    |__ Port 4: Dev 2, If 0, Class=Hub, Driver=hub/2p, 480M
        |__ Port 1: Dev 3, If 0, Class=Hub, Driver=hub/4p, 480M
            |__ Port 1: Dev 5, If 0, Class=Vendor Specific Class, Driver=dvb_usb_rtl28xxu, 480M
            |__ Port 1: Dev 5, If 1, Class=Vendor Specific Class, Driver=, 480M
            |__ Port 2: ...
        |__ Port 2: Dev 4, If 0, Class=Hub, Driver=hub/4p, 480M
            |__ Port 1: ...
```

```
lsusb -d 0bda:        # 8 lines, ID 0bda:2838 or 0bda:2832
ls /dev/dvb           # adapter0 ... adapter7
dmesg | grep -E 'dvb_usb_v2|rtl2832|r820t'
```

Per tuner the log must contain these lines (texts from the driver source):

```
usb R.x.y: dvb_usb_v2: found a 'Realtek RTL2832U reference design' in warm state
usb R.x.y: dvb_usb_v2: will pass the complete MPEG2 transport stream to the software demuxer
dvbdev: DVB: registering new adapter (Realtek RTL2832U reference design)
rtl2832 N-0010: Realtek RTL2832 successfully attached
usb R.x.y: DVB: registering adapter N frontend 0 (Realtek RTL2832 (DVB-T))...
r820t M-001a: Rafael Micro r820t successfully identified, chip type: R820T
usb R.x.y: dvb_usb_v2: 'Realtek RTL2832U reference design' successfully initialized and connected
```

The tuner is reported as "R820T" whichever of R820T, R820T2 or R860 is fitted. Each tuner's LED
flashes briefly while its driver starts.

Which adapter is which tuner right now:

```
for f in /sys/class/dvb/dvb*.frontend0; do
  printf '%s -> %s\n' "$(basename "$f")" "$(basename "$(readlink -f "$f/device")")"
done
```

Output such as `dvb3.frontend0 -> 1-4.1.3` means adapter 3 is the tuner at path suffix `.1.3`,
which is T3 (table in 6.4; the suffix is printed next to each tuner on the board).

### 6.4 Stable names (optional)

Tuner numbers by USB path:

| Tuner | T1 | T2 | T3 | T4 | T5 | T6 | T7 | T8 |
|---|---|---|---|---|---|---|---|---|
| Path suffix | `.1.1` | `.1.2` | `.1.3` | `.1.4` | `.2.1` | `.2.2` | `.2.3` | `.2.4` |

For normal TV use you do not need stable names: all eight tuners are equivalent, so assign all
eight to the same network in your TV software and let it use whichever is free.

udev rules that add `/dev/dvb/octotuner/t<N>/frontend0` (and `demux0`, `dvr0`, `net0`) as
symlinks, file `/etc/udev/rules.d/60-octotuner.rules`. They need no EEPROM content and do not
depend on the bus number or on the host port used:

```
ACTION=="remove", GOTO="octo_end"
SUBSYSTEM!="dvb", GOTO="octo_end"
# the DVB node hangs below an RTL2832U ...
ATTRS{idVendor}=="0bda", ATTRS{idProduct}=="2832|2838", ENV{OCTO_RTL}="1"
ENV{OCTO_RTL}!="1", GOTO="octo_end"
# ... which hangs below one of the board's hubs
ATTRS{idVendor}=="0424", ATTRS{idProduct}=="2514", ENV{OCTO_HUB}="1"
ENV{OCTO_HUB}!="1", GOTO="octo_end"
# position in the USB tree without the bus number: ID_PATH ends in "-usb-0:<port>.<port>..."
IMPORT{builtin}="path_id"
ENV{ID_PATH}=="*-usb-0:*.1.1|*-usb-0:*.1.1:*", ENV{OCTO_TUNER}="1"
ENV{ID_PATH}=="*-usb-0:*.1.2|*-usb-0:*.1.2:*", ENV{OCTO_TUNER}="2"
ENV{ID_PATH}=="*-usb-0:*.1.3|*-usb-0:*.1.3:*", ENV{OCTO_TUNER}="3"
ENV{ID_PATH}=="*-usb-0:*.1.4|*-usb-0:*.1.4:*", ENV{OCTO_TUNER}="4"
ENV{ID_PATH}=="*-usb-0:*.2.1|*-usb-0:*.2.1:*", ENV{OCTO_TUNER}="5"
ENV{ID_PATH}=="*-usb-0:*.2.2|*-usb-0:*.2.2:*", ENV{OCTO_TUNER}="6"
ENV{ID_PATH}=="*-usb-0:*.2.3|*-usb-0:*.2.3:*", ENV{OCTO_TUNER}="7"
ENV{ID_PATH}=="*-usb-0:*.2.4|*-usb-0:*.2.4:*", ENV{OCTO_TUNER}="8"
ENV{OCTO_TUNER}=="?*", SYMLINK+="dvb/octotuner/t$env{OCTO_TUNER}/$env{DVB_DEVICE_TYPE}$env{DVB_DEVICE_NUM}"
LABEL="octo_end"
```

Activate with `udevadm control --reload && udevadm trigger -s dvb`. Check one node with
`udevadm info -q property /dev/dvb/adapter0/frontend0` (it must show `ID_PATH=...-usb-0:<p>.1.1`
or similar and `OCTO_TUNER=<n>`) and `udevadm info -a /dev/dvb/adapter0/frontend0` (the parent
chain must show the 0bda device, then two 0424:2514 hubs). The rules deliberately test the node's
own `ID_PATH` and not `KERNELS==`: a `KERNELS` or `ATTRS{devpath}` pattern is tried against every
ancestor, so with an extra hub between computer and board a leaf hub's own name can match the
pattern of a different tuner. If the EEPROMs have been given serial numbers (6.6), the eight
`ID_PATH` lines can be replaced by `ATTRS{serial}=="..."` matches. Programs that take an adapter
number do not follow these links; `readlink -f /dev/dvb/octotuner/t3/frontend0` gives the real
node.

Adapter numbers in tuner order (only if something needs T1 = lowest number, and no other DVB
hardware is present): unbind all eight, then bind in order, before the TV software starts.
Set `R` to the board's path prefix from 6.3 (the name of its first hub, for example `1-4`).

```
R=1-4          # example: bus 1, host port 4
D=/sys/bus/usb/drivers/dvb_usb_rtl28xxu
for s in 1.1 1.2 1.3 1.4 2.1 2.2 2.3 2.4; do echo "$R.$s:1.0" > $D/unbind 2>/dev/null; done
for s in 1.1 1.2 1.3 1.4 2.1 2.2 2.3 2.4; do echo "$R.$s:1.0" > $D/bind; done
```

To keep a block of numbers free of other DVB devices add `adapter_nr=0,1,2,3,4,5,6,7` to the
`dvb_usb_rtl28xxu` options line; this reserves the numbers, it does not order the tuners.

### 6.5 Scanning and watching

Tools from `v4l-utils` / `dvb-tools` (option letters checked against v4l-utils 1.30.1):

```
dvb-fe-tool -a 0                      # frontend info; must list DVBT as the only delivery system
dvbv5-scan -a 0 -o channels.conf /usr/share/dvb/dvb-t/<your-region-file>
dvbv5-zap  -a 0 -c channels.conf -m "<channel name>"         # tune and monitor lock, C/N, BER
dvbv5-zap  -a 3 -c channels.conf -r -P -t 60 -o mux.ts "<channel name>"   # record the whole multiplex for 60 s
```

`-P` records every PID of the multiplex, `-p` only adds PAT/PMT to a single service. Initial
tuning files come with the `dtv-scan-tables` package. `w_scan2 -ft -c <country code>` is an
alternative that needs no tuning file (options quoted from memory; check `--help`).

Compare tuners by C/N and bit-error rate on the same multiplex; the "signal strength" value is a
relative AGC figure, not a level. All eight should agree within a small spread; one tuner that is
clearly worse points at that cell.

Tvheadend:

1. All eight adapters appear under Configuration, DVB Inputs, TV adapters as "Realtek RTL2832
   (DVB-T)". Enable each DVB-T frontend.
2. Create one DVB-T network and assign **all eight** frontends to it. Tvheadend then takes any
   free tuner for any multiplex.
3. Scan once; map services to channels.
4. Per adapter, "Power save" lets an idle tuner go to sleep (its LED goes out). Leave "Idle scan"
   on only if you want programme-guide data collected in the background: it keeps tuners busy.
5. Subscribing to services on eight different multiplexes at once is the full-load case; watch
   the log for "Continuity counter error" (see 6.8).

How Tvheadend remembers which adapter is which across re-numbering was not verified; with all
eight on one network it does not matter.

### 6.6 Optional: giving each tuner its own USB strings (EEPROM)

Not needed for TV. Do this only if the board has EEPROMs fitted and you want per-tuner serial
numbers, and read the warnings first.

* The tools are from the `rtl-sdr` package and talk to the chip directly. **They cannot use a
  tuner while the DVB driver holds it.** Distribution builds detach the kernel driver
  automatically for the duration ("Detached kernel driver" / "Reattached kernel driver");
  otherwise unbind by hand: `echo "$R.1.1:1.0" > /sys/bus/usb/drivers/dvb_usb_rtl28xxu/unbind`.
  Stop your TV software first, and check afterwards that installing the package did not add a
  blacklist (6.2 step 1).
* **A wrong write can make a tuner unusable** (it then enumerates with an ID no driver knows).
  Never use `-w` with a file you did not dump from this board. Program one tuner at a time with
  the other seven switched off and no other RTL2832U receiver plugged into the computer, so that
  "device 0" can only be the one you mean.
* The three strings together may not exceed 31 characters.

Procedure for tuner T1 (repeat with the other suffixes and serials):

```
R=1-4          # example: bus 1, host port 4 (the board's path prefix from 6.3)
P=/sys/bus/usb/devices
# 1. switch off the other seven (kernel 6.0+; or use uhubctl, 6.7)
for port in 2 3 4;   do echo 1 > $P/$R.1:1.0/$R.1-port$port/disable; done
for port in 1 2 3 4; do echo 1 > $P/$R.2:1.0/$R.2-port$port/disable; done
# 2. write the standard identity (VID:PID 0bda:2838), answer y
rtl_eeprom -d 0 -g realtek_oem
# 3. set the strings and switch the infrared flag off, answer y
rtl_eeprom -d 0 -m Realtek -p OctoTuner -s OT0001T1 -i 0
# 4. power-cycle T1 so the chip reads the new content
echo 1 > $P/$R.1:1.0/$R.1-port1/disable; sleep 3
echo 0 > $P/$R.1:1.0/$R.1-port1/disable
# 5. verify, then switch the others back on (echo 0 to the same files as in step 1)
lsusb -v -d 0bda:2838 2>/dev/null | grep -E 'iManufacturer|iProduct|iSerial'
```

Steps 2 and 3 must be separate calls: `-g` resets the strings. Wait a few seconds after each
write before cutting power.

SDR use of the board (all eight as RTL-SDR receivers) needs, in addition, a larger USB buffer
allowance: `echo 0 > /sys/module/usbcore/parameters/usbfs_memory_mb` (the default of 16 MB is
enough for four receivers).

### 6.7 Power-cycling one tuner from the host

```
R=1-4          # example: bus 1, host port 4
# kernel 6.0 or newer, tuner T3 (leaf A = $R.1, port 3):
echo 1 > /sys/bus/usb/devices/$R.1:1.0/$R.1-port3/disable
sleep 3
echo 0 > /sys/bus/usb/devices/$R.1:1.0/$R.1-port3/disable

# or with uhubctl:
uhubctl -l $R.1 -p 3 -a cycle -d 3
```

The tuner disappears from `/dev/dvb` and returns, normally with the same adapter number. Cycling
port 1 or 2 of the board's first hub (`$R:1.0/$R-port1`, `$R-port2`) restarts a whole bank of four.

### 6.8 Troubleshooting

| Symptom | Likely cause | Check / fix |
|---|---|---|
| Nothing in `lsusb` | no DC power, no USB data connection, or the board holds its hubs in reset because it sees no host voltage on the cable | "HOST" LED; try another cable and port |
| Three hubs listed, no 0bda devices | tuner cells have no power (port power off) or do not start | cycle a port (6.7); measure the cell's 3.3 V probe point; `dmesg` for "over-current condition" (reported only if the board's per-cell switch has a fault output) |
| 0bda devices listed, no `/dev/dvb`, no `dvb_usb_v2` lines in `dmesg` | driver blacklisted or not built | 6.2 step 1; `modprobe dvb_usb_rtl28xxu` |
| "rejected 1 configuration due to insufficient available bus power" | a hub reports itself bus-powered | hardware fault (hub strap); report it |
| "unknown tuner NONE" for one tuner | tuner chip does not answer on I2C | power-cycle that port; if permanent, that cell is faulty |
| A device with an unknown ID (not 0bda:2832 / 2838) | EEPROM content invalid | see 6.6 warnings; recovery needs a patched librtlsdr or removing the EEPROM |
| Fewer than 8 adapters; `dmesg` shows "dvb_usb_rtl28xxu: probe of ... failed with error -23" | kernel adapter limit reached (`-ENFILE` from `dvb_register_adapter()`) | 6.2 step 3 |
| "will use the device's hardware PID filter" in `dmesg` although the option is not set | that tuner connected at Full Speed | bad cable or port; replug; check `480M` in `lsusb -t` |
| A tuner vanishes shortly after boot: "successfully deinitialized and disconnected" | another program detached the DVB driver (SDR software, entropy daemon with an rtlsdr source) | 6.2 step 4 |
| `rtl_test` / `rtl_eeprom`: "usb_claim_interface error -6" | the DVB driver (or your TV software) holds the tuner | stop the TV software; unbind (6.6) |
| "Failed to submit transfer" from the fifth SDR program | usbfs memory limit | 6.6 last paragraph |
| Continuity errors on all tuners, worse the more are in use | USB bus shared or host too slow | board alone on its root port; no hub in between; current kernel; as a last resort `force_pid_filter_usage=1` |
| Continuity errors on one tuner only | that cell (compare C/N and BER on the same multiplex, 6.5) | swap the multiplex between tuners; if the fault follows the tuner, power-cycle it; if permanent, hardware |
| Errors only when two tuners are on neighbouring channels | oscillator leakage between tuners | report with the two channel numbers; work-around: let the software choose non-adjacent pairs if possible |
| Errors on every tuner on one multiplex only | reception (level, interference, an LTE/5G base station nearby), not the board | antenna system; check C/N |
| No lock anywhere, C/N zero, but everything enumerates | antenna, or the multiplexes are DVB-T2 | check another receiver; 6.1 |
| One tuner stops delivering data until power-cycled | chip hang | 6.7; consider a watchdog script that cycles a port when its adapter stops locking |
| 8 extra input devices named after the tuner, IR-related log lines | infrared polling enabled | 6.2 step 2 |
| `/dev/swradio0` ... `7` appear | SDR companion driver | harmless; `blacklist rtl2832_sdr` to hide |
| After suspend/resume some adapters are renumbered | ports lost power during suspend and re-enumerated | restart the TV software after resume; 6.4 |

---

## 7. First-article tests from the software side

| Test | Procedure | Pass | Closes |
|---|---|---|---|
| S1 Tuner identity | plug in; `dmesg` | eight times "successfully identified, chip type: R820T"; no "unknown tuner" | R860 compatibility (1.2) |
| S2 EEPROM behaviour | board with EEPROM fitted on T1-T4 only, all blank | T5-T8: record VID:PID, strings, `bmAttributes`. T1-T4: must enumerate with a known ID; if they do not, EEPROMs are removed from the BOM | 2.1, 2.3, Q1 |
| S3 LED / GPIO4 | watch at plug-in; open one frontend (`dvbv5-zap -a N ... -m`) | LED N flashes at probe, lights while open, off after close | 1.6, HR-7 |
| S4 AGC line | on one tuner, lock a multiplex and read C/N; repeat with a 20 dB attenuator in the antenna feed | lock in both cases, C/N change far smaller than 20 dB at high level; scope on VAGC shows the voltage moving | HR-5 |
| S5 Port power | 6.7 on each tuner in turn while the other seven record | only the cycled tuner drops; it returns with a working driver; rail at the probe point below 0.3 V within 1 s | HR-12 to HR-14 |
| S6 Soak | all eight tuners on the densest available multiplexes, each delivering the full multiplex (`dvbv5-zap -r -P`, or eight multiplex subscriptions in the TV server) into a transport-stream continuity checker, 24 h; log CPU use (`top`, softirq share) | zero continuity errors attributable to USB; repeat on the weakest intended host | 3.2 to 3.5, USB 4.5 |
| S7 Shared bus | S6 for 1 h with a USB disk copying on the same root hub tree, then on a different root port | documents the sensitivity; no pass limit | 3.3 |
| S8 Adjacent channels | two tuners on channels N and N+1 (if the location offers such a pair), compare BER of the upper one with the lower tuner idle and active | no measurable change | 1.4, RF 5.4 |
| S9 Hot plug and resume | replug USB 20 times; suspend/resume the host 10 times with recordings running | eight adapters every time; recordings continue or restart cleanly | 1.9, HR-15 |
| S10 udev rules | install 6.4; `ls -l /dev/dvb/octotuner` | eight directories with correct targets, also after moving the cable to another host port | 2.6 |

---

## 8. UNVERIFIED and second-hand items (complete list)

1. R860: that register 0 reads 0x96 and that the R820T2 register map applies. Vendor statement
   only; no kernel log from R860 hardware found. (S1)
2. Descriptors of an RTL2832U without EEPROM: 0bda:2832 is taken from the label of an rtl_eeprom
   preset, not from a device; strings and `bmAttributes` unknown. (S2)
3. Behaviour with a blank (all 0xFF) EEPROM. (S2)
4. Effect of the EEPROM IR and remote-wake-up flags on the descriptors.
5. GPIO4 really drives the LED under the kernel driver (depends on the reset default of the
   output-enable bit, TC 2.9). (S3)
6. Level driven on GPIO6 after probe.
7. True depth of the endpoint FIFO (meaning of the value 0x14 the driver writes; datasheet says
   valid range 1 to 10).
8. Eight simultaneous streams at 31.67 Mbit/s: no measurement exists. (S6)
9. CPU load of eight software-demultiplexed streams on any host. (S6)
10. Current saved in the driver's idle state.
11. Host-controller endpoint/slot limits other than the Panther Point quirk; behaviour of small
    ARM hosts.
12. Magnitude of USB 3 interference in the UHF band at the board's antenna input.
13. Content of kernel bug 103391 (page behind a bot challenge); the fix commit that cites it was
    read directly.
14. Vendor statement about the five-receiver board (2.56 MS/s on all five through a USB 2.0 hub):
    search-engine summary of a FAQ page that returned HTTP 403.
15. Hardware description of the quad receiver in the ID table: search-engine summary of the
    patch description.
16. The repair report about the all-zero EEPROM and the report of the 41a0:28a0 device: single
    user reports, read through a page summariser.
17. C/N requirements and the 7 dB reference noise figure in Appendix A section 11: from memory.
18. udev rules, bind-order script and port-power commands in section 6: constructed from the
    kernel's naming rules and attribute names; not run against hardware. (S5, S10)
19. Tvheadend specifics (how adapters are keyed, defaults of "Power save" / "Idle scan"); `w_scan2`
    options.
20. Default group and permissions of `/dev/dvb` nodes on a given distribution.
21. Whether a given distribution's rtl-sdr package installs the modprobe blacklist (the Debian
    README describes both variants).
22. `lsusb -t` output format and the adapter-limit error text in 6.8 (written from the code path,
    not from a log).

## 9. Open risks

1. **Throughput at the top of the DVB-T range.** 253 Mbit/s over one bus with sub-millisecond
   device buffering has no precedent I could find. Likely fine on a desktop xHCI port with the
   board alone on it; unproven. If the target network uses a mode above 25.6 Mbit/s per multiplex
   (204.8 Mbit/s / 8, the point where eight tuners exceed the five-receiver working point of 3.6)
   the soak test decides, and the fallbacks are software only (PID filter) unless the judge wants a
   hardware option.
2. **R860 under the kernel driver.** One byte decides whether the product works with stock
   Linux. Confidence is high (retail receivers with the R860 are sold as drop-in replacements),
   evidence is second-hand.
3. **EEPROM population.** Fitting blank EEPROMs on all cells before S2 has been run risks a board
   whose tuners enumerate with unusable IDs.
4. **Chip hangs.** Known to occur with this chip family; per-port power switching is the only
   remedy and must be proven to produce a real power-on reset (HR-14).
5. **Host dependence.** The board's behaviour depends on the host controller, its driver and the
   kernel version more than on anything on the PCB. The user guide must say so plainly.
6. **Driver maintenance.** The drivers are stable but essentially unmaintained; a future kernel
   could drop or break them. Nothing to do in hardware.

## 10. Questions for the judge

* **Q1. EEPROM population.** TC recommends fitting an M24C02 on every cell. The driver never
  reads it, the port path identifies tuners without it, and a blank part's effect is unknown with
  field reports of dongles made unusable by bad EEPROM content. Proposal: first article with
  EEPROMs on four cells only (S2); production default "not placed" unless S2 shows a blank part
  is harmless and per-tuner strings are wanted. Accept?
* **Q2. Throughput margin.** Accept "eight tuners on one bus, closed by a 24 h soak test, PID
  filter as documented fallback", or require a hardware fallback (USB Q1: second upstream
  connector for one bank) because the maximum DVB-T mode lies outside the demonstrated envelope?
  The answer depends on the transmission mode of the target network, which only the user knows.
* **Q3. LED per tuner.** Make the GPIO4 LED standard (HR-7)? It costs two parts per cell and is
  the only per-tuner indicator and the simplest production test.
* **Q4. Which per-cell switch?** USB specifies TPS2051B switches with fault flags and 1 k bleed
  resistors; PWR replaces them by per-cell LDOs with enable and 120 ohm discharge and leaves the
  hub's over-current inputs undriven. Both satisfy HR-12, HR-14 and HR-15. From the software side
  the only difference is that the LDO variant gives Linux no over-current event; I have no
  objection to it. The integrator needs one answer.
* **Q5. Host-side files.** Should the repository ship the modprobe options file, the udev rules
  and a watchdog script as deliverables (a `host/` directory), so that "production ready"
  includes the software side?
* **Q6. Documentation of the DVB-T-only limit.** It is the single most likely reason for a user
  to end up with a board that receives nothing. I recommend it goes on the first page of the
  user documentation and into the project README.

---

## Appendix A - calculation script

`python3 linux_calc.py`, standard library only.

```python
#!/usr/bin/env python3
# OctoTuner 06_linux_system.md, Appendix A. Pure stdlib. Run: python3 linux_calc.py
from fractions import Fraction as F
from math import floor

print("== 1. DVB-T useful bit rate (EN 300 744: 8K mode, 6048 data carriers, RS 188/204)")
# elementary period T: 8 MHz 7/64 us, 7 MHz 1/8 us, 6 MHz 7/48 us; Tu(8K) = 8192*T
T_US = {8: F(7, 64), 7: F(1, 8), 6: F(7, 48)}
MOD = {"QPSK": 2, "16-QAM": 4, "64-QAM": 6}
CR = [F(1, 2), F(2, 3), F(3, 4), F(5, 6), F(7, 8)]
GI = [F(1, 4), F(1, 8), F(1, 16), F(1, 32)]


def rate(bw, bits, cr, gi):
    tu = 8192 * T_US[bw] * F(1, 10**6)
    return float(6048 * bits * cr * F(188, 204) / (tu * (1 + gi)))


for bw in (8, 7):
    print(" %d MHz channel, Mbit/s; columns GI = 1/4, 1/8, 1/16, 1/32" % bw)
    for m, b in MOD.items():
        for cr in CR:
            print("  %-6s %s  " % (m, cr) + "  ".join("%6.2f" % (rate(bw, b, cr, g) / 1e6) for g in GI))
lo, hi = rate(8, 2, CR[0], GI[0]), rate(8, 6, CR[4], GI[3])
print(" 8 MHz: min %.3f, max %.3f Mbit/s" % (lo / 1e6, hi / 1e6))

print("\n== 2. USB load of the kernel driver (bulk EP 0x81, 6 URBs x 4096 bytes, full TS)")
URB, NURB = 8 * 512, 6
CAP_CONS, CAP_SPEC = 360e6, 426e6      # bulk-IN capacity taken from 03_usb_hub.md section 4.3
cases = [("64-QAM 7/8 1/32 (standard maximum)", rate(8, 6, F(7, 8), F(1, 32))),
         ("64-QAM 3/4 1/8", rate(8, 6, F(3, 4), F(1, 8))),
         ("64-QAM 2/3 1/32", rate(8, 6, F(2, 3), F(1, 32))),
         ("64-QAM 2/3 1/4", rate(8, 6, F(2, 3), F(1, 4))),
         ("16-QAM 2/3 1/4", rate(8, 4, F(2, 3), F(1, 4)))]
print(" %-36s %8s %9s %9s %8s %8s %7s %7s" % ("mode (8 MHz)", "Mbit/s", "TSpkt/s", "URB/s", "ms/URB", "queue ms", "8x Mb/s", "%of360"))
for name, r in cases:
    byps = r / 8
    print(" %-36s %8.2f %9.0f %9.0f %8.2f %8.2f %7.1f %6.0f%%" % (
        name, r / 1e6, byps / 188, byps / URB, 1e3 * URB / byps, 1e3 * NURB * URB / byps, 8 * r / 1e6, 100 * 8 * r / CAP_CONS))
print(" TS packets per 4096-byte URB: %.2f (URB boundaries do not align with TS packets; dvb_dmx_swfilter resynchronises)" % (URB / 188))
print(" kernel streaming buffers per tuner: %d bytes; 8 tuners: %d bytes" % (NURB * URB, 8 * NURB * URB))
n = 4
for name, r in cases[:1] + cases[2:3]:
    print(" %d active tuners at %s: %.1f Mbit/s = %.0f %% of 360 Mbit/s" % (n, name, n * r / 1e6, 100 * n * r / CAP_CONS))

print("\n== 3. Host controller resources (xHCI endpoint contexts and device slots)")
tun_eps, hub_eps = 2, 2       # RTL2832U: EP0 + bulk IN 0x81;  hub: EP0 + status-change interrupt IN
eps = 8 * tun_eps + 3 * hub_eps
print(" endpoint contexts: 8 x %d + 3 x %d = %d   (Intel Panther Point quirk limit in xhci-pci.c: 64)" % (tun_eps, hub_eps, eps))
print(" device slots: 8 + 3 = %d" % (8 + 3))
print(" boards per controller before 64 endpoint contexts are used up: %d" % (64 // eps))
print(" periodic endpoints: 3 (hub interrupt IN); bulk endpoints reserve no bandwidth")

print("\n== 4. Control-transfer background load")
print(" IR polling, disable_rc=0: 8 devices x %.0f polls/s = %.0f control reads/s (rc->interval = 200 ms)" % (1000 / 200, 8 * 1000 / 200))
print(" IR polling, disable_rc=1: 0")
print(" read_status with lock: FSM(1) + AGC(1) + TPS(1) + CNR(1) + BER(1) = 5 register reads; at 1 poll/s x 8 tuners = 40 control reads/s")

print("\n== 5. Demodulator register values the driver computes from the hard-coded 28.8 MHz")
CLK = 28_800_000
for bw, if_hz, bwmode in ((8, 4_570_000, 64_000_000), (7, 4_570_000, 56_000_000), (6, 3_570_000, 48_000_000)):
    pset = (-((if_hz % CLK) * 0x400000 // CLK)) & 0x3FFFFF
    rs = (CLK * 7 * 0x400000 // bwmode) & 0x3FFFFFF
    cf = (-((bwmode << 20) // (CLK * 7))) & 0xFFFFF
    print(" %d MHz: IF %.2f MHz -> PSET_IFFREQ 0x%06x; sample rate %s/7 = %.6f MS/s -> RSAMP_RATIO 0x%07x, CFREQ_OFF_RATIO 0x%05x"
          % (bw, if_hz / 1e6, pset, bwmode // 10**6, bwmode / 7e6, rs, cf))
print(" a crystal that is off by e ppm shifts sample rate and LO by e ppm; the driver has no correction input")

print("\n== 6. Tuner LO position (LO = RF centre + IF, r820t.c generic_set_freq)")
for bw, if_mhz in ((8, 4.57), (7, 4.57)):
    spacing = 1 / (8192 * float(T_US[bw]) * 1e-6)           # Hz
    occ = 6817 * spacing / 1e6                                # MHz, 8K: 6817 carriers
    edge = bw - occ / 2                                       # lower edge of channel N+1 relative to centre of N
    print(" %d MHz raster: occupied bandwidth %.3f MHz; channel N+1 occupies +%.3f .. +%.3f MHz; LO at +%.2f MHz is %.3f MHz inside channel N+1"
          % (bw, occ, edge, bw + occ / 2, if_mhz, if_mhz - edge))
for name, f in (("UHF ch 21", 474.0), ("UHF ch 48", 690.0), ("UHF ch 69", 858.0), ("VHF ch 5", 177.5), ("VHF ch 12", 226.5)):
    print("  %-10s centre %.1f MHz -> LO %.2f MHz" % (name, f, f + 4.57))
print(" filter calibration LO at each wake-up: 68.5 MHz (8 MHz), 63.0 MHz (7 MHz), 56.0 MHz (6 MHz)")

print("\n== 7. EEPROM string budget (rtl_eeprom.c: strings from offset 9, error when pos + j >= 78)")


def eeprom(manuf, prod, serial):
    pos = 9
    for s in (manuf, prod, serial):
        j = 2
        for _ in s:
            if pos + j >= 78:
                return None
            j += 2
        pos += j
    return pos


for trio in (("Realtek", "RTL2838UHIDIR", "00000001"),
             ("OctoTuner", "OctoTuner T1", "OT0001T1"),
             ("Realtek", "OctoTuner", "OT0001T1"),
             ("OctoTuner", "DVB-T tuner 1 of 8", "OT-000001-T1")):
    end = eeprom(*trio)
    print(" %-12s | %-20s | %-13s -> %s" % (trio + (("ends at byte %d of 78: fits" % end) if end else "TOO LONG",)))
print(" characters available for the three strings together: %d" % ((78 - 9 - 3 * 2) // 2))
print(" bytes written by rtl_eeprom without -w: 128 of 256 (M24C02 = 256 bytes)")

print("\n== 8. USB device names and udev patterns (port map of 03_usb_hub.md section 6.1)")
root = "1-4"            # example only: bus 1, host port 4
print(" example with the board on bus 1, host port 4 (R = %s):" % root)
print("  root hub U301 %-9s leaf A %s.1   leaf B %s.2" % (root, root, root))
t = 0
for leaf in (1, 2):
    for port in (1, 2, 3, 4):
        t += 1
        print("  T%d  device %s.%d.%d  interface %s.%d.%d:1.0  devpath %s.%d.%d  udev ENV{ID_PATH}==\"*-usb-0:*.%d.%d\""
              % (t, root, leaf, port, root, leaf, port, root.split("-")[1], leaf, port, leaf, port))
print(" hub tiers: host root hub (1) + U301 (2) + leaf (3) -> tuner on tier 4 of 7; hub.c refuses hubs at level 6 (MAX_TOPO_LEVEL)")

print("\n== 9. Memory limits outside the DVB driver")
BUFS, BUFLEN = 15, 16 * 32 * 512
print(" librtlsdr (SDR mode only): %d x %d bytes = %.2f MB per device; usbfs_memory_mb default 16 -> %d devices; 8 devices need %.1f MB"
      % (BUFS, BUFLEN, BUFS * BUFLEN / 2**20, 16 * 2**20 // (BUFS * BUFLEN), 8 * BUFS * BUFLEN / 2**20))
print(" DVB adapters: 8 per board; DVB_MAX_ADAPTERS default 16 (8 before v4.10) -> %d boards (%d before v4.10) if nothing else uses DVB" % (16 // 8, 8 // 8))

print("\n== 10. Device-side stream buffer (RTL2832U datasheet rev 1.4 Table 34: EPA FIFO size in 188-byte blocks, valid 1..10)")
# rtl28xxu_init() writes USB_EPA_FIFO_CFG = 14 00 00 00 (little-endian like USB_EPA_MAXPKT = 00 02 = 0x0200)
print(" value written by the driver: 0x14 -> documented field [3:0] = %d blocks, undocumented bit 4 = %d" % (0x14 & 0xF, (0x14 >> 4) & 1))
print(" %-36s %10s %12s %12s %12s %10s" % ("mode (8 MHz)", "512B pkt/s", "4 blk 752 B", "10 blk 1880B", "20 blk 3760B", "pkt/uframe"))
for name, r in cases:
    byps = r / 8
    print(" %-36s %10.0f %9.2f ms %9.2f ms %9.2f ms %10.2f" % (name, byps / 512, 1e3 * 752 / byps, 1e3 * 1880 / byps, 1e3 * 3760 / byps, byps / 512 / 8000))
print(" one microframe = 0.125 ms. 8 tuners need per microframe: " + ", ".join("%.2f" % (8 * r / 8 / 512 / 8000) for _, r in cases) + " packets (capacity 11..13, 03_usb_hub.md 4.3)")
print(" SDR-mode reference points on the same endpoint: 2.4 MS/s = %.2f, 2.56 MS/s = %.2f, 3.2 MS/s = %.2f packets per microframe per device"
      % (2.4e6 * 2 / 512 / 8000, 2.56e6 * 2 / 512 / 8000, 3.2e6 * 2 / 512 / 8000))
print(" five receivers at 2.56 MS/s (vendor-stated working point of a commercial 5-tuner board): %.1f MB/s = %.2f packets per microframe"
      % (5 * 2.56e6 * 2 / 1e6, 5 * 2.56e6 * 2 / 512 / 8000))
print(" this board: %.1f MB/s at 64-QAM 2/3 1/32, %.1f MB/s at the standard maximum" % (8 * cases[2][1] / 8e6, 8 * cases[0][1] / 8e6))

print("\n== 11. Sensitivity estimate  P = -174 dBm/Hz + 10 log10(B) + NF + C/N + IL   (B = occupied 7.61 MHz)")
from math import log10
kTB = -174 + 10 * log10(7.61e6)
CN = {"16-QAM 2/3": 11.1, "64-QAM 2/3": 16.5, "64-QAM 3/4": 18.0, "64-QAM 7/8": 20.1}    # EN 300 744 Annex A, Gaussian; FROM MEMORY
IL = 2.5                                                                                 # implementation loss, ASSUMPTION
print(" thermal noise in 7.61 MHz: %.1f dBm; implementation loss assumed %.1f dB; 75 ohm: dBuV = dBm + 108.75" % (kTB, IL))
for nf_name, nf in (("bare R820T, NF 3.5 dB", 3.5), ("board best, NF 1.9 dB", 1.9), ("board worst, NF 3.3 dB", 3.3), ("typical consumer spec, NF 7 dB", 7.0)):
    print("  %-30s " % nf_name + "  ".join("%s: %.1f dBm (%.1f dBuV)" % (m, kTB + nf + c + IL, kTB + nf + c + IL + 108.75) for m, c in CN.items()))
```

## Appendix B - script output

```
== 1. DVB-T useful bit rate (EN 300 744: 8K mode, 6048 data carriers, RS 188/204)
 8 MHz channel, Mbit/s; columns GI = 1/4, 1/8, 1/16, 1/32
  QPSK   1/2    4.98    5.53    5.85    6.03
  QPSK   2/3    6.64    7.37    7.81    8.04
  QPSK   3/4    7.46    8.29    8.78    9.05
  QPSK   5/6    8.29    9.22    9.76   10.05
  QPSK   7/8    8.71    9.68   10.25   10.56
  16-QAM 1/2    9.95   11.06   11.71   12.06
  16-QAM 2/3   13.27   14.75   15.61   16.09
  16-QAM 3/4   14.93   16.59   17.56   18.10
  16-QAM 5/6   16.59   18.43   19.52   20.11
  16-QAM 7/8   17.42   19.35   20.49   21.11
  64-QAM 1/2   14.93   16.59   17.56   18.10
  64-QAM 2/3   19.91   22.12   23.42   24.13
  64-QAM 3/4   22.39   24.88   26.35   27.14
  64-QAM 5/6   24.88   27.65   29.27   30.16
  64-QAM 7/8   26.13   29.03   30.74   31.67
 7 MHz channel, Mbit/s; columns GI = 1/4, 1/8, 1/16, 1/32
  QPSK   1/2    4.35    4.84    5.12    5.28
  QPSK   2/3    5.81    6.45    6.83    7.04
  QPSK   3/4    6.53    7.26    7.68    7.92
  QPSK   5/6    7.26    8.06    8.54    8.80
  QPSK   7/8    7.62    8.47    8.96    9.24
  16-QAM 1/2    8.71    9.68   10.25   10.56
  16-QAM 2/3   11.61   12.90   13.66   14.07
  16-QAM 3/4   13.06   14.51   15.37   15.83
  16-QAM 5/6   14.51   16.13   17.08   17.59
  16-QAM 7/8   15.24   16.93   17.93   18.47
  64-QAM 1/2   13.06   14.51   15.37   15.83
  64-QAM 2/3   17.42   19.35   20.49   21.11
  64-QAM 3/4   19.59   21.77   23.05   23.75
  64-QAM 5/6   21.77   24.19   25.61   26.39
  64-QAM 7/8   22.86   25.40   26.89   27.71
 8 MHz: min 4.976, max 31.668 Mbit/s

== 2. USB load of the kernel driver (bulk EP 0x81, 6 URBs x 4096 bytes, full TS)
 mode (8 MHz)                           Mbit/s   TSpkt/s     URB/s   ms/URB queue ms 8x Mb/s  %of360
 64-QAM 7/8 1/32 (standard maximum)      31.67     21056       966     1.03     6.21   253.3     70%
 64-QAM 3/4 1/8                          24.88     16544       759     1.32     7.90   199.1     55%
 64-QAM 2/3 1/32                         24.13     16043       736     1.36     8.15   193.0     54%
 64-QAM 2/3 1/4                          19.91     13235       607     1.65     9.88   159.2     44%
 16-QAM 2/3 1/4                          13.27      8824       405     2.47    14.82   106.2     29%
 TS packets per 4096-byte URB: 21.79 (URB boundaries do not align with TS packets; dvb_dmx_swfilter resynchronises)
 kernel streaming buffers per tuner: 24576 bytes; 8 tuners: 196608 bytes
 4 active tuners at 64-QAM 7/8 1/32 (standard maximum): 126.7 Mbit/s = 35 % of 360 Mbit/s
 4 active tuners at 64-QAM 2/3 1/32: 96.5 Mbit/s = 27 % of 360 Mbit/s

== 3. Host controller resources (xHCI endpoint contexts and device slots)
 endpoint contexts: 8 x 2 + 3 x 2 = 22   (Intel Panther Point quirk limit in xhci-pci.c: 64)
 device slots: 8 + 3 = 11
 boards per controller before 64 endpoint contexts are used up: 2
 periodic endpoints: 3 (hub interrupt IN); bulk endpoints reserve no bandwidth

== 4. Control-transfer background load
 IR polling, disable_rc=0: 8 devices x 5 polls/s = 40 control reads/s (rc->interval = 200 ms)
 IR polling, disable_rc=1: 0
 read_status with lock: FSM(1) + AGC(1) + TPS(1) + CNR(1) + BER(1) = 5 register reads; at 1 poll/s x 8 tuners = 40 control reads/s

== 5. Demodulator register values the driver computes from the hard-coded 28.8 MHz
 8 MHz: IF 4.57 MHz -> PSET_IFFREQ 0x35d82e; sample rate 64/7 = 9.142857 MS/s -> RSAMP_RATIO 0x0c99999, CFREQ_OFF_RATIO 0xaebaf
 7 MHz: IF 4.57 MHz -> PSET_IFFREQ 0x35d82e; sample rate 56/7 = 8.000000 MS/s -> RSAMP_RATIO 0x0e66666, CFREQ_OFF_RATIO 0xb8e39
 6 MHz: IF 3.57 MHz -> PSET_IFFREQ 0x381112; sample rate 48/7 = 6.857143 MS/s -> RSAMP_RATIO 0x10ccccc, CFREQ_OFF_RATIO 0xc30c4
 a crystal that is off by e ppm shifts sample rate and LO by e ppm; the driver has no correction input

== 6. Tuner LO position (LO = RF centre + IF, r820t.c generic_set_freq)
 8 MHz raster: occupied bandwidth 7.608 MHz; channel N+1 occupies +4.196 .. +11.804 MHz; LO at +4.57 MHz is 0.374 MHz inside channel N+1
 7 MHz raster: occupied bandwidth 6.657 MHz; channel N+1 occupies +3.671 .. +10.329 MHz; LO at +4.57 MHz is 0.899 MHz inside channel N+1
  UHF ch 21  centre 474.0 MHz -> LO 478.57 MHz
  UHF ch 48  centre 690.0 MHz -> LO 694.57 MHz
  UHF ch 69  centre 858.0 MHz -> LO 862.57 MHz
  VHF ch 5   centre 177.5 MHz -> LO 182.07 MHz
  VHF ch 12  centre 226.5 MHz -> LO 231.07 MHz
 filter calibration LO at each wake-up: 68.5 MHz (8 MHz), 63.0 MHz (7 MHz), 56.0 MHz (6 MHz)

== 7. EEPROM string budget (rtl_eeprom.c: strings from offset 9, error when pos + j >= 78)
 Realtek      | RTL2838UHIDIR        | 00000001      -> ends at byte 71 of 78: fits
 OctoTuner    | OctoTuner T1         | OT0001T1      -> ends at byte 73 of 78: fits
 Realtek      | OctoTuner            | OT0001T1      -> ends at byte 63 of 78: fits
 OctoTuner    | DVB-T tuner 1 of 8   | OT-000001-T1  -> TOO LONG
 characters available for the three strings together: 31
 bytes written by rtl_eeprom without -w: 128 of 256 (M24C02 = 256 bytes)

== 8. USB device names and udev patterns (port map of 03_usb_hub.md section 6.1)
 example with the board on bus 1, host port 4 (R = 1-4):
  root hub U301 1-4       leaf A 1-4.1   leaf B 1-4.2
  T1  device 1-4.1.1  interface 1-4.1.1:1.0  devpath 4.1.1  udev ENV{ID_PATH}=="*-usb-0:*.1.1"
  T2  device 1-4.1.2  interface 1-4.1.2:1.0  devpath 4.1.2  udev ENV{ID_PATH}=="*-usb-0:*.1.2"
  T3  device 1-4.1.3  interface 1-4.1.3:1.0  devpath 4.1.3  udev ENV{ID_PATH}=="*-usb-0:*.1.3"
  T4  device 1-4.1.4  interface 1-4.1.4:1.0  devpath 4.1.4  udev ENV{ID_PATH}=="*-usb-0:*.1.4"
  T5  device 1-4.2.1  interface 1-4.2.1:1.0  devpath 4.2.1  udev ENV{ID_PATH}=="*-usb-0:*.2.1"
  T6  device 1-4.2.2  interface 1-4.2.2:1.0  devpath 4.2.2  udev ENV{ID_PATH}=="*-usb-0:*.2.2"
  T7  device 1-4.2.3  interface 1-4.2.3:1.0  devpath 4.2.3  udev ENV{ID_PATH}=="*-usb-0:*.2.3"
  T8  device 1-4.2.4  interface 1-4.2.4:1.0  devpath 4.2.4  udev ENV{ID_PATH}=="*-usb-0:*.2.4"
 hub tiers: host root hub (1) + U301 (2) + leaf (3) -> tuner on tier 4 of 7; hub.c refuses hubs at level 6 (MAX_TOPO_LEVEL)

== 9. Memory limits outside the DVB driver
 librtlsdr (SDR mode only): 15 x 262144 bytes = 3.75 MB per device; usbfs_memory_mb default 16 -> 4 devices; 8 devices need 30.0 MB
 DVB adapters: 8 per board; DVB_MAX_ADAPTERS default 16 (8 before v4.10) -> 2 boards (1 before v4.10) if nothing else uses DVB

== 10. Device-side stream buffer (RTL2832U datasheet rev 1.4 Table 34: EPA FIFO size in 188-byte blocks, valid 1..10)
 value written by the driver: 0x14 -> documented field [3:0] = 4 blocks, undocumented bit 4 = 1
 mode (8 MHz)                         512B pkt/s  4 blk 752 B 10 blk 1880B 20 blk 3760B pkt/uframe
 64-QAM 7/8 1/32 (standard maximum)         7732      0.19 ms      0.47 ms      0.95 ms       0.97
 64-QAM 3/4 1/8                             6075      0.24 ms      0.60 ms      1.21 ms       0.76
 64-QAM 2/3 1/32                            5891      0.25 ms      0.62 ms      1.25 ms       0.74
 64-QAM 2/3 1/4                             4860      0.30 ms      0.76 ms      1.51 ms       0.61
 16-QAM 2/3 1/4                             3240      0.45 ms      1.13 ms      2.27 ms       0.40
 one microframe = 0.125 ms. 8 tuners need per microframe: 7.73, 6.07, 5.89, 4.86, 3.24 packets (capacity 11..13, 03_usb_hub.md 4.3)
 SDR-mode reference points on the same endpoint: 2.4 MS/s = 1.17, 2.56 MS/s = 1.25, 3.2 MS/s = 1.56 packets per microframe per device
 five receivers at 2.56 MS/s (vendor-stated working point of a commercial 5-tuner board): 25.6 MB/s = 6.25 packets per microframe
 this board: 24.1 MB/s at 64-QAM 2/3 1/32, 31.7 MB/s at the standard maximum

== 11. Sensitivity estimate  P = -174 dBm/Hz + 10 log10(B) + NF + C/N + IL   (B = occupied 7.61 MHz)
 thermal noise in 7.61 MHz: -105.2 dBm; implementation loss assumed 2.5 dB; 75 ohm: dBuV = dBm + 108.75
  bare R820T, NF 3.5 dB          16-QAM 2/3: -88.1 dBm (20.7 dBuV)  64-QAM 2/3: -82.7 dBm (26.1 dBuV)  64-QAM 3/4: -81.2 dBm (27.6 dBuV)  64-QAM 7/8: -79.1 dBm (29.7 dBuV)
  board best, NF 1.9 dB          16-QAM 2/3: -89.7 dBm (19.1 dBuV)  64-QAM 2/3: -84.3 dBm (24.5 dBuV)  64-QAM 3/4: -82.8 dBm (26.0 dBuV)  64-QAM 7/8: -80.7 dBm (28.1 dBuV)
  board worst, NF 3.3 dB         16-QAM 2/3: -88.3 dBm (20.5 dBuV)  64-QAM 2/3: -82.9 dBm (25.9 dBuV)  64-QAM 3/4: -81.4 dBm (27.4 dBuV)  64-QAM 7/8: -79.3 dBm (29.5 dBuV)
  typical consumer spec, NF 7 dB 16-QAM 2/3: -84.6 dBm (24.2 dBuV)  64-QAM 2/3: -79.2 dBm (29.6 dBuV)  64-QAM 3/4: -77.7 dBm (31.1 dBuV)  64-QAM 7/8: -75.6 dBm (33.2 dBuV)
```

## Appendix C - how the sources were fetched

```
B=https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git
curl -s "$B/plain/drivers/media/usb/dvb-usb-v2/rtl28xxu.c?h=v6.12"      # 2013 lines
curl -s "$B/plain/drivers/media/usb/dvb-usb-v2/dvb_usb_core.c?h=v6.12"  # 1126 lines
curl -s "$B/plain/drivers/media/usb/dvb-usb-v2/usb_urb.c?h=v6.12"       #  353 lines
curl -s "$B/plain/drivers/media/dvb-frontends/rtl2832.c?h=v6.12"        # 1148 lines
curl -s "$B/plain/drivers/media/dvb-frontends/rtl2832_priv.h?h=v6.12"   #  415 lines
curl -s "$B/plain/drivers/media/tuners/r820t.c?h=v6.12"                 # 2406 lines
curl -s "$B/plain/drivers/media/dvb-core/dvbdev.c?h=v6.12"
curl -s "$B/plain/drivers/media/dvb-core/dvb_frontend.c?h=v6.12"
curl -s "$B/plain/drivers/usb/core/{usb.c,driver.c,hub.c,port.c,generic.c,sysfs.c,devio.c}?h=v6.12"
curl -s "$B/plain/drivers/usb/host/{xhci.c,xhci-pci.c}?h=v6.12"
curl -s "$B/patch/?id=<full hash>"                                      # commit messages
curl -s "https://cgit.osmocom.org/rtl-sdr/plain/src/rtl_eeprom.c"       # and librtlsdr.c, rtl-sdr.rules
curl -s "https://sources.debian.org/data/main/r/rtl-sdr/2.0.2-2/debian/README.Debian"
curl -s "https://sources.debian.org/data/main/v/v4l-utils/1.30.1-1/utils/dvb/dvbv5-zap.c"
```

SHA-256 of the three main driver files as fetched (v6.12):

```
46d27486aa8e14966ad0b4e8ef47378ec6966c33cb624dd79ecd2c51eca9414c  rtl28xxu.c
2f2cfefd913c0c249bf69767c3c149d3f7b26101d4b13eff14b028e7db94fecc  rtl2832.c
f93efa07de6ff2807aa6e4ea04fcd6608bac62f898306da0b6a3e46fc1bf58e1  r820t.c
```

Full commit hashes cited as KLOG: 46cf7074828e148bdc9112d0f81bab2dfcbefe62,
4c7cad4bbf718e73a49e236e2b79489f1ee83810, 734fd634a67e51cb58331d552ba410f8b4cc0049,
d18ca5b7ceca0e9674cb4bb2ed476b0fcbb23ba2, 6f5129e251aeec71f8928ae0668d508454fa8aff,
3da3ee3f0d50d4019628081918515e05bde51792, 3c53776e29f81719efcf8f7a6e30cdf753bee94d.
Short hashes 90866b3a8011 and d15121be7485 are from the cgit log listing only.

## Appendix D - catalogue line (`tools/jlc.py`, 2026-12-01)

```
$ python3 tools/jlc.py -n 5 M24C02-WMN6TP
C7562 | M24C02-WMN6TP | STMicroelectronics | SOIC-8 | expand pref=True | stock=219894 | $0.1249 | - | -40℃~+85℃ 2.5V~5.5V 200 Years 2Kbit 4,000,000 Cycles 400kHz 5ms I2C SOIC-8 EEPROM ROHS | https://www.lcsc.com/datasheet/lcsc_datasheet_1809061818_STMicroelectronics-M24C02-WMN6TP_C7562.pdf
```

This subsystem adds no parts of its own. The EEPROM is TC's part U3; the line is repeated because
section 2.3 and requirement HR-10 are about it.
