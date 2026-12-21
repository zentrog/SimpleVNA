# SimpleVNA Firmware für den LiteVNA 64

Deutsche Gerätesoftware für den **Zeenko LiteVNA 64** (4-Zoll-Touchscreen). Sie misst ohne Computer und arbeitet
mit SimpleVNA PC zusammen.

## Vorher lesen

- **Nur für den LiteVNA 64.** Andere Geräte mit derselben USB-Kennung kann sie beschädigen.
- Getestet an einem Gerät mit Hardwarestand **64-0.3.1**. Andere Stände sind nicht geprüft.
- **Der Weg zurück zur Werksfirmware ist nicht sicher.** Der Autor der Grundlage hat ihn an seinem Gerät
  (ebenfalls 64-0.3.1) versucht: Danach blieb der Bildschirm schwarz. Seine Firmware ließ sich wieder
  aufspielen, die Ursache ist nicht bekannt. Einzelheiten beim
  [Originalprojekt](https://github.com/eriksalo/LiteVNA64-DipStick).
- Die Messwerte wurden nicht mit einem unabhängigen Messgerät verglichen.

## Aufspielen

Am einfachsten mit SimpleVNA PC auf der Seite **Firmware & Updates**, siehe
[Installieren](../../docs/INSTALLATION.md). Der Bootloader des Geräts wird dabei nicht überschrieben.

**Lass beim Neustart die Finger vom Taster.** Wird er dabei zur Seite gedrückt, kann der eingebaute Lader des
Prozessors starten („AT32 Bootloader DFU“). Dann ausschalten, USB abziehen und neu einschalten. An diesen Lader
**niemals** etwas senden, er kann den Bootloader von Zeenko löschen.

## Bedienen

Alles geht über den Touchscreen. Mit dem Taster:

| Taster | Wirkung |
|---|---|
| kurz nach links oder rechts | Auswahl bewegen |
| rechts halten | auswählen |
| links halten | zurück |
| hineindrücken (ab V1.9) | auswählen |
| hineindrücken und halten (ab V1.9) | zurück |

Sitzen die Tipper daneben: **Einstellungen**, Touch-Kalibrierung. Jeden Frequenzbereich vor dem ersten Messen
kalibrieren.

## Gerät & SD-Karte (ab V1.9)

Unter **Einstellungen > Gerät & SD-Karte**:

- **Kalibrierungen sichern / zurückholen** (wie bisher, auf SD-Karte).
- **Firmware sichern:** schreibt den ganzen Flash als `FLSHnnnn.BIN` auf die Karte (z. B. vor einem Wechsel).
- **Update von SD:** liest `UPDATE.BIN` von der Karte. Angenommen wird nur SimpleVNA-Firmware für den LiteVNA 64
  und nur auf einem Chip mit 1 MB Flash: Das Bild wird erst in die zweite Flash-Hälfte gelegt und geprüft, dann
  kopiert. Hersteller-Firmware geht weiterhin nur über den Bootloader.
- **SD formatieren:** FAT32, Name SIMPLEVNA. Löscht alles auf der Karte.
- **Takt-Korrektur** (Schritte 0,1 ppm) und **Akku-Korrektur** (Schritte 10 mV).
- **Beim Einschalten:** Menü oder zuletzt benutzte Ansicht (Prüfung, Abstimmen, Diagramm).
- **Neustarts:** Neustarts durch den Wächter (Watchdog) mit Stufe.

Formatieren, Update und Firmware-Sichern wollen einen zweiten Druck zur Bestätigung.

Neu unter **Erweitert**: **Bauteil & Anpassung** am Marker: Impedanz, SWR, Ersatz als Serie und Parallel (L oder C mit R),
Güte Q und zwei L-Anpassungen auf 50 Ω.

Startet der 24-MHz-Quarz nicht, läuft das Gerät mit Warnung im Notbetrieb über den internen Takt weiter (Messwerte
dann ungenau) und versucht alle 5 s, den Quarz wieder zu nutzen.

## USB-Konsole

Das Gerät meldet sich als serieller Anschluss. `help` zeigt alle Befehle, unter anderem `version`, `time`,
`shot` (Bildschirmfoto auf SD-Karte), `sdsave` und `sdload` (Kalibrierungen sichern und zurückholen),
`bootloader` und `reset`. `erase` löscht alle Einstellungen und Kalibrierungen. Ab V1.9 dazu: `boot` (Startstufe und
Wächter-Neustarts), `tcxo [ppb]`, `vbatofs [mV]`, `fwdump`, `sdformat yes` und `sdupdate yes`.

## Gespeicherte Daten

SimpleVNA speichert ab Adresse 0x08050000. Denselben Bereich nutzen AetherVNA und MafiaVNA64. **Deren auf dem Gerät
gespeicherte Kalibrierungen können dabei verloren gehen.**

## Selbst bauen

```
sh LITEVNA64/compile.sh
```

Der Prozessor läuft im Normalbetrieb mit 192 MHz (Einstellungen > Energie: Normal oder Eco, Eco = 48 MHz). Als Rückweg baut `sh LITEVNA64/compile.sh slow` die Fassung mit festen 48 MHz. Gebraucht wird die ARM GNU Toolchain. Mehr unter [Selbst bauen](../../docs/BAUEN.md). Ohne SimpleVNA PC lässt sich
die Datei auch mit `lv_flash.py` aufspielen:

```
python LITEVNA64/lv_flash.py flash --port COM12 --file DATEI.bin --dry-run
python LITEVNA64/lv_flash.py flash --port COM12 --file DATEI.bin
```

## Aufbau

| Datei | Inhalt |
|---|---|
| `aether/` | unveränderte Dateien aus AetherVNA (Stand `552a04f`): Start, USB, Signalquellen, Abtastung, Bildschirm |
| `board.c`, `port2.c` | Verbindung zur Hardware-Schicht, zweiter Anschluss |
| `dipstick.c` | Messablauf, Kalibrierung, Speicher, Startbild |
| `pc.c` | Betrieb am PC (Protokoll der NanoVNA-V2-Familie) |
| `console.c` | USB-Konsole |
| `lv_flash.py` | sendet eine Firmware-Datei an den Bootloader |
| `../vna_modules/` | Bildschirme und Auswertung |

## Herkunft und Lizenz

GPL v3 oder neuer. Grundlage: LiteVNA64-DipStick von Erik Salo, NanoVNA-DipStick von HamRadioDude, NanoVNA-D von
DiSlord, NanoVNA von edy555. Hardware-Schicht: [AetherVNA](https://github.com/aethersdr/AetherVNA),
Copyright © 2026 the AetherSDR project. Keine Verbindung zu Zeenko. Siehe [HERKUNFT.md](../../HERKUNFT.md).
