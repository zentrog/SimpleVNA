# Installing

[Deutsch](../INSTALLATION.md)

## Program (Windows, 64 bit)

1. Download `SimpleVNA-Setup-….exe` from [Releases](../../../../releases/latest).
2. Start it. The program is not signed, so Windows may warn you:
   **More info → Run anyway**.
3. Accept the licence, read the note, choose the target folder. Installing for yourself only needs no administrator rights.
   The installer offers English and German; the program starts in the language of the installer (you can switch any time with the flags at the top right).

To remove it, use "Apps" in the Windows settings.

**Anonymous feedback:** After the licence the installer asks on one page whether SimpleVNA may send anonymous device and program data (box pre-selected and can be unticked; continuing is your consent). On Linux, Raspberry Pi and Mac the same question comes at first start. You can change it any time under "About SimpleVNA", which also shows exactly what would be sent. Details: [privacy policy](../DATENSCHUTZ.md) (German).

## Program (Linux, 64 bit) – beta

1. Download `SimpleVNA-…-Linux-x86_64.tar.gz` from [Releases](../../../../releases/latest).
2. Unpack it, for example to `~/SimpleVNA`:
   `tar xzf SimpleVNA-*-Linux-x86_64.tar.gz -C ~`
3. Set up once: `cd ~/SimpleVNA && sudo ./installieren.sh`
   This installs missing system libraries (Ubuntu/Debian and Fedora), gives you access to the
   LiteVNA 64 and adds an entry to the start menu.
4. Unplug the device once and plug it in again. Start from the start menu or `~/SimpleVNA/SimpleVNA`.

If the program says "LiteVNA found, but no access allowed", step 3 is missing.

Differences to Windows: you download updates yourself from the release page (the program opens it for you), and the
beep for tuning needs `pw-play`, `paplay` or `aplay`, which almost every desktop installation has.
To remove: delete the folder, plus `/etc/udev/rules.d/60-simplevna.rules` and
`/usr/share/applications/simplevna.desktop`.

## Program (Raspberry Pi) – beta

Supported are the **Raspberry Pi 4 and newer with a 64-bit system** (Raspberry Pi OS 64 bit, `uname -m` shows
`aarch64`). **Not supported** are the Pi 3B and 32-bit systems: there is no Qt package for them, and the
interface would be too sluggish on the 3B. Download `SimpleVNA-…-Linux-aarch64.tar.gz`; setup is the same as on Linux.

## Program (macOS) – beta

Download `SimpleVNA-….-macOS-arm64.zip`, unpack it and move SimpleVNA to Applications. The program is not notarised by Apple:
on first start right-click SimpleVNA and choose "Open".

## Virus warning

SimpleVNA is not yet digitally signed and is new. Windows may therefore report "Windows protected your PC"
(then **More info → Run anyway**), and some virus scanners wrongly flag programs built this way.

- Download only from the [release page](../../../../releases/latest).
- Compare the checksum: `Get-FileHash .\SimpleVNA-Setup-<version>.exe` and compare with `SHA256SUMS.txt`.
- Do not switch off your virus protection. If it reports a find, do not install but [report it](../../../../issues).

## Windows 7 and 8 (Classic version, beta)

There is only **one** installer. It detects your Windows version and installs the matching version: the normal one on Windows 10 and 11,
the "Classic" version on **Windows 7 (with Service Pack 1) and Windows 8**. It is built from the same source with the older Python 3.8 and Qt 5.15
that Windows 7 still supports, and brings the needed Windows runtime (Universal CRT) with it. On Windows 7 without Service Pack 1 the installer says
you must install that through Windows Update first. 64 bit only.

To be honest: the Classic version is new. On a Windows 11 computer all pages and tests ran. On a real Windows 7 (SP1, 64 bit, 1024 x 768 screen) with a NanoVNA-H4 connected it also ran: installer windows (with folder choice), start, all pages without cut-off text, connecting, one measurement, switching language German/English.
Windows 7 has no USB driver for the instruments; the installer therefore offers a bundled one and registers its certificate "SimpleVNA USB-Treiber" as trusted (only with your consent and administrator rights; otherwise run `treiber\treiber-installieren.bat` as administrator later). The certificate is still a test certificate.
Not tried on Windows 7: firmware over USB (DFU), calibrating with real calibration parts, screens of 1366 x 768, and Windows scaling above 100 %. Windows 8 and the LiteVNA 64 are not tried either.

## Firmware onto the device

Only for the **Zeenko LiteVNA 64**. You can always go back to the factory firmware via the bootloader
(see the [finding](../FIRMWARE-BEFUND.md), German). On the NanoVNA-H4 this works with the backup the program makes beforehand. For the **NanoVNA-F V2** (Beta) the page “Firmware & Updates” has its own section once the device is connected (details in the [device list](DEVICES.md)); the program backs up the running SimpleVNA firmware but cannot back up the manufacturer's original firmware. Firmware from other developers (DipStick and others) is not our responsibility. All of this applies equally to Windows, Linux, Raspberry Pi and Mac.

1. Charge the battery. Connect the device with a **data cable** by USB and switch it on.
2. In SimpleVNA PC go to **Firmware & Updates**, read the note and tick the box.
3. Click **Flash newest SimpleVNA firmware** and confirm. For another version (older, DipStick, own file) choose it in the **Firmware library** below and click **Flash selected firmware**. The program first backs up the firmware currently running in the device.
4. If SimpleVNA already runs on the device, everything happens by itself. Otherwise the program asks you:
   switch the device off, **hold the multifunction button pressed** and switch on. The screen stays black.
5. While writing, do not unplug or switch off. Afterwards the device restarts.

![Firmware & Updates](../bilder/en/firmware.png)

If writing is interrupted: leave the device in the black state and click **Flash firmware** again.

The menus on the device itself are German at present (the device firmware is not yet translated).

## Updating

When a new version exists, **"New version available"** appears at the bottom left. Nothing is downloaded or installed
until you click it. Downloads are compared with the checksum of the release.
The search at program start can be switched off on the same page.

## The device is not found

Usually it is something small. Check in this order:

1. Switch the device on and connect it by USB. Some cables only charge and carry no data; use another cable.
2. **The connection on the device must be set to USB.** On the LiteVNA with manufacturer firmware: `CONFIG`, `EXPERT SETTINGS`, `CONNECTION`, choose `USB` (not the serial port, also called UART). With firmware 1.3.07 it was set to "Serial"; then the device does not answer the PC.
3. Close other measuring programs (NanoVNA app, ZeenkoVNA, …). Only one program may use the port.
4. Linux: the user needs access to the port. Step 3 of the Linux setup does that; then log out and in again or restart.
5. Switch the device off and on, replug the cable, press "Reconnect" in SimpleVNA.

If that does not help: "Send feedback" in the program. The message "No VNA found" lists the USB devices found with their IDs, which helps the search.
