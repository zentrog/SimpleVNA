"""Klartext fuer Einsteiger: Was bedeutet das Ergebnis und was kann man tun?"""
from .i18n import _t

import numpy as np

from . import core
from .core import fmt_freq, num

# Name -> (Faustwert Strahlerlaenge in m * MHz oder None, was veraendert wird)
ANTENNAS = {
    _t("Unsicher / weiß ich nicht"): (None, ""),
    _t("Dipol (zwei gleich lange Drähte)"): (142.5, _t("an BEIDEN Enden")),
    _t("Inverted-V (Dipol mit hängenden Armen)"): (136.0, _t("an BEIDEN Enden")),
    _t("Senkrechtstrahler / Groundplane (λ/4)"): (71.3, _t("am senkrechten Strahler")),
    _t("5/8-λ-Vertikal (Mobilfunk, UKW)"): (178.0, _t("am senkrechten Strahler")),
    _t("CB- oder Mobil-Stabantenne"): (None, _t("am Stab (Madenschraube oder Abgleichstift)")),
    _t("Endgespeister Draht (EFHW, halbe Welle)"): (142.5, _t("am Drahtende")),
    _t("Langdraht (mit Tuner oder Balun)"): (None, ""),
    _t("Schleife / Quad / Delta (ganze Welle)"): (306.0, _t("an der Schleife, gleichmäßig verteilt")),
    _t("Yagi / Richtantenne"): (None, _t("am Strahler (siehe Bauanleitung), nicht an den anderen Elementen")),
    _t("Magnetloop (Rahmenantenne)"): (None, _t("am Abstimmkondensator (nicht an der Schleife)")),
    _t("J-Pole / Fuchsantenne"): (None, _t("am Strahler (siehe Bauanleitung)")),
    _t("Kurze Gummiantenne / Wendel (verkürzt)"): (None, ""),
    # ab 2027-01: weitere gängige Antennenarten (Quellen: konzepte/antennentypen-daten.md)
    _t("Delta-Loop, waagerecht gespeist (Basis, Ecke oder Spitze)"): (306.3, _t("rundherum am ganzen Umfang, Form beibehalten")),
    _t("Delta-Loop, senkrecht gespeist (¼ λ von der Spitze)"): (306.3, _t("rundherum am ganzen Umfang, Form beibehalten")),
    _t("Cubical Quad (Richtantenne, gespeistes Element)"): (306.3, _t("am gespeisten Element, den Reflektor zuerst nach Plan lassen")),
    _t("Windom / OCFD (außermittig gespeister Dipol)"): (None, _t("an BEIDEN Enden im gleichen Verhältnis")),
    _t("Faltdipol (Schleifendipol, etwa 280 Ω)"): (None, _t("an BEIDEN Enden")),
    _t("Zepp (endgespeiste Halbwelle mit Speiseleitung)"): (142.5, _t("am freien Drahtende")),
    _t("Slim Jim"): (None, _t("am Strahler (siehe Bauanleitung)")),
    _t("Sleeve-Dipol / Bazooka"): (None, _t("am Strahler, nicht an der Hülse")),
    _t("Discone (Breitband, Kegel und Scheibe)"): (None, ""),
    _t("Log-Periodic (LPDA, Breitband-Richtantenne)"): (None, ""),
    _t("Helix / Wendelantenne (Axialmodus)"): (None, ""),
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


UNSICHER = _t("Unsicher / weiß ich nicht")
WENDEL = _t("Kurze Gummiantenne / Wendel (verkürzt)")

DISCONE = _t("Discone (Breitband, Kegel und Scheibe)")
LPDA = _t("Log-Periodic (LPDA, Breitband-Richtantenne)")
HELIX = _t("Helix / Wendelantenne (Axialmodus)")


def _breitband(antenna, f_res, f_goal):
    """Breitbandantennen und Helix: kein Abgleich durch Kürzen. Erklärung mit den Maßen der Wunschfrequenz."""
    lam_cm = 29979.2458 / (f_goal / 1e6)
    if antenna == DISCONE:
        return [_t('Die Discone ist eine Breitbandantenne: Sie arbeitet nicht auf einer einzelnen Frequenz, sondern über einen sehr großen Bereich. Es gibt darum keine Resonanz, die du durch Kürzen verschieben würdest.'),
                _t('Die tiefste nutzbare Frequenz bestimmt die Kegellänge: eine Viertelwelle der tiefsten Frequenz. Soll {0} die tiefste Frequenz sein, ist der Kegel etwa {1} Zentimeter lang (an der Schräge gemessen), die Scheibe etwa 0,7-mal so breit ({2} Zentimeter). Der Kegelwinkel liegt meist zwischen 25 und 40 Grad.').format(fmt_freq(f_goal), num(lam_cm / 4, 0), num(lam_cm / 4 * 0.7, 0)),
                _t('Üblich ist SWR 1,5 oder besser über mehrere Oktaven. Steigt das SWR unterhalb einer Frequenz stark an, ist das die untere Grenze der Antenne: Nur ein längerer Kegel verschiebt sie nach unten.'),
                _t('Springt das SWR im ganzen Bereich wild, prüfe zuerst die Verbindungen: Mittelleiter an der Scheibe, Schirm am Kegel, alle Stäbe fest.')]
    if antenna == LPDA:
        return [_t('Die Log-Periodic ist eine Breitband-Richtantenne: Jedes Element arbeitet für einen Teil des Bereichs. Das längste Element ist etwa eine halbe Welle der tiefsten Frequenz, das kürzeste gehört zur höchsten. Darum kürzt du nichts für eine bestimmte Frequenz.'),
                _t('Das SWR sollte im ganzen Bereich ähnlich und niedrig sein. Ein einzelner hoher Abschnitt deutet auf einen Wackelkontakt, ein verbogenes Element oder eine falsche Speisung hin.'),
                _t('Auf Kurzwelle werden LPDAs meist für 200 Ω gebaut und über einen 4:1-Strombalun an 50 Ω angeschlossen. Fehlt er oder ist er falsch herum, sieht das SWR schlecht aus.'),
                _t('Außerhalb des Bereichs, für den die Elementlängen gebaut sind, steigt das SWR: Das ist normal und kein Fehler der Antenne.')]
    return [_t('Die Wendelantenne (Axialmodus) strahlt in Richtung ihrer Achse und ist zirkular polarisiert. Eine Windung ist etwa eine Wellenlänge lang: Für {0} sind das etwa {1} Zentimeter Umfang, die Windungen haben etwa 0,23 Wellenlängen Abstand ({2} Zentimeter) bei rund 13 Grad Steigung.').format(fmt_freq(f_goal), num(lam_cm, 0), num(lam_cm * 0.23, 0)),
            _t('Am Anschluss liegen etwa 100 bis 200 Ω an. Ohne Anpassung (oft ein Viertelwellen-Streifen zwischen Wendel und Reflektor) ist das SWR deshalb hoch: Das ist normal.'),
            _t('Das Reflektorblech oder -gitter am Fuß ist wichtig. Fehlt es oder ist es zu klein, ändern sich SWR und Gewinn stark.'),
            _t('Abgleichen durch Kürzen gibt es hier nicht: Zuerst Umfang der Windungen und Reflektor prüfen.')]


def watt_text(w):
    return _t('{0} Milliwatt').format(num(w * 1000, 0)) if w < 1 else _t('{0} Watt').format(num(w, 0 if w == int(w) else 1))


def power_text(gamma_abs, watts):
    lost = min(gamma_abs, 1.0) ** 2
    return (_t('Von deiner Sendeleistung kommen {0} Prozent wieder zurück. Sendest du mit {1}, gehen etwa {2} in die Antenne.').format(num(lost * 100), watt_text(watts), watt_text(watts * (1 - lost))))


def kind_help(f_goal_hz):
    """Woran erkennt man die Antennenart? Mit Viertelwellenlaenge der Wunschfrequenz."""
    cm = 7130.0 / (f_goal_hz / 1e6)
    return [
        _t('So findest du deine Antennenart heraus: Miss die Länge vom Anschluss bis zur Spitze. Für {0} wäre ein gerader Stab etwa {1} Zentimeter lang (eine Viertelwelle).').format(fmt_freq(f_goal_hz), num(cm)),
        _t("Ist deine Antenne etwa so lang und ein glatter Stab oder Draht, ist es ein gerader Stab "
        "(Groundplane oder Viertelwelle). Zwei gleich lange Drähte nach links und rechts sind ein Dipol."),
        _t('Ist sie deutlich kürzer (unter etwa {0} Zentimeter) oder steckt in einer Gummihülle, ist sie verkürzt. Innen ist ein Draht zu einer Spirale (Wendel) gewickelt. Dann wähle oben „Kurze Gummiantenne / Wendel“.').format(num(cm * 0.7, 0)),
        _t("Ändere die Länge nie, bevor du die Art kennst. Bei Gummiantennen kannst du nichts abschneiden: "
        "Die Länge steckt in der Spirale, und was weg ist, ist weg."),
    ]


def tuning(antenna, f_res, f_goal, length_m=None):
    """Konkreter Abgleich. length_m: vom Benutzer gemessene heutige Gesamtlaenge."""
    factor, where = ANTENNAS[antenna]
    short = f_res > f_goal  # Resonanz zu hoch: Antenne zu kurz
    pct = abs(f_res / f_goal - 1) * 100
    if antenna == UNSICHER:
        if pct < 0.4:
            return [_t("Die Resonanz sitzt praktisch genau dort, wo du sie haben willst. Du musst nichts ändern.")]
        return ([_t('Am besten arbeitet die Antenne zurzeit bei {0}, du möchtest {1}. Weil ich die Antennenart nicht kenne, gebe ich keinen Tipp zum Kürzen oder Verlängern.').format(fmt_freq(f_res), fmt_freq(f_goal))] + kind_help(f_goal))
    if antenna in (DISCONE, LPDA, HELIX):
        return _breitband(antenna, f_res, f_goal)
    if antenna == WENDEL:
        if pct < 0.4:
            return [_t("Die Resonanz sitzt praktisch genau dort, wo du sie haben willst. Du musst nichts ändern.")]
        return [_t('Am besten arbeitet die Antenne zurzeit bei {0}, du möchtest {1}.').format(fmt_freq(f_res), fmt_freq(f_goal)),
                _t("Diese Antenne ist verkürzt gebaut: Der Draht steckt als Spirale in der Gummihülle. "
                "Sie lässt sich nicht abgleichen. Bitte nichts abschneiden und nichts ansetzen."),
                _t("Liegt die Resonanz neben dem Band, ist es meist die falsche Antenne. Auf dem Schaft oder in der "
                "Beschreibung steht, für welches Band sie gebaut ist."),
                _t("Ein SWR von 1,5 bis 2 ist bei so kurzen Antennen normal. Mehr Reichweite bringt eher ein "
                "längerer gerader Stab mit einer Metallfläche als Gegengewicht.")]
    if pct < 0.4:
        return [_t("Die Resonanz (die tiefste Stelle der Kurve) sitzt praktisch genau dort, wo du sie haben willst. "
                "An der Länge musst du nichts ändern, also bitte nichts abschneiden.")]
    verb = _t("verlängern") if short else _t("kürzen")
    steps = [_t('Die Antenne ist zu {0}. Am besten arbeitet sie zurzeit bei {1}, du möchtest aber {2}. ').format(_t('kurz') if short else _t('lang'), fmt_freq(f_res), fmt_freq(f_goal))
             + (_t("Eine zu kurze Antenne schwingt auf einer zu hohen Frequenz.") if short
                else _t("Eine zu lange Antenne schwingt auf einer zu tiefen Frequenz."))]
    length = length_m or (factor / (f_res / 1e6) if factor else None)
    if length:
        delta = abs(length * f_res / f_goal - length) * 100
        basis = (_t("der Länge, die du eingetragen hast") if length_m
                 else _t("einer geschätzten Länge; genauer wird es, wenn du oben die heutige Länge einträgst"))
        if where in ("an BEIDEN Enden", _t("an BEIDEN Enden")):
            steps.append(_t('Rechnerisch auf jeder Seite um {0} Zentimeter {1} (berechnet mit {2}).').format(num(delta / 2), verb, basis))
        else:
            steps.append(_t('Rechnerisch {0} um {1} Zentimeter {2} (berechnet mit {3}).').format(where, num(delta), verb, basis))
        if short:
            steps.append(_t("Zum Verlängern ein Stück gleichen Draht oder ein Rohrstück ansetzen. "
                         "Wenn du die Antenne neu baust, schneide sie 5 Prozent länger zu, als die Rechnung sagt."))
        else:
            steps.append(_t("Erst nur die HÄLFTE davon wegnehmen oder umklappen, dann neu messen. "
                         "Abgeschnitten ist schnell, anstückeln ist mühsam."))
    elif antenna.startswith("CB"):
        steps.append(_t('Den Stab {0} – immer nur 2 bis 5 Millimeter, dann neu messen.').format(_t('weiter herausziehen') if short else _t('weiter hineinschieben')))
    else:
        steps.append(_t('Die Antenne um etwa {0} Prozent {1}. Immer in kleinen Schritten, dann neu messen.').format(num(pct), verb))
    steps.append(_t("Bevor du etwas änderst, drücke „Kurve merken“. Nach der nächsten Messung siehst du dann die "
                 "alte und die neue Kurve zusammen und erkennst, ob es besser geworden ist."))
    return steps


def diagnose(freqs, gamma, band, antenna):
    """Fehlersuche: erkennt auffaellige Messungen und erklaert Ursache und Abhilfe in einfachen Worten."""
    out = []
    s = core.swr(gamma)
    if len(s) < 8:
        return out
    if np.max(np.abs(gamma)) > 1.05:
        out.append(_t("Auffällig: Es kommt mehr Leistung zurück, als hineingeht. Das geht physikalisch nicht, "
                   "also stimmt die Messung nicht. Warum: Meist passt die Kalibrierung nicht zum Aufbau, "
                   "zum Beispiel weil danach ein anderes Kabel oder ein Adapter dazugekommen ist. "
                   "Abhilfe: Kalibriere neu, und zwar genau mit dem Kabel und den Adaptern, die du auch beim Messen benutzt."))
    d = np.diff(np.log(np.maximum(s, 1.0)))
    signs = np.sign(d[np.abs(d) > 0.01])
    turns = int(np.sum(signs[1:] != signs[:-1])) if len(signs) > 1 else 0
    span = float(np.log(np.maximum(s.max(), 1.0)) - np.log(np.maximum(s.min(), 1.0)))
    if turns >= 6 and span > 0.15:
        out.append(_t("Auffällig: Die Kurve ist sehr zackig. Warum: Eine echte Antenne hat eine glatte Kurve mit "
                   "einer Delle. Zacken entstehen durch einen wackelnden Stecker, ein bewegtes Kabel, "
                   "Funkstörungen in der Nähe oder eine Kalibrierung, die nicht zum Aufbau passt. "
                   "Abhilfe: Stecker festschrauben, Kabel ruhig legen, Hand und Körper von Antenne und Kabel fernhalten "
                   "und die Messung wiederholen. Bleibt es zackig, neu kalibrieren."))
    elif float(np.max(np.abs(np.diff(s)))) > 0.5 * float(np.median(s)) and float(np.median(s)) > 1.2:
        out.append(_t("Auffällig: Einzelne Punkte springen weit weg. Warum: Das ist meist ein kurzer Störer "
                   "(Sender in der Nähe) oder ein Wackelkontakt. Abhilfe: Messung wiederholen, andere Geräte "
                   "in der Nähe ausschalten."))
    if band:
        lo, hi = band
        i = core.beste_stelle(s)
        mid = (lo + hi) / 2
        if abs(freqs[i] - mid) / mid > 0.25 and s[i] < 3 and antenna != UNSICHER:
            out.append(_t("Auffällig: Die Antenne schwingt weit außerhalb deines Bandes. Warum: Wahrscheinlich ist "
                       "es eine Antenne für ein anderes Band, oder du hast das falsche Band angeklickt. "
                       "Abhilfe: Auf der Antenne oder in der Beschreibung nachsehen, für welches Band sie gedacht ist."))
    if not out and float(np.min(s)) > 3.0:
        out.append(_t("Das SWR bleibt überall hoch. Warum: Häufig steckt der Fehler im Aufbau und nicht in der Antenne. "
                   "Abhilfe in dieser Reihenfolge: 1. Stecker fest und an PORT 1? 2. Kabel prüfen "
                   "(Seite „Kabel prüfen“). 3. Neu kalibrieren. 4. Dann erst die Antenne verdächtigen "
                   "(Wasser im Kabel, Bruch, falsches Band)."))
    return out


def antenna_advice(freqs, gamma, band, antenna, watts, goal=None, length_m=None):
    """Liefert (Erklaerung, Liste der Schritte)."""
    s = core.swr(gamma)
    i = core.beste_stelle(s)
    lo, hi = band if band else (freqs[0], freqs[-1])
    goal = goal or ((lo + hi) / 2 if band else None)
    at = int(np.argmin(np.abs(freqs - goal))) if goal else i
    # DipStick #488: liegt das SWR am Ziel nur knapp (10 Prozent) ueber dem besten Wert, gewinnt keine Kuerzung oder
    # Verlaengerung etwas: die Kurve hat dort keine Delle, die Laenge ist nicht das Problem.
    flach = bool(goal) and at != i and float(s[at]) <= 1.1 * float(s[i])
    z = core.impedance(gamma[i])
    meaning = (_t('Bei {0} beträgt das Stehwellenverhältnis (SWR) {1}. ').format(fmt_freq(freqs[at]), core.swr_text(float(s[at])))
               + power_text(float(abs(gamma[at])), watts))
    if goal and not freqs[0] - 1e3 <= goal <= freqs[-1] + 1e3:
        meaning = (_t('{0} wurde nicht gemessen, dazu kann ich nichts sagen. Nächster gemessener Punkt: ').format(fmt_freq(goal))
                   + meaning)
    covered = not band or (freqs[0] <= lo + 1e3 and freqs[-1] >= hi - 1e3)

    if np.median(np.abs(gamma)) > 0.9 and s[i] > 8:
        return (meaning + _t(" Praktisch alles wird zurückgeschickt – so darfst du nicht senden."),
                [_t("Sind alle Stecker fest und richtig herum? Hängt die Antenne wirklich an PORT 1?"),
                 _t("Kabel auf Knicke, Quetschungen und lose Schirmung an den Steckern prüfen."),
                 _t("Links „Kabel prüfen“ wählen: Das zeigt, in welcher Entfernung der Bruch oder Kurzschluss liegt.")])
    if s.max() - s.min() < 0.3 and s.max() < 2.0 and (freqs[-1] - freqs[0]) / freqs[i] > 0.1:
        return (meaning + _t(" Verdächtig: Das SWR ist überall fast gleich. Eine echte Antenne hat eine Delle."),
                [_t("Hängt vielleicht noch der Dummyload dran?"),
                 _t("Ein nasses oder defektes Kabel schluckt das Signal und täuscht ein gutes SWR vor. "
                 "Mit „Kabel prüfen“ die Dämpfung ansehen.")])

    steps = []
    edge = i < 2 or i > len(s) - 3
    if edge or s[i] > 6:
        steps += [_t("Im gemessenen Bereich gibt es keine Stelle, an der die Antenne richtig schwingt. Klicke oben auf "
                  "„Frei“ und miss viel breiter, zum Beispiel von der halben bis zur doppelten Frequenz. Dann "
                  "siehst du, wo die Delle der Kurve wirklich liegt."),
                  _t("Passt die Antenne überhaupt zum gewählten Band?")]
    elif flach:
        if float(s[at]) > 2.0:
            steps.append(_t('Am Ziel {0} ist das SWR {1} und kaum besser als der beste Wert der Kurve. Die Kurve hat dort keine deutliche Delle, darum bringt Kürzen oder Verlängern nichts. Bei so einem SWR liegt es meist an der Anpassung: Speisepunkt, Gegengewicht (Radials), Kabel und Stecker prüfen.').format(fmt_freq(freqs[at]), core.swr_text(float(s[at]))))
        else:
            steps.append(_t("Das Ziel liegt auf der Delle der Kurve. An der Länge musst du nichts ändern."))
    elif goal:
        steps += tuning(antenna, float(freqs[i]), float(goal), length_m)

    if not edge and s[i] > 1.6 and s[i] <= 6:
        r = float(z.real)
        if r < 35:
            steps.append(_t('Auch in der Resonanz bleibt das SWR bei {0}, weil die Antenne mit {1} Ohm zu niederohmig ist (ideal sind 50 Ohm). An der Länge liegt das nicht. Bei Stab- und Vertikalantennen die Masse prüfen: guter Kontakt zum Blech oder genügend Radials (das sind die Gegengewichtsdrähte am Fuß). Einen Dipol höher hängen.').format(num(float(s[i]), 2), num(r)))
        elif r > 70:
            steps.append(_t('Auch in der Resonanz bleibt das SWR bei {0}, weil die Antenne mit {1} Ohm zu hochohmig ist (ideal sind 50 Ohm). Bei einer Groundplane die Radials (die Drähte am Fuß) schräg nach unten biegen. Bei einem Dipol die Höhe ändern oder die Enden nach unten neigen.').format(num(float(s[i]), 2), num(r)))
    in_band = (freqs >= lo - 1) & (freqs <= hi + 1)
    if band and not covered:
        steps.insert(0, _t('Achtung: Gemessen wurde nur {0} bis {1}, das Band reicht von {2} bis {3}. Über den Rest des Bandes kann ich nichts sagen.').format(fmt_freq(freqs[0]), fmt_freq(freqs[-1]), fmt_freq(lo), fmt_freq(hi)))
    elif band and in_band.any() and float(s[in_band].max()) <= 2.0:
        steps.insert(0, _t("Gute Nachricht: Du kannst im ganzen Band senden. Alles Weitere ist nur Feinschliff."))
    elif float(s[at]) <= 2.0:
        steps.insert(0, _t('Bei {0} kannst du senden. Nicht überall im Band ist das SWR so gut.').format(fmt_freq(freqs[at])))
    elif float(s[at]) > 3.0:
        steps.append(_t("Solange das SWR über 3 liegt, nicht mit voller Leistung senden. Zu viel zurückkommende "
                     "Leistung kann die Endstufe des Funkgeräts beschädigen."))
    steps += diagnose(freqs, gamma, band, antenna)
    steps.append(_t("Ändern sich die Werte, wenn du das Kabel anfasst oder verlegst? Dann läuft Strom außen am "
                 "Kabelschirm. Abhilfe schafft eine Mantelwellensperre am Speisepunkt, also dort, wo das Kabel an der "
                 "Antenne ankommt: einige Windungen des Kabels durch einen Ferritring."))
    return meaning, steps
