"""Signieren und Spiegel erzeugen (nur fuer den Herausgeber, nicht im Programmpaket). GPL v3 oder neuer.

  python signieren.py schluessel           Schluesselpaar anlegen (einmalig) und den oeffentlichen Teil in signatur.py eintragen
  python signieren.py spiegel [tag]        Veroeffentlichung von GitHub holen, signieren und den Ordner "spiegel-ausgabe" bauen
  python signieren.py pruefen [ordner]     Spiegel-Ordner nach dem Hochladen/Erzeugen gegen den Programmschluessel pruefen
  python signieren.py veroeffentlichen [tag]   ALLES in einem: spiegeln, signieren, Signatur ans GitHub-Release, Upload, Kontrolle
  python signieren.py kontrolle            GitHub und Spiegel auf gleichem Stand? (Exit 1 bei Abweichung) - Teil jeder Release-Checkliste

Der geheime Schluessel liegt in eigene-daten/update-signaturschluessel.key (nicht im Repository, bitte sichern!).
Ablauf je Release: 1) Release auf GitHub fertig (inkl. SHA256SUMS.txt)  2) "spiegel" laufen lassen
3) SHA256SUMS.txt.sig als weitere Datei an das GitHub-Release haengen  4) Inhalt von spiegel-ausgabe/ nach
do1anb.de/simplevna/update/ hochladen (latest.json + .sig und den Ordner <tag>/).
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

HIER = Path(__file__).resolve().parent
ROOT = HIER.parents[1]
sys.path.insert(0, str(ROOT / "pc" / "src"))
from simplevna import meta, signatur, update  # noqa: E402

KEY = ROOT / "eigene-daten" / "update-signaturschluessel.key"
AUS = ROOT / "spiegel-ausgabe"


def lade(url, ziel=None, limit=None):
    req = urllib.request.Request(url, headers={"User-Agent": "SimpleVNA-Signieren"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read() if limit is None else r.read(limit)
    if ziel:
        Path(ziel).write_bytes(data)
    return data


def seed():
    if not KEY.exists():
        sys.exit("Kein Schluessel: erst 'python signieren.py schluessel' ausfuehren.")
    return bytes.fromhex(KEY.read_text().strip())


def schluessel():
    if KEY.exists():
        pub = signatur.public_key(seed()).hex()
        print("Schluessel ist schon da. Oeffentlicher Teil:", pub)
    else:
        KEY.parent.mkdir(exist_ok=True)
        KEY.write_text(os.urandom(32).hex())
        pub = signatur.public_key(seed()).hex()
        print("Neuer Schluessel angelegt:", KEY, "\nBITTE SICHERN (ohne ihn koennen keine Releases mehr signiert werden).")
    quelle = (HIER.parent / "src" / "simplevna" / "signatur.py")
    text = quelle.read_text(encoding="utf-8")
    neu = re.sub(r'PUBLIC_KEY_HEX = "[0-9a-f]*"', f'PUBLIC_KEY_HEX = "{pub}"', text, count=1)
    if neu != text:
        quelle.write_text(neu, encoding="utf-8")
        print("In signatur.py eingetragen.")


def spiegel(tag=None):
    api = f"https://api.github.com/repos/{meta.REPO}/releases/" + (f"tags/{tag}" if tag else "latest")
    rel = json.loads(lade(api))
    tag = rel["tag_name"]
    ordner = AUS / tag
    ordner.mkdir(parents=True, exist_ok=True)
    assets = []
    for a in rel["assets"]:
        name, url = a["name"], a["browser_download_url"]
        if not url.startswith(update.PREFIX) or name.endswith(".sig") or "Bibliotheksquellen" in name:  # Quellen-Zip wird nie per Update geladen
            continue
        print("lade", name)
        lade(url, ordner / name)
        assets.append({"name": name, "browser_download_url": update.MIRROR_BASE + tag + "/" + name})
    sums = ordner / "SHA256SUMS.txt"
    if not sums.exists():
        sys.exit("SHA256SUMS.txt fehlt im Release.")
    sig = signatur.sign(seed(), sums.read_bytes())
    (ordner / "SHA256SUMS.txt.sig").write_bytes(sig)
    assets.append({"name": "SHA256SUMS.txt.sig", "browser_download_url": update.MIRROR_BASE + tag + "/SHA256SUMS.txt.sig"})
    latest = json.dumps({"tag_name": tag, "body": rel.get("body") or "", "assets": assets}, ensure_ascii=False, indent=1).encode("utf-8")
    (AUS / "latest.json").write_bytes(latest)
    (AUS / "latest.json.sig").write_bytes(signatur.sign(seed(), latest))
    print(f"Fertig: {AUS}\nSHA256SUMS.txt.sig ({ordner / 'SHA256SUMS.txt.sig'}) auch an das GitHub-Release {tag} haengen.")


def pruefen(ordner=None):
    ordner = Path(ordner) if ordner else AUS
    latest = (ordner / "latest.json").read_bytes()
    ok = signatur.verify_program(latest, (ordner / "latest.json.sig").read_bytes())
    print("latest.json:", "Signatur OK" if ok else "SIGNATUR FALSCH")
    rel = json.loads(latest)
    tag = rel["tag_name"]
    s = ordner / tag / "SHA256SUMS.txt"
    ok2 = signatur.verify_program(s.read_bytes(), (ordner / tag / "SHA256SUMS.txt.sig").read_bytes())
    print("SHA256SUMS.txt:", "Signatur OK" if ok2 else "SIGNATUR FALSCH")
    import hashlib
    gut = True
    for line in s.read_text().splitlines():
        p = line.split()
        if len(p) == 2 and (ordner / tag / p[1].lstrip("*")).exists():
            h = hashlib.sha256((ordner / tag / p[1].lstrip("*")).read_bytes()).hexdigest()
            if h != p[0].lower():
                gut = False
                print("Pruefsumme falsch:", p[1])
    print("Dateien:", "Pruefsummen OK" if gut else "FEHLER")
    sys.exit(0 if ok and ok2 and gut else 1)


def github_tag():
    api = f"https://api.github.com/repos/{meta.REPO}/releases/latest"
    rel = json.loads(lade(api))
    return rel["tag_name"], {a["name"] for a in rel["assets"]}


def spiegel_tag_live():
    """Tag, den der Spiegel im Netz gerade anbietet (nach Pruefung der Signatur), oder None."""
    try:
        raw = lade(update.MIRROR_JSON, limit=500_000)
        sig = lade(update.MIRROR_JSON + ".sig", limit=200)
    except OSError:
        return None
    return json.loads(raw)["tag_name"] if signatur.verify_program(raw, sig) else None


def kontrolle():
    """Sind GitHub-Release und Spiegel auf demselben Stand (und signiert)? Exit-Code 1 bei Abweichung."""
    tag, assets = github_tag()
    live = spiegel_tag_live()
    sig = "SHA256SUMS.txt.sig" in assets
    print(f"GitHub neuestes Release: {tag} | Signatur am Release: {'ja' if sig else 'NEIN'} | Spiegel live: {live or 'NICHT ERREICHBAR/UNGUELTIG'}")
    ok = sig and live == tag
    print("ALLES GLEICH" if ok else "ABWEICHUNG: bitte 'python signieren.py veroeffentlichen' ausfuehren")
    sys.exit(0 if ok else 1)


def veroeffentlichen(tag=None):
    """Ein Befehl fuer jedes Release: Spiegel bauen+signieren, Signatur ans GitHub-Release, Spiegel hochladen, live pruefen."""
    import shutil
    import subprocess
    tag = tag or github_tag()[0]
    shutil.rmtree(AUS, ignore_errors=True)
    spiegel(tag)
    try:
        pruefen()
    except SystemExit as e:
        if e.code:
            sys.exit("Lokale Pruefung fehlgeschlagen, nichts hochgeladen.")
    sig = AUS / tag / "SHA256SUMS.txt.sig"
    subprocess.run(["gh", "release", "upload", tag, str(sig), "--clobber", "--repo", meta.REPO], check=True)
    sys.path.insert(0, str(HIER))
    import ftp_hochladen
    ftp = ftp_hochladen.verbinden()
    ftp_hochladen.hoch(ftp, AUS / tag, "update/" + tag)           # erst die Dateien ...
    ftp_hochladen.hoch(ftp, AUS / "latest.json", "update")        # ... dann zuletzt die Verweise
    ftp_hochladen.hoch(ftp, AUS / "latest.json.sig", "update")
    kontrolle()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "veroeffentlichen":
        veroeffentlichen(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "kontrolle":
        kontrolle()
    elif cmd == "schluessel":
        schluessel()
    elif cmd == "spiegel":
        spiegel(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "pruefen":
        pruefen(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        print(__doc__)
