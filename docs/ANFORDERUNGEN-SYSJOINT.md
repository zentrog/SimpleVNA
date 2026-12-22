# SimpleVNA: what we need from the SV4401A / SV6301A (draft for Sysjoint)

SimpleVNA is a free German-language PC program (Windows, Linux x86_64, Raspberry Pi 4+ 64-bit beta, Mac beta). It talks to the device over the documented USB CDC console (VID 0483 / PID 5740). We use documented commands only and do not modify or redistribute the firmware.

## What we use today
- `info` / `version` to identify the device and firmware (0.5.9, 0.7.6).
- Sweep and data readout (frequency range 50 kHz to 4.4 GHz on the SV4401A, up to 1001 points), S11 and S21.
- Calibration slots 0 to 17 (load / save / select) and the guided on-device calibration.

## Our questions and wishes
1. **Active calibration range.** A command (or firmware version) that returns the frequency range the active calibration covers. Outside it the device returns invalid values, and our users cannot see that. Today we only warn them in the program.
2. **Per-model differences.** You told us SV4401A and SV6301A differ only in frequency range. Please confirm that commands, USB IDs, number of points and calibration slots are identical, and give the exact ranges.
3. **Documentation.** A current command reference for the firmware 0.7.x line, including calibration and slot commands and error behaviour.
4. **Two-port calibration.** Which commands and steps (open, short, load, thru, isolation) the device offers for S21 calibration, and how many points and slots it stores per calibration. We want to support future models the same way.
5. **Firmware changes.** A note when a command's behaviour changes between versions, so that we can adapt before users do. Please include the version number of the command reference with every document.

## What we offer
- Test results with real measurements (SWR, cable, filter, S21) and bug reports with reproduction steps.
- German user documentation of your devices, with your name, link and product photo credited as you agreed.
