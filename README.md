# SimpleVNA

[English](README.en.md)

## Messen. Verstehen. Fertig.

*SimpleVNA hieß bis Version 1.10 „Easy-VNA“. Der Name wurde geändert, um Verwechslungen mit einem anderen Projekt zu vermeiden.*

Da liegt so ein VNA auf dem Tisch, kann unglaublich viel, und am Ende schaut man doch nur aufs SWR. Kennst du?

SimpleVNA dreht den Spieß um. Du klickst, was du wissen willst, und bekommst eine Antwort statt nur einer Kurve:

- **Passt meine Antenne?** Und wenn nicht: länger oder kürzer?
- **Ist das Kabel noch heil?** Und wenn nicht: wo sitzt der Fehler ungefähr?
- **Abstimmen, ohne hinzuschauen:** Je höher der Piepton, desto besser.
- **Selber bauen:** Assistenten führen dich durch Dipol, Balun, Mantelwellensperre und mehr.

Ob Funkamateur, CB-Funker, Bastler oder einfach neugierig: Vorwissen brauchst du nicht. Und wer welches hat, findet den Expertenmodus.

**Läuft heute mit dem LiteVNA 64.** Weitere VNAs sind eingebaut, soweit es technisch geht (Liste: [Geräte](docs/GERAETE.md)); eigene Firmware gibt es für den LiteVNA 64, den NanoVNA-H4 und den NanoVNA-F V2 (Beta). **Nicht verbindbar** sind Geräte, die über USB kein Messprotokoll anbieten, zum Beispiel der NanoVNA-F V2 mit DipStick bis 0.17; dort die Originalfirmware nutzen. Bei „nicht erkannt“ zeigt das Programm jetzt die gefundenen USB-Geräte mit Kennung (VID:PID) an, bitte bei Meldungen mitschicken.

![Antenne prüfen](docs/bilder/antenne.png)
*Die Bilder zeigen Beispieldaten.*

> **Eigene Version von DO1ANB.** Die SimpleVNA-Firmware entstand aus der Arbeit von DipStick (Vorbild war dessen Fassung 1.6) und geht seitdem eigene Wege. Das Projekt kommt nicht vom DipStick-Team. Fragen und Fehler bitte an
> DO1ANB, nicht an die Originale.
> *SimpleVNA is an unofficial port. Support goes through DO1ANB, not through the DipStick project.*

## Herunterladen

**[➡ Zur neuesten Version (Downloads)](../../releases/latest)**: Dort ganz unten bei *Assets* die Datei für dein System wählen:

| Dein System | Diese Datei herunterladen | Anleitung |
|---|---|---|
| **Windows** 10/11, auch 7/8 (Classic, Beta) | `SimpleVNA-Setup-….exe` herunterladen und starten (der Installer wählt die passende Fassung) | [Windows](docs/INSTALLATION.md#programm-windows-64-bit) |
| **Linux** (PC, 64 Bit) | `SimpleVNA-….-Linux-x86_64.tar.gz` | [Linux](docs/INSTALLATION.md#programm-linux-64-bit--beta) |
| **Raspberry Pi** 4/5 (64 Bit, Beta) | `SimpleVNA-….-Linux-aarch64.tar.gz` | [Raspberry Pi](docs/INSTALLATION.md#programm-raspberry-pi--beta) |
| **Mac** (Apple Silicon, Beta) | `SimpleVNA-….-macOS-arm64.zip` | [Mac](docs/INSTALLATION.md#programm-macos) |
| Firmware für den LiteVNA 64 | `SimpleVNA_LiteVNA64-V….bin` (nur für den **LiteVNA 64**, nicht für den 67) | [Firmware](docs/INSTALLATION.md#firmware-auf-das-gerät) |
| Firmware für den NanoVNA-F V2 (Beta) | `SimpleVNA_FV2-V….bin` (nur für den **NanoVNA-F V2**; liegt auch dem Programm bei) | [Geräte](docs/GERAETE.md) |

Die anderen Dateien dort sind für die Aktualisierung und für die Lizenzpflichten. Zum Benutzen brauchst du sie nicht.
Linux, Raspberry Pi und Mac sind Beta: Sie laufen, sind aber noch nicht an so vielen Geräten erprobt wie Windows.

**Virenwarnung möglich:** Das Programm ist noch nicht signiert. [Was dann zu tun ist](docs/INSTALLATION.md#virenwarnung).

## Am Gerät

<img src="docs/bilder/geraet.png" width="240" alt="Hauptmenü auf dem LiteVNA 64">

Die deutsche Firmware läuft auch ohne Computer: Antennenprüfung, Multiband-Scan, Abstimmhilfe, SWR-Diagramm,
Kabelprüfung, Messwertspeicher und Kalibrierung.

## Was das Windows-Programm kann

- **Antenne prüfen:** Band anklicken, messen, Urteil in Klartext mit Hinweis, was zu tun ist
- **Kabel prüfen:** Länge und Fehlerstelle
- **Filter und Durchgang:** Dämpfung und Grenzfrequenzen
- **Geführte Kalibrierung** mit Prüfung auf verwechselte Kalibrierteile, **bis 6 GHz** in jedem beliebigen Bereich (am Gerät selbst feste Bereiche bis 3 GHz)
- **Experte:** viele Messgrößen, Marker, Touchstone-Dateien
- **Passt zum Gerät:** Seiten und Funktionen, die nur bestimmte Geräte mit bestimmter Firmware können (zum Beispiel Rufzeichen, SD-Karte, Sendeleistung), erscheinen nur, wenn das passende Gerät verbunden ist.
- **Freiwillige, anonyme Rückmeldung** (Gerätemodell, Firmware, Ergebnis von Verbinden, Kalibrieren und Aufspielen; keine Namen, keine Seriennummer, keine Messkurven): beim ersten Start oder im Installer vorgewählt, aber abwählbar, jederzeit unter „Über SimpleVNA“ änderbar. Mehr in der [Datenschutzerklärung](docs/DATENSCHUTZ.md).
- **Firmware aufspielen** direkt aus dem Programm, mit Firmware-Bibliothek (SimpleVNA, DipStick, eigene Dateien, Sicherung vor jedem Wechsel; LiteVNA 64, NanoVNA-H4 und NanoVNA-F V2). Firmware anderer Entwickler (DipStick, DiSlord, hugen79) lässt sich suchen und aufspielen, ist aber nicht unsere Verantwortung
- **Gerät am PC einstellen** (LiteVNA 64 mit SimpleVNA-Firmware): Farben, Helligkeit, Eigener Bereich, SD-Karte, Uhr
- **Hinweis auf neue Versionen** von Programm und Firmware, abschaltbar
- **Feedback senden** direkt aus dem Programm, ohne Mailprogramm ([was dabei übertragen wird](server/README.md))

**Assistenten** führen Schritt für Schritt durch Antennen, Mantelwellensperren, Balun und Unun, Kabel, PL-Brücken und Bauteile – mit Anschlussbild und Urteil in Klartext. Dazu Moxon-Rechner, Antennen-Tagebuch, PDF-Bericht und Abstimmen mit Piepton (auch direkt auf „Antenne prüfen“). Die Seite „Bauteile“ prüft Spulen, Kondensatoren und Widerstände (mit Messplatz-Kalibrierung am Messkabel). Bilder, Messdaten und Protokolle landen standardmäßig in „Dokumente/SimpleVNA“ (unter „Aussehen“ änderbar).

**T2LT-Konfigurator:** Maße, Luftspule, Kabelbedarf und Verlust für den Koax-Dipol.

**Delta-Loop-Rechner:** Umfang, Seiten, Speisepunkt (waagerecht oder senkrecht), Widerstand und Anpassung mit 75-Ω-Viertelwellenstück.

**Stand der Erprobung:** Die Assistenten und der T2LT-Konfigurator sind noch nicht mit echten Antennen getestet. Alle Maße sind Startwerte zum Abgleichen.

## Anleitungen

| | |
|---|---|
| [Installieren](docs/INSTALLATION.md) | Programm und Firmware |
| [Benutzen](docs/ANLEITUNG.md) | Kalibrieren und messen |
| [Wenn etwas nicht geht](docs/PROBLEME.md) | häufige Fälle |
| [Selbst bauen](docs/BAUEN.md) | für Entwickler |
| [Änderungen](CHANGELOG.md) | was sich je Version getan hat |

## Bitte vorher lesen

- Jede Firmware-Datei ist **nur für ihr Gerät** (LiteVNA 64, NanoVNA-H4 oder NanoVNA-F V2). Auf anderen Geräten kann sie Schaden anrichten; das Programm sperrt, was nicht zum angeschlossenen Gerät passt.
- Zurück zur **Werksfirmware** geht über den Bootloader, aber **nicht jede Original-Version startet auf
  jedem Gerät**: 1.4.10 bleibt auf unserem 64-0.3.1 dunkel, eine ältere läuft
  ([Befund](docs/FIRMWARE-BEFUND.md)).
- Experimentelle Software **ohne Gewährleistung**. Die Messwerte wurden nicht mit einem unabhängigen
  Messgerät verglichen. Getestet an einem Gerät (Hardware 64-0.3.1) und einem Windows-PC.
- Vor jeder Antennenmessung das Funkgerät abklemmen. **Niemals in den VNA senden.**

## Woher das kommt

SimpleVNA ist eine bearbeitete und erweiterte Fassung freier Software. Ohne diese Arbeiten gäbe es sie nicht:

- Firmware: [LiteVNA64-DipStick](https://github.com/eriksalo/LiteVNA64-DipStick) von Erik Salo, darunter
  [NanoVNA-DipStick](https://github.com/HamRadioDude/NanoVNA-DipStick) von HamRadioDude (Dude Tested),
  NanoVNA-D von DiSlord und NanoVNA von edy555; Hardware-Schicht AetherVNA
- PC-Programm: Geräteansteuerung aus [NanoVNA-Saver](https://github.com/NanoVNA-Saver/nanovna-saver)

Die ursprünglichen Autoren haben diese Fassung weder geprüft noch unterstützen sie sie.
**Fehler bitte über „Feedback senden“ im Programm oder [hier](../../issues) melden, nicht bei den Originalen.**
Einzelheiten: [HERKUNFT.md](HERKUNFT.md) und [LIZENZEN.md](LIZENZEN.md). Lizenz: [GPL v3 oder neuer](LICENSE).

Bearbeitung: Andreas Bodyn, DO1ANB, simplevna@do1anb.de
