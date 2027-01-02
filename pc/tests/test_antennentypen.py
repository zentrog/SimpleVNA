"""Antennenarten und Delta-Loop-Rechner (ohne Geraet).
Aufruf: python pc/tests/test_antennentypen.py   (laeuft auf Windows, Linux, Raspberry Pi und Mac gleich)."""
import math
import os
import sys
from pathlib import Path

import numpy as np

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
os.environ.setdefault("SIMPLEVNA_LANG", "de")


def test_bestand_unveraendert():
    """Vorhandene Eintraege und Faktoren bleiben 1:1 (Regel: nichts wegoptimieren)."""
    from simplevna import advice
    a = advice.ANTENNAS
    assert a["Dipol (zwei gleich lange Drähte)"][0] == 142.5
    assert a["Inverted-V (Dipol mit hängenden Armen)"][0] == 136.0
    assert a["Senkrechtstrahler / Groundplane (λ/4)"][0] == 71.3
    assert a["5/8-λ-Vertikal (Mobilfunk, UKW)"][0] == 178.0
    assert a["Endgespeister Draht (EFHW, halbe Welle)"][0] == 142.5
    assert a["Schleife / Quad / Delta (ganze Welle)"][0] == 306.0
    assert list(a)[:13] == ["Unsicher / weiß ich nicht", "Dipol (zwei gleich lange Drähte)",
                            "Inverted-V (Dipol mit hängenden Armen)", "Senkrechtstrahler / Groundplane (λ/4)",
                            "5/8-λ-Vertikal (Mobilfunk, UKW)", "CB- oder Mobil-Stabantenne",
                            "Endgespeister Draht (EFHW, halbe Welle)", "Langdraht (mit Tuner oder Balun)",
                            "Schleife / Quad / Delta (ganze Welle)", "Yagi / Richtantenne",
                            "Magnetloop (Rahmenantenne)", "J-Pole / Fuchsantenne",
                            "Kurze Gummiantenne / Wendel (verkürzt)"]


def test_neue_arten_vorhanden():
    from simplevna import advice
    for name in ("Delta-Loop, waagerecht gespeist (Basis, Ecke oder Spitze)",
                 "Delta-Loop, senkrecht gespeist (¼ λ von der Spitze)",
                 "Cubical Quad (Richtantenne, gespeistes Element)", "Windom / OCFD (außermittig gespeister Dipol)",
                 "Faltdipol (Schleifendipol, etwa 280 Ω)", "Zepp (endgespeiste Halbwelle mit Speiseleitung)",
                 "Slim Jim", "Sleeve-Dipol / Bazooka", "Discone (Breitband, Kegel und Scheibe)",
                 "Log-Periodic (LPDA, Breitband-Richtantenne)", "Helix / Wendelantenne (Axialmodus)"):
        assert name in advice.ANTENNAS, name
        assert not advice.is_own(name)
    assert advice.FEST == len(advice.ANTENNAS)


def test_jede_antennenart_liefert_tipps():
    from simplevna import advice
    for name in advice.ANTENNAS:
        for f_res, f_goal in ((7.3e6, 7.1e6), (6.9e6, 7.1e6), (7.1e6, 7.1e6)):
            steps = advice.tuning(name, f_res, f_goal, None)
            assert steps and all(isinstance(s, str) and s for s in steps), name
            steps = advice.tuning(name, f_res, f_goal, 10.0)
            assert steps, name


def test_breitband_kein_kuerzen():
    from simplevna import advice
    for name in ("Discone (Breitband, Kegel und Scheibe)", "Log-Periodic (LPDA, Breitband-Richtantenne)",
                 "Helix / Wendelantenne (Axialmodus)"):
        text = " ".join(advice.tuning(name, 150e6, 144e6, None))
        assert "Zentimeter" not in text or "Kegel" in text or "Windung" in text
        assert "kürzen" not in text.replace("Kürzen", "kürzen") or "nicht" in text or "keine" in text


def test_delta_umfang_und_seiten():
    from simplevna import deltaloop as d
    assert abs(d.umfang(7.1) - 306.3 / 7.1) < 0.02            # 1005 ft x MHz = 306,3 m x MHz
    base, links, rechts, hoehe = d.seiten(7.1, "gleichseitig")
    assert abs(base - links) < 1e-9 and abs(links - rechts) < 1e-9
    assert abs(3 * base - d.umfang(7.1)) < 1e-9
    assert abs(hoehe - base * math.sqrt(3) / 2) < 1e-9
    base, links, rechts, hoehe = d.seiten(7.1, "rechtwinklig")     # Cebik: Basis = 2 x Hoehe
    assert abs(base - 2 * hoehe) < 1e-9
    assert abs(base + links + rechts - d.umfang(7.1)) < 1e-9
    assert abs(links ** 2 + rechts ** 2 - base ** 2) < 1e-9
    assert d.seiten(7.1, "eigene", 100.0) is None
    b, l, r, h = d.seiten(7.1, "eigene", 12.0)
    assert abs(b + l + r - d.umfang(7.1)) < 1e-9 and h > 0


def test_delta_cebik_vergleich():
    """Cebik, 40 m: gleichseitig 144 ft bei 7,15 MHz liegt 1 bis 5 Prozent ueber der Formel."""
    from simplevna import deltaloop as d
    cebik = 144 / 3.28084
    ratio = cebik / d.umfang(7.15)
    assert 1.01 < ratio < 1.05, ratio


def test_delta_anpassung():
    from simplevna import deltaloop as d
    lo, hi = d.impedanz_bereich("gleichseitig")
    assert (lo, hi) == (105.0, 135.0)
    assert abs(d.transformator(110.0) - math.sqrt(5500)) < 1e-9          # etwa 74 Ohm -> 75-Ohm-Kabel
    assert d.swr_nach_stueck(110.0) < 1.1
    assert d.swr_nach_stueck(135.0) < 1.4
    assert d.swr_ohne(100.0) == 2.0
    assert abs(d.viertelwelle(7.1, 0.66) - 299.792458 / 7.1 / 4 * 0.66) < 1e-9
    assert abs(d.speisepunkt_abstand(7.1) - 299.792458 / 7.1 / 4) < 1e-9
    assert d.impedanz_bereich("eigene") is None


def test_delta_assistent_urteil():
    """Simulierte Delta-Loop mit 110 Ohm: Hinweis 'ist normal' erscheint."""
    from simplevna import guides
    g = guides.GUIDE["delta"]
    f = np.linspace(6.0e6, 8.2e6, 401)
    z = 110 + 1j * 200 * (f / 7.1e6 - 7.1e6 / f)        # Reihenresonanz bei 7,1 MHz
    s11 = (z - 50) / (z + 50)
    v = {"target": 7.1, "where": "ant", "calibrated": True, "length": 43.0}
    res = g.evaluate(f, s11, None, v)
    text = " ".join(res.todo)
    assert "normal" in text and "Delta-Loop" in text, text


def test_oberflaeche_rechner():
    try:
        from PySide6 import QtWidgets
    except Exception:
        print("  (PySide6 fehlt, Oberflaechentest uebersprungen)")
        return
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from simplevna import guidepage

    class _App:
        def cancel(self):
            pass

    page = guidepage.GuidePage(_App())
    page.open(guidepage.DELTA[0])
    assert page.views.currentIndex() == 4
    text = page.d_out.text()
    assert "Umfang" in text and "75" in text
    for i in range(page.d_form.count()):
        for j in range(page.d_feed.count()):
            page.d_form.setCurrentIndex(i)
            page.d_feed.setCurrentIndex(j)
            page.d_f.setValue(14.2)
            page.d_pic.grab()          # zeichnet ohne Absturz
    page.d_form.setCurrentIndex(page.d_form.findData("eigene"))
    page.d_base.setValue(190.0)        # unmoeglich -> Warnung statt Absturz
    assert not page.d_warn.isHidden() or page.d_warn.text()
    page.d_pic.grab()
    page.d_base.setValue(8.0)
    assert "Basis" in page.d_out.text()
    # T2LT-Seite blendet Zeilen aus: unter Qt 5.15 (Windows 7/8) gibt es QFormLayout.setRowVisible nicht
    page.open(guidepage.T2LT[0])
    page.t_cable.setCurrentIndex(page.t_cable.count() - 1)     # eigenes Kabel: Zeilen erscheinen
    page.t_cable.setCurrentIndex(0)                            # Katalogkabel: Zeilen verschwinden
    assert page.t_out.text()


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
