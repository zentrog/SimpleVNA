"""NanoVNA-F V2: SimpleVNA-Firmware ohne Taste und ohne Zusatzgeraet aufspielen. GPL v3 oder neuer.

Der Hersteller-Lader des F V2 (0x08000000) sucht bei jedem normalen Start im USB-Laufwerk des Geraets
(FAT16 im Flash-Chip) nach "update.bin", schreibt sie nach 0x08010000, loescht sie und startet das Programm.
Die laufende SimpleVNA-Firmware nimmt die Datei ueber die Konsole an (Befehl "upd"), legt sie dort ab und
startet neu. Der Lader selbst wird nie angefasst. Erst der letzte Schritt macht die Datei im Laufwerk
sichtbar; ein abgebrochener Versuch hinterlaesst nichts. Voraussetzung: auf dem Geraet laeuft schon die
SimpleVNA-Firmware (die Hersteller-Firmware kennt den Befehl nicht; dort bleibt es beim Update mit Taste).
"""
from . import core as _core
from .i18n import _t
import hashlib
import re
import time
import zlib

import serial
from serial.tools import list_ports

FLASH_START = 0x08010000
MAX_SIZE = 224 * 1024
CHUNK = 64


class FV2Fehler(Exception):
    """Meldung fuer den Anwender."""


def pruefen(image):
    """Datei ablehnen, die nicht wie ein Programm fuer 0x08010000 aussieht."""
    if not 4096 <= len(image) <= MAX_SIZE:
        raise FV2Fehler(_t("Die Datei hat keine plausible Größe für diese Firmware."))
    stack = int.from_bytes(image[0:4], "little")
    entry = int.from_bytes(image[4:8], "little")
    if not 0x20000000 < stack <= 0x20018000 or not (FLASH_START <= entry < FLASH_START + len(image) and entry & 1):
        raise FV2Fehler(_t("Die Datei ist keine Firmware für den NanoVNA-F V2."))


def abbild_ram_ende(image):
    """Oberes Ende des Arbeitsspeichers, das das Abbild annimmt (Startwert des Stapels): 0x20018000 = Rev. D (96 KB), 0x20010000 = Rev. C (64 KB),
    das Hersteller-Original liegt knapp darunter (0x2000FF50) und läuft auf beiden."""
    return int.from_bytes(image[0:4], "little")


def geraet_revision(info):
    """Hardware-Revision aus der "info"-Antwort ("Hardware:     Rev.C"); ohne Zeile "D" (ältere SimpleVNA-Firmware gab es nur für die Rev. D)."""
    m = re.search(r"Hardware:\s+Rev\.([A-Za-z0-9]+)", info)
    return m.group(1).upper() if m else "D"


def passt_zur_revision(image, info):
    """False, wenn das Abbild erkennbar für eine andere Hardware-Revision ist (Rev.-D-Datei auf einer Rev. C bleibt bei "APP running" stehen)."""
    ende = abbild_ram_ende(image)
    rev = geraet_revision(info)
    if rev.startswith("C"):
        return ende <= 0x20010000
    return ende != 0x20010000


class _Konsole:
    def __init__(self, port):
        self.s = serial.Serial(port, 115200, timeout=1, write_timeout=5)

    def close(self):
        self.s.close()

    def befehl(self, text, warte=5.0, ende=None):
        """Befehl senden, Antwort (ohne die gespiegelte Eingabe und ohne Eingabeaufforderung) zurueckgeben."""
        self.s.reset_input_buffer()
        self.s.write(text.encode("ascii") + b"\r")
        t0, buf = time.monotonic(), b""
        while time.monotonic() - t0 < warte:
            buf += self.s.read(self.s.in_waiting or 1)
            if "ch>" in buf.decode("latin-1").split("\n", 1)[-1]:   # die Konsole spiegelt die Eingabe: erst danach zaehlt die Antwort
                break
        return buf.decode("latin-1").split("\n", 1)[-1].replace("ch>", "").strip()


def _ist_f_v2(k):
    k.s.write(b"\r")
    time.sleep(0.2)
    info = k.befehl("info", 3)
    return "NanoVNA-F_V2" in info and "SimpleVNA" in info, info


def ordner():
    """Ablage fuer Sicherungen und Firmware-Dateien des F V2."""
    from . import firmwarearchiv
    p = firmwarearchiv.ordner() / "F-V2"
    p.mkdir(parents=True, exist_ok=True)
    return p


# --- Bibliothek: alle Firmware-Dateien fuer den F V2, die im Ordner liegen -----------------------------------
HERSTELLER_SEITE = "https://www.sysjoint.com/NanoVNA-F_V2.html"   # steht in der Original-Firmware selbst ("More Info")
FORUM_SEITE = "https://groups.io/g/nanovna-f-v2"
SIMPLEVNA_DATEI = re.compile(r"SimpleVNA_FV2-(?:RevC-)?V(\d+(?:\.\d+)*)-DE\.bin")   # Name der Datei in einer SimpleVNA-Veroeffentlichung


def beschreibe(image):
    """Was ist das fuer eine Firmware? dict: art (SimpleVNA / DipStick / Hersteller / unbekannt), version, ohne_taste
    (kennt sie selbst den Aufspielbefehl), groesse, sha8. Nur aus dem Inhalt, nichts wird behauptet, was nicht drinsteht."""
    art, version = "unbekannt", ""
    m = re.search(rb"Firmware:\s+SimpleVNA F V2 ([0-9][0-9.]*)", image)
    if m:
        art, version = "SimpleVNA", m.group(1).decode()
    else:
        m = re.search(rb"DipStick (V[0-9][\w.\-]*)", image)
        if m:
            art, version = "DipStick", m.group(1).decode()
        elif b"www.sysjoint.com/NanoVNA-F_V2" in image:
            art = "Hersteller"
    ende = int.from_bytes(image[0:4], "little") if len(image) >= 4 else 0
    rev = "C" if ende == 0x20010000 else "D" if ende == 0x20018000 else ""   # Original des Herstellers (0x2000FF50) passt auf beide: ohne Angabe
    return {"art": art, "version": version, "rev": rev, "ohne_taste": art == "SimpleVNA" and b"p2var upd" in image,
            "groesse": len(image), "sha8": hashlib.sha256(image).hexdigest()[:8]}


def mitgeliefert(rev="D"):
    """Mit dem Programm ausgelieferte SimpleVNA-Firmware fuer den F V2 (Pfad) oder None. Neueste Fassung fuer die Hardware-Revision rev ("D" oder "C")."""
    import sys
    from pathlib import Path
    fund = []
    for base in (Path(getattr(sys, "_MEIPASS", _core.ober(Path(__file__).resolve(), 2) / "simplevna-build")) / "firmware",
                 _core.ober(Path(__file__).resolve(), 3) / "firmware" / "F-V2"):
        for f in base.glob("SimpleVNA_FV2-RevC-V*-DE.bin" if rev == "C" else "SimpleVNA_FV2-V*-DE.bin"):
            m = SIMPLEVNA_DATEI.fullmatch(f.name)
            if m:
                fund.append((tuple(int(x) for x in m.group(1).split(".")), f))
    return max(fund)[1] if fund else None


def mitgeliefert_ablegen():
    """Die mitgelieferte Firmware in die Bibliothek legen (einmal, gleicher Inhalt wird nicht doppelt abgelegt)."""
    erg = None
    for rev in ("D", "C"):
        f = mitgeliefert(rev)
        if f is None:
            continue
        try:
            p = ablegen(f)
        except (OSError, FV2Fehler):
            continue
        erg = erg or p
    return erg


def bibliothek():
    """Dateien im Ordner (nur plausible), neueste zuerst: Liste von dicts mit pfad, name, datum plus beschreibe()."""
    out = []
    for f in ordner().glob("*.bin"):
        try:
            image = f.read_bytes()
            pruefen(image)
        except (OSError, FV2Fehler):
            continue
        d = beschreibe(image)
        d.update(pfad=f, name=f.name, zeit=f.stat().st_mtime, datum=time.strftime("%Y-%m-%d %H:%M", time.localtime(f.stat().st_mtime)),
                 sicherung=f.name.startswith("Sicherung-"))
        out.append(d)
    out.sort(key=lambda d: d["zeit"], reverse=True)
    return out


def ablegen(quelle, name=None):
    """Datei (Pfad) in den Ordner kopieren, falls dieselbe Datei (gleicher Inhalt) noch nicht dort liegt. Rueckgabe: Pfad in der Bibliothek."""
    import shutil
    from pathlib import Path
    quelle = Path(quelle)
    image = quelle.read_bytes()
    pruefen(image)
    sha = hashlib.sha256(image).hexdigest()
    for f in ordner().glob("*.bin"):
        try:
            if hashlib.sha256(f.read_bytes()).hexdigest() == sha:
                return f
        except OSError:
            pass
    roh = re.sub(r"[^A-Za-z0-9._-]", "_", name or quelle.name)
    ziel = ordner() / roh
    n = 1
    while ziel.exists():
        ziel = ordner() / f"{Path(roh).stem}-{n}{Path(roh).suffix}"
        n += 1
    shutil.copyfile(quelle, ziel)
    return ziel


def letzte_sicherung():
    """Neueste Sicherung aus dem Geraet (Eintrag von bibliothek()) oder None."""
    return next((d for d in bibliothek() if d["sicherung"]), None)


def suche_simplevna():
    """Neueste SimpleVNA-Veroeffentlichung bei GitHub: Liste von (version, dateiname, release) fuer den F V2; leer, wenn keine dabei ist."""
    from . import update
    rel = update.check()
    if not rel:
        return []
    out = []
    for name in rel["assets"]:
        m = SIMPLEVNA_DATEI.fullmatch(name)
        if m:
            out.append((m.group(1), name, rel))
    return out


def laden_simplevna(eintrag, fortschritt=lambda p: None):
    """Datei laden und gegen die (signierte) Pruefsummenliste der Veroeffentlichung pruefen. Rueckgabe: Pfad in der Bibliothek."""
    from . import update
    version, name, rel = eintrag
    datei = update.download(rel, name, fortschritt)
    pruefen(datei.read_bytes())
    return ablegen(datei, name)


def _sichern(k, fortschritt=lambda p: None):
    """Programmspeicher des Geraets (0x08010000 bis 0x08047FFF) ueber die Konsole lesen und in ordner() ablegen.
    Rueckgabe: Pfad der Sicherung. Gelesen wird nur die Anwendung, nie der Hersteller-Lader."""
    block, ende = 4096, 224 * 1024
    daten = bytearray()
    for off in range(0, ende, block):
        r = k.befehl(f"fr {FLASH_START + off:08x} {block}", 10)
        zeilen = r.split()
        if not zeilen or zeilen[-1] != "ok" or len(zeilen) != block // 64 + 1 or any(len(z) != 128 for z in zeilen[:-1]):
            raise FV2Fehler(_t("Das Gerät konnte seine Firmware nicht herausgeben. Es wurde nichts geschrieben."))
        daten += bytes.fromhex("".join(zeilen[:-1]))
        fortschritt(len(daten) / ende)
    while daten and daten[-1] == 0xFF:
        daten.pop()
    daten += b"\xff" * (-len(daten) % 4)
    # Der Hersteller-Lader schreibt hinter jede Firmware immer ein Nullwort mehr. Beim Zurückspielen schreibt er es wieder
    # dazu; wir lassen genau dieses eine Wort weg, sonst würde die Datei mit jeder Runde Sichern und Zurückspielen länger.
    if daten.endswith(b"\x00\x00\x00\x00"):
        del daten[-4:]
    if len(daten) < 4096:
        raise FV2Fehler(_t("Im Gerät liegt keine Firmware, die sich sichern lässt. Es wurde nichts geschrieben."))
    pfad = ordner() / f"Sicherung-{time.strftime('%Y%m%d-%H%M%S')}-{hashlib.sha256(daten).hexdigest()[:8]}.bin"
    pfad.write_bytes(bytes(daten))
    return pfad


def sichern(port, fortschritt=lambda p: None):
    """Nur sichern. Rueckgabe: Pfad."""
    k = _Konsole(port)
    try:
        ok, info = _ist_f_v2(k)
        if not ok:
            raise FV2Fehler(_t("Das Gerät meldet sich nicht als NanoVNA-F V2 mit SimpleVNA-Firmware. Es wurde nichts geschrieben."))
        if "fr" not in k.befehl("help", 3).split():
            raise FV2Fehler(_t("Diese SimpleVNA-Firmware kann ihren Speicher noch nicht herausgeben."))
        return _sichern(k, fortschritt)
    finally:
        k.close()


def baudatum(info):
    m = re.search(r"Build time:\s*(.+)", info)
    return m.group(1).strip() if m else ""


def aufspielen(port, image, fortschritt=lambda p: None, meldung=lambda t: None, abbruch=lambda: False, fremd=False):
    """Firmware auf den F V2 schreiben, vorher die jetzige sichern. fremd=True: andere Firmware (zum Beispiel DipStick); nach dem Neustart zaehlt dann jede Antwort der Konsole. Rueckgabe: (Bauzeit der neuen Firmware aus "info", Pfad der Sicherung oder None)."""
    pruefen(image)
    k = _Konsole(port)
    try:
        ok, info = _ist_f_v2(k)
        if not ok:
            raise FV2Fehler(_t("Das Gerät meldet sich nicht als NanoVNA-F V2 mit SimpleVNA-Firmware. Es wurde nichts geschrieben. "
                            "(Mit der Hersteller-Firmware geht das Aufspielen nur mit gedrückter Mitteltaste beim Einschalten.)"))
        alt = baudatum(info)
        if not passt_zur_revision(image, info):
            raise FV2Fehler(_t("Diese Datei ist für eine andere Hardware-Revision des F V2 gebaut, als dein Gerät hat (Revision {0}). Es wurde nichts geschrieben.").format(geraet_revision(info)))
        if "upd" not in k.befehl("help", 3):
            raise FV2Fehler(_t("Diese SimpleVNA-Firmware kennt das Aufspielen über USB noch nicht. Es wurde nichts geschrieben."))
        sicherung = None
        if "fr" in k.befehl("help", 3).split():
            meldung(_t("Die jetzige Firmware wird gesichert …"))
            sicherung = _sichern(k, lambda p: fortschritt(p * 0.0))
        crc = zlib.crc32(image) & 0xFFFFFFFF
        meldung(_t("Platz im Gerät wird vorbereitet …"))
        r = k.befehl(f"upd b {len(image)} {crc:08x}", 90)
        if not r.endswith("ok"):
            raise FV2Fehler(_t('Das Gerät hat das Aufspielen abgelehnt ({0}). Es wurde nichts geändert.').format(r.split()[-1] if r else "?"))
        meldung(_t("Firmware wird übertragen. Kabel nicht ziehen."))
        for off in range(0, len(image), CHUNK):
            if abbruch():
                raise FV2Fehler(_t("Abgebrochen. Am Gerät wurde nichts verändert."))
            r = k.befehl(f"upd d {off} {image[off:off + CHUNK].hex()}", 5)
            if not r.endswith("ok"):
                raise FV2Fehler(_t("Die Übertragung wurde unterbrochen. Am Gerät wurde nichts verändert, bitte noch einmal versuchen."))
            if off % (CHUNK * 64) == 0:
                fortschritt(off / len(image))
        meldung(_t("Prüfe, was im Gerät angekommen ist …"))
        r = k.befehl("upd e", 60)
        if not r.endswith("ok"):
            raise FV2Fehler(_t("Die Prüfsumme im Gerät stimmt nicht. Am laufenden Programm wurde nichts verändert, bitte noch einmal versuchen."))
        fortschritt(1.0)
        meldung(_t("Das Gerät startet neu und übernimmt die Firmware …"))
        try:
            k.s.write(b"reset\r")
            k.s.flush()
        except (OSError, serial.SerialException):
            pass
    finally:
        try:
            k.close()
        except (OSError, serial.SerialException):
            pass
    # warten, bis das Geraet wieder da ist
    ende = time.monotonic() + 60
    time.sleep(6)
    while time.monotonic() < ende and not abbruch():
        try:
            if fremd:   # andere Firmware, andere USB-Kennung: Windows vergibt oft eine neue COM-Nummer
                neu = [p.device for p in list_ports.comports() if (p.vid, p.pid) == (0x0483, 0x5740)]
                if not neu:
                    time.sleep(1)
                    continue
                port = neu[0]
            k = _Konsole(port)
            try:
                if fremd:
                    k.s.write(b"\r")
                    time.sleep(0.3)
                    text = k.befehl("version", 3)
                    ok, info = bool(text), (text.splitlines() or [""])[0]
                else:
                    ok, info = _ist_f_v2(k)
            finally:
                k.close()
            if ok:
                return (info if fremd else baudatum(info)), sicherung
        except (OSError, serial.SerialException):
            pass
        time.sleep(1)
    raise FV2Fehler(_t("Das Gerät hat sich nach dem Neustart nicht wieder gemeldet. Bitte aus- und wieder einschalten."))
