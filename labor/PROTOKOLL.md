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

## 24.12.2026 NanoVNA-H (STM32F072) am Pi ausgelesen
Seriell nur lesend, dann Flash-Abbild ueber USB-DFU (nur lesend), Geraet wieder normal gestartet. Dateien und Auswertung: labor/geraete/nanovna_h_f072/. Weitere Messungen/Fotos offen.

## 24.12.2026 NanoVNA-H: vollstaendig ausgemessen, Firmware-Rueckkehrtest, Erkennung
Messungen (Offen/Kurz/Last roh und mit gespeicherter Kalibrierung, Thru, 30 dB, LPF, Dummys, Fehlerterme), SWD-Auslesung (Flash, Optionsbytes, Systemspeicher, SRAM, Register, Kern, Stack), Fotos und Datenblaetter: labor/geraete/nanovna_h_f072/. Fuer den Test wurden nacheinander DiSlord-Eigenbau 1.2.52 und die offizielle 1.2.46 per ST-Link aufgespielt (je ca. 3-4 Minuten), mit dem PC-Programm in allen Baendern bis 1,5 GHz getestet (Streuung 0,009 dB) und danach das Original zurueckgespielt; der ganze Flash ist byte-genau gleich der Sicherung (SHA-256 88485bd4...). Aenderungen im PC-Programm (nicht committet): Erkennung liest "Platform:" aus `info` und erkennt STM32F072 als NanoVNA-H (mit Rueckfrage), Kalibrierung fragt die Punktzahl der Firmware (p:101) ab; lang_en.py ergaenzt, test_englisch 4/4. Zwischenfall: ein per Zeitlimit abgebrochenes SWD-Skript liess den Kern angehalten, nach Ab-/Anstecken des ST-Link war alles normal. Eigene H-Firmware und H-Update-Weg: noch nicht begonnen (siehe eigene-daten/naechste-version.md).

## 24.12.2026 NanoVNA-H: eigene SimpleVNA-Firmware Stufe 2 und 3
- Eigene Firmware (firmware/H072, rein registerbasiert, ohne Fremdbibliotheken): Anzeige, USB-Konsole, Messkette (Si5351, TLV320AIC3204, I2S/DMA), Bedienung (Touch, Wippe), Kalibrierung am Geraet, zwei Flash-Plaetze. Abbild 31 KB von 86 KB.
- Vergleich mit der Originalfirmware (DiSlord 1.2.50) mit denselben Normalen, roh, `scan ... 101 7`: Offen/Kurz/Last bis 900 MHz auf 0,2-1,2 % und unter 0,5 Grad gleich, Thru und 30 dB gleich (30 dB 0,05-0,2 dB), Dummys oben gleich, unten bis 8 dB lauter; ueber 900 MHz weichen Offen/Kurz ab (bis 10 %), Tiefpass-Sperrbereich ueber 300 MHz zeigt mehr Signal (-30 statt -34 dB, ueber 900 MHz -20 statt -35 dB). Ursache offen.
- Fund: Si5351-PLL der Sendeseite unzuverlaessig ab ca. 1,2 GHz Schwingkreisfrequenz, eigene Stufentabelle haelt sie unter ca. 1,05 GHz.
- Erkennung im PC-Programm: Board "SimpleVNA H" -> sicher nanovna_h, Art simplevna, Rohmodus.
- 24.12.2026 NanoVNA-H: Flashen nur ueber USB bewiesen (dfu-util, `reset dfu` in Original und eigener Firmware): Original <-> SimpleVNA-H-Firmware, jeweils per ST-Link gegengeprueft (Original byte-genau wie die Sicherung). Noch offen: Einbau in das PC-Programm (Sicherung der Geraete-Firmware vor dem Flashen, Pruefung Chip/Flashgroesse, Rueckweg), Windows/Linux/Pi/Mac je Plattform.
- 24.12.2026 NanoVNA-H: 7 Fotos der Bereiche unter den Metallabdeckungen gespeichert (labor/geraete/nanovna_h_f072/fotos/IMG_9821-9827). U6/U7/U8 = "ZeeTK NE602A 2612" (Mischer/Oszillator der NE602-Familie), Datenblatt SA602A (NXP) intern abgelegt. U5/U15/LDO1/LDO2 weiter offen.

## 24.12.2026 NanoVNA-F V2 (Sysjoint) angelegt
21 Fotos intern gespeichert (nanovna_f_v2/fotos, LIESMICH.md), Platine nach Fotos bestimmt (PLATINE.md): AT32F403A LQFP100, 25Q16JV, XPT2046, MS5351M+24 MHz, GS8722, IP5306 + Akku ATL 15,2 Wh, USB-A 5V/1A Ausgang. Datenblaetter teils abgelegt (hersteller-unterlagen/LIESMICH.md). Auslesen und Messreihe stehen noch aus (Geraet noch nicht angeschlossen).
24.12.2026 F V2: 16 weitere Fotos (HF-Teil ohne Bleche) gespeichert (nanovna_f_v2/fotos, 37 Fotos gesamt), PLATINE.md ergaenzt. Neu lesbar: U4/U9 "H830 TS57" (QFN-48, Typ unbekannt), restliche U1-U3, U5-U8, U10, U12, U13, U15 nicht bestimmbar.
24.12.2026 F V2: Verbindung per USB (COM24, Konsole 0.6.5) und SWD (P1) ok. Original-Firmware 1 MB Flash + Optionsbytes + Bootloader gelesen und gesichert (nanovna_f_v2/original, nur gelesen). Erster Anschlussversuch loeste USB-Ueberspannungsmeldung aus (Ursache offen), kein Schaden erkennbar (Geraet antwortet, SWD ok).

## 24.12.2026 NanoVNA-F V2: Messreihen, SPI-Flash, Schreibweg, eigene Firmware Stufe 1
- Roh gemessen (alle in nanovna_f_v2/messungen): Offen, Kurz, Dummys, Thru, 30 dB, Tiefpass (grob und fein 50-120 MHz); Tiefpass -3 dB bei 73,1 MHz, -20 dB 77,3, -40 dB 82,9, Kerbe -75,5 dB bei 108,8 MHz. Register des laufenden Originals gesichert (register_laufend.json).
- SPI-Flash 25Q16 (2 MB) ausgelesen: nur leeres FAT16 (Update-Laufwerk). Eine erste Auslesung war durch den DMA des laufenden Originals verfaelscht (Beim Halt des Kerns laeuft der ADC-DMA weiter und schreibt in den RAM-Puffer); danach DMA aus, PRIMASK, reset_and_halt, zweimal identisch gelesen. NOTIZEN.md berichtigt.
- Schreibweg per SWD (RAM-Stub, firmware/F-V2-werkzeuge/flashwrite): Original-Anwendung (0x08010000..0x08047FFF) neu geschrieben, byte-genau gegen die Sicherung geprueft, Original startet und antwortet.
- Eigene Firmware aus DipStick-F-V2-Port (firmware/F-V2): USB-CDC (VID 0483 PID 5740, Seriennummer = Chip-UID), Konsole (info, version, SN, vbat, LCD_ID, scan mit Maske 1/2/4, meas, cwfreq, frequencies, p2var), Rohwerte. Tor 2 mit Thru: Schaltstellung PC3=0, PC4=0, PB0=1, PA5=0 liefert S21 (Betrag 2,8-3,6, Phase dreht sauber 10 MHz-1 GHz). Touch-Kalibrierung wird bei Konsolenbefehl uebersprungen.
- PC-Programm: F V2 mit SimpleVNA-Firmware wird als Rohgeraet erkannt (cal off, PC-Kalibrierung), Sweep 10-500 MHz, 51 Punkte ueber COM25 ok.
- Akku: lud zuerst scheinbar nicht (3,6 -> 3,04 V), nach mehreren Stunden am USB bei ueber 80 % (3,98 V). Ladechip IP5306, keine Firmwareeinwirkung.
- Offen: Benutzeroberflaeche (SimpleVNA-Oberflaeche braucht die Lite-Host-Schicht: Bandspeicher, config2, Tor-2-Kalibrierung), deutsche Texte, Branding, Rueckweg ueber Bootloader (update.bin), Fehlerterme/Genauigkeit gegen H und Lite, unbekannter SPI2-Chip (PB12), U4/U9 "H830 TS57".

## 25.12.2026 NanoVNA-F V2: SimpleVNA-Oberfläche portiert

- Neues Verzeichnis `firmware/F-V2/SV/`: Board-Schicht `board_fv2.c` (lv_*-Schnittstelle wie LiteVNA 64), eigene Zwei-Tor-Maschine `p2fv2.c` (161 Punkte, 5 Bereiche, Kalibrierung je Bereich im Flash ab 0x08090000), deutsche 1,5-fach-Schriften, `build.sh`. Hardware-, HF-, USB- und Konsolenschicht aus `NANOVNA_F_V2/` wiederverwendet. Gemeinsame Module `vna_modules` nur um `DT_SV_FV2`-Zweige erweitert (Einstellungen ohne SD/Uhr/Drehung, Bänder über 3 GHz gesperrt, Kalibrierbereich „1 bis 3 GHz“).
- Fehler unterwegs: FPU nicht eingeschaltet (HardFault, CFSR NOCP) → CPACR in main(); RAM-Überlauf → 4-Bit-Puffer und kleinerer Bandpuffer; Bereichsnamen-Feld zu groß.
- Am Gerät per Bildschirmfoto (Konsolenbefehl `shot`) gesehen: Hauptmenü, Bänderliste, Erweitert, Durchgang (S11 und S21 live), Einstellungen, Kalibrierauswahl. Tasten per `key` eingespeist.
- PC-Programm: Verbindung als nanovna_f_v2 mit Firmware simplevna, Sweep 101 Punkte in rund 3,2 s.
- Erster Start ohne gespeicherte Einstellungen öffnet die 3-Kreuze-Touch-Kalibrierung (Taste oder Konsolenzeile überspringt).
- Offen: Kalibrierablauf und kalibrierte Genauigkeit (Normale nötig), echter Touch, Rückweg über `update.bin`, `lv_bootloader`, Lite/H4-Neubau mit den geänderten Modulen (Lite gebaut ohne Fehler), Messreihen zuletzt.

## 25.12.2026 NanoVNA-F V2: Firmwarewechsel über das USB-Laufwerk, in beide Richtungen bewiesen
Aufbau: Die Mitteltaste PC8 wird im Hersteller-Bootloader (Code ab 0x0800A62C) nur zweimal gelesen (0x0800A63C, 0x0800A64E, je `cmp r0,#1`). Zum Test wurde sie per ST-Link vorgetäuscht (Haltepunkte, r0=1); alles andere ist echt: Bootloader, USB-Laufwerk (16,7 MB FAT), Kopieren der Datei, Neustart, Flashen durch den Bootloader.
1. SimpleVNA -> Original: `update.bin` = Sicherung der Originalfirmware (229376 Byte) auf das Laufwerk kopiert, Neustart. Ergebnis: Gerät meldet `version 0.6.5`, `SN 4C3538314510903C`; der Flash ab 0x08010000 ist byteweise gleich der Sicherung (229376 von 229376 Byte). Die Datei `update.bin` wurde vom Bootloader nach dem Flashen vom Laufwerk entfernt, `callsign.txt` blieb.
2. Original -> SimpleVNA: `update.bin` = SimpleVNA-Bild (217744 Byte), Neustart. Ergebnis: `version 0.6.5-SimpleVNA 0.1`, Flash byteweise gleich dem Bild (217744 von 217744 Byte); `callsign` liest "DO1ANB 73" aus der am Laufwerk angelegten `callsign.txt`, `SN` meldet wie das Original 4C3538314510903C.
Nicht belegt: das Halten der echten Taste (Elektrik der Taste, nur das Lesen im Code ist bewiesen), die Anzeige des Rufzeichens im echten Startbild des Originals (nur das Lesen der Datei ist geprüft).
Folgerung: Ohne Taste geht der Wechsel nur, wenn schon unsere Firmware läuft (Selbstaktualisierung per Konsole, noch nicht gebaut). Original -> unsere Firmware braucht einmal die Mitteltaste.

## 25.12.2026 Besitzertext (Rufzeichen) editierbar: NanoVNA-F V2
Firmware: eigene 2-KB-Seite bei 0x080D0000 ("OWN1", Länge, Text), Befehl `owner` (anzeigen), `owner TEXT` (speichern, liest zurück und prüft), `owner -` (löschen). Ohne gespeicherten Text gilt `callsign.txt` vom USB-Laufwerk. Anzeige: Startbild und Hauptmenü (Zeile über den Tasten, Screenshot am Gerät geprüft: "DO1ANB Andreas 73").
Tests am Gerät: Vorgabe aus callsign.txt gelesen; gesetzt "DO1ANB  Andreas 73" (doppelte Leerzeichen werden zu einem); Neustart (`reset`): Text bleibt; Löschen fällt auf callsign.txt zurück. PC-Programm (Modul besitzer.py, Karte auf der Seite „Gerät“): lesen, schreiben, löschen, Umlaut und 51 Zeichen werden mit Hinweis abgelehnt (am echten Gerät über das PC-Modul geprüft; die Oberfläche selbst wurde nicht geöffnet).
Offen: LiteVNA 64 und H4 (Speicherplatz H4: Reserve 280 Byte).

## Offene Punkte (To-do, Stand 25.12.2026)
- **Optional, in Planung: Besitzertext (Rufzeichen) auch für LiteVNA 64 und H4.** F V2 ist fertig (Befehl `owner`, PC-Karte auf der Seite „Gerät“). Lite: eigener Speicherplatz nötig; H4: nur 280 Byte Reserve, eventuell nur über den PC.
- **Firmware ohne Taste selbst aufspielen (Selbstaktualisierung per Konsole, auch Rückweg zum Original).** Original -> SimpleVNA braucht einmal die Mitteltaste (oder ST-Link).
- Abstimmton am F V2: Hörtest mit Andreas, Frequenz/Lautstärke festlegen.
- Eco-Modus F V2 (Aus-Timer für Bildschirm, kein Sweep im Menü, Takt senken): noch nicht gebaut; Wirkung nur mit Strommesser belegbar.
- F V2: Durchklingeln PC5, PC10, PC12, PB7 und Chips U4/U9; echte Taste im Mitteltasten-Test; Messreihe mit Normalen zuletzt.
- **Optional, Idee (25.12.2026): Prüfsender-Modus** (Trägerfrequenz einstellbar, 1-kHz-FM-Testton mit einstellbarem Hub, Morse/FSK, Pegelstufen) zum Anschließen an Empfänger/Funkgeräte, zunächst als Versuch am F V2 (MS5351M, Frequenz in Schritten nachziehen). Prüfen: erreichbarer Pegel, Spektrum (Oberwellen), I²C-Updaterate, Pfad oberhalb 200 MHz (H830 noch unbekannt). Gilt später für alle Geräte, soweit die Hardware es hergibt (Plattformregel).
- Prüfsender-Modus, Anforderung Andreas (25.12.2026): für Empfängertests, Pegel einstellbar (am Chip vier Stufen, rund 12 dB; darunter nur mit äußerem Dämpfungsglied). Vorschlag: Eingabe der Dämpfung des äußeren Glieds, Anzeige des Pegels am Empfänger in dBm (erst sinnvoll, wenn der Ausgangspegel je Stufe und Frequenz gemessen ist). Weiter: 1-kHz-FM, Hub einstellbar, Morse/FSK. Noch nicht gebaut.
- **Geplant, experimentell (Andreas 25.12.2026): Prüfsender-Familie** auf Basis des FM-Tons: (1) Empfänger-Prüfprogramm (fester Pegel, 1-kHz-FM, Pegelstufen S1 bis S9+, Rauschsperre-Schwelle, Empfindlichkeit), (2) Frequenzdurchlauf für Spiegel-/Nebenempfang, (3) Kanalraster-Prüfer (12,5/25 kHz), (4) CTCSS/Tonruf/DTMF-Generator, (5) Morse/FSK-Bake, (6) Filterprüfung mit Ton, (7) Pegeleichung nur mit Messung. Experimentell, nichts gebaut oder gemessen; Plattformregel beachten.
- **Optionale Möglichkeiten, auszutesten (Andreas 25.12.2026, alle experimentell, nichts gebaut):** Quarz-/Quarzfilter-Assistent, Antennenabgleich über Prüfsender plus S-Meter, Kabelmessung mit Ton, Frequenzfehler des Gerätequarzes, Ausbreitungs-/Dämpfungstests mit zweitem Gerät, Funkgeräte-Abgleich (Empfängerzweig: Prüfsender mit FM-Ton/CTCSS, Sendezweig: nur mit Dämpfungsglied/Messkopf, Hub und Frequenz einer Funke messen wäre ein Empfangsweg am VNA und noch zu klären).
- **Optional, Idee zum Austesten (25.12.2026): Empfänger/Demodulator aus dem ZF-ADC** (F V2: ADC1 an der 150-kHz-Zwischenfrequenz): Empfangsweg auf eine Frequenz stellen (Port 2, nur sehr kleine Pegel über Dämpfung), ZF-Abtastwerte in Software demodulieren (AM/FM/Träger), Ton zum PC schicken oder am Gerät anzeigen (Hub, Pegel, Frequenzfehler). Offen: Bandbreite der ZF-Kette (GS8722/Filter), Pegelgrenzen, Abtastrate. Kein NF-Eingang vorhanden (HF-Eingänge, Koppelkondensatoren, ADC-Pin hängt intern an der ZF).
- **Grundsatz (Andreas 25.12.2026): Keine Funktion, bei der Anwender Fremdsignale oder gar Sender an die Messeingänge des VNA anschließen sollen.** Schon 1 W direkt in den VNA zerstört ihn, und nicht jeder Nutzer versteht das. Gestrichen: Empfänger/Demodulator aus dem ZF-ADC mit externem Signal, Feldtest mit Gegenstation, Fuchsjagd-Peilhilfe, Spektrumbetrieb, Senderseite beim Abgleich von Funkgeräten. Bleibt (Signal nur vom VNA hinaus, mit Dämpfungsglied zum Empfänger): Prüfsender-Familie.
- **Prüfsender, Planung für Anfänger (Andreas 25.12.2026):** Nur Anleitbares, Schritt für Schritt auf dem Bildschirm (Gerät erklärt sich selbst, kein Beipackzettel). Stufe 1 „Funktionstest“ (kein Dämpfer nötig): Frequenz wählen (Kanal/Band), Ton 1 kHz FM oder CTCSS/Tonruf, schwächster Pegel, Warnhinweis „Kabel vom VNA zum Empfänger-Antennenanschluss, Funkgerät nur empfangen“. Stufe 2 „Empfindlichkeit“: Hinweis und Dämpfungsfeld (Dämpfung des Steckdämpfers, 40 dB als Vorschlag), Anzeige des Pegels am Empfänger in dBm, erst nach Messung des Ausgangspegels. Immer: Sende-Warnung zuerst, nie Sender an den VNA. Alles experimentell, später zu testen.
- **Referenzempfänger IC-705 (Andreas 25.12.2026):** zum Prüfen des Prüfsenders. Auslesen per USB (CI-V: S-Meter 15 02, Rauschsperre-Status 15 01; USB-Tonkarte des IC-705: Ton aufnehmen, 1-kHz-Pegel, Klirr/SINAD, Hub aus der NF) und gegebenenfalls Wasserfall/Scope. Am 25.12.2026 02:06 war der IC-705 nicht am PC (nur der Icom-Treiber installiert). Immer über Dämpfungsglied, IC-705 nur auf Empfang (kein Sendeschutz am Gerät, daher PTT/CI-V-Sendebefehle nie benutzen).

## 25.12.2026 – DipStick-Pull-Requests von Lukemaster94 gelesen (nur lesend, nichts übernommen)
- PR #419–#440 (DipStick, Zweige main und litevna64-21-test2) gelesen. Keiner nennt SimpleVNA; neu definierte Namen in #420/#421/#438/#440 decken sich praktisch nicht mit unseren Modulen (eigener Code). Unsere vergleichbaren Funktionen sind älter (Bauteil & Anpassung 20.12., Alle Bänder und Kalibriersets 22.12.).
- Mögliche Fehler bei uns, aus dem Code abgeleitet (am Gerät noch nicht gesehen): (1) Markerlinie läuft durch den Bandnamen, wenn der Dip in den ersten ca. 40 Pixeln des Bandes liegt (dt_screens.c, Bandname bei band_lo+4, Marker danach über volle Höhe); (2) Statusleiste ohne Uhr ohne Breitenprüfung (Überlappung bei langem Titel möglich). H4-Texte und THRU-Text: bei uns kein Fehler.
- Nachstellen am F V2 geht erst mit Kalibrierung (ohne Kalibrierung zeigt die Antennenprüfung nur „Jetzt kalibrieren?“, Starter-Kalibrierungen gibt es auf dem F V2 nicht). Wird bei der Messreihe am Ende mit erledigt (Marker am Bandrand, Statusleiste).
- 25.12.2026 02:50 am F V2 bestätigt (Screenshot, Test-Kalibrierung HF ohne echte Teile, wertlos): In der Antennenprüfung (Band 2m) liegt der Marker bei 144,12 MHz direkt auf dem Bandnamen „2m“; die senkrechte Markerlinie läuft durch die Buchstaben. Fehler aus DipStick #425 ist bei uns echt (nur Optik).
- 25.12.2026 Fix eingebaut (gemeinsames Modul vna_modules/dt_screens.c, Funktion marker_line): Die Markerlinie lässt die Zeilen aus, in denen der Bandname steht, wenn der Marker in dessen Breite liegt (Antennenprüfung und SWR-/R+jX-Diagramme). F V2: gebaut (218904 B, Grenze 224 KB), geflasht, Prüfsumme ok, Rufzeichen und Test-Kalibrierung bleiben. Am Gerät: normaler Fall (Marker außerhalb des Namens) unverändert und fehlerfrei gezeichnet; der Überschneidungsfall trat bei 5 Bändern und mehreren Dutzend Messungen nicht mehr von selbst auf (offener Anschluss, Marker springt zufällig), die Logik ist deshalb nur in einer Nachrechnung (Python-Spiegel der Funktion) für Marker 112…160 geprüft. Lite 64 gebaut (221568 B), nicht geflasht. H4: nicht gebaut (braucht DipStick-Baum). Die Test-Kalibrierung (HF, offene Anschlüsse) ist wertlos und wird bei der Messreihe am Ende überschrieben. Statusleiste (langer Titel) noch nicht nachgestellt.

## 25.12.2026 – NanoVNA-F V2: Firmware ohne Taste aufspielen (am Gerät bewiesen)
- Auswertung des Hersteller-Laders (Abbild `bl.bin`, Disassembly): PC8 (Mitteltaste) und PC7 werden nur als Pin gelesen (Funktion bei 0x0800A62C), kein Flag aus der Software möglich. Beim normalen Start (keine Taste) landet er bei 0x0800D3C8: FAT16 im SPI-Flash einbinden, Datei `update.bin` suchen, auf 0x08010000 schreiben (höchstens 512 KB), `update.bin` löschen, Sprung in die Anwendung. Also reicht es, `update.bin` ins USB-Laufwerk zu legen und neu zu starten.
- Gebaut: Firmware F V2 (nur SV_HOST-Build): hw.c `spi_flash_status/erase4k/program` (Bit-Banging wie beim Lesen), console.c Befehl `upd b <Größe> <crc32>` (freie, auf 4 KB ausgerichtete Clusterstrecke ab Cluster 8 suchen, löschen), `upd d <Versatz> <hex>` (je 64 Byte), `upd e` (CRC32 prüfen, dann FAT-Kette und Verzeichniseintrag im 4-KB-Lesen-Ändern-Schreiben, Eintrag zuletzt). Bild 221448 Byte (Grenze 229376).
- Am Gerät geprüft: (1) Neues Bild per ST-Link aufgespielt, dann per `upd` ein Bild mit anderer Bauzeit übertragen (59 bis 66 s), `reset`: Bauzeit im `info` wechselte von 07:37:05 auf 07:38:56, Rufzeichen blieb, kein erneutes Flashen beim nächsten Neustart. (2) Dasselbe mit dem PC-Modul `fv2update.aufspielen` (Windows, COM25) in die Gegenrichtung (zurück auf 07:37:05). (3) Abbruch nach halber Übertragung und Neustart: nichts übernommen (Bauzeit unverändert). (4) Falsche Prüfsumme: `error crc`, zu große Größe: `error size`, Daten ohne Beginn: `error state`.
- Neu im PC-Programm: `pc/src/easyvna/fv2update.py` (Ablauf) und `fv2box.py` (Abschnitt „NanoVNA-F V2: Firmware aufspielen“ auf der Seite Firmware & Updates, Datei von Hand wählen), Englisch ergänzt (33 fehlende Einträge, dabei auch die vom Rufzeichen-Abschnitt), `test_englisch.py` und `test_update_sicher.py` laufen durch. Die Box selbst ist nur offscreen aufgebaut, nicht von Hand angeklickt; unter Linux, Pi und Mac nicht gelaufen (derselbe Python-Code, nur pyserial).
- Grenzen: Erstes Aufspielen vom Hersteller-Stand weiter nur mit Mitteltaste. Ein Stromausfall mitten im Schreiben der FAT/des Verzeichnisses (nur wenige Millisekunden pro Block, ganz am Ende) kann das Laufwerk beschädigen; der Lader legt es dann beim Start neu an (mkfs, im Code gelesen, nicht ausprobiert). Eine Sicherung der Hersteller-Firmware legt das Programm für den F V2 nicht an (Konsole kann den Flash nicht lesen). Schlägt eine neue Firmware beim Start fehl, hilft nur noch Mitteltaste oder ST-Link. Lite 64 hat seinen eigenen Weg (Befehl bootloader), H4 und SV4401A nicht angefasst.
- Nichts committet, nichts veröffentlicht.
- 25.12.2026 (Nachtrag, Andreas: „Kein Backup? Das ist doof“): Befehl `fr <hex-Adresse> <Länge>` in der F-V2-Firmware (liest nur 0x08010000..0x08047FFF, 4096 Byte je Aufruf), im PC-Programm `fv2update._sichern`/`sichern`, Sicherung vor jedem Aufspielen und Knopf „Firmware aus dem Gerät sichern“ (Ablage firmware-archiv/F-V2). Am Gerät geprüft: Aufspielen mit dem laufenden Bild als Vorgänger: Sicherung (221692 Byte) ist Byte für Byte das Bild plus 4 Nullbytes (der Lader schreibt immer ein Wort mehr, als die Datei lang ist); Wiederherstellung desselben Weges nicht eigens ausprobiert, geht aber über denselben Aufspielweg. Grenze: Von der Hersteller-Firmware gibt es so keine Sicherung (kein Lesebefehl, nur ST-Link/SWD); Bild jetzt 221688 Byte.
- 25.12.2026 (Andreas): Hinweis eingebaut: Von der Hersteller-Firmware ist über USB keine Sicherung möglich (Befehlstabelle mit 21 Einträgen gelesen, kein Lesebefehl; die Zeilenverarbeitung nicht vollständig gelesen, kein Nachweis, dass es nichts Verstecktes gibt). Anwender sollen sich die Original-Firmware vorher selbst von der Herstellerquelle laden. Text im PC-Programm (Abschnitt F V2, de/en), docs/GERAETE.md, docs/en/DEVICES.md, CHANGELOG.md. Dateiauswahl im Updater gab es schon; `fv2update.pruefen` nimmt die Original-Anwendung (orig_app.bin) als gültig an, das Aufspielen einer Original-Datei selbst habe ich am offenen Gerät nicht ausprobiert (Gerät läuft mit SimpleVNA, Rückweg dann nur mit Taste oder ST-Link).
- 25.12.2026 (Andreas: DipStick-Liste auch für den F V2): `firmwarearchiv.suche_dipstick(muster)` mit `DIPSTICK_DATEI_FV2` (nur „NanoVNA-FV2_DipStick-V….bin“, Rev. D; RevC, F V3 und andere nicht), Liste, Laden und Aufspielen im Abschnitt „NanoVNA-F V2“ (fv2box.py), mit Sicherung vorher und Warnung „fremde Firmware“. Am Gerät geprüft: GitHub-Liste (4 Fassungen, neueste V2.0-test8), Laden, Sicherung, Aufspielen vom laufenden SimpleVNA aus ohne Taste; DipStick V2.0-test8 lief danach (`info`: „Firmware: DipStick V2.0-test8“, Version 0.17.3). Beobachtung: Mit DipStick meldet sich das Gerät unter einer neuen COM-Nummer (COM26 statt COM25); das Programm wartet deshalb nach dem Neustart auf jeden 0483:5740-Anschluss (Code geändert, die geänderte Warteschleife selbst nicht noch einmal am Gerät gelaufen). Rückweg über ST-Link mit der eben angelegten Sicherung: Gerät startet, Rufzeichen blieb. DipStick selbst am Gerät nicht weiter ausprobiert (Bedienung, Messung); der Rückweg nur mit Taste (DipStick hat kein `upd`) ist im Code des Laders gelesen, so nicht ausprobiert.
- 25.12.2026 (Andreas: „Alles 3“ = mehr Quellen, mehr Geräte, mehr Komfort beim Firmware-Aufspielen): `fv2update.py`: `beschreibe()` (Art SimpleVNA/DipStick/Hersteller/unbekannt, Version, „ohne_taste“ = enthält „p2var upd“, Größe, sha8, nur aus dem Dateiinhalt), `bibliothek()`, `ablegen()` (Kopie, gleiche Datei nur einmal), `letzte_sicherung()`, `suche_simplevna()`/`laden_simplevna()` (Release von GitHub, Datei `SimpleVNA_FV2-V<ver>-DE.bin`, Download über `update.download` mit signierter Prüfsummenliste), `HERSTELLER_SEITE` (steht in der Original-Firmware: www.sysjoint.com/NanoVNA-F_V2.html), `FORUM_SEITE` (groups.io/g/nanovna-f-v2, nur aus Websuche, nicht geöffnet geprüft). `fv2box.py` umgebaut: Liste mit Vorschau, „Ausgewählte aufspielen“, „Datei hinzufügen und aufspielen“, „Zur letzten Sicherung zurück“, Suche SimpleVNA/DipStick (Treffer erst in die Liste, aufgespielt nur auf Knopf), Links Hersteller/Forum; Haken „Mein Gerät ist ein F V2“ wird automatisch gesetzt, wenn das Gerät sich als F V2 meldet. Englisch: 25 Texte, Tests 4/4 und 7/7. Mehr Geräte: bewusst nichts, weil nur der F V2 (und der LiteVNA 64 mit eigenem Weg) einen Weg ohne Taste hat. Tests am Gerät (COM25, ohne GUI-Klick): (1) `aufspielen()` mit der letzten Sicherung (Zurück-Pfad) → Bauzeit 07:48:11 wieder da, neue Sicherung angelegt; (2) `aufspielen(orig_app.bin, fremd=True)`: Original-Firmware lief danach (Version 0.6.5), Sicherung der SimpleVNA davor angelegt; danach SimpleVNA per ST-Link aus dieser Sicherung wiederhergestellt (Verify ok, Bauzeit 07:48:11, Besitzertext erhalten). Beobachtung: jede Sicherung→Zurückspielen hängt dem Abbild ein weiteres Null-Wort an (Lader schreibt immer ein Wort mehr); harmlos, wächst aber um 4 Byte je Runde. SimpleVNA-Suche bei GitHub liefert erwartungsgemäß leer (noch keine F-V2-Datei in einer Veröffentlichung; Veröffentlichen braucht Andreas’ Wort). Nicht getan: GUI per Hand bedient, Linux/Pi/Mac, Rückweg Original→SimpleVNA mit Mitteltaste, Hardware-Revisionsprüfung (der F V2 meldet Rev. C/D nicht über USB).
- 25.12.2026 (Andreas: „Gilt für alle Versionen der Geräte, nur aktiv, was die Hardware kann; schauen, ob andere Entwickler-Firmware möglich ist“): `updatepage.py`: `_verbunden()`/`passt()`/`lite_pruefen()`: ist ein anderes Gerät als der LiteVNA 64 angeschlossen (Profil-Kandidaten), sind Haken, „Firmware aufspielen“, Bibliothek-Knöpfe und DipStick-Suche der Lite-Seite gesperrt und ein Hinweis nennt das angeschlossene Gerät; die Öffnen-Knöpfe der F-V2- und H4-Abschnitte erscheinen nur, wenn nichts Fremdes angeschlossen ist. Offscreen-Test mit vorgetäuschten Profilen (nichts, F V2, H4, LiteVNA 64, 62/64/67 unklar): verhält sich wie gedacht. `flasher.check_image` lehnt jetzt Dateien ab, die den Namen „NanoVNA-F V2“ tragen (F-V2-Firmware passierte vorher die Lite-Prüfung, weil Stapel und Einsprung passten); alle 74 Dateien aus labor/firmware/Scratchpad geprüft: keine F-V2-Datei kommt durch, keine Lite-Datei wird zu Unrecht abgelehnt (außer LITEVNA6.BIN, nicht untersucht). Recherche fremde Firmware (GitHub-API, nur gelesen): LiteVNA 64: nur DipStick (Zeenko-Versionen liegen schon in der Bibliothek); F V2: nur DipStick; H4/H: DiSlord NanoVNA-D (v1.2.46 vom 20.08.2025, NanoVNA.H4.v1.2.46.bin/.dfu/.hex) und hugen79/NanoVNA-H (1.2.52-fix vom 23.12.2026, Dateien je Variante MS/SI/ZK, H4-Dateien „NanoVNA-H4-MS_…“), DipStick-Lite 0.19-test1 für den NanoVNA-H; DeepVNA-101 (DipStick) und flyoob/NanoVNA-F (F V1, andere Hardware) gehören nicht zu unseren Geräten. Für H4 nicht gebaut (kein Gerät zum Prüfen, `h4.aufspielen` verlangt >100 000 Byte, DiSlord-H4 hat 90 076; H-Varianten MS/SI/ZK sind nicht erkennbar).
- 25.12.2026 (Andreas: „nicht immer wieder 4 dazu“ und „andere sinnvolle fw Quellen dazu und testen“): (1) `fv2update._sichern` lässt genau ein abschließendes Nullwort weg (der Lader schreibt es beim Zurückspielen wieder). Test am F V2 (COM25): sv_g aufgespielt, gesichert = byte-gleich mit sv_g (221688 B); diese Sicherung aufgespielt, erneut gesichert = wieder byte-gleich, kein Wachstum. (2) Neu `h4quellen.py` + Abschnitt „Firmware anderer Entwickler“ in `h4page.py`: Suche bei GitHub (DiSlord/NanoVNA-D: `NanoVNA[.-]H4.v…bin`, hugen79/NanoVNA-H: `NanoVNA-H4-{MS,SI,ZK}_JJJJMMTT.bin`; nur feste Release-Adressen, ≤400 KB), Laden in `sicherungen/h4/firmware`, Prüfung (50 KB…MAX_BILD, Stapel ≤0x2000A000, Einsprung im Bild, kein F-V2-/Lite-Name), Liste, Aufspielen über den bestehenden DFU-Weg mit voller Sicherung davor (`h4.aufspielen`: untere Grenze von 100 000 auf 50 000 Byte, weil DiSlord-H4 90 076 Byte hat). Getestet: Suche live (8 Treffer), Laden, Doppel-Laden = gleiche Datei, Ablehnung von sv_g/orig_app/ds017/Lite-Dateien, Annahme der echten H4-Dateien, Box baut offscreen. NICHT getestet: Aufspielen am H4 (kein H4 angeschlossen), welche der Ausführungen MS/SI/ZK zu welchem Gerät gehört, Linux/Pi/Mac. NanoVNA-H (F072) hat keinen Aufspielweg im Programm und wurde nicht angefasst; DipStick-Lite 0.19 für den H bleibt unberücksichtigt. Englisch 41 neue Texte, Tests 4/4 und 7/7.
- 25.12.2026 (Andreas: „Mit Hinweis, dass fremde FW nicht in unserer Verantwortung liegt“): `haftung.FREMDE_FIRMWARE` (ein Satz) steht jetzt in der F-V2-Vorschau und -Rückfrage für alles außer SimpleVNA (DipStick, Original, Unbekannt), im H4-Abschnitt (Text und Rückfrage); Haftungsausschluss Punkt 4 ergänzt (Programm, docs/HAFTUNG.md, docs/en/DISCLAIMER.md, Englisch) und an die Wirklichkeit angepasst (Aufspielen für LiteVNA 64, H4 und F V2). Auf der Lite-Seite stand der Satz schon. Tests 4/4, 7/7. Der Haftungstext ist ein Entwurf, keine Rechtsberatung.

## 25.12.2026 – Quellen und Links im Programm
In der Über-Seite (meta.py) neuer Abschnitt „Quellen für fremde Firmware im Programm“ (DipStick, DiSlord NanoVNA-D, hugen79 NanoVNA-H, Zeenko/Sysjoint-Seite, F-V2-Forum), Englisch ergänzt, test_englisch 4/4. Nicht festgeschrieben.

## 25.12.2026 – Gesamtbau und Prüfung
Firmware gebaut: F V2 (DE/EN, 221688/221480 B), H072, LiteVNA64 (DE/EN). Programm + Installer 1.18 neu gebaut (bauen.py, vorherige ausgabe liegt in labor/ausgabe-1.18-vor-neubau). Tests: messung 36/36, sdkarte 6/6, englisch 4/4, update_sicher 7/7, fehlermodelle ok. Programm startet (8 s). H4-Firmware nicht neu gebaut (braucht DipStick-Quellen), F V2 nicht im Installer. Nichts committet/veröffentlicht.

## 25.12.2026 – F V2 im Paket
bauen.py baut die F-V2-Firmware (firmware_fv2), legt sie in firmware/F-V2, in den Installer und in ausgabe (SHA256SUMS). paket_linux.py/paket_mac.py kopieren sie aus dem Repo (nicht gebaut/gelaufen). Programm legt die mitgelieferte Datei in die F-V2-Bibliothek (fv2update.mitgeliefert_ablegen). Windows-Installer neu gebaut, 1.18-Nummer unveraendert.

## 25.12.2026 – Oeffentliche Texte angeglichen
README (de/en), docs/index.html (de/en), INSTALLATION (de/en), BAUEN, CHANGELOG: F V2 (SimpleVNA Beta, Bibliothek, Fremd-Firmware, Haftungshinweis), H4-Fremdfirmware, Plattform-gleich. Keine neuen Geprueft-Angaben. Seiten (docs/) nur lokal geaendert, nicht veroeffentlicht.

## 25.12.2026 – Release 1.19 auf dem Pi geprueft
Raspi-4-1 (Debian 13, aarch64, Python 3.13): Linux-aarch64-Paket von GitHub geladen, Pruefsumme OK, entpackt, Start ohne Fenster (offscreen) 20 s ohne Absturz; F-V2-, H4- und Lite-Firmware im Paket. Kein Geraet am Pi, keine Oberflaeche gesehen, installieren.sh nicht ausgefuehrt (braucht sudo). z620 war offline (zuletzt vor 42 h), Linux x86_64 dort nicht geprueft.

## 26.12.2026 – F V2: zurueck auf Originalsoftware, Einschaltfehler notiert
F V2 per `fv2update.aufspielen` (COM25, ohne Taste, ohne SWD) von SimpleVNA auf die Original-Anwendung zurueckgesetzt; Sicherung der SimpleVNA-Firmware vorher angelegt. Geprueft: version 0.6.5, Bauzeit, SN, Kalibrierstatus und data 2-6 stimmen mit dem Werksstand (Sicherung nach_reboot) ueberein. Zweite Flash-Haelfte und SPI-Flash blieben wie sie sind (ohne SWD nicht loeschbar, fuer das Original ohne Wirkung). Fehler von Andreas gemeldet: USB-C steckt beim Einschalten -> nur Klacken, kein Start; erst einschalten, dann USB-C -> geht. Ursache offen (siehe NOTIZEN F V2).

## 27.12.2026 H4 Generatorchip
- Selbsterkennung in der Firmware zwei Versuche am H4 geprueft, verworfen; Menuehilfe auf Etikett umgestellt (HW version _MS = MS5351). Details labor/geraete/h4/NOTIZEN.md.

## 27.12.2026 H4 Generatorchip beim Kalibrieren
- PC-Programm waehlt den Chip am OFFEN-Schritt nach dem Pegel im oberen Bereich (9 von 9 richtig am H4 4.3_MS); Firmware: Befehl gen, Hinweis vor der Kalibrierung, Logo SV, 145400 Byte. H4 am Pi vorher auf Auslieferungsstand (Flash gleich Sicherung 19.12.), Erstgebrauch ueber die Oberflaeche durchgespielt. Details labor/geraete/h4/NOTIZEN.md.

## 27.12.2026 Durchsicht und Behebung (Befunde aus dem Rundgang)
- H4-Firmware: Patch auf "SimpleVNA H4 V1.1" geaendert, aus DipStick-Commit 201d11d3 plus Patch mit arm-none-eabi-gcc 14.2 (USE_LTO=yes) neu gebaut, 145392 Byte, SHA-256 A4340167...54F3 (die alte V1.0-Fassung vom selben Quellstand wich nur in 7 Byte, Datum/Zeit, ab: Bau ist reproduzierbar). Nicht aufgespielt, kein Test am Geraet.
- PC: Device.h4_firmware_version(), h4sicherung.bild_version()/neuer(), Hinweis in H4-Box und einmaliges Fenster; h4_chip_abgleichen stellt bei Fehler/Abbruch die vorherige Tabelle wieder ein; Update-Signatur Pflicht; Linux/Mac: Zugriffsrecht-Meldung statt "belegt"; udev-Regel AetherVNA; Installer-Sperre vor Windows 10 (ISCC kompiliert, Meldungsfenster selbst nicht ausgefuehrt, Host ist Windows 11).
- F V2 (build.sh) und LiteVNA 64 (compile.sh) mit dem neuen Farbschema kompiliert (F V2 221680 Byte, Lite 221560 Byte); die ausgelieferten Binaerdateien blieben unveraendert, weil dafuer neue Versionsnummern noetig sind (Entscheidung offen).
- Tests: test_messung 36/36, test_sdkarte 6/6, test_englisch 4/4, test_fehlermodelle, test_update_sicher 8/8, test_h4_generatorchip (Fehler/Abbruch/Version neu), neu test_pakete_konsistent 5/5. Oberflaeche offscreen gestartet, H4-Hinweis fuer V1.0/V1.1/unbekannt geprueft.
- Berichtigung zum Rundgang: firmware/F-V2/vna_modules ist ein ungenutzter Quellstand; die F-V2-Firmware kompiliert dt_screens.c aus firmware/vna_modules (wie LiteVNA). Es gibt also keine zweite abweichende Kopie, die gepflegt werden muss.

## 27.12.2026 Umbenennung easyvna → simplevna, ein Installer für alle Windows-Fassungen, Test am Pi und Z620
Programmordner `pc/src/simplevna`, Bauordner `pc/simplevna-build`, Startdatei `simplevna_start.py`, `simplevna.iss`, `60-simplevna.rules`; Datenordner `SimpleVNA` übernimmt `EasyVNA` (Kopie, Sprachwahl eingeschlossen). Installer wählt nach Windows-Version die Fassung (Windows 10/11 oder Classic für Windows 7/8, Python 3.8 + PySide2); `paket_win7.py` führt den Paket-Selbsttest am Ende selbst aus. Erster Classic-Bau ohne Qt-Teile (Qml/Quick) startete nicht, jetzt wird nichts weggelassen.
Tests (alle gleich, 7 Läufe): Windows 11 (Python 3.12, 3.8/PySide2 offscreen), Raspberry Pi OS Debian 13 aarch64 (Python 3.13) und Ubuntu 26.04 x86_64 (Python 3.14, Z620): bestanden. Pi mit angestecktem H4 (Firmware V1.0): Erkennung, Version, Messung 101 Punkte; Linux-Programm am Pi mit PyInstaller gebaut und gestartet; `installieren.sh` am Pi mit sudo ausgeführt (Regel, Menüeintrag, Schreibtisch), H4 danach erreichbar. Z620: Linux-Paket mit `paket_linux.py` gebaut, .deb über das alte 1.14 installiert (alte Regel durch dpkg entfernt, neue da, Menüeintrag erneuert), als Benutzer gestartet, alte Daten übernommen.
Nicht geprüft: Classic-Fassung und Installer auf echtem Windows 7, Mac, Kalibrierung mit dem H4, H4-V1.1 am Gerät, dfu-util im Paket (am Z620 das des Systems statt des gebauten).

## 27.12.2026 Windows 7 echt: Installer, Classic-Fassung, USB-Treiber (I5-10400-PC, Win 7 Pro SP1 x64, H4 angesteckt)
Installer (still) lief, Classic installiert pro Benutzer, `--pakettest` 14 Seiten. H4 ohne Treiber (Code 28). Eigener Treiber `simplevna-cdc.inf` (Vorlage usbser/mdmcpq.inf, in Win7 vorhanden) mit Katalog (makecat) und SHA-1-Testsignatur; Zertifikat in Stamm und Vertrauenswürdige Herausgeber eingetragen (mit Andreas' Zustimmung), `pnputil -i -a`: H4 = COM3. Dann Selbsttest der installierten Classic-Fassung: Fehler (`functools.cache` fehlt in Python 3.8; Typangaben `list[int]`; `exec()` fehlt in PySide2) -> `paket_win7.py` passt die Kopie an; Python-3.8-Test: alle Module importierbar, Fenster läuft 7 s offscreen. Neu gebauter Installer (mit Treiber, Zustimmungsabfrage, `/TREIBER=1` für still) am Win7 ausgeführt: Treiber importiert (rund 2 Minuten), Selbsttest `Geraet COM3, 101 Punkte, OK`. Nicht geprüft: sichtbare Installer-Dialoge, Kalibrierung/DFU/Update-Prüfung unter Win7, Windows 8, LiteVNA am Win7, Dauerzertifikat.
