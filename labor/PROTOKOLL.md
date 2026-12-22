# Labor: RAM, SD-Karte, 64-Bit (nur lokal, nicht veröffentlicht)

Zweige: `labor/sd-ram` (RAM, SD), `labor/freq64` (64-Bit-Frequenz). Gerät: LiteVNA 64, 192 MHz, 16-GB-Karte.
Alle Messungen auf dem echten Gerät, 22.12.2026. Nach jedem Versuch wurde der Lite auf `V19ghz2-DE` zurückgesetzt, die Kalibrierung blieb erhalten.

## 1. SD-Lesen und Flash/RAM im Vergleich (sdbench)
| | Zeit |
|---|---|
| SD 1 Sektor | 1,53 ms |
| SD 16 Sektoren einzeln | 24,6 ms (330 KB/s) |
| Flash 8 KB lesen | 0,39 ms |
| RAM 8 KB lesen | 0,31 ms |

## 2. Kosinustabelle (8 KB) in den Flash
RAM 84 952 → 76 952 Byte, **aber Messung 32 s statt 4,2 s** und Rauschen 0,14 statt 0,0004. Verworfen. Daten, die die Messung ständig liest, müssen im RAM bleiben.

## 3. RAM gewonnen (gleiche Messzeit, gleiches Rauschen)
- Zeichenband (`spi_buffer`, 10 KB) liegt jetzt im Messpuffer `adc_buf` (Offset 2048); `FILE_SCRATCH` nach Offset 12288. Es wird nie gleichzeitig gemessen und gezeichnet.
- Kosinustabelle nur halbe Periode (`cos_h[1001]`, 4 KB gespart).
- RAM-Belegung vorher 84 952, nachher 70 720 Byte (14 232 Byte frei). Benchmark 1–30 MHz/201 P 4,23 s, 100–1000 MHz/401 P 5,9 s, unverändert.
- Getestet: Bildschirm, `shot`, `s1p`, `sdsave`, `sdload`, `sdls`, `calinfo`.

## 4. 64-Bit-Frequenz (`labor/freq64`)
- `freq_t` = `uint64_t`, `FREQUENCY_MAX` = 6,3 GHz, Modell `dt_freq_t` (nur mit `-DDT_FREQ64`, H4 bleibt 32 Bit).
- Einstellungen (`config2`) und gespeicherte Ergebnisse (Messwertspeicher) bleiben lesbar: im Flash bleibt die 32-Bit-Anordnung, die Bits ab 32 stehen zusätzlich dahinter.
- Kalibrierungen (Magic `DTL3`/`BRC2`) und Bandsätze werden neu angelegt: **einmal neu kalibrieren**.
- Breiter Kalibrierbereich "1-6,3 GHz". Keine neuen Bänder.
- Geprüft mit Konsolenbefehl `lsweep`: 430–440 MHz, 2,3–2,5 GHz, 5,7–5,9 GHz, 4,2–4,4 GHz (über die 4,29-GHz-Grenze, Werte plausibel), 6,0–7,0 GHz wird auf 6,3 GHz begrenzt.
- RAM +160 Byte.

> **Korrektur:** Die Auslieferung läuft schon mit Teiler /2 = **24 MHz** (SD und Anzeige). Die Zeilen "/4" in 5 und 6 sind
> langsamer als die Auslieferung. Maßgeblich für den Vergleich: Lesen 24,6 ms (Auslieferung) → 6,5 ms (3,8x);
> Schreiben ca. 106 ms (CMD24, /2) → 11,6 ms (ca. 9x).

## 5. SD-Lesen schneller
8 KB (16 Sektoren), Prüfsummen identisch:
| Variante | Zeit |
|---|---|
| Einzelsektor, Byte-Schleife (bisher) | 27,8 ms |
| enge Schleife | 25,1 ms |
| CMD18 | 11,4 ms |
| CMD18 + enge Schleife | 8,6 ms |
| + Teiler /2 (24 MHz) | 6,5 ms (3,8x) |

## 6. SD-Schreiben schneller
Letzte 64 Sektoren des Datenbereichs (Cluster vorher als frei geprüft), zurückgelesen, **0 falsche Bytes**:
| Variante | 8 KB |
|---|---|
| CMD24 je Sektor (bisher) | 111,6 ms (73 KB/s) |
| enge Schleife | 109,3 ms |
| CMD25 | 16,6 ms |
| CMD25 + enge Schleife | 14,4 ms |
| CMD25 + ACMD23 | 14,4 ms (kein Gewinn) |
| + Teiler /2 | 11,6 ms (9,6x) |

## 7. Echter CPU-Takt (Konsolenbefehl `takt`)
Zählt DWT-Zyklen über 2 Sekunden der 32-kHz-Uhrenquarz (RTC), also unabhängig vom CPU-Takt:
**383 974 057 Zyklen in 2 s = 191,987 MHz** (zweite Messung 191,987 MHz), `lv_mult` 4. Abweichung 0,007 % = Quarztoleranz.
Die Firmware läuft also real mit 192 MHz (nicht 48 MHz).

## 8. Kosinustabelle nur ein Viertel (501 Werte, 2 KB)
Gespiegelt über zwei Faltungen. RAM 68 720 Byte (16 232 Byte frei gegenüber 84 952). Messzeit unverändert (1–30 MHz 4,22 s, 100–1000 MHz 5,9 s, Rauschen 0,0006/0,025/0,032).

## 9. Anzeige-SPI mit 48 MHz (APB2 96 MHz)
`main.c`: APB2 /2 (96 MHz), ADC-Teiler /4 (ADC bleibt 24 MHz). `lcd.c`: Anzeige-Teiler /2 = 48 MHz, Karte (`spi_speed(2)`) und Touch (`spi_speed(1)`) behalten 24 MHz/750 kHz; `select_()` der SD stellt ihren Takt bei jedem Zugriff ein.
- Vollbild füllen: **102,4 ms → 59,2 ms** (`spitest`).
- Messung unverändert (Benchmark 4,22 s / 5,9 s / 5,9 s, Rauschen im üblichen Bereich), CPU-Takt 191,987 MHz.
- Andreas sah auf dem Gerät ein sauberes Vollbild ohne Fehler, Touch funktioniert.
- SD: `shot` (BMP 307 266 Byte, CRC gelesen), `s1p`, `sdsave`, `sdload` laufen. Ohne das Umstellen in `select_()` schlug `shot` mit SD-Fehler fehl (Karte bekam 48 MHz).

## 10. Kürzere Einschwingzeit des Tiefband-Synthesizers (6 ms → 3,5 ms, `SETTLE_LOW_US`)
- Messzeit: 1–30 MHz/201 P **4,2 s → 3,5 s (-17 %)**, 100–1000 MHz/401 P 5,9 s → 5,5 s (-7 %). 100–6000 MHz ebenfalls 5,9 → 5,5 s.
- Genauigkeit: 1–30 MHz (offen, |S11| ≈ 0,995) mittlere Abweichung gegen 6 ms **0,0026** (Wiederholbarkeit 0,0001), also messbarer kleiner Fehler (~0,02 dB). 100–1000 MHz nicht aussagekräftig (Antenne angeschlossen, 0,039 gegen 0,007 Rauschen).
- Nicht übernommen (Herstellerangabe: erst ab ~6 ms Mittelwertfehler < 0,001 dB). Bleibt Option "Schnellmessung" mit Genauigkeit gegen Tempo.

## 11. Messschleife `capture3` im RAM (824 Byte)
`__attribute__((section(".data.ramfunc")))`, im Gerät bei 0x20000010 bestätigt. Gleiche Fassung wie Abschnitt 8 + 9 sonst.
Messzeit: 1–30 MHz 4,22 s → **4,03 s**, 100–1000 MHz 5,91 s → **5,53 s**, 100–6000 MHz 5,89 s → **5,50 s** (-5 bis -7 %), Rauschen unverändert (0,0004 / 0,039 / 0,032). Vermutlich weniger verlorene Wandlungen (Wiederholungen), weil die Schleife nicht mehr auf Flash-Wartezyklen trifft.
Hinweis: Auf `main` (RAM 84,9 KB) lässt sich das nicht bauen, der Linker verlangt 12 KB Stackreserve. Erst nach der RAM-Entlastung möglich.

## 12. Jeden zweiten Punkt messen, dazwischen berechnen (nur Auswertung der Rohdaten, nicht in der Firmware)
Rohdaten |S11| (unkalibriert): 1–30 MHz/201 P: mittlerer Fehler 0,0000, max 0,0002. 100–1000 MHz/401 P (Antenne, viele Resonanzen): mittlerer Fehler 0,008, max 0,15 an scharfen Stellen. Für schmale Bänder lohnt es sich (halbe Messzeit), für weite Übersichtssweeps nicht.

## 13. Anzeige per DMA, Messung per DMA: nicht gebaut (Abschätzung aus Messwerten)
- Anzeige: Vollbild bei 48 MHz 59 ms (Grenze der Leitung allein 51 ms). Früher (24 MHz) 132 ms Zeichnen insgesamt, davon 102 ms Übertragung, rund 30 ms Rechnen. DMA würde das Rechnen überlappen: Gewinn höchstens rund 30 ms je Neuzeichnung.
- Zeichnen in den Einschwingpausen: Je Punkt wartet die CPU 6 ms (Tiefband) bzw. 1 ms (Hochband) auf den Synthesizer. Tune: 21 Punkte × 6 ms = 126 ms Leerlauf je Sweep, genug für das Zeichnen (~90 ms). Würde das Tune-Intervall von ~490 ms Richtung ~360 ms bringen. Größter möglicher Gewinn, aber das Zeichnen müsste bandweise unterbrechbar werden (heute ein Block).

## 14. CPU-Takt über 192 MHz
Nicht möglich, ohne die ADC-Taktung zu zerstören: Der ADC muss genau 24 MHz haben (Kohärenz mit dem Synthesizer, IF aus 24 MHz/41). Mit den Teilern /2, /4, /6, /8, /12, /16 und APB2 /1, /2, /4, /8 ergibt nur 48/96/192 MHz Systemtakt eine glatte 24 MHz (216 und 240 MHz ergeben 27 bzw. 20 MHz). Bleibt 192 MHz.

## 15. ADC-Abtastzeit verkürzen und Auswertung nach der Aufnahme (Bauoptionen `LAB_N`, `LAB_POST`, `LAB_FULL`)
Idee: Die Messschleife war CPU-nah ausgelastet (41 ADC-Takte je Wert = 28,5 Takte Abtastzeit + 12,5). Jede Zahl N von ADC-Takten je Wert geht mit `IF_STEP = N` (12 kHz bleiben), Abtastzeit-Code 3→2→1→0. Rechnen in der Schleife geht dann nicht mehr (zu langsam, N=26 inline: 22,9 s statt 4,2 s), also werden die Werte nur gespeichert und danach ausgewertet (Funktion wie `dft3`).
Messwerte (Benchmark wie oben, gleiche Antenne, gleiche Werte/Rauschen):
| Fassung | 1–30 MHz/201 P | 100–1000 MHz/401 P | 100–6000 MHz/401 P |
|---|---|---|---|
| ausgeliefert (N=41) | 4,22 s | 5,91 s | 5,89 s |
| + capture3 im RAM | 4,03 s | 5,53 s | 5,50 s |
| N=26, Auswertung danach, Viertel-Tabelle | 4,12 s | 5,69 s | 5,66 s |
| N=20 (7,5 Takte), Viertel-Tabelle | 3,78 s | 5,02 s | 5,00 s |
| N=14 (1,5 Takte), Viertel-Tabelle | 3,45 s | 4,34 s | 4,34 s |
| **N=14, volle Tabelle (8 KB)** | **2,96 s** | **3,44 s** | **3,41 s** |
UI-Sweep 201 Punkte (kalibriert): 3450 ms → **2064 ms (-40 %)**. RAM 74,7 KB (21 KB frei).
Genauigkeit: 1–30 MHz (offen) Unterschied 0,0001 (Wiederholbarkeit 0,0001). 100–1000 MHz (Antenne): mittlerer Unterschied 0,0105 gegen Wiederholbarkeit 0,0073, im Mittel -0,057 dB, Phase 0,03°. Mit den **alten** Kalibrierungen verglichen: nach neuer Kalibrierung hebt sich eine gleichmäßige Abweichung auf. **Nicht geprüft:** Linearität bei großen und kleinen Signalen, kalibrierte Messung bekannter Abschlüsse (Open/Short/Load am Gerät), also noch nicht für die Auslieferung freigegeben.
Fazit 240 MHz: Die Schleife ist jetzt nicht mehr CPU-begrenzt, der Takt bringt nichts; die Aufnahmerate bestimmt der ADC.

### Praxistest durch Andreas am Gerät (22.12.2026, 70 cm / VHF-UHF)
| | normale Fassung (N=41) | schnelle Fassung (N=14, Auswertung danach, volle Tabelle) |
|---|---|---|
| Dummyload | SWR 1,01 | SWR 1,01 |
| 70-cm-Antenne, gleiche Stelle, jeweils frisch kalibriert | 1,36 bis 1,42 (schwankt) | 1,36 |
| Kalibrierschritt VHF/UHF | fast 5 s | unter 2 s |
| Reaktion Riesenanzeige | normal | "sau schnell" |
Die ältere Referenz 1,74 (ERGEBNIS.md) stammt von einem anderen Aufbau. Noch zu prüfen: HF 1,5–31 MHz, 23 cm / 2,4 GHz, PC-Programm, Linearität.

Kalibrierung "Alle Bänder" in einem Rutsch, normale Fassung (Stoppuhr, Andreas): Open 57 s, Short 55 s, Load 56 s je Schritt. Vergleichswert für die schnelle Fassung steht noch aus (erwartet etwa 33 bis 36 s).

Alle Bänder in einem Rutsch, **schnelle Fassung**: Open 36 s, Short 35 s, Load 37 s (normal: 57/55/56 s), **-36 %**.
70-cm-Band mit Alle-Bänder-Kalibrierung: normale Fassung Dummy 1,01 / Antenne 1,21–1,26 (schwankt); schnelle Fassung Dummy 1,01 / Antenne 1,3.
Antennenwerte sind wegen Antennenaufbau und Hand nur grob vergleichbar; geplant: Dämpfungsglied mit offenem/kurzem Abschluss als bekannte Rückflussdämpfung.

### 30-dB-Dämpfungsglied an P1, hinten offen (70-cm-Bereich 425–445 MHz, 201 P, gleiche Kalibrierung in beiden Fassungen)
Erwartet 60 dB Rückflussdämpfung; gemessen etwa 28 dB, also bestimmt die Eigenfehlanpassung des Dämpfungsglieds (vermutlich) den Wert, nicht die Offenreflexion.
| | Mittel | min | max | Streuung |
|---|---|---|---|---|
| schnell | -27,83 dB | -28,83 | -25,68 | 0,62 |
| normal | -27,64 dB | -28,67 | -26,26 | 0,59 |
Unterschied schnell gegen normal: mittlerer |ΔS11| 0,0060, im Mittel -0,19 bis -0,24 dB. Normal gegen normal (zweiter Durchlauf): |ΔS11| 0,0056, -0,05 dB. Absolut liegt der Unterschied im Bereich der Wiederholbarkeit; ein kleiner Mittelwertversatz (etwa 0,2 dB bei -28 dB) bleibt, passt zum -0,06 dB der Rohmessung 100–1000 MHz. Kalibrierung und Messung wurden jeweils in derselben Fassung bzw. die Kalibrierung der schnellen Fassung in beiden benutzt.

Am Gerät angezeigt (Andreas): 30-dB-Dämpfungsglied SWR 1,08 in beiden Fassungen, identisch.

Dummy direkt an P1 mit normaler Fassung, aber Kalibrierung der schnellen Fassung: SWR 1,05 (mit eigener Kalibrierung 1,01): Kalibrierungen sind nicht fassungsübergreifend, ~0,2 dB Versatz.
WLAN-Antenne 2,4–2,7 GHz, normale Fassung: SWR 1,46 (Kalibrierstand beim Messen noch zu klären).

WLAN-Antenne 2,4–2,7 GHz, schnelle Fassung: SWR 1,49 mit gespeicherter Kalibrierung, 1,54 nach neuer Kalibrierung im Bereich 1–3 GHz (normale Fassung: 1,46 ohne neue Kalibrierung). Alle Werte innerhalb 0,08 SWR; Antenne/Aufbau nicht kontrolliert.

### 30-dB-Dämpfungsglied (DC–3 GHz laut Andreas) an P1, hinten offen, 2,4–2,7 GHz, Kalibrierung 1–3 GHz je in eigener Fassung
| SWR bei | schnell | normal |
|---|---|---|
| 2,40 GHz | 1,44 | 1,56 |
| 2,45 GHz | 1,28 | 1,50 |
| 2,477 GHz | | 1,48 |
| 2,70 GHz | 2,19 | 2,16 |
| Minimum | 1,23 bei 2470,5 MHz | 1,47 bei 2479,5 MHz |
Beide Kurven haben fast dieselbe Form (Korrelation 0,99). Erwartet wäre SWR 1,002; die Abweichung entsteht in beiden Fassungen, ist also eine Eigenschaft von Aufbau, Anschluss oder Kalibrierung, nicht der Abtastzeit. Offen: Wiederholung mit Kalibrierung im eigenen Bereich 2,4–2,7 GHz.

## 16. Gesamtfassung (Zweig `labor/gesamt`, Build 22.12. 07:43)
Enthält: schnelle Abtastung (N=14, Auswertung danach, volle Tabelle), Zeichenpuffer im Messpuffer, SD Mehrfachblock, Anzeige 48 MHz, 64-Bit-Frequenz bis 6,3 GHz. Binärdatei `eigene-daten/labor-gesamt-DE.bin`, RAM 74,9 KB (21 KB frei).
Messung auf dem Lite (30-dB-Glied angeschlossen, deshalb Mittelwerte klein): 1–30 MHz/201 P 3,00 s, 100–1000 MHz/401 P 3,44 s, 100–6000 MHz/401 P 3,42 s, Rauschen unverändert; CPU 191,99 MHz; Vollbild 59 µs·1000 = 59 ms; `lsweep` 5,7–5,9 GHz liefert Werte. Alle Kalibrierungen ungültig (Kennung geändert), neu kalibrieren.

Andreas nach neuer Kalibrierung mit der Gesamtfassung (22.12. 06:51): Werte identisch zu vorher (Dummy, Antennen), Geschwindigkeit hoch. Über 3 GHz noch nicht geprüft.

Test über 3 GHz mit Gesamtfassung, unkalibriert, 3,5–6,3 GHz, 201 P: offen |S11| 0,76 / 0,76 / 0,98 / 0,93 / 0,50 / 0,35 bei 3,5 / 4,0 / 4,28 / 5,0 / 5,8 / 6,3 GHz (größter Schritt 0,022); Dummyload 0,034 / 0,115 / 0,146 / 0,207 / 0,313 / 0,469 (größter Schritt 0,020). Kein Sprung bei 4,29 GHz: 64-Bit-Frequenz funktioniert bis 6,3 GHz. Kalibrierte Messung über 3 GHz steht noch aus.

## 17. Feine Kalibrierung auf der SD (Zweig `labor/kali-sd`, Build 22.12. 08:44)
- Bänder mit Breite über 5 MHz: Messpunkt alle 100 kHz (51, 101 oder 201 Punkte), Rohwerte (Open/Short/Load) als `KBnn[O|S|L].CAL` auf der SD, im Flash nur jeder 2. bzw. 4. Punkt desselben Rasters als Notfallkopie. Pass-Kennung (`tag`) im Flash-Kopf verhindert, dass alte Dateien zu neuer Kalibrierung benutzt werden. Beim Bandwechsel wird von der SD geladen, sonst aus dem Flash.
- Fünf Bänder über 1,3 GHz (13cm, WLAN 2.4, 9cm, WLAN 5, WLAN 6) nur auf der SD (`KB25..29`, Kopfdaten `KBHDR.CAL`); Flash war voll (25 Aufzeichnungen x 2 Bänke + Zwischenspeicher bis 0x0807C000). Mehr als fünf nicht möglich: Bandnummer im Gerät 5 Bit. Ohne Karte gelten dort die breiten Kalibrierungen.
- Bandliste 2x16 Zeilen (statt 2x13) wegen 31 Bändern.
- Kalibrierübersicht mit grünen/gelben Quadraten pro Eintrag.
- SD-Zugriff gemessen: ganze Datei 1,7 KB lesen 16 ms (11,7 ms davon Kartenstart), schreiben 56–111 ms.
- Fehler gefunden und behoben: Interpolation der Kalibrierung rechnete die Spanne 32-bit (falsch bei Bereichen über 4,29 GHz).
- Praxistest Andreas: Multiband-Scan mit Dummy überall SWR 1,00; 70 cm Dummy 1,01, Antenne 1,34; WLAN 2,4 Eigener Bereich Dummy 1,02, Antenne 1,48; zweiter Durchlauf (alle Bänder inkl. neue) vollständig, Dateien KB12..KB29 und KBHDR vorhanden.
- Hinweis zu `sdls`: zeigt nur die ersten etwa 31 Einträge, nicht alle Dateien auf der Karte.

## 18. Durchgang (Thru) in „Alle Bänder“ (Zweig `labor/kali-sd`, Build 22.12. 10:3x)
- Zwei-Port heißt am Gerät jetzt **„Durchgang“**; die Kalibrierung dafür gibt es nur noch unter **Kalibrieren** („Durchgang (Thru)“ einzeln), nicht mehr in der Messansicht.
- Jeder der 6 Durchgang-Bereiche speichert seine Kalibrierung auf der SD (`P2R0..5.CAL`); ein Bereichswechsel lädt sie. Vorher ging die Kalibrierung beim Bereichswechsel verloren (nur ein Bereich im Flash).
- **Alle Bänder** öffnet eine Startseite mit Haken „Durchgang (Thru) mitmessen/auslassen“. Mit Haken: bei Offen, Kurzschluss und Dummy werden zusätzlich die 6 Bereiche gemessen (Rohdaten `P2Rn[O|S|L].CAL` auf der SD), am Ende ein Thru-Schritt (Port 1 mit Port 2 verbinden), überspringbar. Ohne SD-Karte wird der Durchgang mit Hinweis ausgelassen.
- Praxistest Andreas: lief durch, danach kalibriert, **Dauer nicht länger als eine Minute mehr** (geschätzt 3 bis 4 Minuten erwartet).
- RAM (Stand Build 22.12. 10:4x): 78,6 KB belegt, 19,3 KB frei, davon 12 KB Pflichtreserve im Linker, nutzbar rund 7,7 KB. Flash: 204.824 von 311.296 Byte belegt, rund 106 KB frei.
- Plattformen: nur LiteVNA 64 (H4 und PC-Programm unverändert, `DT_LITEVNA`).

## Offen
Siehe Ideenliste im Thread (Zwei-Port-Daten nur bei Bedarf, Viertel-Kosinustabelle, ein Kalibrierweg, Messschleife, `takt`, Kalibrierumwandlung).

## 19. Abschluss Lite 64, V2.0 (Zweig `release/lite64-v2`, 22.12.2026 11:24)
- Neu seit Abschnitt 18: Rückflussdämpfung-Schalter (Gerät und PC), SD aufräumen (am Gerät geprüft: 18 Dateien gelöscht, Kalibrierdateien und FLSH-Sicherung blieben), Experten-Seite (Firmware sichern, Formatieren, Takt, Akku; Neustarts-Zeile entfernt), Filter prüfen und Drossel prüfen (gebaut, noch nicht mit echtem Filter geprüft), SD-Taste in den Diagrammen, SPEICH. in der Antennenprüfung schreibt auch auf die SD, Rückmeldung SPEICHERE/GESPEICHERT, Info-Satz, PC-Programm stellt die Uhr (gegen das echte Gerät geprüft: „gestellt“, danach „stimmt“).
- Release-Zweig = `labor/kali-sd` + `main` zusammengeführt, einziger Konflikt `dt_ui.c` (Menüaufzählungen), zugunsten der Laborseite gelöst. Gebaut als `SimpleVNA_LiteVNA64-V2.0-DE.bin`, 206.960 Byte, SHA-256 `ce40090634a3ad5529cbc3f89d4024a917518a450436af1e60c0f0f4815a8952`, aufgespielt, meldet „V2.0 Dec 22 2026 11:24:16“.
- RAM: 78.600 Byte belegt, 19,3 KB frei, nutzbar rund 7,7 KB über der Stapelreserve von 12 KB. Flash 206.960 von 311.296 Byte.
- Nicht geprüft: Genauigkeit über 3 GHz gegen ein Referenzgerät; Filter/Drossel mit echtem Teil; LiteVNA 62 und 67 (nicht freigegeben); H4 (ohne diese Neuerungen, 280 Byte Reserve, Lite-Quelltext lässt sich nicht ohne Portierung der Speicher-/SD-Schicht auf den H4 bauen: Versuch in `E:\h4de-lite` brach mit rund 30 Fehlern ab).
