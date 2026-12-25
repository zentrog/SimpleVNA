"""NanoVNA-H4: Firmware anderer Entwickler bei GitHub suchen, laden und ablegen. GPL v3 oder neuer.

Quellen (nur diese festen Adressen): DiSlord/NanoVNA-D und hugen79/NanoVNA-H. Dateien werden nur auf Plausibilität
geprüft (Größe, Startadressen); was darin steckt, liegt in der Verantwortung dessen, der sie aufspielt. Aufgespielt wird
über den DFU-Weg des H4-Abschnitts, der vorher immer den ganzen Speicher des Geräts sichert.
"""
from .i18n import _t
import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

from . import h4sicherung as h4

QUELLEN = (
    ("DiSlord", "DiSlord/NanoVNA-D", re.compile(r"NanoVNA[.-]H4\.v(\d+(?:\.\d+)+)\.bin")),
    ("hugen79", "hugen79/NanoVNA-H", re.compile(r"NanoVNA-H4-(MS|SI|ZK)_(\d{8})\.bin")),
)
MAX_GROESSE = 400_000
MIN_GROESSE = 50_000   # jede bekannte H4-Firmware ist größer (kleinste gesehene: 87 KB)


class H4QuellenFehler(Exception):
    pass


def _offen(url):
    from . import netz
    req = urllib.request.Request(url, headers={"User-Agent": "SimpleVNA", "Accept": "application/vnd.github+json"})
    return netz.urlopen(req, timeout=20)


def pruefen_bild(daten):
    """Sieht die Datei wie eine Firmware für den H4 (STM32F303, Start bei 0x08000000) aus? Wirft H4QuellenFehler."""
    if not MIN_GROESSE <= len(daten) <= h4.MAX_BILD:
        raise H4QuellenFehler(_t("Die Datei hat keine plausible Größe für eine H4-Firmware."))
    sp = int.from_bytes(daten[0:4], "little")
    entry = int.from_bytes(daten[4:8], "little")
    if not (0x20000000 < sp <= 0x2000A000) or not (h4.FLASH_START <= entry < h4.FLASH_START + len(daten) and entry & 1):
        raise H4QuellenFehler(_t("Die Datei ist keine Firmware für den NanoVNA-H4."))
    if b"NanoVNA-F_V2" in daten or b"NanoVNA-F V2" in daten or b"SimpleVNA for LiteVNA 64" in daten:
        raise H4QuellenFehler(_t("Die Datei ist für ein anderes Gerät gebaut."))


def suche():
    """Neueste H4-Dateien der beiden Quellen: Liste von dicts (neueste je Quelle und Variante zuerst)."""
    out = []
    fehler = []
    for quelle, repo, muster in QUELLEN:
        try:
            with _offen(f"https://api.github.com/repos/{repo}/releases?per_page=6") as r:
                releases = json.loads(r.read(3_000_000).decode("utf-8"))
        except (OSError, ValueError) as exc:
            fehler.append(exc)
            continue
        prefix = f"https://github.com/{repo}/releases/download/"
        gesehen = set()
        for rel in releases:
            for a in rel.get("assets", []):
                m = muster.fullmatch(a.get("name", ""))
                url = a.get("browser_download_url", "")
                if not m or not url.startswith(prefix):
                    continue
                if quelle == "DiSlord":
                    version, variante = m.group(1), ""
                else:
                    variante, version = m.group(1), m.group(2)
                if (version, variante) in gesehen or len([e for e in out if e["quelle"] == quelle and e["variante"] == variante]) >= 2:
                    continue
                gesehen.add((version, variante))
                out.append({"quelle": quelle, "repo": repo, "version": version, "variante": variante, "name": a["name"],
                            "url": url, "prefix": prefix, "groesse": int(a.get("size") or 0),
                            "datum": str(rel.get("published_at", ""))[:10], "test": bool(rel.get("prerelease"))})
    if not out and fehler:
        raise fehler[0]
    return out


def ordner():
    p = h4.ordner() / "firmware"
    p.mkdir(parents=True, exist_ok=True)
    return p


def laden(eintrag, fortschritt=lambda p: None):
    """Datei laden, prüfen und im Ordner ablegen. Gibt den Pfad zurück."""
    if not eintrag["url"].startswith(eintrag["prefix"]) or eintrag["groesse"] > MAX_GROESSE:
        raise H4QuellenFehler(_t("Diese Datei wird nicht geladen (Adresse oder Größe unerwartet)."))
    daten, geladen = bytearray(), 0
    with _offen(eintrag["url"]) as r:
        gesamt = int(r.headers.get("Content-Length") or eintrag["groesse"] or 1)
        while True:
            block = r.read(16384)
            if not block:
                break
            daten += block
            geladen += len(block)
            if geladen > MAX_GROESSE:
                raise H4QuellenFehler(_t("Die Datei ist größer als erwartet. Abgebrochen."))
            fortschritt(min(1.0, geladen / gesamt))
    pruefen_bild(bytes(daten))
    return ablegen_bytes(bytes(daten), eintrag["name"])


def ablegen_bytes(daten, name):
    sha = hashlib.sha256(daten).hexdigest()
    for f in ordner().glob("*.bin"):
        try:
            if hashlib.sha256(f.read_bytes()).hexdigest() == sha:
                return f
        except OSError:
            pass
    roh = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    ziel = ordner() / roh
    n = 1
    while ziel.exists():
        ziel = ordner() / f"{Path(roh).stem}-{n}{Path(roh).suffix}"
        n += 1
    ziel.write_bytes(daten)
    return ziel


def ablegen(pfad):
    daten = Path(pfad).read_bytes()
    pruefen_bild(daten)
    return ablegen_bytes(daten, Path(pfad).name)


def beschreibe(daten, name=""):
    art = "SimpleVNA" if b"SimpleVNA" in daten else ("DiSlord" if b"DiSlord" in daten else "unbekannt")
    m = re.search(rb"(?:version|Version)[: ]*v?(\d+\.\d+\.\d+)", daten)
    return {"art": art, "version": m.group(1).decode() if m else "", "groesse": len(daten), "sha8": hashlib.sha256(daten).hexdigest()[:8]}


def bibliothek():
    out = []
    for f in ordner().glob("*.bin"):
        try:
            daten = f.read_bytes()
            pruefen_bild(daten)
        except (OSError, H4QuellenFehler):
            continue
        d = beschreibe(daten, f.name)
        d.update(pfad=f, name=f.name, zeit=f.stat().st_mtime, datum=time.strftime("%Y-%m-%d %H:%M", time.localtime(f.stat().st_mtime)))
        out.append(d)
    out.sort(key=lambda d: d["zeit"], reverse=True)
    return out
