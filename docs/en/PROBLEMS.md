# When something does not work

[Deutsch](../PROBLEME.md)

## Connecting

| What you see | What you can do |
|---|---|
| "No device" or "No LiteVNA found" | Switch the device on. Use a **data cable**; many cables only charge. Try another USB port, then **Reconnect**. |
| "The port is busy" | Close NanoVNA-Saver or other VNA programs, then **Reconnect**. |

## Calibration

| What you see | What it means |
|---|---|
| "Calibration saved" | No device is connected. When you connect, the program checks whether it belongs to this device. |
| "Calibrated, device unknown" | The calibration comes from a version before 1.4 or from a file without a device number. Calibrate once more. |
| "Different VNA detected" | Every VNA needs its own calibration. If one already exists for this device, it is loaded. |
| "Not calibrated for this range" | The chosen range lies outside the calibration. Calibrate the suitable range again. |
| "The through is not calibrated" | Calibrate again with the variant for PORT 2. |

## Measuring

| What you see | What you can do |
|---|---|
| "Measurement error on the device at …" | Measure again and check the connectors. If it is always at the same frequency, please report it. |
| "Signal weak or disturbed" | Check connectors and cable, read the curve there with care. |
| Implausible values | Calibrate again, keep the order OPEN, SHORT, DUMMY LOAD. |

## Flashing firmware

Normally the program does everything itself. Only when it asks you to:

1. Switch the device off.
2. Hold the multifunction button pressed and switch on. The screen stays black.
3. If the program still does not find the device: change data cable and USB port and try again.

If nothing helps: **✉ Send feedback** in the program (or [report a bug](../../../../issues)) with program version, firmware version (page **Firmware &
Updates**), hardware revision of the device and the exact wording of the message.
