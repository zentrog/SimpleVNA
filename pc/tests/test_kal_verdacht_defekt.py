"""Kalibrierteile: Calibration.verdacht_defekt() (DipStick #25: defekter PORT 1 liest OFFEN/KURZ/LAST fast gleich).
Laeuft mit: python pc/tests/test_kal_verdacht_defekt.py (Windows, Linux, Raspberry Pi, Mac)."""

import os
import sys
import tempfile

import numpy as np

os.environ.setdefault("SIMPLEVNA_LANG", "de")
os.environ["APPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from simplevna import core  # noqa: E402


def kal(o, s, l):
    c = core.Calibration()
    c.freq = np.linspace(1e6, 6e9, 101)
    n = len(c.freq)
    c.open, c.short, c.load = (np.full(n, v, complex) if np.isscalar(v) else np.asarray(v, complex) for v in (o, s, l))
    return c


def main():
    # gesundes Geraet: roh etwa +0,9 / -0,9 / 0,05 mit Phasendrehung durch Kabel
    f = np.linspace(1e6, 6e9, 101)
    dreh = np.exp(-2j * np.pi * f * 80e-12)
    gesund = kal(0.9 * dreh, -0.9 * dreh, 0.05 * dreh)
    assert gesund.check() is None and gesund.verdacht_defekt() is None
    # Offen und Kurz mit verschiedener Laufzeit (Kit mit Offsets) bleibt gesund
    kit = kal(0.8 * np.exp(-2j * np.pi * f * 120e-12), -0.8 * np.exp(-2j * np.pi * f * 20e-12), 0.04)
    assert kit.verdacht_defekt() is None, kit.verdacht_defekt()
    # defekter Anschluss: alle drei fast wie KURZ (leicht verschieden, damit check() sie nicht schon faengt)
    rng = np.random.default_rng(1)
    rausch = lambda: 0.02 * (rng.standard_normal(101) + 1j * rng.standard_normal(101))
    defekt = kal(-0.85 + rausch(), -0.9 + rausch(), -0.8 + rausch())
    assert defekt.verdacht_defekt() is not None
    # Antennenpruefung (DipStick #488): ein einzelner Ausreisser ist keine Resonanz, eine echte schmale Delle schon
    from simplevna import advice
    s = np.full(101, 2.7)
    s[60] = 1.77                                   # Einzelpunkt weit unter beiden Nachbarn, Kurve faellt nicht zu ihm hin
    assert core.beste_stelle(s) != 60
    echt = 2.7 - 1.7 * np.exp(-((np.arange(101) - 60) / 1.5) ** 2)   # schmale, aber echte Delle
    assert abs(core.beste_stelle(echt) - 60) <= 1
    assert core.beste_stelle(np.linspace(3, 1.2, 50)) == 49       # Rand bleibt Rand
    # flache Kurve: am Ziel kein Kuerzen/Verlaengern
    f = np.linspace(420e6, 450e6, 101)
    g = (s - 1) / (s + 1) * np.exp(1j * np.linspace(0, 1, 101))
    meaning, steps = advice.antenna_advice(f, g, (430e6, 440e6), "Groundplane", 50, 435e6)
    assert not any("Antenne ist zu" in x for x in steps), steps
    print("ok")


if __name__ == "__main__":
    main()
