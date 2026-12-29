"""Pruefungen der Mess- und Auswerteregeln ohne Geraet (laeuft auf Windows, Linux, Pi und Mac gleich).

Aufruf:  python pc/tests/test_messung.py      (oder mit pytest)
Die Faelle stammen aus zwei Pruefberichten vom 20.12.2026. Jeder Test prueft genau eine Regel mit
kuenstlichen Messwerten; er sagt nichts ueber die Genauigkeit eines echten Geraets.
"""
import os
os.environ.setdefault("SIMPLEVNA_LANG", "de")   # die Pruefungen vergleichen deutsche Texte; mit SIMPLEVNA_LANG=en gibt es eigene Englisch-Pruefungen
import struct
import sys
import threading
import types
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from simplevna import core as c, advice, bauteile as bt, baurechner as br, quantities as q, guides as g  # noqa: E402
from simplevna import analysis as an, h4sicherung as h4  # noqa: E402

NS = types.SimpleNamespace


def textgeraet(plaetze=((1, 1e6, 30e6),)):
    d = c.Device()
    d.vna = NS(sweep_method="scan", valid_datapoints=(501, 101, 1001))
    d.kal_plaetze = d._aktive_plaetze = lambda: list(plaetze)
    d.firmware_art = lambda: None
    return d


def raises(fn, typ=Exception):
    try:
        fn()
    except typ:
        return True
    return False


# --- Messbereich ---------------------------------------------------------------------------------
def test_fremdes_band_wird_nicht_gemessen():
    assert raises(lambda: textgeraet().bereich_anpassen(144e6, 146e6), OSError)


def test_teilbereich_wird_gekuerzt():
    d = textgeraet()
    assert d.bereich_anpassen(20e6, 40e6) == (20e6, 30e6) and d.bereich_hinweis


def test_recall_fehler_wird_nicht_aktiv():
    d = textgeraet(((2, 1e6, 30e6),))
    d._sprich = lambda *a: "Err"
    assert raises(lambda: d._platz_waehlen(2e6, 3e6), OSError) and getattr(d, "_aktiv", None) is None


class _Port:
    lock = threading.Lock()
    timeout = 1

    def write(self, b):
        if len(b) > 20:
            self.step = struct.unpack_from("<Q", b, 20)[0]

    def reset_input_buffer(self):
        self.buf = b"".join(struct.pack("<iiiiiih6x", 100, 0, 10, 0, 0, 0, i) for i in range(201))

    @property
    def in_waiting(self):
        return len(self.buf)

    def read(self, n):
        out, self.buf = self.buf[:n], self.buf[n:]
        return out


def test_achse_gleich_geraeteschritt():
    p = _Port()
    d = c.Device()
    d.vna = NS(serial=p)
    for span in (19999, 999999):
        f = c.sweep(d, 1e6, 1e6 + span, 201)[0]
        assert f[-1] - (f[0] + 200 * p.step) == 0 and f[-1] <= 1e6 + span


def test_zu_schmaler_bereich():
    d = c.Device()
    d.vna = NS(serial=_Port())
    assert raises(lambda: c.sweep(d, 1e6, 1e6 + 199, 201), OSError)


def test_log_achse_steigt():
    d = textgeraet()
    d._sprich = lambda *a: ""
    d.chunk_size = lambda n: n
    d.segment = lambda x, y, n, *a: (np.zeros(n), np.zeros(n))
    f = c.sweep_advanced(d, 1e6, 300e6, 401, log=True)[0]
    assert np.all(np.diff(f) > 0) and f[-1] <= 30e6


def test_wenige_punkte_bei_textgeraet():
    d = textgeraet(())
    d.kal_plaetze = lambda: []
    d.segment = lambda x, y, n, *a: (np.linspace(0, 1, n) + 0j, np.zeros(n, complex))
    f, s11, _ = c.sweep(d, 1e6, 2e6, 5)
    assert len(f) == 5 and abs(s11[-1] - 1) < 1e-9


# --- Antenne ----------------------------------------------------------------------------------------
F_KW = np.linspace(1e6, 30e6, 201)
G_KW = np.linspace(.05, .4, 201).astype(complex)


def test_antenne_band_nicht_gemessen():
    assert c.antenna_report(F_KW, G_KW, (144e6, 146e6))[0] == "Band nicht gemessen"


def test_rat_ohne_band():
    steps = advice.antenna_advice(F_KW, G_KW, (144e6, 146e6), "Dipol", 50)[1]
    assert "Achtung" in steps[0]


def test_teilband_kein_ganzes_band():
    steps = advice.antenna_advice(np.linspace(144e6, 144.2e6, 201), G_KW * .7, (144e6, 146e6), "Dipol", 50)[1]
    assert "ganzen Band" not in steps[0]


def test_lora_ausserhalb():
    v = {p.key: p.value for p in g.GUIDE["lora"].params}
    f = np.linspace(1e6, 30e6, 401)
    res = g.GUIDE["lora"].evaluate(f, 0 * f + .1 + 0j, 0 * f + 0j, v)
    assert "nicht" in res.head and res.level >= 1


def test_sperre_ohne_durchgang():
    f = np.linspace(1e6, 60e6, 401)
    assert g._choke_eval(f, 0 * f + 0j, 0 * f + 0j, {}).level == 2


def test_bruecke_gut():
    f = np.linspace(1e6, 150e6, 401)
    v = {p.key: p.value for p in g.GUIDE["bruecke"].params}
    res = g._connector_eval(f, 0 * f + .02 + 0j, 0 * f + .994 + 0j, v)
    assert res.level == 0 and "in Ordnung" in res.head


def test_bruecke_unterbrochen():
    f = np.linspace(1e6, 150e6, 401)
    res = g._connector_eval(f, 0 * f + 1 + 0j, 0 * f + 0j, {"fmax": 150})
    assert res.level == 2 and "Durchgang" in res.head


def test_bruecke_schlechte_anpassung():
    f = np.linspace(1e6, 30e6, 401)
    res = g._connector_eval(f, 0 * f + .3 + 0j, 0 * f + .95 + 0j, {"fmax": 30})
    assert res.level == 2


def test_bruecke_wackelt():
    f = np.linspace(1e6, 150e6, 401)
    s21 = 0 * f + .994 + 0j
    s21[100], s21[220] = .85, .8
    res = g._connector_eval(f, 0 * f + .02 + 0j, s21, {"fmax": 150})
    assert res.level >= 1 and any("Wackelkontakt" in t for t in res.todo)


def test_bruecke_unplausibel():
    f = np.linspace(1e6, 150e6, 401)
    res = g._connector_eval(f, 0 * f + .3 + 0j, 0 * f + 1.2 + 0j, {"fmax": 150})
    assert res.level >= 1 and any("Kalibrier" in t for t in res.todo)


def test_bruecke_nicht_kalibriert():
    f = np.linspace(1e6, 150e6, 401)
    res = g._connector_eval(f, 0 * f + .02 + 0j, 0 * f + .994 + 0j, {"fmax": 150, "calibrated": False})
    assert res.level >= 1 and "kalibriert" in res.head


# --- Kalibrierung -----------------------------------------------------------------------------------
def kal(n=201):
    cal = c.Calibration()
    cal.freq = np.linspace(1e6, 30e6, n)
    cal.open = np.ones(n, complex)
    cal.short = -cal.open
    cal.load = np.zeros(n, complex)
    return cal


def test_osl_ideal():
    cal = kal()
    a = np.linspace(.05, .4, 201).astype(complex)
    assert np.max(abs(cal.apply(cal.freq, a, a)[0] - a)) < 1e-12


def test_singulaerer_punkt():
    cal = kal()
    cal.open[4] = cal.short[4]
    assert cal.check() and raises(cal.validate, ValueError)


def test_durchgang_gleich_isolation():
    cal = kal()
    cal.through = cal.isolation = np.zeros(201, complex)
    assert "DURCHGANG" in (cal.check() or "")


# --- Dateien ----------------------------------------------------------------------------------------
def touch(text):
    with patch.object(Path, "read_text", return_value=text), patch.object(Path, "stat", return_value=NS(st_size=10)):
        return c.load_touchstone("x.s1p")


def test_touchstone():
    assert raises(lambda: touch("# Hz Z RI R 50\n1 50 0\n2 50 0"), ValueError)
    assert raises(lambda: touch("# Hz S RI R 50\n1 0 0 99\n2 0 0 99"), ValueError)
    assert raises(lambda: touch("# Hz S RI R 50\n1 0 0"), ValueError)
    assert raises(lambda: touch("# Hz S DB R 50\n1 7000 0\n2 0 0"), ValueError)
    f, s11, _ = touch("# Hz S RI R 50\n1 0.5 0\n2 0.25 0")
    assert len(f) == 2 and s11[0] == .5


def test_tdr_raster():
    assert q.tdr(np.array([100., 200., 1200.]), np.ones(3), NS(vf=.66), "impuls") is None
    assert q.tdr(np.array([1e6]), np.ones(1), NS(vf=.66), "impuls") is None


# --- Kabel, Filter, Bauteile -----------------------------------------------------------------------
F_KAB = np.linspace(.5e6, 900e6, 1801)


def test_kabellaengen():
    for vf, laenge in ((.66, 1), (.66, 10), (.66, 90), (.66, 150), (.85, 180)):
        for vz in (-1, 1):
            a = vz * .8 * np.exp(-4j * np.pi * F_KAB * laenge / (c.C0 * vf))
            rows = dict(c.cable_report(F_KAB, a, vf)[4])
            assert rows["Länge / Störstelle"] == f"{laenge},00 m", (vf, laenge, rows)
            assert rows["Ende wirkt"] == ("offen" if vz > 0 else "kurzgeschlossen")


def test_kabel_reichweite_mind_170m():
    assert c.tdr(F_KAB, 0 * F_KAB, .66)[0][-1] >= 170


def test_filtergrenze_gleich():
    f = np.arange(1, 6) * 1e6
    b = 10 ** (np.array([0., -1., -2., -4., -10.]) / 20)
    assert c.filter_report(f, b)[3][-1][1] == "3,500 MHz"
    assert an.passband(f, b, b, "tiefpass")[1][-1] == 3.5e6


def test_butterworth():
    for n in (3, 5, 7, 9):
        assert abs(br.antwort(br.tiefpass_bauteile(1e6, n), np.array([1e6]))[0][0] + 3.0103) < 1e-3


def gamma(z):
    return (z - 50) / (z + 50)


def test_kondensatoren():
    f = np.arange(1, 301) * 1e6
    w = 2 * np.pi * f
    for cap in (100e-12, 1e-9, 4.7e-9):
        r = bt.pruefe_kondensator(f, gamma(.05 + 1j * (w * 1e-9 - 1 / (w * cap))), cap)
        assert r["stufe"] == 0, (cap, r["urteil"])
    r = bt.pruefe_kondensator(f, gamma(.05 + 1j * (w * 1e-9 - 1 / (w * 100e-9))), 100e-9)
    assert r["stufe"] < 2   # zu gross zum Messen ist kein "defekt"
    r = bt.pruefe_kondensator(f, gamma(.05 + 1j * w * 1e-9), 1e-9)
    assert r["stufe"] == 2   # echter Kurzschluss bei einem kleinen Kondensator


def test_spulen_widerstaende():
    f = np.arange(1, 301) * 1e6
    w = 2 * np.pi * f
    for ind in (100e-9, 1e-6):
        assert abs(bt.pruefe_spule(f, gamma(1j * w * ind + .1))["wert"] / ind - 1) < 1e-6
    for r in (10, 50, 100, 470):
        assert abs(bt.pruefe_widerstand(f, gamma(r + 0j * w))["wert"] / r - 1) < 1e-6


def test_widerstand_mit_falscher_kalibrierung_nennt_keinen_wert():
    # Messung am SV4401A vom 29.12.2026: 50-Ohm-Widerstand, schon bei 1 MHz 53 + j9 Ohm, danach immer mehr Blindanteil.
    f = np.arange(1, 301) * 1e6
    w = 2 * np.pi * f
    z = 53.0 + 1j * w * 1.4e-6
    r = bt.pruefe_widerstand(f, gamma(z), 50)
    assert r["wert"] is None and r["stufe"] == 2, r
    # ein echter Widerstand mit kurzen Anschluessen (30 nH) bleibt gueltig
    ok = bt.pruefe_widerstand(f, gamma(50 + 1j * w * 30e-9), 50)
    assert ok["wert"] is not None and abs(ok["wert"] / 50 - 1) < 0.1, ok


def test_kondensatorcode():
    farad, tol, _h, _p = bt.kondensatorcode("100nF")
    assert abs(farad / 100e-9 - 1) < 1e-9 and tol == ""
    assert abs(bt.kondensatorcode("104")[0] / 100e-9 - 1) < 1e-9


def test_s11_75_ohm():
    assert abs(c.impedance(np.array([.2 + 0j]))[0] - 75) < 1e-9 and abs(c.swr(.2) - 1.5) < 1e-9


# --- Flashen ----------------------------------------------------------------------------------------
def test_zwei_dfu_geraete_ohne_seriennummer():
    zeile = '{} Internal Flash  /0x08000000/064*0002Kg" serial="" path="1-{}"\n'
    with patch.object(h4, "_run", return_value=NS(stdout=zeile.format(h4.DFU_ID, 1) + zeile.format(h4.DFU_ID, 2))):
        assert raises(h4.eindeutig_ein_geraet, h4.SicherungsFehler)


def test_kabel_stoerstellen_und_wackeltest():
    def echo(d, amp, vf=.66):
        return amp * np.exp(-4j * np.pi * F_KAB * d / (c.C0 * vf))
    g = echo(20, .8) + echo(8, -.15) + echo(12, .12)
    rep = c.cable_report(F_KAB, g, .66)
    namen = [z[0] for z in rep[4]]
    assert "Auffälligkeit bei 8,00 m" in namen and any(n.startswith("Auffälligkeit bei 12,0") for n in namen)
    zeilen = dict(rep[4])
    assert "niedrigerem" in zeilen["Auffälligkeit bei 8,00 m"] and "kein bewiesener Fakt" in zeilen["Auffälligkeit bei 8,00 m"]
    assert rep[3] == 1
    sauber = dict(c.cable_report(F_KAB, echo(20, .8), .66)[4])
    assert not any(k.startswith("Auffälligkeit") for k in sauber)
    assert c.wackel_bewerten([.8, .8, .8, .8])[1] == 0
    assert c.wackel_bewerten([.8, .95, .6, .9])[1] == 2


def test_kabeltyp_raten():
    k = c.cables.CABLES["RG-213"]
    a = np.array([float(c.cables.loss(k.loss, x / 1e6, 20)) for x in F_KAB])
    g = 10 ** (-2 * a / 20) * np.exp(-4j * np.pi * F_KAB * 20 / (c.C0 * k.vf))
    vf, _loss, _f, top = c.kabeltyp_raten(F_KAB, g, .8, 20.0, 10)
    assert abs(vf - .66) < .02 and top[0][0] == "RG-213"


def test_kalibriersets_werte_und_modell():
    """Kit-Werte: ideale Teile bleiben unverändert, Kit-Modell liefert plausible Reflexionen, Neuberechnung stimmt."""
    from simplevna import kalibriersets as ks
    K = c.Calibration
    f = np.linspace(1e6, 6e9, 121)
    k = K()
    g_o, g_s, g_l = k.ideal(f)
    assert np.allclose(g_o, 1) and np.allclose(g_s, -1) and np.allclose(g_l, 0)   # ideal wie bisher
    for name in ks.SETS:
        k = K()
        k.std.update(ks.werte(name))
        go, gs, gl = k.ideal(f)
        assert np.all(np.abs(go) <= 1.0001) and np.all(np.abs(gs) <= 1.0001) and np.all(np.abs(gl) < 1e-9), name
        assert np.all(np.isfinite(go)) and np.all(np.isfinite(gs)), name
        t = k.thru_faktor(f)
        assert np.all(np.abs(t) <= 1.0001) and abs(t[-1] - np.exp(-2j * np.pi * f[-1] * k.std["thru_ps"] * 1e-12)) < 0.05, name
    # Kalibrierung mit simulierten Normalen: mit dem Kit-Modell wird ein bekanntes Bauteil richtig zurückgerechnet
    k = K()
    k.std.update(ks.werte("Zeenko ZKVC06SFE, 3,5 mm Buchse, bis 6 GHz"))
    e00, e11, delta = 0.02 + 0.01j, 0.05 - 0.03j, 0.9 * np.exp(0.4j)   # beliebiger Messfehler
    go, gs, gl = k.ideal(f)
    # Fehlermodell m = (e00 - delta*g) / (1 - e11*g)   (Vorwärtsmodell der Kalibrierung)
    def vor(g):
        return (e00 - delta * g) / (1 - e11 * g)
    k.freq = f
    k.open, k.short, k.load = vor(go), vor(gs), vor(gl)
    dut = 0.3 * np.exp(1j * np.linspace(0, 3, len(f)))
    back, _ = k.apply(f, vor(dut), np.ones_like(f, dtype=complex))
    assert np.allclose(back, dut, atol=1e-6)



def test_quarz_flache_kurve_ist_kein_quarz():
    """Ein Filter statt eines Quarzes (flache Kurve) darf keine Serienresonanz melden; ein echter Quarz schon."""
    f = np.linspace(9.97e6, 10.03e6, 801)
    flach = 0.98 + 0.01 * np.random.default_rng(1).standard_normal(801)
    r = g._quarz_eval(f, np.zeros(801), flach.astype(complex), {"fn": 10.0})
    assert r.head.startswith("Kein Quarz erkannt"), r.head
    fs, rs, qg = 10.0155e6, 20.0, 1e5
    lm = qg * rs / (2 * np.pi * fs)
    cm = 1 / ((2 * np.pi * fs) ** 2 * lm)
    w = 2 * np.pi * f
    s21 = 100 / (100 + rs + 1j * (w * lm - 1 / (w * cm)))
    r = g._quarz_eval(f, np.zeros(801), s21, {"fn": 10.0})
    assert r.head.startswith("Serienresonanz bei 10,0155"), r.head


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_")]
    fehler = 0
    for name, fn in tests:
        try:
            fn()
            print("ok    ", name)
        except Exception as e:  # noqa: BLE001
            fehler += 1
            print("FEHLER", name, type(e).__name__, e)
    print(f"{len(tests) - fehler} von {len(tests)} in Ordnung")
    sys.exit(1 if fehler else 0)

