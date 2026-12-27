"""Kalibriersets: Normalwerte (Offen, Kurzschluss, Last, Durchgang) bekannter Kalibrierkits.

Die Zahlen stammen aus den veröffentlichten Datenblättern „Calibration Kit Definitions“ von Zeenko
(Zhejiang Zhike Technology Co., LTD, zeenko.tech). Übernommen wird nur der Inhalt der Daten.
Einheiten wie im Datenblatt: C0 in fF, C1 in 1e-27 F/Hz, C2 in 1e-36 F/Hz², C3 in 1e-45 F/Hz³;
L0 in pH, L1 in 1e-24 H/Hz, L2 in 1e-33 H/Hz², L3 in 1e-42 H/Hz³; Laufzeit in ps; Verlust in GΩ/s (bei 1 GHz).
"""
from .i18n import _t

# Offen: (C0, C1, C2, C3, Laufzeit ps, Verlust GΩ/s, Z0 Ω)
# Kurzschluss: (L0, L1, L2, L3, Laufzeit ps, Verlust GΩ/s, Z0 Ω)
# Durchgang: (Laufzeit ps, Verlust GΩ/s)
_S06_F = ((49.433, -310.13, 23.168, -0.15966, 29.243, 2.3, 50.0),
          (2.0765, -108.54, 2.1705, -0.01, 31.785, 2.36, 50.0), (53.53, 0.0))
_S06_M = ((38.164, -2534.95, 855.857, -73.52275, 0.0, 0.0, 50.0),
          (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 50.0), (53.48, 0.0))
_N06_F = ((119.09, -36.955, 26.258, 5.5136, 0.0, 0.7, 50.0),
          (0.0, 0.0, 0.0, 0.0, 0.093, 0.7, 49.992), (60.64, 0.0))
_N06_M = ((62.14, -143.07, 82.92, 0.76, 17.411, 0.7, 50.0),
          (0.0, 0.0, 0.0, 0.0, 17.817, 2.1002, 50.209), (128.3, 0.0))
_B08_F = ((-18.0, -192.5, 625.0, -44.5, 33.6, 3.7, 50.0),
          (66.0, 145.0, -2327.0, 164.4, 32.7, 1.9, 50.0), (76.1, 1.8))
_B08_M = ((38.16, -834.54, 234.86, -25.14, 0.0, 0.0, 50.0),
          (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 50.0), (79.1, 2.3))

BUCHSE = _t("Offen, Kurzschluss und Last haben eine Buchse (female)")
STECKER = _t("Offen, Kurzschluss und Last haben einen Stecker (male)")

# Anzeigename -> (Beschreibung, Werte)
SETS = {
    "Zeenko ZKVC06SFE, 3,5 mm Buchse, bis 6 GHz": (BUCHSE, _S06_F),
    "Zeenko ZKVC06SME, 3,5 mm Stecker, bis 6 GHz": (STECKER, _S06_M),
    "Zeenko ZKVC06NFE, N Buchse, bis 6 GHz": (BUCHSE, _N06_F),
    "Zeenko ZKVC06NME, N Stecker, bis 6 GHz": (STECKER, _N06_M),
    "Zeenko ZKVC09SE, 3,5 mm Buchse, bis 9 GHz": (BUCHSE, _S06_F),
    "Zeenko ZKVC09SE, 3,5 mm Stecker, bis 9 GHz": (STECKER, _S06_M),
    "Zeenko ZKVC09NE, N Buchse, bis 9 GHz": (BUCHSE, _N06_F),
    "Zeenko ZKVC09NE, N Stecker, bis 9 GHz": (STECKER, _N06_M),
    "Zeenko ZKBC08S, 3,5 mm Buchse, bis 8 GHz": (BUCHSE, _B08_F),
    "Zeenko ZKBC08S, 3,5 mm Stecker, bis 8 GHz": (STECKER, _B08_M),
}

# Gespeicherte Namen bleiben deutsch (ein Sprachwechsel darf Kalibrierungen nicht unlesbar machen); angezeigt wird per _t.
STANDARD = "Das mitgelieferte Set (ideale Werte)"
EIGENE = "Eigene Werte"


def werte(name):
    """Normalwerte eines Sets als Wörterbuch für Calibration.std; für unbekannte Namen None."""
    if name not in SETS:
        return None
    _text, (o, s, t) = SETS[name]
    return {
        "load_r": 50.0, "load_l_nh": 0.0, "load_c_pf": 0.0,
        "open_c_ff": o[0], "open_c1": o[1], "open_c2": o[2], "open_c3": o[3],
        "open_ps": o[4], "open_loss": o[5], "open_z0": o[6],
        "short_l_ph": s[0], "short_l1": s[1], "short_l2": s[2], "short_l3": s[3],
        "short_ps": s[4], "short_loss": s[5], "short_z0": s[6],
        "thru_ps": t[0], "thru_loss": t[1],
    }


def beschreibung(name):
    if name in SETS:
        return SETS[name][0] + _t(". Datenblattwerte von Zeenko.")
    if name == EIGENE:
        return _t("Du hast die Werte selbst eingetragen.")
    return _t("Ideale Teile: Offen, Kurzschluss und Last ohne eigene Fehler. Das passt für Kurzwelle und die meisten Fälle.")
