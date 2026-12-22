"""Bau-Assistent: macht aus den Rechenergebnissen ein Rezept in einfacher Sprache.

Jedes Rezept hat: Ampel (0 gruen, 1 gelb, 2 rot), Kurzurteil, Zahlen, Alternativen, Schritte (mit Warum-Kaesten
und "Das geht schief, wenn ..."), Pruefschritte mit dem Messgeraet und Bilder (SVG)."""

import math
import re
from dataclasses import dataclass, field

import numpy as np

from . import baubilder as pic
from . import baudaten as D
from . import baurechner as R

ZIELE = (
    "Mantelwellensperre (Strom-Balun 1:1)",
    "Unun 4:1 (Ruthroff)",
    "Unun 9:1 (Ruthroff)",
    "Endgespeister Übertrager 49:1",
    "Endgespeister Übertrager 64:1",
    "Tiefpass (Oberwellenfilter)",
    "Bandpass",
)

HAFTUNG = ("Testphase. Dieser Bau-Assistent ist neu. Alles hier ist ohne Gewähr, ohne Haftung. Du baust auf eigene "
           "Verantwortung. Mit Sendeleistung kann ein falsch gebautes Teil heiß werden oder kaputtgehen. Fang mit "
           "wenig Leistung an und prüfe nach.")
DURCHSCHNITT = ("Das sind Durchschnittswerte aus Herstellerangaben. Jeder Ring ist etwas anders. Erst das "
                "Nachmessen zeigt, ob bei deinem Bauteil wirklich alles stimmt.")
BEZUG = ("Wo bekomme ich die Teile? Ferrit- und Eisenpulverringe gibt es zum Beispiel bei amidon.de "
         "(das ist nur ein Hinweis auf eine Bezugsquelle, kein Test des Händlers).")
ISOLIEREN = ("Dein Ringmaterial ({m}) leitet ein wenig Strom (Mangan-Zink). Umwickle den Ring zuerst mit "
             "einer Lage Isolierband oder Kaptonband, sonst kann der Draht Kurzschluss zum Kern haben.")


MASSE_HILFE = ("Was ist Masse? Masse ist der äußere Metallrand der Buchse (der Schirm des Koaxkabels), nicht der "
               "Stift in der Mitte. Im Gehäuse sind das die Metallteile, an denen der Buchsenrand festgeschraubt ist. "
               "Auch die zweite Klemme am Ausgang (Erde oder Gegengewicht) kommt an diese Masse.")
FINDEN = ("Wie finde ich Anfang und Ende? Anfang ist das Drahtende, das du beim Wickeln zuerst durchs Loch gesteckt "
          "hast, Ende ist das andere. Die Farben oder das Klebeband aus dem Wickelschritt "
          "sagen dir, welches Ende welches ist. Sind die Enden nicht mehr zu unterscheiden, wickle neu, denn mit "
          "vertauschten Enden funktioniert der Übertrager nicht.")


@dataclass
class Schritt:
    titel: str
    text: str
    warum: str = ""
    schief: str = ""
    bild: str = ""


@dataclass
class Plan:
    ziel: str
    ampel: int
    kurz: str
    erklaerung: str = ""
    zahlen: list = field(default_factory=list)
    alternativen: list = field(default_factory=list)
    warnungen: list = field(default_factory=list)
    schritte: list = field(default_factory=list)
    messen: list = field(default_factory=list)
    bilder: list = field(default_factory=list)   # SVG-Texte fuer das Ergebnis
    liste: list = field(default_factory=list)    # Einkaufszettel


_DEZ = re.compile(r"(?<=\d)\.(?=\d)")


def eindeutschen(x):
    """Dezimalpunkte in allen Texten eines Plans durch Kommas ersetzen (Bilder bleiben unberührt)."""
    if isinstance(x, str):
        return _DEZ.sub(",", x)
    if isinstance(x, tuple):
        return tuple(eindeutschen(i) for i in x)
    if isinstance(x, list):
        return [eindeutschen(i) for i in x]
    if hasattr(x, "__dataclass_fields__"):
        for k in x.__dataclass_fields__:
            if k not in ("bild", "bilder"):
                setattr(x, k, eindeutschen(getattr(x, k)))
    return x


AMPEL_TEXT = ("Geht", "Geht mit Abstrichen", "Geht so nicht")


def mhz(f):
    return f"{f / 1e6:.4g} MHz"


def _mat_name(m):
    return D.MATERIAL_NAMEN.get(m, m)


def _ring_text(r, m, stack):
    s = f"{stack} × " if stack > 1 else ""
    return f"{s}{r.name}-{m}"


def _warnungen_material(m):
    w = []
    if m in D.LEITENDE:
        w.append(ISOLIEREN.format(m=m))
    return w


def _tape_hinweis(r):
    return ("Der Ring wird bei Leistung warm. Ferrite verlieren bei hoher Temperatur ihre Wirkung (der Curie-Punkt von "
            "Material 43 liegt bei etwa 130 °C, andere Sorten anders), und schon deutlich darunter steigen die "
            "Verluste. Fass den Ring nach dem ersten Test mit Leistung an: ist er nur handwarm, ist alles gut. Wird er "
            "zu heiß zum Anfassen, nimm einen größeren Ring, stapele mehr Ringe oder sende mit weniger Leistung.")


def _abstriche(t, f_oben_band, leistung):
    """Warum ein Unun nicht ganz gruen ist (gleiche Grenzen wie baurechner.trafo)."""
    g = []
    if t.verlust_db[0] > 0.5:
        g.append(f"im tiefsten Band gehen {t.verlust_db[0]:.1f} dB im Ring verloren (besser: unter 0,5 dB)")
    if t.swr[0] > 1.5:
        g.append(f"das SWR durch den Ring liegt im tiefsten Band bei {t.swr[0]:.1f} (besser: unter 1,5)")
    if t.b_anteil > 0.10:
        g.append(f"der Kern ist mit {t.b_anteil * 100:.0f} % der Sättigung stark belastet")
    if t.erwaermung > 40:
        g.append(f"der Ring wird bei {leistung:g} W etwa {t.erwaermung:.0f} K wärmer (besser: unter 40 K, zum Beispiel "
                 "zwei Ringe stapeln oder weniger Leistung)")
    if f_oben_band > t.f_oben:
        g.append("der Draht ist für dein höchstes Band zu lang")
    if not t.passt:
        g.append("der Draht passt nur knapp durchs Loch")
    return g


def _widerstand_vorschlag(r_ohm):
    """Zwei E12-Widerstaende in Reihe, die zusammen etwa r_ohm ergeben."""
    e = R.e12_werte(dekaden=(1, 10, 100, 1000))
    a = max((x for x in e if x <= r_ohm), default=None)
    if a is None:
        return f"{r_ohm:g} Ω"
    rest = r_ohm - a
    if rest < 0.02 * r_ohm:
        return f"ein Widerstand mit {a:g} Ω"
    b = min(e, key=lambda x: abs(x - rest))
    return f"{a:g} Ω + {b:g} Ω in Reihe (zusammen {a + b:g} Ω)"


def _kondensator_kv(leistung, verhaeltnis, rquelle=50.0):
    """Mindest-Spannungsfestigkeit in kV: doppelte Spitzenspannung als Reserve (SWR), mindestens 1 kV."""
    spitze = math.sqrt(2 * leistung * rquelle * verhaeltnis)
    return max(1.0, math.ceil(2 * spitze / 500) * 0.5)


# ------------------------------------------------------------------ Mantelwellensperre

def plan_drossel(ringname, material, stack, kabel_od, baender, ziel=1500.0, last_ohm=None, kabel_name=""):
    r = R.ring(ringname)
    if not baender:
        return Plan(ZIELE[0], 2, "Bitte mindestens ein Band wählen.")
    if material not in r.al and material not in R.materials():
        return Plan(ZIELE[0], 2, "Dieses Material kenne ich nicht.")
    if last_ohm:
        ziel = max(ziel, 10 * last_ohm)
    if not R.kabel_passt(r, kabel_od):
        alt = R.alternativen(ringname, kabel_od, baender, ziel)
        p = Plan(ZIELE[0], 2,
                 f"Das Kabel ({kabel_od:g} mm) passt nicht durch das Loch von {r.name} ({r.id:g} mm).",
                 "Das Kabel muss mindestens ein paar Mal durch das Loch gehen. Dafür muss das Loch deutlich größer "
                 "sein als das Kabel.")
        p.alternativen = _alt_text(R.alternativen(ringname, kabel_od, baender, ziel, ringe=R.rings()))
        return p
    n, ok = R.beste_windungen(r, material, stack, kabel_od, baender, ziel)
    d = R.drossel(r, material, stack, max(n, 1), kabel_od, baender, ziel)
    p = Plan(ZIELE[0], d.stufe, "")
    namen = ", ".join(baender)
    stufen = AMPEL_TEXT[d.stufe]
    p.kurz = (f"{stufen}: {_ring_text(r, material, stack)} mit {d.windungen} Windung{'en' if d.windungen != 1 else ''}"
              f"{' (mehr passen nicht durch das Loch)' if d.windungen >= d.n_max else ''}.")
    p.erklaerung = (f"Eine Mantelwellensperre bremst Strom, der außen auf dem Kabelmantel läuft. Das schafft sie, wenn "
                    f"ihr Widerstand (Impedanz) hoch ist. Ziel: mindestens {ziel:g} Ω auf allen deinen Bändern "
                    f"({namen}). Dein Bauteil schafft im schlechtesten Band ({d.schlechtestes}) "
                    f"{min(d.z_je_band):.0f} Ω.")
    p.zahlen = [(b, f"{z:.0f} Ω  (Wirkanteil {rr:.0f} Ω, Blindanteil {x:+.0f} Ω)")
                for b, z, rr, x in zip(d.baender, d.z_je_band, d.r_je_band, d.x_je_band)]
    p.zahlen.append(("Kabellänge", f"etwa {d.kabellaenge:.2f} m werden zum Wickeln gebraucht"))
    p.zahlen.append(("Platz im Ring für höchstens", f"{d.n_max} Windungen (mehr Kabel passen nicht durchs Loch; viele sind nicht automatisch besser)"))
    if d.stufe:
        p.alternativen = _alt_text(R.alternativen(ringname, kabel_od, baender, ziel, ringe=R.rings()))
    p.warnungen += _warnungen_material(material)
    p.warnungen.append("Bei sehr vielen Windungen auf einem Ring wird die Sperre bei hohen Bändern schlechter, "
                       "weil die Windungen sich wie ein Kondensator verhalten. Mehr ist nicht immer besser.")
    p.warnungen.append(_tape_hinweis(r))
    if last_ohm:
        p.warnungen.append(f"Du hast eine Last von {last_ohm:g} Ω angegeben. Die Sperre sollte mindestens zehnmal "
                           f"mehr haben, deshalb wurde das Ziel auf {ziel:g} Ω gesetzt.")
    f = np.geomspace(1e6, 60e6, 60)
    z = np.abs(R.z_ring(r, material, f, d.windungen, stack))
    grenzen = [(*D.BANDGRENZEN[b], b) for b in baender]
    p.bilder = [pic.kurve(f, z, "Widerstand der Sperre", "Ω", ziel=ziel, baender=grenzen, logy=True,
                          markierung=f"{_ring_text(r, material, stack)}, {d.windungen} Wdg")]
    p.liste = [f"{stack} Ringkern(e) {r.name}, Material {material}",
               f"Koaxkabel {kabel_name or ''} {kabel_od:g} mm, Länge etwa {d.kabellaenge + 0.2:.1f} m (mit Reserve)",
               "Kabelbinder oder Schrumpfschlauch" +
               (", Isolierband oder Kaptonband (der Ring leitet etwas)" if material in D.LEITENDE else "")]
    p.schritte = [
        Schritt("Teile bereitlegen", "Lege den Ring, das Kabel und Kabelbinder bereit. "
                + ("Du nimmst mehrere Ringe übereinander: stecke sie mit Klebeband zu einem festen Stapel zusammen." if stack > 1 else "Ein einzelner Ring braucht keinen Stapel."),
                "Mehrere Ringe übereinander wirken fast wie ein größerer Ring und bringen mehr Widerstand."),
        Schritt("Ring vorbereiten", ("Umwickle den Ring mit Isolierband. " if material in D.LEITENDE else
                                      "Prüfe, dass der Ring keine Risse hat. ") +
                "Die Kanten innen im Loch dürfen nicht scharf sein, sonst scheuert der Kabelmantel durch.",
                "Ferrit ist hart und spröde. Die Kante kann den Mantel anschneiden.",
                "Das geht schief, wenn die Kante den Mantel verletzt: dann gibt es einen Kurzschluss nach außen."),
        Schritt("Kabel wickeln", f"Lass am Anfang etwa 10 cm Kabel überstehen (das wird der Anschluss). Lege das Kabel von außen über den "
                f"Ring und stecke es durchs Loch. Führe es unter dem Ring zurück nach außen, gehe ein Stück weiter am Ring "
                f"entlang und stecke es wieder von oben durchs Loch. Mach das {d.windungen}-mal. Das Kabel liegt dabei "
                "leicht schräg, es wird eine Schraubenlinie, das ist richtig so. Verteile die Windungen gleichmäßig rund "
                "um den Ring. Sie sollen sich nicht kreuzen. Am Ende lass wieder etwa 10 cm überstehen.", "Gleichmäßig verteilt, weil sich eng liegende Windungen wie ein Kondensator "
                "verhalten und die Sperre bei hohen Frequenzen schlechter machen.",
                "Das geht schief, wenn du falsch zählst: lieber zweimal von innen zählen.",
                pic.ring_windungen(d.windungen)),
        Schritt("Zähl-Check", "Zähle die Kabel im Loch. Es müssen genau so viele sein wie Windungen. Das Kabel "
                "selbst wird nicht aufgeschnitten. Es läuft durchgehend vom Funkgerät zur Antenne.", "",
                "", pic.zaehlbild()),
        Schritt("Einbauen und festbinden", "Setze die Sperre möglichst nah an den Anschlusspunkt der Antenne "
                "oder dorthin, wo der Mantelstrom entsteht. Binde das Kabel mit Kabelbindern fest, damit sich "
                "nichts verschiebt.", "Wenn sich die Windungen verschieben, ändert sich der Wert.",
                "Das geht schief, wenn die Sperre direkt neben einem anderen Kabel liegt: dann springt der Strom "
                "über. Etwas Abstand lassen.", pic.schema_drossel(d.windungen)),
        Schritt("Messen und prüfen", "Miss die Sperre jetzt nach. Das ist der wichtigste Schritt. Kalibriere das Messgerät vorher "
                "auf der Seite 'Kalibrieren'. Nimm dann den "
                "Assistenten 'Mantelwellensperre testen' in diesem Programm. Ein guter Wert liegt über "
                f"{ziel:g} Ω auf deinen Bändern.", "Rechnen ist nur eine Schätzung, Messen zeigt die Wahrheit."),
    ]
    p.messen = ["Assistent 'Mantelwellensperre testen' (Seite Assistenten) öffnen und die Sperre messen.",
                f"Erwartung laut Rechnung: mindestens {min(d.z_je_band):.0f} Ω im Band {d.schlechtestes}.",
                "Weicht das Ergebnis stark ab: notieren, mehr oder weniger Windungen probieren."]
    return p


def _alt_text(alt):
    out = []
    for score, name, mat, stack, n, ok in alt[:3]:
        out.append(f"{stack} × {name}-{mat} mit {n} Windungen: etwa {score:.0f} Ω im schlechtesten Band"
                   f"{'' if ok else ' (reicht noch nicht ganz)'}")
    return out or ["Keine bessere Kombination gefunden. Probiere ein dünneres Kabel."]


# ------------------------------------------------------------------ Ununs

def _unun_plan(ziel, verhaeltnis, art, ringname, material, stack, baender, leistung, draht_aussen, vf=0.7):
    r = R.ring(ringname)
    if not baender:
        return Plan(ziel, 2, "Bitte mindestens ein Band wählen.")
    f_unten = min(D.BANDGRENZEN[b][0] for b in baender)
    f_oben = max(D.BANDGRENZEN[b][1] for b in baender)
    rquelle = 50.0
    if art == "ruthroff":
        wick = 2 if verhaeltnis == 4 else 3
        n, t = R.beste_unun_windungen(r, material, stack, rquelle, f_unten, f_oben, leistung, draht_aussen, wick, vf)
        n_primaer, n_sek = n, n
    else:
        wick = 1 + math.sqrt(verhaeltnis)
        kand = []
        for n in range(1, 8):
            ns = round(n * math.sqrt(verhaeltnis))
            laenge = (ns * R.windungslaenge_mm(r, stack) + 60) / 1000.0
            t = R.trafo(r, material, stack, n, rquelle, f_unten, f_oben, leistung, n + ns, draht_aussen, laenge, vf)
            if not t.passt:
                break
            kand.append((n, t))
        gut = [(n, t) for n, t in kand if t.f_oben >= f_oben and t.verlust_db[0] <= 1.0]
        mittel = [(n, t) for n, t in kand if t.verlust_db[0] <= 1.5]
        if gut:
            n, t = gut[0]                                   # kleinste Windungszahl: beste Hochfrequenz
        elif mittel:
            n, t = max(mittel, key=lambda k: k[1].f_oben)
        elif kand:
            n, t = min(kand, key=lambda k: k[1].verlust_db[0])
        else:
            n, t = 1, None
        n_primaer, n_sek = n, round(n * math.sqrt(verhaeltnis))
    if t is None:
        return Plan(ziel, 2, "Das Kabel/der Draht passt nicht durch den Ring.")
    stufe = t.stufe
    if f_oben > t.f_oben:
        stufe = max(stufe, 1)
    p = Plan(ziel, stufe, "")
    if art == "ruthroff":
        p.kurz = f"{AMPEL_TEXT[stufe]}: {_ring_text(r, material, stack)}, 3 Drähte gemeinsam, {n_primaer} Windungen." \
            if verhaeltnis == 9 else f"{AMPEL_TEXT[stufe]}: {_ring_text(r, material, stack)}, 2 Drähte gemeinsam, {n_primaer} Windungen."
    else:
        p.kurz = (f"{AMPEL_TEXT[stufe]}: {_ring_text(r, material, stack)}, kleine Wicklung {n_primaer} Windungen, "
                  f"große Wicklung {n_sek} Windungen.")
    p.erklaerung = ("Ein Unun ändert den Widerstand, den dein Funkgerät sieht. Er soll bei allen deinen Bändern "
                    "wenig Leistung im Ring verlieren und das Stehwellenverhältnis (SWR) klein halten.")
    gruende = _abstriche(t, f_oben, leistung)
    if gruende and stufe:
        p.erklaerung += " Warum nicht besser bewertet: " + "; ".join(gruende) + "."
    p.zahlen = [
        ("Verlust im Ring (tiefstes Band)", f"{t.verlust_db[0]:.2f} dB"),
        ("SWR durch den Ring (tiefstes Band)", f"{t.swr[0]:.2f}"),
        ("Höchste Frequenz (Drahtlänge)", mhz(t.f_oben) + (" - dein höchstes Band liegt darüber" if f_oben > t.f_oben else "")),
        ("Feld im Kern", f"{t.b_gauss:.0f} Gauß = {t.b_anteil * 100:.0f} % der Sättigung"),
        ("Erwärmung des Rings", f"etwa {t.erwaermung:.0f} K bei {leistung:g} W"),
        ("Drahtlänge große Wicklung" if art == "efhw" else "Drahtlänge je Wicklung", f"{t.drahtlaenge * 100:.0f} cm"),
    ]
    if not t.passt:
        p.warnungen.append("Der Draht passt nicht mehr komfortabel durch das Loch. Nimm dünneren Draht oder einen "
                           "größeren Ring.")
    if verhaeltnis >= 36:
        spannung = math.sqrt(leistung * rquelle * verhaeltnis)
        p.warnungen.append(f"Hohe Spannung: Auf dem Draht entstehen bei {leistung:g} W etwa {spannung:.0f} V (effektiv). "
                           "Das kann Funken und Verbrennungen geben. Draht nicht anfassen, wenn gesendet wird. "
                           "Draht für Hochspannung isolieren.")
    p.warnungen += _warnungen_material(material)
    p.warnungen.append(_tape_hinweis(r))
    p.warnungen.append("Ein Unun trennt nicht galvanisch und blockiert keinen Mantelstrom: setze zusätzlich eine "
                       "Mantelwellensperre hinter den Unun.")
    f = np.geomspace(max(f_unten * 0.5, 1e6), min(f_oben * 1.2, 100e6), 40)
    loss, _ = R.verlust_und_swr(r, material, stack, n_primaer, rquelle, f)
    grenzen = [(*D.BANDGRENZEN[b], b) for b in baender]
    p.bilder = [pic.kurve(f, np.maximum(loss, 0.001), "Verlust im Ring", "dB", ziel=0.5, baender=grenzen,
                          markierung=f"{_ring_text(r, material, stack)}")]
    p.liste = [f"{stack} Ringkern(e) {r.name}, Material {material}",
               f"Isolierter Kupferdraht {draht_aussen:g} mm außen (Lackdraht reicht für Empfang, für Senden "
               f"mit {leistung:g} W Teflon- oder dickerer Draht)",
               "Sockel/Anschlussklemmen, wetterfestes Gehäuse"]
    if art != "ruthroff":
        p.liste.append(f"Kondensator Keramik/Glimmer, mindestens {_kondensator_kv(leistung, verhaeltnis):g} kV "
                       "spannungsfest, etwa 50 bis 200 pF (am besten ein paar verschiedene zum Ausprobieren)")
    p.schritte = _unun_schritte(art, verhaeltnis, n_primaer, n_sek, t, r, material, stack, leistung)
    p.messen = ["Assistent 'Balun oder Unun prüfen' (Seite Assistenten) öffnen.",
                "Am Ausgang einen Widerstand anschließen (50 Ω mal Verhältnis: " +
                f"{50 * verhaeltnis:g} Ω, zum Beispiel {_widerstand_vorschlag(50 * verhaeltnis)}) und die Kurve "
                "messen. Das Messgerät sendet nur winzige Leistung, ein normaler Widerstand genügt. Miss ihn vorher "
                "mit dem Multimeter nach, denn seine Toleranz verfälscht sonst das SWR.",
                f"Erwartung laut Rechnung: SWR unter 1,5 und Verlust unter {max(t.verlust_db[0], 0.5):.1f} dB "
                "auf deinen Bändern."]
    if art != "ruthroff":
        p.messen.append("Kondensator ausprobieren: mit 50, 100 und 150 pF messen. Der beste Wert ist der, bei dem "
                        "das SWR auf deinen Bändern am flachsten ist. Hier ist die Rechnung nur eine Schätzung.")
    return p


def _anfang_band(namen):
    return (" So fängst du an: Lass an jedem Ende etwa 5 cm überstehen. Lege die Drähte als Band von außen über den "
            "Ring, stecke sie durchs Loch, führe sie unter dem Ring zurück und gehe ein Stück weiter. Das Band liegt "
            "dabei leicht schräg, das ist richtig. Nimm am besten Drähte in verschiedenen Farben. Haben alle dieselbe "
            "Farbe, beschrifte sofort jedes Drahtende mit Klebeband (" + namen + "), sonst verwechselst du sie später.")


def _anfang_einzel(namen):
    return (" So fängst du an: Lass an beiden Enden etwa 5 cm überstehen. Stecke den Draht von außen durchs Loch, "
            "führe ihn unter dem Ring zurück und gehe ein Stück weiter. Beschrifte beide Enden sofort mit Klebeband ("
            + namen + "), sonst verwechselst du sie später.")


def _unun_schritte(art, verhaeltnis, n1, n2, t, r, material, stack, leistung):
    if art == "efhw":
        l_klein = (n1 * R.windungslaenge_mm(r, stack) + 60) / 1000.0
        laengen = (f"große Wicklung S etwa {t.drahtlaenge * 100:.0f} cm, kleine Wicklung P etwa {l_klein * 100:.0f} cm, "
                   "jeweils plus 5 cm Reserve")
    else:
        laengen = f"Drahtlänge je Wicklung {t.drahtlaenge * 100:.0f} cm plus 5 cm Reserve"
    s = [Schritt("Teile bereitlegen", "Ring, Draht, Anschlussbuchse und Gehäuse bereitlegen. Draht in der richtigen "
                 "Länge abschneiden: " + laengen + "."),
         Schritt("Ring vorbereiten", ("Ring mit Isolierband umwickeln. " if material in D.LEITENDE else "")
                 + "Kanten im Loch glätten, damit der Draht nicht scheuert.", "Sonst kann der Lack durchscheuern.",
                 "Das geht schief, wenn Lack beschädigt wird: Kurzschluss zwischen den Windungen.")]
    if art == "ruthroff" and verhaeltnis == 4:
        s += [Schritt("Wicklungen A und B wickeln", f"Nimm zwei Drähte nebeneinander (am besten verdrillt) und wickle "
                      f"beide gemeinsam {n1}-mal durch das Loch. Beide Drähte laufen in dieselbe Richtung, "
                      "ohne sich zu kreuzen." + _anfang_band("A1, A2, B1, B2"),
                      "Zwei gleich lange Drähte nebeneinander halten die Wicklungen eng "
                      "gekoppelt. So arbeitet der Unun bis zu höheren Frequenzen.",
                      "Das geht schief, wenn die Drähte nicht gleich herum laufen: dann gibt es keinen Unun.",
                      pic.ring_windungen(n1, draehte=2)),
              Schritt("Verbinden", "Du hast vier Drahtenden: A1 (Anfang von A), A2 (Ende von A), B1 und B2. So wird verbunden:\n"
                      "1.  A1 an den Mittelstift der Eingangsbuchse (heiß).\n"
                      "2.  B2 ebenfalls an den Mittelstift, also zusammen mit A1.\n"
                      "3.  A2 an die Ausgangsklemme für den Antennendraht (heiß).\n"
                      "4.  B1 an Masse (Außenrand der Buchse).\n"
                      "Die zweite Ausgangsklemme (Gegengewicht oder Erde) kommt auch an Masse.\n\n"
                      + MASSE_HILFE + "\n\n" + FINDEN,
                      "Am Eingang liegt die Spannung an A. Wicklung B liegt zwischen Masse und dem Eingang. "
                      "Beide Spannungen addieren sich am Ausgang: doppelte Spannung, vierfacher Widerstand.",
                      "Das geht schief, wenn A und B vertauscht werden oder B1 und B2 verwechselt werden: dann "
                      "bekommst du keinen guten Wert. Du siehst es beim Nachmessen am SWR.",
                      pic.schema_ruthroff2(4))]
    elif art == "ruthroff":
        s += [Schritt("Drei Wicklungen wickeln", f"Nimm drei Drähte nebeneinander (am besten verdrillt) und "
                      f"wickle alle gemeinsam {n1}-mal durch das Loch. Drähte laufen in dieselbe Richtung."
                      + _anfang_band("A1, A2, B1, B2, C1, C2"),
                      "Drei gleich lange Drähte halten die Wicklungen eng gekoppelt.",
                      "Das geht schief, wenn die Drähte sich im Loch kreuzen: dann wird es mit hohen "
                      "Frequenzen schlechter.", pic.ring_windungen(n1, draehte=3)),
              Schritt("Verbinden", "Drei Wicklungen A, B, C mit den Enden A1/A2, B1/B2, C1/C2. So wird verbunden:\n"
                      "1.  A1 an Masse (Außenrand der Buchse).\n"
                      "2.  A2 und B1 zusammenlöten und an den Mittelstift (heiß).\n"
                      "3.  B2 und C1 nur miteinander verbinden, an sonst nichts.\n"
                      "4.  C2 an die Ausgangsklemme für den Antennendraht (heiß).\n"
                      "Die zweite Ausgangsklemme (Gegengewicht oder Erde) kommt auch an Masse.\n\n"
                      + MASSE_HILFE + "\n\n" + FINDEN,
                      "Die drei Wicklungen sind hintereinander geschaltet. Der Eingang greift nach der ersten ab. "
                      "Am Ausgang liegen A, B und C zusammen, also dreimal so viel Spannung und neunmal so viel Widerstand.",
                      "Das geht schief, wenn B2 und C1 aus Versehen an Masse oder den Mittelstift kommen: dann "
                      "fehlt ein Teil der Wicklung.", pic.schema_ruthroff2(9))]
    else:
        ukv = _kondensator_kv(leistung, verhaeltnis)
        s += [Schritt("Kleine Wicklung P wickeln", f"Wickle {n1} Windungen für den Eingang (zum Funkgerät). Das ist "
                      "die kleine Wicklung P." + _anfang_einzel("P1, P2"),
                      "Wenige Windungen sind der Eingang mit kleinem Widerstand.",
                      "Das geht schief, wenn du dich verzählst: das Windungsverhältnis bestimmt die Übersetzung."),
              Schritt("Große Wicklung S wickeln", f"Wickle {n2} Windungen für den langen Draht. Das ist die große "
                      "Wicklung S. Sie läuft im selben Drehsinn um den Ring wie P. Verteile die Windungen gleichmäßig "
                      "und lass sie sich nicht mit P kreuzen." + _anfang_einzel("S1, S2"),
                      "Das Verhältnis der Windungen bestimmt, wie stark der Widerstand steigt: "
                      f"Windungsverhältnis {n2}:{n1} gibt etwa {(n2 / n1) ** 2:.0f}:1.",
                      "Das geht schief, wenn sich P und S kreuzen oder verrutschen: dann ändert sich die Kopplung "
                      "und das SWR wird schlechter. Binde beide Wicklungen fest.", pic.ring_windungen(n2)),
              Schritt("Kondensator anschließen", "Löte einen kleinen Kondensator, zum Beispiel 100 pF, von S2 nach "
                      f"Masse (parallel zur großen Wicklung). Er muss mindestens {ukv:g} kV aushalten. Der beste "
                      "Wert wird beim Nachmessen gefunden (50 bis 200 pF).",
                      "Draht, Windungen und Kern bilden zusammen einen Schwingkreis. Der Kondensator verschiebt ihn "
                      "so, dass das SWR auf deinen Bändern flach wird.",
                      "Das geht schief, wenn der Kondensator nicht spannungsfest genug ist: dann schlägt er durch "
                      "oder wird heiß."),
              Schritt("Anschlüsse", "Kleine Wicklung P (Enden P1, P2) und große Wicklung S (Enden S1, S2). So wird verbunden:\n"
                      "1.  P1 an den Mittelstift der Eingangsbuchse (heiß).\n"
                      "2.  P2 an Masse (Außenrand der Buchse).\n"
                      "3.  S1 ebenfalls an Masse.\n"
                      "4.  S2 an die Klemme für den langen Antennendraht (heiß).\n"
                      "5.  Der Kondensator kommt von S2 nach Masse (parallel zur großen Wicklung).\n"
                      "Das Gegengewicht oder die Mantelwellensperre kommt an Masse.\n\n"
                      + MASSE_HILFE + "\n\n" + FINDEN,
                      "P wird vom Funkgerät gespeist, S erhöht die Spannung. Beide Wicklungen teilen sich die Masse, es gibt also "
                      "keine galvanische Trennung: der Antennendraht ist über die Wicklung mit der Buchse verbunden.",
                      "Das geht schief, wenn S2 an Masse statt an den Draht kommt oder der Kondensator an den "
                      "Mittelstift: dann kommt nichts bei der Antenne an.", pic.schema_efhw2(n1, n2, 100))]
    einbau = "Das geht schief, wenn Wasser eindringt: dann ändert sich alles und es korrodiert."
    if verhaeltnis >= 36:
        einbau += (" Halte die heiße Klemme (Antennendraht) mindestens 1 cm von Masse entfernt: beim Senden liegen "
                   "dort hunderte Volt (bei 100 W kurzzeitig bis etwa 700 Volt). Nicht anfassen, solange gesendet wird: "
                   "das kann Verbrennungen machen.")
    else:
        einbau += (" Beim Senden liegt am heißen Anschluss Hochfrequenzspannung (bei 100 W kurzzeitig etwa 200 bis "
                   "300 Volt). Nicht anfassen, solange gesendet wird.")
    s += [Schritt("Einbauen", "Setze alles in ein wetterfestes Gehäuse. Der Draht soll nicht über den Ring "
                  "gespannt sein und sich nicht bewegen.", "", einbau),
          Schritt("Messen und prüfen", "Miss den Unun jetzt nach. Das ist der wichtigste Schritt. Kalibriere das Messgerät "
                  "vorher auf der Seite 'Kalibrieren'.",
                  "Rechnen ist nur eine Schätzung, Messen zeigt die Wahrheit.")]
    return s


def plan_unun4(ring, mat, stack, baender, leistung, draht):
    return _unun_plan(ZIELE[1], 4, "ruthroff", ring, mat, stack, baender, leistung, draht)


def plan_unun9(ring, mat, stack, baender, leistung, draht):
    return _unun_plan(ZIELE[2], 9, "ruthroff", ring, mat, stack, baender, leistung, draht)


def plan_efhw(verhaeltnis, ring, mat, stack, baender, leistung, draht):
    return _unun_plan(ZIELE[3] if verhaeltnis == 49 else ZIELE[4], verhaeltnis, "efhw", ring, mat, stack, baender,
                      leistung, draht)


# ------------------------------------------------------------------ Filter

def _fmt_l(h):
    return f"{h * 1e6:.2f} µH" if h >= 1e-6 else f"{h * 1e9:.0f} nH"


def _fmt_c(c):
    return f"{c * 1e12:.0f} pF" if c < 1e-9 else f"{c * 1e9:.2f} nF"


def _spulen_text(s):
    if not s:
        return "selbst bestimmen"
    return f"{s['kern']}, {s['windungen']} Windungen (wird {_fmt_l(s['l_echt'])}, {s['abw']:+.0f} %)"


def plan_filter(art, fc=None, n=5, typ="butter", leistung=100.0, f0=None, bandbreite=None, mischung="2"):
    ziel = ZIELE[5] if art == "tiefpass" else ZIELE[6]
    n_hinweis = ""
    if n % 2 == 0:       # nur ungerade Stufenzahlen ergeben ein Filter mit 50 Ohm auf beiden Seiten
        n += 1
        n_hinweis = (" Es gibt nur ungerade Stufenzahlen (sonst passt das Filter nicht an 50 Ω auf beiden Seiten), "
                     f"deshalb wurde auf {n} Stufen aufgerundet.")
    try:
        d = R.filter_entwurf(art, fc, n, typ, 0.1, leistung, mischung, 50.0, f0, bandbreite)
    except Exception as e:  # unsinnige Eingabe
        return Plan(ziel, 2, f"Das lässt sich so nicht berechnen ({e}).")
    p = Plan(ziel, 0, "")
    zweige = []
    worst = 0.0
    zu_gross = False
    for t in d["teile"]:
        if art == "tiefpass":
            if t["kind"] == "C":
                zweige.append(("C", _fmt_c(t["soll"])))
                worst = max(worst, abs(t["abw"]))
            else:
                zweige.append(("L", _fmt_l(t["soll"])))
                if t["spule"] and t["spule"]["kern"] != "Luftspule":   # Luftspulen stellt man beim Messen nach
                    worst = max(worst, abs(t["abw"]))
        else:
            zweige.append((t["kind"], f"{_fmt_l(t['soll_l'])} | {_fmt_c(t['soll_c'])}"))
            worst = max(worst, abs(t["abw_c"]))
            if t["spule"] and t["spule"]["kern"] != "Luftspule":
                worst = max(worst, abs(t["abw_l"]))
            if t["soll_c"] > 5e-9:
                zu_gross = True
    strom = d["strom"]
    p.ampel = 0 if worst < 6 else (1 if worst < 15 else 2)
    if zu_gross:
        p.ampel = 2
    if art == "tiefpass":
        p.kurz = (f"{AMPEL_TEXT[p.ampel]}: {n}-stufiger Tiefpass für {mhz(fc)}, "
                  f"Bauteile weichen höchstens {worst:.0f} % ab.")
        if typ == "cheby":
            eps = math.sqrt(10 ** (0.1 / 10) - 1)
            f3 = fc * math.cosh(math.acosh(1 / eps) / n)
            grenz = (f"Bei Tschebyscheff ist die Grenzfrequenz ({mhz(fc)}) das Ende des Durchlassbereichs: dort ist es "
                     f"erst 0,1 dB leiser. 3 dB leiser wird es bei etwa {mhz(f3)}.")
        else:
            grenz = f"Die Grenzfrequenz ({mhz(fc)}) ist die Stelle, an der es 3 dB leiser wird."
        p.erklaerung = ("Ein Tiefpass lässt tiefe Frequenzen durch und hält hohe (Oberwellen) zurück. " + grenz)
    else:
        p.kurz = (f"{AMPEL_TEXT[p.ampel]}: {n}-stufiger Bandpass um {mhz(f0)}, Bandbreite {mhz(bandbreite)}.")
        breite = ("Die Bandbreite ist der Abstand der beiden Frequenzen, bei denen es 3 dB leiser wird."
                  if typ != "cheby" else
                  "Die Bandbreite ist die Breite des welligen Durchlassbereichs (Tschebyscheff). 3 dB leiser wird es "
                  "etwas weiter außen.")
        p.erklaerung = ("Ein Bandpass lässt nur ein schmales Frequenzband durch. " + breite + " Je schmaler das Band, "
                        "desto genauer müssen die Bauteile sein. Mit selbst gewickelten Spulen ist ein sehr "
                        "schmales Filter schwer zu bauen.")
    if zu_gross:
        p.erklaerung += (" ACHTUNG: Für dieses schmale Band kommen riesige Kondensatoren (mehrere nF) und winzige "
                         "Spulen heraus. Das ist mit normalen Bauteilen kaum zu bauen. Mach das Band breiter oder "
                         "nimm weniger Stufen.")
    p.erklaerung += n_hinweis
    ci = li = ki = 0
    for t in d["teile"]:
        if art == "tiefpass":
            if t["kind"] == "C":
                ci += 1
                v = t["vorschlag"]
                p.zahlen.append((f"Kondensator {ci} (von links)",
                                 f"{_fmt_c(t['soll'])} gebraucht, nimm {'+'.join(f'{x:g}' for x in v)} pF "
                                 f"({t['abw']:+.1f} %)"))
            else:
                li += 1
                p.zahlen.append((f"Spule {li} (von links)", f"{_fmt_l(t['soll'])}: {_spulen_text(t['spule'])}"))
        else:
            ki += 1
            p.zahlen.append((f"{'Parallelkreis' if t['kind'] == 'P' else 'Reihenkreis'} {ki} (von links)",
                             f"L {_fmt_l(t['soll_l'])}: {_spulen_text(t['spule'])}; C {_fmt_c(t['soll_c'])}: "
                             f"{'+'.join(f'{x:g}' for x in t['vorschlag'])} pF"))
    p.zahlen.append(("Strom im Filter bei " + f"{leistung:g} W", f"{strom:.1f} A (mit SWR-Reserve), "
                     f"Spannung bis {d['spannung']:.0f} V Spitze"))
    spulen = [t["spule"] for t in d["teile"] if t.get("spule")]
    ring_sp = [s for s in spulen if s["kern"] != "Luftspule"]
    luft_sp = [s for s in spulen if s["kern"] == "Luftspule"]
    p.warnungen = [f"Kondensatoren: Typ C0G / NP0 (Keramik) oder Glimmer, mindestens {max(500, math.ceil(d['spannung'] * 2 / 100) * 100)} V. "
                   "Normale Keramikscheiben mit unbekanntem Typ haben falsche Werte."]
    if ring_sp:
        p.warnungen.append("Spulen aus Eisenpulverringen (Mischung 2) werden bei hoher Leistung warm. Ferrit ist hier "
                           "falsch, er hat zu viele Verluste.")
    p.warnungen.append("Ein Filter muss an beiden Seiten 50 Ω sehen. Eine schlechte Antenne macht die Kurve kaputt.")
    real = []                     # Luftspulen stellt man beim Messen nach: dafuer gilt der Sollwert
    for teil, z in zip(d["teile"], d["real"]):
        sp = teil.get("spule")
        luft = bool(sp) and sp["kern"] == "Luftspule"
        if art == "tiefpass":
            real.append(("L", teil["soll"]) if (teil["kind"] == "L" and luft) else z)
        else:
            real.append((z[0], teil["soll_l"], z[2]) if luft else z)
    f = np.geomspace(1e6, 200e6, 120) if art == "tiefpass" else np.geomspace(f0 * 0.5, f0 * 1.6, 120)
    s21, s11 = R.antwort(real, f, q_spule=100)
    p.bilder = [pic.schema_leiter(zweige, art),
                pic.kurve(f, np.maximum(-s21, 0.0), "Dämpfung (Rechnung)", "dB", logy=False)]
    # Einkaufszettel aus den tatsaechlich gewaehlten Spulen
    p.liste = ["Kondensatoren C0G/NP0 oder Glimmer in den angegebenen Werten (E12-Reihe), von jedem Wert ein paar mehr "
               "zum Aussuchen"]
    if ring_sp:
        zaehl = {}
        for s in ring_sp:
            zaehl[s["kern"]] = zaehl.get(s["kern"], 0) + 1
        p.liste.append(f"Eisenpulverringe (Mischung {mischung}{', rot' if mischung == '2' else ''}): "
                       + ", ".join(f"{k}× {name}" for name, k in zaehl.items()))
    if luft_sp:
        p.liste.append(f"Dorn mit {luft_sp[0]['dorn_mm']:g} mm Durchmesser für die Luftspulen (zum Beispiel ein Bohrer "
                       "oder ein Rohr)")
    if spulen:
        p.liste.append(f"Kupferlackdraht {spulen[0]['draht']:g} mm, insgesamt etwa "
                       f"{sum(s['drahtlaenge'] for s in spulen) + 0.2:.1f} m")
    p.liste.append("Gehäuse aus Metall mit Trennwänden und Buchsen")
    # Spulen-Schritt: Ringe und Luftspulen sind verschieden zu wickeln
    text, warum, schief, bild = [], [], [], ""
    if ring_sp:
        text.append("Ringspulen: Wickle jede Spule auf den angegebenen Ring mit der berechneten Windungszahl. Zähle die "
                    "Kabel im Loch und verteile die Windungen gleichmäßig um den Ring.")
        warum.append("Der Ring bestimmt L = AL × N².")
        schief.append("Das geht schief, wenn eine Windung fehlt: die Spule wird deutlich kleiner (Fehler wächst mit N²).")
        bild = pic.zaehlbild()
    if luft_sp:
        text.append(f"Luftspulen: Wickle die Windungen mit Abstand von etwa einer Drahtdicke nebeneinander auf einen "
                    f"Dorn von {luft_sp[0]['dorn_mm']:g} mm Durchmesser und ziehe die Spule ab. Sie ist danach etwa "
                    f"{luft_sp[0]['laenge_mm']:.0f} mm lang.")
        warum.append("Eine Luftspule hat keinen Kern. Ihr Wert hängt von Durchmesser, Länge und Windungszahl ab, "
                     "deshalb stellt man sie beim Messen nach: auseinanderziehen macht sie kleiner, "
                     "zusammenschieben größer.")
        schief.append("Das geht schief, wenn die Spule beim Einbau gequetscht wird oder dicht an Metall liegt: dann "
                      "ändert sich ihr Wert.")
    if ring_sp and luft_sp:
        schief = ["Das geht schief, wenn bei einer Ringspule eine Windung fehlt (die Spule wird deutlich kleiner, der "
                  "Fehler wächst mit N²) oder wenn eine Luftspule beim Einbau gequetscht wird oder dicht an Metall liegt."]
    p.schritte = [
        Schritt("Teile besorgen", "Kaufe die Kondensatoren und den Draht (und die Ringe, falls genannt) wie in der "
                "Liste. Kaufe von jedem Kondensatorwert ein paar mehr, dann kannst du die passenden aussuchen.",
                "Kondensatoren haben Toleranzen, du brauchst Auswahl."),
        Schritt("Spulen wickeln", " ".join(text) if text else "Wickle die Spulen mit der berechneten Windungszahl.",
                " ".join(warum), " ".join(schief), bild),
        Schritt("Aufbauen", "Setze alles in der Reihenfolge aus dem Bild in ein Gehäuse. Leitungen kurz halten. "
                "Eingang links, Ausgang rechts, Metallwände zwischen den Stufen.", "Lange Drähte sind selbst "
                "kleine Spulen und verschieben die Werte.", "Das geht schief, wenn Ein- und Ausgang nebeneinander "
                "liegen: dann geht Signal vorbei am Filter.", pic.schema_leiter(zweige, art)),
        Schritt("Messen und prüfen", "Miss die Kurve mit dem Messgerät (Seite 'Filter / Durchgang'). Passe dann die "
                "Spulen etwas an: Windungen auseinanderziehen macht die Spule kleiner.",
                "Rechnen ist nur eine Schätzung, Messen zeigt die Wahrheit.")]
    # Erwartungswerte aus der Rechnung mit den echten Bauteilen (Spulengüte 100)
    if art == "tiefpass":
        fx = np.array([fc / 3, fc, 2 * fc])
    else:
        fx = np.array([f0, f0 - bandbreite / 2, f0 + bandbreite / 2])
    s21x, _ = R.antwort(real, fx, q_spule=100)
    att = [float(max(-v, 0.0)) for v in s21x]
    p.messen = ["Seite 'Filter / Durchgang' öffnen, Filter zwischen Port 1 und Port 2 schalten, Kurve messen."]
    if art == "tiefpass":
        p.messen.append(f"Erwartung laut Rechnung (mit den gerundeten Kondensatorwerten, Luftspulen auf Sollwert nachgestellt, Spulengüte 100): bei {mhz(fc / 3)} etwa "
                        f"{att[0]:.1f} dB, bei {mhz(fc)} etwa {att[1]:.1f} dB und bei {mhz(2 * fc)} etwa {att[2]:.0f} dB "
                        "Dämpfung.")
        p.messen.append("Liegt die gemessene Grenzfrequenz zu tief, ziehe die Windungen der Spulen etwas auseinander. "
                        "Liegt sie zu hoch, schiebe sie zusammen.")
    else:
        p.messen.append(f"Erwartung laut Rechnung (mit den gerundeten Kondensatorwerten, Luftspulen auf Sollwert nachgestellt, Spulengüte 100): in der Mitte "
                        f"({mhz(f0)}) etwa {att[0]:.1f} dB Dämpfung, an den Rändern ({mhz(f0 - bandbreite / 2)} und "
                        f"{mhz(f0 + bandbreite / 2)}) etwa {att[1]:.1f} und {att[2]:.1f} dB.")
        p.messen.append("Liegt die Mitte zu tief, ziehe die Windungen der Spulen etwas auseinander. Liegt sie zu hoch, "
                        "schiebe sie zusammen.")
    return p


def als_text(plan):
    """Das Rezept als reiner Text (zum Speichern oder Drucken)."""
    z = ["SIMPLEVNA BAU-ASSISTENT", "=" * 30, HAFTUNG, "", plan.ziel, "-" * len(plan.ziel),
         (plan.kurz if plan.kurz.startswith(AMPEL_TEXT[plan.ampel]) else f"{AMPEL_TEXT[plan.ampel]}: {plan.kurz}"),
         "", plan.erklaerung, ""]
    if plan.zahlen:
        z.append("Zahlen")
        z += [f"  {a}: {b}" for a, b in plan.zahlen]
        z.append("")
    if plan.alternativen:
        z.append("Alternativen")
        z += [f"  - {a}" for a in plan.alternativen]
        z.append("")
    if plan.warnungen:
        z.append("Achtung")
        z += [f"  ! {a}" for a in plan.warnungen]
        z.append("")
    if plan.liste:
        z.append("Einkaufszettel")
        z += [f"  [ ] {a}" for a in plan.liste]
        z.append("")
    z.append("Schritte")
    for i, s in enumerate(plan.schritte, 1):
        z.append(f"  [ ] {i}. {s.titel}: {s.text}")
        if s.warum:
            z.append(f"      Warum? {s.warum}")
        if s.schief:
            z.append(f"      {s.schief}")
    z.append("")
    if plan.messen:
        z.append("Nachmessen")
        z += [f"  - {a}" for a in plan.messen]
        z.append("")
    z += [DURCHSCHNITT, "", BEZUG]
    return "\n".join(z)
