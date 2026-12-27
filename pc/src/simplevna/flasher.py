"""Geraet suchen und Firmware aufspielen (Zeenko-Bootloader, nur LiteVNA 64).

Das Uebertragungsformat ist das des offenen NanoVNA-V2-Projekts (bootload_firmware.py,
github.com/nanovna-v2/NanoVNA2-firmware). Der Bootloader selbst wird nie ueberschrieben:
Abbilder beginnen bei 0x08004000. GPL v3 oder neuer.
"""
from .i18n import _t
import hashlib
import re
import time
from pathlib import Path

import serial
from serial.tools import list_ports

USB_ID = "VID_04B4&PID_0008"
FLASH_START = 0x08004000
SETTINGS_START = 0x08050000
BLOCK = 1200
REGS = (0xF0, 0xF1, 0xF2, 0xF3, 0xF4)


class FlashError(Exception):
    """Meldung fuer den Anwender."""


V2_TEXT = (_t("Das ist ein NanoVNA V2 (oder V2 Plus/Plus4). Die SimpleVNA-Firmware passt nur auf den LiteVNA 64 und "
           "würde dieses Gerät unbrauchbar machen. Es wird nichts geschrieben. Messen mit SimpleVNA geht trotzdem."))


def ports():
    """Alle Anschluesse mit der USB-Kennung des Geraets (auch LiteVNA mit DipStick-Firmware, 1209:0001)."""
    found = []
    for p in list_ports.comports():
        if (p.vid, p.pid) in ((0x04B4, 0x0008), (0x1209, 0x0001)) or USB_ID in (p.hwid or "").upper():
            found.append(p.device)
    return found


def _identity(s):
    s.write(bytes(8))
    time.sleep(0.05)
    s.reset_input_buffer()
    s.write(b"".join(bytes((0x10, r)) for r in REGS))
    reply = s.read(len(REGS))
    return dict(zip(REGS, reply)) if len(reply) == len(REGS) else None


def _version(s):
    """Versionstext der laufenden SimpleVNA-Firmware oder ''."""
    s.write(bytes(8))
    time.sleep(0.1)
    s.reset_input_buffer()
    s.write(b"\rversion\r")
    text = s.read(300).decode("latin-1", "replace")
    return next((line.strip() for line in text.splitlines() if "for LiteVNA" in line), "")


def firmware_number(text):
    """'... V1.1 Dec 17 ...' -> '1.1'; fremde Firmware -> ''."""
    m = re.search(r"(?:SimpleVNA|Easy-VNA).*?\bV(\d+(?:\.\d+)+)", text)  # Firmware bis 1.4 nannte sich Easy-VNA
    return m.group(1) if m else ""


def probe(port):
    """Zustand am Anschluss: dict(port, mode, variant, text[, fremd]) oder None. Aendert nichts am Geraet."""
    info = _probe_v2(port)
    if info is None:
        fremd = _fremd_konsole(port)
        if fremd:   # LiteVNA 64 mit DipStick-Firmware: kein Binaerprotokoll, aber der Befehl "bootloader" geht
            return {"port": port, "mode": "firmware", "variant": 2, "text": fremd, "fremd": True}
    return info


def _fremd_konsole(port):
    """LiteVNA 64 mit DipStick-Firmware (1209:0001, nur Text-Konsole): Versionstext oder ''. Aendert nichts."""
    try:
        with serial.Serial(port, 115200, timeout=0.8, write_timeout=2) as s:
            text = ""
            for _ in range(3):   # die Konsole antwortet nach dem Oeffnen manchmal erst nach ~1 s
                s.write(b"\r")
                time.sleep(0.3)
                s.reset_input_buffer()
                s.write(b"version\r")
                time.sleep(1.2)
                text = s.read(300).decode("latin-1", "replace")
                if "DipStick for LiteVNA" in text:
                    break
    except (OSError, serial.SerialException):
        return ""
    return next((line.strip() for line in text.splitlines() if "DipStick for LiteVNA" in line), "")


def _probe_v2(port):
    """Zustand am Anschluss: dict(port, mode, variant, text) oder None. Aendert nichts am Geraet."""
    try:
        with serial.Serial(port, 115200, timeout=0.8, write_timeout=2) as s:
            ident = _identity(s)
            if ident is None:
                return None
            boot = ident[0xF3] == 0xFF
            if ident[0xF3] == 1:  # NanoVNA V2 (Firmware-Hauptversion 1): kein LiteVNA, nie flashen
                return {"port": port, "mode": "firmware", "variant": ident[0xF0], "text": "", "v2": True}
            return {"port": port, "mode": "bootloader" if boot else "firmware", "variant": ident[0xF0],
                    "text": "" if boot else _version(s)}
    except (OSError, serial.SerialException):
        return None


def find(mode=None):
    """Den angeschlossenen LiteVNA suchen. Sind mehrere da, wird abgebrochen: sonst koennte zwischen den
    Schritten (Bootloader, Schreiben, Kontrolle) ein anderes Geraet gemeint sein."""
    found = []
    for port in ports():
        info = probe(port)
        if info and (mode is None or info["mode"] == mode):
            found.append(info)
    if len(found) > 1:
        raise IOError(_t("Mehrere LiteVNA sind angeschlossen. Bitte nur das Gerät angesteckt lassen, "
                      "das die Firmware bekommen soll."))
    return found[0] if found else None


def enter_bootloader(port):
    """Befehl an die SimpleVNA-Firmware senden. True, wenn er hinausging.

    Das Geraet startet sofort neu; die Antwort kommt dann oft nicht mehr an und
    der Anschluss verschwindet beim Lesen. Ob es geklappt hat, zeigt erst wait().
    """
    sent = False
    try:
        with serial.Serial(port, 115200, timeout=1, write_timeout=2) as s:
            s.write(bytes(8))
            time.sleep(0.2)
            s.write(b"\rbootloader\r")
            sent = True
            s.read(200)
    except (OSError, serial.SerialException):
        pass
    return sent


def wait(mode, seconds, cancelled=lambda: False):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not cancelled():
        info = find(mode)
        if info:
            return info
        time.sleep(0.7)
    return None


def check_image(image):
    """Datei ablehnen, die nicht wie ein Programm fuer 0x08004000 aussieht."""
    if not 1024 <= len(image) <= SETTINGS_START - FLASH_START:
        raise FlashError(_t("Die Datei hat keine plausible Größe für eine Firmware."))
    stack = int.from_bytes(image[0:4], "little")
    entry = int.from_bytes(image[4:8], "little")
    if not 0x20000000 < stack <= 0x20038000 or not (FLASH_START <= entry < FLASH_START + len(image) and entry & 1):
        raise FlashError(_t("Die Datei ist keine Firmware für dieses Gerät."))
    # Firmware für den NanoVNA-F V2 (Start bei 0x08010000) trägt den Gerätenamen im Text; auf dem LiteVNA 64 ist sie wertlos
    if b"NanoVNA-F_V2" in image or b"NanoVNA-F V2" in image:
        raise FlashError(_t("Die Datei ist Firmware für den NanoVNA-F V2 und passt nicht zum LiteVNA 64."))


def load_image(path):
    """Firmware lesen und gegen die Pruefsummendatei daneben vergleichen."""
    path = Path(path)
    image = path.read_bytes()
    sums = path.with_name("SHA256SUMS.txt")
    want = None
    if sums.is_file():
        for line in sums.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1].lstrip("*") == path.name:
                want = parts[0].lower()
    if want != hashlib.sha256(image).hexdigest():
        raise FlashError(_t("Die Prüfsumme der Firmware stimmt nicht. Es wird nichts geschrieben."))
    check_image(image)
    return image


def _ack(s):
    """Bestaetigung des Bootloaders lesen. Linux meldet manchmal 'bereit zum Lesen' ohne Daten (pyserial wirft dann
    SerialException): kurz warten und noch einmal lesen, statt abzubrechen (am 19.12.2026 am Pi gefunden)."""
    for _ in range(20):
        try:
            return len(s.read(1)) == 1
        except serial.SerialException:
            time.sleep(0.05)
    return False


def flash(port, image, progress=lambda p: None):
    """Schreiben. Nur im Bootloader und nur bei Geraetevariante 2."""
    check_image(image)
    with serial.Serial(port, 115200, timeout=5, write_timeout=5) as s:
        ident = _identity(s)
        if ident is None or ident[0xF3] != 0xFF:
            raise FlashError(_t("Das Gerät ist nicht im Bootloader. Es wurde nichts geschrieben."))
        if ident[0xF0] != 2:
            raise FlashError(_t("Dieses Gerät meldet eine andere Bauart. Es wurde nichts geschrieben."))
        s.write(b"\x22\xe0" + FLASH_START.to_bytes(4, "little"))
        for offset in range(0, len(image), BLOCK):
            data = image[offset:offset + BLOCK]
            packet = b"".join(b"\x28\xe4" + bytes((len(data[i:i + 255]),)) + data[i:i + 255]
                              for i in range(0, len(data), 255))
            s.write(packet + b"\x0d")
            if not _ack(s):
                raise FlashError(_t("Das Schreiben wurde unterbrochen. Das Gerät im Bootloader lassen (nicht "
                                 "ausschalten) und noch einmal auf „Firmware aufspielen“ klicken."))
            progress(min(offset + BLOCK, len(image)) / len(image))
        s.write(b"\x20\xef\x5e")  # Neustart in die neue Firmware
