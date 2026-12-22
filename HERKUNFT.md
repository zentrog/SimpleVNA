# SimpleVNA – Herkunft, Änderungen und Lizenzen

SimpleVNA ist eine **geänderte Fassung** freier Software. Geändert von **Andreas Bodyn, DO1ANB**
(simplevna@do1anb.de), Stand **17. Dezember 2026**.

Die ursprünglichen Autoren haben diese Fassung weder geprüft noch unterstützen sie sie.
SimpleVNA ist eine eigene Version von DO1ANB auf Basis von DipStick, nicht vom DipStick-Team. Fehler bitte an Andreas Bodyn melden, nicht an die Originale.

## Grundlage

| Teil | Original | Urheber | Lizenz |
|---|---|---|---|
| Firmware | https://github.com/eriksalo/LiteVNA64-DipStick („Erik's Guided Edition“) | Erik Salo | GPL v3 oder neuer |
| darunter | https://github.com/HamRadioDude/NanoVNA-DipStick | HamRadioDude (Dude Tested) | GPL v3 oder neuer |
| darunter | NanoVNA-D | DiSlord | GPL v3 oder neuer |
| darunter | NanoVNA | edy555 | GPL |
| Hardware-Schicht | AetherVNA | the AetherSDR project, © 2026 | GPL v3 oder neuer |
| Schriften | Atkinson Hyperlegible; DejaVu/Bitstream Vera (Ω) | Braille Institute u. a. | SIL OFL 1.1 / Vera-Lizenz |
| PC-Programm | https://github.com/NanoVNA-Saver/nanovna-saver | © 2019, 2020 Rune B. Broberg; © 2020 ff. NanoVNA-Saver Authors | GPL v3 oder neuer |
| Bibliotheken | Qt/PySide6, NumPy, SciPy, pyserial, Python | jeweilige Autoren | LGPLv3, BSD, PSF; Details in LIZENZEN.md |

Teile der Originale, die für den LiteVNA 64 und für SimpleVNA PC nicht gebraucht werden, wurden am
17.12.2026 entfernt (unter anderem ChibiOS, die Firmware anderer Geräte und die Oberfläche von
NanoVNA-Saver). Die vollständigen Originale stehen unter den oben genannten Adressen.

## Was geändert wurde (17.12.2026)

**Firmware:** deutsche Bildschirmtexte; Start immer im Hauptmenü; Uhr in der Statusleiste; Helligkeit;
USB-Konsole; Sicherung auf SD-Karte und Dateiexport; Zweitor-Messung; PC-Betrieb (NanoVNA-V2-Protokoll);
Name SimpleVNA; Info-Bildschirm mit Bearbeiter und Herkunft; Werbebanner des Originals entfernt.
Die Spenden- und YouTube-Codes des Originalautors Dude Tested sind erhalten und als seine gekennzeichnet.
Die Einzelschritte stehen in der Git-Historie.

**PC-Programm SimpleVNA PC:** neue deutsche Oberfläche für Einsteiger und Fortgeschrittene mit Erklärungen,
eigene Kalibrierung, Auswertungen und Diagramme. Die Geräteansteuerung für die Messung stammt teilweise aus NanoVNA-Saver (Gerät einstellen, SD-Karte und Firmware sind eigener Code),
dessen dafür gebrauchte Teile unter `pc/src/NanoVNASaver` beiliegen.

## Lizenz

SimpleVNA steht unter der **GNU General Public License, Version 3 oder neuer** (Ordner `lizenzen`).
Bei Weitergabe sind die Bedingungen der GPLv3 einzuhalten. Zugehörigen Quelltext nach einer zulässigen Methode bereitstellen, Vermerke erhalten und Änderungen mit Datum kennzeichnen. **Es gibt keine Gewährleistung**, soweit das Gesetz das zulässt.

## Einzelne Komponenten

Siehe `LIZENZEN.md` für Lizenzzuordnung, Versionsangaben und Quelltextverweise.
