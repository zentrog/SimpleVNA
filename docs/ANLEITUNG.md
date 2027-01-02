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

**Kalibrierset wählen (für Fortgeschrittene):** Unten auf der Seite **Kalibrieren** gibt es die Auswahl **Kalibrierset**.
Normalerweise bleibt sie auf „Das mitgelieferte Set (ideale Werte)“, das passt für Kurzwelle und die meisten Fälle. Hast du ein
Kalibrierset mit Datenblatt, wählst du es dort aus (zum Beispiel die Kits von Zeenko: ZKVC06, ZKVC09, ZKBC08S, Buchse oder
Stecker). Das Programm rechnet dann mit den genauen Werten der Teile, zum Beispiel Streukapazität des offenen Endes,
Induktivität des Kurzschlusses, Laufzeit und Verlust. Das lohnt sich vor allem bei hohen Frequenzen. Wechselst du das Set, werden
schon gemessene Kalibrierwerte neu verrechnet, du musst nicht neu kalibrieren. Die Werte stammen aus den veröffentlichten
Datenblättern von Zeenko (zeenko.tech). Eigene Werte trägst du über **Eigene Werte der Kalibrierteile** ein.
Die Auswahl gibt es nur, wenn SimpleVNA selbst kalibriert (zum Beispiel LiteVNA 64). Geräte, die im Gerät kalibrieren (zum Beispiel
NanoVNA-H4), rechnen mit ihren eigenen Werten, dort fehlt die Auswahl.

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

Weitere Assistenten für Bauteile und Filter:
- **Drossel oder Spule in Reihe prüfen:** Frequenz eintragen, Teil zwischen PORT 1 und PORT 2: du bekommst Sperrung in dB, Induktivität und die Eigenresonanz.
- **Speiseleitung herausrechnen:** Antenne am Kabelende statt am Gerät messen. Kabeltyp und Länge wählen, Frequenz eintragen: du bekommst SWR und Impedanz der Antenne selbst.
- **Dämpfungsglied prüfen** und **Antennenweiche**: Dämpfung und Durchlass in dB, bei der Weiche Durchlass- und Sperrbereiche.
- **Quarz prüfen:** Serien- und Parallelresonanz, Verlustwiderstand und Güte als Schätzwerte.

## 7. T2LT berechnen
Unter „Assistenten“ → „T2LT berechnen“ Frequenz, Kabel, Wickelrohr und Zuleitung eintragen. Alle Maße sind Startwerte: etwas länger schneiden, aufhängen wie später im Betrieb und mit dem Assistenten „T2LT“ abgleichen.

## 7a. Delta-Loop berechnen
Unter „Assistenten“ → „Delta-Loop berechnen“ Frequenz, Form des Dreiecks und Speisepunkt wählen. Du bekommst Umfang, Seitenlängen, Speisepunkt, Polarisation, den zu erwartenden Widerstand und das Viertelwellen-Stück 75-Ω-Kabel für die Anpassung an 50 Ω. Die Seite erklärt vorher die Grundlagen. Die Maße sind Startwerte: mit 5 Prozent Reserve zuschneiden und mit dem Assistenten „Delta-Loop“ am Speisepunkt abgleichen. Ohne Anpassung ist ein SWR von 2 bis 2,7 bei dieser Antenne normal.

## 8. Feedback senden
Links unten auf **✉ Feedback senden** klicken, Art wählen, schreiben, **Senden**. Name und E-Mail sind
freiwillig; ohne E-Mail kann keine Antwort kommen. Ein Mailprogramm brauchst du nicht.

## 9. Gerät einstellen (LiteVNA 64 mit SimpleVNA-Firmware)
Links unter **Einstellungen → Gerät einstellen**. Die Seite erscheint nur, wenn ein passendes Gerät verbunden ist. Nach einer Warnung kannst du Farbschema, Helligkeit, Energie, Bildschirm, Jog-Rad, Bezugswiderstand, ITU-Region und die Schreibweise der Rückflussdämpfung am PC einstellen, die Uhr auf PC-Zeit stellen und den **Eigenen Bereich** des Geräts festlegen. Im Kasten „SD-Karte im Gerät“ räumst du auf (nur Bilder und Messdateien), siehst die Kalibrierungen und sicherst die Firmware. „Experten: unwiderruflich“ formatiert die Karte oder löscht Einstellungen und Kalibrierungen im Gerät. Die Firmware bleibt dabei, es ist kein Zurücksetzen auf den Kaufzustand.

## 10. Firmware wechseln
Unter **Firmware & Updates** zeigt die Firmware-Bibliothek alle Fassungen: SimpleVNA (online und mitgeliefert), DipStick (nach „DipStick-Fassungen suchen“) und deine eigenen Dateien. Zeile markieren, **Markierte Firmware aufspielen**. Vorher sichert das Programm die Firmware, die gerade im Gerät läuft, in die Bibliothek (bei SimpleVNA ab V2.0), so kommst du jederzeit zurück. Fremde Firmware wird immer als solche gekennzeichnet. Nur für den LiteVNA 64.

## Mehr

**Experte** bietet weitere Messgrößen und Marker, **Verstehen** erklärt die Begriffe. Jede Messseite hat oben
rechts **„Was passiert hier?“**.

*Die Bilder zeigen Beispieldaten.*
