"""Gefuehrte Messungen fuer Einsteiger: Texte, Rechenwege und Urteile (ohne Oberflaeche).

Messverfahren:
  Bauteil in Reihe zwischen PORT 1 und PORT 2:  Z = 100 * (1 - S21) / S21   (50-Ohm-System)
  Kabeldaempfung mit offenem Ende:              A = -S11[dB] / 2
  Moxon-Masse nach L. B. Cebik, W4RNL (Naeherungsgleichungen, Draht 1e-5 bis 1e-2 Wellenlaengen)
"""

from dataclasses import dataclass, field

import numpy as np

from . import cables

C0 = 299_792_458.0


def num(v, digits=1):
    return f"{v:.{digits}f}".replace(".", ",")


def mhz(f):
    return f"{num(f / 1e6, 3)} MHz"


def swr_of(gamma):
    m = np.minimum(np.abs(gamma), 0.999)
    return (1 + m) / (1 - m)


def z_of(gamma):
    d = 1 - gamma
    d = np.where(np.abs(d) < 1e-9, 1e-9, d)
    return 50 * (1 + gamma) / d


def z_series(s21):
    s = np.where(np.abs(s21) < 1e-6, 1e-6, s21)
    return 100 * (1 - s) / s


def swr_text(s):
    return "über 20" if s > 20 else num(s, 2)


@dataclass
class Result:
    level: int                      # 0 gut, 1 mittel, 2 schlecht
    head: str
    facts: list = field(default_factory=list)    # (Name, Wert)
    todo: list = field(default_factory=list)     # Saetze "Das kannst du tun"
    curves: list = field(default_factory=list)   # (Name, Werte, Farbrolle)
    unit: str = ""
    ylim: tuple = None
    limit: float = None
    mark: float = None              # Frequenz, die im Diagramm markiert wird


@dataclass
class Param:
    key: str
    name: str
    value: object
    lo: float = 0
    hi: float = 1
    suffix: str = ""
    decimals: int = 0
    choices: tuple = ()             # ((Text, Wert), ...) fuer Auswahllisten
    presets: tuple = ()             # Standardwerte als Auswahl (Zahl oder (Text, Zahl)); danach "Eigener Wert"
    tip: str = ""


@dataclass
class Guide:
    key: str
    group: str
    title: str
    what: str
    need: tuple
    steps: tuple
    wiring: tuple                   # Kaestchen von links nach rechts
    params: tuple
    plan: object                    # Werte -> (Start Hz, Stopp Hz, Punkte)
    evaluate: object                # (f, s11, s21, Werte) -> Result
    two_port: bool = False
    antenna: bool = False           # Tagebuch und Abstimmton anbieten
    safety: tuple = ()              # Warnhinweise, immer sichtbar


# ---------------------------------------------------------------- Antennen

def resonance(f, s11, target):
    """Reihenresonanz (Blindanteil wechselt von - nach +) nahe am Ziel, sonst bestes SWR.
    Gibt (Frequenz, Index, echt) zurueck."""
    z = z_of(s11)
    x = z.imag
    found = []
    for i in range(len(f) - 1):
        if x[i] < 0 <= x[i + 1] and z.real[i] < 500:
            t = -x[i] / (x[i + 1] - x[i])
            found.append((f[i] + t * (f[i + 1] - f[i]), i))
    s = swr_of(s11)
    best = int(np.argmin(s))
    if found:
        fr, i = min(found, key=lambda v: abs(v[0] - target))
        # nur ernst nehmen, wenn dort auch die Anpassung brauchbar ist oder nichts Besseres da ist
        if s[i] < 5 or s[i] < 1.5 * s[best]:
            return float(fr), i, True
    return float(f[best]), best, False


def antenna_result(f, s11, target, length, hints, cut="", at_antenna=False, calibrated=True):
    """at_antenna: Kalibriert wurde am antennenseitigen Ende. Nur dann sagen Blind- und Wirkwiderstand etwas
    ueber die Antenne aus; durch ein Kabel gemessen zaehlt allein das SWR-Minimum."""
    s = swr_of(s11)
    z = z_of(s11)
    at = int(np.argmin(np.abs(f - target)))
    best = int(np.argmin(s))
    if at_antenna and calibrated:
        fr, i, real = resonance(f, s11, target)
    else:
        fr, i, real = float(f[best]), best, False
    level = 0 if s[at] <= 2 else 1 if s[at] <= 3 else 2
    head = {0: "Gut angepasst.", 1: "Grenzwertig: besser noch abgleichen.", 2: "So noch nicht senden."}[level]
    name = "Resonanz" if real else "Bestes SWR liegt bei (Näherung für die Resonanz)"
    facts = [("SWR auf deiner Wunschfrequenz " + mhz(target), swr_text(s[at])),
             ("Bestes SWR", f"{swr_text(s[best])} bei {mhz(f[best])}"),
             (name, mhz(fr))]
    if at_antenna and calibrated:
        facts.append(("Widerstand dort", f"{num(z.real[i], 0)} Ω"))
    todo = []
    clear = real or (best not in (0, len(f) - 1) and s[best] < 10)
    off = (fr - target) / target
    if not calibrated:
        level = max(level, 1)
        head = "Nicht kalibriert: nur eine grobe Anzeige."
        todo.append("Kalibriere zuerst. Ohne passende Kalibrierung gebe ich kein Sendeurteil und keine "
                    "Schneidemaße.")
    elif not clear:
        level, head = 2, "Keine Resonanz im gemessenen Bereich."
        todo.append("Prüfe zuerst Stecker, Kabel und ob alle Drähte angeschlossen sind. Stimmt alles, ist die "
                    "Länge weit daneben.")
    elif abs(off) < 0.005:
        todo.append("Die Länge passt. Nicht mehr kürzen.")
    else:
        word = "zu lang" if off < 0 else "zu kurz"
        verb = "kürzen" if off < 0 else "verlängern"
        text = (f"Die beste Stelle liegt {'unter' if off < 0 else 'über'} deinem Ziel: Die Antenne ist "
                f"wahrscheinlich {word}.")
        if cut and length > 0:
            delta = abs(length * (1 - fr / target)) * 100
            if cut == "t2lt":
                text += f" Rechnerisch NUR den oberen Strahler um {num(delta, 0)} cm {verb} (umklappen statt abschneiden)."
            elif cut == "moxon":
                text += f" Rechnerisch den Strahler an JEDEM seiner zwei Enden um {num(delta / 2, 1)} cm {verb}."
            else:
                text += f" Rechnerisch {cut} um {num(delta, 0)} cm {verb} (neue Länge {num(length * fr / target, 2)} m)."
        elif cut:
            text += " Trage oben die jetzige Länge ein, dann rechne ich dir die Zentimeter aus."
        else:
            text += f" In kleinen Schritten {verb} bzw. nach der Anleitung des Herstellers abstimmen und neu messen."
        todo.append(text)
        if off < 0:
            todo.append("Schneide nicht alles auf einmal ab: erst die Hälfte, neu messen, dann den Rest. "
                        "Bei Draht besser erst umklappen als abschneiden.")
    if not at_antenna and calibrated:
        todo.append("Du hast durch das Antennenkabel gemessen. Darum werte ich nur das SWR aus. Ein Kabel mit "
                    "Verlust zeigt das SWR außerdem besser, als es an der Antenne ist. Genauer wird es, wenn du "
                    "am Kabelende bei der Antenne kalibrierst.")
    todo += hints(float(z.real[i]), float(s[i]), real)
    return Result(level, head, facts, todo, [("SWR", np.minimum(s, 10), "accent")], "SWR", (1, 10), 2.0, fr)


def _hints_dipole(r, s, real):
    out = []
    if real and s > 1.5 and r > 90:
        out.append("Der Widerstand ist hoch. Beim Dipol hängt er von der Höhe ab: Höhe ändern hilft oft.")
    if real and s > 1.5 and r < 35:
        out.append("Der Widerstand ist niedrig. Meist hängt der Dipol zu tief oder nah an Metall. Höher hängen.")
    out.append("Direkt am Speisepunkt gehört eine Mantelwellensperre (1:1) hin. Ändert sich die Messung, wenn du "
               "das Kabel anfasst, fehlt sie.")
    return out


def _hints_invv(r, s, real):
    out = ["Die Drahtenden möglichst hoch und weg vom Boden halten; der Winkel an der Spitze sollte nicht unter "
           "90 Grad liegen."]
    if real and r < 35 and s > 1.5:
        out.append("Niedriger Widerstand: Winkel zwischen den Schenkeln größer machen (Enden weiter nach außen).")
    return out + _hints_dipole(r, s, real)[-1:]


def _hints_efhw(r, s, real):
    out = ["Endgespeiste Antennen arbeiten auch auf Vielfachen (z. B. 40, 20, 15, 10 m). Nach jeder Änderung "
           "alle gewünschten Bänder prüfen: Die Vielfachen liegen nicht genau beim Doppelten.",
           "Miss immer so, wie du sie benutzt: mit Übertrager (49:1 oder 64:1), Gegengewicht und Kabel.",
           "Ändert sich die Messung beim Anfassen des Kabels, setze eine Mantelwellensperre ein paar Meter vom "
           "Übertrager entfernt ins Kabel."]
    if s > 2:
        out.append("Bleibt das SWR überall hoch, prüfe den Übertrager einzeln: Assistent „Balun oder Unun prüfen“.")
    return out


def _hints_vertical(r, s, real):
    out = []
    if real and r > 60:
        out.append("Der Widerstand ist für einen Viertelwellenstrahler hoch. Das deutet auf eine schlechte Masse: "
                   "mehr oder längere Radials. Ein gutes SWR allein heißt hier nicht, dass viel abgestrahlt wird.")
    if real and r < 40 and s > 1.3:
        out.append("Um 36 Ω ist bei waagerechten Radials normal. Radials schräg nach unten (etwa 45 Grad) "
                   "heben den Wert Richtung 50 Ω.")
    out.append("Eine Mantelwellensperre am Fußpunkt hält Strom vom Kabelmantel fern.")
    return out


def _hints_moxon(r, s, real):
    out = ["Der Spalt zwischen den Drahtenden ist das empfindlichste Maß. Die Enden zunächst mit etwas Reserve "
           "umklappen statt abschneiden und nach jeder Änderung den Spalt wieder auf das Planmaß einstellen.",
           "Zum Abgleich nur den Strahler (die gespeiste Seite) ändern, den Reflektor zuerst nach Plan lassen.",
           "Das Vor-Rück-Verhältnis (Richtwirkung) kann der VNA an der Antenne nicht messen. Dafür brauchst du "
           "eine Gegenstation oder ein Feldstärkemessgerät."]
    if real and s > 1.5 and not 35 <= r <= 70:
        out.append("Der Widerstand sollte um 50 Ω liegen. Spalt und Maße mit dem Bauplan vergleichen.")
    return out


def _hints_t2lt(r, s, real):
    return ["Fass die Luftspule und das Kabel darunter an und miss dabei erneut. Ändert sich das SWR deutlich, "
            "sperrt die Spule nicht richtig: Durchmesser und Windungszahl prüfen, Windungen eng nebeneinander.",
            "Die Antenne senkrecht und frei aufhängen (Glasfiber-Mast, kein Metall oder Carbon), die Spule "
            "möglichst hoch über dem Boden."]


def _hints_mobile(r, s, real):
    return ["Am Fahrzeug messen, mit allem wie im Betrieb: Türen zu, Antenne an ihrem Platz, weg von Wänden.",
            "Der Antennenfuß braucht eine gute Verbindung zur Karosserie. Bei Magnetfüßen ändert der Platz "
            "auf dem Dach das Ergebnis.",
            "Kurze Antennen sind schmalbandig. Stelle die Mitte auf den Kanal, den du am meisten nutzt."]


def _hints_other(r, s, real):
    return ["Messe die Antenne dort und so, wie sie später betrieben wird.",
            "Ein gutes SWR sagt nur, dass die Leistung in die Antenne geht, nicht wie gut sie abstrahlt. Auch "
            "ein 50-Ω-Widerstand hat SWR 1,0."]


SAFE_ANT = (
    "STROMLEITUNGEN: Antenne und Mast so weit weg aufbauen, dass sie auch beim Umfallen oder Reißen niemals eine "
    "Leitung erreichen. Lebensgefahr!",
    "Auf Leiter und Dach gegen Absturz sichern, möglichst nicht allein arbeiten.",
    "Bei Gewitter oder Gewitterluft nicht messen und die Antenne nicht anschließen.",
    "Kein Sender in der Nähe darf senden (auch nicht auf einer anderen Antenne): Das kann den VNA zerstören.",
    "Beim späteren Senden führen Drahtenden hohe Spannung. So hängen, dass niemand sie berühren kann.")


def _antenna(key, title, what, need, steps, wiring, target, length, hints, length_name, cut="", span=0.25):
    def plan(v):
        t = v["target"] * 1e6
        return max(100e3, t * (1 - span)), min(6.3e9, t * (1 + span)), 401

    def evaluate(f, s11, s21, v):
        return antenna_result(f, s11, v["target"] * 1e6, v.get("length", 0), hints, cut,
                              v.get("where") == "ant", v.get("calibrated", True))

    params = [Param("target", "Wunschfrequenz", target, 0.1, 6000, " MHz", 3),
              Param("where", "Wo hast du kalibriert?", "vna", choices=(
                  ("Am VNA bzw. vor dem Antennenkabel", "vna"),
                  ("Am Kabelende bei der Antenne (genauer)", "ant")))]
    if length_name:
        params.append(Param("length", length_name, length, 0, 1000, " m", 2,
                            tip="0 lassen, wenn unbekannt"))
    return Guide(key, "Antennen", title, what, need, steps, wiring, tuple(params), plan, evaluate, antenna=True,
                 safety=SAFE_ANT)


ANT_NEED = ("LiteVNA, an PORT 1 kalibriert. Am genauesten: die Kalibrierteile (Kurzschluss, offen, 50 Ω) am "
            "antennenseitigen Ende des Kabels ansetzen. Am VNA kalibriert geht auch, dann zählt nur das SWR",
            "das Antennenkabel und eventuell einen Adapter auf SMA")
ANT_STEPS = ("Ist die Antenne noch am Funkgerät? Antennenkabel vom Funkgerät abziehen und das Funkgerät AUSSCHALTEN (am besten Akku oder Netzteil ab), damit es nicht senden kann. Die Sendeleistung zerstört den VNA sofort.",
             "Statische Ladung ableiten: den Schirm des Antennenkabels an eine Erdung halten, dann den "
             "Mittelleiter kurz mit Schirm und Erdung verbinden. Danach sofort an PORT 1.",
             "Oben Wunschfrequenz, Kalibrierstelle und, wenn bekannt, die jetzige Länge eintragen.",
             "Zwei Schritte zurücktreten, Kabel nicht anfassen, „Messen“ drücken.")
ANT_WIRE = ("VNA PORT 1", "Kabel", "Antenne")

GUIDES = [
    _antenna("dipol", "Dipol", "Zwei gleich lange Drähte, in der Mitte gespeist. Zusammen etwa eine halbe "
             "Wellenlänge. Faustformel für die Gesamtlänge: 142,5 geteilt durch die Frequenz in MHz (in Metern).",
             ANT_NEED, ANT_STEPS, ANT_WIRE, 14.175, 0.0, _hints_dipole, "Länge eines Schenkels", "JEDEN der beiden Schenkel"),
    _antenna("invv", "Inverted V", "Ein Dipol mit nur einem Mast: Die Mitte hängt oben, beide Enden gehen schräg "
             "nach unten.", ANT_NEED, ANT_STEPS, ANT_WIRE, 7.1, 0.0, _hints_invv, "Länge eines Schenkels", "JEDEN der beiden Schenkel"),
    _antenna("endfed", "Endfed (endgespeiste Halbwelle)", "Ein langer Draht, an einem Ende über einen "
             "Übertrager (meist 49:1) gespeist, weil dort einige tausend Ohm anliegen.",
             ANT_NEED + ("den zugehörigen Übertrager",), ANT_STEPS, ("VNA PORT 1", "Kabel", "49:1", "langer Draht"),
             7.1, 0.0, _hints_efhw, "Länge des Drahtes", "den Draht"),
    _antenna("vertikal", "Vertikal / Groundplane", "Ein senkrechter Strahler von etwa einem Viertel der "
             "Wellenlänge mit Radials als Gegengewicht. Faustformel: 71 geteilt durch MHz (in Metern).",
             ANT_NEED, ANT_STEPS, ("VNA PORT 1", "Kabel", "Fußpunkt", "Strahler + Radials"), 28.5, 0.0,
             _hints_vertical, "Länge des Strahlers", "den Strahler"),
    _antenna("moxon", "Moxon", "Eine Richtantenne aus zwei abgeknickten Drähten: ein gespeister Strahler und "
             "dahinter ein Reflektor. Die Maße rechnet dir der Assistent „Moxon-Maße berechnen“.",
             ANT_NEED, ANT_STEPS, ("VNA PORT 1", "Kabel", "1:1-Sperre", "Strahler | Reflektor"), 28.4, 0.0,
             _hints_moxon, "Länge des Strahlers (mit Enden)", "moxon", 0.15),
    _antenna("t2lt", "T2LT (Koax-Dipol mit Luftspule)", "Ein senkrechter Halbwellendipol aus Koaxkabel: oben "
             "ein Draht bzw. der freigelegte Innenleiter, darunter ein Stück Kabel, dessen Außenseite strahlt, "
             "darunter die Luftspule als Sperre. Die Maße rechnet dir „T2LT berechnen“.",
             ANT_NEED, ANT_STEPS, ("VNA PORT 1", "Zuleitung", "Luftspule", "Koax-Teil", "oberer Strahler"), 27.205,
             0.0, _hints_t2lt, "Länge oberer + unterer Teil zusammen", "t2lt", 0.2),
    _antenna("mobil", "CB- und Mobilantenne", "Verkürzte Antenne am Fahrzeug oder auf dem Balkon. Abgeglichen "
             "wird meist über die Länge des Strahlers oder eine Stellschraube.", ANT_NEED, ANT_STEPS,
             ("VNA PORT 1", "Kabel", "Fuß + Karosserie", "Strahler"), 27.205, 0.0, _hints_mobile,
             "", "", 0.15),
    _antenna("sonstige", "Andere Antenne (Yagi, Magnetloop, Eigenbau)", "Für alles, was oben nicht passt. "
             "Magnetloops sind extrem schmalbandig: den Drehkondensator langsam durchdrehen und neu messen.",
             ANT_NEED, ANT_STEPS, ANT_WIRE, 145.0, 0.0, _hints_other, "", "", 0.1),
]


# ---------------------------------------------------------------- LoRa

LORA = {"868": ("868 MHz (EU, z. B. Meshtastic/MeshCore)", 863e6, 870e6, 869.525e6, 780e6, 899e6),
        "433": ("433 MHz", 433.05e6, 434.79e6, 433.9e6, 370e6, 500e6)}


def _lora_plan(v):
    b = LORA[v["band"]]
    return b[4], b[5], 401


def _lora_eval(f, s11, s21, v):
    _n, lo, hi, mid, _a, _b = LORA[v["band"]]
    s = swr_of(s11)
    at = int(np.argmin(np.abs(f - mid)))
    if f[0] > lo + 1e3 or f[-1] < hi - 1e3:
        return Result(1, "Das Band wurde nicht (ganz) gemessen.",
                      [("Gemessen", f"{mhz(f[0])} bis {mhz(f[-1])}"), ("Band", f"{mhz(lo)} bis {mhz(hi)}")],
                      ["Bitte noch einmal messen. Bei Geräten mit eigener Kalibrierung vorher am Gerät für dieses Band "
                       "kalibrieren."], [("SWR", np.minimum(s, 10), "accent")], "SWR", (1, 10), 2.0, mid)
    inband = (f >= lo) & (f <= hi)
    worst = float(s[inband].max()) if inband.any() else float(s[at])
    best = int(np.argmin(s))
    level = 0 if worst <= 2 else 1 if worst <= 3 else 2
    head = {0: "Gut angepasst.", 1: "Brauchbar, aber nicht optimal.", 2: "Schlecht angepasst."}[level]
    lost = 100 * float(abs(s11[at])) ** 2
    facts = [(f"SWR bei {mhz(mid)}", swr_text(s[at])), ("Schlechtestes SWR im Band", swr_text(worst)),
             ("Bestes SWR", f"{swr_text(s[best])} bei {mhz(f[best])}"),
             ("Kommt zurück statt in die Antenne", f"{num(lost, 0)} %")]
    todo = []
    if level and f[best] < lo:
        todo.append("Die beste Stelle liegt unter dem Band: Die Antenne ist für eine tiefere Frequenz gebaut "
                    "(oder etwas zu lang). Passt das Modell wirklich zu diesem Band?")
    elif level and f[best] > hi:
        todo.append("Die beste Stelle liegt über dem Band: Die Antenne ist etwas zu kurz oder für ein höheres "
                    "Band (915 MHz ist für USA).")
    todo += ["Kleine Antennen nutzen Gehäuse und Platine des Funkgeräts als Gegengewicht. Direkt am VNA kann "
             "das Ergebnis deshalb deutlich anders sein als später am Gerät. Nimm es als Vergleich, nicht als "
             "letztes Wort.",
             "Ein gutes SWR heißt noch nicht große Reichweite. Höhe und freie Sicht bringen meist mehr als ein "
             "anderes Antennenmodell.",
             "Nie ohne Antenne senden lassen: Das Funkmodul kann Schaden nehmen."]
    return Result(level, head, facts, todo, [("SWR", np.minimum(s, 10), "accent")], "SWR", (1, 10), 2.0, mid)


GUIDES.append(Guide(
    "lora", "Antennen", "LoRa-Antenne (433 / 868 MHz)",
    "Kleine Antennen für LoRa, Meshtastic oder MeshCore. Viele billige passen schlecht oder sind für ein anderes "
    "Band. Hier siehst du das in einer Minute.",
    ("LiteVNA, direkt am Anschluss oder am Ende eines kurzen Kabels kalibriert", "passenden Adapter (oft "
     "SMA/RP-SMA; RP-SMA hat die Stifte vertauscht und braucht einen eigenen Adapter)"),
    ("LoRa-Gerät ausschalten und die Antenne abschrauben.", "Antenne an PORT 1 schrauben.",
     "Band wählen, Antenne frei halten (nicht am Strahler anfassen), „Messen“ drücken."),
    ("VNA PORT 1", "Adapter", "LoRa-Antenne"),
    (Param("band", "Band", "868", choices=(("868 MHz (Europa)", "868"), ("433 MHz", "433"))),),
    _lora_plan, _lora_eval, antenna=True))


# ---------------------------------------------------------------- Mantelwellensperre

HF_BANDS = (("160 m", 1.81e6, 2.0e6), ("80 m", 3.5e6, 3.8e6), ("40 m", 7.0e6, 7.2e6), ("30 m", 10.1e6, 10.15e6), ("20 m", 14.0e6, 14.35e6),
            ("17 m", 18.068e6, 18.168e6), ("15 m", 21.0e6, 21.45e6), ("12 m", 24.89e6, 24.99e6),
            ("11 m", 26.565e6, 27.405e6), ("10 m", 28.0e6, 29.7e6), ("6 m", 50e6, 52e6))


def _choke_eval(f, s11, s21, v):
    z = z_series(s21)
    r, a = np.maximum(z.real, 0), np.abs(z)
    facts, grades, offen = [], [], []
    for name, lo, hi in HF_BANDS:
        m = (f >= lo) & (f <= hi)
        if not m.any():
            facts.append((name, "nicht gemessen"))
            continue
        if float(np.median(np.abs(s21[m]))) < 1e-3:  # unter -60 dB: kein Durchgang, kein Messwert
            offen.append(name)
            facts.append((name, "kein Durchgang messbar"))
            continue
        rmin, amin = float(r[m].min()), float(a[m].min())
        g = 0 if rmin >= 1000 else 1 if rmin >= 500 or amin >= 1000 else 2
        grades.append((name, g))
        word = ("gut", "mäßig", "zu schwach")[g]
        facts.append((name, f"{word} (Wirkanteil {num(rmin, 0)} Ω, gesamt {num(amin, 0)} Ω)"))
    if offen and not grades:
        return Result(2, "Kein Durchgang gemessen. Aufbau prüfen.", facts,
                      ["Bei dieser Messung muss das Signal durch die Sperre von PORT 1 zu PORT 2 kommen. Kommt praktisch "
                       "nichts an, ist meist eine Leitung offen oder ein Stecker nicht richtig drauf."],
                      [], "Ω", None, 1000.0)
    good = [n for n, g in grades if g == 0]
    ok = [n for n, g in grades if g == 1]
    level = 0 if len(good) >= 5 else 1 if good or ok else 2
    head = ("Gut auf: " + ", ".join(good)) if good else \
        ("Nur mäßig wirksam auf: " + ", ".join(ok)) if ok else "Diese Sperre wirkt auf keinem Kurzwellenband."
    todo = ["Entscheidend ist der Wirkanteil: Ab etwa 1000 Ω reicht eine Sperre in vielen Fällen, 500 bis "
            "1000 Ω helfen etwas, darunter wirkt sie wenig. Das ist eine Faustregel. Bei hoher Leistung oder "
            "schwierigen Antennen verlangen erfahrene Bauer deutlich mehr (mehrere tausend Ω).",
            "Tiefe Bänder zu schwach: mehr Windungen. Hohe Bänder zu schwach: weniger Windungen oder anderes "
            "Ferritmaterial. Auf Kurzwelle ist Material 31 oder 43 üblich.",
            "Sehr hohe Werte (über etwa 5000 Ω) sind mit diesem Verfahren nur ungefähr."]
    return Result(level, head, facts, todo, [("Wirkanteil", np.minimum(r, 8000), "accent"),
                                             ("Gesamt |Z|", np.minimum(a, 8000), "warn")], "Ω", None, 1000.0)


GUIDES.append(Guide(
    "sperre", "Sperren und Übertrager", "Mantelwellensperre testen",
    "Strom, der außen auf dem Kabelmantel läuft, macht das Kabel zur Antenne: Störungen, kribbelndes Gehäuse, "
    "schwankendes SWR. Eine Sperre soll diesem Strom einen hohen Widerstand bieten. Gemessen wird nur der "
    "Schirm, so wie ihn der Störstrom sieht.",
    ("LiteVNA mit zwei Messkabeln, kalibriert mit PORT 2 (volle Kalibrierung mit Durchgang)",
     "zwei Adapter von den Steckern der Sperre auf je einen einzelnen Anschluss (oder kurze Drähte, so kurz "
     "wie möglich)"),
    ("Sperre aus der Anlage ausbauen.",
     "Am Eingang der Sperre nur den SCHIRM (Steckergehäuse) mit dem Mittelleiter von PORT 1 verbinden.",
     "Am Ausgang der Sperre nur den SCHIRM mit dem Mittelleiter von PORT 2 verbinden.",
     "Die Gehäuse (Masse) von PORT 1 und PORT 2 miteinander verbinden. Der Mittelleiter der Sperre bleibt frei.",
     "Sonderfall: Ist die Sperre aus zwei einzelnen Drähten gewickelt (Strombalun), auf jeder Seite BEIDE "
     "Drähte zusammenklemmen und an den jeweiligen Port legen.",
     "Sperre frei auf einen Holztisch legen, nichts anfassen, „Messen“ drücken."),
    ("PORT 1 (Mitte)", "Schirm Eingang", "Sperre", "Schirm Ausgang", "PORT 2 (Mitte)"),
    (), lambda v: (1e6, 60e6, 401), _choke_eval, two_port=True))


# ---------------------------------------------------------------- Drossel oder Spule in Reihe

def _drossel_eval(f, s11, s21, v):
    at = v["at"] * 1e6
    i = int(np.argmin(np.abs(f - at)))
    if float(np.median(np.abs(s21))) < 1e-3:   # unter -60 dB im ganzen Bereich: nur Rauschen, kein Messwert
        return Result(2, "Kein Signal am zweiten Anschluss gemessen.", [
            ("Gemessen bei", mhz(f[i])), ("Dämpfung", "mehr als 60 dB: das ist nur Rauschen")], [
            "Prüfe den Aufbau: Die Drossel muss zwischen den Mittelleitern von PORT 1 und PORT 2 liegen, beide Kabel fest "
            "angeschraubt. Ist das Messkabel an PORT 2 abgezogen oder die Drossel nicht angeschlossen, siehst du hier nur Rauschen "
            "und keine Sperrwirkung."], [], "dB", None, None, float(f[i]))
    z = z_series(s21)
    mag = np.maximum(np.abs(s21), 1e-6)
    db = -20 * np.log10(mag)
    r, x, a = float(z.real[i]), float(z.imag[i]), float(abs(z[i]))
    w = 2 * np.pi * f[i]
    facts = [("Gemessen bei", mhz(f[i])), ("Sperrwirkung (Dämpfung)", f"{num(float(db[i]), 1)} dB"),
             ("Reihenimpedanz |Z|", f"{num(a, 0)} Ω"), ("Wirkanteil", f"{num(r, 0)} Ω"), ("Blindanteil", f"{num(x, 0)} Ω")]
    if x > 0:
        facts.append(("Ungefähre Induktivität", _si(x / w, "H")))
    kipp = np.where((z.imag[:-1] > 0) & (z.imag[1:] <= 0))[0]
    if len(kipp):
        facts.append(("Eigenresonanz bei etwa", mhz(float(f[kipp[0]]))))
    best = int(np.argmax(db))
    facts.append(("Stärkste Sperrwirkung", f"{num(float(db[best]), 1)} dB bei {mhz(float(f[best]))}"))
    d = float(db[i])
    level = 0 if d >= 20 else 1 if d >= 6 else 2
    head = (f"Sperrt bei {mhz(f[i])} mit {num(d, 1)} dB" if d >= 6 else
            f"Sperrt bei {mhz(f[i])} kaum ({num(d, 1)} dB)")
    todo = ["Als Faustregel: ab etwa 20 dB sperrt eine Drossel deutlich. Wichtig ist, bei welcher Frequenz du sie brauchst.",
            "Über der Eigenresonanz wirkt eine Drossel nicht mehr wie eine Spule, sondern wie ein Kondensator. Dann sinkt "
            "die Sperrwirkung wieder.",
            "Sehr hohe Sperrwerte (über etwa 50 dB) sind mit diesem Verfahren nur ungefähr. Wellige Kurven von einigen "
            "Zehntel dB sind bei Messungen mit dem LiteVNA normal: Ein 6-dB-Dämpfungsglied am Messkabel hilft."]
    return Result(level, head, facts, todo, [("Sperrwirkung", np.clip(db, 0, 80), "accent")], "dB", None, None, float(f[i]))


GUIDES.append(Guide(
    "drossel", "Bauteile", "Drossel oder Spule in Reihe prüfen",
    "Zeigt, wie stark eine Drossel (Entstördrossel, Ferrit, Spule) ein Signal sperrt, wenn sie in der Leitung liegt, "
    "bei deiner Wunschfrequenz und darüber und darunter. Dazu Impedanz und ungefähre Induktivität.",
    ("LiteVNA mit zwei Messkabeln, kalibriert mit PORT 2 (volle Kalibrierung mit Durchgang)",
     "kurze Anschlussdrähte oder Adapter"),
    ("Drossel ausbauen und zwischen den Mittelleiter von PORT 1 und den Mittelleiter von PORT 2 legen (in Reihe).",
     "Die Massen (Gehäuse) von PORT 1 und PORT 2 miteinander verbinden.",
     "Frequenz wählen, bei der die Drossel sperren soll, dann „Messen“."),
    ("PORT 1 (Mitte)", "Drossel", "PORT 2 (Mitte)"),
    (Param("at", "Messfrequenz", 7.1, 0.1, 899, " MHz", 3),),
    lambda v: (max(500e3, v["at"] * 0.05e6), min(899e6, v["at"] * 3e6), 401), _drossel_eval, two_port=True,
    safety=("Nur ausgebaute Teile messen, nie an einer Anlage unter Spannung.",)))


# ---------------------------------------------------------------- Speiseleitung herausrechnen

def _feed_eval(f, s11, s21, v):
    cable, length, use = v["cable"], v["length"], v["use"] * 1e6
    if cable == "-" or length <= 0:
        return Result(1, "Bitte Kabeltyp und Länge eintragen.", [], [
            "Ohne Kabeldaten kann ich das Kabel nicht herausrechnen. Die Länge bitte so genau wie möglich messen "
            "(Maßband), den Typ steht meist auf dem Mantel."], [], "SWR", (1, 10), 2.0, use)
    c = cables.CABLES[cable]
    a_db = np.array([cables.loss(c.loss, float(x) / 1e6, length) for x in f])    # Dämpfung einfach, dB
    beta_l = 2 * np.pi * f * length / (C0 * c.vf)
    gamma = s11 * np.exp(2 * a_db / 8.686) * np.exp(2j * beta_l)             # zurück zur Antenne
    ant = swr_of(np.clip(np.abs(gamma), 0, 0.999) * np.exp(1j * np.angle(gamma)))
    radio = swr_of(s11)
    i = int(np.argmin(np.abs(f - use)))
    best = int(np.argmin(ant))
    level = 0 if ant[i] <= 2 else 1 if ant[i] <= 3 else 2
    head = {0: "An der Antenne gut angepasst.", 1: "An der Antenne grenzwertig.",
            2: "An der Antenne zu hohes SWR."}[level]
    facts = [(f"SWR am Gerät bei {mhz(f[i])}", swr_text(radio[i])),
             (f"SWR an der Antenne (herausgerechnet)", swr_text(ant[i])),
             ("Kabelverlust (einfach)", f"{num(float(a_db[i]), 2)} dB"),
             ("Bestes SWR an der Antenne", f"{swr_text(ant[best])} bei {mhz(f[best])}")]
    todo = ["Das Ergebnis ist eine Rechnung mit den Datenblattwerten des Kabels. Kabel gleichen Namens streuen, und die "
            "Länge geht stark ein: Ist sie falsch, stimmt die Resonanz an der Antenne nicht.",
            "Am genauesten wird es, wenn du an der Antenne selbst kalibrierst. Das hier ist der Weg, wenn das nicht geht, "
            "zum Beispiel bei einer Antenne auf dem Dach."]
    if ant[i] + 0.3 < radio[i] * 0.9 or radio[i] < ant[i] * 0.8:
        todo.append("Der Unterschied zwischen Gerät und Antenne zeigt, wie viel das Kabel „schönt“: Ein verlustreiches Kabel "
                    "lässt die Antenne besser aussehen, als sie ist.")
    return Result(level, head, facts, todo, [("SWR am Gerät", np.minimum(radio, 10), "dim"),
                                             ("SWR an der Antenne", np.minimum(ant, 10), "accent")], "SWR", (1, 10), 2.0, float(f[i]))


GUIDES.append(Guide(
    "speiseleitung", "Kabel", "Speiseleitung herausrechnen",
    "Du willst wissen, wie die Antenne selbst abgestimmt ist, kommst aber nur am Funkgerät an das Kabel. Das Programm "
    "rechnet die Wirkung des Kabels aus der Messung heraus.",
    ("LiteVNA, am Kabelanfang (Funkgerätseite) kalibriert", "die Antenne mit ihrem Speisekabel, wie sie sonst läuft"),
    ("Funkgerät abklemmen. Kabel an PORT 1 schrauben, Antenne bleibt am anderen Ende dran.",
     "Kabeltyp und genaue Länge des Kabels eintragen, dazu die Frequenz, auf der du funkst.", "„Messen“."),
    ("VNA PORT 1", "Speisekabel", "Antenne"),
    (Param("use", "Deine Funkfrequenz", 7.1, 0.1, 899, " MHz", 3),
     Param("cable", "Kabeltyp", "-", choices=(("bitte wählen", "-"),) + tuple((k, k) for k in cables.with_loss())),
     Param("length", "Kabellänge", 0.0, 0, 500, " m", 1)),
    lambda v: (max(0.5e6, v["use"] * 0.7e6), min(899e6, v["use"] * 1.3e6), 401), _feed_eval, antenna=False))


# ---------------------------------------------------------------- Dämpfungsglied

TOL_DAEMPF = 1.0     # dB Abweichung vom Aufdruck, die als „in Ordnung“ gilt
GRENZE_DAEMPF = 2.0  # dB: darüber soll man das Glied bei dieser Frequenz nicht nutzen

def _fr(hz):
    """Frequenz für Anfänger: kurz und in der passenden Einheit."""
    if hz < 1e6:
        return f"{num(hz / 1e3, 0)} kHz"
    if hz < 1e9:
        return f"{num(hz / 1e6, 0 if hz >= 1e8 else 1)} MHz"
    return f"{num(hz / 1e9, 2)} GHz"


def _atten_eval(f, s11, s21, v):
    db = -20 * np.log10(np.maximum(np.abs(s21), 1e-6))
    soll = v["soll"]
    swr = swr_of(s11)
    typisch = float(np.median(db))
    dev = typisch - soll
    abw = db - soll
    schlecht_pt = np.abs(abw) > GRENZE_DAEMPF   # mehr als 2 dB daneben: dort nicht nutzen
    # zusammenhängende Stücke (mindestens zwei Punkte nebeneinander; einzelne Ausreißer zählen nicht)
    stuecke, start = [], None
    for i, bad in enumerate(list(schlecht_pt) + [False]):
        if bad and start is None:
            start = i
        elif not bad and start is not None:
            if i - start >= 2:
                stuecke.append((start, i - 1))
            start = None
    anteil = float(np.mean(schlecht_pt))
    k = int(np.argmax(np.abs(abw)))
    facts = [("Aufgedruckt", f"{num(soll, 0)} dB"), ("Gemessen (typisch)", f"{num(typisch, 1)} dB")]
    todo = []
    if abs(dev) > 3 or anteil > 0.5:
        level = 2
        head = "Weicht deutlich vom Aufdruck ab."
        nah = min((3, 6, 10, 20, 30, 40, 50, 60), key=lambda x: abs(x - typisch))
        if abs(nah - typisch) <= 1.5 and nah != soll:
            todo.append(f"Gemessen wurden typisch {num(typisch, 1)} dB. Das passt zu einem {nah}-dB-Glied. "
                        f"Hast du oben aus Versehen {num(soll, 0)} dB eingestellt? Dann oben {nah} dB wählen und noch einmal messen.")
        else:
            todo.append(f"Stimmt der aufgedruckte Wert im Feld ({num(soll, 0)} dB)? Gemessen wurden typisch {num(typisch, 1)} dB. "
                        "Ist die Eingabe richtig, dämpft das Glied nicht wie aufgedruckt.")
    elif not stuecke:
        level = 0
        if float(np.max(np.abs(abw))) <= TOL_DAEMPF:
            head = f"Dämpfungsglied in Ordnung (gemessen bis {_fr(float(f[-1]))})."
        else:
            head = (f"Gut: Es dämpft im ganzen Bereich wie aufgedruckt (höchstens {num(float(np.max(np.abs(abw))), 1)} dB "
                    "daneben).")
            todo.append("Bei hohen Frequenzen dämpft fast jedes Glied etwas anders. Das ist normal.")
    else:
        level = 1
        nein = " sowie zwischen ".join(f"{_fr(float(f[a]))} und {_fr(float(f[bb]))}" for a, bb in stuecke)
        head = f"Gut, nur zwischen {nein} nicht nutzen."
        # brauchbare Bereiche: alles ausser den schlechten Stücken
        gut, pos = [], 0
        for a, bb in stuecke:
            if a > pos:
                gut.append((pos, a - 1))
            pos = bb + 1
        if pos < len(f):
            gut.append((pos, len(f) - 1))
        facts.append(("Gut nutzbar", ", ".join(f"{_fr(float(f[a]))} bis {_fr(float(f[bb]))}" for a, bb in gut)))
        for a, bb in stuecke:
            j = a + int(np.argmax(np.abs(abw[a:bb + 1])))
            facts.append(("Nicht nutzen", f"{_fr(float(f[a]))} bis {_fr(float(f[bb]))} (dort bis {num(float(db[j]), 0)} dB "
                                          f"statt {num(soll, 0)} dB)"))
        todo.append("Zwischen diesen Frequenzen dämpft das Glied viel stärker als aufgedruckt. Dort nicht verwenden, "
                    "sonst fehlt Leistung oder die Messung stimmt nicht.")
        todo.append("Willst du wissen, ob wirklich das Glied schuld ist? Dreh es um (Eingang und Ausgang tauschen) und miss noch "
                    "einmal. Bleibt die Stelle bei derselben Frequenz, ist es das Glied.")
    if swr.max() > 1.5:
        ks = int(np.argmax(swr))
        todo.append(f"Bei {_fr(float(f[ks]))} reflektiert das Glied stärker (SWR {swr_text(float(swr[ks]))}). Für die Dämpfung "
                    "ist das meist unwichtig. Prüfe trotzdem, ob die Stecker fest sitzen und sauber sind.")
    gemessen_bis = float(f[-1])
    if level < 2:
        facts.insert(2, ("Gemessen von … bis", f"{_fr(float(f[0]))} bis {_fr(gemessen_bis)}"))
        if gemessen_bis < 2.9e9:
            todo.append(f"Das Urteil gilt nur für den gemessenen Bereich bis {_fr(gemessen_bis)}. Darüber weiß man nichts. "
                        "Willst du das Glied höher einsetzen, miss bis zu deiner höchsten Frequenz.")
    ylim = (min(soll - 3, float(db.min()) - 1), max(soll + 3, float(db.max()) + 1))   # ruhige Skala: kleines Rauschen bleibt klein
    return Result(level, head, facts, todo, [("Dämpfung", np.clip(db, 0, 80), "accent")], "dB", ylim, soll, None)


GUIDES.append(Guide(
    "daempfungsglied", "Filter und Dämpfung", "Dämpfungsglied prüfen",
    "Stimmt der Aufdruck? Du bekommst die gemessene Dämpfung, die Abweichung und ob sie über der Frequenz gleich bleibt.",
    ("LiteVNA mit zwei Messkabeln, kalibriert mit PORT 2 (volle Kalibrierung mit Durchgang)", "das Dämpfungsglied"),
    ("Dämpfungsglied zwischen PORT 1 und PORT 2 schrauben (Eingang und Ausgang sind meist gleich).",
     "Aufgedruckte Dämpfung und obere Frequenz eintragen.", "„Messen“."),
    ("PORT 1", "Dämpfungsglied", "PORT 2"),
    (Param("soll", "Aufgedruckte Dämpfung", 6.0, 0.5, 60, " dB", 1, presets=(3, 6, 10, 20, 30, 40, 50, 60)),
     Param("fmax", "Bis Frequenz", 450.0, 1, 6000, " MHz", 0,
           presets=(30, 150, 450, 1000, 1500, 2000, 3000, 4000, 6000)),
     Param("watt", "Belastbarkeit (nur fürs Protokoll)", 0, 0, 5000, " W", 0,
           presets=(("keine Angabe", 0), 1, 2, 5, 10, 20, 50, 100, 200, 500),
           tip="Steht meist auf dem Glied. Der VNA sendet nur sehr wenig, die Belastbarkeit wird nicht gemessen.")),
    lambda v: (1e6, min(6.3e9, v["fmax"] * 1e6), 401), _atten_eval, two_port=True))


# ---------------------------------------------------------------- Antennenweiche

def _weiche_eval(f, s11, s21, v):
    db = -20 * np.log10(np.maximum(np.abs(s21), 1e-6))
    p = (f >= v["p_lo"] * 1e6) & (f <= v["p_hi"] * 1e6)
    q = (f >= v["s_lo"] * 1e6) & (f <= v["s_hi"] * 1e6)
    if not p.any() or not q.any():
        return Result(1, "Der Messbereich deckt Durchlass- oder Sperrbereich nicht ab.", [], ["Bereiche prüfen."], [], "dB")
    durch, sperr = float(db[p].max()), float(db[q].min())
    swr = float(swr_of(s11[p]).max())
    level = 0 if durch <= 1.0 and sperr >= 20 else 1 if durch <= 2.5 and sperr >= 12 else 2
    head = {0: "Trennt gut.", 1: "Trennt mäßig.", 2: "Trennt schlecht oder dämpft zu viel."}[level]
    facts = [("Durchlass: Verlust (schlechtester Wert)", f"{num(durch, 2)} dB"),
             ("Sperrung (schlechtester Wert)", f"{num(sperr, 1)} dB"),
             ("Größtes SWR im Durchlassbereich", swr_text(swr))]
    todo = ["Gemessen wird immer nur ein Weg: Gemeinsamer Anschluss an PORT 1, der Ausgang dieses Weges an PORT 2. Der dritte "
            "Anschluss bekommt einen 50-Ω-Abschluss. Für den anderen Weg zeigt die zweite Messung, mit getauschten Bereichen.",
            "Faustregel: Verlust im Durchlass unter 1 dB, Sperrung über 20 dB."]
    return Result(level, head, facts, todo, [("Dämpfung", np.clip(db, 0, 80), "accent")], "dB", None, None, None)


GUIDES.append(Guide(
    "weiche", "Filter und Dämpfung", "Antennenweiche (Diplexer) prüfen",
    "Eine Weiche trennt zwei Frequenzbereiche auf einer Antennenleitung, zum Beispiel Kurzwelle und UKW. Hier siehst du, "
    "wie viel in den gewünschten Weg kommt und wie gut der andere gesperrt wird.",
    ("LiteVNA mit zwei Messkabeln, kalibriert mit PORT 2 (volle Kalibrierung mit Durchgang)", "ein 50-Ω-Abschluss "
     "für den dritten Anschluss"),
    ("Gemeinsamen Anschluss der Weiche an PORT 1, den ersten Ausgang an PORT 2.",
     "Den dritten Anschluss mit dem 50-Ω-Abschluss schließen.", "Durchlassbereich dieses Weges und Sperrbereich eintragen.",
     "„Messen“. Dann am zweiten Weg wiederholen, Bereiche tauschen."),
    ("PORT 1", "gemeinsamer Anschluss", "Weiche", "Ausgang", "PORT 2"),
    (Param("p_lo", "Durchlass von", 3.5, 0.1, 5000, " MHz", 3), Param("p_hi", "Durchlass bis", 30.0, 0.1, 5000, " MHz", 3),
     Param("s_lo", "Sperrung von", 144.0, 0.1, 5000, " MHz", 3), Param("s_hi", "Sperrung bis", 146.0, 0.1, 5000, " MHz", 3)),
    lambda v: (max(0.5e6, min(v["p_lo"], v["s_lo"]) * 0.7e6), min(6.3e9, max(v["p_hi"], v["s_hi"]) * 1.3e6), 601),
    _weiche_eval, two_port=True))


# ---------------------------------------------------------------- Quarz

def _quarz_eval(f, s11, s21, v):
    mag = np.abs(s21)
    k = int(np.argmax(mag))
    fs, peak = float(f[k]), float(mag[k])
    if peak < 0.02 or k in (0, len(f) - 1):
        return Result(2, "Keine Resonanz gefunden.", [("Gesuchte Frequenz", mhz(v["fn"] * 1e6))],
                      ["Stimmt die Nennfrequenz? Quarz fest einsetzen (kurze Anschlüsse), Gehäuse an Masse."], [], "dB")
    # Ein Quarz in Reihe sperrt neben der Resonanz stark. Ist die Kurve flach, ist es kein Quarz (zum Beispiel ein Filter
    # oder eine Direktverbindung), und die "Spitze" waere nur Rauschen.
    abstand = 20 * float(np.log10(peak / max(float(np.median(mag)), 1e-9)))
    if abstand < 6.0:
        return Result(2, "Kein Quarz erkannt: Die Kurve ist flach.",
                      [("Gesuchte Frequenz", mhz(v["fn"] * 1e6)), ("Höchster Wert über dem Mittel", f"{num(abstand, 1)} dB")],
                      ["Ein Quarz lässt fast nur auf seiner Resonanzfrequenz etwas durch, daneben sperrt er stark. Hier kommt "
                       "überall ungefähr gleich viel an, das ist kein Quarz. Hängt vielleicht ein Filter oder eine "
                       "Direktverbindung zwischen den Ports?",
                       "Quarz in Reihe zwischen die Mittelleiter, Gehäuse an Masse, kurze Anschlüsse. Passt die Nennfrequenz?"],
                      [("|S21| in dB", 20 * np.log10(np.maximum(mag, 1e-6)), "accent")], "dB")
    rs = max(100 * (1 / peak - 1), 0.0)
    half = peak / np.sqrt(2)
    lo = k
    while lo > 0 and mag[lo] > half:
        lo -= 1
    hi = k
    while hi < len(f) - 1 and mag[hi] > half:
        hi += 1
    bw = float(f[hi] - f[lo])
    ql = fs / bw if bw > 0 else 0.0
    q = ql * (rs + 100) / rs if rs > 0.5 else 0.0
    w = 2 * np.pi * fs
    lm = q * rs / w if q else 0.0
    cm = 1 / (w * w * lm) if lm else 0.0
    above = np.where(f > fs)[0]
    fp, c0 = None, None
    if len(above):
        j = above[0] + int(np.argmin(mag[above]))
        if 0 < j < len(f) - 1 and mag[j] < peak * 0.5:
            fp = float(f[j])
            if fp > fs and cm:
                c0 = cm * fs / (2 * (fp - fs))
    facts = [("Serienresonanz", f"{num(fs / 1e6, 6)} MHz"),
             ("Abweichung von der Nennfrequenz", f"{num((fs - v['fn'] * 1e6), 0)} Hz")]
    if fp:
        facts.append(("Parallelresonanz (ungefähr)", f"{num(fp / 1e6, 6)} MHz"))
    facts.append(("Verlustwiderstand Rs", f"{num(rs, 1)} Ω"))
    if q:
        facts.append(("Güte Q (ungefähr)", f"{num(q, 0)}"))
        facts.append(("Bewegte Kapazität Cm", f"{num(cm * 1e15, 1)} fF"))
        facts.append(("Bewegte Induktivität Lm", f"{num(lm * 1e3, 2)} mH"))
    if c0:
        facts.append(("Parallelkapazität C0", f"{num(c0 * 1e12, 1)} pF"))
    off = abs(fs - v["fn"] * 1e6) / (v["fn"] * 1e6)
    level = 0 if rs < 60 and off < 0.001 else 1
    head = f"Serienresonanz bei {num(fs / 1e6, 6)} MHz, Rs {num(rs, 0)} Ω."
    todo = ["Die Werte sind eine Näherung aus der Messung zwischen zwei 50-Ω-Anschlüssen. Für Filter-Bastler reicht das, "
            "für Referenzmessungen braucht es ein anderes Verfahren.",
            "Quarze einer Charge sollten ähnliche Rs und Cm haben. Ein deutlich höherer Rs spricht für ein schlechtes oder "
            "schlecht eingebautes Teil."]
    return Result(level, head, facts, todo, [("|S21| in dB", 20 * np.log10(np.maximum(mag, 1e-6)), "accent")], "dB",
                  None, None, fs)


GUIDES.append(Guide(
    "quarz", "Bauteile", "Quarz prüfen",
    "Wo schwingt der Quarz wirklich, und wie gut ist er? Das Programm sucht die Resonanz und rechnet Verlust und Güte aus.",
    ("LiteVNA mit zwei Messkabeln, kalibriert mit PORT 2 (volle Kalibrierung mit Durchgang)", "kurzer Messadapter mit "
     "Fassung oder sehr kurzen Drähten"),
    ("Quarz zwischen den Mittelleiter von PORT 1 und den Mittelleiter von PORT 2 legen (in Reihe).",
     "Das Gehäuse des Quarzes an Masse, die Massen beider Ports verbinden.", "Nennfrequenz des Quarzes eintragen, „Messen“."),
    ("PORT 1 (Mitte)", "Quarz", "PORT 2 (Mitte)"),
    (Param("fn", "Nennfrequenz des Quarzes", 10.0, 0.1, 60, " MHz", 6,
           presets=(3.579545, 4.0, 6.0, 8.0, 10.0, 12.0, 14.31818, 16.0, 20.0, 24.0, 27.0, 32.0)),),
    lambda v: (v["fn"] * 0.997e6, v["fn"] * 1.003e6, 801), _quarz_eval, two_port=True))


# ---------------------------------------------------------------- Balun / Unun

RATIOS = (("1:1 (Abschluss 50 Ω)", 1), ("4:1 (Abschluss 200 Ω)", 4), ("9:1 (Abschluss 450 Ω)", 9),
          ("49:1 (Abschluss 2450 Ω, z. B. 2,2 kΩ + 270 Ω)", 49), ("64:1 (Abschluss 3200 Ω)", 64))


def _balun_eval(f, s11, s21, v):
    s = swr_of(s11)
    n = v["ratio"]
    facts, grades = [], []
    for name, lo, hi in HF_BANDS:
        m = (f >= lo) & (f <= hi)
        if m.any():
            worst = float(s[m].max())
            g = 0 if worst <= 1.5 else 1 if worst <= 2.2 else 2
            grades.append(g)
            facts.append((name, f"SWR {swr_text(worst)} – {('gut', 'brauchbar', 'schlecht')[g]}"))
    level = 0 if max(grades) == 0 else 1 if min(grades) < 2 else 2
    head = {0: "Der Übertrager übersetzt auf allen Bändern sauber.",
            1: "Auf einigen Bändern gut, auf anderen nicht.",
            2: "Auf keinem Band brauchbar."}[level]
    if min(grades) == 1 and max(grades) == 1:
        head = "Überall brauchbar, aber nirgends ganz sauber."
    todo = [f"Geprüft wurde mit {50 * n} Ω am Ausgang. Verwende induktionsarme Widerstände (keine "
            "Drahtwiderstände) mit kurzen Beinchen.",
            "Ein gutes SWR heißt noch nicht wenig Verlust. Prüfe auch den Assistenten „Verlust im Übertrager“.",
            "Das SWR sagt auch nichts darüber, ob der Übertrager Mantelwellen sperrt. Dafür gibt es den "
            "Assistenten „Mantelwellensperre testen“.",
            "NIEMALS mit dem Funkgerät in den Testwiderstand senden: Er verbrennt."]
    if level and n >= 49:
        todo.append("Steigt das SWR zu den hohen Bändern: Windungen dichter und kurz führen. Üblich ist ein "
                    "Kondensator um 100 pF (hochspannungsfest) parallel zum 50-Ω-Eingang.")
    if level and n == 1:
        todo.append("Ein 1:1 sollte fast 1,0 zeigen. Wicklung und Lötstellen prüfen.")
    return Result(level, head, facts, todo, [("SWR", np.minimum(s, 10), "accent")], "SWR", (1, 10), 1.5)


GUIDES.append(Guide(
    "balun", "Sperren und Übertrager", "Balun oder Unun prüfen",
    "Ein Übertrager wandelt den Widerstand, z. B. 49:1 macht aus 2450 Ω wieder 50 Ω. Ersetze die Antenne durch "
    "einen Widerstand mit dem passenden Wert. Dann muss der VNA fast 50 Ω sehen.",
    ("LiteVNA, an PORT 1 kalibriert", "einen Widerstand mit dem passenden Wert für den Ausgang",
     "kurze Drähte oder Klemmen"),
    ("Antenne abbauen.", "Den Widerstand direkt an die beiden Antennen-Anschlüsse des Übertragers klemmen "
     "(bei Unun: Antennenanschluss und Masse).", "Den 50-Ω-Eingang an PORT 1.", "Übersetzung wählen, „Messen“."),
    ("VNA PORT 1", "50-Ω-Seite", "Übertrager", "Widerstand"),
    (Param("ratio", "Übersetzung (Widerstand)", 49, choices=RATIOS),),
    lambda v: (1e6, 55e6, 401), _balun_eval))


def _loss_eval(f, s11, s21, v):
    with np.errstate(divide="ignore"):
        loss = -20 * np.log10(np.maximum(np.abs(s21), 1e-6)) / 2
    facts, worst = [], 0.0
    for name, lo, hi in HF_BANDS:
        m = (f >= lo) & (f <= hi)
        if m.any():
            x = float(loss[m].max())
            worst = max(worst, x)
            facts.append((name, f"{num(x, 2)} dB – {num(100 * (1 - 10 ** (-x / 10)), 0)} % Verlust je Stück"))
    level = 0 if worst <= 0.5 else 1 if worst <= 1.0 else 2
    head = {0: "Wenig Verlust.", 1: "Spürbarer Verlust, bei kleiner Leistung vertretbar.",
            2: "Hoher Verlust auf mindestens einem Band."}[level]
    todo = ["Die Werte gelten je Übertrager; beide müssen gleich gebaut sein.",
            "Verlorene Leistung wird im Kern zu Wärme. Bei 100 W sind 20 % Verlust 20 W Heizung.",
            "Hoher Verlust auf tiefen Bändern: mehr Windungen oder größerer Kern. Die Messung schließt "
            "Fehlanpassung mit ein, zeigt also eher etwas zu viel."]
    return Result(level, head, facts, todo, [("Verlust je Stück", np.minimum(loss, 10), "accent")], "dB",
                  (0, max(2.0, min(10.0, float(np.percentile(loss, 98)) * 1.2))), 0.5)


GUIDES.append(Guide(
    "verlust", "Sperren und Übertrager", "Verlust im Übertrager",
    "Wie viel Leistung bleibt im Kern hängen? Dafür schaltet man zwei gleiche Übertrager Rücken an Rücken: "
    "der erste transformiert hoch, der zweite wieder herunter. Der halbe Verlust gehört zu jedem.",
    ("LiteVNA, mit PORT 2 kalibriert (volle Kalibrierung mit Durchgang)", "ZWEI gleiche Übertrager",
     "zwei sehr kurze Drähte"),
    ("Die Antennenseiten beider Übertrager direkt verbinden: Ausgang an Ausgang, Masse an Masse.",
     "Eingang des ersten an PORT 1, Eingang des zweiten an PORT 2.", "„Messen“."),
    ("PORT 1", "Übertrager A", "Übertrager B", "PORT 2"),
    (), lambda v: (1e6, 55e6, 401), _loss_eval, two_port=True))


# ---------------------------------------------------------------- Kabel

def datasheet_loss(cable, f_mhz, length):
    return cables.loss(cables.CABLES[cable].loss, f_mhz, length)


def cable_fit(f, s11):
    """Daempfung aus offenem Ende, Welligkeit ueber das Modell a*sqrt(f) + b*f geglaettet."""
    raw = -20 * np.log10(np.maximum(np.abs(s11), 1e-6)) / 2
    m = np.stack([np.sqrt(f / 1e6), f / 1e6], axis=1)
    coef = np.linalg.lstsq(m, raw, rcond=None)[0]
    return raw, m @ coef


def _cable_eval(f, s11, s21, v):
    raw, smooth = cable_fit(f, s11)
    at = v["use"] * 1e6
    a = float(np.interp(at, f, smooth))
    a = max(a, 0.0)
    arrive = 100 * 10 ** (-a / 10)
    facts = [(f"Dämpfung bei {mhz(at)}", f"{num(a, 2)} dB"),
             ("Von 100 W kommen oben an", f"{num(arrive, 0)} W")]
    todo, level = [], 0 if a <= 1.0 else 1 if a <= 3.0 else 2
    head = {0: "Wenig Verlust.", 1: "Spürbarer Verlust.", 2: "Viel Verlust: Ein großer Teil bleibt im Kabel."}[level]
    cable, length = v["cable"], v["length"]
    if cable != "-" and length > 0:
        soll = datasheet_loss(cable, v["use"], length)
        facts.append((f"Neues {cable}, {num(length, 1)} m, laut Datenblatt", f"etwa {num(soll, 2)} dB"))
        if a > 1.3 * soll + 0.3:
            level, head = 2, "Deutlich mehr Verlust als bei einem guten Kabel."
            todo.append("Mögliche Ursachen: Wasser im Kabel, korrodierte oder schlecht montierte Stecker, "
                        "Knick. Stecker prüfen und mit „Kabel prüfen“ nach einer Störstelle suchen.")
        else:
            level = 0
            head = "Das Kabel ist in Ordnung: Verlust wie laut Datenblatt zu erwarten."
    else:
        todo.append("Wähle Kabeltyp und Länge, dann vergleiche ich mit dem Datenblatt.")
    if a > 1.0:
        todo.append("Weniger Verlust bringen ein kürzeres oder dickeres Kabel. Je höher die Frequenz, desto "
                    "wichtiger.")
    todo.append("Ein verlustreiches Kabel macht das SWR am Funkgerät schöner, als es an der Antenne ist.")
    return Result(level, head, facts, todo, [("gemessen", raw, "dim"), ("geglättet", smooth, "accent")], "dB",
                  (0, max(1.0, float(np.percentile(raw, 98)) * 1.15)), None, at)


GUIDES.append(Guide(
    "daempfung", "Kabel", "Kabeldämpfung messen",
    "Jedes Kabel schluckt Leistung. Lässt du das ferne Ende offen, läuft das Signal hin, wird zurückgeworfen und "
    "kommt wieder. Was fehlt, ist zweimal die Dämpfung.",
    ("LiteVNA, direkt am Kabelanfang kalibriert", "das ausgebaute oder an der Antenne abgeschraubte Kabel"),
    ("Funkgerät abklemmen. Lag das Kabel draußen: erst Schirm, dann Mittelleiter kurz gegen Erdung entladen.",
     "Am fernen Ende NICHTS anschließen (keine Antenne, keine Schutzkappe mit Metall).",
     "Das nahe Ende an PORT 1.", "Frequenz wählen, auf der du funkst; Kabeltyp und Länge, wenn bekannt.",
     "„Messen“."),
    ("VNA PORT 1", "Kabel", "Ende offen"),
    (Param("use", "Deine Funkfrequenz", 145.0, 1, 899, " MHz", 3),
     Param("cable", "Kabeltyp", "-", choices=(("unbekannt", "-"),) + tuple((k, k) for k in cables.with_loss())),
     Param("length", "Länge", 0.0, 0, 500, " m", 1)),
    lambda v: (1e6, min(899e6, max(60e6, v["use"] * 1.5e6)), 601), _cable_eval))


def _stub_eval(f, s11, s21, v):
    a = np.abs(z_of(s11))
    target = v["target"] * 1e6
    # erste ausgepraegte Stelle mit sehr kleinem Widerstand
    idx = None
    for i in range(1, len(f) - 1):
        if a[i] < 15 and a[i] <= a[i - 1] and a[i] <= a[i + 1]:
            idx = i
            break
    curves = [("|Z| am Anfang", np.minimum(a, 500), "accent")]
    if idx is None:
        return Result(2, "Keine Resonanz gefunden.", [], [
            "Prüfe: Bei λ/4 muss das ferne Ende OFFEN sein, bei λ/2 KURZGESCHLOSSEN. Die Zielfrequenz und das "
            "Kabel müssen ungefähr zusammenpassen."], curves, "Ω", (0, 500))
    fr, length = float(f[idx]), v["length"]
    facts = [("Das Stück passt jetzt auf", mhz(fr)), ("Ziel", mhz(target))]
    off = (fr - target) / target
    if abs(off) < 0.003:
        return Result(0, "Passt. Nichts mehr abschneiden.", facts, [], curves, "Ω", (0, 500), None, fr)
    todo = []
    if off > 0:
        level, head = 2, "Das Stück ist schon zu kurz."
        todo.append("Ein abgeschnittenes Kabel lässt sich nicht verlängern. Mit einem neuen, längeren Stück "
                    "beginnen.")
    else:
        level, head = 1, "Noch zu lang: weiter kürzen."
        if length > 0:
            cut = length * (1 - fr / target) * 100
            todo.append(f"Rechnerisch {num(cut, 1)} cm abschneiden. Nimm zuerst nur etwa zwei Drittel davon "
                        "weg und miss erneut.")
        else:
            todo.append("Trage die jetzige Länge ein, dann rechne ich die Zentimeter aus.")
    return Result(level, head, facts, todo, curves, "Ω", (0, 500), None, fr)


GUIDES.append(Guide(
    "stub", "Kabel", "λ/4- oder λ/2-Stück zuschneiden",
    "Für Anpassleitungen, Phasenleitungen oder Sperrtöpfe braucht man Kabelstücke mit genau passender "
    "elektrischer Länge. λ/4 misst man mit OFFENEM Ende, λ/2 mit KURZGESCHLOSSENEM Ende. In beiden Fällen "
    "zeigt der VNA bei der richtigen Frequenz fast 0 Ω. Startlänge mit Reserve: λ/4 in Metern ist etwa "
    "75 mal Verkürzungsfaktor geteilt durch MHz (λ/2 das Doppelte). Den Verkürzungsfaktor nennt das Datenblatt "
    "(oft 0,66 oder 0,85); dann rund 10 % länger zuschneiden.",
    ("LiteVNA, direkt am Kabelanfang kalibriert", "das Kabelstück, anfangs lieber etwas zu lang",
     "Seitenschneider"),
    ("Kabel an PORT 1.", "Fernes Ende: offen lassen (λ/4) oder Mitte und Schirm sauber verbinden (λ/2).",
     "Zielfrequenz und jetzige Länge eintragen, „Messen“.",
     "Ein Stück abschneiden, das Ende wieder sauber offen bzw. kurzschließen, neu messen."),
    ("VNA PORT 1", "Kabelstück", "offen / kurz"),
    (Param("target", "Zielfrequenz", 145.0, 1, 899, " MHz", 3),
     Param("length", "Jetzige Länge", 0.0, 0, 100, " m", 3)),
    lambda v: (max(500e3, v["target"] * 0.15e6), min(899e6, v["target"] * 1.6e6), 1601), _stub_eval))


# ---------------------------------------------------------------- Stecker, Adapter und PL-Brücken

# (Name, von Hz, bis Hz, Verlust gut bis dB, Verlust brauchbar bis dB, Anpassung gut ab dB, brauchbar ab dB)
# Richtwerte fuer kurze Stuecke samt der beiden Messadapter, keine Normwerte.
STECKER_ABSCHNITTE = (("bis 30 MHz (Kurzwelle, CB)", 0.0, 30e6, 0.15, 0.4, 30.0, 20.0),
                      ("30 bis 150 MHz (UKW, 2 m)", 30e6, 150e6, 0.2, 0.5, 22.0, 16.0),
                      ("150 bis 450 MHz (70 cm)", 150e6, 450e6, 0.3, 0.7, 18.0, 13.0))


def _spruenge(x, schwelle, breite=9):
    """Anzahl Punkte, die mehr als die Schwelle vom Mittelwert ihrer Nachbarn abweichen (Wackelkontakt)."""
    if len(x) < breite + 2:
        return 0
    pad = np.pad(x, breite // 2, mode="edge")
    med = np.median(np.lib.stride_tricks.sliding_window_view(pad, breite), axis=1)
    return int(np.sum(np.abs(x - med) > schwelle))


def _connector_eval(f, s11, s21, v):
    a11, a21 = np.abs(s11), np.abs(s21)
    with np.errstate(divide="ignore"):
        loss = -20 * np.log10(np.maximum(a21, 1e-6))
        rl = -20 * np.log10(np.maximum(a11, 1e-6))
    curves = [("Durchgangsdämpfung", np.clip(loss, 0, 10), "accent")]
    ylim = (0, max(1.0, min(10.0, float(np.percentile(loss, 98)) * 1.3)))
    # Kein Durchgang: Leitung offen, Stecker nicht richtig drauf oder Kurzschluss
    if float(np.median(a21)) < 1e-2:
        return Result(2, "Kein Durchgang gemessen: Die Brücke ist unterbrochen oder der Aufbau stimmt nicht.", [],
                      ["Prüfe zuerst, ob beide Stecker bis zum Anschlag verschraubt sind und ob die Adapter richtig "
                       "auf den Messkabeln sitzen.",
                       "Mit dem Multimeter: Mittelleiter von Stecker zu Stecker muss nahe 0 Ω haben, Mittelleiter "
                       "gegen Schirm darf keinen Kontakt haben. Bei einer Doppelkupplung zählt jede Seite einzeln.",
                       "Kommt auch mit einem Stück, von dem du sicher weißt, dass es gut ist, nichts an, liegt der "
                       "Fehler im Aufbau oder in der Kalibrierung, nicht in der Brücke."],
                      curves, "dB", ylim, 0.5)
    facts, grades = [], []
    fmax = max(v.get("fmax", 450), 1) * 1e6
    for name, lo, hi, l_gut, l_ok, r_gut, r_ok in STECKER_ABSCHNITTE:
        if lo >= fmax:
            continue
        m = (f >= lo) & (f < hi)
        if not m.any():
            facts.append((name, "nicht gemessen"))
            continue
        worst_loss = max(float(loss[m].max()), 0.0)
        worst_rl = float(rl[m].min())
        swr = float(swr_of(np.array([float(a11[m].max())]))[0])
        g = max(0 if worst_loss <= l_gut else 1 if worst_loss <= l_ok else 2,
                0 if worst_rl >= r_gut else 1 if worst_rl >= r_ok else 2)
        grades.append(g)
        word = ("gut", "brauchbar", "schlecht")[g]
        facts.append((name, f"{word}: Verlust bis {num(worst_loss, 2)} dB, "
                            f"Anpassung ab {num(worst_rl, 0)} dB (SWR bis {swr_text(swr)})"))
    if not grades:
        return Result(2, "Nichts gemessen: der Bereich liegt außerhalb dessen, was dieser Assistent prüft.",
                      facts, [], curves, "dB", ylim, 0.5)
    level = max(grades)
    head = {0: "Die Brücke ist in Ordnung.", 1: "Brauchbar, aber nicht ganz sauber.",
            2: "Die Brücke ist nicht in Ordnung."}[level]
    todo = []
    wackel = _spruenge(loss, 0.3) + _spruenge(a11, 0.15)
    if wackel >= 2:
        level = max(level, 1)
        head = "Die Kurve springt: Wackelkontakt möglich." if level == 1 else head
        todo.append("In der Kurve gibt es Sprünge. Das ist typisch für einen Wackelkontakt. Stecker nachziehen, "
                    "Überwurfmutter und Mittelstift prüfen, dann noch einmal messen. Bewege die Brücke dabei "
                    "leicht: Springt die Kurve weiter, ist der Kontakt schlecht.")
    unplausibel = float(np.mean(a11 ** 2 + a21 ** 2 > 1.1)) > 0.05 or float(np.mean(loss < -0.3)) > 0.1
    if unplausibel:
        level = max(level, 1)
        head = "Die Messung ist nicht glaubwürdig: Kalibrierung prüfen."
        todo.append("Eine Brücke kann keine Leistung erzeugen. Hier kommt aber mehr an, als hineingeht. Das "
                    "deutet auf eine schlechte oder bewegte Kalibrierung hin. Kalibriere noch einmal (mit "
                    "Durchgang) und fasse die Messkabel danach nicht mehr an.")
    if not v.get("calibrated", True):
        level = max(level, 1)
        head = "Nicht kalibriert: nur eine grobe Anzeige."
        todo.append("Kalibriere zuerst (mit PORT 2 und Durchgang). Ohne passende Kalibrierung gebe ich kein Urteil.")
    if level and not wackel and not unplausibel:
        todo.append("Hoher Verlust oder schlechte Anpassung deuten auf einen schlecht verlöteten oder korrodierten "
                    "Stecker, ein gequetschtes Kabel oder einen kalten Lötpunkt hin. Wenn die Brücke ein "
                    "selbst gelötetes Stück ist: Mittelstift und Schirmung neu löten.")
    todo.append("Gemessen wird die Brücke zusammen mit den beiden Adaptern. Ein kleiner Teil des Ergebnisses gehört "
                "den Adaptern. Am klarsten wird das Bild, wenn du dieselbe Messung mit einer Brücke machst, die "
                "du sicher als gut kennst, und beide Kurven vergleichst.")
    todo.append("PL-Stecker (UHF) sind für Kurzwelle und UKW gedacht. Auf 70 cm sind schlechtere Werte normal. "
                "Dort sind N- oder BNC-Stecker die bessere Wahl.")
    return Result(level, head, facts, todo, curves, "dB", ylim, 0.5)


GUIDES.append(Guide(
    "bruecke", "Kabel", "PL-Brücke, Stecker und Adapter prüfen",
    "Ist die kurze Verbindung zwischen zwei Geräten in Ordnung? Das Signal läuft von PORT 1 durch die Brücke "
    "zu PORT 2. Kommt fast alles an (kleiner Verlust) und wird kaum etwas zurückgeworfen (gute Anpassung), ist "
    "sie in Ordnung. Springt die Kurve, wackelt ein Kontakt.",
    ("LiteVNA mit zwei Messkabeln, kalibriert mit PORT 2 (volle Kalibrierung mit Durchgang)",
     "zwei Adapter von SMA auf PL (UHF), einer an jedem Messkabel",
     "optional: eine Brücke, die sicher gut ist, zum Vergleich"),
    ("Funkgerät und Antenne abklemmen. Die Brücke aus der Anlage nehmen.",
     "Zuerst kalibrieren: Wähle unten den Bereich, den du nutzt, und kalibriere mit PORT 2 und Durchgang.",
     "Die beiden Adapter an die Messkabel schrauben, die Brücke dazwischen setzen.",
     "„Messen“ drücken. Bewege die Brücke und die Stecker dabei leicht (nicht am Messkabel ziehen).",
     "Springt die Kurve oder wird sie schlechter, wenn du wackelst: Der Kontakt ist schlecht."),
    ("VNA PORT 1", "Adapter", "PL-Brücke", "Adapter", "PORT 2"),
    (Param("fmax", "Bis zu welcher Frequenz brauchst du die Brücke?", 150,
           choices=(("bis 30 MHz (Kurzwelle, CB)", 30), ("bis 150 MHz (auch 2 m)", 150),
                    ("bis 450 MHz (auch 70 cm)", 450))),),
    lambda v: (1e6, v["fmax"] * 1e6, 401), _connector_eval, two_port=True))


# ---------------------------------------------------------------- Bauteile und Anpassung

def _si(value, unit):
    for factor, prefix in ((1, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p")):
        if abs(value) >= factor:
            return f"{num(value / factor, 2)} {prefix}{unit}"
    return f"{num(value / 1e-12, 3)} p{unit}"


def _part_eval(f, s11, s21, v):
    at = v["at"] * 1e6
    i = int(np.argmin(np.abs(f - at)))
    z = z_of(s11)
    r, x = float(z.real[i]), float(z.imag[i])
    w = 2 * np.pi * f[i]
    facts = [("Gemessen bei", mhz(f[i])), ("Wirkwiderstand", f"{num(r, 1)} Ω"), ("Blindwiderstand", f"{num(x, 1)} Ω")]
    todo = []
    if abs(x) < 0.2 * abs(r):
        head, level = f"Verhält sich wie ein Widerstand: {num(r, 1)} Ω", 0
    elif x > 0:
        head, level = f"Spule: {_si(x / w, 'H')}", 0
    else:
        head, level = f"Kondensator: {_si(-1 / (w * x), 'F')}", 0
    if abs(z[i]) > 2000 and abs(x) < 0.2 * abs(r):
        todo.append("Hoher Widerstand, wie ihn ein Dipol oder eine Endspeisung hat (mehrere tausend Ω): Der LiteVNA misst "
                    "das, aber umso ungenauer, je höher der Wert ist, weil fast alles zurückkommt und nur ein kleiner Rest "
                    "den Wert bestimmt. Als Richtwert und für den Vergleich vorher/nachher taugt das gut, für einen genauen "
                    "Widerstandswert nicht. Genau wird es nur um die 50 Ω herum.")
    elif abs(z[i]) > 2000 or abs(z[i]) < 2:
        level = 1
        todo.append("Der Wert liegt am Rand dessen, was man so genau messen kann. Bei einer anderen Frequenz "
                    "messen: Ideal ist ein Blindwiderstand zwischen etwa 5 und 500 Ω.")
    if x > 0 and np.any(z.imag[:i] < -1):
        level, head = 1, "Vorsicht: wirkt hier wie eine Spule, ist aber wahrscheinlich ein Kondensator."
        todo.append("Bei tieferen Frequenzen verhält sich das Teil wie ein Kondensator. Du misst oberhalb "
                    "seiner Eigenresonanz. Wähle eine deutlich tiefere Messfrequenz.")
    elif x > 0 and abs(x) >= 0.2 * abs(r):
        todo.append("Hast du einen Kondensator angeschlossen? Dann liegst du über seiner Eigenresonanz: tiefer "
                    "messen.")
    if x > 0 and np.any(z.imag[i:] < 0):
        todo.append("Weiter oben kippt das Bauteil ins Gegenteil (Eigenresonanz). Nahe dieser Stelle stimmt "
                    "der Wert nicht.")
    todo.append("So kurz wie möglich anschließen und vorher an genau dieser Stelle kalibrieren.")
    return Result(level, head, facts, todo, [("Blindwiderstand", np.clip(z.imag, -2000, 2000), "accent")], "Ω",
                  None, None, float(f[i]))


GUIDES.append(Guide(
    "bauteil", "Bauteile", "Spule oder Kondensator messen",
    "Zeigt dir den Wert eines unbeschrifteten Bauteils. Der Wert gilt für die Frequenz, bei der gemessen wird.",
    ("LiteVNA, direkt an PORT 1 kalibriert", "Messadapter oder sehr kurze Drähte"),
    ("Bauteil zwischen Mittelleiter und Masse von PORT 1 klemmen.", "Frequenz wählen, bei der du es einsetzen "
     "willst.", "„Messen“."),
    ("VNA PORT 1", "Bauteil", "Masse"),
    (Param("at", "Messfrequenz", 7.1, 0.1, 899, " MHz", 3),),
    lambda v: (max(500e3, v["at"] * 0.05e6), min(899e6, v["at"] * 3e6), 801), _part_eval,
    safety=("Nur ausgebaute Bauteile messen, nie in einem Gerät unter Spannung.",
            "Kondensatoren VOR dem Anschließen entladen. Eine Restladung kann den VNA zerstören.")))


def _trap_eval(f, s11, s21, v):
    db = 20 * np.log10(np.maximum(np.abs(s21), 1e-6))
    if float(np.median(np.abs(s21))) < 1e-3:   # unter -60 dB im ganzen Bereich: nur Rauschen, kein Sperrpunkt
        return Result(2, "Kein Durchgang gemessen. Aufbau prüfen.", [], [
            "Der Sperrkreis muss zwischen den Mittelleitern von PORT 1 und PORT 2 liegen. Außerhalb seiner Sperrfrequenz "
            "lässt er das Signal durch: Misst das Gerät überall fast nichts, ist PORT 2 nicht verbunden oder der Aufbau "
            "stimmt nicht."], [("Durchgang", db, "accent")], "dB")
    i = int(np.argmin(db))
    z = np.abs(z_series(s21))
    inside = 2 < i < len(f) - 3
    facts = [("Sperrfrequenz", mhz(f[i])), ("Dämpfung dort", f"{num(float(-db[i]), 1)} dB"),
             ("Widerstand dort", f"etwa {num(float(z[i]), 0)} Ω")]
    target = v["target"] * 1e6
    off = (f[i] - target) / target
    todo = []
    if not inside or db[i] > -10:
        return Result(2, "Kein deutlicher Sperrpunkt gefunden.", facts, [
            "Anschluss prüfen: Der Sperrkreis muss zwischen den Mittelleitern von PORT 1 und PORT 2 liegen. "
            "Stimmt der Anschluss, liegt die Sperrfrequenz weit neben dem gemessenen Bereich."],
            [("Durchgang", db, "accent")], "dB")
    if abs(off) < 0.01:
        level, head = 0, "Der Sperrkreis sitzt richtig."
    else:
        level = 1
        head = "Sperrfrequenz liegt " + ("zu tief." if off < 0 else "zu hoch.")
        todo.append("Zu tief: Windungen der Spule auseinanderziehen oder eine weniger, bzw. kleinere "
                    "Kapazität." if off < 0 else
                    "Zu hoch: Windungen zusammendrücken oder eine mehr, bzw. größere Kapazität.")
    return Result(level, head, facts, todo, [("Durchgang", db, "accent")], "dB", None, None, float(f[i]))


GUIDES.append(Guide(
    "sperrkreis", "Bauteile", "Sperrkreis (Trap) abgleichen",
    "Ein Sperrkreis aus Spule und Kondensator trennt bei Mehrbandantennen das Drahtende für eine Frequenz ab.",
    ("LiteVNA mit zwei Messkabeln, mit PORT 2 kalibriert", "den Sperrkreis, ohne Antennendraht"),
    ("Ein Ende des Sperrkreises an den Mittelleiter von PORT 1, das andere an den Mittelleiter von PORT 2.",
     "Die Massen von PORT 1 und 2 miteinander verbinden.", "Gewünschte Frequenz eintragen, „Messen“."),
    ("PORT 1", "Sperrkreis", "PORT 2"),
    (Param("target", "Gewünschte Sperrfrequenz", 7.1, 0.5, 500, " MHz", 3),),
    lambda v: (v["target"] * 0.5e6, v["target"] * 1.6e6, 801), _trap_eval, two_port=True,
    safety=("Beim Senden liegt am Sperrkreis hohe Spannung: außer Reichweite montieren, Kondensator "
            "hochspannungsfest wählen.",)))


def match_networks(z, f):
    """Alle L-Glieder, die z auf 50 Ohm bringen: Liste aus ((Ort, Art, Wert), (Ort, Art, Wert))
    in der Reihenfolge von der Antenne zum Funkgeraet."""
    w = 2 * np.pi * f
    r, x = float(z.real), float(z.imag)
    out = []

    def series(xx):
        return ("in Reihe", "Spule", xx / w) if xx > 0 else ("in Reihe", "Kondensator", -1 / (w * xx))

    def shunt(b):
        return ("gegen Masse", "Kondensator", b / w) if b > 0 else ("gegen Masse", "Spule", -1 / (w * b))

    if r <= 0:
        return out
    y = 1 / complex(r, x)
    g, bl = y.real, y.imag
    if g <= 0.02:  # zuerst gegen Masse, dann in Reihe
        for bt in (np.sqrt(g / 50 - g * g), -np.sqrt(g / 50 - g * g)):
            b, xs = bt - bl, bt / (g * g + bt * bt)
            if abs(b) > 1e-9 and abs(xs) > 1e-6:
                out.append((shunt(b), series(xs)))
    if r <= 50:    # zuerst in Reihe, dann gegen Masse
        for xt in (np.sqrt(r * (50 - r)), -np.sqrt(r * (50 - r))):
            xs, b = xt - x, xt / (r * r + xt * xt)
            if abs(xs) > 1e-6 and abs(b) > 1e-9:
                out.append((series(xs), shunt(b)))
    return out


def _match_eval(f, s11, s21, v):
    at = v["at"] * 1e6
    i = int(np.argmin(np.abs(f - at)))
    z = complex(z_of(s11)[i])
    s = float(swr_of(s11)[i])
    facts = [("Deine Antenne hat bei " + mhz(f[i]), f"{num(z.real, 1)} Ω und {num(z.imag, 1)} Ω Blindanteil"),
             ("SWR ohne Anpassung", swr_text(s))]
    curves = [("SWR", np.minimum(swr_of(s11), 10), "accent")]
    if s <= 1.5:
        return Result(0, "Keine Anpassung nötig.", facts, [], curves, "SWR", (1, 10), 1.5, float(f[i]))
    nets = match_networks(z, f[i])
    for n, (first, second) in enumerate(nets, 1):
        units = {"Spule": "H", "Kondensator": "F"}
        facts.append((f"Möglichkeit {n}", "  →  ".join(
            f"{kind} {_si(val, units[kind])} {place}" for place, kind, val in (first, second))))
    todo = ["Lies von links nach rechts: zuerst das Bauteil direkt an der Antenne, dann das Richtung "
            "Funkgerät. „Gegen Masse“ heißt zwischen Mittelleiter und Schirm.",
            "Die Werte gelten für diese eine Frequenz und gehören direkt an den Speisepunkt: am Ende eines "
            "langen Kabels gemessen stimmen sie dort, nicht an der Antenne.",
            "Bei Sendeleistung brauchen die Teile hohe Spannungs- und Strombelastbarkeit.",
            "Zuerst prüfen, ob die Antenne nicht einfach die falsche Länge hat. Ein Anpassglied macht aus einer "
            "schlechten Antenne keine gute."]
    if not nets or s > 20:
        return Result(2, "Damit lässt sich kein sinnvolles Anpassglied rechnen.", facts, todo[-1:], curves,
                      "SWR", (1, 10), 1.5, float(f[i]))
    return Result(1, "So kommst du auf 50 Ω.", facts, todo, curves, "SWR", (1, 10), 1.5, float(f[i]))


GUIDES.append(Guide(
    "anpass", "Bauteile", "Anpassglied berechnen",
    "Aus der gemessenen Antenne wird berechnet, welche Spule und welcher Kondensator daraus 50 Ω machen.",
    ("LiteVNA, dort kalibriert, wo das Anpassglied sitzen soll",),
    ("Funkgerät abklemmen.", "Statische Ladung der Antenne gegen Erdung ableiten.",
     "Kalibrierten Anschluss direkt an den Speisepunkt der Antenne.", "Frequenz eintragen, „Messen“."),
    ("VNA PORT 1", "(Anpassglied)", "Antenne"),
    (Param("at", "Frequenz", 7.1, 0.1, 500, " MHz", 3),),
    lambda v: (v["at"] * 0.9e6, v["at"] * 1.1e6, 201), _match_eval,
    safety=SAFE_ANT + ("Am Anpassglied entstehen beim Senden hohe Spannungen: Gehäuse, nicht berührbar.",)))


def moxon(f_mhz, wire_mm):
    """Masse in Metern (A Breite, B Ende Strahler, C Spalt, D Ende Reflektor, E Tiefe)."""
    lam = C0 / (f_mhz * 1e6)
    x = np.log10(wire_mm / 1000 / lam)
    a = -0.0008571428571 * x * x - 0.009571428571 * x + 0.3398571429
    b = -0.002142857143 * x * x - 0.02035714286 * x + 0.008285714286
    c = 0.001809523381 * x * x + 0.01780952381 * x + 0.05164285714
    d = 0.001 * x + 0.07178571429
    return {k: val * lam for k, val in (("A", a), ("B", b), ("C", c), ("D", d), ("E", b + c + d))}


GUIDE = {g.key: g for g in GUIDES}
