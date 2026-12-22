# VERBINDLICH: Grundlage aller weiteren Versionen (Andreas, 22.12.2026)

**Die LiteVNA-64-Firmware V2.0 (`main`, Commit „Protokoll: Abschluss Lite 64 V2.0“, Datei `SimpleVNA_LiteVNA64-V2.0-DE.bin`) ist die einzige Grundlage für alle weiteren Versionen.** Alles andere ist Archivmaterial und wird nur gelesen, nie als Ausgangspunkt genommen:

- Alte Stände stehen als Git-Tags: `archiv/main-vor-lite64-v2`, `archiv/labor-sd-ram`, `archiv/labor-freq64`, `archiv/labor-gesamt`, `archiv/labor-kali-sd`. Die Laborzweige `labor/*` sind gelöscht (die Tags enthalten alles).
- Alte Binärdateien in `eigene-daten/` (`V19ghz2-DE.bin`, `labor-*`) sind Archiv. Die Firmware V1.9 war der bisherige stabile Stand.
- Neue Arbeit beginnt immer auf einem Zweig von `main`. Plattformregel: Jede Änderung für Windows, Linux (x86_64), Raspberry Pi 4+ (64 Bit, Beta) und Mac (Beta) umsetzen; wo etwas nicht geht, in Doku und Changelog sagen.
- Offene Stellen von V2.0: Genauigkeit über 3 GHz nicht gegen ein Referenzgerät geprüft; Filter/Drossel prüfen noch nicht mit echtem Teil getestet; LiteVNA 62/67 nicht freigegeben; H4 ohne die Neuerungen (280 Byte Reserve, Lite-Quelltext baut nicht für den H4, siehe `labor/PROTOKOLL.md` Abschnitt 19).

# Übergabe 2026-12-22: Lite-Menüs, Riesen-SWR, 192 MHz

Für den nächsten Chat. Ordner: `E:\projekt-easy-VNA` (nicht E:\Symbiosis). Modell: Sonnet 5.5. Alles auf Deutsch, so einfach, dass es ein Anfänger versteht, der nicht weiß, was SWR ist. Alle Plattformen mitdenken (Windows, Linux, Pi, Mac), Ausnahmen in Doku und Changelog nennen.

## Auf dem Lite läuft (geprüft)
`eigene-daten/V19info2-DE.bin` (später V19zeit-DE.bin mit Messuhr, gleicher Stand sonst). Aufspielen: `eigene-daten/flash_*.py` (COM13 muss frei sein, das PC-Programm vorher schließen). Rückweg: `V19-vor-menue-DE.bin`.
Bau: `cd firmware/LITEVNA64; sh compile.sh` (DT_LANG=en nur zum Compilieren, aufs Gerät kommt DE). `sh compile.sh slow` = feste 48 MHz.

## Entschieden von Andreas
- Takt 192 MHz Normalbetrieb mit Energie Normal/Eco und feiner Helligkeit.
- Riesen-SWR per Tipp auf die große Zahl (Antenne prüfen und Abstimmhilfe), Farben: bis 1,5 grün, 2,0 normal, 3,0 orange, darüber rot.
- Info-Seite: unseres zuerst (SimpleVNA, Name, Version), dann Danksagungen und Lizenzen, dann QR-Codes. Pflichtangaben bleiben.
- Bandwahl flach, Kalibrieren aller Bänder in einem Rutsch.

## Offen
- H4 (`firmware/H4`, Patch `simplevna-h4.patch`): Info-Seite angleichen, Riesen-SWR prüfen, nur 280 Byte Reserve.
- 70-cm-Referenzmessung der Antenne: Andreas sagt, es gibt eine Messdatei im Repo; gefunden wurde nur `eigene-daten/sv4401a/ERGEBNIS.md` (SWR 1,74 bei 433,92 MHz). Nachfragen.
- Abstimmhilfe-Menüpunkt: nach dem Test der Riesenanzeige entscheiden, ob er entfällt (Dauermessen in Antenne prüfen).
- Ungetestet am Gerät: „Eigener Bereich“, SD-Wiederherstellung der Bandsätze, Abbruch bei „Alle Bänder“ per Taste/Tipp.
- Eigene Messungen am Lite: Takt noch nicht am Chip gemessen (nur aus dem Code gelesen).
- Ideenliste: `konzepte/menue-bestandsaufnahme.md` (Projektbibliothek), erst nach Andreas' Ja.

## Post von HamRadioDude / eriksalo (GitHub, 21./22.12.2026)
- DipStick 2.0 für den LiteVNA 64 ist veröffentlicht (dieselbe Datei wie test 1, nennt sich noch "V2.0-test1"). Geprüft von Andreas (64-0.3.1), eriksalo, Lukemaster94. Ungeprüft: Filter Check, Choke Check.
- PR #357 (Windows-Fix usb_poll, Autor Andreas/zentrog) wird gelesen, gebaut (148904 Byte, keine Warnungen) und kommt in den nächsten Lite-Testbau, Andreas als Autor genannt. PR bleibt bis zum Release offen. Der Fix rechnet mit 48 MHz; bei uns mit CYC() auf 192 MHz umgerechnet.
- Issue #25: eriksalos beide PORT-2-Punkte (Übersteuerung/schwache Referenz im Durchgangsschritt melden; nicht lesbarer Punkt lässt den Schritt scheitern) kommen in den nächsten Testbau. Unsere Zwei-Port-Messung hat dieselbe Schwäche (Vorgänger-Wert), nachziehen nach den Menüs und nach Andreas' Ja.
- #359 (Lukemaster94, Jog-Scrollen) kommt in den Testbau. #360 SD-Sicherung: Andreas' Sicht als Maintainer wird erfragt, Entscheidung bei Andreas.
- Lukemaster94 (22.12. 00:23, Issue #25): fünf Pull Requests gegen litevna64-20-test1: #359 Jog halten scrollt weiter, #362 Loss/Gain Bandname verdeckt "0 dB" (H4 +16 Byte), #361 Abstimmen bis 6,3 GHz mit 13cm/9cm/6cm/5,8 GHz (neu kalibrieren nötig), #360 SD-Sicherung/Wiederherstellung, #363 Screenshot auf SD (Jog 2 s halten). Am Gerät (64-0.3.3) geprüft, kombiniert mit #357: vier Bereiche bis 6,3 GHz kalibriert mit THRU, 50-Ohm-Last bei 4,65 GHz SWR 1,03, Kabel 0,0 dB, SD 5 Plätze gesichert/wiederhergestellt. SD-Befund: Lexar E-Series 32 GB sperrt den Touchscreen (hält die gemeinsame MISO-Leitung hoch), Philips 32 GB geht. Dank an @pakar (SD-Chipselect PB9), zentrog (#357), eriksalo, HamRadioDude. FÜR UNS: SD-Karten-Touch-Konflikt am Lite prüfen (gleiche Hardware, gleiche Leitung; unsere SD ist FAT32 "BOOTFS" 16 GB, bisher ohne Befund). Unsere Firmware hat Bereich bis 6,3 GHz, SD-Sicherung und Screenshot (Tipp auf die Statuszeile) bereits.

## Mailstand
Vollständig in konzepte/mails-stand.md (Stand 21.12. ca. 23:55): Sysjoint (warten auf Antwort, Andreas hat 09:25 geantwortet), DF4MC (Einladung gesendet, wartet), DL2YMR (wartet), DK5EW (Feedback zu 1.15 offen; Frage zur LiteVNA 67 unbeantwortet, Andreas entscheidet), DL1JPO (keine Antwortadresse), HamRadioDude/GitHub (siehe oben), pakar (Hardware wird kartiert). Keine Antwort ist dringend fällig. Wichtig: HamRadioDude sagt, DipStick läuft auf 48 MHz Kerntakt; bei SimpleVNA ist der Normalbetrieb jetzt 192 MHz (Eco 48).
