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
