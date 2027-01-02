"""Tests zur Selbstheilung der USB-Treiber des LiteVNA 64 (ohne Geraet, mit Scheindaten)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simplevna import usbtreiber as u  # noqa: E402

DFU = r"USB\VID_2E3C&PID_DF11\AT32"
BL = r"PORTS\VID_04B4&PID_0008\DEMO"


def test_dfu_ohne_treiber_braucht_treiber():
    assert u.bewerten([DFU + "|28|"]) == [("treiber", DFU)]


def test_dfu_mit_winusb_ist_in_ordnung():
    assert u.bewerten([DFU + "|0|WinUSB"]) == []


def test_dfu_mit_falschem_treiber_wird_umgebunden():
    assert u.bewerten([DFU + "|0|usbccgp"]) == [("treiber", DFU)]


def test_abgeschalteter_bootloaderanschluss_wird_eingeschaltet():
    assert u.bewerten([BL + "|22|"]) == [("aktivieren", BL)]


def test_gesunde_geraete_und_leere_zeilen_machen_nichts():
    assert u.bewerten([BL + "|0|usbser", "", "Unsinn"]) == []


def test_skript_enthaelt_nur_noetiges():
    s = u._skript([("aktivieren", BL)], None)
    assert "enable-device" in s and "treiber-binden" not in s
    s = u._skript([("treiber", DFU)], Path("C:/x"))
    assert "treiber-binden-lite.ps1" in s and "enable-device" not in s


def test_nicht_windows_tut_nichts():
    alt = sys.platform
    sys.platform = "linux"
    try:
        assert u.lite_pruefen() == [] and u.lite_reparieren() == []
    finally:
        sys.platform = alt


def test_treiberpaket_ist_im_quellbaum_vollstaendig():
    d = Path(__file__).resolve().parents[1] / "simplevna-build" / "treiber-win7"
    inf = (d / "simplevna-dfu-lite.inf").read_text("utf-8")
    assert "USB\\VID_2E3C&PID_DF11" in inf and "VID_0483" not in inf   # nur der Lite, nie der H4
    assert (d / "treiber-binden-lite.ps1").exists() and (d / "simplevna-dfu-lite.cdf").exists()


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
