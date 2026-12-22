"""Bilder fuer den Bau-Assistenten: eigene SVG-Zeichnungen in den Programmfarben (keine fremden Bilder)."""

import math
import re

import numpy as np

from .theme import T


def _kopf(w, h):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family="Segoe UI, Arial, sans-serif" font-size="14">')


def _text(x, y, s, farbe=None, groesse=14, anker="middle", fett=False):
    farbe = farbe or T.text
    s = re.sub(r"(?<=\d)\.(?=\d)", ",", s.replace("&", "&amp;").replace("<", "&lt;"))
    gew = ' font-weight="700"' if fett else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{farbe}" font-size="{groesse}" text-anchor="{anker}"'
            f'{gew}>{s}</text>')


def _linie(x1, y1, x2, y2, farbe=None, breite=3):
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{farbe or T.text}" '
            f'stroke-width="{breite}" stroke-linecap="round"/>')


def _spule(x, y, breite, farbe=None, beschriftung="", n=4):
    """Spulensymbol (Halbkreise) waagerecht von x bis x+breite auf Hoehe y."""
    farbe = farbe or T.accent
    r = breite / n / 2
    d = f"M {x:.1f} {y:.1f} "
    for _ in range(n):
        d += f"a {r:.1f} {r:.1f} 0 0 1 {2 * r:.1f} 0 "
    out = f'<path d="{d}" fill="none" stroke="{farbe}" stroke-width="3" stroke-linecap="round"/>'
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
    bg = (f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="10" fill="{T.bg}" stroke="{T.line}"/>')
    return _kopf(w, h) + bg + inhalt + "</svg>"


# ------------------------------------------------------------------ Ring mit Windungen

def _ring_alt(n, titel="Von oben gesehen", beschriftung_loch="1 Windung = 1 mal durchs Loch"):
    """Ringkern von oben, n Durchgänge des Kabels (Zahlen an jedem Durchgang)."""
    w, h = 540, 300
    cx, cy, ra, ri = 150, 150, 105, 60
    out = f'<circle cx="{cx}" cy="{cy}" r="{ra}" fill="{T.panel}" stroke="{T.dim}" stroke-width="3"/>'
    out += f'<circle cx="{cx}" cy="{cy}" r="{ri}" fill="{T.bg}" stroke="{T.dim}" stroke-width="3"/>'
    out += _text(cx, cy + 5, "Loch", T.dim, 13)
    n = max(1, min(n, 24))
    for i in range(n):
        a = -math.pi / 2 + 2 * math.pi * i / n
        x1, y1 = cx + (ra + 14) * math.cos(a), cy + (ra + 14) * math.sin(a)
        x2, y2 = cx + (ri - 14) * math.cos(a + 0.12), cy + (ri - 14) * math.sin(a + 0.12)
        out += (f'<path d="M {x1:.1f} {y1:.1f} L {x2:.1f} {y2:.1f}" stroke="{T.accent}" stroke-width="4" '
                f'fill="none" stroke-linecap="round"/>')
        tx, ty = cx + (ra + 28) * math.cos(a), cy + (ra + 28) * math.sin(a)
        if n <= 14:
            out += _text(tx, ty + 5, str(i + 1), T.accent, 13, fett=True)
    out += _text(310, 80, titel, T.text, 15, "start", True)
    out += _text(310, 112, f"{n} Durchgang" if n == 1 else f"{n} Durchgänge", T.accent, 15, "start", True)
    out += _text(310, 150, "Jedes Mal durchs Loch", T.dim, 13, "start")
    out += _text(310, 170, "zählt als 1 Windung.", T.dim, 13, "start")
    out += _text(310, 200, "Außen herum zählt nicht!", T.warn, 13, "start")
    return _rahmen(w, h, out)


def zaehlbild():
    """Wie man Windungen zählt: Querschnitt mit zwei Durchgängen."""
    w, h = 460, 200
    out = f'<rect x="60" y="60" width="130" height="80" fill="{T.panel}" stroke="{T.dim}" stroke-width="3"/>'
    out += _text(125, 105, "Ring", T.dim, 14)
    out += f'<path d="M 30 100 C 30 20, 110 20, 110 100" fill="none" stroke="{T.accent}" stroke-width="4"/>'
    out += _text(70, 30, "1", T.accent, 16, fett=True)
    out += f'<path d="M 120 100 C 120 20, 200 20, 200 100" fill="none" stroke="{T.accent}" stroke-width="4"/>'
    out += _text(160, 30, "2", T.accent, 16, fett=True)
    out += _text(340, 70, "Jedes Mal, wenn das Kabel", T.text, 14, "middle")
    out += _text(340, 92, "durch das Loch geht,", T.text, 14, "middle")
    out += _text(340, 114, "ist das 1 Windung.", T.text, 14, "middle", True)
    out += _text(340, 150, "Tipp: Zähle von innen,", T.dim, 13)
    out += _text(340, 168, "am Kabel im Loch.", T.dim, 13)
    return _rahmen(w, h, out)


# ------------------------------------------------------------------ Schaltbilder

def schema_drossel(windungen):
    w, h = 520, 190
    out = _linie(20, 95, 140, 95, T.text) + _linie(380, 95, 500, 95, T.text)
    out += _text(80, 80, "zum Funkgerät", T.dim, 13)
    out += _text(440, 80, "zur Antenne", T.dim, 13)
    out += _spule(140, 95, 240, T.accent, f"Kabel, {windungen} Windungen durch den Ring", 6)
    out += f'<rect x="150" y="60" width="220" height="70" rx="8" fill="none" stroke="{T.dim}" stroke-dasharray="6 5"/>'
    out += _text(260, 160, "Ferritring: bremst den Mantelstrom", T.dim, 13)
    return _rahmen(w, h, out)


def schema_ruthroff(verhaeltnis):
    """4:1 (zwei Wicklungen) oder 9:1 (drei Wicklungen) als Spartransformator."""
    w, h = 560, 250
    out = ""
    namen = "ABC"
    anz = 2 if verhaeltnis == 4 else 3
    out += _text(60, 40, "Eingang", T.dim, 13) + _text(500, 40, "Ausgang", T.dim, 13)
    x0, y0 = 120, 120
    for i in range(anz):
        out += _spule(x0 + i * 110, y0, 100, T.accent if i % 2 == 0 else T.warn, namen[i], 3)
    out += _linie(20, y0, x0, y0, T.text) + _linie(x0 + anz * 110 - 10, y0, 540, y0, T.text)
    out += _text(20, y0 - 8, "heiß", T.text, 12, "start")
    out += _text(540, y0 - 8, "heiß", T.text, 12, "end")
    out += _linie(20, 200, 540, 200, T.dim, 2) + _masse(280, 200)
    out += _text(280, 235, "Masse / Schirm", T.dim, 13)
    if anz == 2:
        out += _text(280, 175, "A und B gleich herum gewickelt, B-Anfang an Masse", T.dim, 12)
    else:
        out += _text(280, 175, "A, B, C in Reihe, Eingang nach der ersten Wicklung", T.dim, 12)
    return _rahmen(w, h, out)


def schema_efhw(np_, ns, c_pf):
    w, h = 560, 250
    out = _text(60, 40, "vom Funkgerät", T.dim, 13) + _text(480, 40, "zum Draht", T.dim, 13)
    out += _linie(20, 100, 100, 100) + _spule(100, 100, 90, T.accent, f"{np_} Wdg", 3)
    out += _linie(190, 100, 190, 190) + _masse(190, 190)
    out += _spule(280, 100, 170, T.warn, f"{ns} Wdg", 6)
    out += _linie(450, 100, 540, 100)
    out += _linie(450, 100, 450, 140) + _kondensator(450, 140) + _linie(450, 156, 450, 190) + _masse(450, 190)
    out += _text(490, 150, f"{c_pf:.0f} pF", T.warn, 13, "start", True)
    out += _text(270, 230, "kleine Wicklung = Eingang, große Wicklung = Draht", T.dim, 12)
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
            out += (f'<rect x="{x - 36}" y="66" width="72" height="28" fill="{T.bg}" stroke="none"/>')
            out += _spule(x - 36, 80, 72, T.accent, txt, 3)
        elif kind == "P":
            out += _linie(x, 80, x, 170) + _masse(x, 170)
            out += (f'<rect x="{x - 30}" y="104" width="60" height="40" rx="6" fill="{T.panel}" '
                    f'stroke="{T.accent}" stroke-width="2"/>')
            out += _text(x, 129, "L + C", T.accent, 12)
            out += _text(x, 205, txt, T.accent, 12, fett=True)
        else:
            out += (f'<rect x="{x - 36}" y="66" width="72" height="28" fill="{T.bg}" stroke="none"/>')
            out += _spule(x - 36, 80, 72, T.accent, txt, 3)
    out += _text(10, 30, "Eingang", T.dim, 13, "start") + _text(w - 10, 30, "Ausgang", T.dim, 13, "end")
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

    out = f'<rect x="{l}" y="{o}" width="{w - l - r}" height="{h - o - u}" fill="{T.panel}" stroke="{T.line}"/>'
    for lo_b, hi_b, name in (baender or []):
        x0, x1 = px(max(lo_b, f[0])), px(min(hi_b, f[-1]))
        out += f'<rect x="{x0:.1f}" y="{o}" width="{max(x1 - x0, 2):.1f}" height="{h - o - u}" fill="{T.accent}" opacity="0.18"/>'
        out += _text((x0 + x1) / 2, h - u - 6, name, T.dim, 11)
    dek = 10 ** np.arange(math.ceil(fx0), math.floor(fx1) + 1)
    for d in dek:
        for k in (1, 2, 5):
            if f[0] <= d * k <= f[-1]:
                out += _linie(px(d * k), o, px(d * k), h - u, T.line, 1)
                if k in (1, 2, 5) and (k == 1 or d * k < 1e8):
                    zahl = d * k
                    s = f"{zahl / 1e6:g} MHz" if zahl >= 1e6 else f"{zahl / 1e3:g} kHz"
                    out += _text(px(zahl), h - u + 16, s, T.dim, 11)
    if ziel is not None:
        zv = math.log10(ziel) if logy else ziel
        out += _linie(l, py(zv), w - r, py(zv), T.warn, 2)
        out += _text(w - r - 4, py(zv) + 15, f"Ziel {ziel:g} {einheit}", T.warn, 12, "end", True)
    pts = " ".join(f"{px(a):.1f},{py(b):.1f}" for a, b in zip(f, y))
    out += f'<polyline points="{pts}" fill="none" stroke="{T.accent}" stroke-width="3" stroke-linejoin="round"/>'
    # Achsenwerte links
    for frac in (0, 0.5, 1):
        v = lo + (hi - lo) * frac
        s = f"{10 ** v:.0f}" if logy else (f"{v:.0f}" if hi - lo >= 6 else f"{v:.2g}" if hi - lo >= 0.6 else f"{v:.2f}")
        out += _text(l - 6, py(v) + 4, s, T.dim, 11, "end")
    out += _text(l, 20, f"{titel} ({einheit})", T.text, 13, "start", True)
    if markierung:
        out += _text(w - r, 20, markierung, T.dim, 12, "end")
    return _kopf(w, h) + f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="10" fill="{T.bg}" stroke="{T.line}"/>' + out + "</svg>"


# ------------------------------------------------------------------ Wickelbild (echter Drahtweg)

def ring_windungen(n, titel="Von oben gesehen", beschriftung_loch="", draehte=1):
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

    out = f'<circle cx="{cx}" cy="{cy}" r="{ra}" fill="{T.panel}" stroke="{T.dim}" stroke-width="3"/>'
    out += f'<circle cx="{cx}" cy="{cy}" r="{ri}" fill="{T.bg}" stroke="{T.dim}" stroke-width="3"/>'
    out += _text(cx, cy + 5, "Loch", T.dim, 14)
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
            out += (f'<path d="M {xi:.1f} {yi:.1f} L {xz:.1f} {yz:.1f}" stroke="{farbe}" stroke-width="3" '
                    f'stroke-dasharray="6 5" fill="none" opacity="0.8"/>')
            if i < n - 1:                              # außen am Ring entlang zur nächsten Windung
                xn, yn = pt(r_aus, a + schritt + 0.0)
                weg += f'M {xz:.1f} {yz:.1f} Q {pt(r_aus + 6, a + schritt * 0.8)[0]:.1f} {pt(r_aus + 6, a + schritt * 0.8)[1]:.1f} {xn:.1f} {yn:.1f} '
            else:                                      # Ende: Draht geht nach außen weg
                xe, ye = pt(ra + 48, a + schritt * 0.55 + 0.10)
                out += (f'<path d="M {xz:.1f} {yz:.1f} L {xe:.1f} {ye:.1f}" stroke="{farbe}" stroke-width="4" '
                        f'fill="none" stroke-linecap="round"/>')
        out += (f'<path d="{weg}" stroke="{farbe}" stroke-width="4" fill="none" stroke-linecap="round" '
                f'stroke-linejoin="round"/>')
    # Nummern an den Windungen (innen im Loch), Anfang und Ende beschriften
    if n <= 16:
        for i in range(n):
            a = a0 + i * schritt + versatz
            x, y = pt(r_in - 22, a)
            out += _text(x, y + 5, str(i + 1), T.text, 13, fett=True)
    xs, ys = pt(ra + 62, a0 - 0.10 - band / 2)
    out += _text(xs - 6, ys - 6, "ANFANG", T.accent, 13, "end", True)
    a_end = a0 + (n - 1) * schritt + schritt * 0.55 + 0.10
    xe, ye = pt(ra + 62, a_end)
    out += _text(xe - 14, ye - 4, "ENDE", T.accent, 13, "end", True)
    # Erklärung rechts
    x0 = 395
    out += _text(x0, 70, titel, T.text, 15, "start", True)
    out += _text(x0, 100, f"{n} Windung{'en' if n != 1 else ''}", T.accent, 15, "start", True)
    if draehte > 1:
        out += _text(x0, 122, f"{draehte} Drähte als Band", T.accent, 13, "start", True)
    out += f'<line x1="{x0}" y1="150" x2="{x0 + 40}" y2="150" stroke="{T.accent}" stroke-width="4"/>'
    out += _text(x0 + 50, 155, "Draht liegt oben auf dem Ring", T.text, 13, "start")
    out += (f'<line x1="{x0}" y1="180" x2="{x0 + 40}" y2="180" stroke="{T.accent}" stroke-width="3" '
            f'stroke-dasharray="6 5"/>')
    out += _text(x0 + 50, 185, "Draht läuft unter dem Ring", T.text, 13, "start")
    out += _text(x0, 230, "So wickelst du:", T.dim, 13, "start", True)
    for k, zeile in enumerate(("1. Von außen über den Ring legen,", "2. durchs Loch stecken,",
                                "3. unter dem Ring zurück nach außen,",
                                "4. ein Stück weiter wieder von oben.", "Der Draht liegt dabei leicht schräg.",
                                "Das ist richtig so, es wird eine Schraube.")):
        out += _text(x0, 253 + k * 20, zeile, T.warn if k >= 4 else T.dim, 13, "start")
    return _rahmen(w, h, out)


# ------------------------------------------------------------------ Verdrahtung (Buchsen, Drahtenden, Masse)

def _punkt(x, y, farbe=None, r=5):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{farbe or T.text}"/>'


def _draht(d, farbe=None, breite=3):
    return (f'<path d="{d}" fill="none" stroke="{farbe or T.text}" stroke-width="{breite}" '
            f'stroke-linecap="round" stroke-linejoin="round"/>')


def _buchsen(hy, gy):
    """Eingangs- und Ausgangskasten mit heiss und Masse. Rueckgabe: SVG-Text."""
    out = (f'<rect x="10" y="70" width="130" height="{gy - 50}" rx="8" fill="none" stroke="{T.dim}" '
           f'stroke-dasharray="6 5"/>')
    out += _text(75, 92, "EINGANG", T.text, 13, fett=True) + _text(75, 108, "Buchse vom Funkgerät", T.dim, 11)
    out += _punkt(140, hy) + _text(132, hy - 8, "Mittelstift = heiß", T.text, 12, "end")
    out += _punkt(140, gy, T.dim) + _text(132, gy - 8, "Außenrand = Masse", T.dim, 12, "end")
    out += (f'<rect x="575" y="70" width="120" height="{gy - 50}" rx="8" fill="none" stroke="{T.dim}" '
            f'stroke-dasharray="6 5"/>')
    out += _text(635, 92, "AUSGANG", T.text, 13, fett=True) + _text(635, 108, "zur Antenne", T.dim, 11)
    out += _punkt(575, hy) + _text(585, hy - 8, "Draht (heiß)", T.text, 12, "start")
    out += _punkt(575, gy, T.dim) + _text(585, gy - 8, "Masse", T.dim, 12, "start")
    out += _text(585, gy + 8, "Gegengewicht/Erde", T.dim, 11, "start")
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
        out += _text(450, 215, "B2 geht zurück zum Mittelstift", T.dim, 12, "middle")
        unter = "A1 und B2 liegen beide am Mittelstift. A2 geht zum Draht. B1 geht an Masse."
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
        out += _text(445, 215, "B2 und C1 nur miteinander verbinden", T.dim, 12, "middle")
        unter = "A1 an Masse. A2 und B1 zusammen an den Mittelstift. B2 und C1 nur untereinander. C2 zum Draht."
    out += _text(350, 290, unter, T.text, 13)
    out += _text(350, 312, "Weiße Linien führen Hochfrequenz (heiß), graue Linien sind Masse.", T.dim, 12)
    return _rahmen(w, h, out)


def schema_efhw2(np_, ns, c_pf):
    """Verdrahtung des endgespeisten Uebertragers: kleine Wicklung, grosse Wicklung, Kondensator."""
    w, h = 700, 340
    hy, gy = 130, 245
    out = _buchsen(hy, gy)
    out += _draht(f"M 140 {gy} L 575 {gy}", T.dim)
    out += _draht(f"M 140 {hy} L 200 {hy}")
    out += _spule(200, hy, 90, T.accent, f"kleine Wicklung {np_} Wdg", 3)
    out += _draht(f"M 290 {hy} L 290 {gy}", T.dim) + _punkt(290, gy, T.dim)
    out += _draht(f"M 380 {hy} L 380 {gy}", T.dim) + _punkt(380, gy, T.dim)
    out += _spule(380, hy, 140, T.warn, f"große Wicklung {ns} Wdg", 6)
    out += _draht(f"M 520 {hy} L 575 {hy}") + _punkt(548, hy)
    out += _draht(f"M 548 {hy} L 548 175") + _kondensator(548, 175, T.warn) + _draht(f"M 548 191 L 548 {gy}", T.dim)
    out += _punkt(548, gy, T.dim)
    out += _text(538, 188, f"C ≈ {c_pf:.0f} pF", T.warn, 12, "end", True)
    for x, y, t, a in ((196, hy + 20, "P1", "end"), (296, hy + 20, "P2", "start"), (374, hy + 20, "S1", "end"),
                       (526, hy + 20, "S2", "start")):
        out += _text(x, y, t, T.text, 12, a, True)
    out += _text(350, 290, "P1 an den Mittelstift, P2 und S1 an Masse, S2 an den Draht. Kondensator von S2 nach Masse.",
                 T.text, 13)
    out += _text(350, 312, "Weiße Linien führen Hochfrequenz (heiß), graue Linien sind Masse.", T.dim, 12)
    return _rahmen(w, h, out)
