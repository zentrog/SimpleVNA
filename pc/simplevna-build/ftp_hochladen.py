"""Dateien per FTP (bevorzugt verschluesselt, FTPS) auf den Webspace laden. Nur fuer den Herausgeber. GPL v3 oder neuer.

  python ftp_hochladen.py pruefen                      Verbindung testen und den Zielordner auflisten
  python ftp_hochladen.py hoch <lokaler-ordner-oder-datei> [Zielunterordner]
                                                       z.B.  hoch spiegel-ausgabe update   ->  <basis>/update/...

Zugangsdaten: eigene-daten/ftp.json (nicht im Repository):
  {"host": "...", "benutzer": "...", "basis": "/simplevna", "tls": true, "port": 21}
Das Passwort steht NICHT in der Datei, sondern in der Umgebungsvariable SIMPLEVNA_FTP_PASSWORT
(oder wird beim Start abgefragt).
"""
import ftplib
import getpass
import json
import os
import ssl
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONF = ROOT / "eigene-daten" / "ftp.json"


def verbinden():
    if not CONF.exists():
        sys.exit(f"{CONF} fehlt. Vorlage: " + json.dumps({"host": "", "benutzer": "", "basis": "/simplevna", "tls": True, "port": 21}))
    c = json.loads(CONF.read_text(encoding="utf-8"))
    pw = None
    if c.get("filezilla_seite"):   # Zugang aus dem lokalen FileZilla (Site Manager); das Passwort bleibt nur im Speicher
        import base64
        import xml.etree.ElementTree as ET
        xml = Path(os.environ.get("APPDATA", "")) / "FileZilla" / "sitemanager.xml"
        for s in ET.parse(xml).getroot().iter("Server") if xml.exists() else []:
            if s.findtext("Name") == c["filezilla_seite"]:
                c["host"], c["benutzer"] = s.findtext("Host"), s.findtext("User")
                c["port"] = int(s.findtext("Port") or 21)
                p = s.find("Pass")
                if p is not None and p.text:
                    pw = base64.b64decode(p.text).decode("utf-8")
    geheim = ROOT / "eigene-daten" / "ftp-geheim.json"   # lokale Geheimdatei, nicht im Repository (eigene-daten/ ist ignoriert)
    if geheim.exists():
        g = json.loads(geheim.read_text(encoding="utf-8"))
        c["host"] = c.get("host") or g.get("host")
        c["benutzer"] = c.get("benutzer") or g.get("benutzer")
        c["port"] = c.get("port") or g.get("port", 21)
        pw = pw or g.get("passwort")
    pw = pw or os.environ.get("SIMPLEVNA_FTP_PASSWORT") or getpass.getpass(f"Passwort fuer {c['benutzer']}@{c['host']}: ")
    if c.get("tls", True):
        ftp = ftplib.FTP_TLS(context=ssl.create_default_context())
        ftp.connect(c["host"], c.get("port", 21), timeout=30)
        ftp.login(c["benutzer"], pw)
        ftp.prot_p()
    else:
        sys.exit("Unverschluesseltes FTP ist abgeschaltet. In ftp.json \"tls\": true lassen.")
    ftp.cwd(c.get("basis", "/"))
    return ftp


def mkdirs(ftp, teile):
    for t in teile:
        try:
            ftp.cwd(t)
        except ftplib.error_perm:
            ftp.mkd(t)
            ftp.cwd(t)


def hoch(ftp, quelle, ziel):
    quelle = Path(quelle)
    start = ftp.pwd()
    mkdirs(ftp, [p for p in ziel.split("/") if p])
    basis = ftp.pwd()
    dateien = [quelle] if quelle.is_file() else sorted(p for p in quelle.rglob("*") if p.is_file())
    for p in dateien:
        rel = [] if quelle.is_file() else list(p.relative_to(quelle).parent.parts)
        ftp.cwd(basis)
        mkdirs(ftp, rel)
        with open(p, "rb") as f:
            ftp.storbinary("STOR " + p.name, f)
        print("hochgeladen:", "/".join(rel + [p.name]))
    ftp.cwd(start)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "pruefen":
        f = verbinden()
        print("Verbunden. Ordner:", f.pwd())
        f.retrlines("LIST")
    elif cmd == "hoch" and len(sys.argv) >= 3:
        hoch(verbinden(), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    else:
        print(__doc__)
