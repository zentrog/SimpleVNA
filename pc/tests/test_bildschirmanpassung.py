"""Skalierungsfaktor nach Bildschirmgroesse: nach dem Skalieren hat die Oberflaeche immer genug Platz (Layout braucht etwa 1560 x 860)
und riesige Bildschirme (4K bei 100 %, 86 Zoll) bekommen eine groessere Darstellung."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ["APPDATA"] = os.environ["HOME"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from simplevna import app as A  # noqa: E402
from simplevna import widgets  # noqa: E402
from PySide6 import QtWidgets  # noqa: E402

GROESSEN = [(1024, 600), (1024, 768), (1280, 720), (1280, 800), (1366, 768), (1440, 900), (1600, 900), (1920, 1080),
            (1920, 1200), (2560, 1440), (2560, 1080), (3440, 1440), (3840, 2160), (3840, 1600), (5120, 2880), (7680, 4320), (1920, 1440)]


def test_faktor_gibt_genug_platz():
    for w, h in GROESSEN:
        f = A._faktor_berechnen(w, h)
        lw, lh = w / f, h / f
        assert lw >= 1540 and lh >= 840, f"{w}x{h}: Faktor {f} gibt nur {lw:.0f}x{lh:.0f}"
        assert 0.55 <= f <= 4.0


def test_faktor_aendert_normale_bildschirme_nicht():
    for w, h in [(1600, 900), (1920, 1080), (1920, 1200), (2560, 1440)]:
        assert A._faktor_berechnen(w, h) == 1.0, (w, h)


def test_riesige_bildschirme_werden_groesser():
    assert A._faktor_berechnen(3840, 2160) > 1.4
    assert A._faktor_berechnen(7680, 4320) > 2.5


def test_lange_texte_brechen_um():
    qt = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    assert widgets.label("x" * 100).wordWrap()
    assert not widgets.label("Kurz").wordWrap()
    assert widgets.klick_label(lambda: None, "y" * 100).wordWrap()
    assert qt


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            n += 1
            print("ok    ", name)
    print(f"{n} von {n} in Ordnung")
