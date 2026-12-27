"""Besitzertext (Rufzeichen) im Messgerät lesen und ändern. GPL v3 oder neuer.

Der Text (bis 50 Zeichen) steht im Gerät, erscheint im Startbild und im Hauptmenü und bleibt nach dem Ausschalten erhalten.
Konsolenbefehl am Gerät: `owner` (anzeigen), `owner TEXT` (speichern), `owner -` (löschen).
Zurzeit: NanoVNA-F V2 mit SimpleVNA-Firmware.
"""
import re
import time

from .i18n import _t

MAX = 50


class BesitzerFehler(Exception):
    pass


def kann(dev):
    """Gerät der Textfamilie mit SimpleVNA-Firmware (die den Befehl „owner“ kennt)?"""
    return bool(dev is not None and dev.vna is not None and getattr(dev, "text_family", False)
                and dev.firmware_art() == "simplevna")


def _zeile(dev, befehl):
    serial = dev.vna.serial
    old = serial.timeout
    with serial.lock:
        serial.timeout = 0.5
        try:
            serial.reset_input_buffer()
            serial.write(befehl.encode("ascii", "replace") + b"\r")
            time.sleep(0.6)
            roh = serial.read(serial.in_waiting or 1).decode("latin-1", "replace")
            serial.reset_input_buffer()
        finally:
            serial.timeout = old
    zeilen = [z.strip() for z in roh.replace("\r", "\n").splitlines()]
    zeilen = [z for z in zeilen if z and not z.startswith("ch>") and z != befehl.strip()]
    if any(z.startswith("error") for z in zeilen):
        raise BesitzerFehler(_t("Das Gerät hat den Text abgelehnt (höchstens 50 Zeichen, nur Buchstaben, Ziffern und Satzzeichen ohne Umlaute)."))
    if any("not recognised" in z.lower() or "not recognized" in z.lower() for z in zeilen):
        raise BesitzerFehler(_t("Dieses Gerät kennt den Besitzertext noch nicht. Bitte die Firmware aktualisieren."))
    return zeilen[0] if zeilen else ""


def lesen(dev):
    return _zeile(dev, "owner")


def schreiben(dev, text):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > MAX:
        raise BesitzerFehler(_t("Höchstens 50 Zeichen."))
    if any(ord(c) < 32 or ord(c) > 126 for c in text):
        raise BesitzerFehler(_t("Nur einfache Zeichen ohne Umlaute (Buchstaben A–Z, Ziffern, Satzzeichen)."))
    return _zeile(dev, "owner " + (text if text else "-"))
