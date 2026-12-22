"""Firmware-Bibliothek: jede aufgespielte oder abgelegte Firmware bleibt im Datenordner erhalten. GPL v3 oder neuer.

So kann man später zu einer früheren Fassung zurück oder zwischen SimpleVNA, DipStick, der Original-Firmware
und anderen wechseln. Fremde Dateien werden nicht verändert, nur auf Plausibilität geprüft (Größe, Startadresse)
und mit Herkunft, Version, Datum und Prüfsumme vermerkt.
"""
import hashlib
import json
import re
import shutil
import time
from pathlib import Path

from . import core, flasher

HERKUENFTE = ("SimpleVNA", "DipStick", "Original des Herstellers", "Andere")


def ordner():
    p = core.data_dir() / "firmware-archiv"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _index_pfad():
    return ordner() / "index.json"


def laden():
    """Liste der Einträge (neueste zuerst). Jeder Eintrag ist ein dict mit Datei, herkunft, version, sha, datum, notiz."""
    try:
        daten = json.loads(_index_pfad().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = [e for e in daten if isinstance(e, dict) and (ordner() / e.get("datei", "?")).is_file()]
    return sorted(out, key=lambda e: e.get("datum", ""), reverse=True)


def _speichern(liste):
    _index_pfad().write_text(json.dumps(liste, indent=1, ensure_ascii=False), encoding="utf-8")


def erkenne(name, abbild):
    """(Herkunft, Version) aus Dateiname und Inhalt, so gut es geht; sonst ('Andere', '')."""
    m = re.search(r"(?:SimpleVNA|EasyVNA)_LiteVNA64-V(\d+(?:\.\d+)+)", name)
    if m:
        return "SimpleVNA", m.group(1)
    low = name.lower()
    text = abbild[:0x60000].decode("latin-1", "replace")
    m = re.search(r"SimpleVNA for LiteVNA 64[^\n\x00]{0,60}?\bV(\d+(?:\.\d+)+)", text)
    if m:  # die eigene Firmware nennt sich selbst (auch bei umbenannter Datei)
        return "SimpleVNA", m.group(1)
    m = re.search(r"DipStick[^\n]{0,40}?(\d+\.\d+(?:\.\d+)?)", name + " " + text[:200000], re.I)
    if "dipstick" in low or "dipstick" in text.lower()[:200000]:
        return "DipStick", (m.group(1) if m else "")
    m = re.search(r"(\d+\.\d+(?:\.\d+)*)", name)
    return "Andere", (m.group(1) if m else "")


def pruefen(abbild):
    """Dieselbe Plausibilitätsprüfung wie beim Aufspielen: wirft FlashError, wenn die Datei kein Abbild ist."""
    flasher.check_image(abbild)


def hinzufuegen(pfad, herkunft=None, version=None, notiz=""):
    """Datei in die Bibliothek legen (Kopie). Gibt den Eintrag zurück. Gleiche Datei (Prüfsumme) nur einmal."""
    pfad = Path(pfad)
    abbild = pfad.read_bytes()
    pruefen(abbild)
    sha = hashlib.sha256(abbild).hexdigest()
    liste = laden()
    for e in liste:
        if e.get("sha") == sha:
            return e
    h0, v0 = erkenne(pfad.name, abbild)
    herkunft = herkunft or h0
    version = version if version is not None else v0
    name = re.sub(r"[^A-Za-z0-9._-]", "_", pfad.name)
    ziel = ordner() / name
    n = 1
    while ziel.exists():
        ziel = ordner() / f"{Path(name).stem}-{n}{Path(name).suffix}"
        n += 1
    shutil.copyfile(pfad, ziel)
    eintrag = {"datei": ziel.name, "herkunft": herkunft, "version": version, "sha": sha, "groesse": len(abbild),
               "datum": time.strftime("%Y-%m-%d %H:%M"), "notiz": notiz}
    liste.append(eintrag)
    _speichern(liste)
    return eintrag


def entfernen(eintrag):
    liste = [e for e in laden() if e.get("sha") != eintrag.get("sha")]
    try:
        (ordner() / eintrag["datei"]).unlink()
    except OSError:
        pass
    _speichern(liste)


def pfad(eintrag):
    return ordner() / eintrag["datei"]


def lesen(eintrag):
    """Abbild des Eintrags; prüft dabei, dass die Datei noch zur gemerkten Prüfsumme passt."""
    daten = pfad(eintrag).read_bytes()
    if hashlib.sha256(daten).hexdigest() != eintrag.get("sha"):
        raise flasher.FlashError("Die abgelegte Datei wurde verändert (Prüfsumme stimmt nicht). Es wird nichts geschrieben.")
    pruefen(daten)
    return daten


def titel(eintrag):
    v = f" {eintrag['version']}" if eintrag.get("version") else ""
    return f"{eintrag.get('herkunft', 'Andere')}{v}"
