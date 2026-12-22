# Welches Gerät mit welcher Firmware? (Stand 20.12.2026)

So lesen: 
- **Geprüft** = von uns an einem echten Gerät ausprobiert (mit Datum und Firmware-Stand).
- **Läuft laut Rückmeldung** = ein Anwender hat gemeldet, dass es bei ihm funktioniert; von uns nicht selbst nachgeprüft. Es steht nur drin, was mit Gerät, Firmware-Stand und Programmversion gemeldet wurde.
- **Beta** = eingebaut, aber weder von uns noch von jemand anderem bestätigt.
- **Geht nicht** = bekannt, dass es nicht funktioniert.

Bestätigungen kommen über „Feedback senden“ im Programm, das Gerät, Firmware und Version automatisch beilegt.

| Gerät | Firmware-Stand | Messen mit SimpleVNA | Einschränkungen | Eigene SimpleVNA-Firmware |
|---|---|---|---|---|
| **Zeenko LiteVNA 64** | Werk 1.3.07 und 1.2; DipStick 2.0; SimpleVNA V2.1 | **Geprüft**, voller Umfang (Kalibrieren, Antenne, Kabel, S21, Bildschirmfoto, Akku) | Werk 1.4.10 startet auf der Platine 64-0.3.1 nicht | **Ja** (V2.1 veröffentlicht), mit Firmware-Bibliothek, Sicherung vor dem Aufspielen und Rückweg im Programm |
| **Zeenko LiteVNA 67** | wie 64 (nicht unterscheidbar) | Beta. Ein Anwender hat bestätigt: wird erkannt, Sweep bis 6 GHz und Kalibrierung laufen | Das Programm kann 64 und 67 nicht sicher trennen | **Nein**, Firmware-Funktion gesperrt |
| **Zeenko LiteVNA 62** (2,8-Zoll-Bildschirm) | wie 64 (nicht unterscheidbar) | Beta, nicht geprüft | Das Programm kann 62, 64 und 67 nicht sicher trennen | **Nein**, Firmware-Funktion gesperrt |
| **NanoVNA V2 / V2.2 (SAA2, SAA2N)** | NanoRFE oder DiSlord (Hauptversion 1) | Beta, nicht geprüft. Wird über die Geräteregister sicher erkannt, misst über den PC (Kalibrierung macht SimpleVNA), Bereich auf 50 kHz bis 3 GHz begrenzt | Keine Akkuanzeige; Bildschirmfoto nur mit DiSlord-Firmware; Messung bis 201 Punkte je Abschnitt | **Nein**, Firmware-Funktion gesperrt (würde das Gerät unbrauchbar machen) |
| **NanoVNA V2_2 / SAA-2N mit DipStick** (ukbodypilot, 4"; 2,8"-Fassung von miertink) | V2-0.9 (auf Basis DT-1.17) | Beta, nicht geprüft. Die Firmware behält das V2-Protokoll und meldet sich wie ein V2 (Hauptversion 1, Platine 2), wird also als NanoVNA V2 erkannt und misst über den PC (DipStick erlaubt vom PC bis 512 Punkte, SimpleVNA nimmt 201 je Abschnitt) | wie V2 | **Nein**, gesperrt (Rückweg und Update über den eigenen V2-Bootloader des Projekts) |
| **Zeenko SAA-2 mit SAA2-DipStick** (HJ4JCV, 1.0.0) | 1.0.0 | **Geht nicht**: Diese Firmware hat noch keine USB-Schnittstelle zum PC (laut Projekt geplant) | – | **Nein** |
| **NanoVNA V2 Plus** | wie V2 | Beta, nicht geprüft, bis 3 GHz | wie V2 | **Nein**, gesperrt |
| **NanoVNA V2 Plus4 / Plus4 Pro** | wie V2 | Beta, nicht geprüft, bis 4,4 GHz | wie V2 | **Nein**, gesperrt |
| **LiteVNA 64 mit DipStick-Firmware** (eriksalo) | V0.1 | Wird erkannt, misst nur am Gerät, kein PC-Betrieb | Vorzeichen der Reaktanz dort unsicher | Rückkehr zu SimpleVNA möglich (Bootloader) |
| **NanoVNA-H4** | Original 1.2.27, DipStick DT-1.17, SimpleVNA H4 1.0 | **Geprüft** (Windows; Linux nur Konsole und Sicherung) | SimpleVNA kalibriert selbst am PC (Rohwerte mit `cal off`), 1 bis 1500 MHz in einem Durchgang, auch PORT 2/S21 und Messplatz am Kabelende; am H4 geprüft (30 dB ±0,6 dB bis 1 GHz, Kabel 4,56 m, 1 nF, 33 µH) | **Ja, aber abgespeckt** (deutsch, mit Pflicht-Sicherung, Rückspielen getestet). Wegen des geschützten Werkskalibrier-Platzes ist nur ein Teil von DipStick drin: die DipStick-Menüs sind deutsch, die ca. 200 NanoVNA-D-Expertenmenüs bleiben englisch und Sonderfunktionen sind weggelassen. Wer den vollen Umfang will, nimmt DipStick oder die Originalfirmware (Sicherung davor); Linux, Pi, Mac in der Oberfläche noch nicht geprüft |
| **Sysjoint SV4401A** | 0.5.9 und 0.7.6 (empfohlen) | **Geprüft** unter Windows (SWR, Kabel, S21, Bauteile, Filter, geführte Kalibrierung, 0,05–4400 MHz, bis 1001 Punkte); unter Linux (x86_64) Erkennung und Messung geprüft, Oberfläche und Kalibrierung dort noch nicht; Raspberry Pi und Mac nicht geprüft | Kalibrierung liegt im Gerät, außerhalb des kalibrierten Bereichs falsche Werte; kein Bildschirmfoto, keine Akkuanzeige; Gerätemenü nicht deutsch; nach Firmware-Update ist die Kalibrierung weg | **Nein** (Firmware des Herstellers, kein Quelltext) |
| **NanoVNA-F V2** | Original | Beta, nicht geprüft. Wird über „info“ sicher erkannt, Bereich auf 50 kHz bis 3 GHz begrenzt | Kalibrierung im Gerät | **Nein** |
| **NanoVNA-F** (Original, BH5HNU) | flyoob bis 0.2.1 | Beta, nicht geprüft. Erkennung über „info“, Bereich bis 1,5 GHz, 101 Punkte je Abschnitt | Kalibrierung im Gerät | **Nein** |
| **NanoVNA-F V3** (Sysjoint) | Hersteller | Beta, nicht geprüft. Erkennung über „info“, Bereich 1 MHz bis 6 GHz, bis 801 Punkte | Kalibrierung im Gerät | **Nein** |
| **Sysjoint SV6301A** | Hersteller (0.7.x) | Beta, nicht geprüft. Erkennung über „info“, Bereich 1 MHz bis 6,3 GHz, bis 1001 Punkte | Kalibrierung im Gerät; geführte Kalibrierung wie beim SV4401A erst nach Test | **Nein** |
| **NanoVNA-F V2 mit DipStick** (Rev.C und Rev.D) | bis 0.17: kein USB. Ab 0.18-test1 (17.12.2026): USB-Konsole (Befehle info, version, scan mit Maske, data, pause, resume, vbat) | 0.17 und älter: **geht nicht**. 0.18-test: Beta, nicht geprüft; meldet sich als „NanoVNA-F_V2“ und wird als F V2 erkannt, Messung über `scan` mit bis zu 1024 Punkten | Kalibrierung im Gerät; außerhalb des kalibrierten Bereichs liefert `scan` unkorrigierte Werte, ohne das zu melden. S21 laut DipStick „experimentell“ | **Nein** |
| **NanoVNA-H, NanoVNA (Textprotokoll)** | verschieden | Beta, nicht geprüft | Kalibrierung im Gerät | **Nein** |

Plattformen: Messen geht auf Windows, Linux, Raspberry Pi 4/5 (64 Bit, Beta) und Mac (Beta). dfu-util (zum Sichern und Aufspielen der H4-Firmware) gehoert in jedes Paket und muss nicht installiert werden (Windows, Linux, Raspberry Pi und Mac).

Dein Gerät fehlt oder du hast eine andere Firmware? Über „Feedback senden“ melden, mit Gerät und Firmware-Stand.
