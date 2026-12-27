"""Rechenkern des Bau-Assistenten (ohne Oberflaeche).

Alle Zahlen sind Schaetzwerte aus Herstellerdaten (Durchschnitt). Erst die Messung am fertigen Bauteil zeigt,
was wirklich herauskommt.

Ringmodell (Ferrit): fuer N Windungen auf einem Ring (m Ringe aufeinander)
    Z = m * N^2 * 2 pi f * mu0 * Ae/le * (mu'' + j mu')
mit mu', mu'' der Fair-Rite-Kurve des Materials und Ae, le des Rings (Amidon-Tabelle). Parallel dazu liegt die
Windungskapazitaet (Annahme: 1 pF + 0,4 pF je Windung).

Uebertrager (Unun, endgespeist): die Magnetisierungsimpedanz Zm = N^2 * z1 liegt parallel zur Quelle. Der Kern
verschluckt dadurch die Leistung 10 log(1 + Gm * Rquelle) dB, ausserdem entsteht ein SWR an der Quelle.
Obere Grenze: Leitungslaenge der Wicklung kleiner als ein Achtel der Wellenlaenge (Ruthroff).
Erwaermung: dT = (Verlust in mW / Oberflaeche in cm2)^0,833 (Faustformel von Magnetics Inc.).
"""
from .i18n import _t

import math
from dataclasses import dataclass

import numpy as np

from . import baudaten as D
from . import baumaterial as M

MU0 = 4e-7 * math.pi
C0 = D.C0


# ------------------------------------------------------------------ Ringe und Material

@dataclass
class Ring:
    name: str
    od: float          # mm
    id: float
    h: float
    le: float          # cm
    ae: float          # cm2
    ve: float          # cm3
    al: dict           # Material -> nH (Amidon)

    @property
    def k(self):
        """mu0 * Ae / le in Henry (Windung hoch zwei, ohne mu)."""
        return MU0 * self.ae * 1e-4 / (self.le * 1e-2)

    def flaeche_cm2(self, stack=1):
        """Aeussere Oberflaeche des Ringstapels in cm2."""
        h = self.h * stack
        mm2 = 2 * math.pi / 4 * (self.od ** 2 - self.id ** 2) + math.pi * h * (self.od + self.id)
        return mm2 / 100.0


def ring(name):
    od, idm, h, le, ae, ve, al = D.FERRITE[name]
    return Ring(name, od, idm, h, le, ae, ve, al)


def rings():
    return list(D.FERRITE)


def materials():
    return list(M.DATA)


def mu_at(material, f):
    """(mu', mu'') bei f (Hz), Skalar oder Feld. Ausserhalb von 100 kHz bis 1 GHz wird der Rand genommen."""
    arr = np.atleast_1d(np.asarray(f, float))
    _hi, m1, m2 = M.DATA[material]
    lf = np.log(np.clip(arr, M.FREQ[0], M.FREQ[-1]))
    a = np.interp(lf, np.log(M.FREQ), m1)
    b = np.interp(lf, np.log(M.FREQ), m2)
    return (float(a[0]), float(b[0])) if np.ndim(f) == 0 else (a, b)


def cp_pf(turns):
    """Geschaetzte Windungskapazitaet in pF (Annahme, bitte messen)."""
    return 1.0 + 0.4 * turns


def z_ring(r, material, f, turns, stack=1, cp=None):
    """Komplexe Impedanz in Ohm. cp in pF (None = Schaetzung, 0 = ohne Kapazitaet)."""
    f = np.asarray(f, float)
    m1, m2 = mu_at(material, f)
    w = 2 * math.pi * f
    z = stack * turns ** 2 * w * r.k * (m2 + 1j * m1)
    c = cp_pf(turns) if cp is None else cp
    if c > 0:
        zc = 1.0 / (1j * w * c * 1e-12)
        z = z * zc / (z + zc)
    return z


def al_modell(r, material):
    """AL in nH nach Modell aus mu' bei 100 kHz (nur zum Vergleich mit Amidon)."""
    m1, _ = mu_at(material, 1e5)
    return r.k * m1 * 1e9


def al_abweichung(r, material):
    """Modell gegen Amidon-AL in Prozent (None, wenn Amidon dazu nichts angibt)."""
    ref = r.al.get(material)
    if not ref:
        return None
    return (al_modell(r, material) / ref - 1) * 100


# ------------------------------------------------------------------ Mantelwellensperre

FUELLFAKTOR_KABEL = 0.30    # Anteil der Lochflaeche, den das Kabel ausfuellen darf (Erfahrungswert)


def max_windungen_kabel(r, kabel_od):
    """Wie viele Kabeldurchgaenge passen durch das Loch?"""
    return max(0, int(FUELLFAKTOR_KABEL * (r.id / kabel_od) ** 2))


def kabel_passt(r, kabel_od):
    return kabel_od <= 0.8 * r.id


def band_punkte(name):
    lo, hi = D.BANDGRENZEN[name]
    return np.array([lo, math.sqrt(lo * hi), hi])


def kabellaenge_mm(r, windungen, stack=1, zugabe=300):
    """Kabel fuer die Wicklung: je Windung eine Runde um den Ringquerschnitt plus Anschlussenden."""
    per_turn = 2 * r.h * stack + (r.od - r.id) + 6
    return windungen * per_turn + zugabe


def drossel_tabelle(r, material, stack, baender, nmax, cp=None):
    """{Windungen: [kleinste |Z| je Band]} fuer 1..nmax Windungen."""
    out = {}
    for n in range(1, nmax + 1):
        row = []
        for b in baender:
            z = np.abs(z_ring(r, material, band_punkte(b), n, stack, cp))
            row.append(float(z.min()))
        out[n] = row
    return out


@dataclass
class Drossel:
    ring: Ring
    material: str
    stack: int
    windungen: int
    n_max: int
    baender: list
    z_je_band: list        # kleinste |Z| im Band
    r_je_band: list
    x_je_band: list
    ziel: float
    stufe: int             # 0 gut, 1 mittel, 2 schlecht
    schlechtestes: str
    kabellaenge: float
    passt: bool
    cp: float


def stufe_fuer(z, ziel, mittel=None):
    mittel = mittel if mittel is not None else ziel / 3
    return 0 if z >= ziel else 1 if z >= mittel else 2


def drossel(r, material, stack, windungen, kabel_od, baender, ziel=1500.0, cp=None):
    nmax = max_windungen_kabel(r, kabel_od)
    zs, rs, xs = [], [], []
    for b in baender:
        pts = band_punkte(b)
        z = z_ring(r, material, pts, windungen, stack, cp)
        k = int(np.argmin(np.abs(z)))
        zs.append(float(abs(z[k])))
        rs.append(float(z[k].real))
        xs.append(float(z[k].imag))
    worst = int(np.argmin(zs))
    return Drossel(r, material, stack, windungen, nmax, list(baender), zs, rs, xs, ziel,
                   stufe_fuer(min(zs), ziel), baender[worst], kabellaenge_mm(r, windungen, stack) / 1000.0,
                   windungen <= nmax and kabel_passt(r, kabel_od), cp_pf(windungen) if cp is None else cp)


def beste_windungen(r, material, stack, kabel_od, baender, ziel=1500.0):
    """Kleinste Windungszahl, die das Ziel auf allen Baendern schafft; sonst die mit dem besten Schlechtesten.
    Gibt (Windungen, erreicht) zurueck; Windungen 0, wenn das Kabel nicht passt."""
    nmax = max_windungen_kabel(r, kabel_od)
    if nmax < 1 or not kabel_passt(r, kabel_od):
        return 0, False
    tab = drossel_tabelle(r, material, stack, baender, nmax)
    for n in range(1, nmax + 1):
        if min(tab[n]) >= ziel:
            return n, True
    best = max(tab, key=lambda n: min(tab[n]))
    return best, False


def alternativen(r_name, kabel_od, baender, ziel=1500.0, ringe=None, stapel=(1, 2, 3), materialien=None):
    """Was kaeme mit anderem Material oder gestapelten Ringen heraus? Liste nach bestem schlechtesten Band."""
    ringe = ringe or [r_name]
    out = []
    for rn in ringe:
        rr = ring(rn)
        for mat in materialien or materials():
            if rr.al.get(mat) is None and mat not in ("31",):   # nur Materialien, die Amidon fuer den Ring fuehrt (31 geht per Modell)
                continue
            for st in stapel:
                n, ok = beste_windungen(rr, mat, st, kabel_od, baender, ziel)
                if n == 0:
                    continue
                d = drossel(rr, mat, st, n, kabel_od, baender, ziel)
                out.append((min(d.z_je_band), rn, mat, st, n, ok))
    out.sort(reverse=True)
    return out


# ------------------------------------------------------------------ Uebertrager (Unun, endgespeist)

@dataclass
class Trafo:
    ring: Ring
    material: str
    stack: int
    n_fluss: int           # Windungen der Wicklung, die den Kernfluss bestimmt
    f_unten: float
    verlust_db: np.ndarray
    swr: np.ndarray
    freqs: np.ndarray
    b_gauss: float
    b_anteil: float        # B / Saettigung
    erwaermung: float      # Kelvin bei der Leistung (schlechtester Punkt)
    f_oben: float          # Hz, Achtelwellen-Grenze
    f_unten_ok: float      # kleinste Frequenz mit Verlust <= 0,5 dB, sonst 0
    drahtlaenge: float     # m je Wicklung
    passt: bool
    stufe: int


def verlust_und_swr(r, material, stack, n_fluss, rquelle, f):
    f = np.asarray(f, float)
    zm = z_ring(r, material, f, n_fluss, stack, cp=0)
    ym = 1.0 / zm
    loss = 10 * np.log10(1 + ym.real * rquelle)
    y0 = 1.0 / rquelle
    y = y0 + ym
    gamma = np.abs((y0 - y) / (y0 + y))
    gamma = np.minimum(gamma, 0.999)
    return loss, (1 + gamma) / (1 - gamma)


def erwaermung_k(r, stack, leistung_w, verlust_db):
    anteil = 1 - 10 ** (-verlust_db / 10)
    p_mw = leistung_w * anteil * 1000.0
    return (p_mw / r.flaeche_cm2(stack)) ** 0.833


def trafo(r, material, stack, n_fluss, rquelle, f_unten, f_oben_band, leistung, durchgaenge, draht_aussen,
          drahtlaenge_m, vf=0.7):
    f = np.geomspace(max(f_unten, 1e5), max(f_oben_band, f_unten * 1.01), 24)
    loss, swr = verlust_und_swr(r, material, stack, n_fluss, rquelle, f)
    v = math.sqrt(leistung * rquelle)
    b_t = v / (4.44 * f_unten * n_fluss * r.ae * 1e-4 * stack)
    b_g = b_t * 1e4
    b_sat = D.B_SAETTIGUNG.get(material, 3000)
    ok = np.where(loss <= 0.5)[0]
    f_ok = float(f[ok[0]]) if len(ok) else 0.0
    dt = erwaermung_k(r, stack, leistung, float(loss.max()))
    f_hi = vf * C0 / (8 * drahtlaenge_m)
    passt = durchgaenge * math.pi * draht_aussen ** 2 / 4 <= 0.4 * math.pi * r.id ** 2 / 4
    stufe = 0
    if loss[0] > 0.5 or swr[0] > 1.5 or b_g / b_sat > 0.10 or dt > 40:
        stufe = 1
    if loss[0] > 1.5 or swr[0] > 2.5 or b_g / b_sat > 0.25 or dt > 70 or not passt:
        stufe = 2
    return Trafo(r, material, stack, n_fluss, f_unten, loss, swr, f, b_g, b_g / b_sat, dt, f_hi, f_ok,
                 drahtlaenge_m, passt, stufe)


def windungslaenge_mm(r, stack=1, zugabe=4):
    return 2 * r.h * stack + (r.od - r.id) + zugabe


def beste_unun_windungen(r, material, stack, rquelle, f_unten, f_oben_band, leistung, draht_aussen,
                         wicklungen, vf=0.7):
    """Waehlt die Windungszahl, die Verlust und Hochfrequenzgrenze am besten vereinbart."""
    best = None
    for n in range(1, 40):
        laenge = (n * windungslaenge_mm(r, stack) + 60) / 1000.0
        durch = wicklungen * n
        t = trafo(r, material, stack, n, rquelle, f_unten, f_oben_band, leistung, durch, draht_aussen, laenge, vf)
        if not t.passt:
            break
        ok = t.stufe == 0 and t.f_oben >= f_oben_band
        score = (ok, -abs(n - 8) * 0 - t.verlust_db[0], t.f_oben >= f_oben_band, -n)
        if best is None or (ok, t.f_oben >= f_oben_band, -t.verlust_db[0]) > best[0]:
            best = ((ok, t.f_oben >= f_oben_band, -t.verlust_db[0]), t, n)
            if ok:
                break
    return (best[2], best[1]) if best else (0, None)


# ------------------------------------------------------------------ Filter

E12 = (1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2)


def e12_werte(dekaden=(1, 10, 100, 1000, 10000)):
    return [v * d for d in dekaden for v in E12]


def kondensator_vorschlag(c_pf):
    """Naechster E12-Wert; wenn die Abweichung mehr als 3 Prozent betraegt, zwei parallele E12-Werte."""
    werte = e12_werte()
    best = min(werte, key=lambda v: abs(v - c_pf))
    err = (best / c_pf - 1) * 100
    if abs(err) <= 3:
        return [best], best, err
    pair = None
    for a in werte:
        for b in werte:
            if b < a or a + b > c_pf * 1.05:
                continue
            e = ((a + b) / c_pf - 1) * 100
            if pair is None or abs(e) < abs(pair[2]):
                pair = ([a, b], a + b, e)
    if pair and abs(pair[2]) < abs(err):
        return pair
    return [best], best, err


def prototyp(n, art="butter", welligkeit_db=0.1):
    """Tiefpass-Prototyp g1..gn (n ungerade), abgeschlossen mit 1."""
    if art == "butter":
        return [2 * math.sin((2 * k - 1) * math.pi / (2 * n)) for k in range(1, n + 1)]
    beta = math.log(1 / math.tanh(welligkeit_db / 17.37))
    gamma = math.sinh(beta / (2 * n))
    a = [math.sin((2 * k - 1) * math.pi / (2 * n)) for k in range(1, n + 1)]
    b = [gamma ** 2 + math.sin(k * math.pi / n) ** 2 for k in range(1, n + 1)]
    g = [2 * a[0] / gamma]
    for k in range(2, n + 1):
        g.append(4 * a[k - 2] * a[k - 1] / (b[k - 2] * g[k - 2]))
    return g


def tiefpass_bauteile(fc, n=5, art="butter", welligkeit_db=0.1, r=50.0):
    """Pi-Tiefpass (beginnt und endet mit Kondensator gegen Masse). Gibt [("C", F), ("L", H), ...]."""
    w = 2 * math.pi * fc
    g = prototyp(n, art, welligkeit_db)
    out = []
    for k, gk in enumerate(g):
        out.append(("C", gk / (r * w)) if k % 2 == 0 else ("L", gk * r / w))
    return out


def bandpass_bauteile(f0, bandbreite, n=3, art="butter", welligkeit_db=0.1, r=50.0):
    """Bandpass aus dem Tiefpass-Prototyp: Nebenzweig = Parallelkreis, Laengszweig = Reihenkreis.
    Gibt [("P", L, C), ("S", L, C), ...] (P parallel gegen Masse, S in Reihe)."""
    w0 = 2 * math.pi * f0
    dw = 2 * math.pi * bandbreite
    g = prototyp(n, art, welligkeit_db)
    out = []
    for k, gk in enumerate(g):
        if k % 2 == 0:   # Nebenzweig (Kondensator im Tiefpass)
            c = gk / (r * dw)
            l = r * dw / (w0 ** 2 * gk)
            out.append(("P", l, c))
        else:            # Laengszweig (Spule im Tiefpass)
            l = gk * r / dw
            c = dw / (w0 ** 2 * gk * r)
            out.append(("S", l, c))
    return out


def antwort(zweige, f, r=50.0, q_spule=None):
    """S21 und S11 in dB einer Kette aus Zweigen (siehe unten) mit r an beiden Seiten.
    Zweige: ("C", F) gegen Masse, ("L", H) in Reihe, ("P", L, C) Parallelkreis gegen Masse, ("S", L, C) Reihenkreis.
    q_spule: unbelastete Spulengute (Verluste) oder None."""
    f = np.asarray(f, float)
    w = 2 * math.pi * f
    a = np.ones_like(f, dtype=complex)
    b = np.zeros_like(a)
    c = np.zeros_like(a)
    d = np.ones_like(a)

    def rl(l):
        return w * l / q_spule if q_spule else 0.0

    def serie(z):
        nonlocal a, b, c, d
        # Matrix [[1,z],[0,1]] von rechts multipliziert: A'=A, B'=A*z+B, C'=C, D'=C*z+D
        b, d = a * z + b, c * z + d

    def nebenzweig(y):
        nonlocal a, b, c, d
        a, b, c, d = a + b * y, b, c + d * y, d
    for z in zweige:
        kind = z[0]
        if kind == "C":
            nebenzweig(1j * w * z[1])
        elif kind == "L":
            serie(1j * w * z[1] + rl(z[1]))
        elif kind == "P":
            y = 1.0 / (1j * w * z[1] + rl(z[1])) + 1j * w * z[2]
            nebenzweig(y)
        elif kind == "S":
            serie(1j * w * z[1] + rl(z[1]) + 1.0 / (1j * w * z[2]))
    den = a + b / r + c * r + d
    s21 = 2.0 / den
    s11 = (a + b / r - c * r - d) / den
    return 20 * np.log10(np.maximum(np.abs(s21), 1e-12)), 20 * np.log10(np.maximum(np.abs(s11), 1e-12))


def spulenwindungen(l_h, al_nh):
    """Windungszahl (Dezimalzahl) fuer eine Spule: L = AL * N^2."""
    return math.sqrt(l_h * 1e9 / al_nh)


def max_windungen_einlagig(innen_mm, draht_aussen_mm):
    return int(0.8 * math.pi * innen_mm / draht_aussen_mm)


def draht_fuer(strom_a):
    for cu, aussen, imax in D.DRAHT:
        if imax >= strom_a:
            return cu, aussen
    return D.DRAHT[-1][0], D.DRAHT[-1][1]


def spule_waehlen(l_h, strom_a, mischung="2", kleinste_windungen=7):
    """Kleinsten Eisenpulverring, auf den die Spule mit sinnvoller Windungszahl passt.
    Gibt dict mit Kern, Windungen, echte Induktivitaet, Draht oder None."""
    cu, aussen = draht_fuer(strom_a)
    suffix = "-" + mischung
    kandidaten = [(n, v) for n, v in D.EISENPULVER.items() if n.endswith(suffix)]
    kandidaten.sort(key=lambda kv: kv[1][0] ** 2 * kv[1][2])
    for name, (od, idm, h, al) in kandidaten:
        n_ex = spulenwindungen(l_h, al)
        n = round(n_ex)
        if n < kleinste_windungen:
            continue
        if n > max_windungen_einlagig(idm, aussen):
            continue
        l_echt = al * n * n * 1e-9
        if abs(l_echt / l_h - 1) > 0.10:
            continue
        laenge = n * (2 * h + (od - idm) + 4) / 1000.0 + 0.06
        return dict(kern=name, windungen=n, l_soll=l_h, l_echt=l_echt, abw=(l_echt / l_h - 1) * 100,
                    draht=cu, draht_aussen=aussen, drahtlaenge=laenge, al=al)
    if kleinste_windungen > 4:
        return spule_waehlen(l_h, strom_a, mischung, kleinste_windungen=4)
    return luftspule(l_h, aussen, cu)


def luftspule(l_h, draht_aussen, cu, d_mm=15.0):
    """Luftspule auf einem Dorn (Wheeler, Windungen mit Abstand ~ 1,5 Drahtdicken)."""
    d_in = d_mm / 25.4
    n = 2
    for n in range(2, 60):
        l_in = n * draht_aussen * 1.5 / 25.4
        l_uh = (d_in * n) ** 2 / (18 * d_in + 40 * l_in)
        if l_uh * 1e-6 >= l_h:
            break
    l_in = n * draht_aussen * 1.5 / 25.4
    l_echt = (d_in * n) ** 2 / (18 * d_in + 40 * l_in) * 1e-6
    laenge = n * math.pi * (d_mm + draht_aussen) / 1000.0 + 0.06
    return dict(kern=_t("Luftspule"), windungen=n, l_soll=l_h, l_echt=l_echt, abw=(l_echt / l_h - 1) * 100,
                draht=cu, draht_aussen=draht_aussen, drahtlaenge=laenge, al=None, dorn_mm=d_mm,
                laenge_mm=n * draht_aussen * 1.5)


def filter_entwurf(art, fc, n=5, typ="butter", welligkeit_db=0.1, leistung=100.0, mischung="2", r=50.0,
                   f0=None, bandbreite=None):
    """Kompletter Entwurf: Sollwerte, echte Bauteile (E12 und Windungen), berechnete Kurve."""
    strom = math.sqrt(leistung / r) * 1.5      # Reserve fuer SWR
    teile = []
    ideal = []
    real = []
    if art == "tiefpass":
        elems = tiefpass_bauteile(fc, n, typ, welligkeit_db, r)
        for kind, v in elems:
            if kind == "C":
                vor, summe, err = kondensator_vorschlag(v * 1e12)
                teile.append(dict(kind="C", soll=v, vorschlag=vor, echt=summe * 1e-12, abw=err))
                ideal.append(("C", v))
                real.append(("C", summe * 1e-12))
            else:
                s = spule_waehlen(v, strom, mischung)
                teile.append(dict(kind="L", soll=v, spule=s, echt=(s["l_echt"] if s else v), abw=(s["abw"] if s else 0.0)))
                ideal.append(("L", v))
                real.append(("L", s["l_echt"] if s else v))
    else:
        elems = bandpass_bauteile(f0, bandbreite, n, typ, welligkeit_db, r)
        for kind, l, c in elems:
            vor, summe, err = kondensator_vorschlag(c * 1e12)
            s = spule_waehlen(l, strom, mischung)
            teile.append(dict(kind=kind, soll_l=l, soll_c=c, vorschlag=vor, echt_c=summe * 1e-12, abw_c=err,
                              spule=s, echt_l=(s["l_echt"] if s else l), abw_l=(s["abw"] if s else 0.0)))
            ideal.append((kind, l, c))
            real.append((kind, s["l_echt"] if s else l, summe * 1e-12))
    return dict(art=art, teile=teile, ideal=ideal, real=real, strom=strom, spannung=math.sqrt(2 * leistung * r))
