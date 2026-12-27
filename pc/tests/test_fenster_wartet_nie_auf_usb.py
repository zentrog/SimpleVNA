"""Im Fenster-Faden darf nie auf den USB-Anschluss gewartet werden (haengender Treiber, belegte Leitung)."""
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simplevna import core  # noqa: E402


class HaengendeLeitung:
    """Stellt eine serielle Leitung nach, deren Sperre ein anderer Faden lange festhaelt."""
    def __init__(self):
        self.lock = threading.Lock()
        self.timeout = 1.0
        self.lock.acquire()   # dauerhaft belegt


class Vna:
    def __init__(self):
        self.serial = HaengendeLeitung()

    def sweep_method(self):   # macht das Geraet zu einem der Textfamilie
        pass


def test_firmware_art_im_fenster_faden():
    d = core.Device()
    d.vna = Vna()
    core.GUI_FADEN = threading.get_ident()
    try:
        t = time.time()
        art = d.firmware_art()
        dauer = time.time() - t
    finally:
        core.GUI_FADEN = 0
    assert art == "" and dauer < 0.5, (art, dauer)
    assert getattr(d, "_fwart", None) is None   # nicht als Ergebnis gemerkt: der Hintergrund liest es noch richtig


if __name__ == "__main__":
    test_firmware_art_im_fenster_faden()
    print("ok     test_firmware_art_im_fenster_faden")
    print("1 von 1 in Ordnung")
