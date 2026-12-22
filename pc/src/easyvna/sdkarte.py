"""SD-Karte im LiteVNA ueber die normale USB-Verbindung (SimpleVNA-Firmware ab V1.9).

Dateien auflisten, auf den PC holen, auf die Karte laden und loeschen. Kein Laufwerk, kein Treiber:
die Befehle laufen ueber dieselbe serielle Verbindung wie das Messen (sdls, sdget, sdput, sddel).
Waehrend einer Uebertragung haelt das Programm die Verbindung fest, das Geraet misst in der Zeit nicht.
Reines Python mit pyserial: gleich fuer Windows, Linux, Raspberry Pi und Mac.
"""
from .i18n import _t

import re
import time
import zlib

from .core import NichtUnterstuetzt

ZEILE = 64  # Bytes je Datenzeile beim Hochladen (die Firmware nimmt bis 64)
FEHLER = {"-1": _t("Keine SD-Karte im Gerät."), "-2": _t("Die Karte ist nicht mit FAT32 formatiert."),
          "-3": _t("Fehler beim Lesen oder Schreiben der Karte."), "-4": _t("Die Datei gibt es auf der Karte nicht.")}


class KartenFehler(NichtUnterstuetzt):
    """Etwas mit der Karte oder der Datei klappt nicht; die Verbindung zum Gerät bleibt bestehen."""


class Datei:
    def __init__(self, name, groesse, lang):
        self.name = name  # 8.3-Name, mit dem das Gerät die Datei öffnet
        self.groesse = groesse
        self.lang = lang or name  # langer Name, wie Windows ihn geschrieben hat

    def __repr__(self):
        return _t('Datei({0!r}, {1}, {2!r})').format(self.name, self.groesse, self.lang)


def firmware_version(text):
    m = re.search(r"SimpleVNA.*?\bV(\d+)\.(\d+)", text or "")
    return (int(m.group(1)), int(m.group(2))) if m else None


def kann(dev):
    """True, wenn das verbundene Gerät die SD-Befehle kennt (LiteVNA mit SimpleVNA-Firmware ab V1.9)."""
    if dev.vna is None or getattr(dev, "text_family", False):
        return False
    try:
        v = firmware_version(dev.firmware_text())
    except Exception:
        return False
    return bool(v and v >= (1, 9))


def _serial(dev):
    if dev.vna is None:
        raise KartenFehler(_t("Kein Gerät verbunden."))
    if getattr(dev, "text_family", False):
        raise KartenFehler(_t("Die SD-Karte lässt sich nur beim LiteVNA mit SimpleVNA-Firmware über USB erreichen."))
    return dev.vna.serial


def _fehler(text):
    m = re.search(r"error (\S+)", text)
    if not m:
        return None
    return FEHLER.get(m.group(1), _t('Das Gerät meldet einen Fehler ({0}).').format(m.group(1)))


class _Sitzung:
    """Hält die Verbindung für eine ganze Aktion fest und schickt Konsolenzeilen."""

    def __init__(self, dev):
        self.ser = _serial(dev)

    def __enter__(self):
        self.ser.lock.acquire()
        self.alt = self.ser.timeout
        self.ser.timeout = 0.2
        self.ser.write(bytes(8))  # Binärprotokoll in den Grundzustand, angefangene Zeile verwerfen
        time.sleep(0.1)
        self.ser.reset_input_buffer()
        return self

    def __exit__(self, *exc):
        try:
            self.ser.reset_input_buffer()
            self.ser.timeout = self.alt
        finally:
            self.ser.lock.release()

    def zeile(self, text, timeout=5.0, je_zeile=None):
        """Schickt eine Zeile und liest die Antwort bis zur Eingabeaufforderung "ch> ".
        je_zeile(zeile) bekommt jede fertige Antwortzeile, sobald sie da ist (für lange Dateien)."""
        self.ser.write(text.encode("ascii") + b"\r")
        puffer = b""
        rest = b""
        t0 = time.monotonic()
        while True:
            neu = self.ser.read(self.ser.in_waiting or 1)
            if neu:
                t0 = time.monotonic()
                puffer += neu
                if je_zeile:
                    rest += neu
                    *fertig, rest = rest.split(b"\n")
                    for z in fertig:
                        je_zeile(z.decode("latin-1").strip())
                if puffer.endswith(b"ch> "):
                    break
            elif time.monotonic() - t0 > timeout:
                raise IOError(_t("Das Gerät antwortet nicht mehr. USB-Kabel prüfen und neu verbinden."))
        text = puffer[:-4].decode("latin-1")
        return text


def liste(dev):
    """(Dateien, frei in KB oder None, gesamt in KB oder None)"""
    with _Sitzung(dev) as s:
        antwort = s.zeile("sdls", timeout=8)
    f = _fehler(antwort)
    if f:
        raise KartenFehler(f)
    dateien, frei, gesamt = [], None, None
    for z in antwort.splitlines():
        z = z.strip()
        if not z or z.startswith("end"):
            continue
        if z.startswith("space "):
            teile = z.split()
            frei = int(teile[1]) if teile[1] != "-1" else None
            gesamt = int(teile[2])
            continue
        teile = z.split(" ", 2)
        if len(teile) >= 2 and teile[1].isdigit():
            dateien.append(Datei(teile[0], int(teile[1]), teile[2].strip() if len(teile) > 2 else ""))
    return dateien, frei, gesamt


def holen(dev, name, groesse=0, fortschritt=lambda p: None, abbrechen=lambda: False):
    """Inhalt der Datei name (8.3) als bytes, mit CRC-32 geprüft."""
    teile, ende, zaehler = [], [], [0]

    def je_zeile(z):
        if z.startswith("end"):
            ende.append(z)
        elif z and re.fullmatch(r"[0-9a-f]+", z):
            teile.append(bytes.fromhex(z))
            zaehler[0] += len(z) // 2
            if groesse and len(teile) % 64 == 0:
                fortschritt(min(1.0, zaehler[0] / groesse))

    with _Sitzung(dev) as s:
        antwort = s.zeile(_t('sdget {0}').format(name), timeout=8, je_zeile=je_zeile)
    if "sd error" in antwort:
        raise KartenFehler(_t('{0} ließ sich nicht von der Karte lesen.').format(name))
    daten = b"".join(teile)
    m = re.search(r"end ([0-9a-f]{8})", ende[-1] if ende else "")
    if not m or zlib.crc32(daten) != int(m.group(1), 16) or (groesse and len(daten) != groesse):
        raise KartenFehler(_t('{0}: Die Übertragung war fehlerhaft. Bitte noch einmal versuchen.').format(name))
    fortschritt(1.0)
    return daten


def senden(dev, daten, name, fortschritt=lambda p: None, abbrechen=lambda: False, pruefen=True):
    """Legt daten als name (8.3) auf die Karte. Eine Datei gleichen Namens wird erst ersetzt,
    wenn die neue vollständig und geprüft ist. Danach wird sie zur Kontrolle zurückgelesen."""
    if not re.fullmatch(r"[A-Z0-9_~-]{1,8}(\.[A-Z0-9]{1,3})?", name):
        raise ValueError(_t("Der Name auf der Karte muss kurz sein: bis 8 Zeichen, Punkt, bis 3 Zeichen (z. B. UPDATE.BIN)."))
    with _Sitzung(dev) as s:
        antwort = s.zeile(_t('sdput {0} {1}').format(name, len(daten)))
        if "ready" not in antwort:
            raise KartenFehler(_fehler(antwort) or _t("Das Gerät nimmt die Datei nicht an."))
        try:
            for i in range(0, len(daten), ZEILE):
                if abbrechen():
                    raise KartenFehler(_t("Abgebrochen. Auf der Karte hat sich nichts geändert."))
                antwort = s.zeile("w " + daten[i:i + ZEILE].hex())
                if "error" in antwort:
                    raise KartenFehler(_t("Fehler beim Schreiben auf die Karte. Auf der Karte hat sich nichts geändert."))
                if (i // ZEILE) % 32 == 0:
                    fortschritt(0.9 * i / max(1, len(daten)) if pruefen else i / max(1, len(daten)))
            antwort = s.zeile(_t('sdput end {0:08x}').format(zlib.crc32(daten)), timeout=10)
        except Exception:
            try:
                s.zeile(_t("sdput abort"))
            except Exception:
                pass
            raise
    if "ok" not in antwort:
        raise KartenFehler(_fehler(antwort) or _t("Die Datei kam nicht vollständig an. Auf der Karte hat sich nichts geändert."))
    if pruefen:
        zurueck = holen(dev, name, len(daten), lambda p: fortschritt(0.9 + 0.1 * p))
        if zurueck != daten:
            raise KartenFehler(_t('{0} steht nicht richtig auf der Karte. Bitte noch einmal versuchen.').format(name))
    fortschritt(1.0)


def loeschen(dev, name):
    with _Sitzung(dev) as s:
        antwort = s.zeile(_t('sddel {0}').format(name))
    if "ok" not in antwort:
        raise KartenFehler(_fehler(antwort) or _t('{0} ließ sich nicht löschen.').format(name))


def kurzname(dateiname, belegt=()):
    """Vorschlag für einen 8.3-Namen aus einem PC-Dateinamen, z. B. liteVNA64-20261218.bin -> LITEVNA6.BIN.
    belegt: Namen, die schon auf der Karte stehen (werden nicht doppelt vergeben, außer UPDATE.BIN)."""
    stamm, _, endung = dateiname.rpartition(".") if "." in dateiname else (dateiname, "", "")
    stamm = re.sub(r"[^A-Z0-9_-]", "", stamm.upper()) or "DATEI"
    endung = re.sub(r"[^A-Z0-9]", "", endung.upper())[:3]
    def mach(s):
        return s + ("." + endung if endung else "")
    vorschlag = mach(stamm[:8])
    belegt = {b.upper() for b in belegt}
    n = 1
    while vorschlag in belegt and n < 100:
        tail = f"~{n}"
        vorschlag = mach(stamm[:8 - len(tail)] + tail)
        n += 1
    return vorschlag
