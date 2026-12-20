# SimpleVNA-Firmware für den NanoVNA-H4

Deutsche Firmware für den **NanoVNA-H4** (STM32F303xC), abgeleitet von **DipStick** (HamRadioDude,
https://github.com/HamRadioDude/NanoVNA-DipStick, GPL v3+) und damit von NanoVNA-D (DiSlord).
Lizenz: GPL v3 oder neuer, wie der Ursprung. Der vollständige Quelltext ist Upstream plus `simplevna-h4.patch`.

## Inhalt dieses Ordners

| Datei | Zweck |
|---|---|
| `SimpleVNA-H4.bin` | fertige Firmware (145184 Byte), Stand 20.12.2026, SHA-256 `53C82B118D006E5B906D4CBD69955A90282843AFE828D40E5E0B811442EBD517` (Kalibrierwarnung „Dummyload passt nicht“ sperrt nicht mehr, nicht am Gerät erprobt) |
| `SimpleVNA-H4-test3.bin` | dieselbe Datei unter dem Namen, unter dem sie am 19.12. auf Andreas' H4 getestet wurde |
| `simplevna-h4-trotzdem.patch` | kleine Ergänzung nach `simplevna-h4.patch`: Die Kalibrierwarnung „Dummyload passt nicht“ (früher „OPEN und SHORT gleichen sich“) bekommt TROTZDEM und einen ehrlichen Text |
| `simplevna-h4.patch` | alle Änderungen gegenüber DipStick (`git apply`), inklusive der neuen Dateien `dt_fonts_de.c` und `dt_lang.h` |
| `werkzeug/` | Skripte, mit denen die Übersetzungen auf den englischen Quelltext angewendet wurden (`paare.py`, `uebertragen.py`, `nachlauf.py`, `paare.json`, `neu.json`) |

## Ausgangsstand und Bauen

- Basis: Upstream-Commit `201d11d3c5c6eabaabe1118acb26554d53e138ba` (DipStick, 18.12.2026), Ziel `TARGET=F303`.
- Anwenden: `git apply --whitespace=nowarn simplevna-h4.patch` im DipStick-Ordner, danach `git apply --whitespace=nowarn simplevna-h4-trotzdem.patch`.
- Bauen (arm-none-eabi-gcc 14.2, GNU make): `make -j8 TARGET=F303 VERSION=SimpleVNA-H4 USE_LTO=yes`, Ergebnis `build/H4.bin`.

## Größe ist begrenzt (bei jeder Version prüfen!)

Das Image darf höchstens bis `0x08023800` reichen (**145408 Byte**). Darüber liegt der Werks-Kalibrierplatz des H4,
den wir schützen. Der Linker bricht ab, wenn es zu groß wird (ASSERT in `STM32F303xC.ld`, nicht entfernen).
Aktueller Stand: 145184 Byte, also nur **224 Byte Reserve**. Ohne `USE_LTO=yes` ist das Image zu groß.
Neue Texte oder Funktionen passen deshalb nur, wenn dafür etwas wegfällt.

## Was geändert ist

- Menüs, Hinweise und Tasten der DipStick-Oberfläche auf Deutsch (`TR("englisch","deutsch")` in `vna_modules/dt_lang.h`,
  eigene Umlaut-Glyphen in `dt_fonts_de.c`). Die NanoVNA-D-Expertenmenüs (`ui.c`, etwa 200 Texte) bleiben englisch.
- Info-Text meldet `SimpleVNA H4 V1.0 (Deutsch)`. Daran erkennt das PC-Programm die Firmware
  (`Device.firmware_art()` in `pc/src/easyvna/core.py`).
- Über-Seite: SimpleVNA, Andreas Bodyn DO1ANB, Dank an Dude Tested (DipStick).

## Aufspielen und Rückweg

- Aufspielen: DFU-Modus (`reset dfu` oder Jog-Taste beim Einschalten), dann
  `dfu-util -d 0483:df11 -a 0 -s 0x08000000:leave -D SimpleVNA-H4.bin`. Windows braucht einmalig den WinUSB-Treiber (Zadig).
- Sicherung und Wiederherstellen des ganzen Flash: `pc/src/easyvna/h4sicherung.py` (am 19.12. am echten H4 geprüft,
  Byte-Vergleich nach dem Zurückspielen). Die Sicherung wird dem Gerät über die Chip-Kennung im DFU-Modus zugeordnet.

## Regeln

- Neuerungen aus DipStick werden von Hand geprüft und übernommen, nicht der Kern überschrieben.
- Vor jeder Veröffentlichung: Größe prüfen, auf einem H4 aufspielen, Sicherung und Rückweg testen.
