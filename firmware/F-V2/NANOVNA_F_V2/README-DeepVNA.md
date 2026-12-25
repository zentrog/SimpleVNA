# DipStick for the DeepVNA 101 (experimental)

DipStick as its own firmware for Deepelec's **DeepVNA 101, hardware 3.2** (4.3" screen,
10 kHz to 1.5 GHz, rotary knob). It is built from the NanoVNA-F V2 port in this folder:
the same DipStick screens, calibration and analyzer, with a new signal-source and receiver
driver (`rf_deepvna.c`) and the DeepVNA's screen panels, knob and backlight in `hw.c`.

It is separate from the project's build for the original NanoVNA-F (`../NANOVNA_F`, `DT_F1`),
which also targets this unit. This one was written for hardware 3.2 only: the rotary knob
(on an interrupt), the 1/11 battery divider and its PA15 switch, the backlight, the stock
screen register sets, and coverage to 1.5 GHz. Setting `DEEPVNA=1` changes nothing in any other
build: the F V2, Rev.C, F V3 and NanoVNA-F files build byte for byte as without it.

**Status: V0.2.3, on DipStick's F V2 V0.17 code (full-height screen, typed TARGET, SWR Chart on
the main menu, ADS-B bands).** V0.1.2 ran on one real unit (screen ID LCD000700): boots with the
ports at the top, touch and knob work, calibration saves, the battery gauge reads right, and HF,
VHF and UHF measure as expected. V0.2 adds the newer DipStick screens and corrects the sample
rate to 48 kHz (the crystal is 12.288 MHz, not 12 MHz); V0.2.1 lets at most two knob clicks wait,
as the DT_F1 test 6 build does, and V0.2.2 at most one, as test 7 does (owners saw two steps carry on).
V0.2.3 moves DipStick's settings off the stock firmware's calibration slots and takes most of
SP6VWN's RF Reliability Review 1 (see below). These have run in the emulator, not yet on the unit. Other screen panels (IDs other than 00 07 00) have not been tried.

It was written from the published NanoVNA-F source
(flyoob/NanoVNA-F, GPL) and from what Deepelec's stock firmware 1.0.5 sends to the chips,
recorded by running that firmware in an emulator. No Deepelec code is included: only register
values. The DipStick build itself was then run in the same emulator with models of the
DeepVNA's chips:

- it starts, draws the main menu, and sweeps;
- its Si5351 settings give the same frequencies, drive levels and codec gains as the stock
  firmware in every band (fundamental to 280 MHz, then 3rd/5th, 5th/7th and 7th/9th harmonics);
- its codec set-up is the stock firmware's, write for write, plus the reflection input;
- its screen set-up for the first panel is the stock firmware's;
- fed synthetic 6 kHz receiver signals, it measures the reflection exactly, and a full
  OPEN / SHORT / LOAD calibration through the menus saves to flash and gives the expected SWR and
  impedance in Antenna Check;
- the stack peaked under 1 KB, with 11.8 KB free.

An emulator is not the hardware, so expect rough edges.

## Install, and go back

The DeepVNA's built-in updater is never touched, so you can always go back.

**Before you start**, keep Deepelec's firmware for your unit: the folder
`DeepVNA_101_APP_v1.0.5_for_HW3.2` from Deepelec's download (update.bin, HZKS1212.hz,
HZKT1212.hz, callsign.txt). That folder is your way back.

1. Rename `DeepVNA-101_DipStick-V0.2.3.bin` to **`update.bin`** (check that it doesn't become
   `update.bin.bin`).
2. Switch the DeepVNA **off**. Hold the **knob pressed in**, switch on, with the USB cable plugged
   into the computer. A drive appears on the computer.
3. Copy `update.bin` onto the drive (replace the old one). Wait a few seconds, eject the drive.
4. Switch off and on. DipStick starts: first it asks for a touch calibration (three crosses);
   pressing the knob skips it.

**To go back to the stock firmware:** do the same with every file from
`DeepVNA_101_APP_v1.0.5_for_HW3.2` (Deepelec's readme says to copy them all).

## What to check first, and report

1. **The start screen.** It shows "Experimental build for the DeepVNA 101". A red line saying
   the signal source or the receiver codec does not answer is important to report.
   "Unexpected clock crystal" means the board's crystal is not the 12.288 MHz this port expects.
2. **The screen ID**: Settings → About shows `LCD` and six digits. The DeepVNA has three
   possible panels; only the first was checked against the stock firmware in detail.
3. **Which way up.** The picture should be upright with the SMA ports at the top. If it is
   upside down, Settings → Screen → Flipped (touch and the knob follow).
4. **The knob.** One click should move one row. If it moves the wrong way, Settings →
   Jog direction. If it takes two clicks per row, or skips, please report it.
5. **A measurement.** Calibrate HF ALL with the kit's OPEN, SHORT and LOAD, then Antenna Check
   with the LOAD fitted: SWR near 1.0. Then fit something with known reactance (a capacitor,
   or a few metres of open coax, which looks capacitive at low frequencies). **If inductive and
   capacitive come out swapped, say so**: that sign could not be checked without hardware.
6. Bands above 280 MHz use Si5351 harmonics, as the stock firmware does, so they are weaker
   and noisier, the same as on the stock firmware.

## V0.2.3: flash layout and SP6VWN's reliability review

**Calibrate again after installing V0.2.3.** V0.2.2 and earlier kept DipStick's settings at
0x08070000, which is where the stock firmware 1.0.5 keeps its calibration slots 5 to 7 (found by
SP6VWN: stock uses 0x08060800 + slot × 16 KB for seven slots, and a bulk erase up to 0x0807C800).
A stock calibration saved in slots 5 to 7 is lost once an earlier DipStick has run; going back to
stock does not bring it back. From V0.2.3 nothing of DipStick's is written at 0x08060000 or above.

From SP6VWN's RF Reliability Review 1 (RC1), for the DeepVNA build only:
- A calibration is saved through a journal (CRC32, commit word written last, replayed at start-up),
  so switching off during a save cannot leave a half-written calibration.
- A cancelled or failed calibration puts the previous one back; a standard only counts once its
  sweep succeeded, and the solution is checked at every point before it is used.
- Failed or non-finite readings are not shown as results (RF ERROR in Cable Check, Multi-band Scan
  and Coax Test); an ideal OPEN reads infinite, not 0.
- Every I2C write to the Si5351 and the codec is checked, and both are set up again after a failure;
  a receiver that stops is restarted.

Not taken yet: RC1's Si5351 status reads (start-up wait and PLL lock check around each reading).
They need trying on a unit first, since some DeepVNAs carry an MS5351 and the PLLs run past their
rating in the harmonic bands.

## Not done yet

USB, PORT 2 (S21), the buzzer, the clock (RTC), and the stock firmware's fonts and settings
(DipStick keeps its own at 0x08053000 to 0x08060000, below the stock area).

## Hardware notes (HW3.2)

| Part | What it is |
|---|---|
| Processor | STM32F1-style peripherals, 512 KB flash, 12.288 MHz crystal, run at 73.728 MHz (x6, as stock). 64 KB RAM assumed |
| Flash layout | bootloader 0x08000000 (64 KB); application 0x08010000 (up to 268 KB); DipStick settings 0x08053000 (44 KB) and calibration journal 0x0805E000 (8 KB); stock settings 0x08060000 and seven 16 KB calibration slots from 0x08060800, never written by DipStick |
| Screen | 480 x 800 IPS, FSMC NE1 16-bit, RS = A16, reset PD13. Three panels, told apart after a reset: read 0x0A = 8 → 8-bit-command panel; else read 0x3A00 = 0x77 → second NT35510-type set; else the first |
| Backlight | PA2, timer 2 channel 3 PWM, 200 Hz |
| Knob | A PC7, B PC9 (pull-ups), push PC8 (pull-down, pressed = high) |
| Touch | XPT2046 type: SCK PB3, MISO PB4, MOSI PB5, CS PD6 (as F V2) |
| SPI flash (update drive) | CS PE1, shares the touch wires |
| Battery | PC0, ADC channel 10, through a divider of about 1/11.1 (the stock firmware's scale) |
| I2C (bit-banged) | SCL PB8, SDA PB9: Si5351 (0x60, 26 MHz) and TLV320AIC3204 codec (0x18) |
| Codec | reset PB11; I2S2, processor is master: WS PB12, CK PB13, SD PB15, MCK PC6 (12.288 MHz); 48 kHz, left = reference (IN2), right = reflection (IN3) |
| Si5351 | CLK0 = local oscillator (f + 6 kHz), CLK1 = test signal |
| Other outputs | PA15 high switches the battery divider on (as stock; found by the DipStick project, issue #52). PB0 high, PB1 low, PC5 low (as stock; purpose unknown), PA8 = LED, PD12 = timer 4 channel 1 (probably the buzzer), PC10 = USB pull-up |

## Building

    make DEEPVNA=1      -> build/DeepVNA-101_DipStick-V0.2.3.bin

GPL v3 or later, same as NanoVNA-D.
