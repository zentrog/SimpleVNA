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

## Offen
Siehe Ideenliste im Thread (Zwei-Port-Daten nur bei Bedarf, Viertel-Kosinustabelle, ein Kalibrierweg, Messschleife, `takt`, Kalibrierumwandlung).
