"""DipStick-Lite (2.1 test 5): SimpleVNA stellt "pccal off" ein (Rohwerte) und beim Schliessen "pccal on" zurueck."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simplevna import core


def _geraet(fw_text, antwort):
    d = core.Device()
    gesendet = []
    d.firmware_text = lambda: fw_text
    def sprich(befehl, *a, **k):
        gesendet.append(befehl)
        if isinstance(antwort, Exception):
            raise antwort
        return antwort
    d._sprich = sprich
    return d, gesendet


def test_dipstick_test5_bekommt_pccal_off():
    d, gesendet = _geraet("2DipStick for LiteVNA 64 V2.1-test5 Jan  2 2027 10:46:41 (hardware layer: AetherVNA)", "pccal: off (raw) ch>")
    d._dipstick_roh_einstellen()
    assert gesendet == ["pccal off"] and d._dipstick_pccal is True


def test_aelteres_dipstick_ohne_befehl_bleibt_unberuehrt():
    d, gesendet = _geraet("2DipStick for LiteVNA 64 V2.1-test4 Jan  1 2027 12:47:03", "unknown command: pccal ch>")
    d._dipstick_roh_einstellen()
    assert d._dipstick_pccal is False  # keine Rueckstellung beim Schliessen noetig


def test_unsere_firmware_bekommt_nichts():
    d, gesendet = _geraet("2SimpleVNA for LiteVNA 64 (DO1ANB) V2.2-ESP Jan  2 2027 10:32:11", "")
    d._dipstick_roh_einstellen()
    assert gesendet == [] and d._dipstick_pccal is False


def test_fehler_beim_senden_bricht_nicht_ab():
    d, gesendet = _geraet("2DipStick for LiteVNA 64 V2.1-test5 x", IOError("weg"))
    d._dipstick_roh_einstellen()
    assert d._dipstick_pccal is False


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
