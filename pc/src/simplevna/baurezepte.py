"""Bau-Assistent: macht aus den Rechenergebnissen ein Rezept in einfacher Sprache.

Jedes Rezept hat: Ampel (0 gruen, 1 gelb, 2 rot), Kurzurteil, Zahlen, Alternativen, Schritte (mit Warum-Kaesten
und "Das geht schief, wenn ..."), Pruefschritte mit dem Messgeraet und Bilder (SVG)."""
from .i18n import _t, DEZ

_LUFT = ("Luftspule", _t("Luftspule"))   # gespeicherte Bauteile koennen in der anderen Sprache angelegt worden sein

import math
import re
from dataclasses import dataclass, field

import numpy as np

from . import baubilder as pic
from . import baudaten as D
from . import baurechner as R

ZIELE = (
    _t("Mantelwellensperre (Strom-Balun 1:1)"),
    _t("Unun 4:1 (Ruthroff)"),
    _t("Unun 9:1 (Ruthroff)"),
    _t("Endgespeister Übertrager 49:1"),
    _t("Endgespeister Übertrager 64:1"),
    _t("Tiefpass (Oberwellenfilter)"),
    _t("Bandpass"),
)

HAFTUNG = (_t("Testphase. Dieser Bau-Assistent ist neu. Alles hier ist ohne Gewähr, ohne Haftung. Du baust auf eigene "
           "Verantwortung. Mit Sendeleistung kann ein falsch gebautes Teil heiß werden oder kaputtgehen. Fang mit "
           "wenig Leistung an und prüfe nach."))
DURCHSCHNITT = (_t("Das sind Durchschnittswerte aus Herstellerangaben. Jeder Ring ist etwas anders. Erst das "
                "Nachmessen zeigt, ob bei deinem Bauteil wirklich alles stimmt."))
BEZUG = (_t("Wo bekomme ich die Teile? Ferrit- und Eisenpulverringe gibt es zum Beispiel bei amidon.de "
         "(das ist nur ein Hinweis auf eine Bezugsquelle, kein Test des Händlers)."))
ISOLIEREN = (_t("Dein Ringmaterial ({m}) leitet ein wenig Strom (Mangan-Zink). Umwickle den Ring zuerst mit "
             "einer Lage Isolierband oder Kaptonband, sonst kann der Draht Kurzschluss zum Kern haben."))


MASSE_HILFE = (_t("Was ist Masse? Masse ist der äußere Metallrand der Buchse (der Schirm des Koaxkabels), nicht der "
               "Stift in der Mitte. Im Gehäuse sind das die Metallteile, an denen der Buchsenrand festgeschraubt ist. "
               "Auch die zweite Klemme am Ausgang (Erde oder Gegengewicht) kommt an diese Masse."))
FINDEN = (_t("Wie finde ich Anfang und Ende? Anfang ist das Drahtende, das du beim Wickeln zuerst durchs Loch gesteckt "
          "hast, Ende ist das andere. Die Farben oder das Klebeband aus dem Wickelschritt "
          "sagen dir, welches Ende welches ist. Sind die Enden nicht mehr zu unterscheiden, wickle neu, denn mit "
          "vertauschten Enden funktioniert der Übertrager nicht."))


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
        return _DEZ.sub(DEZ, x)
    if isinstance(x, tuple):
        return tuple(eindeutschen(i) for i in x)
    if isinstance(x, list):
        return [eindeutschen(i) for i in x]
    if hasattr(x, "__dataclass_fields__"):
        for k in x.__dataclass_fields__:
            if k not in ("bild", "bilder"):
                setattr(x, k, eindeutschen(getattr(x, k)))
    return x


AMPEL_TEXT = (_t("Geht"), _t("Geht mit Abstrichen"), _t("Geht so nicht"))


def mhz(f):
    return _t('{0:.4g} MHz').format(f / 1e6)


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
    return (_t("Der Ring wird bei Leistung warm. Ferrite verlieren bei hoher Temperatur ihre Wirkung (der Curie-Punkt von "
            "Material 43 liegt bei etwa 130 °C, andere Sorten anders), und schon deutlich darunter steigen die "
            "Verluste. Fass den Ring nach dem ersten Test mit Leistung an: ist er nur handwarm, ist alles gut. Wird er "
            "zu heiß zum Anfassen, nimm einen größeren Ring, stapele mehr Ringe oder sende mit weniger Leistung."))


def _abstriche(t, f_oben_band, leistung):
    """Warum ein Unun nicht ganz gruen ist (gleiche Grenzen wie baurechner.trafo)."""
    g = []
    if t.verlust_db[0] > 0.5:
        g.append(_t('im tiefsten Band gehen {0:.1f} dB im Ring verloren (besser: unter 0,5 dB)').format(t.verlust_db[0]))
    if t.swr[0] > 1.5:
        g.append(_t('das SWR durch den Ring liegt im tiefsten Band bei {0:.1f} (besser: unter 1,5)').format(t.swr[0]))
    if t.b_anteil > 0.10:
        g.append(_t('der Kern ist mit {0:.0f} % der Sättigung stark belastet').format(t.b_anteil * 100))
    if t.erwaermung > 40:
        g.append(_t('der Ring wird bei {0:g} W etwa {1:.0f} K wärmer (besser: unter 40 K, zum Beispiel zwei Ringe stapeln oder weniger Leistung)').format(leistung, t.erwaermung))
    if f_oben_band > t.f_oben:
        g.append(_t("der Draht ist für dein höchstes Band zu lang"))
    if not t.passt:
        g.append(_t("der Draht passt nur knapp durchs Loch"))
    return g


def _widerstand_vorschlag(r_ohm):
    """Zwei E12-Widerstaende in Reihe, die zusammen etwa r_ohm ergeben."""
    e = R.e12_werte(dekaden=(1, 10, 100, 1000))
    a = max((x for x in e if x <= r_ohm), default=None)
    if a is None:
        return f"{r_ohm:g} Ω"
    rest = r_ohm - a
    if rest < 0.02 * r_ohm:
        return _t('ein Widerstand mit {0:g} Ω').format(a)
    b = min(e, key=lambda x: abs(x - rest))
    return _t('{0:g} Ω + {1:g} Ω in Reihe (zusammen {2:g} Ω)').format(a, b, a + b)


def _kondensator_kv(leistung, verhaeltnis, rquelle=50.0):
    """Mindest-Spannungsfestigkeit in kV: doppelte Spitzenspannung als Reserve (SWR), mindestens 1 kV."""
    spitze = math.sqrt(2 * leistung * rquelle * verhaeltnis)
    return max(1.0, math.ceil(2 * spitze / 500) * 0.5)


# ------------------------------------------------------------------ Mantelwellensperre

def plan_drossel(ringname, material, stack, kabel_od, baender, ziel=1500.0, last_ohm=None, kabel_name=""):
    r = R.ring(ringname)
    if not baender:
        return Plan(ZIELE[0], 2, _t("Bitte mindestens ein Band wählen."))
    if material not in r.al and material not in R.materials():
        return Plan(ZIELE[0], 2, _t("Dieses Material kenne ich nicht."))
    if last_ohm:
        ziel = max(ziel, 10 * last_ohm)
    if not R.kabel_passt(r, kabel_od):
        alt = R.alternativen(ringname, kabel_od, baender, ziel)
        p = Plan(ZIELE[0], 2,
                 _t('Das Kabel ({0:g} mm) passt nicht durch das Loch von {1} ({2:g} mm).').format(kabel_od, r.name, r.id),
                 _t("Das Kabel muss mindestens ein paar Mal durch das Loch gehen. Dafür muss das Loch deutlich größer "
                 "sein als das Kabel."))
        p.alternativen = _alt_text(R.alternativen(ringname, kabel_od, baender, ziel, ringe=R.rings()))
        return p
    n, ok = R.beste_windungen(r, material, stack, kabel_od, baender, ziel)
    d = R.drossel(r, material, stack, max(n, 1), kabel_od, baender, ziel)
    p = Plan(ZIELE[0], d.stufe, "")
    namen = ", ".join(baender)
    stufen = AMPEL_TEXT[d.stufe]
    p.kurz = ((_t('{0}: {1} mit {2} Windungen{3}.') if d.windungen != 1 else _t('{0}: {1} mit {2} Windung{3}.')).format(stufen, _ring_text(r, material, stack), d.windungen, _t(' (mehr passen nicht durch das Loch)') if d.windungen >= d.n_max else ''))
    p.erklaerung = (_t('Eine Mantelwellensperre bremst Strom, der außen auf dem Kabelmantel läuft. Das schafft sie, wenn ihr Widerstand (Impedanz) hoch ist. Ziel: mindestens {0:g} Ω auf allen deinen Bändern ({1}). Dein Bauteil schafft im schlechtesten Band ({2}) {3:.0f} Ω.').format(ziel, namen, d.schlechtestes, min(d.z_je_band)))
    p.zahlen = [(b, _t('{0:.0f} Ω  (Wirkanteil {1:.0f} Ω, Blindanteil {2:+.0f} Ω)').format(z, rr, x))
                for b, z, rr, x in zip(d.baender, d.z_je_band, d.r_je_band, d.x_je_band)]
    p.zahlen.append((_t("Kabellänge"), _t('etwa {0:.2f} m werden zum Wickeln gebraucht').format(d.kabellaenge)))
    p.zahlen.append((_t("Platz im Ring für höchstens"), _t('{0} Windungen (mehr Kabel passen nicht durchs Loch; viele sind nicht automatisch besser)').format(d.n_max)))
    if d.stufe:
        p.alternativen = _alt_text(R.alternativen(ringname, kabel_od, baender, ziel, ringe=R.rings()))
    p.warnungen += _warnungen_material(material)
    p.warnungen.append(_t("Bei sehr vielen Windungen auf einem Ring wird die Sperre bei hohen Bändern schlechter, "
                       "weil die Windungen sich wie ein Kondensator verhalten. Mehr ist nicht immer besser."))
    p.warnungen.append(_tape_hinweis(r))
    if last_ohm:
        p.warnungen.append(_t('Du hast eine Last von {0:g} Ω angegeben. Die Sperre sollte mindestens zehnmal mehr haben, deshalb wurde das Ziel auf {1:g} Ω gesetzt.').format(last_ohm, ziel))
    f = np.geomspace(1e6, 60e6, 60)
    z = np.abs(R.z_ring(r, material, f, d.windungen, stack))
    grenzen = [(*D.BANDGRENZEN[b], b) for b in baender]
    p.bilder = [pic.kurve(f, z, _t("Widerstand der Sperre"), "Ω", ziel=ziel, baender=grenzen, logy=True,
                          markierung=_t('{0}, {1} Wdg').format(_ring_text(r, material, stack), d.windungen))]
    p.liste = [_t('{0} Ringkern(e) {1}, Material {2}').format(stack, r.name, material),
               _t('Koaxkabel {0} {1:g} mm, Länge etwa {2:.1f} m (mit Reserve)').format(kabel_name or '', kabel_od, d.kabellaenge + 0.2),
               _t("Kabelbinder oder Schrumpfschlauch") +
               (_t(", Isolierband oder Kaptonband (der Ring leitet etwas)") if material in D.LEITENDE else "")]
    p.schritte = [
        Schritt(_t("Teile bereitlegen"), _t("Lege den Ring, das Kabel und Kabelbinder bereit. ")
                + (_t("Du nimmst mehrere Ringe übereinander: stecke sie mit Klebeband zu einem festen Stapel zusammen.") if stack > 1 else _t("Ein einzelner Ring braucht keinen Stapel.")),
                _t("Mehrere Ringe übereinander wirken fast wie ein größerer Ring und bringen mehr Widerstand.")),
        Schritt(_t("Ring vorbereiten"), (_t("Umwickle den Ring mit Isolierband. ") if material in D.LEITENDE else
                                      _t("Prüfe, dass der Ring keine Risse hat. ")) +
                _t("Die Kanten innen im Loch dürfen nicht scharf sein, sonst scheuert der Kabelmantel durch."),
                _t("Ferrit ist hart und spröde. Die Kante kann den Mantel anschneiden."),
                _t("Das geht schief, wenn die Kante den Mantel verletzt: dann gibt es einen Kurzschluss nach außen.")),
        Schritt(_t("Kabel wickeln"), _t('Lass am Anfang etwa 10 cm Kabel überstehen (das wird der Anschluss). Lege das Kabel von außen über den Ring und stecke es durchs Loch. Führe es unter dem Ring zurück nach außen, gehe ein Stück weiter am Ring entlang und stecke es wieder von oben durchs Loch. Mach das {0}-mal. Das Kabel liegt dabei leicht schräg, es wird eine Schraubenlinie, das ist richtig so. Verteile die Windungen gleichmäßig rund um den Ring. Sie sollen sich nicht kreuzen. Am Ende lass wieder etwa 10 cm überstehen.').format(d.windungen), _t("Gleichmäßig verteilt, weil sich eng liegende Windungen wie ein Kondensator "
                "verhalten und die Sperre bei hohen Frequenzen schlechter machen."),
                _t("Das geht schief, wenn du falsch zählst: lieber zweimal von innen zählen."),
                pic.ring_windungen(d.windungen)),
        Schritt(_t("Zähl-Check"), _t("Zähle die Kabel im Loch. Es müssen genau so viele sein wie Windungen. Das Kabel "
                "selbst wird nicht aufgeschnitten. Es läuft durchgehend vom Funkgerät zur Antenne."), "",
                "", pic.zaehlbild()),
        Schritt(_t("Einbauen und festbinden"), _t("Setze die Sperre möglichst nah an den Anschlusspunkt der Antenne "
                "oder dorthin, wo der Mantelstrom entsteht. Binde das Kabel mit Kabelbindern fest, damit sich "
                "nichts verschiebt."), _t("Wenn sich die Windungen verschieben, ändert sich der Wert."),
                _t("Das geht schief, wenn die Sperre direkt neben einem anderen Kabel liegt: dann springt der Strom "
                "über. Etwas Abstand lassen."), pic.schema_drossel(d.windungen)),
        Schritt(_t("Messen und prüfen"), _t("Miss die Sperre jetzt nach. Das ist der wichtigste Schritt. Kalibriere das Messgerät vorher auf der Seite 'Kalibrieren'. Nimm dann den Assistenten 'Mantelwellensperre testen' in diesem Programm. Ein guter Wert liegt über {0:g} Ω auf deinen Bändern.").format(ziel), _t("Rechnen ist nur eine Schätzung, Messen zeigt die Wahrheit.")),
    ]
    p.messen = [_t("Assistent 'Mantelwellensperre testen' (Seite Assistenten) öffnen und die Sperre messen."),
                _t('Erwartung laut Rechnung: mindestens {0:.0f} Ω im Band {1}.').format(min(d.z_je_band), d.schlechtestes),
                _t("Weicht das Ergebnis stark ab: notieren, mehr oder weniger Windungen probieren.")]
    return p


def _alt_text(alt):
    out = []
    for score, name, mat, stack, n, ok in alt[:3]:
        out.append(_t('{0} × {1}-{2} mit {3} Windungen: etwa {4:.0f} Ω im schlechtesten Band{5}').format(stack, name, mat, n, score, '' if ok else _t(' (reicht noch nicht ganz)')))
    return out or [_t("Keine bessere Kombination gefunden. Probiere ein dünneres Kabel.")]


# ------------------------------------------------------------------ Ununs

def _unun_plan(ziel, verhaeltnis, art, ringname, material, stack, baender, leistung, draht_aussen, vf=0.7):
    r = R.ring(ringname)
    if not baender:
        return Plan(ziel, 2, _t("Bitte mindestens ein Band wählen."))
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
        return Plan(ziel, 2, _t("Das Kabel/der Draht passt nicht durch den Ring."))
    stufe = t.stufe
    if f_oben > t.f_oben:
        stufe = max(stufe, 1)
    p = Plan(ziel, stufe, "")
    if art == "ruthroff":
        p.kurz = _t('{0}: {1}, 3 Drähte gemeinsam, {2} Windungen.').format(AMPEL_TEXT[stufe], _ring_text(r, material, stack), n_primaer) \
            if verhaeltnis == 9 else _t('{0}: {1}, 2 Drähte gemeinsam, {2} Windungen.').format(AMPEL_TEXT[stufe], _ring_text(r, material, stack), n_primaer)
    else:
        p.kurz = (_t('{0}: {1}, kleine Wicklung {2} Windungen, große Wicklung {3} Windungen.').format(AMPEL_TEXT[stufe], _ring_text(r, material, stack), n_primaer, n_sek))
    p.erklaerung = (_t("Ein Unun ändert den Widerstand, den dein Funkgerät sieht. Er soll bei allen deinen Bändern "
                    "wenig Leistung im Ring verlieren und das Stehwellenverhältnis (SWR) klein halten."))
    gruende = _abstriche(t, f_oben, leistung)
    if gruende and stufe:
        p.erklaerung += _t(" Warum nicht besser bewertet: ") + "; ".join(gruende) + "."
    p.zahlen = [
        (_t("Verlust im Ring (tiefstes Band)"), f"{t.verlust_db[0]:.2f} dB"),
        (_t("SWR durch den Ring (tiefstes Band)"), f"{t.swr[0]:.2f}"),
        (_t("Höchste Frequenz (Drahtlänge)"), mhz(t.f_oben) + (_t(" - dein höchstes Band liegt darüber") if f_oben > t.f_oben else "")),
        (_t("Feld im Kern"), _t('{0:.0f} Gauß = {1:.0f} % der Sättigung').format(t.b_gauss, t.b_anteil * 100)),
        (_t("Erwärmung des Rings"), _t('etwa {0:.0f} K bei {1:g} W').format(t.erwaermung, leistung)),
        (_t("Drahtlänge große Wicklung") if art == "efhw" else _t("Drahtlänge je Wicklung"), f"{t.drahtlaenge * 100:.0f} cm"),
    ]
    if not t.passt:
        p.warnungen.append(_t("Der Draht passt nicht mehr komfortabel durch das Loch. Nimm dünneren Draht oder einen "
                           "größeren Ring."))
    if verhaeltnis >= 36:
        spannung = math.sqrt(leistung * rquelle * verhaeltnis)
        p.warnungen.append(_t('Hohe Spannung: Auf dem Draht entstehen bei {0:g} W etwa {1:.0f} V (effektiv). Das kann Funken und Verbrennungen geben. Draht nicht anfassen, wenn gesendet wird. Draht für Hochspannung isolieren.').format(leistung, spannung))
    p.warnungen += _warnungen_material(material)
    p.warnungen.append(_tape_hinweis(r))
    p.warnungen.append(_t("Ein Unun trennt nicht galvanisch und blockiert keinen Mantelstrom: setze zusätzlich eine "
                       "Mantelwellensperre hinter den Unun."))
    f = np.geomspace(max(f_unten * 0.5, 1e6), min(f_oben * 1.2, 100e6), 40)
    loss, _ = R.verlust_und_swr(r, material, stack, n_primaer, rquelle, f)
    grenzen = [(*D.BANDGRENZEN[b], b) for b in baender]
    p.bilder = [pic.kurve(f, np.maximum(loss, 0.001), _t("Verlust im Ring"), "dB", ziel=0.5, baender=grenzen,
                          markierung=f"{_ring_text(r, material, stack)}")]
    p.liste = [_t('{0} Ringkern(e) {1}, Material {2}').format(stack, r.name, material),
               _t('Isolierter Kupferdraht {0:g} mm außen (Lackdraht reicht für Empfang, für Senden mit {1:g} W Teflon- oder dickerer Draht)').format(draht_aussen, leistung),
               _t("Sockel/Anschlussklemmen, wetterfestes Gehäuse")]
    if art != "ruthroff":
        p.liste.append(_t('Kondensator Keramik/Glimmer, mindestens {0:g} kV spannungsfest, etwa 50 bis 200 pF (am besten ein paar verschiedene zum Ausprobieren)').format(_kondensator_kv(leistung, verhaeltnis)))
    p.schritte = _unun_schritte(art, verhaeltnis, n_primaer, n_sek, t, r, material, stack, leistung)
    p.messen = [_t("Assistent 'Balun oder Unun prüfen' (Seite Assistenten) öffnen."),
                _t("Am Ausgang einen Widerstand anschließen (50 Ω mal Verhältnis: ") +
                _t('{0:g} Ω, zum Beispiel {1}) und die Kurve messen. Das Messgerät sendet nur winzige Leistung, ein normaler Widerstand genügt. Miss ihn vorher mit dem Multimeter nach, denn seine Toleranz verfälscht sonst das SWR.').format(50 * verhaeltnis, _widerstand_vorschlag(50 * verhaeltnis)),
                _t('Erwartung laut Rechnung: SWR unter 1,5 und Verlust unter {0:.1f} dB auf deinen Bändern.').format(max(t.verlust_db[0], 0.5))]
    if art != "ruthroff":
        p.messen.append(_t("Kondensator ausprobieren: mit 50, 100 und 150 pF messen. Der beste Wert ist der, bei dem "
                        "das SWR auf deinen Bändern am flachsten ist. Hier ist die Rechnung nur eine Schätzung."))
    return p


def _anfang_band(namen):
    return (_t(" So fängst du an: Lass an jedem Ende etwa 5 cm überstehen. Lege die Drähte als Band von außen über den "
            "Ring, stecke sie durchs Loch, führe sie unter dem Ring zurück und gehe ein Stück weiter. Das Band liegt "
            "dabei leicht schräg, das ist richtig. Nimm am besten Drähte in verschiedenen Farben. Haben alle dieselbe "
            "Farbe, beschrifte sofort jedes Drahtende mit Klebeband (") + namen + _t("), sonst verwechselst du sie später."))


def _anfang_einzel(namen):
    return (_t(" So fängst du an: Lass an beiden Enden etwa 5 cm überstehen. Stecke den Draht von außen durchs Loch, "
            "führe ihn unter dem Ring zurück und gehe ein Stück weiter. Beschrifte beide Enden sofort mit Klebeband (")
            + namen + _t("), sonst verwechselst du sie später."))


def _unun_schritte(art, verhaeltnis, n1, n2, t, r, material, stack, leistung):
    if art == "efhw":
        l_klein = (n1 * R.windungslaenge_mm(r, stack) + 60) / 1000.0
        laengen = (_t('große Wicklung S etwa {0:.0f} cm, kleine Wicklung P etwa {1:.0f} cm, jeweils plus 5 cm Reserve').format(t.drahtlaenge * 100, l_klein * 100))
    else:
        laengen = _t('Drahtlänge je Wicklung {0:.0f} cm plus 5 cm Reserve').format(t.drahtlaenge * 100)
    s = [Schritt(_t("Teile bereitlegen"), _t("Ring, Draht, Anschlussbuchse und Gehäuse bereitlegen. Draht in der richtigen "
                 "Länge abschneiden: ") + laengen + "."),
         Schritt(_t("Ring vorbereiten"), (_t("Ring mit Isolierband umwickeln. ") if material in D.LEITENDE else "")
                 + _t("Kanten im Loch glätten, damit der Draht nicht scheuert."), _t("Sonst kann der Lack durchscheuern."),
                 _t("Das geht schief, wenn Lack beschädigt wird: Kurzschluss zwischen den Windungen."))]
    if art == "ruthroff" and verhaeltnis == 4:
        s += [Schritt(_t("Wicklungen A und B wickeln"), _t('Nimm zwei Drähte nebeneinander (am besten verdrillt) und wickle beide gemeinsam {0}-mal durch das Loch. Beide Drähte laufen in dieselbe Richtung, ohne sich zu kreuzen.').format(n1) + _anfang_band("A1, A2, B1, B2"),
                      _t("Zwei gleich lange Drähte nebeneinander halten die Wicklungen eng "
                      "gekoppelt. So arbeitet der Unun bis zu höheren Frequenzen."),
                      _t("Das geht schief, wenn die Drähte nicht gleich herum laufen: dann gibt es keinen Unun."),
                      pic.ring_windungen(n1, draehte=2)),
              Schritt(_t("Verbinden"), _t("Du hast vier Drahtenden: A1 (Anfang von A), A2 (Ende von A), B1 und B2. So wird verbunden:\n"
                      "1.  A1 an den Mittelstift der Eingangsbuchse (heiß).\n"
                      "2.  B2 ebenfalls an den Mittelstift, also zusammen mit A1.\n"
                      "3.  A2 an die Ausgangsklemme für den Antennendraht (heiß).\n"
                      "4.  B1 an Masse (Außenrand der Buchse).\n"
                      "Die zweite Ausgangsklemme (Gegengewicht oder Erde) kommt auch an Masse.\n\n")
                      + MASSE_HILFE + "\n\n" + FINDEN,
                      _t("Am Eingang liegt die Spannung an A. Wicklung B liegt zwischen Masse und dem Eingang. "
                      "Beide Spannungen addieren sich am Ausgang: doppelte Spannung, vierfacher Widerstand."),
                      _t("Das geht schief, wenn A und B vertauscht werden oder B1 und B2 verwechselt werden: dann "
                      "bekommst du keinen guten Wert. Du siehst es beim Nachmessen am SWR."),
                      pic.schema_ruthroff2(4))]
    elif art == "ruthroff":
        s += [Schritt(_t("Drei Wicklungen wickeln"), _t('Nimm drei Drähte nebeneinander (am besten verdrillt) und wickle alle gemeinsam {0}-mal durch das Loch. Drähte laufen in dieselbe Richtung.').format(n1)
                      + _anfang_band("A1, A2, B1, B2, C1, C2"),
                      _t("Drei gleich lange Drähte halten die Wicklungen eng gekoppelt."),
                      _t("Das geht schief, wenn die Drähte sich im Loch kreuzen: dann wird es mit hohen "
                      "Frequenzen schlechter."), pic.ring_windungen(n1, draehte=3)),
              Schritt(_t("Verbinden"), _t("Drei Wicklungen A, B, C mit den Enden A1/A2, B1/B2, C1/C2. So wird verbunden:\n"
                      "1.  A1 an Masse (Außenrand der Buchse).\n"
                      "2.  A2 und B1 zusammenlöten und an den Mittelstift (heiß).\n"
                      "3.  B2 und C1 nur miteinander verbinden, an sonst nichts.\n"
                      "4.  C2 an die Ausgangsklemme für den Antennendraht (heiß).\n"
                      "Die zweite Ausgangsklemme (Gegengewicht oder Erde) kommt auch an Masse.\n\n")
                      + MASSE_HILFE + "\n\n" + FINDEN,
                      _t("Die drei Wicklungen sind hintereinander geschaltet. Der Eingang greift nach der ersten ab. "
                      "Am Ausgang liegen A, B und C zusammen, also dreimal so viel Spannung und neunmal so viel Widerstand."),
                      _t("Das geht schief, wenn B2 und C1 aus Versehen an Masse oder den Mittelstift kommen: dann "
                      "fehlt ein Teil der Wicklung."), pic.schema_ruthroff2(9))]
    else:
        ukv = _kondensator_kv(leistung, verhaeltnis)
        s += [Schritt(_t("Kleine Wicklung P wickeln"), _t('Wickle {0} Windungen für den Eingang (zum Funkgerät). Das ist die kleine Wicklung P.').format(n1) + _anfang_einzel("P1, P2"),
                      _t("Wenige Windungen sind der Eingang mit kleinem Widerstand."),
                      _t("Das geht schief, wenn du dich verzählst: das Windungsverhältnis bestimmt die Übersetzung.")),
              Schritt(_t("Große Wicklung S wickeln"), _t('Wickle {0} Windungen für den langen Draht. Das ist die große Wicklung S. Sie läuft im selben Drehsinn um den Ring wie P. Verteile die Windungen gleichmäßig und lass sie sich nicht mit P kreuzen.').format(n2) + _anfang_einzel("S1, S2"),
                      _t('Das Verhältnis der Windungen bestimmt, wie stark der Widerstand steigt: Windungsverhältnis {0}:{1} gibt etwa {2:.0f}:1.').format(n2, n1, (n2 / n1) ** 2),
                      _t("Das geht schief, wenn sich P und S kreuzen oder verrutschen: dann ändert sich die Kopplung "
                      "und das SWR wird schlechter. Binde beide Wicklungen fest."), pic.ring_windungen(n2)),
              Schritt(_t("Kondensator anschließen"), _t('Löte einen kleinen Kondensator, zum Beispiel 100 pF, von S2 nach Masse (parallel zur großen Wicklung). Er muss mindestens {0:g} kV aushalten. Der beste Wert wird beim Nachmessen gefunden (50 bis 200 pF).').format(ukv),
                      _t("Draht, Windungen und Kern bilden zusammen einen Schwingkreis. Der Kondensator verschiebt ihn "
                      "so, dass das SWR auf deinen Bändern flach wird."),
                      _t("Das geht schief, wenn der Kondensator nicht spannungsfest genug ist: dann schlägt er durch "
                      "oder wird heiß.")),
              Schritt(_t("Anschlüsse"), _t("Kleine Wicklung P (Enden P1, P2) und große Wicklung S (Enden S1, S2). So wird verbunden:\n"
                      "1.  P1 an den Mittelstift der Eingangsbuchse (heiß).\n"
                      "2.  P2 an Masse (Außenrand der Buchse).\n"
                      "3.  S1 ebenfalls an Masse.\n"
                      "4.  S2 an die Klemme für den langen Antennendraht (heiß).\n"
                      "5.  Der Kondensator kommt von S2 nach Masse (parallel zur großen Wicklung).\n"
                      "Das Gegengewicht oder die Mantelwellensperre kommt an Masse.\n\n")
                      + MASSE_HILFE + "\n\n" + FINDEN,
                      _t("P wird vom Funkgerät gespeist, S erhöht die Spannung. Beide Wicklungen teilen sich die Masse, es gibt also "
                      "keine galvanische Trennung: der Antennendraht ist über die Wicklung mit der Buchse verbunden."),
                      _t("Das geht schief, wenn S2 an Masse statt an den Draht kommt oder der Kondensator an den "
                      "Mittelstift: dann kommt nichts bei der Antenne an."), pic.schema_efhw2(n1, n2, 100))]
    einbau = _t("Das geht schief, wenn Wasser eindringt: dann ändert sich alles und es korrodiert.")
    if verhaeltnis >= 36:
        einbau += (_t(" Halte die heiße Klemme (Antennendraht) mindestens 1 cm von Masse entfernt: beim Senden liegen "
                   "dort hunderte Volt (bei 100 W kurzzeitig bis etwa 700 Volt). Nicht anfassen, solange gesendet wird: "
                   "das kann Verbrennungen machen."))
    else:
        einbau += (_t(" Beim Senden liegt am heißen Anschluss Hochfrequenzspannung (bei 100 W kurzzeitig etwa 200 bis "
                   "300 Volt). Nicht anfassen, solange gesendet wird."))
    s += [Schritt(_t("Einbauen"), _t("Setze alles in ein wetterfestes Gehäuse. Der Draht soll nicht über den Ring "
                  "gespannt sein und sich nicht bewegen."), "", einbau),
          Schritt(_t("Messen und prüfen"), _t("Miss den Unun jetzt nach. Das ist der wichtigste Schritt. Kalibriere das Messgerät "
                  "vorher auf der Seite 'Kalibrieren'."),
                  _t("Rechnen ist nur eine Schätzung, Messen zeigt die Wahrheit."))]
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
        return _t("selbst bestimmen")
    return _t('{0}, {1} Windungen (wird {2}, {3:+.0f} %)').format(s['kern'], s['windungen'], _fmt_l(s['l_echt']), s['abw'])


def plan_filter(art, fc=None, n=5, typ="butter", leistung=100.0, f0=None, bandbreite=None, mischung="2"):
    ziel = ZIELE[5] if art == "tiefpass" else ZIELE[6]
    n_hinweis = ""
    if n % 2 == 0:       # nur ungerade Stufenzahlen ergeben ein Filter mit 50 Ohm auf beiden Seiten
        n += 1
        n_hinweis = (_t(' Es gibt nur ungerade Stufenzahlen (sonst passt das Filter nicht an 50 Ω auf beiden Seiten), deshalb wurde auf {0} Stufen aufgerundet.').format(n))
    try:
        d = R.filter_entwurf(art, fc, n, typ, 0.1, leistung, mischung, 50.0, f0, bandbreite)
    except Exception as e:  # unsinnige Eingabe
        return Plan(ziel, 2, _t('Das lässt sich so nicht berechnen ({0}).').format(e))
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
                if t["spule"] and t["spule"]["kern"] not in _LUFT:   # Luftspulen stellt man beim Messen nach
                    worst = max(worst, abs(t["abw"]))
        else:
            zweige.append((t["kind"], f"{_fmt_l(t['soll_l'])} | {_fmt_c(t['soll_c'])}"))
            worst = max(worst, abs(t["abw_c"]))
            if t["spule"] and t["spule"]["kern"] not in _LUFT:
                worst = max(worst, abs(t["abw_l"]))
            if t["soll_c"] > 5e-9:
                zu_gross = True
    strom = d["strom"]
    p.ampel = 0 if worst < 6 else (1 if worst < 15 else 2)
    if zu_gross:
        p.ampel = 2
    if art == "tiefpass":
        p.kurz = (_t('{0}: {1}-stufiger Tiefpass für {2}, Bauteile weichen höchstens {3:.0f} % ab.').format(AMPEL_TEXT[p.ampel], n, mhz(fc), worst))
        if typ == "cheby":
            eps = math.sqrt(10 ** (0.1 / 10) - 1)
            f3 = fc * math.cosh(math.acosh(1 / eps) / n)
            grenz = (_t('Bei Tschebyscheff ist die Grenzfrequenz ({0}) das Ende des Durchlassbereichs: dort ist es erst 0,1 dB leiser. 3 dB leiser wird es bei etwa {1}.').format(mhz(fc), mhz(f3)))
        else:
            grenz = _t('Die Grenzfrequenz ({0}) ist die Stelle, an der es 3 dB leiser wird.').format(mhz(fc))
        p.erklaerung = (_t("Ein Tiefpass lässt tiefe Frequenzen durch und hält hohe (Oberwellen) zurück. ") + grenz)
    else:
        p.kurz = (_t('{0}: {1}-stufiger Bandpass um {2}, Bandbreite {3}.').format(AMPEL_TEXT[p.ampel], n, mhz(f0), mhz(bandbreite)))
        breite = (_t("Die Bandbreite ist der Abstand der beiden Frequenzen, bei denen es 3 dB leiser wird.")
                  if typ != "cheby" else
                  _t("Die Bandbreite ist die Breite des welligen Durchlassbereichs (Tschebyscheff). 3 dB leiser wird es "
                  "etwas weiter außen."))
        p.erklaerung = (_t("Ein Bandpass lässt nur ein schmales Frequenzband durch. ") + breite + _t(" Je schmaler das Band, "
                        "desto genauer müssen die Bauteile sein. Mit selbst gewickelten Spulen ist ein sehr "
                        "schmales Filter schwer zu bauen."))
    if zu_gross:
        p.erklaerung += (_t(" ACHTUNG: Für dieses schmale Band kommen riesige Kondensatoren (mehrere nF) und winzige "
                         "Spulen heraus. Das ist mit normalen Bauteilen kaum zu bauen. Mach das Band breiter oder "
                         "nimm weniger Stufen."))
    p.erklaerung += n_hinweis
    ci = li = ki = 0
    for t in d["teile"]:
        if art == "tiefpass":
            if t["kind"] == "C":
                ci += 1
                v = t["vorschlag"]
                p.zahlen.append((_t('Kondensator {0} (von links)').format(ci),
                                 _t('{0} gebraucht, nimm {1} pF ({2:+.1f} %)').format(_fmt_c(t['soll']), '+'.join(f'{x:g}' for x in v), t['abw'])))
            else:
                li += 1
                p.zahlen.append((_t('Spule {0} (von links)').format(li), f"{_fmt_l(t['soll'])}: {_spulen_text(t['spule'])}"))
        else:
            ki += 1
            p.zahlen.append((_t('{0} {1} (von links)').format(_t('Parallelkreis') if t['kind'] == 'P' else _t('Reihenkreis'), ki),
                             f"L {_fmt_l(t['soll_l'])}: {_spulen_text(t['spule'])}; C {_fmt_c(t['soll_c'])}: "
                             f"{'+'.join(f'{x:g}' for x in t['vorschlag'])} pF"))
    p.zahlen.append((_t("Strom im Filter bei ") + f"{leistung:g} W", _t('{0:.1f} A (mit SWR-Reserve), Spannung bis {1:.0f} V Spitze').format(strom, d['spannung'])))
    spulen = [t["spule"] for t in d["teile"] if t.get("spule")]
    ring_sp = [s for s in spulen if s["kern"] not in _LUFT]
    luft_sp = [s for s in spulen if s["kern"] in _LUFT]
    p.warnungen = [_t('Kondensatoren: Typ C0G / NP0 (Keramik) oder Glimmer, mindestens {0} V. Normale Keramikscheiben mit unbekanntem Typ haben falsche Werte.').format(max(500, math.ceil(d['spannung'] * 2 / 100) * 100))]
    if ring_sp:
        p.warnungen.append(_t("Spulen aus Eisenpulverringen (Mischung 2) werden bei hoher Leistung warm. Ferrit ist hier "
                           "falsch, er hat zu viele Verluste."))
    p.warnungen.append(_t("Ein Filter muss an beiden Seiten 50 Ω sehen. Eine schlechte Antenne macht die Kurve kaputt."))
    real = []                     # Luftspulen stellt man beim Messen nach: dafuer gilt der Sollwert
    for teil, z in zip(d["teile"], d["real"]):
        sp = teil.get("spule")
        luft = bool(sp) and sp["kern"] in _LUFT
        if art == "tiefpass":
            real.append(("L", teil["soll"]) if (teil["kind"] == "L" and luft) else z)
        else:
            real.append((z[0], teil["soll_l"], z[2]) if luft else z)
    f = np.geomspace(1e6, 200e6, 120) if art == "tiefpass" else np.geomspace(f0 * 0.5, f0 * 1.6, 120)
    s21, s11 = R.antwort(real, f, q_spule=100)
    p.bilder = [pic.schema_leiter(zweige, art),
                pic.kurve(f, np.maximum(-s21, 0.0), _t("Dämpfung (Rechnung)"), "dB", logy=False)]
    # Einkaufszettel aus den tatsaechlich gewaehlten Spulen
    p.liste = [_t("Kondensatoren C0G/NP0 oder Glimmer in den angegebenen Werten (E12-Reihe), von jedem Wert ein paar mehr "
               "zum Aussuchen")]
    if ring_sp:
        zaehl = {}
        for s in ring_sp:
            zaehl[s["kern"]] = zaehl.get(s["kern"], 0) + 1
        p.liste.append(_t('Eisenpulverringe (Mischung {0}{1}): ').format(mischung, _t(', rot') if mischung == '2' else '')
                       + ", ".join(f"{k}× {name}" for name, k in zaehl.items()))
    if luft_sp:
        p.liste.append(_t('Dorn mit {0:g} mm Durchmesser für die Luftspulen (zum Beispiel ein Bohrer oder ein Rohr)').format(luft_sp[0]['dorn_mm']))
    if spulen:
        p.liste.append(_t('Kupferlackdraht {0:g} mm, insgesamt etwa {1:.1f} m').format(spulen[0]['draht'], sum(s['drahtlaenge'] for s in spulen) + 0.2))
    p.liste.append(_t("Gehäuse aus Metall mit Trennwänden und Buchsen"))
    # Spulen-Schritt: Ringe und Luftspulen sind verschieden zu wickeln
    text, warum, schief, bild = [], [], [], ""
    if ring_sp:
        text.append(_t("Ringspulen: Wickle jede Spule auf den angegebenen Ring mit der berechneten Windungszahl. Zähle die "
                    "Kabel im Loch und verteile die Windungen gleichmäßig um den Ring."))
        warum.append(_t("Der Ring bestimmt L = AL × N²."))
        schief.append(_t("Das geht schief, wenn eine Windung fehlt: die Spule wird deutlich kleiner (Fehler wächst mit N²)."))
        bild = pic.zaehlbild()
    if luft_sp:
        text.append(_t('Luftspulen: Wickle die Windungen mit Abstand von etwa einer Drahtdicke nebeneinander auf einen Dorn von {0:g} mm Durchmesser und ziehe die Spule ab. Sie ist danach etwa {1:.0f} mm lang.').format(luft_sp[0]['dorn_mm'], luft_sp[0]['laenge_mm']))
        warum.append(_t("Eine Luftspule hat keinen Kern. Ihr Wert hängt von Durchmesser, Länge und Windungszahl ab, "
                     "deshalb stellt man sie beim Messen nach: auseinanderziehen macht sie kleiner, "
                     "zusammenschieben größer."))
        schief.append(_t("Das geht schief, wenn die Spule beim Einbau gequetscht wird oder dicht an Metall liegt: dann "
                      "ändert sich ihr Wert."))
    if ring_sp and luft_sp:
        schief = [_t("Das geht schief, wenn bei einer Ringspule eine Windung fehlt (die Spule wird deutlich kleiner, der "
                  "Fehler wächst mit N²) oder wenn eine Luftspule beim Einbau gequetscht wird oder dicht an Metall liegt.")]
    p.schritte = [
        Schritt(_t("Teile besorgen"), _t("Kaufe die Kondensatoren und den Draht (und die Ringe, falls genannt) wie in der "
                "Liste. Kaufe von jedem Kondensatorwert ein paar mehr, dann kannst du die passenden aussuchen."),
                _t("Kondensatoren haben Toleranzen, du brauchst Auswahl.")),
        Schritt(_t("Spulen wickeln"), " ".join(text) if text else _t("Wickle die Spulen mit der berechneten Windungszahl."),
                " ".join(warum), " ".join(schief), bild),
        Schritt(_t("Aufbauen"), _t("Setze alles in der Reihenfolge aus dem Bild in ein Gehäuse. Leitungen kurz halten. "
                "Eingang links, Ausgang rechts, Metallwände zwischen den Stufen."), _t("Lange Drähte sind selbst "
                "kleine Spulen und verschieben die Werte."), _t("Das geht schief, wenn Ein- und Ausgang nebeneinander "
                "liegen: dann geht Signal vorbei am Filter."), pic.schema_leiter(zweige, art)),
        Schritt(_t("Messen und prüfen"), _t("Miss die Kurve mit dem Messgerät (Seite 'Filter / Durchgang'). Passe dann die "
                "Spulen etwas an: Windungen auseinanderziehen macht die Spule kleiner."),
                _t("Rechnen ist nur eine Schätzung, Messen zeigt die Wahrheit."))]
    # Erwartungswerte aus der Rechnung mit den echten Bauteilen (Spulengüte 100)
    if art == "tiefpass":
        fx = np.array([fc / 3, fc, 2 * fc])
    else:
        fx = np.array([f0, f0 - bandbreite / 2, f0 + bandbreite / 2])
    s21x, _ = R.antwort(real, fx, q_spule=100)
    att = [float(max(-v, 0.0)) for v in s21x]
    p.messen = [_t("Seite 'Filter / Durchgang' öffnen, Filter zwischen Port 1 und Port 2 schalten, Kurve messen.")]
    if art == "tiefpass":
        p.messen.append(_t('Erwartung laut Rechnung (mit den gerundeten Kondensatorwerten, Luftspulen auf Sollwert nachgestellt, Spulengüte 100): bei {0} etwa {1:.1f} dB, bei {2} etwa {3:.1f} dB und bei {4} etwa {5:.0f} dB Dämpfung.').format(mhz(fc / 3), att[0], mhz(fc), att[1], mhz(2 * fc), att[2]))
        p.messen.append(_t("Liegt die gemessene Grenzfrequenz zu tief, ziehe die Windungen der Spulen etwas auseinander. "
                        "Liegt sie zu hoch, schiebe sie zusammen."))
    else:
        p.messen.append(_t('Erwartung laut Rechnung (mit den gerundeten Kondensatorwerten, Luftspulen auf Sollwert nachgestellt, Spulengüte 100): in der Mitte ({0}) etwa {1:.1f} dB Dämpfung, an den Rändern ({2} und {3}) etwa {4:.1f} und {5:.1f} dB.').format(mhz(f0), att[0], mhz(f0 - bandbreite / 2), mhz(f0 + bandbreite / 2), att[1], att[2]))
        p.messen.append(_t("Liegt die Mitte zu tief, ziehe die Windungen der Spulen etwas auseinander. Liegt sie zu hoch, "
                        "schiebe sie zusammen."))
    return p


def als_text(plan):
    """Das Rezept als reiner Text (zum Speichern oder Drucken)."""
    z = [_t("SIMPLEVNA BAU-ASSISTENT"), "=" * 30, HAFTUNG, "", plan.ziel, "-" * len(plan.ziel),
         (plan.kurz if plan.kurz.startswith(AMPEL_TEXT[plan.ampel]) else f"{AMPEL_TEXT[plan.ampel]}: {plan.kurz}"),
         "", plan.erklaerung, ""]
    if plan.zahlen:
        z.append(_t("Zahlen"))
        z += [f"  {a}: {b}" for a, b in plan.zahlen]
        z.append("")
    if plan.alternativen:
        z.append(_t("Alternativen"))
        z += [f"  - {a}" for a in plan.alternativen]
        z.append("")
    if plan.warnungen:
        z.append(_t("Achtung"))
        z += [f"  ! {a}" for a in plan.warnungen]
        z.append("")
    if plan.liste:
        z.append(_t("Einkaufszettel"))
        z += [f"  [ ] {a}" for a in plan.liste]
        z.append("")
    z.append(_t("Schritte"))
    for i, s in enumerate(plan.schritte, 1):
        z.append(f"  [ ] {i}. {s.titel}: {s.text}")
        if s.warum:
            z.append(_t('      Warum? {0}').format(s.warum))
        if s.schief:
            z.append(f"      {s.schief}")
    z.append("")
    if plan.messen:
        z.append(_t("Nachmessen"))
        z += [f"  - {a}" for a in plan.messen]
        z.append("")
    z += [DURCHSCHNITT, "", BEZUG]
    return "\n".join(z)
