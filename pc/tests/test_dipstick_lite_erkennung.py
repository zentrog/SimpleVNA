"""DipStick-Firmware am LiteVNA 64 (Testbauten 2.x) wird als LiteVNA 64 erkannt, aber nie als "unsere" Firmware ausgegeben."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simplevna import geraete

KENNUNG = {"Bauart": 2, "Protokoll": 1, "Hardware": 2, "FW-Haupt": 2, "FW-Neben": 2}


def _e(text):
    return geraete.erkenne(0x04B4, 0x0008, text, "", KENNUNG, "")


def test_dipstick_test5_ist_litevna64_aber_nicht_unsere_firmware():
    e = _e("2DipStick for LiteVNA 64 V2.1-test5 Jan  2 2027 10:46:41 (hardware layer: AetherVNA)")  # wie vom Geraet gelesen, mit Protokollbyte
    assert [p.key for p in e.kandidaten] == ["litevna64"]
    assert "DipStick" in e.grund and "Unsere" not in e.grund


def test_unsere_firmware_bleibt_unsere():
    e = _e("2SimpleVNA for LiteVNA 64 (DO1ANB) V2.2-ESP Jan  2 2027 10:14:34")
    assert [p.key for p in e.kandidaten] == ["litevna64"]
    assert e.grund.startswith("Unsere Firmware")


def test_original_firmware_ohne_namen_ist_nur_wahrscheinlich():
    e = _e("FW Version: v1.4.10 (Dec 18 2026)")
    assert e.stufe != geraete.SICHER
    assert len(e.kandidaten) > 1


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
