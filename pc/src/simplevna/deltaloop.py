"""Delta-Loop (Dreieck-Schleife, ganze Welle): Maße, Speisepunkt, Polarisation und Anpassung.

Reine Rechnung ohne Oberfläche, läuft auf Windows, Linux, Raspberry Pi und Mac gleich.

Quellen (Stand 2027-01-02, Abschrift in konzepte/antennentypen-daten.md):
  Umfang   ARRL-Formel für Quad und Schleife: 1005 / f(MHz) Fuß = 306,3 / f(MHz) Meter (gleiche Basis wie der
           Faktor 306 der Antennenliste). Cebik W4RNL (Antennas from the Ground Up) und PI4LDN zeigen: Über
           Grund wird die Schleife etwas länger als die Formel (1 bis 5 Prozent), blanker Draht länger als isolierter.
  Formen   Cebik, gup17: rechtwinklig 141 ft Umfang bei 58,4 ft Basis und 29,2 ft Höhe (Basis = 2 x Höhe);
           gleichseitig 144 ft bei 48 ft Basis und 41,5 ft Höhe.
  Impedanz Cebik, gup17 (in Mitte der Basis gespeist): gleichseitig 105 bis 135 Ω, rechtwinklig 170 bis 220 Ω.
  Speisung Cebik, vdelt (Modell 40 m, Speisepunkt und Polarisation):
           Basis unten, Mitte -> waagerecht; Spitze unten (Basis oben) -> waagerecht; untere Ecke -> waagerecht
           (vorwiegend, mit etwas senkrechtem Anteil); Speisepunkt ein Viertel Wellenlänge von der Spitze -> vorwiegend
           senkrecht (G3PTO: Lage nicht kritisch innerhalb etwa 5 Prozent).
  Anpassung DK7ZB: 110-Ω-Delta-Loop an 50 Ω über ein Viertelwellen-Stück 75-Ω-Kabel (RG-59).
"""
import math

from .i18n import _t

C0 = 299_792_458.0
FAKTOR = 1005 / 3.28084          # 306,3 Meter x MHz (1005 Fuß x MHz)

FORMEN = ("gleichseitig", "rechtwinklig", "eigene")
SPEISUNGEN = ("basis_mitte", "ecke", "spitze", "senkrecht")


def formen_texte():
    return {"gleichseitig": _t("Gleichseitig (alle drei Seiten gleich lang)"),
            "rechtwinklig": _t("Rechtwinklig (Spitze oben mit 90 Grad, Basis doppelt so lang wie die Höhe)"),
            "eigene": _t("Eigene Basislänge (du gibst die waagerechte Seite vor)")}


def speisungs_texte():
    return {"basis_mitte": _t("Waagerecht gespeist: in der Mitte der unteren Seite (Basis)"),
            "ecke": _t("Waagerecht gespeist: in einer unteren Ecke"),
            "spitze": _t("Waagerecht gespeist: in der unteren Spitze (Basis oben)"),
            "senkrecht": _t("Senkrecht gespeist: auf einer Seite, ein Viertel Wellenlänge von der Spitze")}


def umfang(f_mhz):
    """Umfang in Metern für Draht in der Luft (freie Formel)."""
    return FAKTOR / f_mhz


def seiten(f_mhz, form="gleichseitig", basis=None):
    """Liefert (Basis, linke Seite, rechte Seite, Höhe) in Metern. Bei 'eigene' gilt die vorgegebene Basis
    (waagerechte Seite); gibt es dazu kein Dreieck, wird None zurückgegeben."""
    p = umfang(f_mhz)
    if form == "gleichseitig":
        a = p / 3
        return a, a, a, a * math.sqrt(3) / 2
    if form == "rechtwinklig":
        schenkel = p / (2 + math.sqrt(2))
        b = schenkel * math.sqrt(2)
        return b, schenkel, schenkel, b / 2
    if basis is None or not 0 < basis < p / 2:
        return None
    s = (p - basis) / 2
    return basis, s, s, math.sqrt(s * s - (basis / 2) ** 2)


def impedanz_bereich(form):
    """Ungefährer Fußpunktwiderstand (Ω), Cebik gup17, Speisung in der Mitte der Basis; None = unbekannt."""
    return {"gleichseitig": (105.0, 135.0), "rechtwinklig": (170.0, 220.0)}.get(form)


def polarisation(speisung):
    if speisung == "senkrecht":
        return _t("überwiegend senkrecht")
    return _t("waagerecht")


def speisepunkt_abstand(f_mhz):
    """Abstand des senkrechten Speisepunkts von der Spitze, entlang des Drahtes, in Metern (ein Viertel Wellenlänge)."""
    return C0 / (f_mhz * 1e6) / 4


def viertelwelle(f_mhz, vf):
    return C0 / (f_mhz * 1e6) / 4 * vf


def transformator(z_last, z_soll=50.0):
    """Wellenwiderstand des Viertelwellen-Stücks, das z_last auf z_soll bringt."""
    return math.sqrt(z_last * z_soll)


def swr_nach_stueck(z_last, z0=75.0):
    """SWR an 50 Ω hinter einem Viertelwellen-Stück mit Wellenwiderstand z0 (Last rein ohmsch)."""
    zin = z0 * z0 / z_last
    return max(zin / 50.0, 50.0 / zin)


def swr_ohne(z_last):
    return max(z_last / 50.0, 50.0 / z_last)
