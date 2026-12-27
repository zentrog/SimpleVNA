"""Bilder fuer den Bau-Assistenten: eigene SVG-Zeichnungen in den Programmfarben (keine fremden Bilder)."""
from .i18n import _t, DEZ

import math
import re

import numpy as np

from .theme import T


def _kopf(w, h):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family="Segoe UI, Arial, sans-serif" font-size="14">')


def _text(x, y, s, farbe=None, groesse=14, anker="middle", fett=False):
    farbe = farbe or T.text
    s = re.sub(r"(?<=\d)\.(?=\d)", DEZ, s.replace("&", "&amp;").replace("<", "&lt;"))
    gew = ' font-weight="700"' if fett else ""
    return (_t('<text x="{0:.1f}" y="{1:.1f}" fill="{2}" font-size="{3}" text-anchor="{4}"{5}>{6}</text>').format(x, y, farbe, groesse, anker, gew, s))


def _linie(x1, y1, x2, y2, farbe=None, breite=3):
    return (_t('<line x1="{0:.1f}" y1="{1:.1f}" x2="{2:.1f}" y2="{3:.1f}" stroke="{4}" stroke-width="{5}" stroke-linecap="round"/>').format(x1, y1, x2, y2, farbe or T.text, breite))


def _spule(x, y, breite, farbe=None, beschriftung="", n=4):
    """Spulensymbol (Halbkreise) waagerecht von x bis x+breite auf Hoehe y."""
    farbe = farbe or T.accent
    r = breite / n / 2
    d = f"M {x:.1f} {y:.1f} "
    for _ in range(n):
        d += f"a {r:.1f} {r:.1f} 0 0 1 {2 * r:.1f} 0 "
    out = _t('<path d="{0}" fill="none" stroke="{1}" stroke-width="3" stroke-linecap="round"/>').format(d, farbe)
    if beschriftung:
        out += _text(x + breite / 2, y - r - 8, beschriftung, farbe, 14, fett=True)
    return out


def _kondensator(x, y, farbe=None, senkrecht=True):
    farbe = farbe or T.accent
    if senkrecht:
        return (_linie(x - 12, y, x + 12, y, farbe) + _linie(x - 12, y + 8, x + 12, y + 8, farbe))
    return (_linie(x, y - 12, x, y + 12, farbe) + _linie(x + 8, y - 12, x + 8, y + 12, farbe))


def _masse(x, y):
    return _linie(x - 14, y, x + 14, y) + _linie(x - 9, y + 5, x + 9, y + 5) + _linie(x - 4, y + 10, x + 4, y + 10)


def _rahmen(w, h, inhalt):
    bg = (_t('<rect x="1" y="1" width="{0}" height="{1}" rx="10" fill="{2}" stroke="{3}"/>').format(w - 2, h - 2, T.bg, T.line))
    return _kopf(w, h) + bg + inhalt + "</svg>"


# ------------------------------------------------------------------ Ring mit Windungen

def _ring_alt(n, titel=_t("Von oben gesehen"), beschriftung_loch=_t("1 Windung = 1 mal durchs Loch")):
    """Ringkern von oben, n Durchgänge des Kabels (Zahlen an jedem Durchgang)."""
    w, h = 540, 300
    cx, cy, ra, ri = 150, 150, 105, 60
    out = _t('<circle cx="{0}" cy="{1}" r="{2}" fill="{3}" stroke="{4}" stroke-width="3"/>').format(cx, cy, ra, T.panel, T.dim)
    out += _t('<circle cx="{0}" cy="{1}" r="{2}" fill="{3}" stroke="{4}" stroke-width="3"/>').format(cx, cy, ri, T.bg, T.dim)
    out += _text(cx, cy + 5, _t("Loch"), T.dim, 13)
    n = max(1, min(n, 24))
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        x1, y1 = cx + (ra + 14) * math.cos(a), cy + (ra + 14) * math.sin(a)
        x2, y2 = cx + (ri - 14) * math.cos(a + 0.12), cy + (ri - 14) * math.sin(a + 0.12)
        out += (_t('<path d="M {0:.1f} {1:.1f} L {2:.1f} {3:.1f}" stroke="{4}" stroke-width="4" fill="none" stroke-linecap="round"/>').format(x1, y1, x2, y2, T.accent))
        tx, ty = cx + (ra + 28) * math.cos(a), cy + (ra + 28) * math.sin(a)
        if n <= 14:
            out += _text(tx, ty + 5, str(i + 1), T.accent, 13, fett=True)
    out += _text(310, 80, titel, T.text, 15, "start", True)
    out += _text(310, 112, _t('{0} Durchgang').format(n) if n == 1 else _t('{0} Durchgänge').format(n), T.accent, 15, "start", True)
    out += _text(310, 150, _t("Jedes Mal durchs Loch"), T.dim, 13, "start")
    out += _text(310, 170, _t("zählt als 1 Windung."), T.dim, 13, "start")
    out += _text(310, 200, _t("Außen herum zählt nicht!"), T.warn, 13, "start")
    return _rahmen(w, h, out)


def zaehlbild():
    """Wie man Windungen zählt: Querschnitt mit zwei Durchgängen."""
    w, h = 460, 200
    out = _t('<rect x="60" y="60" width="130" height="80" fill="{0}" stroke="{1}" stroke-width="3"/>').format(T.panel, T.dim)
    out += _text(125, 105, _t("Ring"), T.dim, 14)
    out += _t('<path d="M 30 100 C 30 20, 110 20, 110 100" fill="none" stroke="{0}" stroke-width="4"/>').format(T.accent)
    out += _text(70, 30, "1", T.accent, 16, fett=True)
    out += _t('<path d="M 120 100 C 120 20, 200 20, 200 100" fill="none" stroke="{0}" stroke-width="4"/>').format(T.accent)
    out += _text(160, 30, "2", T.accent, 16, fett=True)
    out += _text(340, 70, _t("Jedes Mal, wenn das Kabel"), T.text, 14, "middle")
    out += _text(340, 92, _t("durch das Loch geht,"), T.text, 14, "middle")
    out += _text(340, 114, _t("ist das 1 Windung."), T.text, 14, "middle", True)
    out += _text(340, 150, _t("Tipp: Zähle von innen,"), T.dim, 13)
    out += _text(340, 168, _t("am Kabel im Loch."), T.dim, 13)
    return _rahmen(w, h, out)


# ------------------------------------------------------------------ Schaltbilder

def schema_drossel(windungen):
    w, h = 520, 190
    out = _linie(20, 95, 140, 95, T.text) + _linie(380, 95, 500, 95, T.text)
    out += _text(80, 80, _t("zum Funkgerät"), T.dim, 13)
    out += _text(440, 80, _t("zur Antenne"), T.dim, 13)
    out += _spule(140, 95, 240, T.accent, _t('Kabel, {0} Windungen durch den Ring').format(windungen), 6)
    out += _t('<rect x="150" y="60" width="220" height="70" rx="8" fill="none" stroke="{0}" stroke-dasharray="6 5"/>').format(T.dim)
    out += _text(260, 160, _t("Ferritring: bremst den Mantelstrom"), T.dim, 13)
    return _rahmen(w, h, out)


def schema_ruthroff(verhaeltnis):
    """4:1 (zwei Wicklungen) oder 9:1 (drei Wicklungen) als Spartransformator."""
    w, h = 560, 250
    out = ""
    namen = "ABC"
    anz = 2 if verhaeltnis == 4 else 3
    out += _text(60, 40, _t("Eingang"), T.dim, 13) + _text(500, 40, _t("Ausgang"), T.dim, 13)
    x0, y0 = 120, 120
    for i in range(anz):
        out += _spule(x0 + i * 110, y0, 100, T.accent if i % 2 == 0 else T.warn, namen[i], 3)
    out += _linie(20, y0, x0, y0, T.text) + _linie(x0 + anz * 110 - 10, y0, 540, y0, T.text)
    out += _text(20, y0 - 8, _t("heiß"), T.text, 12, "start")
    out += _text(540, y0 - 8, _t("heiß"), T.text, 12, "end")
    out += _linie(20, 200, 540, 200, T.dim, 2) + _masse(280, 200)
    out += _text(280, 235, _t("Masse / Schirm"), T.dim, 13)
    if anz == 2:
        out += _text(280, 175, _t("A und B gleich herum gewickelt, B-Anfang an Masse"), T.dim, 12)
    else:
        out += _text(280, 175, _t("A, B, C in Reihe, Eingang nach der ersten Wicklung"), T.dim, 12)
    return _rahmen(w, h, out)


def schema_efhw(np_, ns, c_pf):
    w, h = 560, 250
    out = _text(60, 40, _t("vom Funkgerät"), T.dim, 13) + _text(480, 40, _t("zum Draht"), T.dim, 13)
    out += _linie(20, 100, 100, 100) + _spule(100, 100, 90, T.accent, _t('{0} Wdg').format(np_), 3)
    out += _linie(190, 100, 190, 190) + _masse(190, 190)
    out += _spule(280, 100, 170, T.warn, _t('{0} Wdg').format(ns), 6)
    out += _linie(450, 100, 540, 100)
    out += _linie(450, 100, 450, 140) + _kondensator(450, 140) + _linie(450, 156, 450, 190) + _masse(450, 190)
    out += _text(490, 150, f"{c_pf:.0f} pF", T.warn, 13, "start", True)
    out += _text(270, 230, _t("kleine Wicklung = Eingang, große Wicklung = Draht"), T.dim, 12)
    return _rahmen(w, h, out)


def schema_leiter(teile, art="tiefpass"):
    """Leiterschaltung. teile: Liste (kind, text) mit kind C (gegen Masse), L (in Reihe), P (Parallelkreis), S (Reihenkreis)."""
    n = len(teile)
    w, h = max(420, 80 + 100 * n), 230
    out = _linie(10, 80, w - 10, 80, T.text)
    for i, (kind, txt) in enumerate(teile):
        x = 70 + i * 100
        if kind == "C":
            out += _linie(x, 80, x, 120) + _kondensator(x, 120) + _linie(x, 136, x, 170) + _masse(x, 170)
            out += _text(x, 205, txt, T.warn, 12, fett=True)
        elif kind == "L":
            out += (_t('<rect x="{0}" y="66" width="72" height="28" fill="{1}" stroke="none"/>').format(x - 36, T.bg))
            out += _spule(x - 36, 80, 72, T.accent, txt, 3)
        elif kind == "P":
            out += _linie(x, 80, x, 170) + _masse(x, 170)
            out += (_t('<rect x="{0}" y="104" width="60" height="40" rx="6" fill="{1}" stroke="{2}" stroke-width="2"/>').format(x - 30, T.panel, T.accent))
            out += _text(x, 129, "L + C", T.accent, 12)
            out += _text(x, 205, txt, T.accent, 12, fett=True)
        else:
            out += (_t('<rect x="{0}" y="66" width="72" height="28" fill="{1}" stroke="none"/>').format(x - 36, T.bg))
            out += _spule(x - 36, 80, 72, T.accent, txt, 3)
    out += _text(10, 30, _t("Eingang"), T.dim, 13, "start") + _text(w - 10, 30, _t("Ausgang"), T.dim, 13, "end")
    return _rahmen(w, h, out)


# ------------------------------------------------------------------ Kurven

def kurve(f, werte, titel, einheit, ziel=None, baender=None, logy=False, ymin=None, ymax=None, markierung=None):
    """Kurve ueber Frequenz (log). ziel: waagerechte Linie. baender: Liste (lo, hi, name)."""
    w, h = 560, 280
    l, r, o, u = 62, 16, 34, 42
    f = np.asarray(f, float)
    y = np.asarray(werte, float)
    if logy:
        y = np.log10(np.maximum(y, 1e-3))
    lo = np.nanmin(y) if ymin is None else (math.log10(ymin) if logy else ymin)
    hi = np.nanmax(y) if ymax is None else (math.log10(ymax) if logy else ymax)
    if ziel is not None:
        zv = math.log10(ziel) if logy else ziel
        lo, hi = min(lo, zv), max(hi, zv)
    if hi - lo < 1e-9:
        hi = lo + 1
    pad = (hi - lo) * 0.08
    lo, hi = lo - pad, hi + pad
    fx0, fx1 = math.log10(f[0]), math.log10(f[-1])

    def px(fv):
        return l + (math.log10(fv) - fx0) / (fx1 - fx0) * (w - l - r)

    def py(v):
        return o + (1 - (v - lo) / (hi - lo)) * (h - o - u)

    out = _t('<rect x="{0}" y="{1}" width="{2}" height="{3}" fill="{4}" stroke="{5}"/>').format(l, o, w - l - r, h - o - u, T.panel, T.line)
    for lo_b, hi_b, name in (baender or []):
        x0, x1 = px(max(lo_b, f[0])), px(min(hi_b, f[-1]))
        out += _t('<rect x="{0:.1f}" y="{1}" width="{2:.1f}" height="{3}" fill="{4}" opacity="0.18"/>').format(x0, o, max(x1 - x0, 2), h - o - u, T.accent)
        out += _text((x0 + x1) / 2, h - u - 6, name, T.dim, 11)
    dek = 10 ** np.arange(math.ceil(fx0), math.floor(fx1) + 1)
    for d in dek:
        for k in (1, 2, 5):
            if f[0] <= d * k <= f[-1]:
                out += _linie(px(d * k), o, px(d * k), h - u, T.line, 1)
                if k in (1, 2, 5) and (k == 1 or d * k < 1e8):
                    zahl = d * k
                    s = _t('{0:g} MHz').format(zahl / 1e6) if zahl >= 1e6 else _t('{0:g} kHz').format(zahl / 1e3)
                    out += _text(px(zahl), h - u + 16, s, T.dim, 11)
    if ziel is not None:
        zv = math.log10(ziel) if logy else ziel
        out += _linie(l, py(zv), w - r, py(zv), T.warn, 2)
        out += _text(l + 6, py(zv) - 6, _t('Ziel {0:g} {1}').format(ziel, einheit), T.warn, 12, "start", True)
    pts = " ".join(f"{px(a):.1f},{py(b):.1f}" for a, b in zip(f, y))
    out += _t('<polyline points="{0}" fill="none" stroke="{1}" stroke-width="3" stroke-linejoin="round"/>').format(pts, T.accent)
    # Achsenwerte links
    for frac in (0, 0.5, 1):
        v = lo + (hi - lo) * frac
        s = f"{10 ** v:.0f}" if logy else (f"{v:.0f}" if hi - lo >= 6 else f"{v:.2g}" if hi - lo >= 0.6 else f"{v:.2f}")
        out += _text(l - 6, py(v) + 4, s, T.dim, 11, "end")
    out += _text(l, 20, f"{titel} ({einheit})", T.text, 13, "start", True)
    if markierung:
        out += _text(w - r, 20, markierung, T.dim, 12, "end")
    return _kopf(w, h) + _t('<rect x="1" y="1" width="{0}" height="{1}" rx="10" fill="{2}" stroke="{3}"/>').format(w - 2, h - 2, T.bg, T.line) + out + "</svg>"


# ------------------------------------------------------------------ Wickelbild (echter Drahtweg)

def ring_windungen(n, titel=_t("Von oben gesehen"), beschriftung_loch="", draehte=1):
    """Ringkern von oben mit dem echten Weg des Drahts.
    Durchgezogen: der Draht liegt OBEN auf dem Ring. Gestrichelt: er läuft UNTER dem Ring zurück.
    Jede Windung geht von außen über den Ring, durchs Loch, unter dem Ring zurück nach außen und dann ein
    Stück weiter am Ring entlang. So entsteht eine Schraubenlinie, darum liegt der Draht leicht schräg.
    draehte: 2 oder 3 Drähte laufen als Band nebeneinander (Ruthroff)."""
    w, h = 640, 410
    cx, cy, ra, ri = 200, 235, 128, 68
    n = max(1, min(int(n), 30))
    farben = [T.accent, T.warn, T.blue]

    def pt(r, a):
        return cx + r * math.cos(a), cy + r * math.sin(a)

    out = _t('<circle cx="{0}" cy="{1}" r="{2}" fill="{3}" stroke="{4}" stroke-width="3"/>').format(cx, cy, ra, T.panel, T.dim)
    out += _t('<circle cx="{0}" cy="{1}" r="{2}" fill="{3}" stroke="{4}" stroke-width="3"/>').format(cx, cy, ri, T.bg, T.dim)
    out += _text(cx, cy + 5, _t("Loch"), T.dim, 14)
    luecke = 0.75                                    # freier Bogen, in dem Anfang und Ende herausschauen
    a0 = -math.pi / 2 + luecke / 2
    schritt = (2 * math.pi - luecke) / n
    r_aus, r_in = ra + 8, ri - 8
    versatz = 0.07                                   # Schraubenlinie: oben schräg zum Loch hin
    band = 0.045 * (draehte - 1)
    for k in range(draehte):
        farbe = farben[k % 3]
        d_k = (k - (draehte - 1) / 2) * 0.045
        weg = ""
        for i in range(n):
            a = a0 + i * schritt + d_k
            xo, yo = pt(r_aus, a)
            xi, yi = pt(r_in, a + versatz)
            xz, yz = pt(r_aus, a + schritt * 0.55)
            if i == 0:                                # Anfang: Draht kommt von außen heran
                xs, ys = pt(ra + 48, a - 0.10)
                weg += f'M {xs:.1f} {ys:.1f} L {xo:.1f} {yo:.1f} '
            else:
                weg += f'L {xo:.1f} {yo:.1f} '
            weg += f'L {xi:.1f} {yi:.1f} '
            out += (_t('<path d="M {0:.1f} {1:.1f} L {2:.1f} {3:.1f}" stroke="{4}" stroke-width="3" stroke-dasharray="6 5" fill="none" opacity="0.8"/>').format(xi, yi, xz, yz, farbe))
            if i < n - 1:                              # außen am Ring entlang zur nächsten Windung
                xn, yn = pt(r_aus, a + schritt + 0.0)
                weg += f'M {xz:.1f} {yz:.1f} Q {pt(r_aus + 6, a + schritt * 0.8)[0]:.1f} {pt(r_aus + 6, a + schritt * 0.8)[1]:.1f} {xn:.1f} {yn:.1f} '
            else:                                      # Ende: Draht geht nach außen weg
                xe, ye = pt(ra + 48, a + schritt * 0.55 + 0.10)
                out += (_t('<path d="M {0:.1f} {1:.1f} L {2:.1f} {3:.1f}" stroke="{4}" stroke-width="4" fill="none" stroke-linecap="round"/>').format(xz, yz, xe, ye, farbe))
        out += (_t('<path d="{0}" stroke="{1}" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>').format(weg, farbe))
    # Nummern an den Windungen (innen im Loch), Anfang und Ende beschriften
    if n <= 16:
        for i in range(n):
            a = a0 + i * schritt + versatz
            x, y = pt(r_in - 22, a)
            out += _text(x, y + 5, str(i + 1), T.text, 13, fett=True)
    xs, ys = pt(ra + 62, a0 - 0.10 - band / 2)
    out += _text(xs - 6, ys - 6, _t("ANFANG"), T.accent, 13, "end", True)
    a_end = a0 + (n - 1) * schritt + schritt * 0.55 + 0.10
    xe, ye = pt(ra + 62, a_end)
    out += _text(xe - 14, ye - 4, _t("ENDE"), T.accent, 13, "end", True)
    # Erklärung rechts
    x0 = 395
    out += _text(x0, 70, titel, T.text, 15, "start", True)
    out += _text(x0, 100, (_t('{0} Windungen') if n != 1 else _t('{0} Windung')).format(n), T.accent, 15, "start", True)
    if draehte > 1:
        out += _text(x0, 122, _t('{0} Drähte als Band').format(draehte), T.accent, 13, "start", True)
    out += _t('<line x1="{0}" y1="150" x2="{1}" y2="150" stroke="{2}" stroke-width="4"/>').format(x0, x0 + 40, T.accent)
    out += _text(x0 + 50, 155, _t("Draht liegt oben auf dem Ring"), T.text, 13, "start")
    out += (_t('<line x1="{0}" y1="180" x2="{1}" y2="180" stroke="{2}" stroke-width="3" stroke-dasharray="6 5"/>').format(x0, x0 + 40, T.accent))
    out += _text(x0 + 50, 185, _t("Draht läuft unter dem Ring"), T.text, 13, "start")
    out += _text(x0, 230, _t("So wickelst du:"), T.dim, 13, "start", True)
    for k, zeile in enumerate((_t("1. Von außen über den Ring legen,"), _t("2. durchs Loch stecken,"),
                                _t("3. unter dem Ring zurück nach außen,"),
                                _t("4. ein Stück weiter wieder von oben."), _t("Der Draht liegt dabei leicht schräg."),
                                _t("Das ist richtig so, es wird eine Schraube."))):
        out += _text(x0, 253 + k * 20, zeile, T.warn if k >= 4 else T.dim, 13, "start")
    return _rahmen(w, h, out)


# ------------------------------------------------------------------ Verdrahtung (Buchsen, Drahtenden, Masse)

def _punkt(x, y, farbe=None, r=5):
    return _t('<circle cx="{0}" cy="{1}" r="{2}" fill="{3}"/>').format(x, y, r, farbe or T.text)


def _draht(d, farbe=None, breite=3):
    return (_t('<path d="{0}" fill="none" stroke="{1}" stroke-width="{2}" stroke-linecap="round" stroke-linejoin="round"/>').format(d, farbe or T.text, breite))


def _buchsen(hy, gy):
    """Eingangs- und Ausgangskasten mit heiss und Masse. Rueckgabe: SVG-Text."""
    out = (_t('<rect x="10" y="70" width="130" height="{0}" rx="8" fill="none" stroke="{1}" stroke-dasharray="6 5"/>').format(gy - 50, T.dim))
    out += _text(75, 92, "EINGANG", T.text, 13, fett=True) + _text(75, 108, _t("Buchse vom Funkgerät"), T.dim, 11)
    out += _punkt(140, hy) + _text(132, hy - 8, _t("Mittelstift = heiß"), T.text, 12, "end")
    out += _punkt(140, gy, T.dim) + _text(132, gy - 8, _t("Außenrand = Masse"), T.dim, 12, "end")
    out += (_t('<rect x="575" y="70" width="120" height="{0}" rx="8" fill="none" stroke="{1}" stroke-dasharray="6 5"/>').format(gy - 50, T.dim))
    out += _text(635, 92, "AUSGANG", T.text, 13, fett=True) + _text(635, 108, _t("zur Antenne"), T.dim, 11)
    out += _punkt(575, hy) + _text(585, hy - 8, _t("Draht (heiß)"), T.text, 12, "start")
    out += _punkt(575, gy, T.dim) + _text(585, gy - 8, _t("Masse"), T.dim, 12, "start")
    out += _text(585, gy + 8, _t("Gegengewicht/Erde"), T.dim, 11, "start")
    return out


def schema_ruthroff2(verhaeltnis):
    """Verdrahtung des Ruthroff-Ununs. A, B, (C): Wicklungen, Zahl 1 = Anfang, Zahl 2 = Ende."""
    w, h = 700, 340
    hy, gy = 130, 245
    out = _buchsen(hy, gy)
    out += _draht(f"M 140 {gy} L 575 {gy}", T.dim)                       # Masse-Schiene
    if verhaeltnis == 4:
        out += _draht(f"M 140 {hy} L 230 {hy}")
        out += _spule(230, hy, 120, T.accent, "A", 3)
        out += _draht(f"M 350 {hy} L 575 {hy}")
        out += _spule(230, 180, 120, T.warn, "B", 3)
        out += _draht(f"M 230 180 L 230 {gy}", T.dim) + _punkt(230, gy, T.dim)           # B1 an Masse
        out += _draht("M 350 180 L 350 197 L 238 197 A 8 8 0 0 0 222 197 L 190 197 L 190 130")   # B2 zurueck an heiss
        out += _punkt(190, hy)
        for x, y, t, a in ((222, hy + 20, "A1", "end"), (358, hy + 20, "A2", "start"), (222, 176, "B1", "end"),
                           (358, 176, "B2", "start")):
            out += _text(x, y, t, T.text, 12, a, True)
        out += _text(450, 215, _t("B2 geht zurück zum Mittelstift"), T.dim, 12, "middle")
        unter = _t("A1 und B2 liegen beide am Mittelstift. A2 geht zum Draht. B1 geht an Masse.")
    else:
        out += _spule(190, hy, 90, T.accent, "A", 3)
        out += _spule(330, hy, 90, T.warn, "B", 3)
        out += _spule(470, hy, 90, T.blue, "C", 3)
        out += _draht(f"M 280 {hy} L 330 {hy}") + _draht(f"M 420 {hy} L 470 {hy}") + _draht(f"M 560 {hy} L 575 {hy}")
        out += _draht(f"M 190 {hy} L 190 {gy}", T.dim) + _punkt(190, gy, T.dim)           # A1 an Masse
        out += _draht(f"M 140 {hy} L 140 185 L 182 185 A 8 8 0 0 1 198 185 L 305 185 L 305 {hy}")
        out += _punkt(305, hy) + _punkt(445, hy)
        out += _text(182, hy + 20, "A1", T.text, 12, "end", True) + _text(312, hy + 20, "A2+B1", T.text, 12, "start", True)
        out += _text(452, hy + 20, "B2+C1", T.text, 12, "start", True) + _text(566, hy + 20, "C2", T.text, 12, "end", True)
        out += _text(445, 215, _t("B2 und C1 nur miteinander verbinden"), T.dim, 12, "middle")
        unter = _t("A1 an Masse. A2 und B1 zusammen an den Mittelstift. B2 und C1 nur untereinander. C2 zum Draht.")
    out += _text(350, 290, unter, T.text, 13)
    out += _text(350, 312, _t("Weiße Linien führen Hochfrequenz (heiß), graue Linien sind Masse."), T.dim, 12)
    return _rahmen(w, h, out)


def schema_efhw2(np_, ns, c_pf):
    """Verdrahtung des endgespeisten Uebertragers: kleine Wicklung, grosse Wicklung, Kondensator."""
    w, h = 700, 340
    hy, gy = 130, 245
    out = _buchsen(hy, gy)
    out += _draht(f"M 140 {gy} L 575 {gy}", T.dim)
    out += _draht(f"M 140 {hy} L 200 {hy}")
    out += _spule(200, hy, 90, T.accent, _t('kleine Wicklung {0} Wdg').format(np_), 3)
    out += _draht(f"M 290 {hy} L 290 {gy}", T.dim) + _punkt(290, gy, T.dim)
    out += _draht(f"M 380 {hy} L 380 {gy}", T.dim) + _punkt(380, gy, T.dim)
    out += _spule(380, hy, 140, T.warn, _t('große Wicklung {0} Wdg').format(ns), 6)
    out += _draht(f"M 520 {hy} L 575 {hy}") + _punkt(548, hy)
    out += _draht(f"M 548 {hy} L 548 175") + _kondensator(548, 175, T.warn) + _draht(f"M 548 191 L 548 {gy}", T.dim)
    out += _punkt(548, gy, T.dim)
    out += _text(538, 188, f"C ≈ {c_pf:.0f} pF", T.warn, 12, "end", True)
    for x, y, t, a in ((196, hy + 20, "P1", "end"), (296, hy + 20, "P2", "start"), (374, hy + 20, "S1", "end"),
                       (526, hy + 20, "S2", "start")):
        out += _text(x, y, t, T.text, 12, a, True)
    out += _text(350, 290, _t("P1 an den Mittelstift, P2 und S1 an Masse, S2 an den Draht. Kondensator von S2 nach Masse."),
                 T.text, 13)
    out += _text(350, 312, _t("Weiße Linien führen Hochfrequenz (heiß), graue Linien sind Masse."), T.dim, 12)
    return _rahmen(w, h, out)
