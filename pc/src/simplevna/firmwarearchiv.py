"""Firmware-Bibliothek: jede aufgespielte oder abgelegte Firmware bleibt im Datenordner erhalten. GPL v3 oder neuer.

So kann man später zu einer früheren Fassung zurück oder zwischen SimpleVNA, DipStick, der Original-Firmware
und anderen wechseln. Fremde Dateien werden nicht verändert, nur auf Plausibilität geprüft (Größe, Startadresse)
und mit Herkunft, Version, Datum und Prüfsumme vermerkt.
"""
from .i18n import _t
import hashlib
import json
import re
import shutil
import time
import urllib.request
from pathlib import Path

from . import core, flasher

HERKUENFTE = ("SimpleVNA", "DipStick", _t("Original des Herstellers"), _t("Andere"))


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
    return _t("Andere"), (m.group(1) if m else "")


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
        raise flasher.FlashError(_t("Die abgelegte Datei wurde verändert (Prüfsumme stimmt nicht). Es wird nichts geschrieben."))
    pruefen(daten)
    return daten


def titel(eintrag):
    v = f" {eintrag['version']}" if eintrag.get("version") else ""
    return f"{_t(eintrag.get('herkunft', 'Andere'))}{v}"


# --- DipStick: die Firmware der Gemeinschaft für den LiteVNA 64 (HamRadioDude/NanoVNA-DipStick) ---
DIPSTICK_API = "https://api.github.com/repos/HamRadioDude/NanoVNA-DipStick/releases?per_page=30"
DIPSTICK_PREFIX = "https://github.com/HamRadioDude/NanoVNA-DipStick/releases/download/"
DIPSTICK_DATEI = re.compile(r"LiteVNA64_DipStick-V(\d+(?:\.\d+)*)(-test\d+)?\.bin")
MAX_GROESSE = 400_000   # größer als jede Firmware für dieses Gerät, schützt vor falschen Dateien


def _offen(url):
    req = urllib.request.Request(url, headers={"User-Agent": "SimpleVNA", "Accept": "application/vnd.github+json"})
    from . import netz
    return netz.urlopen(req, timeout=20)


DIPSTICK_DATEI_FV2 = re.compile(r"NanoVNA-FV2_DipStick-V(\d+(?:\.\d+)*)(-test\d+)?\.bin")   # Rev. D; die RevC-Dateien ("FV2-RevC") sind absichtlich nicht dabei


def suche_dipstick(muster=None):
    """Fassungen von DipStick für den LiteVNA 64 bei GitHub: Liste von dicts (neueste zuerst).
    Nur die Datei 'LiteVNA64_DipStick-V….bin'; andere Dateien der Veröffentlichung werden nicht angeboten.
    Mit muster: Dateiname des anderen Geräts (zum Beispiel DIPSTICK_DATEI_FV2)."""
    muster = muster or DIPSTICK_DATEI
    with _offen(DIPSTICK_API) as r:
        releases = json.loads(r.read(2_000_000).decode("utf-8"))
    out, gesehen = [], set()
    for rel in releases:
        for a in rel.get("assets", []):
            m = muster.fullmatch(a.get("name", ""))
            url = a.get("browser_download_url", "")
            if not m or not url.startswith(DIPSTICK_PREFIX):
                continue
            version = m.group(1) + (m.group(2) or "")
            if version in gesehen:   # gleiche Datei in Test- und Endveröffentlichung: einmal
                continue
            gesehen.add(version)
            out.append({"version": version, "name": a["name"], "url": url, "groesse": int(a.get("size") or 0),
                        "test": bool(m.group(2)) or bool(rel.get("prerelease")), "titel": rel.get("name", ""),
                        "tag": rel.get("tag_name", ""), "datum": str(rel.get("published_at", ""))[:10]})
    out.sort(key=lambda e: tuple(int(x) for x in re.findall(r"\d+", e["version"])), reverse=True)
    return out


def herunterladen_dipstick(eintrag, fortschritt=lambda p: None):
    """Datei von GitHub in einen Zwischenordner laden. Gibt den Pfad zurück. Nur die feste GitHub-Adresse von DipStick."""
    url = eintrag["url"]
    if not url.startswith(DIPSTICK_PREFIX) or eintrag["groesse"] > MAX_GROESSE:
        raise flasher.FlashError(_t("Diese Datei wird nicht geladen (Adresse oder Größe unerwartet)."))
    ziel = ordner() / "geladen"
    ziel.mkdir(exist_ok=True)
    datei = ziel / eintrag["name"]
    daten, geladen = bytearray(), 0
    with _offen(url) as r:
        gesamt = int(r.headers.get("Content-Length") or eintrag["groesse"] or 1)
        while True:
            block = r.read(16384)
            if not block:
                break
            daten += block
            geladen += len(block)
            if geladen > MAX_GROESSE:
                raise flasher.FlashError(_t("Die Datei ist größer als erwartet. Abgebrochen."))
            fortschritt(min(1.0, geladen / gesamt))
    datei.write_bytes(bytes(daten))
    return datei


# --- Sicherung der Firmware, die gerade im Gerät läuft (nur SimpleVNA-Firmware ab V2.0 kann das) ---
DUMP_FW_START, DUMP_FW_ENDE = 0x4000, 0x50000   # im Abzug des ganzen Flashs liegt die Firmware hier


def firmware_aus_abzug(abzug):
    """Aus dem Abzug des ganzen Flashs (FLSHnnnn.BIN) das aufspielbare Firmware-Abbild schneiden."""
    teil = bytes(abzug[DUMP_FW_START:DUMP_FW_ENDE]).rstrip(b"\xff")
    teil += b"\xff" * (-len(teil) % 4)   # auf ganze Wörter auffüllen
    pruefen(teil)
    return teil


def sicherung_vom_geraet(dev, fortschritt=lambda p: None, say=lambda t: None):
    """Lässt das Gerät seinen Flash auf die SD-Karte schreiben, holt die Datei, schneidet die Firmware heraus und
    legt sie in der Bibliothek ab. Gibt den Eintrag zurück. Die Datei auf der Karte wird danach wieder gelöscht."""
    from . import sdkarte
    say(_t("Das Gerät sichert seine Firmware auf die SD-Karte …"))
    with sdkarte._Sitzung(dev) as sess:
        antwort = sess.zeile("fwdump", timeout=120)
    m = re.search(r"(FLSH\d+\.BIN)", antwort)
    if not m or "error" in antwort:
        raise flasher.FlashError(_t("Das Gerät konnte seine Firmware nicht sichern (SD-Karte eingelegt und frei?)."))
    name = m.group(1)
    say(_t("Hole die Sicherung vom Gerät …"))
    dateien, _frei, _ges = sdkarte.liste(dev)
    groesse = next((d.groesse for d in dateien if d.name.upper() == name), 0)
    abzug = sdkarte.holen(dev, name, groesse, fortschritt)
    abbild = firmware_aus_abzug(abzug)
    h0, v0 = erkenne("", abbild)
    tmp = ordner() / "geladen"
    tmp.mkdir(exist_ok=True)
    datei = tmp / f"Sicherung-{time.strftime('%Y%m%d-%H%M%S')}-{(v0 or 'Firmware')}.bin"
    datei.write_bytes(abbild)
    eintrag = hinzufuegen(datei, "Sicherung vom Gerät", v0, _t('Von deinem Gerät gesichert vor dem Aufspielen ({0} {1})').format(h0, v0))
    try:
        sdkarte.loeschen(dev, name)
    except Exception:
        pass
    return eintrag
