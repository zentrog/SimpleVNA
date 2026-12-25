"""Classic-Fassung (Windows 7/8/8.1) und normale Fassung bekommen jeweils nur ihr eigenes Windows-Paket angeboten.
Aufruf: python pc/tests/test_classic.py   (laeuft mit beiden Fassungen gleich, nur der Qt-Teil prueft die eigene)."""
import os
import sys
import types
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
os.environ["SIMPLEVNA_LANG"] = "de"

from easyvna import meta, update  # noqa: E402

PREFIX = update.PREFIX + "v9.99/"
RELEASE = {"body": "", "assets": [
    {"name": n, "browser_download_url": PREFIX + n} for n in (
        "SimpleVNA-Setup-9.99.exe", "SimpleVNA-Classic-Setup-9.99.exe",
        "SimpleVNA_LiteVNA64-V2.2-DE.bin", "SHA256SUMS.txt")]}


def _setup(klassisch):
    alt = sys.modules.get("PySide6")
    sys.modules["PySide6"] = types.SimpleNamespace(__classic__=klassisch)
    try:
        return update.parse(RELEASE)["setup"]
    finally:
        if alt is None:
            del sys.modules["PySide6"]
        else:
            sys.modules["PySide6"] = alt


def test_normale_fassung_bekommt_das_normale_setup():
    if sys.platform.startswith("linux") or sys.platform == "darwin":
        return   # dort gibt es kein Windows-Setup, das Paket kommt aus anderen Dateien
    assert _setup(False) == ("9.99", "SimpleVNA-Setup-9.99.exe"), _setup(False)


def test_classic_bekommt_das_classic_setup():
    if sys.platform.startswith("linux") or sys.platform == "darwin":
        return
    assert _setup(True) == ("9.99", "SimpleVNA-Classic-Setup-9.99.exe"), _setup(True)


def test_ohne_classic_marke_ist_es_die_normale_fassung():
    assert meta.klassisch() is bool(getattr(sys.modules.get("PySide6"), "__classic__", False))


def test_classic_setup_wird_vom_normalen_muster_nicht_erkannt():
    assert not update.SETUP.fullmatch("SimpleVNA-Classic-Setup-1.19.exe")
    assert update.SETUP_CLASSIC.fullmatch("SimpleVNA-Classic-Setup-1.19.exe")
    assert not update.SETUP_CLASSIC.fullmatch("SimpleVNA-Setup-1.19.exe")


if __name__ == "__main__":
    fehler = 0
    laeufe = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for name, fn in laeufe:
        try:
            fn()
            print("ok    ", name)
        except Exception as e:
            fehler += 1
            print("FEHLER", name, type(e).__name__, e)
    print(len(laeufe) - fehler, "von", len(laeufe), "in Ordnung")
    sys.exit(1 if fehler else 0)
