# Using SimpleVNA

[Deutsch](../ANLEITUNG.md)

## 1. Connect

Switch the device on, connect it by USB, start SimpleVNA PC. At the bottom left it says **"Device connected"**.

## 2. Calibrate

Without calibration the values are only rough hints. Open the page **Calibrate** and follow the steps:

| Step | On PORT 1 |
|---|---|
| 1 | OPEN |
| 2 | SHORT |
| 3 | DUMMY LOAD (50 ohm) |

For filters and through measurements two more steps with PORT 2 follow. Calibrate again when you change cables or
adapters on the ports.

**Choosing a calibration set (advanced):** At the bottom of the **Calibrate** page there is the choice **Calibration set**.
Normally it stays on "The supplied set (ideal values)", which suits shortwave and most cases. If you have a
calibration set with a data sheet, choose it there (for example the Zeenko kits ZKVC06, ZKVC09, ZKBC08S, female or
male). The program then calculates with the exact values of the parts, for example stray capacitance of the open,
inductance of the short, delay and loss. This pays off mainly at high frequencies. If you change the set, already measured
calibration values are recalculated; you do not have to calibrate again. The values come from the published
data sheets of Zeenko (zeenko.tech). Enter your own values under **Own values of the calibration parts**.
The choice exists only when SimpleVNA calibrates itself (for example LiteVNA 64). Devices that calibrate inside the device (for example
NanoVNA-H4) use their own values; the choice is missing there.

## 3. Check antenna

Disconnect the radio, antenna cable to PORT 1, click a band, **Measure**. On the right you get the verdict and what you can
do. With **Remember curve** you compare before and after.

![Antenna](../bilder/en/antenne.png)

## 4. Check cable

One end to PORT 1, leave the other open, choose the cable type, **Measure**. The length is only right with the
correct cable type.

![Cable](../bilder/en/kabel.png)

## 5. Filter and through

Input of the device under test to PORT 1, output to PORT 2. Calibrate beforehand with both ports.

**Note on accuracy for through, filter and choke:** The LiteVNA has a directional coupler only at PORT 1 and does not measure S22. It therefore cannot fully remove standing waves between cable and device under test. With low-loss cables the attenuation (S21) can ripple by a few tenths of a dB, especially when the cable length changes. Remedy: a **6 dB attenuator** on the measuring cable, and do not move the cable after calibration. Warmth also affects the measurement (drift): let the device warm up briefly first.

## 6. Wizards
Click "Wizards" on the left and choose the topic. Each wizard explains what it is about, what you need and how to connect. Then "Measure": you get a verdict, the important values and what you can do.

- Choke, loss in a transformer and trap circuit need a calibration with PORT 2.
- Antennas: "To the antenna diary" saves the measurement. At the next measurement the old curve appears for comparison.
- "Report as PDF" saves result, values and diagram.
- "♪ Tune with beep" (on "Check antenna" and in the antenna wizards): the higher the tone, the better the SWR.
  On "Check antenna" first click the band and, if you like, enter the desired frequency; otherwise it measures at the band centre. The tone comes from the PC, so speakers on.

More wizards for components and filters:
- **Check a choke or coil in series:** enter the frequency, part between PORT 1 and PORT 2: you get blocking in dB, inductance and self-resonance.
- **Remove the feed line:** measure the antenna at the cable end instead of at the device. Choose cable type and length, enter the frequency: you get SWR and impedance of the antenna itself.
- **Check an attenuator** and **antenna diplexer:** attenuation and pass in dB; for the diplexer pass and stop bands.
- **Check a crystal:** series and parallel resonance, loss resistance and Q as estimates.

## 7. Calculate T2LT
Under "Wizards" → "Calculate T2LT" enter frequency, cable, winding tube and feed line. All dimensions are starting values: cut a little longer, hang it as it will be in use and trim it with the "T2LT" wizard.

## 7a. Calculate delta loop
Under "Wizards" → "Calculate delta loop" choose frequency, shape of the triangle and feed point. You get perimeter, side lengths, feed point, polarisation, the expected resistance and the quarter-wave piece of 75 Ω cable that matches it to 50 Ω. The page explains the basics first. The dimensions are starting values: cut with 5 percent extra and trim with the "Delta loop" wizard at the feed point. Without matching, an SWR of 2 to 2.7 is normal for this antenna.

## 8. Send feedback
Click **✉ Send feedback** at the bottom left, choose the kind, write, **Send**. Name and e-mail are
optional; without an e-mail no answer can come. You do not need a mail program.

## 9. Set up the device (LiteVNA 64 with SimpleVNA firmware)
On the left under **Settings → Set up device**. The page appears only when a suitable device is connected. After a warning you can set colour scheme, brightness, power, screen, jog wheel, reference resistance, ITU region and the notation of return loss on the PC, set the clock to PC time and define the device's **Own range**. In the box "SD card in the device" you tidy up (only pictures and measurement files), see the calibrations and back up the firmware. "Experts: cannot be undone" formats the card or deletes settings and calibrations in the device. The firmware stays; it is not a reset to the delivery state.

## 10. Change firmware
Under **Firmware & Updates** the firmware library shows all versions: SimpleVNA (online and supplied), DipStick (after "Search DipStick versions") and your own files. Select a row, **Flash selected firmware**. Beforehand the program backs up the firmware currently running in the device into the library (for SimpleVNA from V2.0), so you can always go back. Third-party firmware is always marked as such. Only for the LiteVNA 64.

## More

**Expert** offers more quantities and markers, **Understand** explains the terms. Every measuring page has
**"What is happening here?"** at the top right.

## Language

The two flags at the top right switch between German and English. The program starts in German on a German system and otherwise in English; your choice is kept and the program restarts for it.

*The pictures show sample data.*
