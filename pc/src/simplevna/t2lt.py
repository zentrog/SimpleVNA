"""T2LT (endgespeister Koax-Dipol mit Luftspule, "Flowerpot"): Startmasse, Spule, Kabelbedarf, Verluste.

Strahlerlaengen: Faktor zur freien Viertelwelle aus veroeffentlichten Bauanleitungen (CB 11 m: oben etwa
2,67 m, unten etwa 2,63 m; 2 m nach VK2ZOI: etwa 0,91 / 0,89 im Freien).
Spule: Eigenresonanz f = 3,138 * D^-1,377 * N^-0,488 (MHz; D = Wickeldurchmesser Mitte Kabel in m).
Angepasst an 22 veroeffentlichte Werte (VK2ZOI RG58-Tabelle, G3TXQ, CB-Praxis) zwischen 24 und 160 MHz;
Abweichung meist unter 10 %, groesste 19 %. Ausserhalb dieses Bereichs nur eine Schaetzung.
"""
from .i18n import _t
import numpy as np

from . import cables

C0 = 299.792458             # Lichtgeschwindigkeit in m je Mikrosekunde
CHOKE_BELOW = 0.945         # Spule etwas unter der Betriebsfrequenz (VK2ZOI: 5 bis 6 %)
K, A, B = 3.138, 0.488, 1.377
FORMERS = (25, 32, 40, 50, 75, 90, 110, 125, 160)   # gaengige Rohr-Aussendurchmesser in mm


def factors(f):
    return (float(np.interp(f, (30, 100), (0.97, 0.91))), float(np.interp(f, (30, 100), (0.955, 0.89))))


def choke(f, former_mm, od_mm):
    d = (former_mm + od_mm) / 1000
    exact = (K * d ** -B / (f * CHOKE_BELOW)) ** (1 / A)
    turns = max(1.0, round(exact * 2) / 2)
    return {"exact": float(exact), "turns": float(turns), "srf": float(K * d ** -B * turns ** -A),
            "cable": float(turns * np.pi * d), "width": float(turns * od_mm / 10)}   # width in cm


def calculate(f, former_mm, od_mm, loss_points, feed, watt, bend=None):
    quarter = C0 / f / 4
    ku, kl = factors(f)
    c = choke(f, former_mm, od_mm)
    upper, lower = quarter * ku, quarter * kl
    inside = lower + c["cable"] + feed
    r = {"upper": upper, "lower": lower, "choke": c, "feed": feed, "total": upper + inside + 0.3,
         "inside": inside, "db": None, "warn": []}
    if loss_points:
        db = cables.loss(loss_points, f, inside)
        r.update(db=db, watt=watt * 10 ** (-db / 10))
        rho = (2 - 1) / (2 + 1) * 10 ** (-db / 10)       # Antenne mit SWR 2 am Geraet gesehen
        r["swr_seen"] = (1 + rho) / (1 - rho)
    w = r["warn"]
    if f < 24:
        w.append(_t("Unter 24 MHz ist die Spulenformel nicht durch Messwerte gedeckt. Die Windungszahl ist nur eine "
                 "Schätzung: Spule unbedingt vor dem Einbau mit dem VNA prüfen."))
    elif f > 160:
        w.append(_t("Über 160 MHz ist die Rechnung nicht durch Messwerte gedeckt. Nur als grober Start."))
    if bend and former_mm / 2 < bend:
        w.append(_t('Dieses Kabel darf nur bis {0:.0f} mm Radius gebogen werden, dein Rohr hat {1:.0f} mm. Enger gewickelt kann der Innenleiter mit der Zeit wandern: besser ein dickeres Rohr oder ein dünneres Kabel.').format(bend, former_mm / 2))
    if od_mm > 6:
        w.append(_t("Für dicke Kabel gibt es nur wenige Vergleichswerte: Spule besonders sorgfältig prüfen."))
    if c["exact"] < 2.5:
        w.append(_t("So wenige Windungen reagieren sehr empfindlich. Nimm ein dünneres Rohr."))
    if c["exact"] > 20:
        w.append(_t("Sehr viele Windungen. Nimm ein dickeres Rohr."))
    return r


def alternatives(f, od_mm, bend=None):
    """[(Rohr mm, Windungen, Meter Kabel)] mit brauchbarer Windungszahl."""
    out = []
    for former in FORMERS:
        c = choke(f, former, od_mm)
        if 3 <= c["exact"] <= 18:
            out.append((former, c["turns"], c["cable"]))
    return out
