"""Sicherung und Wiederherstellung der Firmware des NanoVNA-H4 ueber DFU (dfu-util).

Gelesen wird der gesamte Flash (256 KB, ab 0x08000000). Jede Sicherung liegt in einem eigenen Ordner
mit Datum, Firmware-Version und Chip-Kennung im Namen; eine kleine JSON-Datei beschreibt sie.
Die Sicherung bleibt auf dem Rechner des Nutzers. Sie enthaelt die Werkskalibrierung und die Chip-Kennung
und wird nie hochgeladen. Das Programm schreibt nichts, ausser beim ausdruecklichen Wiederherstellen.
"""
from . import core as _core
from .i18n import _t
import hashlib
import json
import os
import re
import shutil
import sys
import subprocess
import time
from pathlib import Path

DFU_ID = "0483:df11"
FLASH_START = 0x08000000
FLASH_SIZE = 256 * 1024          # NanoVNA-H4 (STM32F303xC); der Chip meldet "128*0002Kg"
FLASH_NAME = "128*0002K"


class SicherungsFehler(Exception):
    pass


def ordner() -> Path:
    from .core import data_dir
    p = data_dir() / "sicherungen" / "h4"
    p.mkdir(parents=True, exist_ok=True)
    return p


def dfu_util() -> str:
    """Pfad zu dfu-util: Umgebungsvariable, Programmordner, dann PATH."""
    kandidat = os.environ.get("SIMPLEVNA_DFU_UTIL")
    if kandidat and Path(kandidat).exists():
        return kandidat
    import sys
    base = Path(getattr(sys, "_MEIPASS", _core.ober(Path(__file__).resolve(), 2) / "simplevna-build"))
    # mit dem Paket ausgeliefert (GPL-2, Quelle: dfu-util.sourceforge.net), auf jedem System die passende Datei
    for name in (("dfu-util.exe",) if os.name == "nt" else ("dfu-util",)):
        beigelegt = base / "werkzeug" / name
        if beigelegt.exists():
            if os.name != "nt" and not os.access(beigelegt, os.X_OK):
                try:
                    beigelegt.chmod(beigelegt.stat().st_mode | 0o111)
                except OSError:
                    continue
            return str(beigelegt)
    gefunden = shutil.which("dfu-util")
    if gefunden:
        return gefunden
    raise SicherungsFehler(_t("dfu-util wurde nicht gefunden. Es wird zum Sichern und Wiederherstellen gebraucht."))


def _run(args, timeout=120):
    return subprocess.run([dfu_util(), *args], capture_output=True, text=True, timeout=timeout,
                          encoding="utf-8", errors="replace",
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))   # unter Windows kein schwarzes Fenster


def dfu_treiber_binden():
    """Windows 7/8: bindet den Update-Modus (0483:DF11) wieder an den mitgelieferten WinUSB-Treiber.
    Nach einem Windows-Update setzt Windows dort manchmal den ST-Treiber ein, mit dem dfu-util nicht
    reden kann (LIBUSB_ERROR_NOT_SUPPORTED). Das braucht Administratorrechte: Windows fragt einmal nach.
    Liefert True, wenn das Skript gestartet wurde. Unter anderen Systemen tut es nichts."""
    if os.name != "nt" or sys.getwindowsversion().major >= 10:
        return False
    skript = Path(dfu_util()).parent.parent / "treiber" / "treiber-binden.ps1"
    if not skript.exists():
        return False
    ps = ("Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "
          "'-NoProfile -ExecutionPolicy Bypass -File \"%s\"'" % skript)
    try:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], timeout=120,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return False
    time.sleep(3)
    return True


def dfu_geraete():
    """Geraete im DFU-Modus: Liste von dict(serial, flash). Aendert am Geraet nichts."""
    r = _run(["-l"])
    out = r.stdout
    if "NOT_SUPPORTED" in ((r.stdout or "") + (getattr(r, "stderr", "") or "")) and dfu_treiber_binden():   # falscher Treiber: selbst reparieren, dann noch einmal
        out = _run(["-l"]).stdout
    found = {}
    for line in out.splitlines():
        if DFU_ID not in line:
            continue
        m_serial = re.search(r'serial="([^"]*)"', line)
        serial = m_serial.group(1) if m_serial else ""
        if "Internal Flash" in line:
            # Je Geraet gibt es eine Zeile "Internal Flash". Nach USB-Ort zaehlen, nicht nach Seriennummer:
            # zwei Geraete ohne Seriennummer duerfen nicht zu einem werden.
            m_path = re.search(r'path="([^"]*)"', line)
            key = m_path.group(1) if m_path else f"zeile{len(found)}"
            found[key] = {"serial": serial, "flash": FLASH_NAME in line.replace(" ", "")}
    return list(found.values())


def eindeutig_ein_geraet():
    geraete = dfu_geraete()
    if not geraete:
        raise SicherungsFehler(_t("Kein Gerät im DFU-Modus gefunden."))
    if len(geraete) > 1:
        raise SicherungsFehler(_t("Mehr als ein Gerät im DFU-Modus. Bitte nur eines anschließen."))
    g = geraete[0]
    if not g["flash"]:
        raise SicherungsFehler(_t("Das Gerät meldet eine andere Flashgröße als der NanoVNA-H4. Es wurde nichts getan."))
    return g


MAX_BILD = 0x08023800 - FLASH_START   # darueber liegt die Werkskalibrierung (Platz 0), die nie ueberschrieben wird
TREIBER_HILFE = (
    _t("Das Gerät ist im Update-Modus (DFU), aber der Rechner kann nicht mit ihm sprechen.\n"
    "Windows 7/8: Der Treiber für den Update-Modus gehört zu SimpleVNA und wird vom Installer eingerichtet; falls es nicht geht, SimpleVNA einmal neu installieren.\nWindows 10/11: Gerät einmal abziehen und neu anstecken.\n"
    "Linux: Die Regel von SimpleVNA enthält die Kennung 0483:df11; falls es nicht geht, Gerät einmal abziehen und "
    "neu anstecken."))


def h4_ports():
    """Serielle Anschluesse mit der USB-Kennung der NanoVNA-Textfamilie (0483:5740)."""
    from serial.tools import list_ports
    return [p.device for p in list_ports.comports() if (p.vid, p.pid) == (0x0483, 0x5740)]


def h4_info(port):
    """Text des Befehls "info" oder ''. Aendert nichts am Geraet."""
    import serial
    try:
        with serial.Serial(port, 115200, timeout=0.5, write_timeout=2) as s:
            s.write(b"\r")
            time.sleep(0.2)
            s.reset_input_buffer()
            s.write(b"info\r")
            time.sleep(0.6)
            return s.read(2000).decode("latin-1", "replace")
    except (OSError, serial.SerialException):
        return ""


def ist_h4(text):
    return bool(re.search(r"NanoVNA-H\s?4", text))


def firmware_art(text):
    """"simplevna", "dipstick", "original" oder ''."""
    if "SimpleVNA" in text:
        return "simplevna"
    if "Dude Tested" in text or "DipStick" in text:
        return "dipstick"
    return "original" if ("Version:" in text or "Board:" in text) else ""


def in_dfu_schalten(port):
    """Befehl "reset dfu" senden. Das Geraet startet danach im Update-Modus (Bildschirm bleibt dunkel)."""
    import serial
    with serial.Serial(port, 115200, timeout=1, write_timeout=2) as s:
        s.write(b"\r")
        time.sleep(0.2)
        s.reset_input_buffer()
        s.write(b"reset dfu\r")
        time.sleep(0.3)


def warte_dfu(sekunden=20, abbruch=lambda: False):
    """Wartet, bis ein DFU-Geraet auftaucht. Gibt dfu_geraete() zurueck (kann leer sein)."""
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende and not abbruch():
        try:
            g = dfu_geraete()
        except (OSError, subprocess.SubprocessError):
            g = []
        if g:
            return g
        time.sleep(1)
    return []


def h4_firmware():
    """Mit dem Programm ausgelieferte SimpleVNA-H4-Firmware (Pfad) oder None."""
    import sys
    base = Path(getattr(sys, "_MEIPASS", _core.ober(Path(__file__).resolve(), 2) / "simplevna-build"))
    for p in (base / "firmware" / "SimpleVNA-H4.bin", _core.ober(Path(__file__).resolve(), 3) / "firmware" / "H4" / "SimpleVNA-H4.bin"):
        if p.exists():
            return p
    return None


def bild_version(pfad):
    """Version der SimpleVNA-H4-Firmware in einer .bin-Datei ("1.1"), sonst ''."""
    import re
    try:
        m = re.search(rb"SimpleVNA H4 V(\d+(?:\.\d+)*)", Path(pfad).read_bytes())
    except OSError:
        return ""
    return m.group(1).decode() if m else ""


def neuer(a, b):
    """Ist Fassung a ("1.1") neuer als b ("1.0")? Ohne Angabe nie."""
    try:
        return bool(a and b) and tuple(map(int, a.split("."))) > tuple(map(int, b.split(".")))
    except ValueError:
        return False


def aufspielen(bild, fortschritt=lambda t: None):
    """Firmware-Bild (.bin) auf den H4 im DFU-Modus schreiben. Die Werkskalibrierung (ab 0x08023800) bleibt unberuehrt."""
    bild = Path(bild)
    daten = bild.read_bytes()
    if not 50_000 < len(daten) <= MAX_BILD:
        raise SicherungsFehler(_t('Das Firmware-Bild hat {0} Byte und passt nicht auf den H4. Es wurde nichts geschrieben.').format(len(daten)))
    g = eindeutig_ein_geraet()
    fortschritt(_t("Schreibe die Firmware (etwa eine Minute). Das Gerät nicht trennen."))
    r = _run(["-d", DFU_ID, "-a", "0", "-s", f"0x{FLASH_START:08X}:leave", "-D", str(bild)], timeout=300)
    if r.returncode != 0:
        raise SicherungsFehler(_t("Das Aufspielen ist fehlgeschlagen: ") + (r.stderr or r.stdout).strip()[-300:] +
                               _t(" Das Gerät im DFU-Modus lassen und noch einmal versuchen."))
    return g


def verlassen():
    """Update-Modus beenden, ohne etwas zu schreiben: das Geraet startet wieder normal (kein Aus- und Einschalten noetig)."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        r = _run(["-d", DFU_ID, "-a", "0", "-s", f"0x{FLASH_START:08X}:16:leave", "-U", str(Path(d) / "x.tmp")], timeout=60)
    return r.returncode == 0


def kennung_hash(serial: str) -> str:
    """Kurzform der Chip-Kennung fuer Dateinamen und Anzeige. Die Kennung selbst steht nur in der JSON-Datei."""
    return hashlib.sha256(serial.encode()).hexdigest()[:8]


def sichern(firmware="", name="", fortschritt=lambda t: None, ziel=None):
    """Gerät im DFU-Modus komplett lesen. Gibt den Ordner der Sicherung zurück."""
    g = eindeutig_ein_geraet()
    jetzt = time.strftime("%Y-%m-%d_%H%M%S")   # mit Sekunden: zwei Sicherungen in einer Minute (vor und nach dem Aufspielen) kollidieren sonst
    firm = re.sub(r"[^A-Za-z0-9._-]+", "", firmware) or "fw-unbekannt"
    ziel = Path(ziel) if ziel else ordner() / f"H4_{jetzt}_{firm}_{kennung_hash(g['serial'])}"
    ziel.mkdir(parents=True, exist_ok=False)
    datei = ziel / "flash.bin"
    fortschritt(_t("Lese den Flash des Geräts (etwa eine Minute) ..."))
    r = _run(["-d", DFU_ID, "-a", "0", "-s", f"0x{FLASH_START:08X}:{FLASH_SIZE}", "-U", str(datei)], timeout=300)
    if r.returncode != 0 or not datei.exists():
        shutil.rmtree(ziel, ignore_errors=True)
        raise SicherungsFehler(_t("Das Lesen ist fehlgeschlagen: ") + (r.stderr or r.stdout).strip()[-300:])
    daten = datei.read_bytes()
    if len(daten) != FLASH_SIZE:
        shutil.rmtree(ziel, ignore_errors=True)
        raise SicherungsFehler(_t('Die Sicherung hat {0} statt {1} Byte und wurde verworfen.').format(len(daten), FLASH_SIZE))
    if not any(b not in (0, 0xFF) for b in daten[:4096]):
        shutil.rmtree(ziel, ignore_errors=True)
        raise SicherungsFehler(_t("Der Anfang des Flash ist leer. Die Sicherung wurde verworfen."))
    info = {"typ": "NanoVNA-H4", "datum": time.strftime("%Y-%m-%d %H:%M:%S"), "firmware": firmware,
            "name": name, "groesse": len(daten), "sha256": hashlib.sha256(daten).hexdigest(),
            "chip_kennung": g["serial"], "start": f"0x{FLASH_START:08X}"}
    (ziel / "info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    return ziel


def liste():
    """Alle Sicherungen, neueste zuerst: Liste von (Ordner, info)."""
    out = []
    for p in sorted(ordner().iterdir(), reverse=True):
        f = p / "info.json"
        if f.exists():
            try:
                out.append((p, json.loads(f.read_text(encoding="utf-8"))))
            except ValueError:
                pass
    return out


def pruefen(ordner_):
    """Prueft Groesse und Pruefsumme einer Sicherung. Gibt info zurueck oder wirft SicherungsFehler."""
    p = Path(ordner_)
    try:
        info = json.loads((p / "info.json").read_text(encoding="utf-8"))
        daten = (p / "flash.bin").read_bytes()
    except (OSError, ValueError):
        raise SicherungsFehler(_t("Die Sicherung ist unvollständig."))
    if len(daten) != info.get("groesse") or hashlib.sha256(daten).hexdigest() != info.get("sha256"):
        raise SicherungsFehler(_t("Die Sicherung ist beschädigt (Prüfsumme stimmt nicht)."))
    return info


def wiederherstellen(ordner_, anderes_geraet_ok=False, fortschritt=lambda t: None):
    """Sicherung zurueckspielen. Schreibt den ganzen Flash neu.
    Passt die Chip-Kennung nicht, bricht es ab, ausser der Nutzer hat es ausdruecklich bestaetigt."""
    info = pruefen(ordner_)
    g = eindeutig_ein_geraet()
    if info.get("typ") != "NanoVNA-H4":
        raise SicherungsFehler(_t("Diese Sicherung gehört nicht zu einem NanoVNA-H4."))
    if g["serial"] != info.get("chip_kennung") and not anderes_geraet_ok:
        raise SicherungsFehler(_t("Diese Sicherung stammt von einem anderen Gerät. Es wurde nichts geschrieben."))
    fortschritt(_t("Schreibe die Sicherung zurück (etwa eine Minute). Das Gerät nicht trennen."))
    r = _run(["-d", DFU_ID, "-a", "0", "-s", f"0x{FLASH_START:08X}:leave", "-D", str(Path(ordner_) / "flash.bin")],
             timeout=300)
    if r.returncode != 0:
        raise SicherungsFehler(_t("Das Zurückspielen ist fehlgeschlagen: ") + (r.stderr or r.stdout).strip()[-300:] +
                               _t(" Das Gerät im DFU-Modus lassen und noch einmal versuchen."))
    return info
