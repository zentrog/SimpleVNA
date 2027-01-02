# SimpleVNA

[Deutsch](README.md)

## Measure. Understand. Done.

*SimpleVNA was called "Easy-VNA" up to version 1.10. The name was changed to avoid confusion with another project.*

There is a VNA on your desk, it can do an incredible amount, and in the end you only look at the SWR. Sound familiar?

SimpleVNA turns that around. You click what you want to know and get an answer instead of just a curve:

- **Does my antenna fit?** And if not: longer or shorter?
- **Is the cable still intact?** And if not: roughly where is the fault?
- **Tune without looking:** the higher the beep, the better.
- **Build it yourself:** wizards lead you through dipole, balun, common-mode choke and more.

Ham, CB operator, tinkerer or just curious: you need no prior knowledge. And if you have some, there is the expert mode.

**The program speaks German and English.** The two flags at the top right switch the language; On a German system it starts in German, otherwise in English. At present the menus on the device itself are German.

**Runs today with the LiteVNA 64.** More VNAs are built in as far as technically possible; own firmware exists for the LiteVNA 64, the NanoVNA-H4 and the NanoVNA-F V2 (Beta). Devices without a USB measuring protocol, for example the NanoVNA-F V2 with DipStick up to 0.17, cannot be connected. See the [device list](docs/en/DEVICES.md).

![Check antenna](docs/bilder/en/antenne.png)
*The pictures show sample data.*

> **A version of its own by DO1ANB.** The SimpleVNA firmware grew out of the work of DipStick (modelled on its version 1.6) and has since gone its own ways. The project does not come from the DipStick team. Please send questions and bugs to
> DO1ANB, not to the originals.

## Download

**[➡ Latest version (downloads)](../../releases/latest)**: at the very bottom under *Assets* choose the file for your system:

| Your system | Download this file | Instructions |
|---|---|---|
| **Windows** 10/11, also 7/8 (Classic, beta) | `SimpleVNA-Setup-….exe`, download and start | [Windows](docs/en/INSTALLATION.md#program-windows-64-bit) |
| **Linux** (PC, 64 bit) | `SimpleVNA-….-Linux-x86_64.tar.gz` | [Linux](docs/en/INSTALLATION.md#program-linux-64-bit--beta) |
| **Raspberry Pi** 4/5 (64 bit, beta) | `SimpleVNA-….-Linux-aarch64.tar.gz` | [Raspberry Pi](docs/en/INSTALLATION.md#program-raspberry-pi--beta) |
| **Mac** (Apple silicon, beta) | `SimpleVNA-….-macOS-arm64.zip` | [Mac](docs/en/INSTALLATION.md#program-macos--beta) |
| Firmware for the LiteVNA 64 | `SimpleVNA_LiteVNA64-V….bin` (only for the **LiteVNA 64**, not for the 67) | [Firmware](docs/en/INSTALLATION.md#firmware-onto-the-device) |
| Firmware for the NanoVNA-F V2 (Beta) | `SimpleVNA_FV2-V….bin` (only for the **NanoVNA-F V2**; also bundled with the program) | [Devices](docs/en/DEVICES.md) |

The other files there are for updating and for licence obligations. You do not need them to use the program.

**Virus warning possible:** the program is not signed yet. [What to do then](docs/en/INSTALLATION.md#virus-warning).

## What the program can do

- **Check antenna:** click a band, measure, verdict in plain words with a hint what to do
- **Check cable:** length and fault location
- **Filter and through:** attenuation and cut-off frequencies
- **Guided calibration** with a check for swapped calibration parts, **up to 6 GHz** in any range (on the device itself fixed ranges up to 3 GHz)
- **Expert:** many quantities, markers, Touchstone files
- **Fits your device:** pages and functions that only some devices with certain firmware support (for example call sign, SD card, output power) only appear when the matching device is connected.
- **Voluntary, anonymous feedback** (device model, firmware, result of connecting, calibrating and flashing; no names, no serial number, no measurement curves): pre-selected but can be switched off at first start or in the installer, and changed any time under "About SimpleVNA". See the [privacy policy](docs/DATENSCHUTZ.md) (German; the program shows it in English too).
- **Flash firmware** directly from the program, with a firmware library (SimpleVNA, DipStick, own files, backup before every change; LiteVNA 64, NanoVNA-H4 and NanoVNA-F V2). Firmware from other developers (DipStick, DiSlord, hugen79) can be searched and installed, but is not our responsibility
- **Set up the device on the PC** (LiteVNA 64 with SimpleVNA firmware): colours, brightness, own range, SD card, clock
- **Notice of new versions** of program and firmware, can be switched off
- **Send feedback** directly from the program, without a mail program ([what is transmitted](server/README.md))

**Wizards** lead step by step through antennas, common-mode chokes, balun and unun, cables, bridges and components, with a connection picture and a verdict in plain words. Plus Moxon calculator, antenna diary, PDF report and tuning with a beep. The "Components" page checks coils, capacitors and resistors (with test-station calibration at the test lead). Pictures, measurement data and reports are saved by default in "Documents/SimpleVNA" (changeable under "Appearance").

**T2LT configurator:** dimensions, air coil, cable needed and loss for the coax dipole.

**Delta loop calculator:** perimeter, sides, feed point (horizontal or vertical), resistance and matching with a 75 Ω quarter-wave piece.

## Manuals

| | |
|---|---|
| [Installing](docs/en/INSTALLATION.md) | program and firmware |
| [Using](docs/en/USAGE.md) | calibrate and measure |
| [When something does not work](docs/en/PROBLEMS.md) | common cases |
| [Which device?](docs/en/DEVICES.md) | supported devices |
| [Disclaimer](docs/en/DISCLAIMER.md) | |
| [Changes](CHANGELOG.md) | what changed in each version (German) |

## Please read first

- Each firmware file is **only for its device** (LiteVNA 64, NanoVNA-H4 or NanoVNA-F V2). On other devices it can cause damage; the program blocks what does not fit the connected device.
- Going back to the **factory firmware** works through the bootloader, but **not every original version starts on
  every device**: 1.4.10 stays dark on our 64-0.3.1, an older one runs ([finding](docs/FIRMWARE-BEFUND.md), German).
- Experimental software **without warranty**.
- Before every antenna measurement disconnect the radio. **Never transmit into the VNA.**

## Where this comes from

SimpleVNA is an edited and extended version of free software. Without this work it would not exist:

- Firmware: [LiteVNA64-DipStick](https://github.com/eriksalo/LiteVNA64-DipStick) by Erik Salo, which includes
  [NanoVNA-DipStick](https://github.com/HamRadioDude/NanoVNA-DipStick) by HamRadioDude (Dude Tested),
  NanoVNA-D by DiSlord and NanoVNA by edy555; hardware layer AetherVNA
- PC program: device control from [NanoVNA-Saver](https://github.com/NanoVNA-Saver/nanovna-saver)

The original authors have not reviewed this version and do not support it.
**Please report bugs through "Send feedback" in the program or [here](../../issues), not to the originals.**
Details: [HERKUNFT.md](HERKUNFT.md) and [LIZENZEN.md](LIZENZEN.md). Licence: [GPL v3 or later](LICENSE).

Edited by Andreas Bodyn, DO1ANB, simplevna@do1anb.de
