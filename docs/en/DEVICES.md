# Which device with which firmware? (as of 20.12.2026)

[Deutsch](../GERAETE.md)

How to read this:
- **Tested** = tried by us on a real device (with date and firmware version).
- **Works according to feedback** = a user reported that it works for them; not re-checked by us. Only what was reported with device, firmware version and program version is listed.
- **Beta** = built in, but confirmed neither by us nor by anyone else.
- **Does not work** = known not to work.

Confirmations arrive through "Send feedback" in the program, which attaches device, firmware and version automatically.

| Device | Firmware | Measuring with SimpleVNA | Limitations | Own SimpleVNA firmware |
|---|---|---|---|---|
| **Zeenko LiteVNA 64** | Factory 1.3.07 and 1.2; DipStick 2.0; SimpleVNA V2.3 | **Tested**, full scope (calibrate, antenna, cable, S21, screenshot, battery) | Factory 1.4.10 does not start on board 64-0.3.1 | **Yes**, with firmware library, backup before flashing and way back in the program |
| **Zeenko LiteVNA 67** | as 64 (cannot be told apart) | Beta. A user confirmed: detected, sweep up to 6 GHz and calibration work | The program cannot tell 64 and 67 apart with certainty | **No**, firmware function locked |
| **Zeenko LiteVNA 62** (2.8 inch screen) | as 64 (cannot be told apart) | Beta | The program cannot tell 62, 64 and 67 apart with certainty | **No**, firmware function locked |
| **NanoVNA V2 / V2.2 (SAA2, SAA2N)** | NanoRFE or DiSlord (major version 1) | Beta. Detected reliably via the device registers, measures via the PC (SimpleVNA calibrates), range limited to 50 kHz to 3 GHz | No battery indicator; screenshot only with DiSlord firmware; measurement up to 201 points per section | **No**, firmware function locked (would make the device unusable) |
| **NanoVNA V2_2 / SAA-2N with DipStick** (ukbodypilot, 4"; 2.8" version by miertink) | V2-0.9 (based on DT-1.17) | Beta. The firmware keeps the V2 protocol and reports as a V2 (major version 1, board 2), so it is detected as a NanoVNA V2 and measures via the PC | as V2 | **No**, locked (way back and update through the project's own V2 bootloader) |
| **Zeenko SAA-2 with SAA2-DipStick** (HJ4JCV, 1.0.0) | 1.0.0 | **Does not work**: this firmware has no USB interface to the PC yet (planned according to the project) | – | **No** |
| **NanoVNA V2 Plus** | as V2 | Beta, up to 3 GHz | as V2 | **No**, locked |
| **NanoVNA V2 Plus4 / Plus4 Pro** | as V2 | Beta, up to 4.4 GHz | as V2 | **No**, locked |
| **LiteVNA 64 with DipStick firmware** (eriksalo) | V0.1 | Detected, measures on the device only, no PC operation | Sign of the reactance uncertain there | Return to SimpleVNA possible (bootloader) |
| **NanoVNA-H4** | Original 1.2.27, DipStick DT-1.17, SimpleVNA H4 1.0, 1.1 | **Tested** (Windows; Linux only console and backup) | SimpleVNA calibrates itself on the PC (raw values with `cal off`), 1 to 1500 MHz in one pass, also PORT 2/S21 and test station at the cable end | **Yes, but reduced** (German, with mandatory backup). Because of the protected factory calibration area only part of DipStick is included; the ca. 200 NanoVNA-D expert menus stay English and special functions are left out. For the full scope use DipStick or the original firmware (backup beforehand) |
| **Sysjoint SV4401A** | 0.5.9 and 0.7.6 (recommended) | **Tested** on Windows (SWR, cable, S21, components, filters, guided calibration, 0.05–4400 MHz, up to 1001 points); on Linux (x86_64) detection and measuring | Calibration is in the device, outside the calibrated range wrong values; no screenshot, no battery indicator; after a firmware update the calibration is gone | **No** (manufacturer firmware, no source) |
| **NanoVNA-F V2** | Original | Beta. Detected reliably via "info", range limited to 50 kHz to 3 GHz | Calibration in the device | **No** |
| **NanoVNA-F** (original, BH5HNU) | flyoob up to 0.2.1 | Beta. Detection via "info", range up to 1.5 GHz, 101 points per section | Calibration in the device | **No** |
| **NanoVNA-F V3** (Sysjoint) | Manufacturer | Beta. Detection via "info", range 1 MHz to 6 GHz, up to 801 points | Calibration in the device | **No** |
| **Sysjoint SV6301A** | Manufacturer (0.7.x) | Beta. Detection via "info", range 1 MHz to 6.3 GHz, up to 1001 points | Calibration in the device | **No** |
| **NanoVNA-F V2 with DipStick** (Rev.C and Rev.D) | up to 0.17: no USB. From 0.18-test1 (17.12.2026): USB console | 0.17 and older: **does not work**. 0.18-test: Beta; reports as "NanoVNA-F_V2" and is detected as F V2, measuring via `scan` with up to 1024 points | Calibration in the device; outside the calibrated range `scan` returns uncorrected values without saying so. S21 "experimental" according to DipStick | **No** |
| **NanoVNA-F V2 with SimpleVNA firmware** (Rev. D, board marked "REV:D4": file V0.2; Rev. C: its own file V0.3, the Rev. D file does not run on Rev. C) | V0.2 (test, Rev. D); V0.3 (test, Rev. C: measurements not checked on a real unit, the Rev. C build has only run in a processor emulation) | Beta. Reports itself over USB as "NanoVNA-F_V2" with "SimpleVNA" in `info`; SimpleVNA calibrates on the PC (raw values, `cal off`), 50 kHz to 3 GHz, S11 and S21 | On the unit the SimpleVNA screens as on the LiteVNA 64 (German and English, own calibration per range and band); no SD card, no clock. Bands above 3 GHz are locked | Installing without the program: rename the file to `update.bin`, switch the unit on holding the middle key, copy the file to the drive that appears (the same on Windows, Linux, Raspberry Pi and Mac). If the SimpleVNA firmware is already running, the program installs new versions over USB without a key (choose the file, about a minute; the same on Windows, Linux, Raspberry Pi and Mac). The first time from the maker's firmware only with the middle key. **Download the device's original firmware yourself from the maker's source beforehand and keep it**: SimpleVNA cannot back up the maker's firmware, and with that file (in the program "choose file and install") you can go back |
| **NanoVNA-H, NanoVNA (text protocol)** | various | Beta | Calibration in the device | **No** |

**NanoVNA-H4, generator chip:** The label on the back shows the "HW version". No suffix means the clock chip is a Si5351, "_MS" (for example 4.3_MS) an MS5351, "_ZK" (for example 4.4_ZK) an SWC5351. The SimpleVNA firmware has to match the chip, otherwise it reads wrong above 300 MHz. The PC program sets it by itself during calibration (OPEN step) and tells you what it chose; the same on Windows, Linux, Raspberry Pi and Mac. On the device you can also choose it by hand under Settings, Generator chip.

Platforms: measuring works on Windows, Linux, Raspberry Pi 4/5 (64 bit, beta) and Mac (beta). dfu-util (for backing up and flashing the H4 firmware) is part of every package and does not have to be installed (Windows, Linux, Raspberry Pi and Mac).

Your device is missing or you have other firmware? Report it through "Send feedback" with device and firmware version.
