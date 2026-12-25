"""Pruefung des Ein-Tor-Fehlermodells fuer die Geraete-Simulation (laeuft ohne Geraet und ohne Aufnahmen).
Aufruf:  python pc/tests/test_fehlermodelle.py      (oder mit pytest)
Die Rechenregeln werden mit kuenstlichen Fehlertermen geprueft. Liegen im Arbeitsordner labor/ echte Aufnahmen,
werden zusaetzlich H4, Lite 64 und 4401 damit geprueft, sonst entfallen diese Faelle."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fehlermodell as fm  # noqa: E402
import geraetesimulator as sim  # noqa: E402

F = np.linspace(1e6, 100e6, 50)
M = fm.Fehlermodell(F, 0.05 * np.exp(1j * F / 3e7), 0.2 * np.exp(-1j * F / 5e7), 0.8 * np.exp(-1j * F / 4e7), "kuenstlich")
BEISPIELE = (1, -1, 0, 0.3 + 0.2j, -0.5j)


def test_hin_und_zurueck():
    for G in BEISPIELE:
        assert np.allclose(M.korrigiert(M.roh(np.full(F.shape, G))), G, atol=1e-12)


def test_dreiterm_aus_offen_kurz_last():
    r = fm.aus_osl(F, M.roh(np.full(F.shape, 1)), M.roh(np.full(F.shape, -1)), M.roh(np.zeros(F.shape)))
    assert np.allclose(r.e00, M.e00) and np.allclose(r.e11, M.e11) and np.allclose(r.R, M.R)
    for G in BEISPIELE:
        assert np.allclose(r.roh(np.full(F.shape, G)), M.roh(np.full(F.shape, G)))


def test_interpolation_zwischen_stuetzstellen():
    f = (F[:-1] + F[1:]) / 2
    G = np.full(f.shape, 0.4)
    assert np.allclose(M.korrigiert(M.roh(G, f), f), G, atol=1e-12)


def _abfrage(ser, befehl):
    ser.write((befehl + "\r").encode())
    out = b""
    while ser.in_waiting:
        out += ser.read(ser.in_waiting)
    return out.decode().replace("ch> ", "").split("\r\n")[1:-1]


def test_simulator_textschnittstelle():
    ser = sim.FakeSerial(M, punkte=11, dut=lambda f: np.full(f.shape, 0.3 + 0.2j))
    assert _abfrage(ser, "sweep 1000000 100000000 11") == []
    assert _abfrage(ser, "sweep") == ["1000000 100000000 11"]
    assert len(_abfrage(ser, "frequencies")) == 11
    kor = [complex(*map(float, z.split())) for z in _abfrage(ser, "data 0")]
    assert np.allclose(kor, 0.3 + 0.2j, atol=1e-8)                       # 'cal on': korrigiert = Pruefobjekt
    _abfrage(ser, "cal off")
    roh = np.array([complex(*map(float, z.split())) for z in _abfrage(ser, "data 0")])
    assert np.allclose(roh, M.roh(np.full(11, 0.3 + 0.2j), ser.freqs().astype(float)), atol=1e-8)
    assert not np.allclose(roh, 0.3 + 0.2j, atol=1e-3)                    # 'cal off': Rohwert weicht ab
    assert _abfrage(ser, "unsinn") == ["unsinn?"]


def _echte(name, laden, grenzen):
    try:
        m = laden()
    except (OSError, FileNotFoundError):
        print("  uebersprungen (keine Aufnahme):", name)
        return
    for G in BEISPIELE:
        assert np.allclose(m.korrigiert(m.roh(np.full(m.f.shape, G))), G, atol=1e-4), name
    for k, (lo, hi) in zip(("e00", "e11", "R"), grenzen):
        v = np.mean(np.abs(getattr(m, k)))
        assert lo < v < hi, f"{name}: mittlerer Betrag {k}={v:.3f} ausserhalb {lo}..{hi}"
    print("  ok:", m.name)


def test_echte_aufnahmen():
    _echte("H4", fm.h4, ((0.0, 0.2), (0.0, 0.4), (0.2, 1.0)))
    _echte("Lite64 Band 17", lambda: fm.lite64_band(17), ((0.1, 0.2), (0.15, 0.3), (0.5, 0.75)))
    cal = fm.LABOR / "geraete" / "sysjoint_4401" / "sdkarte" / "dateien" / "cal" / "normal" / "2.cal"
    _echte("4401", lambda: fm.sv4401(cal), ((0.0, 0.2), (0.0, 0.3), (0.5, 1.0)))


if __name__ == "__main__":
    for n, fn in sorted(globals().items()):
        if n.startswith("test_") and callable(fn):
            fn(); print("ok", n)
