"""Automatische Auswertungen wie im Original, mit Ergebnis in ganzen Saetzen."""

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
        kind = "Reihenresonanz (niederohmig)" if x[i + 1] > x[i] else "Parallelresonanz (hochohmig)"
        lines.append(f"{fmt_freq(fr)}: {kind}, {num(float(r))} Ω, SWR {core.swr_text(float(core.swr(a[i])))}")
        marks.append(fr)
    return lines or ["Keine Stelle gefunden, an der der Blindanteil durch null geht."], marks


def swr_ranges(f, a, b, limit):
    s = core.swr(a)
    lines, marks = [], []
    for i, j in _regions(s <= limit):
        m = i + int(np.argmin(s[i:j + 1]))
        lines.append(f"{fmt_freq(f[i])} bis {fmt_freq(f[j])} ({num((f[j] - f[i]) / 1e3, 0)} kHz), "
                     f"bestes SWR {num(float(s[m]), 2)} bei {fmt_freq(f[m])}")
        marks.append(f[m])
    return lines or [f"Nirgends liegt das SWR unter {num(limit, 1)}."], marks


def peaks(f, a, b, limit, use21=False):
    y = _db(b) if use21 else core.swr(a)
    y = y if use21 else -y  # beim SWR sind die Taeler interessant
    found = [i for i in range(1, len(y) - 1) if y[i] >= y[i - 1] and y[i] > y[i + 1]]
    found = sorted(found, key=lambda i: -y[i])[:8]
    if use21:
        lines = [f"{fmt_freq(f[i])}: {num(float(y[i]), 2)} dB" for i in sorted(found)]
    else:
        lines = [f"{fmt_freq(f[i])}: SWR {core.swr_text(float(-y[i]))}" for i in sorted(found)]
    return lines or ["Keine ausgeprägten Spitzen."], [f[i] for i in sorted(found)]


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
    lines = [f"Höchster Durchgang {num(top, 2)} dB bei {fmt_freq(f[peak])} "
             f"(Einfügedämpfung {num(-top, 2)} dB)."]
    marks = [f[peak]]
    sides = {"bandpass": (-1, 1), "tiefpass": (1,), "hochpass": (-1,)}[kind]
    edges = {}
    for side in sides:
        name = "Oben" if side > 0 else "Unten"
        e3 = _edge(f, db, peak, side, top - 3)
        if e3 is None:
            lines.append(f"{name}: keine Grenze im Messbereich. Breiter messen.")
            continue
        fe = core.kreuzung(f, db, e3 - side, e3, top - 3) if e3 != peak else float(f[e3])
        edges[side] = fe
        marks.append(fe)
        lines.append(f"{name}: Grenzfrequenz (−3 dB) {fmt_freq(fe)}")
        for level in (6, 60):
            e = _edge(f, db, peak, side, top - level)
            if e is not None:
                lines.append(f"{name}: −{level} dB bei {fmt_freq(f[e])}")
        slope = _slope(f, db, e3, _edge(f, db, e3, side, top - 23))
        if slope:
            lines.append(f"{name}: Flankensteilheit {num(float(slope))} dB je Oktave "
                         f"({num(float(slope * 3.32))} dB je Dekade)")
    if len(edges) == 2:
        bw = edges[1] - edges[-1]
        mid = np.sqrt(edges[1] * edges[-1])
        lines.append(f"Bandbreite {fmt_freq(bw)}, Mitte {fmt_freq(mid)}, Güte {num(float(mid / bw), 1)}")
    return lines, marks


def bandstop(f, a, b, limit):
    db = _db(b)
    low = int(np.argmin(db))
    ref = float(np.percentile(db, 95))
    lines = [f"Tiefste Stelle {num(float(db[low]), 1)} dB bei {fmt_freq(f[low])} "
             f"(Sperrtiefe {num(ref - float(db[low]), 1)} dB)."]
    marks = [f[low]]
    for r in _regions(db <= ref - 3):
        if r[0] <= low <= r[1]:
            lines.append(f"Gesperrt (−3 dB) von {fmt_freq(f[r[0]])} bis {fmt_freq(f[r[1]])}")
            marks += [f[r[0]], f[r[1]]]
    return lines, marks


def component(f, a, b, limit):
    z = core.impedance(a)
    i = len(f) // 2
    x = z.imag[i]
    w = 2 * np.pi * f[i]
    if abs(x) < 0.2 * abs(z.real[i]):
        what = f"Widerstand von etwa {num(float(z.real[i]), 1)} Ω"
    elif x > 0:
        what = f"Spule mit etwa {num(float(x / w * 1e9), 1)} nH, Verlustwiderstand {num(float(z.real[i]), 2)} Ω"
    else:
        what = f"Kondensator mit etwa {num(float(-1 / (w * x) * 1e12), 1)} pF, Verlustwiderstand {num(float(z.real[i]), 2)} Ω"
    lines = [f"Bei {fmt_freq(f[i])} verhält sich das Teil wie: {what}."]
    cross = np.where(np.sign(z.imag[:-1]) != np.sign(z.imag[1:]))[0]
    if len(cross):
        lines.append(f"Eigenresonanz bei {fmt_freq(f[cross[0]])}. Darüber verhält sich das Bauteil anders.")
    return lines, [f[i]]


def magloop(f, a, b, limit):
    s = core.swr(a)
    m = int(np.argmin(s))
    for r in _regions(s <= 2.62):
        if r[0] <= m <= r[1] and r[0] > 0 and r[1] < len(f) - 1:
            bw = f[r[1]] - f[r[0]]
            return [f"Resonanz bei {fmt_freq(f[m])}, SWR {num(float(s[m]), 2)}",
                    f"Bandbreite (SWR 2,62) {num(bw / 1e3, 1)} kHz, Güte {num(float(f[m] / bw), 0)}"], [f[m]]
    return ["Die Resonanz liegt am Rand oder ist zu flach. Enger um die Delle herum messen."], [f[m]]


def endfed(f, a, b, limit):
    """Hochohmige Resonanzen (endgespeiste Antennen): Maxima des Wirkanteils ueber 500 Ohm."""
    with np.errstate(all="ignore"):
        r = (50 * (1 + a) / (1 - a)).real
    r = np.nan_to_num(r)
    idx = [i for i in range(1, len(r) - 1) if r[i] >= 500 and r[i] >= r[i - 1] and r[i] > r[i + 1]]
    if not idx:
        return ["Keine hochohmige Resonanz (Wirkanteil ueber 500 Ω) in diesem Bereich.".replace("ueber", "über")], []
    lines = [f"{core.fmt_freq(f[i])}: {core.num(float(r[i]), 0)} Ω, Wellenlänge "
             f"{core.num(core.C0 / f[i], 2)} m, Übertrager grob geschätzt 1 : {core.num(float(r[i]) / 50, 0)}" for i in idx]
    lines.append("Nur eine Schätzung: Kabel und Bezugsebene verändern den Wert. Vor dem Bau am fertigen Aufbau "
                 "gegenmessen.")
    return lines, [f[i] for i in idx]


ALL = {
    "Endgespeiste Antenne (hochohmig)": (endfed, "Sucht Resonanzen mit sehr hoher Impedanz, wie sie "
                                         "endgespeiste Drahtantennen haben, und nennt das passende "
                                         "Übertragerverhältnis."),
    "Resonanzen finden": (resonances, "Sucht alle Frequenzen, bei denen der Blindanteil null ist. Auch für "
                          "endgespeiste Antennen mit mehreren Resonanzen."),
    "Bereiche mit gutem SWR": (swr_ranges, "Listet alle Abschnitte, in denen das SWR unter der Grenze liegt."),
    "Spitzen beim SWR": (peaks, "Die besten Stellen der SWR-Kurve."),
    "Spitzen beim Durchgang": (lambda f, a, b, v: peaks(f, a, b, v, True), "Die höchsten Stellen des Durchgangs."),
    "Bandpass auswerten": (lambda f, a, b, v: passband(f, a, b, "bandpass"), "Grenzfrequenzen, Bandbreite, Güte "
                           "und Flankensteilheit eines Filters, das nur einen Bereich durchlässt."),
    "Tiefpass auswerten": (lambda f, a, b, v: passband(f, a, b, "tiefpass"), "Für Filter, die tiefe Frequenzen "
                           "durchlassen, zum Beispiel gegen Oberwellen."),
    "Hochpass auswerten": (lambda f, a, b, v: passband(f, a, b, "hochpass"), "Für Filter, die hohe Frequenzen "
                           "durchlassen."),
    "Bandsperre auswerten": (bandstop, "Für Saugkreise und Sperrfilter."),
    "Bauteil bestimmen": (component, "Teil zwischen Innenleiter und Masse an PORT 1: Was ist es und wie groß?"),
    "Magnetantenne (Güte)": (magloop, "Bandbreite und Güte einer magnetischen Ringantenne."),
}
