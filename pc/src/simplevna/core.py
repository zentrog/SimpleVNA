"""Geraet, Kalibrierung und Auswertung - ohne Oberflaeche."""
from .i18n import _t, DEZ

import json
import math
import os
import re
import shutil
import sys
import threading
import time
from pathlib import Path
from struct import pack, unpack_from

import numpy as np

from . import cables

C0 = 299_792_458.0

# Name, Anfang, Ende (MHz), uebliche Sendeleistung in Watt - Amateurfunk (Region 1) und 11m
BANDS = [
    ("160 m", 1.81, 2.0, 100), ("80 m", 3.5, 3.8, 100), ("60 m", 5.3515, 5.3665, 15), ("40 m", 7.0, 7.2, 100),
    ("30 m", 10.1, 10.15, 100), ("20 m", 14.0, 14.35, 100), ("17 m", 18.068, 18.168, 100),
    ("15 m", 21.0, 21.45, 100), ("12 m", 24.89, 24.99, 100), ("11 m", 26.565, 27.405, 4), ("10 m", 28.0, 29.7, 100),
    ("6 m", 50.0, 52.0, 100), ("4 m", 70.15, 70.21, 25), ("2 m", 144.0, 146.0, 50), ("70 cm", 430.0, 440.0, 50),
    # Funkdienste ohne Amateurfunk-Lizenz (LoRa gilt auch fuer Meshtastic und MeshCore), Leistung = uebliche Sendeleistung
    ("PMR446", 446.0, 446.2, 0.5), (_t("LoRa 433"), 433.05, 434.79, 0.01), (_t("LoRa 868"), 863.0, 870.0, 0.025),
    (_t("LoRa 915"), 902.0, 928.0, 1), ("23 cm", 1240.0, 1300.0, 10), ("13 cm", 2300.0, 2450.0, 10), (_t("WLAN 2,4 GHz"), 2400.0, 2483.5, 0.1),
    (_t("WLAN 5 GHz"), 5150.0, 5875.0, 0.2),
]

FEST = len(BANDS)   # so viele Baender sind fest eingebaut, alle danach sind die eigenen des Nutzers


def load_bands():
    """Eigene Baender des Nutzers an die Liste anhaengen (Datei baender.json im Datenordner)."""
    try:
        for name, lo, hi, watt in json.loads((data_dir() / "baender.json").read_text(encoding="utf-8")):
            BANDS.append((str(name), float(lo), float(hi), float(watt)))
    except (OSError, ValueError, TypeError):
        pass


def add_band(name, lo, hi, watt=10):
    path = data_dir() / "baender.json"
    try:
        own = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        own = []
    own.append([name, lo, hi, watt])
    path.write_text(json.dumps(own, ensure_ascii=False), encoding="utf-8")
    BANDS.append((name, lo, hi, watt))


def remove_band(name):
    """Ein eigenes Band loeschen (feste Baender bleiben)."""
    path = data_dir() / "baender.json"
    try:
        own = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    own = [b for b in own if b[0] != name]
    path.write_text(json.dumps(own, ensure_ascii=False), encoding="utf-8")
    for i in range(FEST, len(BANDS)):
        if BANDS[i][0] == name:
            del BANDS[i]
            break


CABLES = [(name, c.vf) for name, c in cables.CABLES.items()] + list(cables.GENERIC)

# Kalibrierraster als Abschnitte (Start Hz, Stopp Hz, Punkte), je Abschnitt eine Messung
CAL_PLANS = {
    "funk": (_t("Bis 900 MHz (Kurzwelle bis 70 cm)"), [(500_000, 900_000_000, 1801)]),
    "bis1500": (_t("Bis 1,5 GHz (NanoVNA-H, H4)"), [(500_000, 1_500_000_000, 1801)]),
    "voll": (_t("Bis 6,3 GHz (dauert deutlich länger)"),
             [(500_000, 900_000_000, 1801), (903_000_000, 6_300_000_000, 1800)]),
}

CAL_PLANS["baender"] = (_t("Alle Bänder genau (dauert länger, misst genauer)"), [])


def band_plan(ende=6_300_000_000):
    """Kalibrierraster 'Alle Baender': um jedes Band (auch eigene) ein feines Raster mit bis zu 1001 Punkten,
    dazwischen ein grobes. Abschnitte steigen streng an und ueberlappen nicht."""
    anfang = 500_000
    ranges = []
    for _n, lo, hi, _w in BANDS:
        lo, hi = lo * 1e6, hi * 1e6
        rand = max((hi - lo), lo * 0.08)
        a, b = max(lo - rand, anfang), min(hi + rand, ende)
        if b > a:
            ranges.append([a, b])
    ranges.sort()
    merged = []
    for a, b in ranges:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])

    def grob(a, b):
        step = 500_000 if a < 900e6 else 3_000_000
        step = max(step, (b - a) / 1800)
        pts = int(round((b - a) / step)) + 1
        return (int(a), int(b), max(pts, 2)) if b - a >= step else None

    segs, pos = [], anfang
    for a, b in merged:
        g = grob(pos, a - 100_000) if a - pos > 1_000_000 else None
        if g:
            segs.append(g)
        pts = min(1001, max(201, int((b - a) / 25_000) + 2))
        segs.append((int(a), int(b), pts))
        pos = b + 100_000
    if ende - pos > 1_000_000:
        g = grob(pos, ende)
        if g:
            segs.append(g)
    return segs


def plan_segments(key, hoechst=None):
    """Abschnitte eines Kalibrierplans; 'baender' wird aus der aktuellen Bandliste und dem Geraetemaximum gebildet."""
    if key == "baender":
        return stufe_trennen(band_plan(min(hoechst, 6_300_000_000) if hoechst else 6_300_000_000))
    return stufe_trennen(CAL_PLANS[key][1])


STUFE_HZ = 100_000_000  # LiteVNA 64: hier wechselt der Synthesizer (MS5351M darunter, MAX2871 ab 100 MHz); gemessen am 2.1.2027: |S11| springt um 0,55 % und 0,44 Grad


def stufe_trennen(segs):
    """Kalibrierabschnitte, die 100 MHz ueberspannen, in zwei Abschnitte teilen (bis 99.999.999 Hz und ab 100.000.000 Hz),
    damit auf jeder Seite der Stufe eigene Stuetzpunkte liegen und die Fehlerterme nicht ueber die Stufe interpoliert werden."""
    out = []
    for a, b, n in segs:
        if a < STUFE_HZ < b and n >= 4:
            n1 = max(2, min(n - 2, int(round(n * (STUFE_HZ - a) / (b - a)))))
            out.append((a, STUFE_HZ - 1, n1))
            out.append((STUFE_HZ, b, n - n1))
        else:
            out.append((a, b, n))
    return out


CHUNK = 201
PHASE_FIX = False  # True: Firmware ab V1.7 (Phase richtig); aeltere SimpleVNA-Kalibrierungen sind dann ungueltig
IM_GERAET = False  # True: das Geraet kalibriert selbst (Textgeraete), SimpleVNA rechnet dann nicht noch einmal
MAX_DATEI = 50_000_000  # Byte; eine groessere Messdatei oeffnen wir nicht


def data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    d = Path(base) / "SimpleVNA"
    if not d.exists():   # Kalibrierung und Aussehen der Vorfassungen uebernehmen (bis 1.19 hiess der Ordner EasyVNA, davor DipStickPC); die alten Ordner bleiben liegen
        for alt in (Path(base) / "EasyVNA", Path(base) / "DipStickPC"):
            if alt.is_dir():
                shutil.copytree(alt, d)
                break
    d.mkdir(parents=True, exist_ok=True)
    return d


def usb_id(p):
    """(VID, PID) eines Anschlusses. Der Windows-Treiber des LiteVNA/NanoVNA V2 ("USB Serial Port") liefert in
    pyserial keine VID/PID, sie stehen dann nur in hwid (PORTS\\VID_04B4&PID_0008\\...)."""
    if p.vid is not None and p.pid is not None:
        return p.vid, p.pid
    m = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", (p.hwid or "").upper())
    return (int(m.group(1), 16), int(m.group(2), 16)) if m else (None, None)


def present():
    """Angeschlossene VNA als {Anschluss: Seriennummer}. Die Nummer ist die Kennung des Chips."""
    from serial.tools import list_ports
    return {p.device: usb_seriennummer(p) for p in list_ports.comports()
            if usb_id(p) == (0x04B4, 0x0008)}


def usb_seriennummer(p):
    """Seriennummer (Chip-Kennung) eines USB-Geraets. Unter Windows meldet der Treiber "USB Serial Port" sie oft nur
    in der Hardware-ID (PORTS\\VID_04B4&PID_0008\\<Nummer>), nicht als serial_number."""
    if p.serial_number:
        return p.serial_number
    teile = (p.hwid or "").replace("/", "\\").split("\\")
    if len(teile) >= 3 and re.fullmatch(r"[0-9A-Fa-f]{12,40}", teile[-1]):
        return teile[-1]
    return ""


def anschluss_zugriff():
    """Prueft die Anschluesse bekannter VNAs, die da sind: ("belegt", Port) wenn ein anderes Programm sie festhaelt,
    ("recht", Port) wenn das Betriebssystem den Zugriff verweigert (Linux/Raspberry Pi/Mac: Zugriffsrechte fehlen,
    unter Windows heisst "Zugriff verweigert" dagegen belegt), sonst ("", "")."""
    try:
        import errno
        import serial
        ports = list(present()) + list(present_andere())
    except Exception:
        return "", ""
    for port in ports:
        try:
            serial.Serial(port).close()
        except (serial.SerialException, OSError) as exc:
            code = getattr(exc, "errno", None)
            text = str(exc).lower()
            if sys.platform != "win32" and (code == errno.EACCES or "permission denied" in text):
                return "recht", port
            if code in (errno.EACCES, errno.EBUSY) or any(w in text for w in ("permission", "access", "zugriff", "denied", "busy", "resource", "(13", "(16")):
                return "belegt", port
        except Exception:
            pass
    return "", ""


def belegter_anschluss():
    """Anschluss eines bekannten VNA, der da ist, sich aber nicht oeffnen laesst, weil ihn ein anderes Programm festhaelt
    (zum Beispiel ein zweites oder haengendes SimpleVNA). Sonst ''."""
    art, port = anschluss_zugriff()
    return port if art == "belegt" else ""


HELFER_AUFGABE = "\\SimpleVNA\\AnschlussReset"


def ober(p, n):
    """n-ter Elternordner von p; bei kurzem Pfad (z. B. C:\\SimpleVNA) der oberste, statt IndexError."""
    e = p.parents
    return e[min(n, len(e) - 1)]


def _helfer_ordner():
    """Ordner mit den Skripten des Anschluss-Helfers (Windows): im Programmordner, sonst im Quellbaum."""
    kandidaten = [Path(sys.executable).resolve().parent / "anschluss-helfer",
                  ober(Path(__file__).resolve(), 2) / "simplevna-build" / "anschluss-helfer"]
    for k in kandidaten:
        if (k / "einrichten.ps1").exists():
            return k
    return None


def _helfer_status():
    """Zustand der geplanten Aufgabe des Anschluss-Helfers: 'Running', 'Ready' oder '' (nicht eingerichtet)."""
    import subprocess
    try:
        r = subprocess.run(["schtasks", "/Query", "/TN", HELFER_AUFGABE, "/FO", "LIST"], capture_output=True, timeout=10,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return ""
    if r.returncode != 0:
        return ""
    text = r.stdout.decode("cp850", "replace")
    for zeile in text.splitlines():
        if zeile.split(":")[0].strip().lower() in ("status", "stato", "estado", "statut"):
            wert = zeile.split(":", 1)[1].strip().lower()
            return "Running" if wert in ("running", "wird ausgefuhrt", "wird ausgeführt", "en cours d'execution") else "Ready"
    return "Ready"


def _port_ablegen(port):
    d = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "SimpleVNA"
    try:
        (d / "anschluss.txt").write_text(port + "\n", encoding="ascii")
        return True
    except OSError:
        return False


def anschluss_zuruecksetzen(port):
    """Gibt einen festhaengenden USB-Anschluss frei, ohne dass der Nutzer Kabel ziehen muss: Der Treiber des Geraets wird
    aus- und wieder eingeschaltet (das ist wie Kabel abziehen und anstecken). Dafuer sind Administratorrechte noetig.
    1. Ist der Anschluss-Helfer eingerichtet (macht der Installer, oder dieser Schritt einmalig beim ersten Mal), laeuft das
       ohne jede Rueckfrage ueber eine geplante Aufgabe mit Systemrechten.
    2. Sonst fragt Windows einmal um Erlaubnis und richtet dabei den Helfer gleich fuer alle kuenftigen Faelle ein.
    Gibt True zurueck, wenn der Anschluss danach frei ist. Linux, Raspberry Pi und Mac brauchen das nicht (dort sperrt ein
    zweites Programm den Anschluss nicht) und liefern False."""
    if sys.platform != "win32" or not re.fullmatch(r"COM\d+", port or ""):
        return False
    import base64, subprocess
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    gestartet = False
    if _helfer_status() and _port_ablegen(port):
        try:
            gestartet = subprocess.run(["schtasks", "/Run", "/TN", HELFER_AUFGABE], capture_output=True, timeout=15,
                                       creationflags=flags).returncode == 0
        except (OSError, subprocess.SubprocessError):
            gestartet = False
        if gestartet:
            time.sleep(1)
            for _ in range(60):   # die Aufgabe braucht etwa 5 Sekunden
                if _helfer_status() != "Running":
                    break
                time.sleep(1)
    if not gestartet:
        ordner = _helfer_ordner()
        _port_ablegen(port)
        if ordner is not None:   # Erlaubnis einmal, dabei Helfer einrichten und sofort zuruecksetzen
            daten = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "SimpleVNA"
            skript = "& '%s\\einrichten.ps1'; & '%s\\anschluss-reset.ps1'" % (ordner, daten)
        else:
            skript = ("$d = Get-PnpDevice -PresentOnly -Class Ports | Where-Object { $_.FriendlyName -like '*(%s)*' }; "
                      "foreach ($x in $d) { Disable-PnpDevice -InstanceId $x.InstanceId -Confirm:$false; Start-Sleep -Seconds 2; "
                      "Enable-PnpDevice -InstanceId $x.InstanceId -Confirm:$false }" % port)
        kodiert = base64.b64encode(skript.encode("utf-16-le")).decode()
        befehl = ("Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden "
                  "-ArgumentList '-NoProfile','-EncodedCommand','%s'" % kodiert)
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command", befehl], timeout=90, capture_output=True, creationflags=flags)
        except (OSError, subprocess.SubprocessError):
            return False
    for _ in range(10):
        time.sleep(1)
        if not belegter_anschluss() and port in present():
            return True
    return False


def usb_liste():
    """Serielle USB-Geraete mit Kennung als Text fuer Fehlermeldungen (hilft bei \"nicht erkannt\"-Meldungen)."""
    try:
        from serial.tools import list_ports
        zeilen = [f"  {p.device}: {p.vid:04X}:{p.pid:04X} {p.description}" for p in list_ports.comports()
                  if p.vid is not None and p.pid is not None]
    except Exception:  # Anzeige ist nur eine Zugabe
        return ""
    if not zeilen:
        return _t("\n\nAm Rechner ist kein serielles USB-Gerät zu sehen (anderes Kabel oder nur zum Laden?).")
    return _t("\n\nGefundene serielle USB-Geräte (VID:PID), bitte bei Meldungen mitschicken:\n") + "\n".join(zeilen)


def fremde_litevna():
    """LiteVNA 64 mit Firmware von DipStick (eriksalo, USB-Kennung 1209:0001 "AetherVNA"): {Anschluss: Seriennummer}.
    Diese Firmware misst nur am Geraet und hat keinen PC-Betrieb. Wir erkennen sie, verbinden uns aber nicht."""
    try:
        from serial.tools import list_ports
        return {p.device: p.serial_number or "" for p in list_ports.comports()
                if (p.vid, p.pid) == (0x1209, 0x0001) and "AetherVNA" in (p.product or p.description or "")}
    except Exception:
        return {}


FREMDE_LITEVNA_TEXT = (
    _t("Das ist ein LiteVNA 64 mit der DipStick-Firmware (nicht von SimpleVNA).\n"
    "Diese Firmware misst nur am Gerät selbst und hat keinen PC-Betrieb, deshalb kann SimpleVNA damit nicht messen.\n"
    "Unter „Aktualisieren“ kannst du die SimpleVNA-Firmware aufspielen. Das Gerät wird dabei in den Bootloader "
    "geschaltet, den Bootloader selbst fassen wir nie an.")
)


def present_andere():
    """Angeschlossene Geraete, die wir vom USB-Namen her kennen, aber nicht von selbst verbinden (nicht LiteVNA).
    {Anschluss: (vid, pid)}"""
    from serial.tools import list_ports
    from . import geraete
    bekannt = {u for p in geraete.PROFILE if p.protokoll == "text" for u in p.usb}
    return {p.device: (p.vid, p.pid) for p in list_ports.comports() if (p.vid, p.pid) in bekannt}


FV2_HINWEIS = "\n\nNanoVNA-F V2: Die SimpleVNA-Firmware gibt es nur für die Rev. D. Auf der Rev. C läuft sie nicht; mit der Hersteller-Firmware oder DipStick bis 0.17 hat der F V2 keine USB-Messverbindung. Die Revision steht auf der Platine („REV:D4“) und im About-Bildschirm der Hersteller-Firmware."

class GeraetWeg(Exception):
    """Kein verbindbares Geraet mehr da (still behandeln)."""


GUI_FADEN = 0   # vom Programm gesetzt: Kennung des Fenster-Fadens (dort ist jede USB-Wartezeit verboten)


class AnschlussBelegt(IOError):
    """Das Geraet ist da, aber ein anderes Programm haelt den Anschluss fest."""
    def __init__(self, text, port):
        super().__init__(text)
        self.port = port


class BootloaderGeraet(IOError):
    """Das Geraet wartet im Bootloader (schwarzer Bildschirm) und kann nicht messen."""


class NeedsConfirm(Exception):
    """Das Geraet ist nicht sicher erkannt: erst nach Bestaetigung des Nutzers ("Ich bin sicher") verbinden."""

    def __init__(self, erkennung):
        super().__init__(_t("Das Gerät ist nicht sicher erkannt."))
        self.erkennung = erkennung


H4_CHIPS = ("Si5351", "MS5351", "SWC5351")  # Tabellen der H4-Firmware, Befehl "gen 0|1|2"
H4_CHIP_BAND = (900_000_000, 1_500_000_000, 101)  # darueber unterscheiden sich die Tabellen deutlich
H4_CHIP_FAKTOR = 1.2   # der staerkste Pegel muss mindestens so viel staerker sein wie jeder andere


def h4_chip_pegel(werte):
    """Mittlerer Betrag der gemessenen Reflexion im oberen Teil des Bereichs (die oberen 40 %, 1,26 bis 1,5 GHz).
    Mit der falschen Tabelle faellt er dort deutlich ab (am H4 gemessen von 0,61 auf 0,41), mit der richtigen bleibt
    er flach. Gemessen wird am OFFEN-Abschluss der Kalibrierung."""
    m = [abs(w) for w in werte]
    if len(m) < 10:
        return None
    teil = m[int(len(m) * 0.6):]
    return sum(teil) / len(teil)


def h4_chip_waehlen(pegel, faktor=H4_CHIP_FAKTOR):
    """Index (0 Si5351, 1 MS5351, 2 SWC5351) der Tabelle mit dem staerksten Pegel, wenn er mindestens `faktor` mal
    so gross ist wie bei jeder anderen. Sonst None (nicht sicher)."""
    if len(pegel) != 3 or any(p is None or not p > 0 for p in pegel):
        return None
    best = max(range(3), key=lambda i: pegel[i])
    return best if all(pegel[best] >= faktor * pegel[i] for i in range(3) if i != best) else None


class OtherDevice(Exception):
    """Es haengt ein anderes Geraet dran, als die geladene Kalibrierung erwartet."""


class NichtUnterstuetzt(IOError):
    """Eine Funktion gibt es fuer dieses Geraet nicht. Die Verbindung bleibt trotzdem bestehen."""


def cal_path(serial="", art="port"):
    """Ablage der Kalibrierung: allgemein oder fuer ein bestimmtes Geraet. art "messplatz": die Kalibrierung am
    Ende des Messkabels (Klemmen), getrennt von der normalen Kalibrierung an den Anschluessen."""
    safe = "".join(c for c in serial if c.isalnum())
    if art == "messplatz":
        return data_dir() / f"kalibrierung_{safe or 'geraet'}_messplatz.npz"
    return data_dir() / (f"kalibrierung_{safe}.npz" if safe else "kalibrierung.npz")


def cal_archiv_pfad(serial, von, bis):
    """Archiv-Ablage einer normalen Kalibrierung je Bereich (jede bleibt erhalten, neuere gleichen Bereichs ersetzen sie)."""
    safe = "".join(c for c in serial if c.isalnum()) or "geraet"
    return data_dir() / f"kalibrierung_{safe}_bereich_{int(round(von / 1e3))}_{int(round(bis / 1e3))}.npz"


def cal_archiv(serial):
    """Alle archivierten normalen Kalibrierungen des Geraets, neueste zuerst: Liste von (Pfad, Kalibrierung)."""
    safe = "".join(c for c in serial if c.isalnum()) or "geraet"
    out = []
    for p in data_dir().glob(f"kalibrierung_{safe}_bereich_*.npz"):
        c = Calibration.load_safe(p)
        if c.valid:
            out.append((p, c))
    out.sort(key=lambda pc: pc[0].stat().st_mtime, reverse=True)
    return out


def cal_for(cal, serial):
    """Passende Kalibrierung zum Geraet; None, wenn die geladene bleiben kann."""
    if not serial or (cal.valid and cal.device == serial):
        return None
    stored = Calibration.load_safe(cal_path(serial))
    if stored.valid:
        return stored
    if cal.valid and cal.device:  # gehoert nachweislich zu einem anderen Geraet
        return Calibration()
    return None


class Device:
    """LiteVNA 64 ueber die Geraeteklassen von NanoVNA-Saver."""

    def __init__(self):
        self.vna = None
        self.port = ""
        self.serial = ""
        self.erkennung = None  # geraete.Erkennung nach connect()
        self._doubt = 0  # Punkte, vor denen das Geraet gewarnt hat
        self.doubt_freqs = []  # und bei welchen Frequenzen
        self._pc_kal = False  # True: SimpleVNA kalibriert selbst und liest die Rohwerte ("cal off")
        self._dipstick_pccal = False  # True: DipStick-Lite liefert auf unseren Wunsch Rohwerte ("pccal off")

    @property
    def doubt(self):
        return self._doubt

    @doubt.setter
    def doubt(self, n):
        self._doubt = n
        if not n:
            self.doubt_freqs = []

    def connect(self, bestaetigt=False):
        """Verbinden. Geraete der NanoVNA-Familie nur, wenn sicher erkannt oder vom Nutzer bestaetigt."""
        global IM_GERAET, PHASE_FIX
        from NanoVNASaver.Hardware.Hardware import get_interfaces, get_VNA

        self.close()
        found = get_interfaces()
        for _ in range(4):
            # Ein Gerät, das gerade eine Kalibrierung lädt (SV4401A), antwortet kurz nicht: noch einmal versuchen
            if found or not present_andere():
                break
            time.sleep(2.5)
            found = get_interfaces()
        if not found:
            if present() and sys.platform.startswith("linux"):  # Geraet da, aber keine Rechte
                raise IOError(_t("LiteVNA gefunden, aber kein Zugriff erlaubt.\nEinmal im Programmordner "
                              "„sudo ./installieren.sh“ ausführen und das Gerät neu einstecken."))
            if fremde_litevna():
                raise IOError(FREMDE_LITEVNA_TEXT)
            art, belegt = anschluss_zugriff()
            if art == "recht":   # Linux, Raspberry Pi, Mac: das Geraet ist da, aber der Nutzer darf den Anschluss nicht oeffnen
                raise IOError(_t("Dein Gerät ist angeschlossen (Anschluss {0}), aber das System erlaubt SimpleVNA den Zugriff nicht.\n\n"
                              "So geht es weiter: Im Programmordner einmal „sudo ./installieren.sh“ ausführen und das Gerät neu einstecken. "
                              "Hilft das nicht, "
                              "gehört dein Benutzer in die Gruppe „dialout“ (Befehl: sudo usermod -aG dialout $USER, danach neu anmelden).").format(belegt))
            if art == "belegt":
                raise AnschlussBelegt(_t("Dein Gerät ist angeschlossen (Anschluss {0}), aber ein anderes Programm benutzt es gerade. "
                              "Meistens ist das ein zweites SimpleVNA-Fenster oder ein anderes VNA-Programm, das noch im Hintergrund läuft.\n\n"
                              "So geht es weiter: Schließe die anderen Fenster und Programme, dann hier noch einmal „Gerät suchen“ klicken. "
                              "Hilft das nicht, zieh das USB-Kabel am Gerät kurz ab und steck es wieder an.").format(belegt), belegt)
            raise IOError(_t("Kein VNA gefunden.\nPer USB anschließen und einschalten.\n"
                      "LiteVNA mit Hersteller-Firmware: Am Gerät unter CONFIG, EXPERT SETTINGS, CONNECTION muss USB gewählt sein (nicht serielle Schnittstelle/UART).") + _t(FV2_HINWEIS) + usb_liste())
        iface = found[0]
        iface.open()
        iface.timeout = 0.05
        self.port = iface.port
        try:
            self.vna = get_VNA(iface)
        except IOError as exc:
            if "DFU" in str(exc):   # der Treiber meldet den Bootloader auf Englisch
                try:
                    iface.close()
                except Exception:
                    pass
                raise BootloaderGeraet(_t("Das Gerät wartet im Bootloader und kann nicht messen.")) from exc
            raise
        self.port = iface.port
        self.serial = present().get(iface.port, "")
        self.erkennung = self._erkenne(iface.port)
        if self.text_family and not bestaetigt and self.erkennung.profil is None:
            self.close()
            raise NeedsConfirm(self.erkennung)
        self._pc_kal = False
        if self.text_family:
            pro = getattr(self.erkennung, "profil", None)
            # Der F V2 liefert nur mit unserer Firmware Rohwerte (die Hersteller-Firmware rechnet immer mit ihrer
            # eigenen Kalibrierung, auch bei "cal off"); deshalb nur bei SimpleVNA-Firmware.
            roh = pro is not None and (pro.key in self.ROH_GERAETE or
                                       (pro.key == "nanovna_f_v2" and self.firmware_art() == "simplevna"))
            if roh:
                try:  # Rohwerte: SimpleVNA kalibriert selbst, was im Geraet gespeichert ist, ist egal
                    self._sprich("cal off", 0.5, 3.0)
                    self._pc_kal = True
                    self.serial = self.serial or {"nanovna_h4": "NanoVNAH4", "nanovna_f_v2": "NanoVNAFV2"}.get(pro.key, "NanoVNAH")
                except Exception:
                    self._pc_kal = False
        IM_GERAET = bool(self.text_family and not self._pc_kal)
        self._dipstick_roh_einstellen()
        if not self.text_family:
            try:
                m = re.search(r"SimpleVNA.*?\bV(\d+)\.(\d+)", self.firmware_text())
            except Exception:
                m = None
            PHASE_FIX = bool(m and (int(m.group(1)), int(m.group(2))) >= (1, 7))
        else:
            PHASE_FIX = False

    def _erkenne(self, port):
        """Geraeteerkennung (nur lesend), siehe geraete.py."""
        from serial.tools import list_ports
        from . import geraete
        vid = pid = 0
        for p in list_ports.comports():
            if p.device == port:
                vid, pid = (x or 0 for x in usb_id(p))
        kennung = {} if self.text_family else self.identity()  # trennt NanoVNA V2 und LiteVNA
        text = ""
        if kennung.get("FW-Haupt") != 1:  # der NanoVNA V2 kennt keinen Textbefehl, ihm nichts davon schicken
            try:
                text = self.firmware_text()
            except Exception:  # Antwort nicht lesbar: dann zaehlt nur die USB-Kennung
                text = ""
        if self.text_family and getattr(self, "_plattform", None) is None:
            self.firmware_art()  # liest "info" (auch die Zeile Platform:)
        return geraete.erkenne(vid, pid, text, self.model() if self.text_family else "", kennung,
                               getattr(self, "_plattform", "") if self.text_family else "")

    def _dipstick_roh_einstellen(self):
        """DipStick-Lite (ab 2.1 test 5) schickt dem PC standardmaessig Werte, die es mit der eigenen Kalibrierung schon
        umgerechnet hat. SimpleVNA kalibriert selbst und braucht Rohwerte, sonst wuerde doppelt korrigiert ("pccal off").
        Aeltere DipStick-Staende kennen den Befehl nicht: dann bleibt alles wie es ist. Beim Schliessen kommt "pccal on" zurueck."""
        self._dipstick_pccal = False
        if self.text_family:
            return
        try:
            dipstick = "DipStick for LiteVNA 64" in self.firmware_text()
        except Exception:
            dipstick = False
        if not dipstick:
            return
        try:
            antwort = str(self._sprich("pccal off", 0.5, 2.5)).lower()
            self._dipstick_pccal = "pccal" in antwort and "off" in antwort
        except Exception:
            self._dipstick_pccal = False

    def _ist_v2(self):
        """True bei NanoVNA V2 / V2 Plus / Plus4 (Binaerprotokoll, aber kein LiteVNA)."""
        e = self.erkennung
        return bool(not self.text_family and e is not None and e.kandidaten
                    and all(p.protokoll == "v2" for p in e.kandidaten))

    def close(self):
        global IM_GERAET
        IM_GERAET = False
        if self.vna is not None:
            if self._ist_v2():  # NanoVNA V2: den USB-Betrieb beenden, sonst bleibt der Bildschirm stehen
                try:
                    with self.vna.serial.lock:
                        self.vna.serial.write(bytes((0x20, 0x26, 2)))
                        time.sleep(0.05)
                except Exception:
                    pass
            if getattr(self, "_dipstick_pccal", False):  # DipStick-Lite: wieder kalibrierte Werte fuer andere PC-Programme
                try:
                    self._sprich("pccal on", 0.4, 2.0)
                except Exception:
                    pass
            if self._pc_kal:  # das Geraet wieder auf seine eigene Kalibrierung stellen
                try:
                    self._sprich("cal on", 0.4, 2.0)
                except Exception:
                    pass
            try:
                self.vna.disconnect()
            except Exception:  # Geraet schon abgezogen
                pass
        self.vna = None
        self._pc_kal = False

    def _ask(self, request, count, timeout=1.0):
        """Befehl ans Geraet, genau count Bytes Antwort."""
        serial = self.vna.serial
        old = serial.timeout
        with serial.lock:
            serial.timeout = timeout
            try:
                serial.write(bytes(8))  # Protokoll in den Grundzustand
                time.sleep(0.05)
                serial.reset_input_buffer()
                serial.write(request)
                data = serial.read(count) if count else b""
            finally:
                serial.timeout = old
        if len(data) != count:
            raise IOError(_t("Das Gerät hat nicht vollständig geantwortet."))
        return data

    def firmware_text(self):
        """Versionszeile der Firmware ('' bei anderer Firmware)."""
        serial = self.vna.serial
        old = serial.timeout
        if self.text_family:
            # NanoVNA-Familie: "version" liefert z. B. "0.7.6" (SV4401A) oder "1.2.27".
            try:
                with serial.lock:
                    serial.reset_input_buffer()
                    serial.write(b"version\r")
                    time.sleep(0.3)
                    text = serial.read(serial.in_waiting or 1).decode("latin-1", "replace")
                    serial.reset_input_buffer()
                zeilen = [z.strip() for z in text.replace("\r", "\n").splitlines()
                          if z.strip() and not z.strip().startswith(("version", "ch>"))]
                return zeilen[0][:60] if zeilen else ""
            except Exception:
                return ""
        if self._ist_v2():  # NanoVNA V2: nur Binaerprotokoll, die Version steht in den Registern
            k = self.identity()
            return _t('NanoVNA V2, Firmware {0}.{1}').format(k.get('FW-Haupt', '?'), k.get('FW-Neben', '?')) if k else ""
        with serial.lock:
            serial.timeout = 0.5
            try:
                serial.write(bytes(8))
                time.sleep(0.1)
                serial.reset_input_buffer()
                serial.write(b"\rversion\r")
                text = serial.read(300).decode("latin-1", "replace")
                serial.reset_input_buffer()
            finally:
                serial.timeout = old
        return next((line.strip() for line in text.splitlines() if "for LiteVNA" in line), "")

    def uhr_abgleichen(self, text=None):
        """Gerätezeit auf die PC-Zeit stellen, wenn sie fehlt oder um mehr als eine Minute abweicht.
        Nur bei der SimpleVNA-Firmware (fremde Firmware kennt den Befehl nicht). Gibt 'gestellt',
        'stimmt' oder '' (nichts getan) zurück; die Uhr ist nur Zeitstempel für Dateien auf der SD."""
        import datetime
        try:
            if self.text_family or not re.search(r"SimpleVNA.*for LiteVNA", text if text is not None else self.firmware_text()):
                return ""
            serial = self.vna.serial
            old = serial.timeout
            with serial.lock:
                serial.timeout = 0.5
                try:
                    serial.write(bytes(8))
                    time.sleep(0.1)
                    serial.reset_input_buffer()
                    serial.write(b"\rtime\r")
                    time.sleep(0.4)
                    antwort = serial.read(200).decode("latin-1", "replace")
                    jetzt = datetime.datetime.now()
                    m = re.search(r"(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d)", antwort)
                    if m:
                        try:
                            if abs((datetime.datetime(*map(int, m.groups())) - jetzt).total_seconds()) <= 60:
                                return "stimmt"
                        except ValueError:
                            pass
                    serial.reset_input_buffer()
                    serial.write(jetzt.strftime("time %Y-%m-%d %H:%M:%S\r").encode())
                    time.sleep(0.4)
                    serial.read(200)
                    return "gestellt"
                finally:
                    serial.timeout = old
                    serial.reset_input_buffer()
        except Exception:
            return ""

    def identity(self):
        """Hardware-Kennung aus den Registern 0xF0 bis 0xF4 des NanoVNA-V2-Protokolls.
        Gibt auch bei einem Fehler zurueck, was bis dahin gelesen wurde (Name -> Zahl)."""
        out = {}
        if self.text_family:
            return out
        for name, reg in (("Bauart", 0xF0), ("Protokoll", 0xF1), ("Hardware", 0xF2),
                          ("FW-Haupt", 0xF3), ("FW-Neben", 0xF4)):
            try:
                out[name] = self._ask(bytes((0x10, reg)), 1, 0.3)[0]
            except (IOError, OSError, AttributeError, ValueError):
                break
        return out

    def grenzen(self):
        """(von Hz, bis Hz), was die Hardware sicher kann; bei mehreren moeglichen Geraeten der gemeinsame Teil.
        None, wenn nichts verbunden oder das Geraet ganz unbekannt ist."""
        e = self.erkennung
        if self.vna is None or e is None or not e.kandidaten:
            return None
        return max(p.fmin for p in e.kandidaten), min(p.fmax for p in e.kandidaten)

    ROH_GERAETE = ("nanovna_h4", "nanovna_h")  # liefern mit "cal off" echte Rohwerte (am H4 und am H mit Firmware 1.2.50 gemessen)

    @property
    def pc_kal(self):
        """True: SimpleVNA kalibriert dieses Textgeraet selbst (Rohwerte), die Plaetze im Geraet zaehlen nicht."""
        return bool(getattr(self, "_pc_kal", False))

    @property
    def kal_im_geraet(self):
        """True: das Geraet rechnet die Kalibrierung selbst und liefert fertige Werte."""
        return bool(self.text_family and not self.pc_kal)

    GERAETE_KAL = ("sv4401a",)  # Profile, bei denen die Kalibrierbefehle am echten Geraet geprueft sind

    def geraete_kal_moeglich(self):
        """True, wenn das Geraet sich ueber Befehle (cal open/short/load/thru/done) fuehren laesst."""
        pro = getattr(self.erkennung, "profil", None)
        return bool(self.text_family and pro is not None and pro.key in self.GERAETE_KAL)

    H4_MESSPLATZ = (3, 1_000_000, 30_000_000, 201)  # Platz, von Hz, bis Hz, Punkte (Plaetze 0 bis 2: Bandkalibrierungen)

    def _ist_h4(self):
        pro = getattr(self.erkennung, "profil", None)
        return bool(self.text_family and pro is not None and pro.key == "nanovna_h4")

    def geraete_mp_h4(self):
        """True beim H4 mit SimpleVNA- oder DipStick-Firmware: Die Messplatz-Kalibrierung liegt dort im Platz 3
        (1 bis 30 MHz). Die Plaetze 0 bis 2 mit den Bandkalibrierungen bleiben unberuehrt."""
        return bool(self._ist_h4() and not self.pc_kal and self.firmware_art() in ("simplevna", "dipstick"))

    def geraete_mp_moeglich(self):
        return self.geraete_kal_moeglich() or self.geraete_mp_h4()

    def _geraete_cal_woerter(self):
        serial = self.vna.serial
        with serial.lock:
            serial.reset_input_buffer()
            serial.write(b"cal\r")
            time.sleep(0.8)
            text = serial.read(serial.in_waiting or 1).decode("latin-1", "replace")
        zeilen = [z.strip() for z in text.replace("\r", "\n").splitlines() if z.strip()]
        zeilen = [z for z in zeilen if z != "cal" and not z.startswith("ch>")]
        return set(" ".join(zeilen).split())

    def geraete_cal_schritt(self, art, abbruch=None, fortschritt=None):
        """Loest einen Kalibrierschritt am Geraet aus (art: open, short, load, thru) und wartet, bis das Geraet
        ihn in `cal` meldet. Das Geraet piept und ist je Schritt etwa 10 bis 20 Sekunden beschaeftigt."""
        serial = self.vna.serial
        with serial.lock:
            serial.reset_input_buffer()
            serial.write(_t('cal {0}\r').format(art).encode())
        start = time.time()
        # Das Geraet meldet den Durchgang schon beim Start in `cal`, misst aber noch (Bild "perform thru
        # calibration"). Ein zu frueher `cal done` laesst es haengen. Darum erst still warten, dann nachfragen.
        mindest = 35 if art == "thru" else (4 if self._ist_h4() else 14)
        while time.time() - start < 90:
            if abbruch and abbruch():
                return False
            time.sleep(1)
            if fortschritt:
                fortschritt(min(0.95, (time.time() - start) / mindest))
            if time.time() - start < mindest:
                continue
            try:
                if art in self._geraete_cal_woerter():
                    if fortschritt:
                        fortschritt(1.0)
                    return True
            except Exception:
                continue  # das Geraet ist noch beschaeftigt
        raise IOError(_t("Das Gerät hat den Kalibrierschritt nicht bestätigt."))

    def geraete_cal_beginnen(self):
        """Stellt den ganzen Bereich des Geraets mit den meisten Punkten ein und beginnt neu. Eine Kalibrierung
        ueber alles (Anfang bis Ende, hoechste Punktzahl) vermeidet Luecken und Zwischenbereiche."""
        if self._ist_h4():  # Messplatz am H4: 1 bis 30 MHz, die Kalibrierung im Arbeitsspeicher wird verworfen
            _p, lo, hi, n = self.H4_MESSPLATZ
            serial = self.vna.serial
            self._aktiv = None  # danach laedt _platz_waehlen wieder den passenden Platz
            with serial.lock:
                serial.reset_input_buffer()
                serial.write(_t('sweep {0} {1} {2}\r').format(lo, hi, n).encode())
            time.sleep(1.5)
            with serial.lock:
                serial.reset_input_buffer()
                serial.write(b"cal reset\r")
            time.sleep(1.0)
            return
        pro = self.erkennung.profil
        serial = self.vna.serial
        self._umschalt_stand = None
        self.firmware_art()  # liest die groesste Punktzahl der Firmware (info: [p:NNN), z. B. 101 am NanoVNA-H
        punkte = min(int(pro.punkte[1]), int(getattr(self, "_pmax", None) or pro.punkte[1]))
        # Das Geraet braucht nach dem Umstellen des Bereichs einen Moment. Ein zu frueh gesendetes "cal reset" oder
        # "cal open" verschluckt es (am SV4401A: Schritt "Offen" ohne Piepen, die alte Kalibrierung blieb stehen).
        # Darum nach dem Zuruecksetzen nachsehen, ob wirklich keine Kalibrierung mehr eingetragen ist.
        for _versuch in range(4):
            with serial.lock:
                serial.reset_input_buffer()
                serial.write(_t('scan {0} {1} {2}\r').format(int(pro.fmin), int(pro.fmax), punkte).encode())
            time.sleep(3.0 + _versuch)
            with serial.lock:
                serial.reset_input_buffer()
                serial.write(b"cal reset\r")
            time.sleep(2.0)
            try:
                woerter = self._geraete_cal_woerter()
            except Exception:
                woerter = None
            if woerter is not None and not (woerter & {"open", "short", "load", "thru"}):
                time.sleep(1.0)
                return
            time.sleep(1.0)
        raise IOError(_t("Das Gerät hat die alte Kalibrierung nicht verworfen. Bitte Gerät aus- und wieder einschalten "
                         "und die Kalibrierung neu starten."))

    def geraete_cal_fertig(self, platz_speichern=None, art="port", ohne_thru=False):
        """Schliesst die Kalibrierung ab (`cal done`) und speichert sie im Geraet (`save n`), wenn gewuenscht.
        Gibt (Woerter aus `cal`, Platz oder None) zurueck."""
        serial = self.vna.serial
        self._umschalt_stand = None
        pause = 1.5 if self._ist_h4() else 3.0
        time.sleep(pause)  # dem Geraet nach dem letzten Schritt Ruhe lassen
        with serial.lock:
            serial.reset_input_buffer()
            serial.write(b"cal done\r")
        time.sleep(pause)
        woerter = self._geraete_cal_woerter()
        platz = None
        if platz_speichern is not None:
            # Ein "save" gleich nach "cal" verschluckt das Geraet manchmal: dann bleibt der alte Inhalt im Platz stehen.
            time.sleep(pause)
            with serial.lock:
                serial.reset_input_buffer()
                serial.write(_t('save {0}\r').format(int(platz_speichern)).encode())
            time.sleep(pause + 2.0)
            with serial.lock:  # Gegenprobe: den Platz zurueckladen, die Kalibrierung muss wieder da sein
                serial.reset_input_buffer()
                serial.write(_t('recall {0}\r').format(int(platz_speichern)).encode())
            time.sleep(3.0)
            ok = False
            for _ in range(5):
                try:
                    w = self._geraete_cal_woerter()
                    if {"load", "open", "short"} <= w or "cal'ed" in w:
                        ok = True
                        break
                except Exception:
                    pass  # das Geraet ist noch beschaeftigt
                time.sleep(1.5)
            if not ok:
                raise IOError(_t("Die Kalibrierung ließ sich im Gerät nicht speichern."))
            # Der zurueckgeladene Platz muss genau das enthalten, was eben kalibriert wurde (nicht den alten Inhalt).
            try:
                zurueck = self._geraete_cal_woerter()
            except Exception:
                zurueck = None
            if zurueck is not None and woerter and ({"load", "open", "short", "thru"} & zurueck) != ({"load", "open", "short", "thru"} & woerter):
                raise IOError(_t("Das Gerät hat die neue Kalibrierung nicht gespeichert. Bitte Gerät aus- und wieder einschalten und die Kalibrierung neu starten."))
            platz = int(platz_speichern)
            self.geraete_kal_merken(platz, art)
            if self._ist_h4():  # der neue Platz gehoert jetzt zur Liste, und er ist gerade geladen
                p, lo, hi, _n = self.H4_MESSPLATZ
                if getattr(self, "_plaetze", None) is not None:
                    self._plaetze = [x for x in self._plaetze if x[0] != p] + [(p, lo, hi)]
                self._aktiv = p
                self._h4_art = "messplatz"
        return woerter, platz

    def _geraete_kal_schluessel(self):
        pro = getattr(self.erkennung, "profil", None)
        return f"{pro.key if pro else 'text'}:{self.serial}"

    @staticmethod
    def _geraete_kal_datei():
        return data_dir() / "geraete_kal.json"

    def geraete_kal_lesen(self):
        try:
            return json.loads(self._geraete_kal_datei().read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def _geraete_kal_eintrag(self):
        """Pro Geraet: {"aktiv": art, "port": {"platz", "zeit"}, "messplatz": {...}}. Alte Dateien werden umgesetzt."""
        e = self.geraete_kal_lesen().get(self._geraete_kal_schluessel())
        if not e:
            return {}
        if "platz" in e:  # altes Format: ein Platz mit einer Art
            art = e.get("art") or "port"
            return {"aktiv": art, art: {"platz": e["platz"], "zeit": e.get("zeit", "")}}
        return e

    def geraete_kal_merken(self, platz, art="port"):
        """art: "port" (Kalibriersatz an den Anschluessen) oder "messplatz" (am Ende des Messkabels). Beide haben
        einen eigenen Speicherplatz im Geraet; die zuletzt gemachte ist die aktive."""
        daten = self.geraete_kal_lesen()
        e = self._geraete_kal_eintrag()
        e[art] = {"platz": int(platz), "zeit": time.strftime("%Y-%m-%d %H:%M")}
        e["aktiv"] = art
        daten[self._geraete_kal_schluessel()] = e
        self._geraete_kal_datei().write_text(json.dumps(daten, indent=1), "utf-8")

    # ---- H4: Generatorchip (Tabelle der Taktquelle) -------------------------------------------------------------
    @staticmethod
    def _h4_chip_datei():
        return data_dir() / "h4_generatorchip.json"

    def _h4_chip_schluessel(self):
        """Nur mit echter USB-Seriennummer gilt das Gemerkte fuer genau dieses Geraet; der Ersatzname gilt fuer alle."""
        s = self.serial or ""
        return f"nanovna_h4:{s}" if s and s != "NanoVNAH4" else ""

    def h4_chip_gemerkt(self):
        key = self._h4_chip_schluessel()
        if not key:
            return None
        try:
            return json.loads(self._h4_chip_datei().read_text("utf-8")).get(key, {}).get("chip")
        except (OSError, ValueError):
            return None

    def _h4_chip_merken(self, chip):
        key = self._h4_chip_schluessel()
        if not key:
            return
        try:
            daten = json.loads(self._h4_chip_datei().read_text("utf-8"))
        except (OSError, ValueError):
            daten = {}
        daten[key] = {"chip": int(chip), "zeit": time.strftime("%Y-%m-%d %H:%M")}
        self._h4_chip_datei().write_text(json.dumps(daten, indent=1), "utf-8")

    def _h4_zeilen(self, befehl, maxzeit=60.0):
        """Befehl an die H4-Firmware, Antwortzeilen ohne Echo und Eingabeaufforderung."""
        serial = self.vna.serial
        old = serial.timeout
        with serial.lock:
            serial.timeout = 0.3
            try:
                serial.reset_input_buffer()
                serial.write((befehl + "\r").encode())
                t0 = time.monotonic()
                puffer = b""
                while time.monotonic() - t0 < maxzeit and not puffer.endswith(b"ch> "):
                    puffer += serial.read(8192)
            finally:
                serial.timeout = old
        zeilen = [z.strip() for z in puffer.decode("latin-1", "replace").replace("\r", "\n").splitlines()]
        return [z for z in zeilen if z and z != befehl and not z.startswith("ch>")]

    def h4_chip_lesen(self):
        """Eingestellte Tabelle (0 bis 2) oder None, wenn die Firmware den Befehl "gen" nicht kennt."""
        for z in self._h4_zeilen("gen", 4.0):
            m = re.fullmatch(r"gen (\d)", z)
            if m:
                return int(m.group(1))
        return None

    def h4_chip_setzen(self, chip, dauerhaft=False):
        self._h4_zeilen(f"gen {int(chip)}" + (" 1" if dauerhaft else ""), 4.0)

    def _h4_kurve(self):
        """Rohe S11-Messung 900 bis 1500 MHz als Liste komplexer Zahlen."""
        a, b, n = H4_CHIP_BAND
        werte = []
        for z in self._h4_zeilen(f"scan {a} {b} {n} 15", 90.0):
            t = z.split()
            if len(t) >= 3:
                try:
                    float(t[0])
                    werte.append(complex(float(t[1]), float(t[2])))
                except ValueError:
                    pass
        return werte

    def h4_chip_abgleichen(self, abbruch=lambda: False):
        """Am Anfang jeder H4-Kalibrierung: probiert die drei Tabellen der Taktquelle, nimmt die mit der stärksten
        Reflexion im oberen Bereich (nur bei klarem Abstand), stellt sie im Geraet ein und merkt sie fuer genau dieses Geraet.
        Ist es nicht eindeutig, bleibt die Einstellung wie sie ist (oder die gemerkte). Gibt einen Satz fuer den
        Nutzer zurueck, bei anderen Geraeten oder Firmwares einen leeren Text. Bei Fehler oder Abbruch wird die Tabelle
        von vorher wieder eingestellt (nie bleibt still eine zufaellig zuletzt probierte Tabelle stehen)."""
        self.h4_chip_meldung = ""
        if not (self._ist_h4() and self.firmware_art() == "simplevna"):
            return ""
        vorher = None
        try:
            vorher = self.h4_chip_lesen()
            if vorher is None:
                return ""
            pegel = []
            for chip in range(3):
                if abbruch():
                    raise InterruptedError
                self.h4_chip_setzen(chip)
                pegel.append(h4_chip_pegel(self._h4_kurve()))
            self.h4_chip_pegel_werte = pegel
            wahl = h4_chip_waehlen(pegel)
            gemerkt = self.h4_chip_gemerkt()
            if wahl is not None:
                self.h4_chip_setzen(wahl, dauerhaft=(wahl != vorher))
                self._h4_chip_merken(wahl)
                if wahl == vorher:
                    text = _t('Generatorchip {0}: die Messung bestätigt die Einstellung.').format(H4_CHIPS[wahl])
                else:
                    text = _t('Generatorchip auf {0} umgestellt (vorher {1}): damit ist die Messung am stärksten.').format(H4_CHIPS[wahl], H4_CHIPS[vorher])
            else:
                rest = gemerkt if gemerkt is not None else vorher
                self.h4_chip_setzen(rest, dauerhaft=(rest != vorher))
                text = _t('Generatorchip {0}: die Messung konnte ihn nicht sicher bestimmen, die Einstellung bleibt. Bitte das Etikett hinten am Gerät prüfen (_MS = MS5351).').format(H4_CHIPS[rest])
            self.h4_chip_meldung = text
            return text
        except Exception as exc:
            if vorher is not None:   # zurueck auf die Tabelle von vorher, nicht dauerhaft veraendern
                try:
                    self.h4_chip_setzen(vorher)
                except Exception:
                    pass
            if isinstance(exc, InterruptedError):
                self.h4_chip_meldung = ""
                return ""
            self.h4_chip_meldung = _t('Generatorchip {0}: die Prüfung ging schief, die Einstellung bleibt wie sie war. Bitte das Etikett hinten am Gerät prüfen (_MS = MS5351).').format(
                H4_CHIPS[vorher] if vorher is not None else "")
            return self.h4_chip_meldung

    h4_chip_meldung = ""
    h4_chip_pegel_werte = None   # Pegel je Tabelle der letzten Pruefung (fuer Protokoll und Tests)

    def geraete_kal_art(self):
        """Welche Kalibrierung gerade im Geraet aktiv ist: "port", "messplatz" oder "" (noch keine ueber SimpleVNA)."""
        if self._ist_h4():  # beim H4 waehlt das Programm die Bandkalibrierung selbst, nur der Messplatz ist ein Zustand
            return getattr(self, "_h4_art", "port")
        return self._geraete_kal_eintrag().get("aktiv", "")

    def geraete_kal_platz(self, art=None):
        """Speicherplatz der Kalibrierung `art` (ohne Angabe: der aktiven) oder None."""
        e = self._geraete_kal_eintrag()
        art = art or e.get("aktiv", "")
        return (e.get(art) or {}).get("platz") if art else None

    def geraete_kal_umschalten(self, art):
        """Schaltet das Geraet auf die Kalibrierung `art` um (`recall`), falls sie nicht schon aktiv ist.
        Gibt False zurueck, wenn es dafuer keine mit SimpleVNA gemachte Kalibrierung gibt."""
        if self._ist_h4():  # den Platz laedt _platz_waehlen beim naechsten Messen
            if art == "messplatz" and self.geraete_kal_platz("messplatz") is None:
                return False
            self._h4_art = art
            return True
        platz = self.geraete_kal_platz(art)
        if platz is None:
            return False
        # Immer ausdruecklich den richtigen Platz laden (kein "ist schon aktiv"-Ueberspringen): das Geraet kann
        # zwischendurch einen anderen Zustand haben, ohne dass das Programm es merkt. Nur bei Dauermessung
        # (Messung im Abstand weniger Sekunden) wird nicht jedes Mal neu geladen.
        letzte = getattr(self, "_umschalt_stand", None)
        if letzte and letzte[:2] == (art, int(platz)) and time.time() - letzte[2] < 20:
            return True
        serial = self.vna.serial
        with serial.lock:
            serial.reset_input_buffer()
            serial.write(_t('recall {0}\r').format(int(platz)).encode())
        time.sleep(3.0)
        ok = False
        woerter = set()
        for _ in range(8):  # das Geraet ist nach dem Laden noch kurz beschaeftigt
            try:
                woerter = self._geraete_cal_woerter()
                if {"load", "open", "short"} <= woerter:
                    ok = True
                    break
            except Exception:
                pass
            time.sleep(2.0)
        if not ok:
            raise IOError(_t("Die Kalibrierung ließ sich nicht aus dem Gerät laden."))
        if art == "messplatz" and "thru" in woerter:  # Messplatz wird ohne Durchgang kalibriert: ein Durchgang = alter Inhalt
            raise IOError(_t("Die Messplatz-Kalibrierung im Gerät ist veraltet oder unvollständig. Bitte den Messplatz neu kalibrieren."))
        daten = self.geraete_kal_lesen()
        e = self._geraete_kal_eintrag()
        e["aktiv"] = art
        daten[self._geraete_kal_schluessel()] = e
        self._geraete_kal_datei().write_text(json.dumps(daten, indent=1), "utf-8")
        self._umschalt_stand = (art, int(platz), time.time())
        return True

    def cal_step(self, n):
        """Sagt dem Geraet, welcher Kalibrierschritt laeuft (1 offen, 2 Kurzschluss, 3 Dummy, 4 Durchgang, 0 keiner).
        Ab Firmware 1.8 zeigt das Geraet den Schritt auf seinem Bildschirm. Aeltere Firmware ignoriert es."""
        if self.vna is None or self.text_family or self._ist_v2():
            return
        try:
            serial = self.vna.serial
            with serial.lock:
                serial.write(bytes((0x20, 0xEF, int(n))))
        except Exception:
            pass

    def battery(self):
        """Akkuspannung in Volt (Register 0x5C der SimpleVNA-Firmware, Millivolt)."""
        if self.text_family or self._ist_v2():
            raise NichtUnterstuetzt(_t('Das Gerät ({0}) meldet die Akkuspannung nicht an das Programm.').format(self.model()))
        return int.from_bytes(self._ask(bytes((0x11, 0x5C)), 2), "little") / 1000

    def zustand_text(self):
        """Text fuer die Seite "Gerät": was am Anschluss haengt, Firmware und (wenn das Geraet es meldet) Akku."""
        if self.text_family or self._ist_v2():
            pro = getattr(self.erkennung, "profil", None)
            name = pro.name if pro is not None else self.model()
            fw = ""
            try:
                fw = self.firmware_text()
            except Exception:
                pass
            return (f"{name} an {self.port}" + (_t('\nFirmware: {0}').format(fw) if fw else "")
                    + _t("\nAkkuspannung: dieses Gerät meldet sie nicht an das Programm."))
        volt = self.battery()
        pro = getattr(self.erkennung, "profil", None)
        name = pro.name.replace("Zeenko ", "") if pro is not None else "LiteVNA"
        return (_t('{0} an {1}\nAkkuspannung: ').format(name, self.port) + _t('{0:.2f} Volt').format(volt).replace(".", DEZ)
                + _t(" (voll etwa 4,2 Volt, leer etwa 3,3 Volt)"))

    def screenshot(self):
        """Geraetebildschirm als (Breite, Hoehe, RGB565-Bytes, hohes Byte zuerst)."""
        if self.text_family:
            raise NichtUnterstuetzt(_t('Das Bildschirmfoto ist für das Gerät ({0}) noch nicht eingebaut.').format(self.model()))
        serial = self.vna.serial
        with serial.lock:
            try:
                head = self._ask(bytes((0x20, 0xEE, 0)), 5, 3.0)
            except IOError:
                if self._ist_v2():  # erst die Firmware von DiSlord kann das, die von NanoRFE nicht
                    raise NichtUnterstuetzt(_t("Diese Firmware des NanoVNA V2 liefert kein Bildschirmfoto."))
                raise
            width, height = int.from_bytes(head[:2], "little"), int.from_bytes(head[2:4], "little")
            if not (0 < width <= 1024 and 0 < height <= 1024 and head[4] == 16):
                raise NichtUnterstuetzt(_t("Diese Firmware liefert kein Bildschirmfoto."))
            old = serial.timeout
            serial.timeout = 10
            try:
                data = serial.read(width * height * 2)
            finally:
                serial.timeout = old
        if len(data) != width * height * 2:
            raise IOError(_t("Das Bildschirmfoto kam unvollständig an."))
        return width, height, data

    @property
    def text_family(self):
        """True bei Geraeten mit der Textsprache der NanoVNA-Familie (NanoVNA-F V2, SV4401A, H, H4 ...).
        Der LiteVNA 64 und die V2-Familie sprechen dagegen das Binaerprotokoll."""
        return self.vna is not None and hasattr(self.vna, "sweep_method")

    def model(self):
        return getattr(self.vna, "name", "") or "VNA"

    def firmware_art(self):
        """Welche Firmware auf einem Geraet der NanoVNA-Textfamilie laeuft (liest nur "info"):
        "simplevna" (unsere deutsche H4-Firmware), "dipstick", "original" oder "" (nicht lesbar)."""
        if not self.text_family:
            return ""
        if getattr(self, "_fwart", None) is not None:
            return self._fwart
        if GUI_FADEN and threading.get_ident() == GUI_FADEN:
            return ""   # im Fenster-Faden nie auf den USB-Anschluss warten; das Ergebnis wird beim Verbinden im Hintergrund gelesen
        art = ""
        try:
            serial = self.vna.serial
            old = serial.timeout
            with serial.lock:
                serial.timeout = 0.4
                try:
                    serial.reset_input_buffer()
                    serial.write(b"info\r\n")
                    time.sleep(0.4)
                    text = serial.read(2000).decode("latin-1", "replace")
                    serial.reset_input_buffer()
                finally:
                    serial.timeout = old
            m = re.search(r"\[p:(\d+)", text)
            self._pmax = int(m.group(1)) if m else None
            mp = re.search(r"Platform:\s*(\S+)", text)
            self._plattform = mp.group(1) if mp else ""
            self._fwinfo = text
            if "SimpleVNA" in text:
                art = "simplevna"
            elif "Dude Tested" in text or "DipStick" in text:
                art = "dipstick"
            elif "Version:" in text or "Board:" in text:
                art = "original"
        except Exception:  # Geraet antwortet nicht: dann bleibt es unbekannt
            art = ""
        self._fwart = art
        return art

    def h4_firmware_version(self):
        """Version der SimpleVNA-Firmware im H4 als Text ("1.1"), sonst ''. Die erste Fassung (19.12.2026) meldete "V1.0"."""
        if self.firmware_art() != "simplevna":
            return ""
        m = re.search(r"SimpleVNA H4 V(\d+(?:\.\d+)*)", getattr(self, "_fwinfo", "") or "")
        return m.group(1) if m else ""

    def _sprich(self, befehl, warte=0.4, maxzeit=4.0):
        """Textbefehl an ein Geraet der NanoVNA-Familie, Antwort als ein Text (nur fuer Befehle ohne Messung)."""
        serial = self.vna.serial
        old = serial.timeout
        with serial.lock:
            serial.timeout = 0.2
            try:
                serial.reset_input_buffer()
                serial.write((befehl + "\r\n").encode())
                t0 = last = time.monotonic()
                puffer = b""
                while time.monotonic() - t0 < maxzeit:
                    d = serial.read(2048)
                    if d:
                        puffer += d
                        last = time.monotonic()
                    elif time.monotonic() - last > warte:
                        break
            finally:
                serial.timeout = old
        return " ".join(puffer.decode("latin-1", "replace").split())

    def kal_plaetze(self):
        """Kalibrierplaetze (Bandkalibrierungen) von SimpleVNA-/DipStick-Firmware: Liste (Platz, von Hz, bis Hz).
        Leer bei anderen Geraeten. Liest einmal, indem die Plaetze kurz geladen werden (nur lesend am Geraet)."""
        if not self.text_family or self.pc_kal or self.firmware_art() not in ("simplevna", "dipstick"):
            return []
        pro = getattr(self.erkennung, "profil", None)
        if pro is None or pro.key not in ("nanovna_h4", "nanovna_h"):
            return []  # DipStick auf dem NanoVNA-F V2 hat kein "recall": dort keine Plaetze abfragen
        if getattr(self, "_plaetze", None) is not None:
            return self._plaetze
        vorher = re.findall(r"sweep (\d+) (\d+)", self._sprich("sweep"))
        plaetze = []
        for n in range(0, 7):
            antwort = self._sprich(_t('recall {0}').format(n), 0.6, 5.0)
            if "Err" in antwort:
                continue
            m = re.search(r"sweep (\d+) (\d+)", self._sprich("sweep"))
            if m:
                plaetze.append((n, int(m.group(1)), int(m.group(2))))
        self._plaetze = plaetze
        self._aktiv = None
        if vorher:  # den Platz wieder laden, der vorher aktiv war (gleicher Bereich)
            v = (int(vorher[0][0]), int(vorher[0][1]))
            for n, lo, hi in plaetze:
                if (lo, hi) == v:
                    self._sprich(_t('recall {0}').format(n), 0.6, 5.0)
                    self._aktiv = n
                    break
        return plaetze

    def _aktive_plaetze(self):
        """Die Plaetze, aus denen beim Messen gewaehlt wird: bei aktivem Messplatz nur dieser, sonst alle
        Bandkalibrierungen ohne den Messplatz-Platz."""
        mp = self.geraete_kal_platz("messplatz") if self._ist_h4() else None
        if mp is not None and getattr(self, "_h4_art", "port") == "messplatz":
            return [p for p in self._plaetze if p[0] == mp]
        return [p for p in self._plaetze if p[0] != mp]

    def _platz_waehlen(self, start, stop):
        """Schaltet am Geraet auf die Bandkalibrierung, die den Bereich abdeckt."""
        plaetze = self._aktive_plaetze()
        passend = [(hi - lo, n) for n, lo, hi in plaetze if lo - 1e3 <= start and stop <= hi + 1e3]
        if not passend and getattr(self, "_h4_art", "port") == "messplatz" and self._ist_h4():
            raise IOError(_t("Die Messplatz-Kalibrierung gilt nur von 1 MHz bis 30 MHz. Für andere Bereiche den "
                          "Bereich verkleinern oder die normale Kalibrierung nehmen."))
        if not passend:
            bereiche = ", ".join(_t('{0} bis {1}').format(fmt_freq(lo), fmt_freq(hi)) for _, lo, hi in plaetze) or _t("keine")
            raise IOError(_t("Das Gerät ist für diesen Bereich nicht kalibriert.\nKalibrierte Bereiche: ") + bereiche
                          + _t(".\nBitte am Gerät dafür eine Kalibrierung machen und speichern."))
        # Die Platzfolge der Firmware (0 HF, 1 VHF/UHF, 2 LoRa) hat Vorrang: Plaetze ab 3 sind Handarbeit (z. B. eine
        # Kalibrierung am Kabelende) und duerfen die normale Messung nie still uebernehmen.
        n = min(passend, key=lambda t: (t[1] >= 3, t[0]))[1]
        if n != getattr(self, "_aktiv", None):
            antwort = self._sprich(_t('recall {0}').format(n), 0.6, 5.0)
            if re.search(r"\berr|error|unknown|invalid|usage", antwort, re.I):
                self._aktiv = None
                raise IOError(_t('Das Gerät hat den Kalibrierplatz {0} nicht geladen.\nAntwort: {1}').format(n, antwort[:60]))
            time.sleep(0.3)
            self._aktiv = n

    def bereich_anpassen(self, start, stop):
        """Bei Geraeten mit Bandkalibrierungen: Messbereich auf einen kalibrierten Bereich legen.
        Vorher fuer jedes Geraet: nie ausserhalb dessen messen, was die Hardware kann (Grenzen aus dem Profil)."""
        self.bereich_hinweis = ""
        grenzen = self.grenzen()
        if grenzen is not None:
            fmin, fmax = grenzen
            if start >= fmax or stop <= fmin:
                raise IOError(_t('Dieses Gerät misst nur von {0} bis {1}.\nBitte einen Bereich darin wählen.').format(fmt_freq(fmin), fmt_freq(fmax)))
            if start < fmin or stop > fmax:
                start, stop = float(max(start, fmin)), float(min(stop, fmax))
                self.bereich_hinweis = (_t('Gemessen wurde nur von {0} bis {1}, denn weiter reicht dieses Gerät nicht.').format(fmt_freq(start), fmt_freq(stop)))
        if not self.text_family or self.pc_kal:
            return start, stop
        plaetze = self.kal_plaetze()
        if plaetze:
            plaetze = self._aktive_plaetze()
        if not plaetze or any(lo - 1e3 <= start and stop <= hi + 1e3 for _, lo, hi in plaetze):
            return start, stop
        besser = max(plaetze, key=lambda p: max(0, min(stop, p[2]) - max(start, p[1])))
        lo, hi = max(start, besser[1]), min(stop, besser[2])
        if hi <= lo:  # kein Platz deckt auch nur einen Teil ab: nicht einfach ein anderes Band messen
            bereiche = ", ".join(_t('{0} bis {1}').format(fmt_freq(a), fmt_freq(b)) for _, a, b in plaetze)
            raise IOError(_t("Das Gerät ist für diesen Bereich nicht kalibriert.\nKalibrierte Bereiche: ") + bereiche
                          + _t(".\nBitte am Gerät dafür eine Kalibrierung machen und speichern."))
        self.bereich_hinweis = _t('Gemessen wurde nur von {0} bis {1}, denn nur dort ist das Gerät kalibriert.').format(fmt_freq(lo), fmt_freq(hi))
        return float(lo), float(hi)

    def chunk_size(self, points):
        """Punkte je Messabschnitt. LiteVNA: wie bisher. Textsprache: nur Anzahlen, die das Geraet kennt."""
        if not self.text_family:
            return min(CHUNK, points)
        valid = sorted(getattr(self.vna, "valid_datapoints", (101,)))
        self.firmware_art()  # liest auch die groesste Punktzahl der Firmware (info: [p:NNN)
        pmax = getattr(self, "_pmax", None)
        if pmax:
            valid = [n for n in valid if n <= pmax] or valid[:1]
        fit = [n for n in valid if n <= points]
        if not fit:
            raise IOError(_t('Dieses Gerät misst mindestens {0} Punkte.').format(valid[0]))
        return fit[-1]

    def _segment_text(self, start, stop, points, part=None, cancelled=lambda: False):
        """Messabschnitt ueber die Textsprache der NanoVNA-Familie (ueber die Geraeteklasse von NanoVNA-Saver).
        Das Geraet liefert die Werte mit seiner eigenen Kalibrierung."""
        if cancelled():
            return None
        vna = self.vna
        if self.kal_plaetze():
            self._platz_waehlen(start, stop)
        vna.datapoints = int(points)
        s11 = s21 = None
        for versuch in range(3):  # neuere Firmware (SV4401A 0.7.x) braucht nach "scan" laenger und meldet "scan failed"
            vna.setSweep(int(start), int(stop))
            time.sleep(0.1 + 0.004 * points + 0.4 * versuch)  # das Geraet braucht einen Moment fuer den Durchlauf
            if vna.sweep_method != "scan_mask":
                freqs = vna.read_frequencies()
                step = (stop - start) / max(points - 1, 1)
                if len(freqs) != points or abs(freqs[0] - start) > max(step, 1e3) or abs(freqs[-1] - stop) > max(step, 1e3):
                    if versuch == 2:
                        raise IOError(_t("Das Gerät hat nicht den gewünschten Frequenzbereich gemessen.\nBitte noch einmal messen."))
                    continue
            if cancelled():
                return None
            try:
                s11 = np.array(vna.readValues("data 0"), complex)
                s21 = np.array(vna.readValues("data 1"), complex)
            except IOError:
                if versuch == 2:
                    raise
                continue
            if len(s11) == points and len(s21) == points:
                break
            if versuch == 2:
                raise IOError(_t("Das Gerät hat unvollständige Daten geliefert."))
        if len(s11) != points or len(s21) != points:
            raise IOError(_t("Das Gerät hat unvollständige Daten geliefert."))
        bad = ~(np.isfinite(s11) & np.isfinite(s21))
        if bad.any():
            freqs = np.linspace(start, stop, points)
            gut = ~bad
            teile, i = [], 0
            while i < points:  # zusammenhaengende Bereiche mit Werten
                if gut[i]:
                    j = i
                    while j + 1 < points and gut[j + 1]:
                        j += 1
                    teile.append(_t('{0} bis {1}').format(fmt_freq(freqs[i]), fmt_freq(freqs[j])))
                    i = j + 1
                else:
                    i += 1
            if not teile:
                gueltig = _t("In diesem Bereich liefert es gar keine Werte.")
            elif len(teile) <= 2:
                gueltig = _t("Werte gibt es nur von ") + _t(" und von ").join(teile) + "."
            else:
                gueltig = _t('Werte gibt es nur in {0} kleinen Stücken, zuerst von {1}.').format(len(teile), teile[0])
            raise IOError(_t("Das Gerät ist in diesem Bereich nicht kalibriert.\n") + gueltig
                          + _t("\nBitte am Gerät selbst über den ganzen Bereich kalibrieren (Load, Open, Short) und speichern."))
        if part:
            part(s11, s21)
        return s11, s21

    def segment(self, start, stop, points, part=None, cancelled=lambda: False):
        """Bis zu 255 Punkte messen. part(s11, s21) bekommt laufend die schon gemessenen Punkte.

        Die Befehle gehen ohne feste Wartezeiten ans Geraet; gemessen wird dort unveraendert.
        Liefert None, wenn abgebrochen wurde.
        """
        if self.text_family:
            return self._segment_text(start, stop, points, part, cancelled)
        serial = self.vna.serial
        step = (stop - start) / (points - 1)
        s11 = np.zeros(points, complex)
        s21 = np.zeros(points, complex)
        raw, done, shown = b"", 0, time.monotonic()
        with serial.lock:
            old = serial.timeout
            serial.timeout = 0.05
            try:
                serial.reset_input_buffer()
                # NanoVNA V2: Werte je Frequenz ausdruecklich auf 1 (wie NanoVNA-Saver), der Startwert ist dort 0
                je_freq = pack("<BBH", 0x21, 0x22, 1) if self._ist_v2() else b""
                serial.write(bytes(8) + pack("<BBQ", 0x23, 0x00, int(start)) + pack("<BBQ", 0x23, 0x10, int(step))
                             + pack("<BBH", 0x21, 0x20, points) + je_freq + pack("<BBB", 0x20, 0x30, 0))
                serial.write(pack("<BBB", 0x18, 0x30, points))
                last = time.monotonic()
                while done < points:
                    if cancelled():
                        serial.write(pack("<BBB", 0x20, 0x30, 0))  # Geraet soll aufhoeren
                        time.sleep(0.1)
                        serial.reset_input_buffer()
                        return None
                    got = serial.read(max(32, min(serial.in_waiting, (points - done) * 32)))
                    if got:
                        last = time.monotonic()
                    elif time.monotonic() - last > 3:
                        raise IOError(_t("Das Gerät hat unvollständige Daten geliefert."))
                    raw += got
                    while len(raw) >= 32 and done < points:
                        fr, fi, ar, ai, br, bi, index = unpack_from("<iiiiiih", raw)
                        point_flags = raw[26]
                        raw = raw[32:]
                        if index != done:
                            raise IOError(_t("Das Gerät hat fehlerhafte Daten geliefert."))
                        if not (fr or fi) and point_flags & 4:
                            # SimpleVNA-Firmware ab V1.9: Bereich vom Geraet abgelehnt (PF_RANGE)
                            raise IOError(_t('Das Gerät hat den Bereich ab {0} abgelehnt.\nDieser Frequenzbereich liegt außerhalb dessen, was das Gerät messen kann. Bitte Start und Ende prüfen.').format(fmt_freq(start)))
                        if not (fr or fi):
                            raise IOError(_t('Messfehler am Gerät bei {0}.\nDie Messung wurde abgebrochen, damit kein falscher Wert angezeigt wird. Bitte noch einmal messen.').format(fmt_freq(start + step * done)))
                        if point_flags:
                            self.doubt += 1
                            self.doubt_freqs.append(start + step * done)
                        s11[done] = complex(ar, ai) / complex(fr, fi)
                        s21[done] = complex(br, bi) / complex(fr, fi)
                        done += 1
                    if part and done and time.monotonic() - shown > 0.1:
                        shown = time.monotonic()
                        part(s11[:done], s21[:done])
            finally:
                serial.timeout = old
        return s11, s21


# Messzeit je Punkt (Sekunden), vom Programm bei jeder Messung am jeweiligen Geraet gelernt.
PUNKTZEIT_START = {"nanovna_h4": 0.0082, "nanovna_v2": 0.0104, "litevna64": 0.022}   # Vorgabe bis zur ersten Messung (H4: 8,2 ms, 1801 Punkte in 14,8 s; SAA2N: 10,4 ms; LiteVNA 64: aus 4 min je Schritt bei 10861 Punkten)


def _punktzeit_datei():
    return data_dir() / "punktzeiten.json"


def _geraet_schluessel(device):
    try:
        return str(device.erkennung.profil.key)
    except AttributeError:
        return ""


def punktzeit_merken(device, sekunden):
    key = _geraet_schluessel(device)
    if not key or not 0 < sekunden < 5:
        return
    try:
        import json
        d = {}
        if _punktzeit_datei().exists():
            d = json.loads(_punktzeit_datei().read_text(encoding="utf-8"))
        alt = d.get(key)
        d[key] = round(sekunden if not alt else 0.5 * alt + 0.5 * sekunden, 5)   # glaettet Ausreisser
        _punktzeit_datei().write_text(json.dumps(d), encoding="utf-8")
    except (OSError, ValueError):
        pass


def punktzeit(device):
    """Sekunden je Messpunkt am angeschlossenen Geraet, oder None, wenn noch nichts bekannt ist."""
    key = _geraet_schluessel(device)
    try:
        import json
        d = json.loads(_punktzeit_datei().read_text(encoding="utf-8")) if _punktzeit_datei().exists() else {}
    except (OSError, ValueError):
        d = {}
    return d.get(key) or PUNKTZEIT_START.get(key)


def sweep(device, start, stop, points, progress=None, cancelled=lambda: False, partial=None):
    """Messung in Haeppchen; liefert Frequenzen, S11, S21 (unkalibriert)."""
    if hasattr(device, "bereich_anpassen"):
        start, stop = device.bereich_anpassen(start, stop)
    # Das Geraet misst bei start + k * Schritt mit ganzzahligem Schritt: dieselbe Achse hier
    step = int((stop - start) // (points - 1)) if points > 1 else 0
    if points > 1 and step < 1:
        raise IOError(_t("Der Bereich ist zu schmal für so viele Punkte. Weniger Punkte oder einen breiteren Bereich wählen."))
    freqs = (round(start) + step * np.arange(points)).astype(float)
    s11 = np.zeros(points, complex)
    s21 = np.zeros(points, complex)
    try:
        size = device.chunk_size(points)
    except IOError:
        gueltig = sorted(getattr(getattr(device, "vna", None), "valid_datapoints", None) or (0,))
        if not getattr(device, "text_family", False) or gueltig[0] <= points:
            raise
        # Geraet misst mindestens gueltig[0] Punkte: so messen und auf die gewuenschten Punkte umrechnen
        got = sweep(device, start, stop, gueltig[0], progress, cancelled)
        if got is None:
            return None
        f2, a, b = got
        def auf(v):
            return np.interp(freqs, f2, v.real) + 1j * np.interp(freqs, f2, v.imag)
        return freqs, auf(a), auf(b)
    starts = list(range(0, points - size + 1, size))
    if starts[-1] + size < points:
        starts.append(points - size)
    t_start = time.monotonic()
    for n, i in enumerate(starts):
        if cancelled():
            return None

        def part(a, b, i=i, n=n):
            k = i + len(a)
            s11[i:k], s21[i:k] = a, b
            if progress:
                progress((n + len(a) / size) / len(starts))
            if partial:
                partial(freqs, s11[:k].copy(), s21[:k].copy())

        got = device.segment(float(freqs[i]), float(freqs[i + size - 1]), size, part, cancelled)
        if got is None:
            return None
        s11[i:i + size], s21[i:i + size] = got
        if progress:
            progress((n + 1) / len(starts))
    if points >= 100:
        punktzeit_merken(device, (time.monotonic() - t_start) / (len(starts) * size))
    return freqs, s11, s21


def sweep_advanced(device, start, stop, points, averages=1, discard=0, log=False, progress=None,
                   cancelled=lambda: False, partial=None):
    """Mehrfach messen, Ausreisser verwerfen, mitteln; wahlweise logarithmische Abschnitte."""
    hinweis = ""
    if log and hasattr(device, "bereich_anpassen"):
        start, stop = device.bereich_anpassen(start, stop)  # einmal fuer alles, nicht je Teilstueck
        hinweis = getattr(device, "bereich_hinweis", "")
    if log:
        # Das Geraet misst je Abschnitt gleichmaessig; viele kurze Abschnitte naehern die Teilung an
        n = max(1, min(points // 11, 20))
        edges = np.geomspace(start, stop, n + 1)
        parts = []
        for k in range(n):
            per = points // n + (1 if k < points % n else 0)
            hi = edges[k + 1] - (edges[k + 1] - edges[k]) / per if k < n - 1 else stop
            parts.append((edges[k], hi, per))
    else:
        parts = [(start, stop, points)]
    runs = []
    for r in range(averages):
        fs, a, b = [], [], []
        for k, (lo, hi, pts) in enumerate(parts):
            got = sweep(device, lo, hi, pts,
                        (lambda p, r=r, k=k: progress((r + (k + p) / len(parts)) / averages)) if progress else None,
                        cancelled, partial if averages == 1 and not log else None)
            if got is None:
                return None
            fs.append(got[0])
            a.append(got[1])
            b.append(got[2])
        runs.append((np.concatenate(fs), np.concatenate(a), np.concatenate(b)))
    f = runs[0][0]
    if hinweis:
        device.bereich_hinweis = hinweis
    if len(f) > 1 and np.any(np.diff(f) <= 0):
        raise IOError(_t("Die Teilmessungen passen nicht zusammen. Bitte ohne logarithmische Teilung messen."))
    out = []
    for n in (1, 2):
        stack = np.array([r[n] for r in runs])
        keep = max(1, len(runs) - discard)
        order = np.argsort(np.abs(stack - stack.mean(axis=0)), axis=0)[:keep]
        out.append(np.take_along_axis(stack, order, axis=0).mean(axis=0))
    return f, out[0], out[1]


def load_touchstone(path):
    """S1P oder S2P lesen -> (Frequenzen, S11, S21)."""
    scale, mode, ref, rows = 1e9, "MA", 50.0, []
    path = Path(path)
    if path.stat().st_size > MAX_DATEI:
        raise ValueError(_t('Die Datei ist zu groß ({0} MB, erlaubt sind {1} MB).').format(path.stat().st_size // 1_000_000, MAX_DATEI // 1_000_000))
    for n, line in enumerate(path.read_text(encoding="latin-1").splitlines(), 1):
        line = line.split("!")[0].strip()
        if not line:
            continue
        if line.startswith("#"):
            t = line[1:].upper().split()
            scale = next((v for k, v in (("GHZ", 1e9), ("MHZ", 1e6), ("KHZ", 1e3), ("HZ", 1)) if k in t), 1e9)
            mode = next((m for m in ("RI", "MA", "DB") if m in t), "MA")
            if any(p in t for p in ("Y", "Z", "H", "G")):
                raise ValueError(_t("Nur S-Parameter-Dateien werden unterstützt (Kopfzeile mit S, nicht Y, Z, H oder G)."))
            if "R" in t[:-1]:
                ref = float(t[t.index("R") + 1])
            continue
        try:
            rows.append([float(x) for x in line.split()])
        except ValueError:
            raise ValueError(_t('Zeile {0} ist keine Messzeile: {1!r}').format(n, line[:40])) from None
    if not rows or ref != 50.0:
        raise ValueError(_t("Keine lesbaren 50-Ohm-Messdaten in der Datei."))
    if len({len(r) for r in rows}) != 1 or len(rows[0]) not in (3, 9):
        raise ValueError(_t("Die Zeilen der Datei haben unterschiedlich viele Spalten oder nicht 3 (S1P) bzw. 9 (S2P)."))
    if len(rows) < 2:
        raise ValueError(_t("Die Datei enthält nur einen Messpunkt. Gebraucht werden mindestens zwei."))

    def cplx(x, y):
        if mode == "RI":
            return x + 1j * y
        mag = 10 ** (x / 20) if mode == "DB" else x
        return mag * np.exp(1j * np.radians(y))

    t = np.array(rows).T
    f = t[0] * scale
    if not np.all(np.isfinite(t)) or np.any(np.diff(f) <= 0):
        raise ValueError(_t("Die Frequenzen müssen aufsteigend sein, und alle Werte müssen Zahlen sein."))
    with np.errstate(all="ignore"):
        s11 = cplx(t[1], t[2])
        s21 = cplx(t[3], t[4]) if len(t) >= 5 else np.zeros_like(s11)
    if not (np.all(np.isfinite(s11)) and np.all(np.isfinite(s21))):
        raise ValueError(_t("Die Messwerte in der Datei sind zu groß oder keine gültigen Zahlen."))
    return f, s11, s21


def interp(x, xp, fp):
    return np.interp(x, xp, fp.real) + 1j * np.interp(x, xp, fp.imag)


def interp_stufe(x, xp, fp):
    """Wie interp, aber getrennt unterhalb und ab 100 MHz (Synthesizerwechsel des LiteVNA 64), wenn die
    Kalibrierpunkte auf beiden Seiten mindestens zwei Stuetzpunkte haben; sonst wie bisher."""
    x = np.asarray(x, float)
    xp = np.asarray(xp, float)
    tief = xp < STUFE_HZ
    if x.ndim != 1 or tief.sum() < 2 or (~tief).sum() < 2:
        return interp(x, xp, fp)
    out = np.empty(x.shape, complex)
    m = x < STUFE_HZ
    if m.any():
        out[m] = interp(x[m], xp[tief], fp[tief])
    if (~m).any():
        out[~m] = interp(x[~m], xp[~tief], fp[~tief])
    return out


class Calibration:
    """Offen/Kurzschluss/Dummyload an Port 1, wahlweise Isolation und Durchgang."""

    KEYS = ("freq", "open", "short", "load", "through", "isolation", "thrurefl")
    # Werte der Normale; 0 bedeutet ideal
    STD = {"load_r": 50.0, "load_l_nh": 0.0, "load_c_pf": 0.0, "open_c_ff": 0.0, "open_ps": 0.0,
           "short_l_ph": 0.0, "short_ps": 0.0,
           # genauere Normale (Kalibrierkits mit Datenblatt): höhere Glieder, Leitungsverlust, Durchgang
           "open_c1": 0.0, "open_c2": 0.0, "open_c3": 0.0, "open_loss": 0.0, "open_z0": 50.0,
           "short_l1": 0.0, "short_l2": 0.0, "short_l3": 0.0, "short_loss": 0.0, "short_z0": 50.0,
           "thru_ps": 0.0, "thru_loss": 0.0}

    def __init__(self):
        self.freq = None
        self.open = self.short = self.load = None
        self.through = self.isolation = self.thrurefl = None
        self.std = dict(self.STD)
        self.kit = ""  # Name des gewählten Kalibriersets, leer = mitgeliefertes (ideale Werte)
        self.note = ""
        self.device = ""  # Seriennummer des Geraets, mit dem gemessen wurde
        self.art = "port"  # "messplatz": am Ende des Messkabels kalibriert
        self.phase_neu = PHASE_FIX  # mit der korrigierten Phase (Firmware ab V1.7) gemessen

    @property
    def phase_alt(self):
        """Kalibrierung stammt aus der Zeit vor der Phasenkorrektur und passt nicht zur neuen Firmware."""
        return self.freq is not None and PHASE_FIX and not self.phase_neu

    @property
    def valid(self):
        if self.phase_alt:
            return False
        if self.freq is None or len(self.freq) < 2 or not np.all(np.diff(self.freq) > 0):
            return False
        need = [self.open, self.short, self.load]
        extra = [v for v in (self.through, self.isolation, self.thrurefl) if v is not None]
        return (all(v is not None for v in need)
                and all(np.shape(v) == np.shape(self.freq) and np.all(np.isfinite(v)) for v in need + extra))

    @property
    def two_port(self):
        return self.valid and self.through is not None and self.isolation is not None

    def covers(self, start, stop):
        return self.valid and start >= self.freq[0] - 1000 and stop <= self.freq[-1] + 1000

    def check(self):
        """Grobe Verwechslungen der Normale erkennen; gibt Text oder None zurueck."""
        ref = np.median(abs(self.open - self.short))
        if ref < 1e-3:
            return _t("OFFEN und KURZSCHLUSS sind gleich. Bitte neu kalibrieren.")
        if np.median(abs(self.open - self.load)) < 0.3 * ref:
            return _t("OFFEN und DUMMYLOAD sehen fast gleich aus. War das richtige Teil dran?")
        if np.median(abs(self.short - self.load)) < 0.3 * ref:
            return _t("KURZSCHLUSS und DUMMYLOAD sehen fast gleich aus. War das richtige Teil dran?")
        bad = self._unloesbar()
        if bad is not None:
            return (_t('Bei {0} sind die Normale nicht zu unterscheiden. Bitte neu kalibrieren.').format(fmt_freq(self.freq[bad])))
        if self.through is not None and self.isolation is not None:
            d = np.abs(self.through - self.isolation)
            if float(d.min()) < 1e-4:
                return (_t('Bei {0} sind DURCHGANG und ISOLATION gleich. War die Verbindung von PORT 1 zu PORT 2 gesteckt?').format(fmt_freq(self.freq[int(np.argmin(d))])))
        return None

    def verdacht_defekt(self):
        """Hinweis auf ein evtl. defektes Geraet oder einen defekten Anschluss, sonst None.
        Bei einem gesunden Geraet liegen OFFEN und KURZSCHLUSS (roh) einander gegenueber: der Abstand ist etwa doppelt so
        gross wie der Betrag selbst. Liest ein Anschluss alle drei Teile fast gleich (DipStick #25: defekter PORT 1 liest
        OFFEN, KURZ und LAST fast wie KURZ), ist der mittlere Abstand dagegen winzig. Der Median ueber den ganzen
        Bereich vertraegt, dass beide Teile bei einzelnen Frequenzen (verschiedene Laufzeit) zufaellig gleich liegen."""
        o, s, l = (np.asarray(v, complex) for v in (self.open, self.short, self.load))
        gross = np.maximum(np.abs(o), np.abs(s))
        if not np.all(np.isfinite(gross)) or float(np.median(gross)) < 1e-6:
            return None
        abstand = float(np.median(np.abs(o - s)))
        if abstand >= 0.5 * float(np.median(gross)):   # gesund: etwa 2 (Lehrbuch), grob 1,4 bei zufaelliger Phase
            return None
        return _t('OFFEN, KURZSCHLUSS und DUMMYLOAD lesen sich fast gleich. Meist war ein falsches Teil dran oder ein Stecker locker. '
                  'Wenn die Teile sicher richtig sind, kann das Gerät oder der Anschluss PORT 1 defekt sein (bekannt von einzelnen LiteVNA 64). '
                  'Bitte einmal mit anderen Teilen oder einem anderen Kabel prüfen. Wenn du sicher bist, dass alles stimmt, '
                  'drücke noch einmal auf Kalibrieren: dann wird die Messung trotzdem übernommen.')

    def _unloesbar(self):
        """Index eines Punktes, an dem sich die Fehlerterme nicht berechnen lassen, sonst None."""
        try:
            with np.errstate(all="ignore"):
                terms = self.terms()
            if all(np.all(np.isfinite(t)) for t in terms):
                return None
        except np.linalg.LinAlgError:
            pass
        d = np.minimum.reduce([np.abs(self.open - self.short), np.abs(self.open - self.load),
                               np.abs(self.short - self.load)])
        return int(np.argmin(d))

    @staticmethod
    def _leitung(g, f, ps, loss, z0):
        """Reflexion g (bezogen auf z0) hinter einer Leitung mit Laufzeit ps und Verlust (GΩ/s bei 1 GHz, wächst
        mit der Wurzel der Frequenz), umgerechnet auf 50 Ω. Ohne Leitung und bei 50 Ω ändert sich nichts."""
        if ps or loss:
            tau = ps * 1e-12
            alpha = loss * 1e9 * tau / (2 * z0) * np.sqrt(f / 1e9)
            g = g * np.exp(-2 * (alpha + 2j * np.pi * f * tau))
        if z0 != 50.0:
            g = (z0 * (1 + g) - 50 * (1 - g)) / (z0 * (1 + g) + 50 * (1 - g))
        return g

    def thru_faktor(self, f):
        """Übertragung des Durchgangsstücks (Laufzeit, Verlust); ideal 1."""
        v = self.std
        ps, loss = v.get("thru_ps", 0.0), v.get("thru_loss", 0.0)
        if not (ps or loss):
            return np.ones_like(np.asarray(f, float), dtype=complex)
        tau = ps * 1e-12
        alpha = loss * 1e9 * tau / (2 * 50.0) * np.sqrt(f / 1e9)
        return np.exp(-(alpha + 2j * np.pi * f * tau))

    def ideal(self, f):
        """Wahre Reflexion der drei Normale bei den Frequenzen f."""
        v = self.std
        w = 2 * np.pi * f
        z0o, z0s = v.get("open_z0", 50.0), v.get("short_z0", 50.0)
        c = (v["open_c_ff"] * 1e-15 + v.get("open_c1", 0.0) * 1e-27 * f + v.get("open_c2", 0.0) * 1e-36 * f ** 2
             + v.get("open_c3", 0.0) * 1e-45 * f ** 3)
        zo = 1j * w * c * z0o
        g_open = self._leitung((1 - zo) / (1 + zo), f, v["open_ps"], v.get("open_loss", 0.0), z0o)
        ind = (v["short_l_ph"] * 1e-12 + v.get("short_l1", 0.0) * 1e-24 * f + v.get("short_l2", 0.0) * 1e-33 * f ** 2
               + v.get("short_l3", 0.0) * 1e-42 * f ** 3)
        zs = 1j * w * ind / z0s
        g_short = self._leitung((zs - 1) / (zs + 1), f, v["short_ps"], v.get("short_loss", 0.0), z0s)
        zl = v["load_r"] / (1 + 1j * w * v["load_r"] * v["load_c_pf"] * 1e-12) + 1j * w * v["load_l_nh"] * 1e-9
        g_load = (zl - 50) / (zl + 50)
        return g_open, g_short, g_load

    def terms(self):
        """Fehlerterme an den Kalibrierpunkten: m = e00 + g*m*e11 - g*delta."""
        gs = self.ideal(self.freq)
        ms = (self.open, self.short, self.load)
        mat = np.stack([np.stack([np.ones_like(m), g * m, -g], axis=1) for g, m in zip(gs, ms)], axis=1)
        e00, e11, delta = np.linalg.solve(mat, np.stack(ms, axis=1)[..., None])[..., 0].T
        return e00, e11, delta

    def apply(self, freqs, s11, s21):
        if not self.valid or IM_GERAET:  # Textgeraete liefern schon kalibrierte Werte
            return s11, s21
        e00, e11, delta = (interp_stufe(freqs, self.freq, v) for v in self.terms())
        den = s11 * e11 - delta
        out11 = (s11 - e00) / den
        out21 = s21
        if self.two_port:
            thru = interp_stufe(freqs, self.freq, self.through)
            iso = interp_stufe(freqs, self.freq, self.isolation)
            if self.thrurefl is None:
                out21 = (s21 - iso) / (thru - iso)
            else:  # beruecksichtigt die Anpassung beider Anschluesse
                track = e00 * e11 - delta
                g7 = interp_stufe(freqs, self.freq, self.thrurefl) - e00
                e22 = g7 / (g7 * e11 + track)
                e10e32 = (thru - iso) * (1 - e11 * e22)
                out21 = (s21 - iso) / e10e32 * (track / den)
            out21 = out21 * self.thru_faktor(np.asarray(freqs, float))   # Laufzeit/Verlust des Durchgangsstücks
        return out11, out21

    def validate(self):
        """Geladene Kalibrierdaten auf Brauchbarkeit prüfen, sonst ValueError in Klartext."""
        if self.freq is None:
            return self
        f = np.asarray(self.freq)
        if f.ndim != 1 or len(f) < 2 or not np.all(np.isfinite(f)) or np.any(np.diff(f) <= 0):
            raise ValueError(_t("Die Frequenzen der Kalibrierung sind unbrauchbar (nicht aufsteigend oder keine Zahlen)."))
        for k in self.KEYS[1:]:
            v = getattr(self, k)
            if v is None:
                continue
            if np.shape(v) != f.shape or not np.all(np.isfinite(v)):
                raise ValueError(_t("Die Kalibrierdaten '{0}' sind unvollständig oder enthalten ungültige Werte.").format(k))
        if all(getattr(self, k) is not None for k in ("open", "short", "load")):
            bad = self._unloesbar()
            if bad is not None:
                raise ValueError(_t('Die Kalibrierung lässt sich bei {0} nicht berechnen (Normale gleich). Bitte neu kalibrieren.').format(fmt_freq(f[bad])))
        return self

    def save(self, path=None):
        extra = {k: self.std[k] for k in self.std}
        data = dict(kit=np.array(self.kit), note=np.array(self.note), device=np.array(self.device),
                    phase_neu=np.array(bool(self.phase_neu)), art=np.array(self.art), **extra,
                    **{k: getattr(self, k) for k in self.KEYS if getattr(self, k) is not None})
        if path:
            np.savez(path, **data)
            return
        if self.art == "messplatz":  # die normale Kalibrierung bleibt unberuehrt
            np.savez(cal_path(self.device, "messplatz"), **data)
            return
        np.savez(cal_path(), **data)
        if self.device:
            np.savez(cal_path(self.device), **data)
            try:   # zusaetzlich unter ihrem Bereich ablegen, damit eine kuerzere Kalibrierung eine laengere nicht verdraengt
                if self.valid and self.freq is not None and len(self.freq):
                    np.savez(cal_archiv_pfad(self.device, float(self.freq[0]), float(self.freq[-1])), **data)
                    self._teilbereiche_ablegen(data)
            except Exception:
                pass

    def ausschnitt(self, von, bis):
        """Kopie der Kalibrierung, die nur den Bereich von bis bis enthaelt (None, wenn zu wenig Punkte)."""
        f = np.asarray(self.freq)
        m = (f >= von - 1000) & (f <= bis + 1000)
        if int(m.sum()) < 2:
            return None
        c = Calibration()
        for k in self.KEYS:
            v = getattr(self, k)
            if v is not None:
                setattr(c, k, np.asarray(v)[m])
        c.std, c.kit, c.note = dict(self.std), self.kit, self.note
        c.device, c.art, c.phase_neu = self.device, self.art, self.phase_neu
        return c if c.valid else None

    def _teilbereiche_ablegen(self, data):
        """Eine grosse Kalibrierung (zum Beispiel "Alle Baender genau") legt die kleineren Standardbereiche gleich
        einzeln mit ab, jeweils aus denselben Messwerten."""
        for key in ("funk", "bis1500"):
            segs = CAL_PLANS[key][1]
            von, bis = float(segs[0][0]), float(segs[-1][1])
            if self.freq[0] > von + 1000 or self.freq[-1] < bis - 1000:
                continue   # die Messung deckt den Bereich nicht ab
            if abs(self.freq[0] - von) < 1000 and abs(self.freq[-1] - bis) < 1000:
                continue   # ist der eigene Bereich
            c = self.ausschnitt(von, bis)
            if c is None:
                continue
            d = dict(data)
            for k in self.KEYS:
                v = getattr(c, k)
                if v is not None:
                    d[k] = v
            np.savez(cal_archiv_pfad(self.device, von, bis), **d)

    @classmethod
    def load_file(cls, path=None):
        path = Path(path or data_dir() / "kalibrierung.npz")
        c = cls()
        if not path.exists():
            return c
        if path.suffix.lower() == ".cal":
            return cls.load_saver(path)
        with np.load(path) as z:
            for k in cls.KEYS:
                if k in z:
                    setattr(c, k, z[k])
            for k in c.std:
                if k in z:
                    c.std[k] = float(z[k])
            if "kit" in z:
                c.kit = str(z["kit"])
            if "note" in z:
                c.note = str(z["note"])
            if "device" in z:
                c.device = str(z["device"])
            c.phase_neu = bool(z["phase_neu"]) if "phase_neu" in z else False
            c.art = str(z["art"]) if "art" in z else "port"
        return c.validate()

    @classmethod
    def load_safe(cls, path=None):
        """Wie load_file, aber eine kaputte Datei ergibt eine leere Kalibrierung statt eines Absturzes."""
        try:
            return cls.load_file(path)
        except Exception:  # beschädigte oder fremde Datei
            return cls()

    @classmethod
    def load_saver(cls, path):
        """Kalibrierdatei von NanoVNA-Saver (.cal) einlesen."""
        rows, names = [], []
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.startswith("#") and "ShortR" in line:  # Spaltennamen, je nach Alter verschieden
                names = [w[:-1].lower() for w in line.split()[1:] if w.endswith("R") and w != "R"]
            if line.strip() and line.lstrip()[0].isdigit():
                rows.append([float(x) for x in line.split()])
        if not rows:
            raise ValueError(_t("In der Datei stehen keine Kalibrierdaten."))
        if len({len(r) for r in rows}) != 1:
            raise ValueError(_t("Die Zeilen der Datei haben unterschiedlich viele Spalten."))
        t = np.array(rows).T
        c = cls()
        c.freq = t[0]
        pairs = [t[i] + 1j * t[i + 1] for i in range(1, len(t) - 1, 2)]
        if len(names) != len(pairs):
            names = ["short", "open", "load", "through", "thrurefl", "isolation"][:len(pairs)]
        for name, values in zip(names, pairs):
            if name in cls.KEYS:
                setattr(c, name, values)
        if c.through is not None and c.isolation is None:
            c.isolation = np.zeros_like(c.through)
        return c.validate()


def doubt_text(n, freqs=None):
    """Hinweis auf Punkte, bei denen das Geraet ein schwaches Signal gemeldet hat. Mit Frequenzbereich, damit man
    sieht, ob es nur ganz oben liegt (dort ist das Signal oft schwaecher) oder mitten im Bereich."""
    if freqs:
        lo, hi = min(freqs), max(freqs)
        wo = _t(' zwischen {0} und {1}').format(fmt_freq(lo), fmt_freq(hi)) if hi > lo else _t(' bei {0}').format(fmt_freq(lo))
        return (_t('Bei {0} Messpunkten{1} meldete das Gerät ein schwaches Signal. Das muss kein Defekt sein: bei sehr hohen Frequenzen ist das Signal oft schwächer. Die Kurve dort mit Vorsicht lesen. Liegt die Stelle mitten im Bereich, bitte die Stecker prüfen.').format(n, wo))
    return (_t('Bei {0} Messpunkten war das Signal schwach oder gestört. Die Kurve dort mit Vorsicht lesen und Stecker prüfen.').format(n))


def swr(gamma):
    m = np.minimum(np.abs(gamma), 0.999)
    return (1 + m) / (1 - m)


def impedance(gamma):
    d = 1 - gamma
    d = np.where(np.abs(d) < 1e-9, 1e-9, d)
    return 50 * (1 + gamma) / d


def fmt_freq(f):
    if f >= 1e9:
        return _t('{0:.3f} GHz').format(f / 1e9).replace(".", DEZ)
    return _t('{0:.3f} MHz').format(f / 1e6).replace(".", DEZ)


def num(v, digits=1):
    return f"{v:.{digits}f}".replace(".", DEZ)


def swr_text(v):
    return _t("über 50") if v > 50 else num(v, 2)


def beste_stelle(s):
    """Index der tiefsten Stelle der SWR-Kurve s, ohne einzelne Ausreisser (DipStick #488: ein einzelner Punkt weit unter
    beiden Nachbarn, auf einer Kurve, die nicht zu ihm hin abfaellt, ist Stoerung und keine Resonanz). Eine echte schmale
    Delle faellt auf mindestens einer Seite zu ihr hin ab und bleibt erhalten."""
    s = np.asarray(s, float)
    n = len(s)
    for k in np.argsort(s, kind="stable"):
        k = int(k)
        if 2 <= k <= n - 3 and s[k] < 0.8 * min(s[k - 1], s[k + 1]):
            faellt = s[k - 2] > 1.1 * s[k - 1] or s[k + 2] > 1.1 * s[k + 1]
            if not faellt:
                continue   # Ausreisser: naechsten Kandidaten nehmen
        return k
    return int(np.argmin(s))


def antenna_report(freqs, gamma, band=None):
    """Urteil und Hinweise in Klartext. band = (Anfang, Ende) in Hz oder None."""
    s = swr(gamma)
    i = beste_stelle(s)
    lo, hi = band if band else (freqs[0], freqs[-1])
    mask = (freqs >= lo - 1) & (freqs <= hi + 1)
    if band and not mask.any():
        return (_t("Band nicht gemessen"), 1,
                [(_t("Gemessen"), _t('{0} bis {1}').format(fmt_freq(freqs[0]), fmt_freq(freqs[-1]))),
                 (_t("Band"), _t('{0} bis {1}').format(fmt_freq(lo), fmt_freq(hi)))],
                _t("Die Messung liegt ganz außerhalb des gewählten Bandes. Über das Band lässt sich so nichts sagen."))
    teil = bool(band) and (freqs[0] > lo + 1e3 or freqs[-1] < hi - 1e3)
    if not mask.any():
        mask[:] = True
    worst = float(s[mask].max())
    best_in = float(s[mask].min())
    limit = worst if band else float(s[i])
    if limit <= 1.5:
        verdict, level = _t("Sehr gut"), 0
    elif limit <= 2.0:
        verdict, level = _t("Gut - so kannst du senden"), 0
    elif limit <= 3.0:
        verdict, level = _t("Brauchbar mit Antennentuner"), 1
    else:
        verdict, level = _t("Schlecht angepasst"), 2
    if band and level == 2 and best_in <= 2.0:
        verdict, level = _t("Nur in einem Teil des Bandes nutzbar"), 1
    if teil:
        verdict, level = verdict + _t(" (nur ein Teil des Bandes gemessen)"), max(level, 1)

    z = impedance(gamma[i])
    rows = [(_t("Bestes SWR"), _t('{0} bei {1}').format(swr_text(s[i]), fmt_freq(freqs[i])))]
    if band:
        rows.append((_t("Im Band"), _t("SWR über 50") if best_in > 50 else _t('SWR {0} bis {1}').format(swr_text(best_in), swr_text(worst))))
    ok = s <= 2.0
    if ok[i]:
        a = b = i
        while a > 0 and ok[a - 1]:
            a -= 1
        while b < len(s) - 1 and ok[b + 1]:
            b += 1
        rows.append((_t("SWR unter 2"), _t('{0} bis {1}').format(fmt_freq(freqs[a]), fmt_freq(freqs[b]))))
    rows.append((_t("Widerstand dort (ideal 50 Ohm)"), _t('{0} Ohm').format(num(z.real))))
    rows.append((_t("Blindanteil dort (ideal 0 Ohm)"), _t('{0} Ohm, ').format(num(abs(z.imag)))
                 + (_t("wirkt wie eine Spule") if z.imag >= 0 else _t("wirkt wie ein Kondensator"))))

    hint = ""
    edge = i < 2 or i > len(s) - 3
    if np.max(np.abs(gamma)) > 1.05:
        hint = (_t("Es kommt scheinbar mehr zurück, als hineingeht. Das ist ein Messfehler: Bitte neu kalibrieren "
                "und die Stecker prüfen."))
    elif edge or s[i] > 4:
        hint = (_t("Im gemessenen Bereich gibt es keine deutliche Delle. Prüfe zuerst Stecker und Kabel. Sind die in "
                "Ordnung, klicke auf „Frei“ und miss einen viel breiteren Bereich."))
    elif band:
        mid = (lo + hi) / 2
        pct = abs(mid - freqs[i]) / mid * 100
        if freqs[i] < lo:
            hint = _t('Resonanz liegt unter dem Band: Die Antenne ist zu lang. Um etwa {0} Prozent kürzen.').format(num(pct))
        elif freqs[i] > hi:
            hint = _t('Resonanz liegt über dem Band: Die Antenne ist zu kurz. Um etwa {0} Prozent verlängern.').format(num(pct))
        else:
            hint = _t("Die Resonanz liegt im Band.")
    return verdict, level, rows, hint


def tdr(freqs, gamma, vf, pad=16):
    """Impulsantwort ueber der Entfernung (m) aus gleichmaessig verteilten Punkten."""
    df = float(freqs[1] - freqs[0])
    n = len(freqs)
    win = np.kaiser(2 * n, 6)[n:]  # an der oberen Grenze sanft auslaufen
    nfft = 1
    while nfft < n * pad:
        nfft *= 2
    spec = np.zeros(nfft, complex)
    # Der Betrag der Impulsantwort haengt nicht davon ab, wo im Spektrum die Werte liegen
    spec[:n] = gamma * win
    h = np.abs(np.fft.ifft(spec)) * nfft / win.sum()
    dist = np.arange(nfft) / (nfft * df) * C0 * vf / 2
    keep = int(nfft * 0.9)  # einseitiges Spektrum: das ganze Fenster ist eindeutig, der Rand nimmt Auslaeufer auf
    return dist[:keep], h[:keep]


def zuleitung_laenge(freqs, gamma, vf, minimum=0.3, schwelle=0.08):
    """Kabellänge bis zur Antenne bei angeschlossener Antenne: größter Rückläufer der Impulsantwort jenseits
    des Anschlusses. Liefert (Länge in m oder None, Höhe des Rückläufers)."""
    dist, h = tdr(np.asarray(freqs, float), np.asarray(gamma, complex), vf)
    ab = dist > minimum
    if not ab.any():
        return None, 0.0
    i = int(np.argmax(np.where(ab, h, 0)))
    if h[i] < schwelle:
        return None, float(h[i])
    return _peak(dist, h, i), float(h[i])


def _peak(dist, h, i):
    """Lage des Maximums zwischen den Rasterpunkten (Parabel durch drei Werte)."""
    if not 0 < i < len(h) - 1:
        return float(dist[i])
    a, b, c = h[i - 1], h[i], h[i + 1]
    off = 0.0 if a - 2 * b + c == 0 else 0.5 * (a - c) / (a - 2 * b + c)
    return float(dist[i] + off * (dist[1] - dist[0]))


def cable_end(freqs, gamma, d, vf):
    """Offen oder kurz: an den tiefsten Frequenzen den Weg durch das Kabel herausrechnen."""
    low = slice(0, min(10, len(freqs)))
    if freqs[0] > 100e6:
        return _t("nicht sicher bestimmbar (tiefer messen)")
    z = np.mean(gamma[low] * np.exp(4j * np.pi * freqs[low] * d / (C0 * vf)))
    if abs(z) > 0.4:
        if z.real > 0.8 * abs(z):
            return "offen"
        if z.real < -0.8 * abs(z):
            return "kurzgeschlossen"
    return _t("mit Last oder unklar")


def kabeltyp_raten(freqs, gamma, vf, laenge, od=None):
    """Kabeltyp aus einer Messung am offenen Kabel erraten.
    vf: Verkuerzungsfaktor, mit dem gemessen wurde. laenge: echte Laenge in m (Massband).
    od: Aussendurchmesser in mm (Schieblehre oder Lineal), None wenn unbekannt.
    Liefert (vf_echt, daempfung_db_je_m, frequenz_mhz, [(name, vf, punkte), ...]) oder None."""
    dist, h = tdr(freqs, gamma, vf)
    res = C0 * vf / (2 * (freqs[-1] - freqs[0]))
    start = int(np.searchsorted(dist, 2.5 * res))
    i = start + int(np.argmax(h[start:]))
    if h[i] < 0.08 or i >= len(h) - 3 or laenge <= 0:
        return None
    d = _peak(dist, h, i)
    vf_echt = vf * laenge / d
    loss_m, f_used = None, None
    for f in (145e6, 14e6, 435e6):
        if freqs[0] <= f <= freqs[-1]:
            band = np.abs(freqs - f) <= max(f * 0.1, 8e6)
            if band.any():
                loss = -20 * math.log10(max(float(np.mean(np.abs(gamma[band]))), 1e-4)) / 2
                loss_m, f_used = max(loss, 0.0) / laenge, f / 1e6
                break
    ranking = []
    for name, vf_k in CABLES:
        k = cables.CABLES.get(name)
        score = ((vf_k - vf_echt) / 0.03) ** 2
        if loss_m is not None and k is not None and k.loss and loss_m > 0.002:
            erwartet = float(cables.loss(k.loss, f_used, 1.0))
            if erwartet > 0:
                score += (math.log(max(loss_m, 1e-4) / erwartet) / 0.4) ** 2
        else:
            score += 1.0   # ohne Dämpfungsdaten weniger sicher als eine Art, die zur Messung passt
        if od and k is not None:
            score += ((k.od - od) / 1.6) ** 2   # grob geschätzt: 2 bis 3 mm Abweichung zählt erst deutlich
        ranking.append((name, vf_k, score))
    ranking.sort(key=lambda r: r[2])
    return vf_echt, loss_m, f_used, ranking[:3]


def stoerstellen(freqs, gamma, vf, pad=16):
    """Weitere Echos vor dem Kabelende suchen. Liefert (Ende in m, Liste (m, Staerke, Vorzeichen), Echo am Anschluss, Aufloesung in m)
    oder None. Vorzeichen +1: Widerstand steigt an der Stelle, -1: er sinkt, 0: unklar."""
    df = float(freqs[1] - freqs[0])
    n = len(freqs)
    win = np.kaiser(2 * n, 6)[n:]
    nfft = 1
    while nfft < n * pad:
        nfft *= 2
    spec = np.zeros(nfft, complex)
    spec[:n] = gamma * win
    hc = np.fft.ifft(spec) * nfft / win.sum()
    dist = np.arange(nfft) / (nfft * df) * C0 * vf / 2
    hc = hc * np.exp(2j * np.pi * freqs[0] * 2 * dist / (C0 * vf))   # Startfrequenz herausrechnen, damit das Vorzeichen stimmt
    keep = int(nfft * 0.9)
    dist, hc = dist[:keep], hc[:keep]
    h = np.abs(hc)
    res = C0 * vf / (2 * (freqs[-1] - freqs[0]))
    step = float(dist[1] - dist[0])
    start = int(np.searchsorted(dist, 2.5 * res))
    i_end = start + int(np.argmax(h[start:]))
    if h[i_end] < 0.08 or i_end >= len(h) - 3:
        return None
    near = float(np.max(h[:start])) if start > 0 else 0.0
    gap = int(2.5 * res / step)
    schwelle = max(0.05, 0.12 * float(h[i_end]))
    found = []
    for j in range(start, max(start, i_end - gap)):
        if h[j] >= schwelle and h[j] >= h[j - 1] and h[j] > h[j + 1]:
            s = float(hc[j].real / h[j])
            found.append((_peak(dist, h, j), float(h[j]), 1 if s > 0.5 else -1 if s < -0.5 else 0))
    return float(dist[i_end]), found[:5], near, res


def _stoer_text(d, amp, sign):
    if d < 0.8:
        wie = {1: _t("höherem"), -1: _t("niedrigerem"), 0: _t("unklarem")}[sign]
        art = _t('Nahe am Anschluss, Tendenz zu schlechtem Stecker oder Adapter (Stelle mit {0} Widerstand)').format(wie)
    elif sign > 0:
        art = _t("Stelle mit höherem Widerstand, Tendenz zu Bruch, Wackelkontakt, Wasser oder schlechter Verbindung")
    elif sign < 0:
        art = _t("Stelle mit niedrigerem Widerstand, Tendenz zu Quetschung, Knick oder zu eng gebogenem Kabel")
    else:
        art = _t("Störstelle, die Art ist unklar")
    return _t('{0} (Echo {1} %). Eine Tendenz aus der Messung, kein bewiesener Fakt.').format(art, num(amp * 100, 0))


def wackel_bewerten(werte):
    """werte: mittlere Reflexion |Gamma| aus einer Dauermessung, waehrend das Kabel bewegt wird.
    Liefert (Urteil, Stufe, Zeilen)."""
    w = np.asarray(werte, float)
    if len(w) < 4:
        return _t("Noch zu wenige Messungen"), 0, [(_t("Messungen"), str(len(w)))]
    spread = float(w.max() - w.min())
    sprung = float(np.max(np.abs(np.diff(w))))
    rows = [(_t("Messungen"), str(len(w))), (_t("Schwankung der Reflexion"), _t('{0} Prozentpunkte').format(num(spread * 100, 1))),
            (_t("Größter Sprung"), _t('{0} Prozentpunkte').format(num(sprung * 100, 1)))]
    if spread < 0.03:
        return _t("Ruhig: Tendenz zu stabiler Verbindung"), 0, rows
    if spread < 0.10:
        return _t("Leichte Schwankung: Tendenz zu leichtem Wackeln oder Einfluss der Umgebung"), 1, rows
    return _t("Starke Schwankung: Tendenz zu einem Wackelkontakt"), 2, rows


def cable_report(freqs, gamma, vf, name=None):
    dist, h = tdr(freqs, gamma, vf)
    res = C0 * vf / (2 * (freqs[-1] - freqs[0]))
    start = int(np.searchsorted(dist, 2.5 * res))
    i = start + int(np.argmax(h[start:]))
    rows = []
    if h[i] < 0.08:
        return (dist, h, _t("Kein deutliches Kabelende"), 0,
                [(_t("Größte Reflexion"), f"{num(h[i] * 100)} %")],
                _t("Es kommt kaum ein Echo zurück. Entweder hängt am fernen Ende ein passender Abschluss mit 50 Ohm, "
                "oder das Kabel ist sehr kurz oder verschluckt sehr viel. Um die Länge zu messen, das ferne Ende "
                "offen lassen."))
    d = float(dist[i])
    level = 0
    if i >= len(h) - 3:
        return (dist, h, _t("Kein deutliches Kabelende"), 0,
                [(_t("Reichweite dieser Messung"), _t('etwa {0} m').format(num(float(dist[-1]), 0)))],
                _t("Das Echo liegt am Rand der Reichweite. Das Kabel ist vielleicht länger, als diese Messung erfassen "
                "kann. Längere Kabel können sogar kürzer erscheinen."))
    end = cable_end(freqs, gamma, _peak(dist, h, i), vf)
    rows.append((_t("Länge / Störstelle"), f"{num(d, 2)} m"))
    rows.append((_t("Ende wirkt"), _t(end) if end in ("offen", "kurzgeschlossen") else end))
    rows.append((_t("Reichweite dieser Messung"), _t('etwa {0} m').format(num(float(dist[-1]), 0))))
    if end in ("offen", "kurzgeschlossen"):
        for f in (14e6, 145e6, 435e6):
            if freqs[0] <= f <= freqs[-1]:
                band = np.abs(freqs - f) <= max(f * 0.1, 8e6)
                loss = -20 * math.log10(max(float(np.mean(np.abs(gamma[band]))), 1e-4)) / 2
                rows.append((_t('Dämpfung bei {0} MHz').format(int(f / 1e6)), f"{num(max(loss, 0.0))} dB"))
                k = cables.CABLES.get(name) if name else None
                if k is not None and k.loss and f == 145e6 and d > 1:
                    erwartet = float(cables.loss(k.loss, f / 1e6, d))
                    if erwartet > 0.8 and not any(r[0] == _t("Dämpfung gegen Datenblatt") for r in rows):
                        quote = max(loss, 0.0) / erwartet
                        if quote > 1.6:
                            txt = (_t('{0}-fach des Datenblatts bei {1} MHz: Tendenz zu Wasser im Kabel, Korrosion oder Alterung. Kein bewiesener Fakt, die Hersteller streuen.').format(num(quote, 1), int(f / 1e6)))
                            level = 1
                        elif quote < 0.6:
                            txt = (_t('nur {0}-fach des Datenblatts: Tendenz, dass Kabeltyp oder Länge nicht stimmen. Kein bewiesener Fakt.').format(num(quote, 1)))
                        else:
                            txt = _t("im üblichen Rahmen des Datenblatts (Tendenz, kein bewiesener Fakt)")
                        rows.append((_t("Dämpfung gegen Datenblatt"), txt))
    extra = stoerstellen(freqs, gamma, vf)
    if extra is not None:
        _end, found, near, _res = extra
        for dd, amp, sign in found:
            rows.append((_t('Auffälligkeit bei {0} m').format(num(dd, 2)), _stoer_text(dd, amp, sign)))
            level = 1
        if near > 0.08:
            rows.append((_t("Am Anschluss selbst"), _t('Echo {0} %: Tendenz zu schlechtem Stecker oder Adapter. Es kann auch an der Kalibrierung liegen (neu kalibrieren, dann noch einmal messen). Kein bewiesener Fakt.').format(num(near * 100, 0))))
            level = 1
    hint = (_t("Die Länge stimmt nur, wenn oben der richtige Kabeltyp gewählt ist. Er bestimmt, wie schnell das "
            "Signal im Kabel läuft (Verkürzungsfaktor). Kabel, die länger als die Reichweite sind, können kürzer "
            "erscheinen, als sie sind. Alle Hinweise zu Auffälligkeiten und zur Dämpfung sind Tendenzen aus der "
            "Messung und keine bewiesenen Fakten."))
    return dist, h, _t('Ende bei {0} m').format(num(d, 2)), level, rows, hint


def kreuzung(freqs, db, i, j, level):
    """Frequenz, bei der die Kurve zwischen Punkt i (innen) und j (aussen) den Pegel kreuzt (linear in dB)."""
    if not 0 <= j < len(db) or db[i] == db[j]:
        return float(freqs[i])
    t = (db[i] - level) / (db[i] - db[j])
    return float(freqs[i] + (freqs[j] - freqs[i]) * min(max(t, 0.0), 1.0))


def filter_report(freqs, s21):
    db = 20 * np.log10(np.maximum(np.abs(s21), 1e-6))
    i = int(np.argmax(db))
    peak = float(db[i])
    rows = [(_t("Geringste Dämpfung"), _t('{0} dB bei {1}').format(num(-peak), fmt_freq(freqs[i]))),
            (_t("Stärkste Dämpfung"), _t('{0} dB bei {1}').format(num(-float(db.min())), fmt_freq(freqs[int(np.argmin(db))])))]
    above = db >= peak - 3
    a = b = i
    while a > 0 and above[a - 1]:
        a -= 1
    while b < len(db) - 1 and above[b + 1]:
        b += 1
    if a > 0:
        rows.append((_t("Untere −3-dB-Grenze"), fmt_freq(kreuzung(freqs, db, a, a - 1, peak - 3))))
    if b < len(db) - 1:
        rows.append((_t("Obere −3-dB-Grenze"), fmt_freq(kreuzung(freqs, db, b, b + 1, peak - 3))))
    if a > 0 and b < len(db) - 1:
        kind = _t("Durchlassbereich eines Bandpasses")
    elif b < len(db) - 1:
        kind = _t("Verhält sich wie ein Tiefpass")
    elif a > 0:
        kind = _t("Verhält sich wie ein Hochpass")
    elif peak < -20:
        kind = _t("Es kommt fast nichts durch")
    else:
        kind = _t("Durchgang ohne Grenze im Bereich")
    m = int(np.argmin(db))
    n = len(db)
    if 0 < m < n - 1 and db[m] < peak - 20 and db[:m].max() > db[m] + 10 and db[m + 1:].max() > db[m] + 10:
        rows.append((_t("Kerbe (Saugkreis)"), _t('{0} dB tief bei {1}').format(num(-float(db[m])), fmt_freq(freqs[m]))))
    hoch = np.asarray(freqs) > 3e9
    if hoch.any() and float(db[hoch].min()) < -45:
        rows.append((_t("Hinweis"), _t("Über 3 GHz liegt die Messgrenze des LiteVNA bei etwa −55 dB. Kleinere Werte sind dort nur noch Rauschen.")))
    level = 2 if peak < -20 else 0
    return db, kind, level, rows


def touchstone(path, freqs, s11, s21=None):
    with open(path, "w", encoding="ascii") as f:
        f.write("! SimpleVNA PC\n")
        if s21 is not None:
            f.write(_t("! ACHTUNG: S12 und S22 wurden NICHT gemessen und stehen nur als Platzhalter 0 in der Datei.") + "\n")
        f.write("# Hz S RI R 50\n")
        for k, fr in enumerate(freqs):
            line = f"{int(fr)} {s11[k].real:.7f} {s11[k].imag:.7f}"
            if s21 is not None:
                line += f" {s21[k].real:.7f} {s21[k].imag:.7f} 0 0 0 0"
            f.write(line + "\n")
