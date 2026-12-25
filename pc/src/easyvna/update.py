"""Neue Fassungen auf GitHub suchen und gepruefte Downloads holen. GPL v3 oder neuer.

Es wird nur die Liste der Veroeffentlichungen abgefragt. Nichts wird ohne Klick geladen.
"""
from .i18n import _t
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

from . import core, meta, netz, signatur

API = f"https://api.github.com/repos/{meta.REPO}/releases/latest"
PREFIX = f"https://github.com/{meta.REPO}/releases/download/"
# Zweite Quelle auf dem eigenen Webspace (anderer Server, anderes Zertifikat). Ihre Update-Information ist signiert.
MIRROR_BASE = "https://do1anb.de/simplevna/update/"
MIRROR_JSON = MIRROR_BASE + "latest.json"
HAND_LINK = "https://github.com/" + meta.REPO + "/releases/latest  oder  https://do1anb.de/simplevna/"
SETUP = re.compile(r"(?:SimpleVNA|Easy-VNA)-Setup-(\d+(?:\.\d+)+)\.exe")  # alter Name fuer Fassungen bis 1.10
SETUP_CLASSIC = re.compile(r"SimpleVNA-Classic-Setup-(\d+(?:\.\d+)+)\.exe")  # Windows 7/8/8.1 (Qt 5), nur fuer die Classic-Fassung
MAC = re.compile(r"SimpleVNA-(\d+(?:\.\d+)+)-macOS-arm64\.zip")
DEB = re.compile(r"SimpleVNA-(\d+(?:\.\d+)+)-Linux-(amd64|arm64)\.deb")  # Debian/Ubuntu/Mint/Raspberry Pi OS
DEB_ORDNER = Path("/opt/simplevna")
LINUX = re.compile(r"SimpleVNA-(\d+(?:\.\d+)+)-Linux-(x86_64|aarch64)\.tar\.gz")
FIRMWARE = re.compile(r"(?:SimpleVNA|EasyVNA)_LiteVNA64-V(\d+(?:\.\d+)+)-DE\.bin")


def number(text):
    return tuple(int(x) for x in text.split(".")) if text else ()


def newer(a, b):
    """Ist Fassung a neuer als b? Ohne Angabe nie."""
    return bool(a and b) and number(a) > number(b)


def _open(url):
    req = urllib.request.Request(url, headers={"User-Agent": _t('SimpleVNA/{0}').format(meta.VERSION),
                                               "Accept": "application/vnd.github+json"})
    return netz.urlopen(req, timeout=15)


def parse(release, spiegel=False):
    """Antwort von GitHub (oder vom signierten Spiegel) -> dict(assets, setup, firmware, notes, spiegel)."""
    prefix = MIRROR_BASE if spiegel else PREFIX
    assets = {a["name"]: a["browser_download_url"] for a in release.get("assets", [])
              if a.get("browser_download_url", "").startswith(prefix)}
    out = {"assets": assets, "setup": None, "firmware": None, "firmwares": [], "spiegel": spiegel,
           "notes": str(release.get("body") or "")[:2000]}
    for name in assets:
        mf = FIRMWARE.fullmatch(name)
        if mf:
            out["firmwares"].append((mf.group(1), name))   # alle Fassungen, nicht nur die neueste
    out["firmwares"].sort(key=lambda e: number(e[0]), reverse=True)
    for name in assets:
        for key, pattern in (("setup", SETUP_CLASSIC if meta.klassisch() else SETUP), ("firmware", FIRMWARE)):
            m = pattern.fullmatch(name)
            # bei gleicher Version den neuen Namen (SimpleVNA...) dem alten (Easy-VNA...) vorziehen
            if m and (out[key] is None or newer(m.group(1), out[key][0])
                      or (m.group(1) == out[key][0] and name.startswith("SimpleVNA"))):
                out[key] = (m.group(1), name)
    if sys.platform.startswith("linux"):  # unter Linux ist das Paket fuer diesen Rechner das "Programm"
        out["setup"] = None
        mine = machine()
        if from_deb():  # per .deb installiert: das passende .deb ist das Programm
            deb_arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(mine)
            for name in assets:
                m = DEB.fullmatch(name)
                if m and m.group(2) == deb_arch and (out["setup"] is None or newer(m.group(1), out["setup"][0])):
                    out["setup"] = (m.group(1), name)
            return out
        for name in assets:
            m = LINUX.fullmatch(name)
            if m and m.group(2) == mine and (out["setup"] is None or newer(m.group(1), out["setup"][0])):
                out["setup"] = (m.group(1), name)
    elif sys.platform == "darwin":  # Mac: das passende Paket fuer Apple Silicon
        out["setup"] = None
        if machine() == "aarch64":
            for name in assets:
                m = MAC.fullmatch(name)
                if m and (out["setup"] is None or newer(m.group(1), out["setup"][0])):
                    out["setup"] = (m.group(1), name)
    return out


def machine():
    """Bauart dieses Rechners, wie sie im Paketnamen steht (x86_64 oder aarch64)."""
    m = platform.machine().lower()
    return {"amd64": "x86_64", "x86_64": "x86_64", "arm64": "aarch64", "aarch64": "aarch64"}.get(m, m)


def program_folder():
    """Ordner des laufenden, gepackten Programms (nur unter Linux im Paket sinnvoll); sonst None."""
    if not getattr(sys, "frozen", False):
        return None
    folder = Path(sys.executable).resolve().parent
    return folder if (folder / "SimpleVNA").exists() and (folder / "_internal").is_dir() else None


def from_deb():
    """Laeuft das Programm aus einer .deb-Installation (/opt/simplevna)?"""
    return bool(sys.platform.startswith("linux") and program_folder() == DEB_ORDNER)


def can_update_deb():
    return bool(from_deb() and shutil.which("pkexec") and shutil.which("apt-get"))


def install_deb(package):
    """Neues .deb (Pruefsumme schon verglichen) mit grafischer Passwortabfrage (pkexec) installieren.
    Gibt den Pfad des Programms zurueck. Bei Abbruch oder Fehler bleibt die alte Fassung."""
    if not can_update_deb():
        raise IOError(_t("Das Programm kann sich hier nicht selbst aktualisieren."))
    package = Path(package).resolve()
    try:
        r = subprocess.run(["pkexec", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y",
                            "--allow-downgrades", str(package)], capture_output=True, text=True, timeout=900)
    except (OSError, subprocess.SubprocessError) as exc:
        raise IOError(_t('Die Installation konnte nicht gestartet werden: {0}').format(exc))
    if r.returncode in (126, 127):
        raise IOError(_t("Die Passwortabfrage wurde abgebrochen. Die alte Fassung bleibt."))
    if r.returncode != 0:
        raise IOError(_t("Die Installation ist fehlgeschlagen. Die alte Fassung bleibt."))
    return DEB_ORDNER / "SimpleVNA"


def mac_bundle():
    """Die laufende SimpleVNA.app (nur im Paket), sonst None."""
    if sys.platform != "darwin" or not getattr(sys, "frozen", False):
        return None
    exe = Path(sys.executable).resolve()
    for p in exe.parents:
        if p.suffix == ".app":
            return p
    return None


def can_update_mac():
    b = mac_bundle()
    return bool(b and os.access(b, os.W_OK) and os.access(b.parent, os.W_OK))


def install_mac(archive):
    """Mac: SimpleVNA.app aus dem Zip (mit ditto entpackt, damit das Bundle heil bleibt) austauschen und neu starten.
    Noch nicht auf einem echten Mac getestet (Beta)."""
    bundle = mac_bundle()
    if bundle is None or not can_update_mac():
        raise IOError(_t("Das Programm kann sich hier nicht selbst aktualisieren."))
    parent = bundle.parent
    tmp = parent / (bundle.name + ".entpackt")
    old = parent / (bundle.name + ".alt")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(old, ignore_errors=True)
    tmp.mkdir()
    try:
        subprocess.run(["ditto", "-x", "-k", str(archive), str(tmp)], check=True, timeout=300)
        apps = [p for p in tmp.iterdir() if p.suffix == ".app"]
        if len(apps) != 1 or not (apps[0] / "Contents" / "MacOS").is_dir():
            raise IOError(_t("Das Paket sieht nicht wie SimpleVNA aus. Die alte Fassung bleibt."))
        bundle.rename(old)
        try:
            apps[0].rename(bundle)
        except OSError:
            old.rename(bundle)
            raise
    except (OSError, subprocess.SubprocessError) as exc:
        raise IOError(_t('Die neue Fassung konnte nicht eingesetzt werden: {0}').format(exc))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # Die alte Fassung (.alt) bleibt liegen, bis die neue einmal gestartet ist (alte_fassung_aufraeumen).
    subprocess.Popen(["open", "-n", str(bundle)])
    return bundle


def can_update_linux():
    """Kann sich das Programm selbst ersetzen? Nur im Paketordner, in den der Nutzer schreiben darf."""
    folder = program_folder()
    return bool(sys.platform.startswith("linux") and folder and os.access(folder, os.W_OK)
                and os.access(folder.parent, os.W_OK))


def install_linux(archive):
    """Paket (tar.gz, schon per Pruefsumme geprueft) neben den Programmordner entpacken und austauschen.
    Gibt den Pfad des neuen Programms zurueck. Bei einem Fehler bleibt die alte Fassung unveraendert."""
    folder = program_folder()
    if folder is None or not can_update_linux():
        raise IOError(_t("Das Programm kann sich hier nicht selbst aktualisieren."))
    parent = folder.parent
    new = parent / (folder.name + ".neu")
    old = parent / (folder.name + ".alt")
    for p in (new, old):
        shutil.rmtree(p, ignore_errors=True)
    tmp = parent / (folder.name + ".entpackt")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    try:
        with tarfile.open(archive, "r:gz") as tar:
            tar.extractall(tmp, filter="data")  # verweigert Pfade ausserhalb und gefaehrliche Eintraege
        tops = [p for p in tmp.iterdir() if p.is_dir()]
        if len(tops) != 1 or not (tops[0] / "SimpleVNA").is_file() or not (tops[0] / "_internal").is_dir():
            raise IOError(_t("Das Paket sieht nicht wie SimpleVNA aus. Die alte Fassung bleibt."))
        tops[0].rename(new)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    try:
        folder.rename(old)
        try:
            new.rename(folder)
        except OSError:
            old.rename(folder)  # zurueck zur alten Fassung
            raise
    except OSError as exc:
        shutil.rmtree(new, ignore_errors=True)
        raise IOError(_t('Die neue Fassung konnte nicht eingesetzt werden: {0}').format(exc))
    # Die alte Fassung (.alt) bleibt liegen, bis die neue einmal gestartet ist (alte_fassung_aufraeumen).
    return folder / "SimpleVNA"


def alte_fassung_aufraeumen():
    """Beim Start der neuen Fassung: den Ordner der vorherigen Fassung (.alt) entfernen.
    Erst jetzt, weil die neue Fassung bis hierher gestartet ist; vorher bleibt der Rueckweg offen.
    Linux/Raspberry Pi (Paketordner) und Mac (SimpleVNA.app); unter Windows ersetzt das Setup."""
    ziel = mac_bundle() if sys.platform == "darwin" else program_folder()
    if ziel is None:
        return False
    alt = ziel.parent / (ziel.name + ".alt")
    if not alt.is_dir():
        return False
    shutil.rmtree(alt, ignore_errors=True)
    return not alt.exists()


def _lade(url, limit):
    with _open(url) as r:
        return r.read(limit)


def spiegel_release():
    """Zweite Quelle: signierte Update-Information vom eigenen Server. Ohne gueltige Signatur wird nichts angenommen."""
    raw = _lade(MIRROR_JSON, 500_000)
    sig = _lade(MIRROR_JSON + ".sig", 200)
    if not signatur.verify_program(raw, sig):
        raise IOError(_t("Die Signatur der Update-Information stimmt nicht."))
    return parse(json.loads(raw.decode("utf-8")), spiegel=True)


def check():
    """Neueste Veroeffentlichung; None, wenn es noch keine gibt. Zuerst GitHub, bei Netz- oder Zertifikatsproblemen
    der signierte Spiegel. Scheitern beide, kommt der Fehler von GitHub (der verstaendlichere) weiter."""
    try:
        with _open(API) as r:
            return parse(json.load(r))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        first = exc
    except (OSError, ValueError) as exc:   # URLError, Zertifikat, Zeitueberschreitung, kaputte Antwort
        first = exc
    try:
        return spiegel_release()
    except (OSError, ValueError, KeyError):
        raise first


def _pruefe_signatur(release, assets, sums_bytes):
    """Signatur der Pruefsummenliste. Beim Spiegel Pflicht; bei GitHub nur, wenn die Veroeffentlichung eine hat."""
    if "SHA256SUMS.txt.sig" in assets:
        sig = _lade(assets["SHA256SUMS.txt.sig"], 200)
        if not signatur.verify_program(sums_bytes, sig):
            raise IOError(_t("Die Signatur der Prüfsummen stimmt nicht. Der Download wird nicht benutzt."))
    elif release.get("spiegel"):
        raise IOError(_t("Die Veröffentlichung ist unvollständig (Datei oder Prüfsumme fehlt)."))


def download(release, name, progress=lambda p: None):
    """Datei laden (GitHub, bei Problemen vom Spiegel) und mit der signierten Pruefsummenliste vergleichen."""
    try:
        return _download(release, name, progress)
    except (OSError, ValueError) as first:
        if release.get("spiegel"):
            raise
        try:
            alt = spiegel_release()
            if name not in alt["assets"]:
                raise first
            return _download(alt, name, progress)
        except (OSError, ValueError, KeyError):
            raise first


def _download(release, name, progress):
    assets = release["assets"]
    if name not in assets or "SHA256SUMS.txt" not in assets:
        raise IOError(_t("Die Veröffentlichung ist unvollständig (Datei oder Prüfsumme fehlt)."))
    raw = _lade(assets["SHA256SUMS.txt"], 100_000)
    _pruefe_signatur(release, assets, raw)
    sums = raw.decode("utf-8")
    want = next((p[0].lower() for p in (line.split() for line in sums.splitlines())
                 if len(p) == 2 and p[1].lstrip("*") == name), None)
    folder = core.data_dir() / "updates"
    folder.mkdir(exist_ok=True)
    target = folder / name
    digest, done = hashlib.sha256(), 0
    with _open(assets[name]) as r, open(target, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        while block := r.read(65536):
            f.write(block)
            digest.update(block)
            done += len(block)
            if total:
                progress(done / total)
    if want is None or digest.hexdigest() != want:
        target.unlink(missing_ok=True)
        raise IOError(_t("Die Prüfsumme des Downloads stimmt nicht. Die Datei wurde verworfen."))
    (folder / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
    return target


def auto_enabled():
    try:
        return json.loads((core.data_dir() / "update.json").read_text(encoding="utf-8"))["auto"]
    except (OSError, ValueError, KeyError, TypeError):
        return True


def hint_seen():
    return (core.data_dir() / "datenschutz_hinweis.json").exists()


def set_hint_seen():
    try:
        (core.data_dir() / "datenschutz_hinweis.json").write_text("{}", encoding="utf-8")
    except OSError:
        pass


def set_auto(on):
    (core.data_dir() / "update.json").write_text(json.dumps({"auto": bool(on)}), encoding="utf-8")
