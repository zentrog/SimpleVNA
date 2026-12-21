"""Klartext fuer Einsteiger: Was bedeutet das Ergebnis und was kann man tun?"""

import numpy as np

from . import core
from .core import fmt_freq, num

# Name -> (Faustwert Strahlerlaenge in m * MHz oder None, was veraendert wird)
ANTENNAS = {
    "Unsicher / weiß ich nicht": (None, ""),
    "Dipol (zwei gleich lange Drähte)": (142.5, "an BEIDEN Enden"),
    "Inverted-V (Dipol mit hängenden Armen)": (136.0, "an BEIDEN Enden"),
    "Senkrechtstrahler / Groundplane (λ/4)": (71.3, "am senkrechten Strahler"),
    "5/8-λ-Vertikal (Mobilfunk, UKW)": (178.0, "am senkrechten Strahler"),
    "CB- oder Mobil-Stabantenne": (None, "am Stab (Madenschraube oder Abgleichstift)"),
    "Endgespeister Draht (EFHW, halbe Welle)": (142.5, "am Drahtende"),
    "Langdraht (mit Tuner oder Balun)": (None, ""),
    "Schleife / Quad / Delta (ganze Welle)": (306.0, "an der Schleife, gleichmäßig verteilt"),
    "Yagi / Richtantenne": (None, "am Strahler (siehe Bauanleitung), nicht an den anderen Elementen"),
    "Magnetloop (Rahmenantenne)": (None, "am Abstimmkondensator (nicht an der Schleife)"),
    "J-Pole / Fuchsantenne": (None, "am Strahler (siehe Bauanleitung)"),
    "Kurze Gummiantenne / Wendel (verkürzt)": (None, ""),
}

FEST = len(ANTENNAS)   # alle danach sind die eigenen Antennenarten des Nutzers


def _own_path():
    return core.data_dir() / "antennen.json"


def load_own():
    """Eigene Antennenarten des Nutzers anhaengen (Datei antennen.json im Datenordner)."""
    import json
    try:
        for eintrag in json.loads(_own_path().read_text(encoding="utf-8")):
            name, factor, where = eintrag[:3]
            ANTENNAS[str(name)] = (float(factor) if factor else None, str(where))
            if len(eintrag) > 3 and isinstance(eintrag[3], dict):
                INFO[str(name)] = eintrag[3]
    except (OSError, ValueError, TypeError):
        pass


INFO = {}   # Herstellerangaben und Notizen zu eigenen Antennenarten


def add_own(name, factor, where, info=None):
    import json
    try:
        own = json.loads(_own_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        own = []
    own = [o for o in own if o[0] != name] + [[name, factor or None, where, info or {}]]
    _own_path().write_text(json.dumps(own, ensure_ascii=False), encoding="utf-8")
    ANTENNAS[name] = (float(factor) if factor else None, where)
    INFO[name] = info or {}


def remove_own(name):
    import json
    if not is_own(name):
        return
    try:
        own = json.loads(_own_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        own = []
    _own_path().write_text(json.dumps([o for o in own if o[0] != name], ensure_ascii=False), encoding="utf-8")
    ANTENNAS.pop(name, None)
    INFO.pop(name, None)


def is_own(name):
    return name in ANTENNAS and list(ANTENNAS).index(name) >= FEST


UNSICHER = "Unsicher / weiß ich nicht"
WENDEL = "Kurze Gummiantenne / Wendel (verkürzt)"


def watt_text(w):
    return f"{num(w * 1000, 0)} Milliwatt" if w < 1 else f"{num(w, 0 if w == int(w) else 1)} Watt"


def power_text(gamma_abs, watts):
    lost = min(gamma_abs, 1.0) ** 2
    return (f"Von deiner Sendeleistung kommen {num(lost * 100)} Prozent wieder zurück. Sendest du mit "
            f"{watt_text(watts)}, gehen etwa {watt_text(watts * (1 - lost))} in die Antenne.")


def kind_help(f_goal_hz):
    """Woran erkennt man die Antennenart? Mit Viertelwellenlaenge der Wunschfrequenz."""
    cm = 7130.0 / (f_goal_hz / 1e6)
    return [
        "So findest du deine Antennenart heraus: Miss die Länge vom Anschluss bis zur Spitze. Für "
        f"{fmt_freq(f_goal_hz)} wäre ein gerader Stab etwa {num(cm)} Zentimeter lang (eine Viertelwelle).",
        "Ist deine Antenne etwa so lang und ein glatter Stab oder Draht, ist es ein gerader Stab "
        "(Groundplane oder Viertelwelle). Zwei gleich lange Drähte nach links und rechts sind ein Dipol.",
        f"Ist sie deutlich kürzer (unter etwa {num(cm * 0.7, 0)} Zentimeter) oder steckt in einer Gummihülle, "
        "ist sie verkürzt. Innen ist ein Draht zu einer Spirale (Wendel) gewickelt. Dann wähle oben "
        "„Kurze Gummiantenne / Wendel“.",
        "Ändere die Länge nie, bevor du die Art kennst. Bei Gummiantennen kannst du nichts abschneiden: "
        "Die Länge steckt in der Spirale, und was weg ist, ist weg.",
    ]


def tuning(antenna, f_res, f_goal, length_m=None):
    """Konkreter Abgleich. length_m: vom Benutzer gemessene heutige Gesamtlaenge."""
    factor, where = ANTENNAS[antenna]
    short = f_res > f_goal  # Resonanz zu hoch: Antenne zu kurz
    pct = abs(f_res / f_goal - 1) * 100
    if antenna == UNSICHER:
        if pct < 0.4:
            return ["Die Resonanz sitzt praktisch genau dort, wo du sie haben willst. Du musst nichts ändern."]
        return ([f"Am besten arbeitet die Antenne zurzeit bei {fmt_freq(f_res)}, du möchtest "
                 f"{fmt_freq(f_goal)}. Weil ich die Antennenart nicht kenne, gebe ich keinen Tipp zum Kürzen "
                 "oder Verlängern."] + kind_help(f_goal))
    if antenna == WENDEL:
        if pct < 0.4:
            return ["Die Resonanz sitzt praktisch genau dort, wo du sie haben willst. Du musst nichts ändern."]
        return [f"Am besten arbeitet die Antenne zurzeit bei {fmt_freq(f_res)}, du möchtest "
                f"{fmt_freq(f_goal)}.",
                "Diese Antenne ist verkürzt gebaut: Der Draht steckt als Spirale in der Gummihülle. "
                "Sie lässt sich nicht abgleichen. Bitte nichts abschneiden und nichts ansetzen.",
                "Liegt die Resonanz neben dem Band, ist es meist die falsche Antenne. Auf dem Schaft oder in der "
                "Beschreibung steht, für welches Band sie gebaut ist.",
                "Ein SWR von 1,5 bis 2 ist bei so kurzen Antennen normal. Mehr Reichweite bringt eher ein "
                "längerer gerader Stab mit einer Metallfläche als Gegengewicht."]
    if pct < 0.4:
        return ["Die Resonanz (die tiefste Stelle der Kurve) sitzt praktisch genau dort, wo du sie haben willst. "
                "An der Länge musst du nichts ändern, also bitte nichts abschneiden."]
    verb = "verlängern" if short else "kürzen"
    steps = [f"Die Antenne ist zu {'kurz' if short else 'lang'}. Am besten arbeitet sie zurzeit bei "
             f"{fmt_freq(f_res)}, du möchtest aber {fmt_freq(f_goal)}. "
             + ("Eine zu kurze Antenne schwingt auf einer zu hohen Frequenz." if short
                else "Eine zu lange Antenne schwingt auf einer zu tiefen Frequenz.")]
    length = length_m or (factor / (f_res / 1e6) if factor else None)
    if length:
        delta = abs(length * f_res / f_goal - length) * 100
        basis = ("der Länge, die du eingetragen hast" if length_m
                 else "einer geschätzten Länge; genauer wird es, wenn du oben die heutige Länge einträgst")
        if where == "an BEIDEN Enden":
            steps.append(f"Rechnerisch auf jeder Seite um {num(delta / 2)} Zentimeter {verb} (berechnet mit {basis}).")
        else:
            steps.append(f"Rechnerisch {where} um {num(delta)} Zentimeter {verb} (berechnet mit {basis}).")
        if short:
            steps.append("Zum Verlängern ein Stück gleichen Draht oder ein Rohrstück ansetzen. "
                         "Wenn du die Antenne neu baust, schneide sie 5 Prozent länger zu, als die Rechnung sagt.")
        else:
            steps.append("Erst nur die HÄLFTE davon wegnehmen oder umklappen, dann neu messen. "
                         "Abgeschnitten ist schnell, anstückeln ist mühsam.")
    elif antenna.startswith("CB"):
        steps.append(f"Den Stab {'weiter herausziehen' if short else 'weiter hineinschieben'} – immer nur "
                     "2 bis 5 Millimeter, dann neu messen.")
    else:
        steps.append(f"Die Antenne um etwa {num(pct)} Prozent {verb}. Immer in kleinen Schritten, dann neu messen.")
    steps.append("Bevor du etwas änderst, drücke „Kurve merken“. Nach der nächsten Messung siehst du dann die "
                 "alte und die neue Kurve zusammen und erkennst, ob es besser geworden ist.")
    return steps


def diagnose(freqs, gamma, band, antenna):
    """Fehlersuche: erkennt auffaellige Messungen und erklaert Ursache und Abhilfe in einfachen Worten."""
    out = []
    s = core.swr(gamma)
    if len(s) < 8:
        return out
    if np.max(np.abs(gamma)) > 1.05:
        out.append("Auffällig: Es kommt mehr Leistung zurück, als hineingeht. Das geht physikalisch nicht, "
                   "also stimmt die Messung nicht. Warum: Meist passt die Kalibrierung nicht zum Aufbau, "
                   "zum Beispiel weil danach ein anderes Kabel oder ein Adapter dazugekommen ist. "
                   "Abhilfe: Kalibriere neu, und zwar genau mit dem Kabel und den Adaptern, die du auch beim Messen benutzt.")
    d = np.diff(np.log(np.maximum(s, 1.0)))
    signs = np.sign(d[np.abs(d) > 0.01])
    turns = int(np.sum(signs[1:] != signs[:-1])) if len(signs) > 1 else 0
    span = float(np.log(np.maximum(s.max(), 1.0)) - np.log(np.maximum(s.min(), 1.0)))
    if turns >= 6 and span > 0.15:
        out.append("Auffällig: Die Kurve ist sehr zackig. Warum: Eine echte Antenne hat eine glatte Kurve mit "
                   "einer Delle. Zacken entstehen durch einen wackelnden Stecker, ein bewegtes Kabel, "
                   "Funkstörungen in der Nähe oder eine Kalibrierung, die nicht zum Aufbau passt. "
                   "Abhilfe: Stecker festschrauben, Kabel ruhig legen, Hand und Körper von Antenne und Kabel fernhalten "
                   "und die Messung wiederholen. Bleibt es zackig, neu kalibrieren.")
    elif float(np.max(np.abs(np.diff(s)))) > 0.5 * float(np.median(s)) and float(np.median(s)) > 1.2:
        out.append("Auffällig: Einzelne Punkte springen weit weg. Warum: Das ist meist ein kurzer Störer "
                   "(Sender in der Nähe) oder ein Wackelkontakt. Abhilfe: Messung wiederholen, andere Geräte "
                   "in der Nähe ausschalten.")
    if band:
        lo, hi = band
        i = int(np.argmin(s))
        mid = (lo + hi) / 2
        if abs(freqs[i] - mid) / mid > 0.25 and s[i] < 3 and antenna != UNSICHER:
            out.append("Auffällig: Die Antenne schwingt weit außerhalb deines Bandes. Warum: Wahrscheinlich ist "
                       "es eine Antenne für ein anderes Band, oder du hast das falsche Band angeklickt. "
                       "Abhilfe: Auf der Antenne oder in der Beschreibung nachsehen, für welches Band sie gedacht ist.")
    if not out and float(np.min(s)) > 3.0:
        out.append("Das SWR bleibt überall hoch. Warum: Häufig steckt der Fehler im Aufbau und nicht in der Antenne. "
                   "Abhilfe in dieser Reihenfolge: 1. Stecker fest und an PORT 1? 2. Kabel prüfen "
                   "(Seite „Kabel prüfen“). 3. Neu kalibrieren. 4. Dann erst die Antenne verdächtigen "
                   "(Wasser im Kabel, Bruch, falsches Band).")
    return out


def antenna_advice(freqs, gamma, band, antenna, watts, goal=None, length_m=None):
    """Liefert (Erklaerung, Liste der Schritte)."""
    s = core.swr(gamma)
    i = int(np.argmin(s))
    lo, hi = band if band else (freqs[0], freqs[-1])
    goal = goal or ((lo + hi) / 2 if band else None)
    at = int(np.argmin(np.abs(freqs - goal))) if goal else i
    z = core.impedance(gamma[i])
    meaning = (f"Bei {fmt_freq(freqs[at])} beträgt das Stehwellenverhältnis (SWR) {core.swr_text(float(s[at]))}. "
               + power_text(float(abs(gamma[at])), watts))
    if goal and not freqs[0] - 1e3 <= goal <= freqs[-1] + 1e3:
        meaning = (f"{fmt_freq(goal)} wurde nicht gemessen, dazu kann ich nichts sagen. Nächster gemessener Punkt: "
                   + meaning)
    covered = not band or (freqs[0] <= lo + 1e3 and freqs[-1] >= hi - 1e3)

    if np.median(np.abs(gamma)) > 0.9 and s[i] > 8:
        return (meaning + " Praktisch alles wird zurückgeschickt – so darfst du nicht senden.",
                ["Sind alle Stecker fest und richtig herum? Hängt die Antenne wirklich an PORT 1?",
                 "Kabel auf Knicke, Quetschungen und lose Schirmung an den Steckern prüfen.",
                 "Links „Kabel prüfen“ wählen: Das zeigt, in welcher Entfernung der Bruch oder Kurzschluss liegt."])
    if s.max() - s.min() < 0.3 and s.max() < 2.0 and (freqs[-1] - freqs[0]) / freqs[i] > 0.1:
        return (meaning + " Verdächtig: Das SWR ist überall fast gleich. Eine echte Antenne hat eine Delle.",
                ["Hängt vielleicht noch der Dummyload dran?",
                 "Ein nasses oder defektes Kabel schluckt das Signal und täuscht ein gutes SWR vor. "
                 "Mit „Kabel prüfen“ die Dämpfung ansehen."])

    steps = []
    edge = i < 2 or i > len(s) - 3
    if edge or s[i] > 6:
        steps += ["Im gemessenen Bereich gibt es keine Stelle, an der die Antenne richtig schwingt. Klicke oben auf "
                  "„Frei“ und miss viel breiter, zum Beispiel von der halben bis zur doppelten Frequenz. Dann "
                  "siehst du, wo die Delle der Kurve wirklich liegt.",
                  "Passt die Antenne überhaupt zum gewählten Band?"]
    elif goal:
        steps += tuning(antenna, float(freqs[i]), float(goal), length_m)

    if not edge and s[i] > 1.6 and s[i] <= 6:
        r = float(z.real)
        if r < 35:
            steps.append(f"Auch in der Resonanz bleibt das SWR bei {num(float(s[i]), 2)}, weil die Antenne mit "
                         f"{num(r)} Ohm zu niederohmig ist (ideal sind 50 Ohm). An der Länge liegt das nicht. Bei "
                         "Stab- und Vertikalantennen die Masse prüfen: guter Kontakt zum Blech oder genügend Radials "
                         "(das sind die Gegengewichtsdrähte am Fuß). Einen Dipol höher hängen.")
        elif r > 70:
            steps.append(f"Auch in der Resonanz bleibt das SWR bei {num(float(s[i]), 2)}, weil die Antenne mit "
                         f"{num(r)} Ohm zu hochohmig ist (ideal sind 50 Ohm). Bei einer Groundplane die Radials (die "
                         "Drähte am Fuß) schräg nach unten biegen. Bei einem Dipol die Höhe ändern oder die Enden nach "
                         "unten neigen.")
    in_band = (freqs >= lo - 1) & (freqs <= hi + 1)
    if band and not covered:
        steps.insert(0, f"Achtung: Gemessen wurde nur {fmt_freq(freqs[0])} bis {fmt_freq(freqs[-1])}, das Band reicht "
                        f"von {fmt_freq(lo)} bis {fmt_freq(hi)}. Über den Rest des Bandes kann ich nichts sagen.")
    elif band and in_band.any() and float(s[in_band].max()) <= 2.0:
        steps.insert(0, "Gute Nachricht: Du kannst im ganzen Band senden. Alles Weitere ist nur Feinschliff.")
    elif float(s[at]) <= 2.0:
        steps.insert(0, f"Bei {fmt_freq(freqs[at])} kannst du senden. Nicht überall im Band ist das SWR so gut.")
    elif float(s[at]) > 3.0:
        steps.append("Solange das SWR über 3 liegt, nicht mit voller Leistung senden. Zu viel zurückkommende "
                     "Leistung kann die Endstufe des Funkgeräts beschädigen.")
    steps += diagnose(freqs, gamma, band, antenna)
    steps.append("Ändern sich die Werte, wenn du das Kabel anfasst oder verlegst? Dann läuft Strom außen am "
                 "Kabelschirm. Abhilfe schafft eine Mantelwellensperre am Speisepunkt, also dort, wo das Kabel an der "
                 "Antenne ankommt: einige Windungen des Kabels durch einen Ferritring.")
    return meaning, steps
