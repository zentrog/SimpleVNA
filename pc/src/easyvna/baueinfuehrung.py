"""Bau-Assistent: Erklaerungen fuer Einsteiger. Was ist das, wofuer, gibt es Alternativen, woran entscheide ich?
Geschrieben fuer jemanden, der das Wort Balun zum ersten Mal hoert (etwa 14 Jahre, Funk-Neuling)."""

WELCHES_TEIL = (
    ("Dein Funkgerät oder Radio stört, du spürst HF am Mikrofon oder das SWR ändert sich, wenn du das Kabel anfasst?",
     "Dann läuft vermutlich Strom außen auf dem Kabelmantel. Dafür baust du eine Mantelwellensperre."),
    ("Deine Antenne ist ein einzelner Draht gegen Erde oder Gegengewicht (zum Beispiel ein langer Draht) mit hohem Widerstand, "
     "und das SWR ist trotz richtiger Länge schlecht?",
     "Dann kann ein Unun 4:1 oder 9:1 helfen. Er rechnet den hohen Widerstand auf die 50 Ω des Funkgeräts herunter. "
     "Für einen Dipol mit zwei Hälften, der nicht in der Mitte gespeist wird, brauchst du dagegen einen 4:1-Balun. "
     "Den baut dieser Assistent nicht."),
    ("Du willst einen einzigen Draht spannen, der auf mehreren Bändern geht, und nur ein Ende aufhängen?",
     "Dann ist die endgespeiste Halbwellenantenne (EFHW) mit 49:1 oder 64:1 Übertrager ein beliebter Bastelweg."),
    ("Ein Nachbar oder dein Fernseher wird gestört, wenn du sendest?",
     "Dann kann ein Tiefpass helfen, der die Oberwellen (doppelte, dreifache Frequenz) zurückhält."),
    ("Dein Empfänger wird von einem starken Sender auf einem anderen Band übertönt?",
     "Dann hilft ein Bandpass, der nur dein Band durchlässt."),
    ("Du weißt es nicht?",
     "Dann miss erst: Auf den Seiten 'Antenne prüfen' und 'Assistenten' sagt dir das Programm, was los ist. "
     "Bauen kannst du später. Viele dieser Teile kann man auch fertig kaufen."),
)

WOERTER = (
    ("Impedanz (Ohm, Ω)", "Wie stark sich ein Teil dem Wechselstrom entgegenstellt. Kabel und Funkgeräte sind meist auf 50 Ω gebaut."),
    ("SWR", "Zeigt, wie gut Antenne und Funkgerät zusammenpassen. 1,0 ist perfekt. Ab etwa 3 wird es für das Funkgerät kritisch."),
    ("dB (Dezibel)", "Ein Maß für 'wie viel leiser oder lauter'. Minus 3 dB heißt: nur noch die halbe Leistung kommt an."),
    ("Ferrit", "Ein Material aus gebranntem Eisenoxid, das Magnetfelder stark macht. Daraus sind die Ringe (Ringkerne)."),
    ("Windung", "Einmal das Kabel durch das Loch des Rings. Zähle immer die Kabel im Loch."),
    ("Balun", "Kommt von 'balanced-unbalanced'. Verbindet ein Kabel (unsymmetrisch) mit einer Antenne, die zwei gleiche Hälften hat (symmetrisch)."),
    ("Unun", "Kommt von 'unbalanced-unbalanced'. Verbindet zwei unsymmetrische Seiten und rechnet dabei den Widerstand um."),
    ("Mantelstrom", "Ein Teil des Funkstroms, der außen auf dem Koaxkabel zurückläuft, obwohl er nur innen laufen soll."),
    ("Wirkanteil und Blindanteil", "Die Impedanz hat zwei Teile. Der Wirkanteil ist der Teil, der Hochfrequenz in Wärme verwandelt (das bremst Mantelstrom). Der Blindanteil ist der Teil, der Energie kurz im Magnetfeld oder im elektrischen Feld zwischenspeichert und wieder abgibt. Ein Pluszeichen heißt: wirkt wie eine Spule. Ein Minuszeichen heißt: wirkt wie ein Kondensator."),
    ("Curie-Punkt", "Die Temperatur, ab der ein Ferrit seine magnetische Wirkung verliert. Er kühlt sich danach wieder ab, aber vorher kann dein Bauteil schon nichts mehr bremsen oder übertragen."),
    ("Sättigung", "Ein Ring kann nur ein begrenztes Magnetfeld aufnehmen, wie ein Schwamm, der voll ist. Ist er voll (zu viel Leistung auf zu kleinem Ring), wird er schlechter und heiß."),
    ("Selbstresonanz", "Eng liegende Windungen wirken auch wie ein kleiner Kondensator. Bei hoher Frequenz wird aus der Spule dadurch etwas anderes, und sie bremst nicht mehr. Deshalb sind mehr Windungen nicht immer besser."),
    ("Ruthroff", "Name einer bewährten Bauart für Ununs: Zwei oder drei Drähte werden zusammen (nebeneinander) auf den Ring gewickelt und am Ende so verbunden, wie es die Zeichnung zeigt."),
    ("C0G / NP0", "Eine Sorte Keramikkondensator, die ihren Wert auch bei Wärme und hoher Spannung behält. Für Filter beim Senden nimm nur diese, keine billigen Sorten (X7R, Y5V), und keine Elkos."),
    ("Band", "Ein Frequenzbereich, auf dem Funkamateure senden dürfen, zum Beispiel das 80-m-Band oder das 20-m-Band."),
    ("Oberwellen", "Unerwünschte Töne eines Senders bei der doppelten, dreifachen, ... Frequenz, vergleichbar mit einem schiefen Oberton in der Musik."),
)

# je Ziel (gleiche Reihenfolge wie baurezepte.ZIELE): Liste (Ueberschrift, Text)
EINFUEHRUNG = {
    0: (
        ("Was ist das?",
         "Dein Koaxkabel hat innen eine Ader und außen ein Geflecht, den Mantel. Das Funksignal soll nur innen laufen. "
         "Oft läuft aber ein Teil davon außen auf dem Mantel zurück. Das nennt man Mantelwellen oder Mantelstrom. "
         "Eine Mantelwellensperre ist ein Stück Kabel, das mehrmals durch einen Ferritring gewickelt ist. Der Strom innen "
         "(hin und zurück) merkt davon fast nichts. Der Strom außen läuft in eine Art Bremse und wird stark gebremst. "
         "Ein Strom-Balun 1:1 ist praktisch dasselbe Bauteil."),
        ("Wofür braucht man das?",
         "Weniger Störungen im Radio, im Fernseher und an der Lautsprecheranlage. Weniger Kribbeln am Mikrofon (HF im Shack). "
         "Die Antenne strahlt sauberer, und das SWR hängt nicht mehr davon ab, wie das Kabel liegt. Außerdem nimmt das Kabel "
         "weniger Störgeräusche aus dem Haus auf, und du hörst besser."),
        ("Gibt es Alternativen?",
         "Ja. Du kannst das Kabel zu einer Spule aufwickeln (Luftspule, etwa 8 bis 10 Windungen), das ist einfach, aber auf den "
         "tiefen Bändern schwächer. Du kannst Klappferrite auf das Kabel klemmen, das geht ohne Löten, wirkt aber meist weniger. "
         "Du kannst eine fertige Sperre kaufen. Und du kannst die Antenne so aufbauen, dass es gar nicht erst Mantelstrom gibt "
         "(zum Beispiel symmetrische Einspeisung, gute Gegengewichte)."),
        ("Woran entscheide ich?",
         "Faustregel: Verändert sich dein SWR, wenn du das Kabel anfasst oder anders legst, oder hörst du Störungen, dann "
         "gibt es vermutlich Mantelstrom. Der Assistent 'Mantelwellensperre testen' zeigt es dir mit dem Messgerät. "
         "Die Sperre gehört dorthin, wo das Kabel an die Antenne kommt, manchmal zusätzlich auch am Funkgerät. "
         "Wie viele Windungen und welcher Ring, das rechnet dir diese Seite aus."),
    ),
    1: (
        ("Was ist das?",
         "Ein Unun ist wie ein Getriebe am Fahrrad. Dein Funkgerät will 50 Ω sehen. Manche Antennen haben aber einen höheren "
         "Widerstand, zum Beispiel 200 Ω. Der Unun rechnet das um. Ein 4:1 macht aus 200 Ω etwa 50 Ω. "
         "Er besteht aus zwei Drähten, die zusammen auf einen Ferritring gewickelt sind (Ruthroff-Bauart)."),
        ("Wofür braucht man das?",
         "Für Antennen aus einem einzelnen Draht mit hohem Widerstand, zum Beispiel ein Langdraht gegen Erde oder "
         "Gegengewicht. Er hilft, dass das Funkgerät ein gutes SWR sieht. Für einen Off-Center-Dipol (zwei Hälften) "
         "brauchst du stattdessen einen 4:1-Balun, den baut dieser Assistent nicht."),
        ("Gibt es Alternativen?",
         "Ein Antennentuner passt den Widerstand elektrisch an, auch für viele Bänder. Du kannst die Antenne so schneiden, "
         "dass sie gleich passt. Ein Anpassglied (L-Glied) für ein einzelnes Band geht auch. Fertige Ununs kann man kaufen."),
        ("Woran entscheide ich?",
         "Miss deine Antenne zuerst. Auf 'Antenne prüfen' siehst du den Widerstand bei deinem Band. Liegt er bei etwa "
         "200 Ω, passt 4:1. Liegt er bei etwa 450 Ω, passt 9:1. Ist er schon bei 50 Ω, brauchst du keinen Unun. "
         "Wichtig: Ein Unun bremst keinen Mantelstrom. Setze dahinter eine Mantelwellensperre."),
    ),
    2: (
        ("Was ist das?",
         "Das ist ein Unun, der den Widerstand etwa um das Neunfache hochsetzt: aus 50 Ω auf der einen Seite werden etwa "
         "450 Ω auf der anderen. Er hat drei Drähte, die zusammen auf einen Ring gewickelt und hintereinander geschaltet sind."),
        ("Wofür braucht man das?",
         "Für Antennen aus einem einzelnen Draht mit sehr hohem Widerstand, zum Beispiel manche Langdrähte. Er wird "
         "oft für mehrere Bänder gleichzeitig benutzt."),
        ("Gibt es Alternativen?",
         "Ein Antennentuner, eine Antenne in passender Länge, ein 4:1 Unun (wenn der Widerstand nicht so hoch ist), "
         "ein L-Glied oder ein fertig gekauftes Teil."),
        ("Woran entscheide ich?",
         "Auch hier gilt: erst messen. Passt dein Widerstand zu 450 Ω, nimm 9:1. Liegt er bei 200 Ω, nimm 4:1. "
         "Der Unun ist keine Mantelwellensperre."),
    ),
    3: (
        ("Was ist das?",
         "EFHW heißt 'End Fed Half Wave', also eine Halbwellenantenne, die am Ende gespeist wird. Am Ende einer solchen "
         "Antenne ist der Widerstand riesig, etwa 2000 bis 5000 Ω. Der 49:1 Übertrager macht daraus etwa 50 Ω "
         "(49 mal 50 Ω sind 2450 Ω). Er hat eine kleine Wicklung zum Funkgerät und eine große zum Draht."),
        ("Wofür braucht man das?",
         "Eine einfache Drahtantenne für mehrere Bänder (zum Beispiel 80, 40, 20, 15 und 10 m), von der nur ein Ende "
         "aufgehängt wird. Praktisch für unterwegs und für kleine Gärten."),
        ("Gibt es Alternativen?",
         "Ein mittengespeister Dipol mit 1:1 Strom-Balun, ein Langdraht mit Tuner, eine Vertikalantenne, "
         "oder eine fertig gekaufte EFHW."),
        ("Woran entscheide ich?",
         "49:1 ist der übliche Wert. 64:1 wählt man manchmal, wenn die Antenne höher hängt oder der Widerstand dort größer "
         "ist. Genau weiß man es nur durch Messen. Achtung: Am Draht entsteht hohe Spannung (Hunderte Volt, bei 100 W kurzzeitig bis etwa 700 Volt). Das kann Verbrennungen machen. "
         "Draht nicht anfassen, solange gesendet wird. Dazu gehört eine Mantelwellensperre am Kabel."),
    ),
    4: (
        ("Was ist das?",
         "Wie der 49:1, nur etwas stärker übersetzt (64 mal 50 Ω sind 3200 Ω). Eine kleine Wicklung zum Funkgerät, "
         "eine größere zum Draht."),
        ("Wofür braucht man das?",
         "Für dieselbe Antenne wie beim 49:1: ein langer Draht, am Ende gespeist, für mehrere Bänder."),
        ("Gibt es Alternativen?",
         "Der 49:1, ein Tuner am Draht, ein Dipol mit Balun oder eine gekaufte EFHW."),
        ("Woran entscheide ich?",
         "Probiere beide, wenn du kannst. Der Unterschied liegt vor allem beim SWR auf einzelnen Bändern. "
         "Messen entscheidet. Hohe Spannung am Draht beachten."),
    ),
    5: (
        ("Was ist das?",
         "Ein Tiefpass ist wie ein Sieb: tiefe Frequenzen laufen durch, hohe werden aufgehalten. Er besteht aus Spulen und "
         "Kondensatoren, die abwechselnd hintereinander geschaltet sind, wie die Sprossen einer Leiter."),
        ("Wofür braucht man das?",
         "Jeder Sender erzeugt neben seiner Hauptfrequenz auch Oberwellen. Die können das Fernsehen, das Radio oder andere "
         "Funkdienste stören. Der Tiefpass hinter dem Sender hält sie zurück."),
        ("Gibt es Alternativen?",
         "Gute Geräte haben solche Filter schon eingebaut. Du kannst ein fertiges Oberwellenfilter kaufen. "
         "Manche Antennentuner dämpfen auch. Eine gut angepasste Antenne erzeugt weniger Störungen."),
        ("Woran entscheide ich?",
         "Störst du Nachbarn oder wirst du gestört, wenn du sendest? Dann ist ein Tiefpass sinnvoll. "
         "Die Grenzfrequenz wählst du knapp über deinem höchsten Band, damit dein Signal durchkommt und die Oberwellen "
         "nicht. Mit dem Messgerät kannst du die Dämpfung der Oberwellen prüfen."),
    ),
    6: (
        ("Was ist das?",
         "Ein Bandpass lässt nur ein bestimmtes Band durch, so wie ein Radiosender, der auf eine Frequenz eingestellt ist. "
         "Alles darüber und darunter wird gedämpft."),
        ("Wofür braucht man das?",
         "Um den Empfänger vor einem starken Sender auf einem anderen Band zu schützen, oder wenn zwei Geräte "
         "gleichzeitig nah beieinander auf verschiedenen Bändern arbeiten."),
        ("Gibt es Alternativen?",
         "Ein Gerät mit guten Eingangsfiltern, ein Preselektor (einstellbares Filter), ein Tuner oder ein fertig "
         "gekauftes Bandfilter."),
        ("Woran entscheide ich?",
         "Schmale Bandpässe sind selbst gebaut schwierig, denn die Bauteile müssen sehr genau stimmen. Je breiter das "
         "Band, desto leichter. Messen ist Pflicht."),
    ),
}
