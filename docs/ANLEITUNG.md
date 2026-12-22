# Benutzen

## 1. Verbinden

Gerät einschalten, per USB anschließen, SimpleVNA PC starten. Links unten steht **„LiteVNA verbunden“**.

## 2. Kalibrieren

Ohne Kalibrierung sind die Werte nur grobe Anhaltspunkte. Seite **Kalibrieren** öffnen und den Schritten folgen:

| Schritt | An PORT 1 |
|---|---|
| 1 | OFFEN |
| 2 | KURZSCHLUSS |
| 3 | DUMMYLOAD (50 Ohm) |

Für Filter und Durchgang folgen zwei weitere Schritte mit PORT 2. Neu kalibrieren, wenn du Kabel oder
Adapter an den Anschlüssen wechselst.

![Kalibrieren](bilder/kalibrieren.png)

## 3. Antenne prüfen

Funkgerät abklemmen, Antennenkabel an PORT 1, Band anklicken, **Messen**. Rechts steht das Urteil und was du
tun kannst. Mit **Kurve merken** vergleichst du vorher und nachher.

![Antenne](bilder/antenne.png)

## 4. Kabel prüfen

Ein Ende an PORT 1, das andere offen lassen, Kabeltyp wählen, **Messen**. Die Länge stimmt nur mit dem
richtigen Kabeltyp.

![Kabel](bilder/kabel.png)

## 5. Filter und Durchgang

Eingang des Prüflings an PORT 1, Ausgang an PORT 2. Vorher mit beiden Anschlüssen kalibrieren.

**Hinweis zur Genauigkeit bei Durchgang, Filter und Drossel:** Das LiteVNA hat nur an PORT 1 einen Richtkoppler und misst S22 nicht. Deshalb kann es stehende Wellen zwischen Kabel und Prüfling nicht ganz herausrechnen. Bei wenig verlustbehafteten Kabeln kann die Dämpfung (S21) um einige Zehntel dB wellig sein, besonders wenn sich die Kabellänge ändert. Abhilfe: ein **6-dB-Dämpfungsglied** am Messkabel und Kabel nach der Kalibrierung nicht mehr bewegen. Auch die Wärme beeinflusst die Messung (Drift): das Gerät vorher kurz warmlaufen lassen.

## 6. Assistenten
Links auf „Assistenten“ klicken und das Thema wählen. Jeder Assistent erklärt, worum es geht, was du brauchst und wie du anschließt. Dann „Messen“: Du bekommst ein Urteil, die wichtigen Werte und was du tun kannst.

- Sperre, Verlust im Übertrager und Sperrkreis brauchen eine Kalibrierung mit PORT 2.
- Antennen: „Ins Antennen-Tagebuch“ speichert die Messung. Bei der nächsten Messung erscheint die alte Kurve zum Vergleich.
- „Bericht als PDF“ speichert Ergebnis, Werte und Diagramm.
- „♪ Abstimmen mit Piepton“ (auf „Antenne prüfen“ und in den Antennen-Assistenten): je höher der Ton,
  desto besser das SWR. Auf „Antenne prüfen“ zuerst das Band anklicken und, wenn du willst, die
  Wunschfrequenz eintragen; sonst wird in der Bandmitte gemessen. Der Ton kommt aus dem PC, also Lautsprecher an.

## 7. T2LT berechnen
Unter „Assistenten“ → „T2LT berechnen“ Frequenz, Kabel, Wickelrohr und Zuleitung eintragen. Alle Maße sind Startwerte: etwas länger schneiden, aufhängen wie später im Betrieb und mit dem Assistenten „T2LT“ abgleichen.

## 8. Feedback senden
Links unten auf **✉ Feedback senden** klicken, Art wählen, schreiben, **Senden**. Name und E-Mail sind
freiwillig; ohne E-Mail kann keine Antwort kommen. Ein Mailprogramm brauchst du nicht.

## Mehr

**Experte** bietet weitere Messgrößen und Marker, **Verstehen** erklärt die Begriffe. Jede Messseite hat oben
rechts **„Was passiert hier?“**.

*Die Bilder zeigen Beispieldaten.*
