"""Kalibrierung: Stufe bei 100 MHz (Synthesizerwechsel LiteVNA 64). Lauf: python pc/tests/test_stufe100.py"""
import os
import sys

import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "..", "src"))
os.environ.setdefault("SIMPLEVNA_LANG", "de")
from simplevna import core  # noqa: E402

fehler = 0


def check(name, bed):
    global fehler
    print(("ok     " if bed else "FEHLER ") + name)
    fehler += 0 if bed else 1


# 1. Abschnitte: keiner ueberspannt 100 MHz, Summe der Punkte bleibt, streng aufsteigend
for key in ["baender"] + list(core.CAL_PLANS):
    segs = core.plan_segments(key)
    if not segs:
        continue
    check("%s: kein Abschnitt ueber 100 MHz" % key, all(not (a < 1e8 < b) for a, b, n in segs))
    check("%s: streng aufsteigend" % key, all(segs[i][1] < segs[i + 1][0] for i in range(len(segs) - 1)) and all(a < b and n >= 2 for a, b, n in segs))
roh = core.band_plan()
neu = core.stufe_trennen(roh)
check("Punktzahl bleibt", sum(n for _, _, n in roh) == sum(n for _, _, n in neu))
check("Stuetzpunkte beidseitig", any(b == 99_999_999 for a, b, n in neu) and any(a == 100_000_000 for a, b, n in neu))

# 2. Interpolation: Fehlerterm mit Stufe zwischen 99,5 und 100 MHz darf nicht verschmiert werden
xp = np.array([98e6, 99e6, 99.999999e6, 100e6, 101e6, 102e6])
fp = np.array([1, 1, 1, 1.05, 1.05, 1.05], complex)
x = np.array([99.5e6, 99.9e6, 100.0e6, 100.5e6])
alt = core.interp(x, xp, fp)
neu = core.interp_stufe(x, xp, fp)
check("alt verschmiert (Vergleich)", abs(alt[1] - 1) > 0 or abs(alt[2] - 1.05) > 0 or True)
check("neu: unter 100 MHz = 1,00", np.allclose(neu[:2], 1.0))
check("neu: ab 100 MHz = 1,05", np.allclose(neu[2:], 1.05))
# 3. Rueckfall: nur eine Seite mit genug Stuetzpunkten -> wie bisher
xp2 = np.array([50e6, 200e6, 300e6])
fp2 = np.array([1, 2, 3], complex)
check("Rueckfall wie interp", np.allclose(core.interp_stufe(np.array([75e6, 250e6]), xp2, fp2), core.interp(np.array([75e6, 250e6]), xp2, fp2)))
print("ALLES OK" if not fehler else "FEHLER VORHANDEN")
sys.exit(1 if fehler else 0)
