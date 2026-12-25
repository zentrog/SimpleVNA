"""Classic-Fassung (Windows 7/8/8.1): erkennt sich selbst, und beide Fassungen bekommen dasselbe Windows-Setup angeboten
(ein gemeinsamer Installer, der je nach Windows-Version die passende Fassung einspielt).
Aufruf: python pc/tests/test_classic.py   (laeuft mit beiden Fassungen gleich)."""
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
        "SimpleVNA-Setup-9.99.exe", "SimpleVNA_LiteVNA64-V2.2-DE.bin", "SHA256SUMS.txt")]}


def _mit_marke(klassisch):
    alt = sys.modules.get("PySide6")
    sys.modules["PySide6"] = types.SimpleNamespace(__classic__=klassisch)
    try:
        return meta.klassisch(), update.parse(RELEASE)["setup"]
    finally:
        if alt is None:
            del sys.modules["PySide6"]
        else:
            sys.modules["PySide6"] = alt


def test_classic_erkennt_sich_an_der_marke():
    assert _mit_marke(True)[0] is True
    assert _mit_marke(False)[0] is False


def test_beide_fassungen_bekommen_das_gemeinsame_setup():
    if sys.platform.startswith("linux") or sys.platform == "darwin":
        return   # dort gibt es kein Windows-Setup, das Paket kommt aus anderen Dateien
    for k in (False, True):
        assert _mit_marke(k)[1] == ("9.99", "SimpleVNA-Setup-9.99.exe"), k


def test_ohne_marke_ist_es_die_normale_fassung():
    assert meta.klassisch() is bool(getattr(sys.modules.get("PySide6"), "__classic__", False))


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
