"""Lange Erklaerungen fuer Einsteiger: je Seite, Grundlagen und Woerterbuch."""
from .i18n import _t

PAGE = {
    "antenne": (
        _t("Du willst wissen, ob dein Funkgerät die Leistung auch wirklich in die Antenne bekommt. Das Messgerät "
        "schickt dafür ein sehr schwaches Signal durch das Kabel zur Antenne und hört, wie viel davon "
        "zurückkommt. Das macht es nacheinander auf vielen Frequenzen rund um dein Band.\n\n"
        "Im Diagramm läuft die Frequenz von links nach rechts. Die grün hinterlegte Fläche ist dein Band. Die "
        "Kurve ist das SWR: je tiefer, desto besser. Die gestrichelte Linie bei 2 ist die Grenze, unter der du "
        "sorglos senden kannst.\n\n"
        "So gehst du vor: Antenne vom Funkgerät abziehen (Funkgerät aus), Antennenkabel an PORT 1, Band anklicken, Antennenart wählen, "
        "messen. Rechts steht dann, was du tun kannst. Wenn du etwas an der Antenne änderst, drücke vorher "
        "„Kurve merken“. So siehst du die alte und die neue Messung übereinander.\n\n"
        "„Alle Bänder prüfen“ misst nacheinander jedes Band und sagt dir, auf welchen die Antenne zu gebrauchen "
        "ist. Das ist praktisch, wenn du eine unbekannte Antenne in die Hand bekommst.")),
    "kabel": (
        _t("Ein Signal braucht Zeit, um durch ein Kabel zu laufen. Am offenen oder kurzgeschlossenen Ende wird es "
        "zurückgeworfen wie ein Echo. Aus der Laufzeit des Echos rechnet das Programm die Entfernung aus.\n\n"
        "So findest du heraus, wie lang ein Kabel auf der Rolle ist, oder wo in einem verlegten Kabel der Fehler "
        "sitzt. Dafür muss das Programm wissen, wie schnell das Signal in deinem Kabel läuft. Das beschreibt der "
        "Verkürzungsfaktor: 0,66 bedeutet 66 Prozent der Lichtgeschwindigkeit. Wähle den passenden Kabeltyp; "
        "der Wert steht auch im Datenblatt des Kabels.\n\n"
        "Die Dämpfung sagt, wie viel Leistung das Kabel verschluckt. 3 Dezibel Dämpfung bedeuten: Am Ende kommt "
        "nur noch die Hälfte an.")),
    "filter": (
        _t("Hier misst du Dinge, durch die ein Signal hindurch soll: Filter, Dämpfungsglieder, Mantelwellensperren, "
        "Kabel oder Verstärker (nur mit vorgeschaltetem Dämpfungsglied, sonst kann das Messgerät Schaden "
        "nehmen).\n\nDas Messgerät schickt aus PORT 1 ein Signal hinein und misst, was an PORT 2 wieder "
        "herauskommt. 0 Dezibel heißt, alles kommt durch. Je weiter die Kurve nach unten geht, desto stärker "
        "wird dort gesperrt.\n\nDamit die Werte stimmen, muss vorher mit PORT 2 kalibriert worden sein.")),
    "experte": (
        _t("Hier hast du alle Messgrößen. Stelle oben den Frequenzbereich ein, drücke „Messen“ und wähle über jedem "
        "Diagramm, was es zeigen soll. Ein Klick ins Diagramm setzt den gewählten Marker; rechts stehen dann "
        "alle Werte an dieser Stelle. Der Knopf „?“ erklärt die jeweilige Größe.\n\n"
        "Messpunkte: Mehr Punkte zeigen feinere Einzelheiten, dauern aber länger. Mittelung: mehrmals messen und "
        "den Durchschnitt bilden macht verrauschte Kurven ruhiger; „verwerfen“ lässt die größten Ausreißer weg.\n\n"
        "Referenz: die aktuelle Kurve festhalten oder eine gespeicherte Datei dazuladen, um zu vergleichen.")),
    "kalibrieren": (
        _t("Jedes Kabel und jeder Stecker verändert das Signal ein wenig. Damit das Messgerät nur deine Antenne "
        "misst und nicht den Weg dorthin, zeigst du ihm vorher bekannte Fälle: ein offenes Ende, einen "
        "Kurzschluss und einen Abschlusswiderstand mit 50 Ohm (Dummyload). Aus den Abweichungen rechnet das "
        "Programm heraus, was die Stecker und Kabel verfälschen.\n\nWichtig: Die Teile dort anschrauben, wo du "
        "später den Prüfling anschraubst. Das Ergebnis wird gespeichert und beim nächsten Start wieder benutzt.\n\n"
        "Unten auf der Seite wählst du das Kalibrierset. „Das mitgelieferte Set“ nimmt ideale Teile an und passt für "
        "Kurzwelle. Hast du ein Set mit Datenblatt (zum Beispiel von Zeenko), wähle es dort aus, dann rechnet das "
        "Programm mit den genauen Werten deiner Teile. Beim Wechsel wird alles neu verrechnet, neu messen musst du nicht. "
        "Das gilt, wenn das Programm selbst kalibriert (LiteVNA 64), nicht beim NanoVNA-H4.")),
}

BASICS = [
    (_t("Was ist das SWR?"),
     _t("Dein Funkgerät schickt Leistung über das Kabel zur Antenne. Passt die Antenne nicht dazu, kommt ein Teil "
     "davon zurück, läuft wieder ins Funkgerät und wird dort zu Wärme. Das Stehwellenverhältnis (SWR) sagt, wie "
     "schlecht es passt.\n\nSWR 1,0: nichts kommt zurück, das ist ideal.\nSWR 1,5: 4 Prozent kommen zurück, sehr gut.\n"
     "SWR 2,0: 11 Prozent kommen zurück, in Ordnung.\nSWR 3,0: 25 Prozent kommen zurück, nur mit Antennentuner.\n"
     "SWR über 5: etwas ist kaputt oder völlig falsch.")),
    (_t("Was ist Resonanz?"),
     _t("Jede Antenne hat eine Frequenz, auf der sie von selbst am besten schwingt, so wie eine Gitarrensaite einen "
     "Ton hat. Im Diagramm ist das die tiefste Stelle der SWR-Kurve.\n\nLiegt diese Delle links von deinem Band, "
     "also bei zu niedriger Frequenz, ist die Antenne zu lang. Liegt sie rechts davon, ist sie zu kurz.\n\n"
     "Merke: Lange Saite, tiefer Ton. Lange Antenne, tiefe Frequenz.")),
    (_t("Wie gleiche ich eine Antenne ab?"),
     _t("1. Die Antenne so aufbauen, wie sie später bleiben soll: gleicher Ort, gleiche Höhe.\n2. Messen und die "
     "Delle suchen.\n3. „Kurve merken“ drücken.\n4. Die Länge ein kleines Stück ändern, bei Drahtantennen zunächst "
     "nur umklappen statt abschneiden.\n5. Wieder messen und vergleichen.\n6. Wiederholen, bis die Delle mitten in "
     "deinem Band liegt.\n\nBleibt die Delle zwar an der richtigen Stelle, aber nicht tief genug, liegt es nicht "
     "an der Länge. Dann helfen eine bessere Masse, Radials, mehr Höhe oder ein Anpassglied.")),
    (_t("Warum muss ich kalibrieren?"),
     _t("Stecker und Kabel verfälschen die Messung. Beim Kalibrieren zeigst du dem Gerät ein offenes Ende, einen "
     "Kurzschluss und 50 Ohm. Daraus rechnet es alles davor heraus.\n\nKalibriere immer dort, wo du danach misst. "
     "Benutzt du ein Messkabel, dann am Ende dieses Kabels. Danach Kabel und Adapter nicht mehr tauschen.")),
    (_t("Mein Gerät wird nicht gefunden. Was tun?"),
     _t("Das passiert öfter und liegt meistens an einer Kleinigkeit. Der Reihe nach prüfen:\n"
     "1. Gerät einschalten, per USB anschließen. Manche Kabel laden nur und übertragen keine Daten. Ein anderes Kabel probieren.\n"
     "2. Am Gerät muss die Verbindung auf USB stehen. Beim LiteVNA mit Hersteller-Firmware: CONFIG, EXPERT SETTINGS, "
     "CONNECTION, dort USB wählen (nicht die serielle Schnittstelle, auch UART genannt). Das war bei der Firmware 1.3.07 voreingestellt, "
     "bis es umgestellt wurde.\n"
     "3. Andere Messprogramme schließen (zum Beispiel NanoVNA-App oder ZeenkoVNA). Nur ein Programm darf den Anschluss benutzen.\n"
     "4. Unter Linux: Der Benutzer braucht Zugriff auf den Anschluss. Das .deb-Paket richtet das ein; danach einmal "
     "ab- und anmelden oder neu starten. Unter Windows hilft manchmal ein anderer USB-Anschluss direkt am Rechner.\n"
     "5. Gerät aus- und wieder einschalten, Kabel neu stecken, in SimpleVNA „Verbinden“ drücken.\n\n"
     "Hilft das alles nichts, dann „Feedback senden“: Die Meldung „Kein VNA gefunden“ listet die gefundenen USB-Geräte, "
     "das hilft bei der Suche.")),
    (_t("Sicherheit beim Messen"),
     _t("Ist die Antenne noch am Funkgerät, dann zuerst das Antennenkabel vom Funkgerät abziehen und das Funkgerät "
     "AUSSCHALTEN (am besten Akku oder Netzteil ab), damit es nicht senden kann. Niemals senden, während das "
     "Messgerät angeschlossen ist: Die Sendeleistung zerstört es sofort.\nAntennen können sich statisch aufladen. Vor dem Anstecken den Innenleiter kurz gegen den "
     "äußeren Schirm überbrücken.\nAbstand zu Stromleitungen halten und nie bei Gewitter arbeiten.\nIn der Nähe "
     "starker Sender nicht messen.")),
    (_t("Kabel und Dämpfung"),
     _t("Jedes Kabel verschluckt Leistung, umso mehr, je länger es ist und je höher die Frequenz. Ein langes dünnes "
     "Kabel lässt das SWR am Funkgerät besser aussehen, als die Antenne wirklich ist. Ab 2 Meter und 70 Zentimeter "
     "Wellenlänge lohnt sich ein dickes, verlustarmes Kabel.")),
    (_t("Mantelwellen"),
     _t("Strom soll im Kabel innen laufen. Läuft er außen auf dem Schirm, wird das Kabel selbst zur Antenne. Das "
     "stört den Empfang und die Messung ändert sich, sobald du das Kabel anfasst. Abhilfe: eine Mantelwellensperre "
     "direkt an der Antenne, zum Beispiel einige Windungen Kabel durch einen Ferritring.")),
    (_t("Firmware: was ist das, und welche gehört in mein Gerät?"),
     _t("Die Firmware ist das Programm im Messgerät selbst. Sie bestimmt die Menüs am Gerät und was es allein kann. "
     "SimpleVNA PC misst mit dem Gerät, egal welche Firmware darauf läuft.\n\nFür den LiteVNA 64 gibt es drei Sorten: "
     "die Original-Firmware des Herstellers (Zeenko), die deutsche SimpleVNA-Firmware mit einfachen Menüs und die DipStick-Firmware "
     "der Gemeinschaft. Unter „Firmware & Updates“ siehst du alle Fassungen in der Firmware-Bibliothek und kannst jederzeit wechseln.\n\n"
     "Vor jedem Wechsel sichert das Programm die laufende Firmware, wenn es die SimpleVNA-Firmware ist. So kommst du immer zurück. "
     "Läuft die Original-Firmware, kann das Programm sie nicht aus dem Gerät lesen. Dann brauchst du die Original-Datei, "
     "die du in der Bibliothek ablegst. Fremde Firmware ist nicht von uns und wird immer als fremd gekennzeichnet. "
     "Während des Schreibens nichts abziehen und nicht ausschalten.")),
    (_t("Gerät am PC einstellen"),
     _t("Beim LiteVNA 64 mit SimpleVNA-Firmware kannst du die Einstellungen des Geräts bequem am PC ändern: Farben, Helligkeit, "
     "Energiesparen und mehr. Diese Seite siehst du nur, wenn ein passendes Gerät angeschlossen ist. Der „Eigene Bereich“ ist ein Frequenzbereich, "
     "den du selbst festlegst und am Gerät wie ein Band wählen kannst. Die Knöpfe unter „Experten“ löschen Daten im Gerät und "
     "lassen sich nicht rückgängig machen. Die Firmware bleibt dabei erhalten.")),
    (_t("Was messen die neuen Assistenten?"),
     _t("Drossel oder Spule: Sie soll hohe Frequenzen sperren. Der Assistent zeigt in Dezibel, wie stark, und rechnet die "
     "Induktivität aus. Oberhalb ihrer Eigenresonanz wirkt jede Spule nicht mehr wie eine Spule.\n"
     "Speiseleitung herausrechnen: Du misst am Gerät, aber die Antenne hängt am Ende eines Kabels. Das Programm rechnet "
     "Kabel und Verlust heraus und zeigt, was die Antenne selbst macht.\n"
     "Dämpfungsglied und Antennenweiche: Dämpfung und Durchlass in dB, bei der Weiche getrennt für die Bänder, die durchgehen "
     "oder gesperrt werden sollen.\n"
     "Quarz: Er hat zwei dicht beieinander liegende Resonanzen, die Serien- und die Parallelresonanz. Aus ihnen schätzt das Programm "
     "Verlustwiderstand, Güte und die Ersatzwerte.")),
    (_t("Wörterbuch"),
     _t("Frequenz: wie oft das Signal pro Sekunde schwingt. 1 Megahertz (MHz) sind eine Million Schwingungen.\n"
     "Band: ein Frequenzbereich, der für einen Zweck freigegeben ist. „80 m“ nennt die Wellenlänge.\n"
     "Ohm (Ω): Einheit für Widerstand. Funkgeräte und Kabel sind auf 50 Ohm gebaut.\n"
     "Impedanz: Widerstand für Wechselstrom, mit Wirkanteil (R) und Blindanteil (X).\n"
     "Dezibel (dB): Vergleichsmaß. 3 dB sind der Faktor 2, 10 dB der Faktor 10 bei der Leistung.\n"
     "PORT 1: der Anschluss, der sendet und das Echo misst. PORT 2: der Anschluss, der nur empfängt.\n"
     "S11: fachlich für „was an PORT 1 zurückkommt“. S21: „was von PORT 1 an PORT 2 ankommt“.\n"
     "Sweep: ein Messdurchlauf über viele Frequenzen.\nMarker: eine Lesemarke im Diagramm.\n"
     "Referenz: eine festgehaltene Kurve zum Vergleichen.\n"
     "Dummyload: ein Abschlusswiderstand mit 50 Ohm, der alles schluckt und nichts abstrahlt.\n"
     "Rückflussdämpfung (RL): wie stark das Echo geschwächt ist, in dB. Je größer, desto besser. Dasselbe wie das SWR, nur anders geschrieben.\n"
     "Firmware: das Programm im Messgerät. Bootloader: der kleine Teil im Gerät, der neue Firmware annimmt.\n"
     "Eigenresonanz: die Frequenz, ab der eine Spule wie ein Kondensator wirkt.\n"
     "Diplexer (Antennenweiche): trennt zwei Frequenzbereiche auf einer Leitung.")),
]
