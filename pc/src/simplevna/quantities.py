"""Alle Messgroessen mit Rechenweg und Erklaerung in einfacher Sprache."""
from .i18n import _t

import numpy as np

from . import core
from .theme import T


def rl_zeigen(db):
    """Rueckflussdaempfung so, wie der Benutzer sie sehen will: 26 dB oder -26 dB (dieselbe Messung)."""
    return -db if T.rl_minus else db

MU0 = 4e-7 * np.pi


class Ctx:
    """Zusatzangaben, die manche Groessen brauchen."""

    vf = 0.66          # Verkuerzungsfaktor fuer die Zeitbereichsmessung
    window = 6.0       # Kaiser-Fenster
    core_le = 50.0     # mm, mittlere Weglaenge des Ringkerns
    core_ae = 40.0     # mm², Querschnitt
    turns = 1          # Windungen


def _db(z):
    return 20 * np.log10(np.maximum(np.abs(z), 1e-6))


def _deg(z):
    return np.degrees(np.angle(z))


def _delay(f, z):
    return -np.gradient(np.unwrap(np.angle(z)), f) / (2 * np.pi) * 1e9


def _z(g):
    return core.impedance(g)


def _w(f):
    return 2 * np.pi * f


def _lc(x, f):
    """Blindwiderstand als Spule (nH) bzw. Kondensator (pF); das jeweils andere bleibt leer."""
    l = np.where(x > 0, x / _w(f) * 1e9, np.nan)
    c = np.where(x < 0, -1 / (_w(f) * np.where(x == 0, 1e-12, x)) * 1e12, np.nan)
    return l, c


def _parallel(g):
    y = 1 / np.where(np.abs(_z(g)) < 1e-9, 1e-9, _z(g))
    rp = 1 / np.where(np.abs(y.real) < 1e-12, 1e-12, y.real)
    xp = -1 / np.where(np.abs(y.imag) < 1e-12, 1e-12, y.imag)
    return rp, xp


def _zser(s21):
    return 100 * (1 - s21) / np.where(np.abs(s21) < 1e-6, 1e-6, s21)


def _zshunt(s21):
    d = 1 - s21
    return 25 * s21 / np.where(np.abs(d) < 1e-6, 1e-6, d)


def _mu(f, g, c, part):
    z = _z(g)
    k = (c.core_le * 1e-3) / (MU0 * c.turns ** 2 * c.core_ae * 1e-6 * _w(f))
    return (z.imag if part == 1 else z.real) * k


def tdr(f, g, c, mode):
    """mode: 'impuls' oder 'impedanz'. Verlangt Punkte bei ganzzahligen Vielfachen des Abstands."""
    if len(f) < 2:
        return None
    df = f[1] - f[0]
    n = len(f)
    if df <= 0 or np.ptp(np.diff(f)) > max(2.0, 0.01 * df):  # ungleichmaessiges (z. B. logarithmisches) Raster
        return None
    first = int(round(f[0] / df))
    if mode == "impuls":
        dist, h = core.tdr(f, g, c.vf)
        return dist, h * 100
    if first != 1:
        return None
    nfft = 1
    while nfft < 8 * n:
        nfft *= 2
    spec = np.zeros(nfft // 2 + 1, complex)
    win = np.kaiser(2 * n + 1, c.window)[n + 1:]
    spec[1:n + 1] = g * win
    spec[0] = g[0].real
    h = np.fft.irfft(spec, nfft)
    h = np.roll(h, nfft // 8)
    step = np.cumsum(h)[nfft // 8:]
    rho = np.clip(step[: nfft // 2], -0.98, 0.98)
    dist = np.arange(len(rho)) / (nfft * df) * core.C0 * c.vf / 2
    return dist, 50 * (1 + rho) / (1 - rho)


# Schluessel: (Name, Einheit, Art, braucht S21, Rechenweg, Erklaerung)
Q = {}


def add(key, name, unit, fn, text, kind="xy", s21=False):
    Q[key] = (name, unit, kind, s21, fn, text)


def one(label, fn):
    return lambda f, a, b, c: [(label, fn(f, a, b, c))]


add("swr", _t("SWR (Stehwellenverhältnis)"), "SWR", one("SWR", lambda f, a, b, c: core.swr(a)),
    _t("Zeigt, wie gut die Antenne zum Funkgerät passt. 1 bedeutet: alles geht in die Antenne. Bis 2 ist gut. "
    "Ab 3 kommt ein Viertel der Leistung zurück und viele Funkgeräte regeln die Sendeleistung herunter. "
    "Gesucht ist die tiefste Stelle der Kurve: dort arbeitet die Antenne am besten."))
add("rl", _t("Rückflussdämpfung"), _t("Dezibel"), one(_t("Rückflussdämpfung"), lambda f, a, b, c: rl_zeigen(-_db(a))),
    _t("Dieselbe Aussage wie das SWR, nur anders gezählt: Um wie viel schwächer ist das zurückkommende Signal "
    "als das hingeschickte? Größer ist besser. 10 Dezibel entsprechen etwa SWR 2, 20 Dezibel etwa SWR 1,2. "
    "Dezibel ist ein Vergleichsmaß: je 10 Dezibel bedeuten den Faktor 10 bei der Leistung."))
add("gamma", _t("Reflexionsfaktor (Betrag)"), _t("0 bis 1"), one("|Γ|", lambda f, a, b, c: np.abs(a)),
    _t("Der Anteil der Spannung, der zurückkommt. 0 heißt nichts, 1 heißt alles. Das Quadrat davon ist der "
    "Anteil der Leistung."))
add("s11ph", _t("Phase an PORT 1"), _t("Grad"), one(_t("Phase"), lambda f, a, b, c: _deg(a)),
    _t("Wie weit die zurückkommende Welle gegenüber der hingeschickten verschoben ist. Ein voller Kreis sind "
    "360 Grad. Die Sprünge von +180 auf −180 sind normal. Ein langes Kabel lässt die Phase sehr schnell drehen."))
add("s11uw", _t("Phase an PORT 1, fortlaufend"), _t("Grad"),
    one(_t("Phase"), lambda f, a, b, c: np.degrees(np.unwrap(np.angle(a)))),
    _t("Wie die Phase, aber ohne die Sprünge. So sieht man, wie stark sie sich insgesamt dreht."))
add("s11gd", _t("Gruppenlaufzeit an PORT 1"), _t("Nanosekunden"), one(_t("Laufzeit"), lambda f, a, b, c: _delay(f, a)),
    _t("Wie lange das Signal unterwegs ist, bis es zurückkommt. Eine Nanosekunde ist eine milliardstel Sekunde; "
    "in einem Koaxkabel sind das hin und zurück etwa 10 Zentimeter Kabel."))
add("z", _t("Impedanz: Wirk- und Blindanteil"), _t("Ohm"),
    lambda f, a, b, c: [(_t("Wirkanteil R"), _z(a).real), (_t("Blindanteil X"), _z(a).imag)],
    _t("Die Impedanz ist der Widerstand für Wechselstrom. Der Wirkanteil R nimmt Leistung auf, hier wollen wir "
    "50 Ohm. Der Blindanteil X schiebt Leistung nur hin und her, hier wollen wir 0. Ist X positiv, wirkt die "
    "Antenne wie eine Spule (meist zu lang). Ist X negativ, wirkt sie wie ein Kondensator (meist zu kurz)."))
add("zabs", _t("Impedanz: Betrag"), _t("Ohm"), one("|Z|", lambda f, a, b, c: np.abs(_z(a))),
    _t("Die Größe der Impedanz ohne Vorzeichen. Sehr hohe Spitzen und tiefe Täler zeigen Resonanzen."))
add("lser", _t("Ersatz-Spule in Reihe"), _t("Nanohenry"), one("L", lambda f, a, b, c: _lc(_z(a).imag, f)[0]),
    _t("Hast du eine Spule an PORT 1 und Masse, steht hier ihre Induktivität. Die Kurve erscheint nur dort, wo "
    "sich das Teil wirklich wie eine Spule verhält."))
add("cser", _t("Ersatz-Kondensator in Reihe"), _t("Picofarad"), one("C", lambda f, a, b, c: _lc(_z(a).imag, f)[1]),
    _t("Die Kapazität eines Kondensators an PORT 1. Ein Picofarad ist ein billionstel Farad. Die Kurve erscheint "
    "nur dort, wo sich das Teil wie ein Kondensator verhält."))
add("par", _t("Parallel-Ersatzschaltung"), _t("Ohm"),
    lambda f, a, b, c: [(_t("Widerstand parallel"), _parallel(a)[0]), (_t("Blindwiderstand parallel"), _parallel(a)[1])],
    _t("Dieselbe Impedanz, gedacht als Widerstand und Spule oder Kondensator NEBENEINANDER statt hintereinander. "
    "Praktisch beim Bauen von Anpassgliedern."))
add("lpar", _t("Ersatz-Spule parallel"), _t("Nanohenry"), one("L", lambda f, a, b, c: _lc(_parallel(a)[1], f)[0]),
    _t("Induktivität in der Parallel-Ersatzschaltung."))
add("cpar", _t("Ersatz-Kondensator parallel"), _t("Picofarad"), one("C", lambda f, a, b, c: _lc(_parallel(a)[1], f)[1]),
    _t("Kapazität in der Parallel-Ersatzschaltung."))
add("q", _t("Güte"), _t("ohne Einheit"),
    one(_t("Güte"), lambda f, a, b, c: np.abs(_z(a).imag) / np.maximum(np.abs(_z(a).real), 1e-3)),
    _t("Verhältnis von Blindanteil zu Wirkanteil. Bei Spulen und Kondensatoren heißt eine hohe Güte: wenig "
    "Verluste."))
add("smith", _t("Smith-Diagramm"), "", one(_t("PORT 1"), lambda f, a, b, c: a),
    _t("Die Landkarte der Impedanz. Die Mitte ist perfekt (50 Ohm). Je weiter außen, desto schlechter. Die obere "
    "Hälfte wirkt wie eine Spule, die untere wie ein Kondensator. Links außen ist Kurzschluss, rechts außen "
    "offen. Eine Antenne zieht mit steigender Frequenz eine Schleife, meist im Uhrzeigersinn."), "smith")
add("polar11", _t("Polardiagramm PORT 1"), "", one(_t("PORT 1"), lambda f, a, b, c: a),
    _t("Betrag und Winkel der Reflexion in einem Bild. Der Abstand zur Mitte ist der Betrag."), "polar")
add("s21", _t("Durchgang (Verstärkung oder Dämpfung)"), _t("Dezibel"), one(_t("Durchgang"), lambda f, a, b, c: _db(b)),
    _t("Wie viel von PORT 1 an PORT 2 ankommt. 0 Dezibel: alles. −3 Dezibel: die Hälfte der Leistung. "
    "−10: ein Zehntel. −20: ein Hundertstel. Positive Werte bedeuten Verstärkung."), s21=True)
add("s21ph", _t("Durchgang: Phase"), _t("Grad"), one(_t("Phase"), lambda f, a, b, c: _deg(b)),
    _t("Phasenverschiebung zwischen Eingang und Ausgang des Prüflings."), s21=True)
add("s21gd", _t("Durchgang: Gruppenlaufzeit"), _t("Nanosekunden"), one(_t("Laufzeit"), lambda f, a, b, c: _delay(f, b)),
    _t("Wie lange das Signal durch den Prüfling braucht."), s21=True)
add("s21polar", _t("Durchgang: Polardiagramm"), "", one(_t("Durchgang"), lambda f, a, b, c: b),
    _t("Betrag und Winkel des durchgehenden Signals."), "polar", True)
add("s21abs", _t("Durchgang: Betrag (linear)"), _t("Faktor"), one("|S21|", lambda f, a, b, c: np.abs(b)),
    _t("Der Durchgang als einfacher Faktor. 1 bedeutet: alles kommt an."), s21=True)
add("zser", _t("Bauteil in Reihe (zwischen PORT 1 und 2)"), _t("Ohm"),
    lambda f, a, b, c: [(_t("Wirkanteil R"), _zser(b).real), (_t("Blindanteil X"), _zser(b).imag)],
    _t("Messart für Bauteile mit hoher Impedanz: Das Bauteil liegt in der Leitung von PORT 1 nach PORT 2, zum "
    "Beispiel eine Mantelwellensperre oder ein Quarz. Hier steht seine Impedanz."), s21=True)
add("zshunt", _t("Bauteil gegen Masse (bei durchgehender Leitung)"), _t("Ohm"),
    lambda f, a, b, c: [(_t("Wirkanteil R"), _zshunt(b).real), (_t("Blindanteil X"), _zshunt(b).imag)],
    _t("Messart für Bauteile mit niedriger Impedanz: Die Leitung geht von PORT 1 nach PORT 2, das Bauteil liegt "
    "von der Leitung gegen Masse."), s21=True)
add("zserabs", _t("Bauteil in Reihe: Betrag"), _t("Ohm"), one("|Z|", lambda f, a, b, c: np.abs(_zser(b))),
    _t("Bei Mantelwellensperren gilt: je höher, desto besser. Einige tausend Ohm sind sehr gut."), s21=True)
add("zshuntabs", _t("Bauteil gegen Masse: Betrag"), _t("Ohm"), one("|Z|", lambda f, a, b, c: np.abs(_zshunt(b))),
    _t("Größe der Impedanz eines Bauteils gegen Masse."), s21=True)
add("both", _t("Reflexion und Durchgang zusammen"), _t("Dezibel"),
    lambda f, a, b, c: [(_t("an PORT 1 reflektiert"), _db(a)), (_t("Durchgang"), _db(b))],
    _t("Beide Kurven eines Filters in einem Bild: Im Durchlassbereich soll der Durchgang nahe 0 und die "
    "Reflexion möglichst tief sein."), s21=True)
add("mu", _t("Ringkern: Permeabilität"), "relativ",
    lambda f, a, b, c: [(_t("µ' (speichert)"), _mu(f, a, c, 1)), (_t("µ'' (verheizt)"), _mu(f, a, c, 2))],
    _t("Für Selbstbauer: Eigenschaften eines Ferrit- oder Eisenpulverkerns. Wickle wenige Windungen, schließe sie "
    "an PORT 1 an und trage Weglänge, Querschnitt und Windungszahl ein. µ' beschreibt, wie gut der Kern als "
    "Spule wirkt, µ'' wie viel er in Wärme verwandelt."))
add("tdr", _t("Zeitbereich: Reflexion über der Entfernung"), _t("Prozent"),
    one(_t("Reflexion"), lambda f, a, b, c: tdr(f, a, c, "impuls")),
    _t("Rechnet die Messung in ein Echo-Bild um: Jede Spitze ist eine Störstelle in dieser Entfernung. Für gute "
    "Ergebnisse breit messen (0,5 bis 900 MHz) und das richtige Kabel (Verkürzungsfaktor) einstellen."), "tdr")
add("tdrz", _t("Zeitbereich: Impedanz entlang des Kabels"), _t("Ohm"),
    one(_t("Impedanz"), lambda f, a, b, c: tdr(f, a, c, "impedanz")),
    _t("Zeigt die Impedanz an jeder Stelle des Kabels. Gerade Linie bei 50 Ohm ist in Ordnung; nach oben "
    "Unterbrechung, nach unten Kurzschluss oder Quetschung. Braucht den Knopf „Raster für Zeitbereich“."), "tdr")


def markers_table(f, a, b, freq):
    """Alle Werte an einer Frequenz als (Name, Text)."""
    i = int(np.argmin(np.abs(f - freq)))
    g, t = a[i], b[i]
    z = complex(_z(g))
    l, c = _lc(np.array([z.imag]), np.array([f[i]]))
    rp, xp = (float(v[0]) for v in _parallel(np.array([g])))
    n = core.num
    lc = f"{n(float(l[0]), 2)} nH" if z.imag >= 0 else f"{n(float(c[0]), 2)} pF"
    rows = [
        (_t("Frequenz"), core.fmt_freq(f[i])),
        ("SWR", core.swr_text(float(core.swr(g)))),
        (_t("Rückflussdämpfung"), f"{n(float(rl_zeigen(-_db(g))), 2)} dB"),
        (_t("Impedanz"), f"{n(z.real, 2)} {'+' if z.imag >= 0 else '−'} j{n(abs(z.imag), 2)} Ω"),
        (_t("Spule / Kondensator"), lc),
        (_t("Parallel R / X"), f"{n(rp)} / {n(xp)} Ω"),
        (_t("Güte"), n(abs(z.imag) / max(abs(z.real), 1e-3), 2)),
        (_t("Phase PORT 1"), f"{n(float(_deg(g)))}°"),
        (_t("Durchgang"), f"{n(float(_db(t)), 2)} dB"),
        (_t("Phase Durchgang"), f"{n(float(_deg(t)))}°"),
        (_t("Laufzeit Durchgang"), f"{n(float(_delay(f, b)[i]), 2)} ns"),
    ]
    return rows
