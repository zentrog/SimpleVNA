"""Koaxkabel: Aussendurchmesser (mm), kleinster Biegeradius (mm), Wellenwiderstand, Verkuerzungsfaktor und
Daempfung in dB je 100 m bei MHz.

Quellen: Uebersicht "Koaxialkabel fuer Funkamateure" von Kabel-Kusch (kabel-kusch.de), Tabelle FUNKAMATEUR
FA 7/11 (Aircell 5/7, H 155, H 2000 Flex) und Datenblaetter SSB-Electronic (Ecoflex). Offensichtliche
Tippfehler der Uebersicht sind weggelassen. Richtwerte: Je nach Hersteller weichen Kabel gleichen Namens ab.
"""
from .i18n import _t
from collections import namedtuple

import numpy as np

Cable = namedtuple("Cable", "od bend z vf loss")
F = (10, 14, 28, 50, 100, 144, 435, 1296, 2320)


def _c(od, bend, vf, *values, z=50, at=F):
    return Cable(od, bend, z, vf, tuple((f, a) for f, a in zip(at, values) if a))


CABLES = {
    "RG-58": _c(5.0, 30, 0.66, 4.7, 5.6, 7.9, 10.8, 15.8, 0, 34.9, 63.0),
    "RG-174": _c(2.8, 20, 0.66),
    "RG-223": _c(5.3, 30, 0.66, 3.95, 0, 7.5, 9.9, 12.8, 17.3),
    "RG-213": _c(10.3, 55, 0.66, 2.2, 2.4, 3.1, 4.4, 6.2, 9.7, 14.8, 27.5, 47.0),
    "RG-214": _c(10.8, 55, 0.66, 2.1, 2.3, 3.0, 4.3, 6.1, 9.3, 14.0, 24.3, 31.8),
    "H 155": _c(5.4, 35, 0.79, 3.0, 0, 0, 6.5, 9.3, 11.2, 19.8, 34.9, 49.6),
    "H 2005": _c(5.0, 50, 0.82, 3.45, 3.98, 5.42, 7.0, 9.45, 11.0, 19.0, 34.2, 46.0),
    "H 2007": _c(7.3, 35, 0.83, 2.2, 2.2, 2.8, 3.5, 4.76, 7.3, 11.7, 24.3, 30.6),
    "H 2010": _c(10.3, 80, 0.83, 1.3, 1.59, 2.14, 2.76, 3.93, 4.74, 8.65, 16.4, 24.0),
    "H 2000 Flex": _c(10.3, 50, 0.83, 1.2, 1.4, 2.0, 2.7, 3.9, 4.8, 8.5, 15.7),
    "Aircell 5": _c(5.0, 30, 0.82, 2.93, 0, 4.9, 6.61, 9.4, 11.3, 19.9, 35.7, 49.8),
    "Aircell 7": _c(7.3, 35, 0.83, 2.2, 0, 3.7, 4.5, 6.3, 7.6, 13.6, 24.8, 35.6),
    "Highflex 7": _c(7.3, 34, 0.83, 1.9, 2.2, 3.0, 4.0, 5.0, 6.89, 12.3, 22.32, 33.02),
    "Hyperflex 5": _c(5.4, 50, 0.87, 2.8, 2.9, 3.6, 4.2, 5.5, 7.7, 17.0, 30.5, 46.0),
    "Hyperflex 10": _c(10.3, 80, 0.87, 1.34, 1.55, 2.07, 2.76, 3.95, 4.76, 8.6, 15.49, 21.8),
    "Hyperflex 13": _c(12.7, 127, 0.86, 0.85, 1.0, 1.46, 1.93, 2.88, 3.6, 6.41, 11.7, 16.7),
    "Ultraflex 13": _c(12.7, 127, 0.85, 0.85, 1.05, 1.49, 2.0, 2.9, 3.65, 6.45, 12.0, 17.0),
    "Ecoflex 7": Cable(7.3, None, 50, 0.83, ((10, 1.88), (50, 3.33), (144, 6.08), (432, 11.4), (1000, 18.43))),
    "Ecoflex 10": Cable(10.2, 40, 50, 0.85, ((10, 1.2), (50, 2.8), (100, 4.0), (144, 4.9), (432, 8.9),
                                            (1296, 16.5), (2320, 23.6))),
    "Ecoflex 15": _c(14.6, 150, 0.86, 0.9, 1.1, 1.49, 2.0, 2.9, 3.65, 6.1, 11.0, 16.0),
    "Aircom Premium": _c(10.2, None, 0.85, 1.1, 0, 0, 0, 0, 3.6, 6.2),
    "Aboard / Airborne 10": _c(10.3, 100, 0.87, 1.2, 1.39, 1.93, 2.45, 3.52, 4.2, 7.6, 13.2, 19.2),
    "RG-59 (75 Ω)": _c(5.0, 28, 0.66, 3.3, z=75),
    "RG-11 (75 Ω)": _c(10.3, 55, 0.66, 1.8, 0, 0, 4.2, 7.0, z=75),
}

# fuer die Zeitbereichsmessung, wenn das Kabel nicht in der Liste steht
GENERIC = ((_t("RG-316 (PTFE)"), 0.70), (_t("Schaum-PE allgemein"), 0.80), (_t("Netzwerkkabel CAT"), 0.67))


def with_loss():
    return [name for name, c in CABLES.items() if c.loss]


def loss(points, f_mhz, length):
    """Daempfung in dB fuer length Meter; zwischen den Stuetzstellen doppelt logarithmisch."""
    pts = np.array(points, float)
    lf, la = np.log(pts[:, 0]), np.log(pts[:, 1])
    x = np.log(f_mhz)
    if x < lf[0]:       # nach unten faellt die Daempfung etwa mit der Wurzel der Frequenz
        val = np.exp(la[0] + 0.5 * (x - lf[0]))
    elif x > lf[-1]:
        val = np.exp(la[-1] + 0.5 * (x - lf[-1]))
    else:
        val = np.exp(np.interp(x, lf, la))
    return float(val * length / 100)
