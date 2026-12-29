# Installieren

## Programm (Windows, 64 Bit)

1. Unter [Releases](../../../releases/latest) die Datei `SimpleVNA-Setup-….exe` herunterladen.
2. Starten. Das Programm ist nicht signiert, deshalb kann Windows warnen:
   **Weitere Informationen → Trotzdem ausführen**.
3. Lizenz bestätigen, Hinweis lesen, Zielordner wählen. Für die Installation nur für dich sind keine
   Administratorrechte nötig.

Entfernen geht über die Windows-Einstellungen unter „Apps“.

**Anonyme Rückmeldung:** Nach der Lizenz fragt der Installer auf einer Seite, ob SimpleVNA anonyme Geräte- und Programmdaten senden darf (Haken vorgewählt, abwählbar; die Zustimmung ist das Weiterklicken). Unter Linux, Raspberry Pi und Mac kommt dieselbe Frage beim ersten Start. Ändern kannst du es jederzeit unter „Über SimpleVNA“, dort steht auch, was genau gesendet würde. Details: [Datenschutz](DATENSCHUTZ.md).

### Windows 7 und 8 (Classic-Fassung, Beta)

Es gibt nur **einen** Installer. Er erkennt deine Windows-Version und installiert die passende Fassung: auf Windows 10 und 11 die normale,
auf **Windows 7 (mit Service Pack 1) und Windows 8** die „Classic“-Fassung. Sie ist aus denselben Quelltexten mit älterem Python 3.8 und
Qt 5.15 gebaut, die Windows 7 noch kennt, und bringt die nötige Windows-Laufzeit (Universal-CRT) selbst mit. Auf Windows 7 ohne Service Pack 1
sagt der Installer, dass du das zuerst über Windows Update einspielen musst. Nur 64 Bit.

Ehrlich dazu: Die Classic-Fassung ist neu. Am Rechner mit Windows 11 sind alle Seiten und Tests durchgelaufen, auf einem echten Windows 7 (SP1, 64 Bit, Bildschirm 1024 × 768) mit angestecktem NanoVNA-H4 ebenfalls: Installer-Fenster (mit Ordnerwahl), Start, alle Seiten ohne abgeschnittene Texte, Verbinden, eine Messung, Sprachwechsel Deutsch/Englisch. Windows 7 hat für die Messgeräte keinen USB-Treiber; der Installer bietet deshalb einen mitgelieferten an und trägt dafür sein Zertifikat „SimpleVNA USB-Treiber“ als vertrauenswürdig ein (nur mit deiner Zustimmung und mit Administratorrechten; sonst später `treiber\treiber-installieren.bat` als Administrator starten). Das Zertifikat ist noch ein Testzertifikat. Windows 8 und LiteVNA 64 sind nicht ausprobiert. Firmware per USB (DFU) und das Kalibrieren mit echten Kalibrierteilen sind auf Windows 7 nicht ausprobiert, ebenso Bildschirme mit 1366 × 768 und Windows-Skalierung über 100 %.

## Programm (Linux, 64 Bit) – Beta

Getestet unter Ubuntu 26.04 mit XFCE. Andere Verteilungen sollten gehen, sind aber nicht erprobt.

1. Unter [Releases](../../../releases/latest) die Datei `SimpleVNA-…-Linux-x86_64.tar.gz` herunterladen.
2. Entpacken, zum Beispiel nach `~/SimpleVNA`:
   `tar xzf SimpleVNA-*-Linux-x86_64.tar.gz -C ~`
3. Einmal einrichten: `cd ~/SimpleVNA && sudo ./installieren.sh`
   Das installiert fehlende Systembibliotheken (Ubuntu/Debian und Fedora), erlaubt dir den Zugriff auf den
   LiteVNA 64 und legt einen Eintrag im Startmenü an.
4. Gerät einmal abziehen und wieder einstecken. Starten über das Startmenü oder `~/SimpleVNA/SimpleVNA`.

Meldet das Programm „LiteVNA gefunden, aber kein Zugriff erlaubt“, fehlt Schritt 3.

Unterschiede zu Windows: Updates lädst du selbst von der Release-Seite (das Programm öffnet sie dir), und der
Piepton zum Abstimmen braucht `pw-play`, `paplay` oder `aplay`, die fast jede Desktop-Installation hat.
Entfernen: Ordner löschen, dazu `/etc/udev/rules.d/60-simplevna.rules` und
`/usr/share/applications/easy-vna.desktop`.

## Programm (Raspberry Pi) – Beta

Unterstützt wird der **Raspberry Pi 4 und neuer mit 64-Bit-System** (Raspberry Pi OS 64 Bit, `uname -m` zeigt
`aarch64`). **Nicht unterstützt** sind der Pi 3B und 32-Bit-Systeme: Es gibt dafür kein Qt-Paket, und die
Oberfläche wäre auf dem 3B zu zäh. Eine Datei `SimpleVNA-…-Linux-aarch64.tar.gz` gibt es, sobald das Paket
gebaut und auf einem Pi erprobt ist. Die Einrichtung ist dann dieselbe wie unter Linux.

## Programm (macOS)

Noch nicht verfügbar. Wer einen Mac mit LiteVNA 64 hat und testen möchte, bitte [melden](../../../issues).

## Virenwarnung

SimpleVNA ist noch nicht digital signiert und neu. Windows kann deshalb „Der Computer wurde durch Windows
geschützt“ melden (dann **Weitere Informationen → Trotzdem ausführen**), und manche Virenscanner schlagen bei
so gebauten Programmen fälschlich an.

- Nur von der [Release-Seite](../../../releases/latest) laden.
- Prüfsumme vergleichen: `Get-FileHash .\SimpleVNA-Setup-<Version>.exe` und mit `SHA256SUMS.txt` vergleichen.
- Den Virenschutz nicht abschalten. Bei einem Fund nicht installieren, sondern [melden](../../../issues).

## Firmware auf das Gerät

Die Schritte unten gelten für den **Zeenko LiteVNA 64**. Zurück zur Werksfirmware geht jederzeit über den Bootloader
(siehe [Befund](FIRMWARE-BEFUND.md)). Beim NanoVNA-H4 geht es mit der Sicherung, die das Programm vorher anlegt. Für den **NanoVNA-F V2** (Beta) gibt es einen eigenen Abschnitt auf der Seite „Firmware & Updates“, sobald das Gerät angeschlossen ist (Einzelheiten in der [Geräteliste](GERAETE.md)); dort sichert das Programm die laufende SimpleVNA-Firmware, die Original-Firmware des Herstellers kann es nicht sichern. Firmware anderer Entwickler (DipStick und andere) liegt nicht in unserer Verantwortung. Alles gilt gleich für Windows, Linux, Raspberry Pi und Mac.

1. Akku laden. Gerät mit einem **Datenkabel** per USB anschließen und einschalten.
2. In SimpleVNA PC auf **Firmware & Updates** gehen, den Hinweis lesen und das Häkchen setzen.
3. **Neueste SimpleVNA-Firmware aufspielen** klicken und bestätigen. Eine andere Fassung (älter, DipStick, eigene Datei) wählst du in der **Firmware-Bibliothek** darunter und klickst **Markierte Firmware aufspielen**. Das Programm sichert vorher die Firmware, die gerade im Gerät läuft.
4. Läuft schon SimpleVNA auf dem Gerät, geschieht alles von selbst. Sonst bittet das Programm dich:
   Gerät ausschalten, **Multifunktionstaster gedrückt halten** und einschalten. Der Bildschirm bleibt schwarz.
5. Während des Schreibens nichts abziehen und nicht ausschalten. Danach startet das Gerät neu.

![Firmware & Updates](bilder/firmware.png)

Bricht das Schreiben ab: Gerät im schwarzen Zustand lassen und noch einmal **Firmware aufspielen** klicken.

## Aktualisieren

Gibt es eine neue Version, erscheint links unten **„Neue Fassung verfügbar“**. Geladen und installiert wird
erst, wenn du darauf klickst. Die Downloads werden mit der Prüfsumme der Veröffentlichung verglichen.
Die Suche beim Start lässt sich auf derselben Seite abschalten.

## Das Gerät wird nicht gefunden

Meistens ist es eine Kleinigkeit. Der Reihe nach prüfen:

1. Gerät einschalten und per USB anschließen. Manche Kabel laden nur und übertragen keine Daten, dann ein anderes Kabel nehmen.
2. **Am Gerät muss die Verbindung auf USB stehen.** Beim LiteVNA mit Hersteller-Firmware: `CONFIG`, `EXPERT SETTINGS`, `CONNECTION`, dort `USB` wählen (nicht die serielle Schnittstelle, auch UART genannt). Bei der Firmware 1.3.07 war es auf „Serial“ gestellt, dann antwortet das Gerät dem PC nicht.
3. Andere Messprogramme schließen (NanoVNA-App, ZeenkoVNA, …). Nur ein Programm darf den Anschluss benutzen.
4. Linux: Der Benutzer braucht Zugriff auf den Anschluss. Das .deb-Paket richtet das ein, danach einmal ab- und anmelden oder neu starten.
5. Gerät aus- und einschalten, Kabel neu stecken, in SimpleVNA „Verbinden“ drücken.

Hilft das nicht: im Programm „Feedback senden“. Die Meldung „Kein VNA gefunden“ listet die gefundenen USB-Geräte mit Kennung, das hilft bei der Suche.
