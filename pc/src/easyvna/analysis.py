"""Automatische Auswertungen wie im Original, mit Ergebnis in ganzen Saetzen."""
from .i18n import _t

import numpy as np

from . import core
from .core import fmt_freq, num


def _db(z):
    return 20 * np.log10(np.maximum(np.abs(z), 1e-6))


def _regions(mask):
    out, start = [], None
    for i, m in enumerate(mask):
        if m and start is None:
            start = i
        if not m and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def resonances(f, a, b, limit):
    z = core.impedance(a)
    x = z.imag
    lines, marks = [], []
    for i in np.where(np.sign(x[:-1]) != np.sign(x[1:]))[0]:
        k = x[i] / (x[i] - x[i + 1]) if x[i] != x[i + 1] else 0
        fr = f[i] + k * (f[i + 1] - f[i])
        r = z.real[i] + k * (z.real[i + 1] - z.real[i])
        kind = _t("Reihenresonanz (niederohmig)") if x[i + 1] > x[i] else _t("Parallelresonanz (hochohmig)")
        lines.append(_t('{0}: {1}, {2} Ω, SWR {3}').format(fmt_freq(fr), kind, num(float(r)), core.swr_text(float(core.swr(a[i])))))
        marks.append(fr)
    return lines or [_t("Keine Stelle gefunden, an der der Blindanteil durch null geht.")], marks


def swr_ranges(f, a, b, limit):
    s = core.swr(a)
    lines, marks = [], []
    for i, j in _regions(s <= limit):
        m = i + int(np.argmin(s[i:j + 1]))
        lines.append(_t('{0} bis {1} ({2} kHz), bestes SWR {3} bei {4}').format(fmt_freq(f[i]), fmt_freq(f[j]), num((f[j] - f[i]) / 1e3, 0), num(float(s[m]), 2), fmt_freq(f[m])))
        marks.append(f[m])
    return lines or [_t('Nirgends liegt das SWR unter {0}.').format(num(limit, 1))], marks


def peaks(f, a, b, limit, use21=False):
    y = _db(b) if use21 else core.swr(a)
    y = y if use21 else -y  # beim SWR sind die Taeler interessant
    found = [i for i in range(1, len(y) - 1) if y[i] >= y[i - 1] and y[i] > y[i + 1]]
    found = sorted(found, key=lambda i: -y[i])[:8]
    if use21:
        lines = [f"{fmt_freq(f[i])}: {num(float(y[i]), 2)} dB" for i in sorted(found)]
    else:
        lines = [_t('{0}: SWR {1}').format(fmt_freq(f[i]), core.swr_text(float(-y[i]))) for i in sorted(found)]
    return lines or [_t("Keine ausgeprägten Spitzen.")], [f[i] for i in sorted(found)]


def _edge(f, db, start, step, level):
    i = start
    while 0 <= i < len(db):
        if db[i] <= level:
            return i
        i += step
    return None


def _slope(f, db, i, j):
    if i is None or j is None or i == j:
        return None
    octaves = abs(np.log2(f[j] / f[i]))
    return abs(db[j] - db[i]) / octaves


def passband(f, a, b, kind):
    db = _db(b)
    peak = int(np.argmax(db))
    top = float(db[peak])
    lines = [_t('Höchster Durchgang {0} dB bei {1} (Einfügedämpfung {2} dB).').format(num(top, 2), fmt_freq(f[peak]), num(-top, 2))]
    marks = [f[peak]]
    sides = {"bandpass": (-1, 1), "tiefpass": (1,), "hochpass": (-1,)}[kind]
    edges = {}
    for side in sides:
        name = _t("Oben") if side > 0 else _t("Unten")
        e3 = _edge(f, db, peak, side, top - 3)
        if e3 is None:
            lines.append(_t('{0}: keine Grenze im Messbereich. Breiter messen.').format(name))
            continue
        fe = core.kreuzung(f, db, e3 - side, e3, top - 3) if e3 != peak else float(f[e3])
        edges[side] = fe
        marks.append(fe)
        lines.append(_t('{0}: Grenzfrequenz (−3 dB) {1}').format(name, fmt_freq(fe)))
        for level in (6, 60):
            e = _edge(f, db, peak, side, top - level)
            if e is not None:
                lines.append(_t('{0}: −{1} dB bei {2}').format(name, level, fmt_freq(f[e])))
        slope = _slope(f, db, e3, _edge(f, db, e3, side, top - 23))
        if slope:
            lines.append(_t('{0}: Flankensteilheit {1} dB je Oktave ({2} dB je Dekade)').format(name, num(float(slope)), num(float(slope * 3.32))))
    if len(edges) == 2:
        bw = edges[1] - edges[-1]
        mid = np.sqrt(edges[1] * edges[-1])
        lines.append(_t('Bandbreite {0}, Mitte {1}, Güte {2}').format(fmt_freq(bw), fmt_freq(mid), num(float(mid / bw), 1)))
    return lines, marks


def bandstop(f, a, b, limit):
    db = _db(b)
    low = int(np.argmin(db))
    ref = float(np.percentile(db, 95))
    lines = [_t('Tiefste Stelle {0} dB bei {1} (Sperrtiefe {2} dB).').format(num(float(db[low]), 1), fmt_freq(f[low]), num(ref - float(db[low]), 1))]
    marks = [f[low]]
    for r in _regions(db <= ref - 3):
        if r[0] <= low <= r[1]:
            lines.append(_t('Gesperrt (−3 dB) von {0} bis {1}').format(fmt_freq(f[r[0]]), fmt_freq(f[r[1]])))
            marks += [f[r[0]], f[r[1]]]
    return lines, marks


def component(f, a, b, limit):
    z = core.impedance(a)
    i = len(f) // 2
    x = z.imag[i]
    w = 2 * np.pi * f[i]
    if abs(x) < 0.2 * abs(z.real[i]):
        what = _t('Widerstand von etwa {0} Ω').format(num(float(z.real[i]), 1))
    elif x > 0:
        what = _t('Spule mit etwa {0} nH, Verlustwiderstand {1} Ω').format(num(float(x / w * 1e9), 1), num(float(z.real[i]), 2))
    else:
        what = _t('Kondensator mit etwa {0} pF, Verlustwiderstand {1} Ω').format(num(float(-1 / (w * x) * 1e12), 1), num(float(z.real[i]), 2))
    lines = [_t('Bei {0} verhält sich das Teil wie: {1}.').format(fmt_freq(f[i]), what)]
    cross = np.where(np.sign(z.imag[:-1]) != np.sign(z.imag[1:]))[0]
    if len(cross):
        lines.append(_t('Eigenresonanz bei {0}. Darüber verhält sich das Bauteil anders.').format(fmt_freq(f[cross[0]])))
    return lines, [f[i]]


def magloop(f, a, b, limit):
    s = core.swr(a)
    m = int(np.argmin(s))
    for r in _regions(s <= 2.62):
        if r[0] <= m <= r[1] and r[0] > 0 and r[1] < len(f) - 1:
            bw = f[r[1]] - f[r[0]]
            return [_t('Resonanz bei {0}, SWR {1}').format(fmt_freq(f[m]), num(float(s[m]), 2)),
                    _t('Bandbreite (SWR 2,62) {0} kHz, Güte {1}').format(num(bw / 1e3, 1), num(float(f[m] / bw), 0))], [f[m]]
    return [_t("Die Resonanz liegt am Rand oder ist zu flach. Enger um die Delle herum messen.")], [f[m]]


def endfed(f, a, b, limit):
    """Hochohmige Resonanzen (endgespeiste Antennen): Maxima des Wirkanteils ueber 500 Ohm."""
    with np.errstate(all="ignore"):
        r = (50 * (1 + a) / (1 - a)).real
    r = np.nan_to_num(r)
    idx = [i for i in range(1, len(r) - 1) if r[i] >= 500 and r[i] >= r[i - 1] and r[i] > r[i + 1]]
    if not idx:
        return [_t("Keine hochohmige Resonanz (Wirkanteil über 500 Ω) in diesem Bereich.").replace("ueber", "über")], []
    lines = [_t('{0}: {1} Ω, Wellenlänge {2} m, Übertrager grob geschätzt 1 : {3}').format(core.fmt_freq(f[i]), core.num(float(r[i]), 0), core.num(core.C0 / f[i], 2), core.num(float(r[i]) / 50, 0)) for i in idx]
    lines.append(_t("Nur eine Schätzung: Kabel und Bezugsebene verändern den Wert. Vor dem Bau am fertigen Aufbau "
                 "gegenmessen."))
    return lines, [f[i] for i in idx]


ALL = {
    _t("Endgespeiste Antenne (hochohmig)"): (endfed, _t("Sucht Resonanzen mit sehr hoher Impedanz, wie sie "
                                         "endgespeiste Drahtantennen haben, und nennt das passende "
                                         "Übertragerverhältnis.")),
    _t("Resonanzen finden"): (resonances, _t("Sucht alle Frequenzen, bei denen der Blindanteil null ist. Auch für "
                          "endgespeiste Antennen mit mehreren Resonanzen.")),
    _t("Bereiche mit gutem SWR"): (swr_ranges, _t("Listet alle Abschnitte, in denen das SWR unter der Grenze liegt.")),
    _t("Spitzen beim SWR"): (peaks, _t("Die besten Stellen der SWR-Kurve.")),
    _t("Spitzen beim Durchgang"): (lambda f, a, b, v: peaks(f, a, b, v, True), _t("Die höchsten Stellen des Durchgangs.")),
    _t("Bandpass auswerten"): (lambda f, a, b, v: passband(f, a, b, "bandpass"), _t("Grenzfrequenzen, Bandbreite, Güte "
                           "und Flankensteilheit eines Filters, das nur einen Bereich durchlässt.")),
    _t("Tiefpass auswerten"): (lambda f, a, b, v: passband(f, a, b, "tiefpass"), _t("Für Filter, die tiefe Frequenzen "
                           "durchlassen, zum Beispiel gegen Oberwellen.")),
    _t("Hochpass auswerten"): (lambda f, a, b, v: passband(f, a, b, "hochpass"), _t("Für Filter, die hohe Frequenzen "
                           "durchlassen.")),
    _t("Bandsperre auswerten"): (bandstop, _t("Für Saugkreise und Sperrfilter.")),
    _t("Bauteil bestimmen"): (component, _t("Teil zwischen Innenleiter und Masse an PORT 1: Was ist es und wie groß?")),
    _t("Magnetantenne (Güte)"): (magloop, _t("Bandbreite und Güte einer magnetischen Ringantenne.")),
}
