"""Bauteile lesen und pruefen: Farbringe, Zahlencodes (Rechner ohne Messgeraet) und Auswertung von Messungen
an Kondensator, Spule und Widerstand. Reine Rechnung, gleich auf Windows, Linux, Raspberry Pi und Mac."""
from .i18n import _t, DEZ

import re

import numpy as np

# ----------------------------------------------------------------------------------------------------------
# Schreibweise
# ----------------------------------------------------------------------------------------------------------


def _zahl(v, stellen=3):
    s = f"{v:.{stellen}g}"
    if "e" in s:
        s = f"{v:.0f}"
    return s.replace(".", DEZ)


def _abw_text(abw):
    if abs(abw) < 0.05:
        return _t("praktisch 0 Prozent")
    return _t('{0} Prozent').format(_zahl(abw, 3)).replace("-", "−")


def fmt_r(ohm):
    a = abs(ohm)
    if a >= 0.9995e6:
        return f"{_zahl(ohm / 1e6)} MΩ"
    if a >= 0.9995e3:
        return f"{_zahl(ohm / 1e3)} kΩ"
    return f"{_zahl(ohm)} Ω"


def fmt_c(farad):
    a = abs(farad)
    if a >= 0.9995e-6:
        return f"{_zahl(farad * 1e6)} µF"
    if a >= 0.9995e-9:
        return f"{_zahl(farad * 1e9)} nF"
    return f"{_zahl(farad * 1e12)} pF"


def fmt_l(henry):
    a = abs(henry)
    if a >= 0.9995e-3:
        return f"{_zahl(henry * 1e3)} mH"
    if a >= 0.9995e-6:
        return f"{_zahl(henry * 1e6)} µH"
    return f"{_zahl(henry * 1e9)} nH"


def fmt_f(hz):
    if hz >= 0.9995e9:
        return _t('{0} GHz').format(_zahl(hz / 1e9))
    if hz >= 0.9995e6:
        return _t('{0} MHz').format(_zahl(hz / 1e6))
    return _t('{0} kHz').format(_zahl(hz / 1e3))


# ----------------------------------------------------------------------------------------------------------
# Farbringe bei Widerstaenden
# ----------------------------------------------------------------------------------------------------------

FARBEN = (_t("schwarz"), _t("braun"), _t("rot"), _t("orange"), _t("gelb"), _t("grün"), _t("blau"), _t("violett"), _t("grau"), _t("weiß"), _t("gold"), _t("silber"))
# Farbe -> (Ziffer, Multiplikator, Toleranz in Prozent, Temperaturkoeffizient ppm/K)
_ZIFFER = {_t("schwarz"): 0, _t("braun"): 1, _t("rot"): 2, _t("orange"): 3, _t("gelb"): 4, _t("grün"): 5, _t("blau"): 6, _t("violett"): 7, _t("grau"): 8,
           _t("weiß"): 9}
_MULT = {**{f: 10.0 ** z for f, z in _ZIFFER.items()}, _t("gold"): 0.1, _t("silber"): 0.01}
_TOL = {_t("braun"): 1.0, _t("rot"): 2.0, _t("grün"): 0.5, _t("blau"): 0.25, _t("violett"): 0.1, _t("grau"): 0.05, _t("gold"): 5.0, _t("silber"): 10.0}
_TK = {_t("schwarz"): 250, _t("braun"): 100, _t("rot"): 50, _t("orange"): 15, _t("gelb"): 25, _t("blau"): 10, _t("violett"): 5, _t("grau"): 1}


def farbringe(ringe):
    """ringe: Liste von 4, 5 oder 6 Farbnamen von links nach rechts. Liefert (Ohm, Toleranz %, ppm/K oder None)."""
    n = len(ringe)
    if n not in (4, 5, 6):
        raise ValueError(_t("Ein Widerstand hat 4, 5 oder 6 Ringe."))
    ziffern = 2 if n == 4 else 3
    wert = 0
    for farbe in ringe[:ziffern]:
        if farbe not in _ZIFFER:
            raise ValueError(_t('Die Farbe {0} kann an dieser Stelle keine Ziffer sein (nur schwarz bis weiß).').format(farbe))
        wert = wert * 10 + _ZIFFER[farbe]
    mult = _MULT[ringe[ziffern]]
    tol = _TOL.get(ringe[ziffern + 1])
    if tol is None:
        raise ValueError(_t('Die Farbe {0} gibt es als Toleranzring nicht.').format(ringe[ziffern + 1]))
    tk = _TK.get(ringe[5]) if n == 6 else None
    return wert * mult, tol, tk


def farbringe_text(ringe):
    ohm, tol, tk = farbringe(ringe)
    text = _t('{0}, Toleranz ±{1} Prozent').format(fmt_r(ohm), _zahl(tol))
    if tk is not None:
        text += _t(', Temperaturkoeffizient {0} ppm pro Kelvin').format(tk)
    return text


def zu_farbringe(ohm, ringe=4):
    """Umkehrung: Wert (Ohm) -> Ringfarben ohne Toleranzring (nur Ziffern und Multiplikator)."""
    if ohm <= 0:
        raise ValueError(_t("Der Wert muss größer als 0 sein."))
    stellen = 2 if ringe == 4 else 3
    exp = int(np.floor(np.log10(ohm))) - (stellen - 1)
    ziffern = int(round(ohm / 10.0 ** exp))
    if ziffern >= 10 ** stellen:
        ziffern //= 10
        exp += 1
    if abs(ziffern * 10.0 ** exp - ohm) > 1e-9 * max(ohm, 1):
        raise ValueError(_t("Dieser Wert lässt sich mit so wenigen Ringen nicht genau ausdrücken. Nimm 5 Ringe."))
    farben = [FARBEN[int(c)] for c in str(ziffern)]
    if exp == -1:
        farben.append("gold")
    elif exp == -2:
        farben.append("silber")
    elif 0 <= exp <= 9:
        farben.append(FARBEN[exp])
    else:
        raise ValueError(_t("Dieser Wert ist für Farbringe zu groß oder zu klein."))
    return farben


# ----------------------------------------------------------------------------------------------------------
# Zahlencodes (Kondensator, SMD-Widerstand, Spule)
# ----------------------------------------------------------------------------------------------------------

_CAP_TOL = {"b": "±0,1 pF", "c": "±0,25 pF", "d": "±0,5 pF", "f": _t("±1 Prozent"), "g": _t("±2 Prozent"), "j": _t("±5 Prozent"),
            "k": _t("±10 Prozent"), "m": _t("±20 Prozent"), "z": _t("-20 bis +80 Prozent")}
_CAP_TOL_PROZENT = {"f": 1.0, "g": 2.0, "j": 5.0, "k": 10.0, "m": 20.0, "z": 80.0}


def _kennbuchstaben(text, einheiten):
    """Zerlegt Schreibweisen wie 4n7, n47, 4u7 oder 47p in einen Wert."""
    m = re.fullmatch(rf"(\d*)([{einheiten}])(\d*)", text)
    if not m:
        return None
    vorn, einheit, hinten = m.groups()
    if not vorn and not hinten:
        return None
    return float((vorn or "0") + "." + (hinten or "0")), einheit


def kondensatorcode(text):
    """Aufdruck eines Kondensators. Liefert (Farad, Toleranztext oder '', Hinweis)."""
    t = text.strip().lower().replace("µ", "u").replace(" ", "")
    if not t:
        raise ValueError(_t("Bitte den Aufdruck eintippen, zum Beispiel 104 oder 4n7."))
    tol = ""
    tolp = None
    if len(t) > 2 and t[-1] == "f" and t[-2] in "pnu":  # 100nF: das F ist die Einheit, keine Toleranz
        t = t[:-1]
    if len(t) > 1 and t[-1] in _CAP_TOL and (t[:-1].replace(",", "").replace(".", "").isdigit()
                                              or t[-2] in "pnu" or t[-2].isdigit()):
        buchstabe, t = t[-1], t[:-1]
        tol, tolp = _CAP_TOL[buchstabe], _CAP_TOL_PROZENT.get(buchstabe)
    t = t.replace(",", ".")
    hinweis = ""
    k = _kennbuchstaben(t, "pnu")
    if k:
        wert, einheit = k
        farad = wert * {"p": 1e-12, "n": 1e-9, "u": 1e-6}[einheit]
        hinweis = _t("Der Buchstabe steht an der Stelle des Kommas (4n7 = 4,7 nF).")
    elif re.fullmatch(r"\d+\.\d+|\d\.|\.\d+", t):
        farad = float(t) * 1e-6
        hinweis = _t("Eine Zahl mit Komma bedeutet Mikrofarad (0,1 = 100 nF).")
    elif re.fullmatch(r"\d{3}", t):
        farad = int(t[:2]) * 10.0 ** int(t[2]) * 1e-12
        hinweis = _t("Die ersten zwei Ziffern sind der Wert, die dritte sagt, wie viele Nullen folgen. Das Ergebnis ist in Pikofarad (pF).")
    elif re.fullmatch(r"\d{1,2}", t):
        farad = int(t) * 1e-12
        hinweis = _t("Eine kurze Zahl ohne Buchstabe ist der Wert in Pikofarad (pF).")
    else:
        raise ValueError(_t("Diesen Aufdruck kenne ich nicht. Beispiele: 104, 473, 4n7, 47p, 0,1."))
    hinweis += _t(" Die Spannung (zum Beispiel 50 V) steht oft nebenan und gehört nicht zum Wert.")
    return farad, tol, hinweis, tolp


_E96 = (100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130, 133, 137, 140, 143, 147, 150, 154, 158, 162, 165,
        169, 174, 178, 182, 187, 191, 196, 200, 205, 210, 215, 221, 226, 232, 237, 243, 249, 255, 261, 267, 274, 280,
        287, 294, 301, 309, 316, 324, 332, 340, 348, 357, 365, 374, 383, 392, 402, 412, 422, 432, 442, 453, 464, 475,
        487, 499, 511, 523, 536, 549, 562, 576, 590, 604, 619, 634, 649, 665, 681, 698, 715, 732, 750, 768, 787, 806,
        825, 845, 866, 887, 909, 931, 953, 976)
_E96_MULT = {"z": 0.001, "y": 0.01, "r": 0.01, "x": 0.1, "s": 0.1, "a": 1.0, "b": 10.0, "h": 10.0, "c": 100.0,
             "d": 1e3, "e": 1e4, "f": 1e5}


def smd_widerstand(text):
    """Aufdruck eines SMD-Widerstands (103, 1002, 4R7, 01C). Liefert (Ohm, Hinweis)."""
    t = text.strip().lower().replace(" ", "")
    if not t:
        raise ValueError(_t("Bitte den Aufdruck eintippen, zum Beispiel 103 oder 4R7."))
    if re.fullmatch(r"0+r?", t):
        return 0.0, _t("Ein Widerstand mit 0 ist eine Drahtbrücke.")
    m = re.fullmatch(r"(\d*)([rkm])(\d*)", t)
    if m and (m.group(1) or m.group(3)):
        vorn, einheit, hinten = m.groups()
        wert = float((vorn or "0") + "." + (hinten or "0")) * {"r": 1.0, "k": 1e3, "m": 1e6}[einheit]
        return wert, _t("Der Buchstabe R, k oder M steht an der Stelle des Kommas (4R7 = 4,7 Ω, 4k7 = 4,7 kΩ).")
    m = re.fullmatch(r"(\d{2})([a-z])", t)
    if m and m.group(2) in _E96_MULT and 1 <= int(m.group(1)) <= 96:
        return _E96[int(m.group(1)) - 1] * _E96_MULT[m.group(2)], (
            _t("Das ist die genaue 1-Prozent-Schreibweise (EIA-96): Die Zahl 01 bis 96 steht für einen festen Wert "
            "aus einer Tabelle, der Buchstabe für den Faktor."))
    if re.fullmatch(r"\d{3}", t):
        return int(t[:2]) * 10.0 ** int(t[2]), _t("Die ersten zwei Ziffern sind der Wert, die dritte sagt, wie viele Nullen folgen.")
    if re.fullmatch(r"\d{4}", t):
        return int(t[:3]) * 10.0 ** int(t[3]), _t("Die ersten drei Ziffern sind der Wert, die vierte sagt, wie viele Nullen folgen.")
    raise ValueError(_t("Diesen Aufdruck kenne ich nicht. Beispiele: 103, 1002, 4R7, 01C."))


def spulencode(text):
    """Aufdruck einer SMD-Spule oder Drossel. Liefert (Henry, Hinweis)."""
    t = text.strip().lower().replace("µ", "u").replace(" ", "")
    if not t:
        raise ValueError(_t("Bitte den Aufdruck eintippen, zum Beispiel 101 oder 4R7."))
    m = re.fullmatch(r"(\d*)r(\d*)", t)
    if m and (m.group(1) or m.group(2)):
        return float((m.group(1) or "0") + "." + (m.group(2) or "0")) * 1e-6, _t("R ist das Komma, die Einheit ist Mikrohenry (4R7 = 4,7 µH).")
    k = _kennbuchstaben(t, "nu")
    if k:
        return k[0] * {"n": 1e-9, "u": 1e-6}[k[1]], _t("Der Buchstabe n oder u steht an der Stelle des Kommas (4n7 = 4,7 nH).")
    if re.fullmatch(r"\d{3}", t):
        return int(t[:2]) * 10.0 ** int(t[2]) * 1e-6, (_t("Die ersten zwei Ziffern sind der Wert, die dritte sagt, wie viele "
                                                        "Nullen folgen, in Mikrohenry (101 = 100 µH)."))
    raise ValueError(_t("Diesen Aufdruck kenne ich nicht. Beispiele: 101, 4R7, 47n."))


# ----------------------------------------------------------------------------------------------------------
# Messung auswerten (Bauteil direkt an PORT 1, nach der Kalibrierung)
# ----------------------------------------------------------------------------------------------------------

Z0 = 50.0
X_MIN, X_MAX = 5.0, 1500.0  # darin ist die Messung an PORT 1 aussagekraeftig


def _z(gamma):
    g = np.asarray(gamma, dtype=complex)
    return Z0 * (1 + g) / (1 - g + 1e-12)


def _guete(z, bereich):
    return bereich & (np.abs(z) >= X_MIN) & (np.abs(z) <= X_MAX)


def pruefe_kondensator(freqs, gamma, aufdruck_f=None, toleranz=20.0):
    """Liefert dict: wert, srf, urteil, stufe (0 gut, 1 Hinweis, 2 defekt), zeilen, hinweise."""
    f = np.asarray(freqs, dtype=float)
    z = _z(gamma)
    x = z.imag
    zeilen, hinweise = [], []
    # Nur die tiefsten Frequenzen zaehlen: dort muss ein Kondensator deutlich kapazitiv sein.
    # Grosse Kondensatoren haben bei HF ohnehin nur wenige Ohm, das ist kein Fehler.
    tief = z[:max(3, len(z) // 50)]
    kurz = float(np.median(np.abs(tief))) < 2.0 and float(np.median(tief.imag)) > -0.5
    erwartet = 1 / (2 * np.pi * f[0] * aufdruck_f) if aufdruck_f else None
    if kurz and (erwartet is None or erwartet < 20):
        return {"wert": None, "srf": None, "stufe": 1,
                "urteil": _t("Wirkt wie ein Kurzschluss: defekt oder zu groß für diese Messung"),
                "zeilen": [(_t("Widerstand bei der tiefsten Frequenz"), f"{float(np.abs(tief[0])):.2f} Ω".replace(".", DEZ))],
                "hinweise": [_t("Große Kondensatoren (etwa ab 1 µF) haben schon bei der tiefsten Messfrequenz fast "
                             "keinen Widerstand und sehen dann aus wie ein Kurzschluss. Mit einem Multimeter "
                             "(Widerstandsmessung) prüfen: Ein guter Kondensator zeigt kurz einen steigenden Wert, "
                             "ein durchgeschlagener bleibt bei fast 0 Ω.")]}
    if kurz:
        return {"wert": None, "srf": None, "stufe": 2, "urteil": _t("Kurzschluss, das Bauteil ist defekt"),
                "zeilen": [(_t("Widerstand bei den tiefsten Frequenzen"), _t("unter 2 Ω"))],
                "hinweise": [_t("Ein Kondensator darf nie wie ein Draht wirken. Entweder ist er durchgeschlagen, "
                             "oder die Anschlüsse berühren sich.")]}
    srf = None
    neg = x < 0
    for i in range(1, len(x)):
        if neg[i - 1] and not neg[i] and x[i] > 0:
            srf = float(f[i - 1] + (f[i] - f[i - 1]) * (-x[i - 1]) / (x[i] - x[i - 1]))
            break
    ok = _guete(z, neg & (f > 0) & ((f < srf * 0.6) if srf else True))
    if ok.sum() >= 3:
        wk = 2 * np.pi * f[ok]
        # Modell: X = w*L - 1/(w*C)  ->  -w*X = 1/C - w^2*L (Gerade, rechnet die Zuleitungsinduktivitaet heraus)
        koef = np.linalg.lstsq(np.column_stack([np.ones(len(wk)), (wk / wk.max()) ** 2]), -wk * x[ok], rcond=None)[0]
        c = float(1.0 / koef[0]) if koef[0] > 0 else float(np.median(-1.0 / (wk * x[ok])))
    else:
        c = None
    if c is None or c < 1.5e-12:
        # kaum Kapazitaet gefunden
        bereich_ok = int(((np.abs(z) >= X_MIN) & (np.abs(z) <= X_MAX)).sum())
        return {"wert": None, "srf": srf, "stufe": 2 if float(np.median(np.abs(z))) > 1500 else 1,
                "urteil": _t("Keine brauchbare Kapazität gemessen") if bereich_ok < 3 else _t("Kein Kondensator erkannt"),
                "zeilen": [], "hinweise": [
                    _t("Entweder ist das Bauteil offen (Anschluss abgerissen, nicht richtig eingesteckt), oder der "
                    "Wert liegt außerhalb dessen, was dieses Messverfahren sauber kann (zu klein: unter etwa "
                    "2 pF, zu groß: über einigen Nanofarad, siehe Grenzen). Probiere es mit kürzeren Anschlüssen "
                    "direkt am Messanschluss.")]}
    stufe, urteil = 0, _t('Kapazität {0}').format(fmt_c(c))
    zeilen.append((_t("Kapazität"), fmt_c(c)))
    if srf:
        zeilen.append((_t("Eigenresonanz"), fmt_f(srf)))
        zeilen.append((_t("Als Kondensator brauchbar bis etwa"), fmt_f(srf * 0.5)))
        hinweise.append(_t('Oberhalb der Eigenresonanz ({0}) wirkt der Kondensator wie eine Spule und hilft dann nicht mehr beim Entstören oder Abblocken.').format(fmt_f(srf)))
    else:
        zeilen.append((_t("Eigenresonanz"), _t('über {0}').format(fmt_f(float(f[-1])))))
        hinweise.append(_t("Bis zum Ende des Messbereichs hat der Kondensator keine Eigenresonanz gezeigt. Für höhere "
                        "Frequenzen den Messbereich erweitern."))
    ziel = 145e6
    if srf:
        hinweise.append(_t("Für das 2-m-Band (145 MHz) ") + (_t("taugt er.") if srf * 0.5 >= ziel else _t("taugt er nicht."))
                        + _t(" Für 27 MHz (CB) ") + (_t("taugt er.") if srf * 0.5 >= 27e6 else _t("taugt er nicht.")))
    if aufdruck_f:
        abw = (c / aufdruck_f - 1) * 100
        zeilen.append((_t("Aufdruck"), fmt_c(aufdruck_f)))
        zeilen.append((_t("Abweichung"), _abw_text(abw)))
        if abs(abw) > toleranz * 1.5:
            stufe, urteil = 2, _t('Kapazität {0}: weicht stark vom Aufdruck ab, wahrscheinlich defekt').format(fmt_c(c))
        elif abs(abw) > toleranz:
            stufe, urteil = 1, _t('Kapazität {0}: knapp außerhalb der Toleranz').format(fmt_c(c))
        else:
            urteil = _t('Kapazität {0}: passt zum Aufdruck').format(fmt_c(c))
    return {"wert": c, "srf": srf, "stufe": stufe, "urteil": urteil, "zeilen": zeilen, "hinweise": hinweise}


def pruefe_spule(freqs, gamma, aufdruck_h=None, toleranz=20.0):
    f = np.asarray(freqs, dtype=float)
    z = _z(gamma)
    x = z.imag
    zeilen, hinweise = [], []
    pos = x > 0
    srf = None
    for i in range(1, len(x)):
        if pos[i - 1] and not pos[i] and x[i] < 0:
            srf = float(f[i - 1] + (f[i] - f[i - 1]) * x[i - 1] / (x[i - 1] - x[i]))
            break
    ok = _guete(z, pos & ((f < srf * 0.5) if srf else True))
    if ok.sum() < 3:
        return {"wert": None, "srf": srf, "stufe": 1, "urteil": _t("Keine brauchbare Induktivität gemessen"),
                "zeilen": [], "hinweise": [
                    _t("Entweder ist die Spule zu klein (unter etwa 20 nH) oder zu groß (viele Millihenry) für diesen "
                    "Messbereich, oder sie ist offen. Eine fast verschwindende Spule kann auch ein Kurzschluss "
                    "oder ein einfacher Draht sein.")]}
    wk = 2 * np.pi * f[ok]
    # Modell: X = w*L / (1 - w^2*L*Cp)  ->  w/X = 1/L - w^2*Cp (Gerade, rechnet die Eigenkapazitaet heraus)
    koef = np.linalg.lstsq(np.column_stack([np.ones(len(wk)), (wk / wk.max()) ** 2]), wk / x[ok], rcond=None)[0]
    ind = float(1.0 / koef[0]) if koef[0] > 0 else float(np.median(x[ok] / wk))
    guete = float(np.median(x[ok] / np.maximum(z.real[ok], 1e-3)))
    stufe, urteil = 0, _t('Induktivität {0}').format(fmt_l(ind))
    zeilen.append((_t("Induktivität"), fmt_l(ind)))
    zeilen.append((_t("Güte (Q) im Messbereich"),
                   _zahl(guete, 2) if guete <= 300 else _t("über 300 (der Verlustwiderstand ist zu klein, um ihn genau zu messen)")))
    if srf:
        zeilen.append((_t("Eigenresonanz"), fmt_f(srf)))
        zeilen.append((_t("Als Spule brauchbar bis etwa"), fmt_f(srf * 0.5)))
        hinweise.append(_t('Oberhalb der Eigenresonanz ({0}) wirkt die Spule wie ein Kondensator.').format(fmt_f(srf)))
    else:
        zeilen.append((_t("Eigenresonanz"), _t('über {0}').format(fmt_f(float(f[-1])))))
    if guete < 5:
        hinweise.append(_t("Die Güte ist niedrig (Q unter 5). Für Schwingkreise und Filter ist die Spule dann ungünstig, "
                        "als Drossel zum Bremsen von Störungen ist das dagegen in Ordnung."))
    if aufdruck_h:
        abw = (ind / aufdruck_h - 1) * 100
        zeilen.append((_t("Aufdruck"), fmt_l(aufdruck_h)))
        zeilen.append((_t("Abweichung"), _abw_text(abw)))
        if abs(abw) > toleranz * 1.5:
            stufe, urteil = 2, _t('Induktivität {0}: weicht stark vom Aufdruck ab').format(fmt_l(ind))
        elif abs(abw) > toleranz:
            stufe, urteil = 1, _t('Induktivität {0}: knapp außerhalb der Toleranz').format(fmt_l(ind))
        else:
            urteil = _t('Induktivität {0}: passt zum Aufdruck').format(fmt_l(ind))
    return {"wert": ind, "srf": srf, "stufe": stufe, "urteil": urteil, "zeilen": zeilen, "hinweise": hinweise}


def pruefe_widerstand(freqs, gamma, aufdruck_r=None, toleranz=5.0):
    f = np.asarray(freqs, dtype=float)
    z = _z(gamma)
    ok = f <= 30e6
    if ok.sum() < 3:
        ok = np.ones(len(f), dtype=bool)
    r = float(np.median(z.real[ok]))
    # Bei den tiefsten Frequenzen muss jeder Widerstand rein ohmsch sein. Ist dort schon ein deutlicher Blindanteil
    # da, passt die Kalibrierung nicht zum Aufbau (oder der Aufbau hat sich geaendert): dann keinen Wert nennen.
    tief = np.argsort(f)[:3]
    if float(np.median(np.abs(z.imag[tief]))) > 0.2 * max(float(np.median(z.real[tief])), 1.0):
        return {"wert": None, "srf": None, "stufe": 2, "urteil": _t("Messung unplausibel"),
                "zeilen": [], "hinweise": [_t("Schon bei der tiefsten Frequenz zeigt das Gerät einen Blindanteil, den ein "
                                              "Widerstand dort nicht hat. Die Kalibrierung passt nicht zu diesem Aufbau. "
                                              "Prüfe, ob das Bauteil genau an der Stelle sitzt, an der du kalibriert hast, "
                                              "und kalibriere den Messplatz noch einmal. Bleibt es so: Gerät aus- und "
                                              "wieder einschalten und neu kalibrieren.")]}
    zeilen = [(_t("Widerstand"), fmt_r(r))]
    hinweise = []
    stufe, urteil = 0, _t('Widerstand {0}').format(fmt_r(r))
    if r < 2:
        return {"wert": r, "srf": None, "stufe": 1, "urteil": _t("Praktisch ein Kurzschluss (unter 2 Ω)"),
                "zeilen": zeilen, "hinweise": [_t("Sehr kleine Widerstände kann dieses Verfahren nicht genau messen. "
                                                "Nimm ein Multimeter.")]}
    if r < 5 or r > 500:
        stufe = 1
        hinweise.append(_t("Messwert unsicher: Ein Messgerät mit 50 Ω ist genau, wenn der Widerstand zwischen etwa 5 Ω "
                        "und 500 Ω liegt. Ein Multimeter ist hier besser."))
    schlecht = np.abs(z.imag) > 0.1 * max(r, 1.0)
    # Einzelne Ausreisser und die allertiefsten Frequenzen (dort ist jede Kalibrierung ungenau) zaehlen nicht:
    # gemeint ist der Bereich, ab dem der Blindanteil dauerhaft da ist (mindestens zwei Messpunkte hintereinander).
    if (f >= 3e6).any():
        schlecht = schlecht & (f >= 3e6)
    if len(schlecht) > 2:
        schlecht = schlecht & np.append(schlecht[1:], schlecht[-1])
    if schlecht.any():
        fx = float(f[np.argmax(schlecht)])
        zeilen.append((_t("Bleibt ein reiner Widerstand bis etwa"), fmt_f(fx)))
        hinweise.append(_t("Darüber kommt ein Blindanteil dazu (Drahtwiderstände wirken wie Spulen). Für Hochfrequenz "
                        "nimm Kohleschicht- oder Metallschichtwiderstände mit kurzen Anschlüssen."))
    else:
        zeilen.append((_t("Bleibt ein reiner Widerstand bis"), _t('mindestens {0}').format(fmt_f(float(f[-1])))))
    if aufdruck_r:
        abw = (r / aufdruck_r - 1) * 100
        zeilen.append((_t("Aufdruck"), fmt_r(aufdruck_r)))
        zeilen.append((_t("Abweichung"), _abw_text(abw)))
        if abs(abw) > toleranz * 2:
            stufe, urteil = 2, _t('Widerstand {0}: weicht stark vom Aufdruck ab, wahrscheinlich defekt').format(fmt_r(r))
        elif abs(abw) > toleranz:
            stufe, urteil = max(stufe, 1), _t('Widerstand {0}: knapp außerhalb der Toleranz').format(fmt_r(r))
        else:
            urteil = _t('Widerstand {0}: passt zum Aufdruck').format(fmt_r(r))
    return {"wert": r, "srf": None, "stufe": stufe, "urteil": urteil, "zeilen": zeilen, "hinweise": hinweise}


# ----------------------------------------------------------------------------------------------------------
# Bauteil-Bibliothek: gemessene Teile mit Namen merken (Datei bauteile.json im Datenordner)
# ----------------------------------------------------------------------------------------------------------

ARTEN = {"c": _t("Kondensator"), "l": _t("Spule"), "r": _t("Widerstand")}


def _lib_pfad():
    from . import core
    return core.data_dir() / "bauteile.json"


def bibliothek():
    import json
    try:
        eintraege = json.loads(_lib_pfad().read_text(encoding="utf-8"))
        return [e for e in eintraege if isinstance(e, dict) and e.get("name") and e.get("art") in ARTEN]
    except (OSError, ValueError, TypeError):
        return []


def merken(name, art, ergebnis, aufdruck=""):
    """Eintrag speichern. Gleicher Name wird ersetzt. Liefert die neue Liste."""
    import json
    import time
    name = name.strip()
    if not name:
        raise ValueError(_t("Bitte einen Namen eintippen, zum Beispiel „Kondensator rot 104“."))
    if art not in ARTEN or ergebnis is None or ergebnis.get("wert") is None:
        raise ValueError(_t("Es gibt noch keinen Messwert zum Speichern."))
    eintrag = {"name": name[:80], "art": art, "wert": float(ergebnis["wert"]),
               "srf": float(ergebnis["srf"]) if ergebnis.get("srf") else None,
               "aufdruck": aufdruck.strip()[:30], "urteil": ergebnis.get("urteil", ""),
               "datum": time.strftime("%d.%m.%Y")}
    liste = [e for e in bibliothek() if e["name"].lower() != name.lower()] + [eintrag]
    pfad = _lib_pfad()
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    return liste


def vergessen(name):
    import json
    liste = [e for e in bibliothek() if e["name"] != name]
    pfad = _lib_pfad()
    pfad.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    return liste


def eintrag_text(e):
    wert = {"c": fmt_c, "l": fmt_l, "r": fmt_r}[e["art"]](e["wert"])
    text = f"{e['name']}  –  {ARTEN[e['art']]} {wert}"
    if e.get("srf"):
        text += _t(', Eigenresonanz {0}').format(fmt_f(e['srf']))
    if e.get("aufdruck"):
        text += _t(', Aufdruck {0}').format(e['aufdruck'])
    return text + f"  ({e.get('datum', '')})"
