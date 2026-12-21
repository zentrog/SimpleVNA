# Änderungen

## Nächste Version (in Arbeit)

- **LiteVNA-Firmware: Fehler bei Zwei-Port-Messungen von 100 bis 300 MHz behoben.** Bei voller Sendeleistung (Stufe 3, +5 dBm am Sendebaustein) übersteuert der Empfänger ab 100 MHz bei einem starken Durchgang. Der Durchgang fiel dort von 1,6 auf 1,3, ein 30-dB-Dämpfungsglied wurde mit −28,5 bis −28,9 dB statt −30 dB gemessen (Sprung genau bei 100 MHz). Der Sendebaustein (MAX2871) wird für Messungen jetzt auf Stufe 2 (+2 dBm) begrenzt. Am Gerät nachgemessen: Durchgang über 80–320 MHz gleichmäßig, das 30-dB-Glied −30,0 dB (±0,1 dB) in allen Bereichen. Das Rauschen steigt oberhalb 100 MHz nicht merklich. Der H4 war nicht betroffen.
- **LiteVNA-Firmware, Test (noch nicht freigegeben):** Dauerstrich und FSK als Befehle über das PC-Protokoll (Register 0x50 Frequenz, 0x60 Hub, 0x64 Takt in ms, 0x66 Modus 0/1/2, schaltet nach 2 Minuten ohne Befehl selbst ab). Grundlage für einen späteren Messsender. Am IC-705 geprüft: Träger und vier Stufen im Abstand von rund 7 dB sichtbar, die Zuordnung zu dBm ist nicht geeicht.

- **NanoVNA-H4 und NanoVNA-H: SimpleVNA kalibriert jetzt selbst (am echten H4 geprüft).** Das Programm schaltet das Gerät mit `cal off` auf Rohwerte und rechnet Offen/Kurzschluss/Dummy (und bei Bedarf Isolation und Durchgang für PORT 2) selbst. Die Kalibrierung wird je Gerät auf dem PC gespeichert und hängt nicht mehr davon ab, was in den Speicherplätzen des Geräts steht. Beim Trennen stellt das Programm `cal on` wieder her (nach einem Absturz bleibt das Gerät bis zum Aus- und Einschalten im Rohmodus). Gemessen: Dummy nach der Kalibrierung |S11| 0,0005 im Mittel, 30-dB-Glied −29,9 bis −30,0 dB von 0,5 bis 900 MHz (PORT 2 am H4 funktioniert damit). Neuer Kalibrierbereich „Bis 1,5 GHz (NanoVNA-H, H4)“, die Auswahl zeigt nur Bereiche, die das verbundene Gerät kann. Fix: Der Platz 3 (Messplatz-Kalibrierung) wird beim normalen Messen nicht mehr stillschweigend gewählt (Anzeige „unbrauchbare Werte“ bei 1,5 bis 30 MHz). Danach über die echte Oberfläche am H4 durchgespielt (alle fünf Schritte Offen, Kurzschluss, Dummy, Isolation, Durchgang, 1 bis 1500 MHz): Durchgang-Gegenprobe 0,00 dB (±0,17 dB), 30-dB-Glied -29,9 dB bis 150 MHz, -30,1 bis -30,3 dB bis 1 GHz, im Mittel -30,6 dB bis 1,5 GHz; Kabelprüfung am offenen RG-316: 4,56 m (wie am SV4401A); Tiefpass 50 MHz: durchlässig bis 50 MHz (-0,2 dB), -3 dB bei 76 MHz, 100 MHz -57 dB. Nicht geprüft: Linux, Pi, Mac.
- **Bauteile am NanoVNA-H4 und Verwandten:** Die Seite meldete dort immer „Bitte zuerst kalibrieren“, weil sie nur die Kalibrierung auf dem PC prüfte. Bei Geräten mit eigener Kalibrierung (H, H4, SV4401A, F V2) misst sie jetzt, und das Gerät kürzt den Bereich selbst auf den kalibrierten Platz (z. B. Messplatz 1 bis 30 MHz). Ein Hinweis nennt den tatsächlich gemessenen Bereich. Ist nichts passend kalibriert, kommt die Meldung des Geräts mit den kalibrierten Bereichen. Nicht am Gerät geprüft.
- **Assistenten, die PORT 2 und Durchgang brauchen (z. B. PL-Brücke):** Bei Geräten mit eigener Kalibrierung sagt das Programm jetzt klar, dass die Messung mit diesem Gerät nicht möglich ist und warum, statt „PORT 2 mitkalibrieren“ zu verlangen, was dort nicht geht. Der LiteVNA ist unverändert.

## 1.15 (20.12.2026)

- **Neuer Assistent „PL-Brücke, Stecker und Adapter prüfen“ (Gruppe Kabel):** Misst eine kurze Verbindung wie eine PL-Doppelkupplung oder ein PL-Kabelstück im Durchgang (PORT 1 → Brücke → PORT 2, kalibriert mit Durchgang). Bewertet getrennt bis 30 MHz (Kurzwelle, CB), bis 150 MHz (2 m) und bis 450 MHz (70 cm) den Verlust und die Anpassung, meldet fehlenden Durchgang (offen oder Kurzschluss), erkennt Sprünge in der Kurve als möglichen Wackelkontakt und warnt, wenn die Messung unglaubwürdig ist (mehr Leistung am Ausgang als am Eingang, meist schlechte Kalibrierung). Die Grenzwerte sind Richtwerte für kurze Stücke samt Messadaptern, keine Normwerte. Mit künstlichen Messwerten geprüft (6 neue Prüfungen, Fenster offscreen), noch nicht an einer echten Brücke am Gerät erprobt.
- **NanoVNA V2, V2.2 (SAA2/SAA2N), V2 Plus und V2 Plus4 (Beta, noch nicht an echten Geräten geprüft):** Diese Geräte sprechen dieselbe Sprache wie der LiteVNA und melden dieselbe USB-Kennung. SimpleVNA liest jetzt beim Verbinden die Kennungsregister (Bauart, Platine, Firmware-Hauptversion) und erkennt sie damit sicher: Firmware-Hauptversion 1 ist ein NanoVNA V2, die Platine sagt welcher (0 bis 2 = V2/V2.2, 3 = V2 Plus, 4 = V2 Plus4). Gemessen wird wie beim LiteVNA über den PC, die Kalibrierung macht SimpleVNA. Der Messbereich wird auf das begrenzt, was das Gerät kann (bis 3 GHz, beim Plus4 bis 4,4 GHz). Dem V2 schickt das Programm keine Textbefehle, keine LiteVNA-Sonderbefehle (Kalibrierschritt, Akku) und beendet beim Trennen den USB-Betrieb. Akkuanzeige gibt es nicht, ein Bildschirmfoto nur mit der Firmware von DiSlord.
- **DipStick auf dem NanoVNA V2_2 / SAA-2N** (ukbodypilot V2-0.9, 4"; 2,8"-Fassung von miertink; Ordner NANOVNA_V2 bei HamRadioDude noch unveröffentlicht): behält laut Quelltext das V2-Protokoll und dieselben Kennungsregister, wird daher wie ein NanoVNA V2 erkannt und gemessen. Nicht am Gerät geprüft. Die SAA2-DipStick-Firmware von HJ4JCV für den Zeenko SAA-2 hat noch keine USB-Schnittstelle, damit kann SimpleVNA nicht messen (in GERAETE.md vermerkt).
- **NanoVNA-F, NanoVNA-F V3 und Sysjoint SV6301A (Beta, nicht an echten Geräten geprüft):** werden jetzt über die Antwort auf „info“ sicher erkannt und lassen sich ohne „Ich bin sicher“ verbinden. Gemessen wird wie beim SV4401A mit der Kalibrierung im Gerät. Der Messbereich wird auf das gekürzt, was das Gerät kann (F bis 1,5 GHz, F V2 bis 3 GHz, F V3 1 MHz bis 6 GHz, SV6301A 1 MHz bis 6,3 GHz). Firmware aufspielen bleibt für alle gesperrt.
- **Nur messen, was die Hardware kann (alle Geräte, alle Plattformen):** Jedes Geräteprofil hat seinen Frequenzbereich (z. B. LiteVNA 50 kHz bis 6,3 GHz, H/H4 bis 1,5 GHz, SV4401A bis 4,4 GHz, V2 bis 3 GHz). Ist ein Gerät verbunden, lassen sich die Frequenzfelder auf den Messseiten (Antenne, Filter, Anleitungen, Experte) nur noch innerhalb dieses Bereichs einstellen; ohne Gerät und auf der Bau-Seite (reine Rechnung) bleibt alles frei. Zusätzlich prüft das Programm vor jeder Messung: Liegt der Bereich ganz außerhalb, wird nicht gemessen und die Meldung nennt den möglichen Bereich. Ragt er nur hinaus (z. B. die Vorauswahl „bis 6,3 GHz“ an einem 3-GHz-Gerät), wird auf den möglichen Teil gekürzt und links „Bereich auf das Gerät gekürzt“ angezeigt. Ist das Modell nicht sicher erkannt, gilt der Bereich, den alle in Frage kommenden Geräte können. Folge für H/H4 mit DiSlord-Firmware: über 1,5 GHz misst SimpleVNA nicht mehr (Herstellerangabe). Ohne Gerät geprüft (Prüfskript im Fenster, offscreen); LiteVNA 64 danach unverändert (Erkennung, Akku, Messungen bis 6 GHz).
- **NanoVNA-F V2 mit DipStick 0.18 (Testversionen ab 17.12.2026):** Diese Fassungen haben eine USB-Konsole (laut Quelltext getestet auf Rev.C). Sie melden sich als „NanoVNA-F_V2“ und werden als F V2 erkannt. SimpleVNA fragt dort keine Kalibrierplätze ab (die gibt es nur bei H und H4, der F V2 kennt `recall` nicht). Nicht am Gerät geprüft, ein Tester mit Rev.C und 0.18 ist in Aussicht.
- **Fix: NanoVNA-F V2 wurde nie sicher erkannt.** Der Gerätename aus NanoVNA-Saver heißt „NanoVNA-F_V2“, das Programm suchte nach „NanoVNA_F_V2“. Behoben.
- **Schutz beim Firmware-Aufspielen:** Ein NanoVNA V2 wird auf der Seite „Firmware & Updates“ erkannt und abgewiesen, die LiteVNA-Firmware würde ihn unbrauchbar machen. Grenze: Ein V2, der schon von Hand im Bootloader steht, meldet sich dort genauso wie ein LiteVNA und ist dann nicht zu unterscheiden.
- **LiteVNA 62 (Beta):** als mögliches Gerät neben 64 und 67 eingetragen. Die drei melden sich gleich und sind nicht zu trennen; Firmware aufspielen bleibt nur nach Bestätigung „LiteVNA 64“ möglich.
- **Fix (Windows): LiteVNA wurde als „unbekannt“ geführt.** Mit dem Windows-Treiber „USB Serial Port“ liefert pyserial keine USB-Kennung (VID/PID steht nur in der Hardware-ID). Die Erkennung sah deshalb 0000:0000, und die Liste der angeschlossenen LiteVNA blieb leer. Die Kennung wird jetzt notfalls aus der Hardware-ID gelesen. Am echten LiteVNA 64 (V1.8, HW 64-0.3.1, Windows) geprüft: wird jetzt sicher als „LiteVNA 64“ erkannt, Akku 4,04 V, Messungen 1–30 MHz und 100–6000 MHz in Ordnung. Linux, Pi und Mac liefern die Kennung direkt, dort ändert sich nichts.
- **LiteVNA-Firmware V1.9 (gebaut, noch NICHT am Gerät geprüft):** Ideen aus der neuen Hersteller-Firmware selbst umgesetzt (nichts aus deren Binärdatei übernommen) und vier DipStick-Neuerungen von Hand übertragen:
  - Neue Seite **Einstellungen > Gerät & SD-Karte**: Kalibrierungen sichern/laden, ganze Firmware als `FLSHnnnn.BIN` auf SD sichern, **Update von SD** (`UPDATE.BIN`, nur SimpleVNA-Firmware, wird erst in der zweiten Flash-Hälfte abgelegt und geprüft, dann kopiert), **SD formatieren** (FAT32), Takt-Korrektur (ppm) und Akku-Korrektur (mV), Startverhalten (Menü oder zuletzt benutzte Ansicht samt Frequenz), Zahl der Neustarts durch den Wächter. Gefährliches braucht einen zweiten Druck.
  - **Erweitert > Bauteil & Anpassung:** am Marker Impedanz, SWR, Ersatz als Serie/Parallel (L oder C mit R), Güte Q und zwei L-Anpassungen auf 50 Ω.
  - **Robuster Start:** Startet der 24-MHz-Quarz nicht, läuft das Gerät mit Warnung im Notbetrieb weiter und versucht es alle 5 s erneut. Der Taktbaustein Si5351 wird bei Fehlern bis zu dreimal neu angesprochen. Der Wächter zählt Neustarts nach Hängern und merkt sich, bei welcher Startstufe es passierte (Anzeige beim Start und Konsolenbefehl `boot`).
  - **PC-Betrieb strenger:** Das Gerät lehnt Frequenzbereiche außerhalb von 50 kHz bis 6,3 GHz und unmögliche Punktzahlen ab und meldet das sofort, statt zu hängen; ein Messpunkt, der nach 2 s nicht kommt, wird als fehlend markiert. SimpleVNA zeigt dann „Das Gerät hat den Bereich … abgelehnt“.
  - Aus DipStick: Taster **hineindrücken** = auswählen, gedrückt halten = zurück (#338); schnellere Messung, wenn nur S11 gebraucht wird (#337); bei unbekanntem Kalibrierbereich wird „Nur dieses Band“ vorgeschlagen (#295). #279 (nach dem PC weitermessen) macht unsere Firmware schon: 3 s nach dem letzten PC-Befehl geht es auf den eigenen Bildschirmen weiter.
  - Neue Konsolenbefehle: `boot`, `tcxo`, `vbatofs`, `fwdump`, `sdformat yes`, `sdupdate yes`.
  - Update von SD abgesichert: Löschen, Schreiben und ein vollständiger Vergleich laufen als Ganzes bis zu dreimal. Klappt es nicht, wird der Anfang des Programms wieder gelöscht, damit nie ein halbes Programm startet; das Gerät bleibt dann beim Bootloader (Taster beim Einschalten), von dem aus sich jede Firmware aufspielen lässt.
- **Korrekturen nach zwei unabhängigen Prüfberichten (alle Systeme, reines Python):**
  - **Kabel prüfen reicht jetzt wirklich so weit wie angegeben:** Die Auswertung warf die Hälfte der möglichen Entfernung weg, bei RG-58 war bei etwa 99 m Schluss. Jetzt etwa 178 m (VF 0,66) bzw. 229 m (VF 0,85). Die Ergebnisliste nennt die Reichweite der Messung, und ein Echo am Rand wird nicht als Länge ausgegeben.
  - **Bauteil prüfen:** Gesunde Kondensatoren ab etwa 1 nF wurden als „Kurzschluss, defekt“ gemeldet, weil nur geprüft wurde, ob |Z| über alle Frequenzen klein ist (das ist bei HF normal). Jetzt zählen die tiefsten Frequenzen; ist ein Kondensator dort schon fast 0 Ω, heißt es „defekt oder zu groß für diese Messung“ mit Hinweis auf die Multimeter-Prüfung. Der Aufdruck „100nF“ wird nicht mehr als Toleranz F (±1 %) gelesen.
  - **Nie ein falsches Band auswerten:** Bei Geräten mit eigener Kalibrierung (H4, SV4401A) maß das Programm einen anderen Kalibrierbereich, wenn keiner den Wunschbereich traf (z. B. 1–30 MHz statt 2 m), und die Auswertung beschriftete das mit dem gewünschten Band. Jetzt wird dann nicht gemessen. Antennenurteil, Ratschläge, LoRa-Prüfung und Mantelwellensperre sagen ausdrücklich „nicht gemessen“, statt fehlende Bandteile mit Nachbarwerten zu füllen. Ein Teilband ergibt nicht mehr „im ganzen Band senden“.
  - **Mantelwellensperre:** Kommt praktisch nichts an PORT 2 an (Leitung offen), meldet die Anleitung „Kein Durchgang“ statt einer scheinbar hervorragenden Sperre.
  - **Kalibrierung:** Wird an einer Frequenz Offen und Kurz verwechselt oder sind Durchgang und Isolation gleich, sagt die Prüfung jetzt die Frequenz. Eine solche Datei wird beim Laden abgelehnt statt später abzustürzen. Ein vom Gerät abgelehntes `recall` gilt nicht mehr als geladen.
  - **Frequenzachse:** Das Programm rechnet mit demselben ganzzahligen Schritt wie das Gerät (vorher bis zu 199 Hz Versatz am Ende). Zu schmale Bereiche für die Punktzahl werden abgelehnt. Logarithmische Messungen legen erst den Bereich fest und teilen dann (vorher konnte die Achse rückwärts laufen). Geräte mit Mindestpunktzahl (SV4401A: 101) messen kleine Punktzahlen (z. B. Ton-Abstimmung mit 5 Punkten) mit der Mindestzahl und rechnen um.
  - **Filter:** −3-dB-Grenze wird zwischen den Messpunkten bestimmt; Schnellauswertung und Experten-Analyse zeigen jetzt denselben Wert.
  - **Touchstone-Import:** nur S-Parameter (keine Z/Y-Dateien als S11), nur 3 oder 9 Spalten, mindestens 2 Punkte, unendliche Werte werden abgelehnt.
  - **Flashen:** Beim LiteVNA bricht das Programm ab, wenn mehrere Geräte angeschlossen sind. Beim H4 werden zwei Geräte im Update-Modus ohne Seriennummer nicht mehr als eines gezählt.
  - **Rückmeldung:** Nach erfolgreichem Senden meldet ein eigenes Fenster deutlich „Deine Meldung ist angekommen“, danach schließt sich das Feedback-Fenster (Wunsch von Andreas). Gesendet wird genau der angezeigte Technik-Text. Der Datenschutztext sagt genauer, wann die Prüfsumme der Internetadresse gelöscht wird; die Textlänge (5000 Zeichen) steht dabei.
  - **Neu: automatische Prüfungen** `pc/tests/test_messung.py` (26 Fälle, ohne Gerät). Sie laufen in der CI für Linux x86_64, Linux ARM64 und macOS und beim Windows-Bau mit `bauen.py`.
  - **Doku:** docs/FIRMWARE-BEFUND.md auf den Stand gebracht (überarbeitete Hersteller-1.4.10 läuft auf HW 64-0.3.1).
  - **Weitere Punkte aus den Berichten erledigt:**
    - "Alle Bänder" bricht nicht mehr beim ersten nicht messbaren Band ab. Solche Bänder stehen als "nicht gemessen" mit Grund in der Liste, nur teilweise gemessene als "(nur Teil gemessen)"; beide zählen nie als "gut".
    - Firmware: **HALT** friert nur einen vollständigen Durchlauf ein. Wird mitten im Durchlauf gedrückt, zeigt die Taste "MOMENT", bis der Durchlauf fertig ist; Bild und S2P-Datei mischen nie zwei Durchläufe.
    - Firmware: Startet der PC mitten in einem Punkt einen neuen Sweep, wird der alte Messwert verworfen statt dem neuen Sweep zugeordnet.
    - Firmware: Eine Datei auf der SD-Karte (zum Beispiel Kalibrier-Sicherung) wird erst ersetzt, wenn die neue komplett geschrieben ist. Bei voller Karte oder Schreibfehler bleibt die alte Datei erhalten.
    - Firmware: **SD formatieren** ist deutlich schneller. Karten ab 2 GB bekommen wie beim Formatierer der SD Association 32-KB-Blöcke (vorher 8 KB, viermal so große Tabellen), und die leeren Tabellen werden in einem Zug statt Sektor für Sektor geschrieben. Auf einer 16-GB-Karte dauerte es vorher mehrere Minuten.
    - Firmware: **Update von SD mit Dateiauswahl.** Unter Gerät & SD-Karte listet das Gerät alle `.BIN` auf der Karte (mit langen Windows-Namen). AUF/AB wählt, darunter steht, was die Datei ist: SimpleVNA (mit Version), andere LiteVNA-Firmware (Hersteller, DipStick, mit Version) oder eine eigene Sicherung `FLSHnnnn.BIN` (daraus wird nur der Programmteil aufgespielt, der Bootloader bleibt unberührt). Zweimal OK spielt sie auf. Abgelehnt werden Dateien, die keine LiteVNA-Firmware sind (z. B. H4), Firmware mit zu hoch eingestelltem Takt (264 MHz) und Dateien, deren Name auf LiteVNA 62 oder 67 lautet (deren Bilder sind am Inhalt nicht vom 64er zu unterscheiden). Zurück zu SimpleVNA geht von SD nur, wenn die andere Firmware selbst von SD aktualisieren kann; sonst wie bisher über den Bootloader und den PC.
    - **SD-Karte über USB** (Seite **Gerät**, Abschnitt "SD-Karte im Gerät"): Dateien auf der Karte des LiteVNA auflisten, auf den PC holen, draufladen (zum Beispiel eine Firmware für "Update von SD") und löschen, über die normale USB-Verbindung ohne Umschalten am Gerät und ohne Treiber. Jede Übertragung wird mit CRC-32 geprüft; hochgeladene Dateien ersetzen eine gleichnamige erst, wenn sie vollständig sind, und werden zur Kontrolle zurückgelesen. Braucht die SimpleVNA-Firmware ab V1.9 (neue Konsolenbefehle `sdls`, `sdput`, `sddel`, `sdget` jetzt mit Prüfsumme). Reines Python, gleich für Windows, Linux, Raspberry Pi und Mac; Prüfung ohne Gerät in `pc/tests/test_sdkarte.py` (auch in der CI). Auf dem Gerät noch nicht durchgetestet.
    - Selbst-Aktualisierung (Linux, Raspberry Pi, Mac): Der Ordner der alten Fassung (`.alt`) bleibt liegen, bis die neue Fassung einmal gestartet ist, und wird erst dann entfernt. Windows aktualisiert über das Setup und ist nicht betroffen.
    - Sichern/Wiederherstellen: Beide benutzen dieselbe Regel, welche Dateien dazugehören; eine Sicherung lässt sich also immer auch einspielen. Wird alles zusammen zu groß, kommt eine Meldung statt einer unbrauchbaren Sicherung. Beim Einspielen wird jede Datei erst ganz geschrieben und dann getauscht, nie halb. Gilt gleich für Windows, Linux, Raspberry Pi und Mac.
  - Noch offen aus den Berichten (Randfälle, nicht geändert): zwei gleiche Geräte ohne Seriennummer teilen sich die Kalibrierzuordnung; Messplatz-/Port-Kalibrierung beim Seitenwechsel nicht in jedem Fall getrennt.
  - Plattformen: Die Firmware läuft im Gerät und ist für alle Systeme gleich. Der PC-Teil (Meldung bei abgelehntem Bereich) ist reines Python und gilt gleich für Windows, Linux, Raspberry Pi (Beta) und Mac (Beta). Update von SD geht nur bei 1 MB Flash (LiteVNA 64); auf einem Chip mit 512 KB lehnt die Firmware es ab.
- **Plattformen:** reiner Python-Teil ohne Systembesonderheiten, gilt gleich für Windows, Linux, Raspberry Pi (Beta) und Mac (Beta). Geprüft: Erkennungslogik ohne Gerät und der LiteVNA 64 mit der neuen Erkennung (Windows). Kein Test an einem echten NanoVNA V2 oder LiteVNA 62 auf irgendeinem System.

## 1.14 (20.12.2026)

- **Firmware-Hinweise genauer (alle Systeme):** Die Seite Firmware sagt jetzt, was auf einem Gerät (Hardware 64-0.3.1) geprüft ist: Rückkehr zu den Hersteller-Versionen 1.2, 1.3.07 und 1.4.10 geht. Nach einem Firmware-Wechsel muss einmal neu kalibriert werden (die Kalibrierungen im Gerät werden absichtlich abgelehnt). Bei der Hersteller-Firmware 1.3.07 war am Gerät unter CONFIG, EXPERT SETTINGS, CONNECTION die serielle Schnittstelle (UART) gewählt, dann antwortet es dem PC nicht. Mit USB gewählt wird es erkannt und misst (geprüft). Die Meldung „Kein VNA gefunden“ nennt diesen Weg jetzt. Die Hersteller-Firmware ab 2026 nimmt den Bootloader-Befehl vom PC nicht an: Bootloader dort im Menü (CONFIG, EXPERT SETTINGS, MORE, BOOTLOAD, RESET AND ENTER BOOT) oder mit der Jog-Taste beim Einschalten starten.
- **NanoVNA-H4: Sichern und Zurückspielen** (Seite „Firmware & Updates“, Abschnitt „NanoVNA-H4“): liest den ganzen Speicher des H4 über den Update-Modus (DFU) und legt ihn als Sicherung mit Datum, Firmware-Version und Gerätekennung ab. Mehrere Sicherungen sind möglich; zurückgespielt wird nur auf das Gerät, zu dem die Sicherung gehört. Das Programm schaltet den H4 selbst in den Update-Modus (Befehl `reset dfu`), sonst führt es durch den Handgriff. Auf dem echten H4 durchgespielt (Sichern, andere Firmware, Zurückspielen, Vergleich Byte für Byte). Windows braucht einmalig den WinUSB-Treiber für „STM32 BOOTLOADER“ (Zadig), das Programm erklärt es.
- **NanoVNA-H4: SimpleVNA-Firmware aufspielen:** deutsche Firmware auf Basis von DipStick, mit Pflicht-Sicherung davor. Die Werkskalibrierung des H4 bleibt unberührt (Bild höchstens bis 0x08023800).
- **Erkennung der Firmware auf dem H4:** SimpleVNA, DipStick oder Original, angezeigt neben dem Gerätenamen.
- **LiteVNA mit DipStick-Firmware (eriksalo, USB 1209:0001 „AetherVNA“):** wird erkannt und verständlich beschrieben (misst nur am Gerät, kein PC-Betrieb), statt „Kein VNA gefunden“. Der Flasher kann das Gerät für die Rückkehr zu SimpleVNA in den Bootloader schalten. Am echten Gerät geprüft (Hin und zurück).
- **Geräte mit eigener Kalibrierung (H4, SV4401A):** Liegt der gewünschte Bereich nur teilweise im kalibrierten Bereich des Geräts, misst SimpleVNA nur dort und die Seitenleiste zeigt „Nur Teilbereich kalibriert“ (Tooltip erklärt es). Liegt er ganz außerhalb, kommt die Meldung mit den kalibrierten Bereichen. Der H4 schaltet dafür selbst den passenden Kalibrierplatz ein.
- **Sysjoint SV4401A (Beta, an echtem Gerät geprüft):** Getestet mit den Firmware-Ständen **0.5.9** (Juli 2024) und **0.7.6** (empfohlen; Update über den virtuellen USB-Stick des Geräts, Strg beim Einschalten halten). Gemessen: SWR, Kabellänge, S21 mit 30-dB-Dämpfungsglied, 0,05 bis 4400 MHz mit 101 und 1001 Punkten. Mit 0.7.6 war unter Windows eine Anpassung nötig (der COM-Port ließ sich nicht umstellen, außerdem meldet das Gerät nach jedem Scan „scan failed“; SimpleVNA wiederholt den Scan jetzt bis zu dreimal). Das Gerät rechnet die Kalibrierung selbst; Menü am Gerät gibt es nicht auf Deutsch (Englisch unter CONFIG/LANGUAGE), nach einem Firmware-Update ist die Kalibrierung gelöscht. Die Firmware-Version des Geräts (zum Beispiel 0.7.6) wird jetzt ausgelesen und angezeigt. Andere Firmware-Stände: nicht geprüft. Windows geprüft; unter Linux (x86_64) sind Erkennung und Messung geprüft (WLAN-Antenne, Resonanz identisch zu Windows), die Oberfläche und die geführte Kalibrierung dort noch nicht; Raspberry Pi und Mac noch nicht mit diesem Gerät.
- **Fix (Linux):** Der Zusatz für den SV4401A in der Schnittstelle (`NanoVNASaver/Hardware/Serial.py`) kannte den Parameter `force_update` des aktuellen pyserial nicht. Unter Linux ließ sich dadurch kein Gerät öffnen. Behoben, gilt für alle Plattformen.
- **Firmware V1.8 für den LiteVNA 64 (neuer „PC-Betrieb“-Bildschirm):** Während das Programm am PC misst, zeigt das Gerät einen eigenen Bildschirm mit Logo, Fortschritt und dem aktuellen Kalibrierschritt, in den Farben des am Gerät gewählten Farbschemas. Sonst keine Änderung an der Messung. Die Firmware wird über „Updates“ aufgespielt; ein Rückweg zur Werksfirmware bleibt möglich. Am Gerät erprobt auf Hardware 64-0.3.1 (Bildschirm gesehen, Messung vom PC aus geprüft); andere Hardware-Versionen sind nicht geprüft. Bei Problemen hilft die V1.7 aus dem Release 1.13, bitte über „Feedback senden“ melden.
- **Geführte Kalibrierung am Gerät (Sysjoint SV4401A):** Die Seite „Kalibrieren“ richtet sich nach dem angeschlossenen Gerät. Beim SV4401A führt SimpleVNA durch Open, Short, Load und Thru, stößt jeden Schritt am Gerät an, wartet auf dessen Bestätigung, schließt mit `cal done` ab und legt das Ergebnis im Speicherplatz 0 des Geräts ab. Kalibriert wird immer der ganze Bereich (50 kHz bis 4,4 GHz, 1001 Punkte). Am echten Gerät durchgespielt (Windows). Andere Geräte der NanoVNA-Familie bleiben bei „am Gerät selbst kalibrieren“, bis die Befehle dort geprüft sind.
- **Kalibrierpunkt „Messplatz“ unter „Kalibrieren“:** Erklärt Anfängern, warum ein Messkabel mit Klemmen mitkalibriert werden muss, und führt durch die Kalibrierung am Kabelende (Klemmen offen, Klemmen zusammen, 50-Ohm-Widerstand dazwischen). Das Programm merkt sich, ob gerade die Messplatz- oder die normale Port-Kalibrierung gilt, und zeigt es links unten an. Zuerst für den SV4401A; LiteVNA folgt (auf allen Plattformen gleich). Noch nicht an echtem Gerät geprüft.
- **Zwei Kalibrierungen im Gerät (SV4401A), automatisch umgeschaltet:** „Normal“ (am Geräteanschluss) und „Messplatz“ (am Ende des Messkabels) haben je einen eigenen Speicherplatz. SimpleVNA schaltet selbst um: Bauteile messen mit Messplatz, alle anderen Seiten mit der normalen Kalibrierung, auch kurz vor jeder Messung. Die Seitenleiste zeigt „Normale Kalibrierung aktiv“, „Messplatz-Kalibrierung aktiv“ oder „Bitte über SimpleVNA kalibrieren“; der Tooltip nennt beide Plätze. Die Auswahl verhindert, dass ein Platz den anderen überschreibt. Nach `recall` wartet das Programm, bis das Gerät wieder antwortet, und versucht beim Verbinden mehrfach.
- **Messplatz-Kalibrierung auch für den LiteVNA (und alle Geräte, die der PC kalibriert):** Unter „Kalibrieren“ gibt es den Punkt „Messplatz“ jetzt auch hier. Er kalibriert am Ende des Messkabels (Klemmen offen, Klemmen zusammen, 50-Ohm-Widerstand) und wird als eigene Datei gespeichert, die normale Kalibrierung bleibt erhalten. SimpleVNA schaltet beim Messen selbst um (Bauteile: Messplatz, sonst normal); die Seitenleiste zeigt „Kalibriert (Messplatz)“. Auf allen Plattformen gleich. Noch nicht am echten LiteVNA geprüft. **NanoVNA-H4** (SimpleVNA- oder DipStick-Firmware): Seit die PC-Kalibrierung den H4 abdeckt (siehe oben), läuft der Messplatz am H4 wie bei der Lite über den PC: eigene Datei, keine Geräte-Speicherplätze. Am echten H4 über die Oberfläche durchgespielt: Kondensator "102" 1,05 nF bei 1 MHz, Spule "330" 32,0 µH bei 1 MHz (Eigenresonanz etwa 10 MHz). Für andere Geräte, die selbst kalibrieren, folgt es, sobald deren Kalibrierbefehle geprüft sind.
- **Speicherort für Bilder, Messdaten und Protokolle:** Alle Speichern-Fenster beginnen jetzt in `Dokumente/SimpleVNA` (nicht mehr im Programmordner). Unter „Aussehen“ lässt sich der Ordner ändern, zurücksetzen und öffnen. Gilt auf allen Plattformen.
- **Seite „Gerät“ fragt selbst ab:** Beim Öffnen werden Gerät, Firmware und Akku abgefragt. Geräte ohne Akkuanzeige (SV4401A) sagen das ausdrücklich.
- **„Bildschirm abholen“ bei Geräten ohne diese Funktion:** zeigt nur noch die Meldung, die Verbindung bleibt bestehen.
- **Warnung „Bereich nicht kalibriert“:** kam beim SV4401A fälschlich, obwohl das Gerät 50 kHz bis 4,4 GHz kalibriert hat. Behoben (PC-Kalibrierung zählt bei Geräten mit eigener Kalibrierung nicht).
- **Bauteile:** Q wird über 300 nicht mehr als Fantasiezahl angezeigt, sondern mit Erklärung; Hinweis, dass die Eigenresonanz von der Länge der Anschlussdrähte abhängt.
- **Messprotokoll:** nennt Gerätenamen und Firmware.
- **Fix:** Die Kalibrierung blieb bei Schritt 3 hängen (zwei Methoden `check`, seit 1.11).
- **Fix Linux/Raspberry Pi:** Das Aufspielen der Firmware bricht nicht mehr wegen einer Fehlmeldung des Systems („bereit zum Lesen“) ab, es wird wiederholt.
- **Plattformen:** Windows, Linux, Raspberry Pi, Mac. dfu-util (H4 sichern und aufspielen) liegt in allen Paketen, auch bei Linux (.deb und tar.gz, x86_64 und arm64) und Mac: es wird beim Paketbau aus dem Quelltext gebaut und mitgeliefert, nichts ist nachzuinstallieren. Noch nicht an einem H4 unter Linux-Paket und Mac geprueft. Die deutsche H4-Firmware liegt in allen Paketen. Unter Linux und Mac noch nicht am Gerät geprüft.

## 1.13 (18.12.2026)
- **Wichtig: Phase der Messung korrigiert (Firmware 1.7).** Bei der Firmware 1.6 und Ã¤lter war bei S11 und S21 die Phase gespiegelt: Blindanteile hatten das falsche Vorzeichen (ein Kondensator sah wie eine Spule aus, Smith-Diagramm gespiegelt, â€žwirkt wie Spule/Kondensatorâ€œ vertauscht, InduktivitÃ¤t im Bau-Assistenten negativ). **Betrag, ROS, Frequenz und KabellÃ¤nge waren davon nicht betroffen.** Mit Firmware 1.7 stimmt das Vorzeichen, belegt mit Kondensator, Spule und 10-m-Kabel (siehe `docs/MESSNACHWEIS.md`).
- **Bitte neu kalibrieren:** Nach dem Firmware-Update sind die im GerÃ¤t gespeicherten Kalibrierungen (auch die der Zwei-Port-Seite) absichtlich ungÃ¼ltig; das GerÃ¤t sagt â€žErst kalibrierenâ€œ. Auch am PC werden Ã¤ltere Kalibrierungen fÃ¼r GerÃ¤te mit Firmware ab 1.7 nicht mehr benutzt, die Statuszeile zeigt â€žBitte neu kalibrieren (neue Firmware)â€œ. Kalibrierungen mit anderer Firmware oder anderen VNAs bleiben unberÃ¼hrt.
- **KabelprÃ¼fung am GerÃ¤t:** zeigte bei einem offenen Kabel â€ž0,00 m / offenâ€œ (gleiche Ursache). Jetzt 9,75 m bei einem 10-m-RG-58. Findet sie kein Kabelende (zum Beispiel Ende an Port 2 statt offen), steht jetzt „Kein Kabelende gefunden“ und der Hinweis, das ferne Ende offen zu lassen, nicht an Port 2.
- **Kabelliste am Gerät:** Die Kabelprüfung kennt jetzt 16 statt 9 Kabeltypen (neu: RG-142, RG-179, RG-402, LMR-195, LMR-600, Ecoflex 10, Ecoflex 15). Die Liste passt sich dem Bildschirm an, scrollt mit der Auswahl mit (Tasten und Antippen) und zeigt oben die Stelle („3 / 16“). Mit EIGEN gibt es weiter einen frei eingebbaren Verkürzungsfaktor. Mehr als 16 Typen sind nicht möglich, weil das Gerät die Auswahl in 4 Bit speichert.
- **Messnachweis:** neues Dokument `docs/MESSNACHWEIS.md` mit den Messungen, die zur Korrektur gefÃ¼hrt haben (Kondensator, Spule, Kabel, Frequenzachse mit geeichtem Generator, S21 mit 30-dB-Glied, Tiefpass 74 MHz, Messgrenze), und mit den bekannten Grenzen (u. a. 3 GHz auf der normalen GerÃ¤tanzeige, AusreiÃŸer bei S21 zwischen 1 und 3 GHz).
- **„Nicht erkannt“-Diagnose:** Findet das Programm kein Gerät, zeigt die Meldung jetzt die gefundenen seriellen USB-Geräte mit Kennung (VID:PID). Das macht Meldungen aus der Gruppe sofort auswertbar. Der NanoVNA-F V2 mit der DipStick-Firmware bietet noch kein USB und lässt sich nicht verbinden (README und Downloadseite sagen das jetzt).
- **Linux: .deb-Paket** fÃ¼r x86_64 (amd64) und Raspberry Pi/ARM64: Doppelklick installiert (MenÃ¼eintrag, USB-Regel, nÃ¶tige Bibliotheken). Aktualisieren geht dann im Programm selbst (Passwortabfrage des Systems).
- **Selbst-Aktualisierung** auch unter Linux (tar.gz und .deb) und Mac.
- **Downloadseite:** https://zentrog.github.io/SimpleVNA/ erkennt das System und bietet die passende Datei an.
- **Plattformen:** Windows, Linux x86_64 (Beta), Raspberry Pi ab Pi 4/64 Bit (Beta) und Mac (Beta), alle mit derselben Versionsnummer. Echte GerÃ¤te auÃŸer dem LiteVNA 64 sind weiter nicht erprobt (NanoVNA-F V2 mit DipStick-Firmware hat noch kein USB und lÃ¤sst sich nicht verbinden).

## 1.12 (18.12.2026)
- **Geräteerkennung:** Das Programm prüft beim Verbinden nur lesend, welches Gerät dranhängt, und zeigt es in der Seitenleiste an (Name, bei noch nicht erprobten Geräten „Beta, noch nicht geprüft“). Der LiteVNA 64 verbindet sich wie bisher von selbst.
- **Weitere VNA (Beta):** Über „Anderes Gerät verbinden …“ lassen sich Geräte der NanoVNA-Familie verbinden (NanoVNA-F V2, Sysjoint SV4401A und ähnliche). Ist das Gerät nicht sicher erkannt, verbindet das Programm erst nach dem Haken „Ich bin sicher, dass es eines dieser Geräte ist“. Diese Geräte rechnen die Kalibrierung selbst; SimpleVNA rechnet dann **nicht** noch einmal darüber. **Noch nicht an echten Geräten geprüft** (SV4401A nur gegen eine Nachbildung nach dem Handbuch). Bildschirmfoto, Akkuanzeige und Aufspielen von Firmware gibt es für diese Geräte nicht.
- **Firmware aufspielen:** Der Warntext sagt jetzt ausdrücklich „nicht für den LiteVNA 67“ (er meldet sich am USB wie der 64 und ist nicht zu unterscheiden), und der Haken heißt „… LiteVNA 64 (kein 67) …“. Die Firmware ist weiter nur für den LiteVNA 64.
- **Bild speichern:** zusätzlich als JPG (neben PNG), auf allen Seiten, die ein Bild speichern. Unter Linux, Raspberry Pi und Mac noch nicht auf dem Gerät geprüft.
- **Installer:** Beim Aktualisieren von einer Fassung bis 1.11 wechselt der Programmordner von „Easy-VNA“ auf „SimpleVNA“ (Programme\SimpleVNA) und die Startmenü-Gruppe heißt SimpleVNA. Der alte Ordner „Easy-VNA“ wird entfernt. Ein selbst gewählter Ordner bleibt, wie er war. Kalibrierung und Einstellungen liegen in `%APPDATA%\EasyVNA` und bleiben erhalten.
- **Firmware 1.6:** Kürzel oben links im Menü und im Startbild „SV“ statt „EV“/„DT“, Info-Seite mit der Adresse `simplevna@do1anb.de`. Sonst unverändert gegenüber 1.5.
- README: Download-Tabelle je System (Windows, Linux, Raspberry Pi, Mac).
- **Plattformen:** wie bei 1.11 für Windows, Linux x86_64 (Beta), Raspberry Pi ab Pi 4/64 Bit (Beta) und Mac (Beta) gebaut. Was nur unter Windows gesehen wurde, ist im Abschnitt zu den Geräten oben vermerkt.

## 1.11 (18.12.2026)
**Neuer Name: aus Easy-VNA wird SimpleVNA.** Es gibt schon eine andere Firmware namens „EasyVNA“ (OE4JHW); damit es keine Verwechslung gibt, heißt dieses Projekt jetzt SimpleVNA. Der Inhalt ist derselbe.
- **Firmware 1.5** (vorher 1.4): nur der Name ändert sich (Startbild, Konsole, USB-Name), sonst ist sie gleich. Wer 1.4 hat, muss nicht wechseln.
- Programm, Installer, Firmware (Startbild, Konsole, USB-Name), Anleitungen und Dateinamen heißen jetzt SimpleVNA. Das GitHub-Projekt ist umgezogen nach github.com/zentrog/SimpleVNA; alte Links werden von GitHub weitergeleitet.
- **Umstieg von 1.10:** Die Update-Suche in 1.10 findet diese Fassung nicht mehr, weil sich die Download-Adresse geändert hat. Bitte einmal `SimpleVNA-Setup-1.11.exe` von Hand laden und installieren; es ersetzt die alte Installation, Kalibrierung und Einstellungen bleiben erhalten. Ab 1.11 geht Aktualisieren wieder im Programm.
- Der Datenordner (`%APPDATA%\EasyVNA`, unter Linux `~/.config/EasyVNA`) heißt bewusst weiter so, damit nichts verloren geht.
- Feedback geht an `simplevna@do1anb.de`; das Programm nutzt die neue Serveradresse.
- Datenschutz: Der Text im Programm und `docs/DATENSCHUTZ.md` nennen jetzt Verantwortlichen, Hoster und Speicherdauer. Die Update-Suche bleibt standardmäßig an, beim ersten Start gibt es einen einmaligen Hinweis mit „Abschalten“.
- Feedback: Die technischen Angaben sind ausführlicher (Version, Firmware, System, Gerät, Akku, Kalibrierstand; die Seriennummer nur als Kurzprüfsumme). Das Textfeld nennt, welche Angaben bei Messabweichungen helfen.
- Messhinweis „Signal schwach“ nennt jetzt den betroffenen Frequenzbereich und erklärt, dass das bei sehr hohen Frequenzen normal sein kann und kein Defekt sein muss.
- Bau-Assistent: Einsteiger-Einführung und Begriffe (Wirkanteil, Curie-Punkt, Sättigung, Selbstresonanz, C0G/NP0 u. a.), Warnungen zu hohen Spannungen bei Unun und endgespeistem Übertrager, Hinweis auf vorheriges Kalibrieren, neue Wickel- und Schaltbilder, Platzangabe im Ring. Rechnet und zeigt auf allen Systemen gleich.
- Fenstergröße, -position und Bildschirm werden gemerkt (noch nicht mit zwei Monitoren getestet).
- Vorbereitung für weitere Geräte (NanoVNA-F V2, Sysjoint SV4401A): Grundlage für deren Textprotokoll ist eingebaut, aber **noch nicht mit echten Geräten getestet und nicht freigegeben**. Unterstützt wird weiter nur der LiteVNA 64.
- Neue Screenshots in der Anleitung.
- **Plattformen:** Windows (Installer), Linux x86_64 (Beta), Raspberry Pi ab Pi 4 mit 64-Bit-System (Beta) und Mac (Beta). Linux, Raspberry Pi und Mac sind gebaut, aber noch nicht auf echter Hardware getestet (Mac: ohne Tester, Pi: Test steht aus). Der Wechsel auf zwei Monitore, der Hinweisdialog und die Hardware-Zeile im Feedback sind nur unter Windows bzw. mit Simulation gesehen worden.

### Davor (Entwicklungsstand nach 1.10)
Bau-Assistent: alle sieben Bauanleitungen auf Verständlichkeit, Logik und Plausibilität geprüft.
- Doppelte Bilder entfernt: Das Schaltbild beim 4:1- und 9:1-Unun und das Filterbild erschienen zweimal. Jedes Bild wird jetzt nur einmal gezeigt.
- Filter: Erwartungswerte beim Nachmessen aus den echten Bauteilwerten gerechnet (vorher falsch: „bei f0 etwa 3 dB“); bei Tschebyscheff wird die 3-dB-Frequenz genannt.
- Filter: Luftspulen werden als Luftspulen beschrieben (Dorn, Länge), nicht als Ringspulen; Ferrit-Warnung nur bei Ringspulen; Teile durchnummeriert („Kondensator 1 von links“).
- Filter: Nur ungerade Stufenzahlen (3, 5, 7, 9); gerade Eingaben werden auf die nächste ungerade Zahl korrigiert.
- Endgespeister Übertrager: Drahtlängen beider Wicklungen, Beschriftung der Enden, Kondensator-Spannungsfestigkeit aus der Leistung, Abstand der heißen Klemme.
- Texte: „Warum nicht besser bewertet“ bei „Geht mit Abstrichen“, Widerstandsvorschlag (E12) zum Nachmessen, richtiger Assistentenname „Balun oder Unun prüfen“, „Geht: Geht:“ im gespeicherten Text behoben, Zahlenformat („93,95 MHz“ statt „93.9536 MHz“), Isolierband nur bei leitendem Kern.
- Einführung: Für außermittig gespeiste Dipole wird kein Unun mehr empfohlen (sie brauchen einen 4:1-Balun, den der Assistent nicht baut).
- Geprüft: 5526 Varianten ohne Fehler und ohne doppelte Bilder; Verschaltung 4:1 und 9:1 sowie Filterwerte von Hand nachgerechnet.
- Geändert: baurezepte.py, baupage.py, baueinfuehrung.py.

## 1.10 (17.12.2026)
- Verständlichere Herkunftsangabe: „Eigene Version von DO1ANB auf Basis von DipStick“.
- Firmware 1.4: Der Hinweis steht nicht mehr auf dem Startbild, nur noch auf der Info-Seite.

## 1.9 (17.12.2026)
- Fehler aus 1.7 behoben: Beim Aufspielen der Firmware schaltet das Programm das Gerät wieder selbst um.
  Die Anleitung mit dem Multifunktionstaster erscheint nur noch, wenn das wirklich nicht klappt.
- „♪ Abstimmen mit Piepton“ jetzt direkt auf „Antenne abgleichen“ (vorher nur in den Assistenten versteckt).
  Gemessen wird auf der Wunschfrequenz, ohne Angabe in der Bandmitte; je höher der Ton, desto besser.

## 1.8 (17.12.2026)
- Feedback direkt aus dem Programm, ohne Mailprogramm
- Firmware 1.3: Startbild und Info-Seite nennen die inoffizielle Portierung; Hinweis, dass der Rückweg zur
  Werksfirmware nicht bei jedem Gerät klappt
- Dieselben Hinweise im Programm und in den Anleitungen

## 1.7 (17.12.2026)
- Neue Fassungen werden beim Programmstart gemeldet
- Update ohne erneutes Durchklicken; das Programm startet danach von selbst
- Gerät verbindet sich von selbst, auch nach dem Aufspielen der Firmware
- Programmsymbol für Desktop und Startmenü überarbeitet

## 1.6 (17.12.2026)
- T2LT-Konfigurator: Strahlerlängen, Luftspule (Windungen und Rohr), Zuleitung, Kabelbedarf und Verlust, dazu Bau- und Abgleichanleitung sowie ein Messassistent
- Deutlich mehr Koaxkabel (Werte nach Kabel-Kusch, FUNKAMATEUR und SSB-Datenblättern), auch für „Kabel prüfen“ und die Dämpfungsmessung
- Menüsymbole im Stil des Programmzeichens, Fensterleiste und Rollbalken in den Programmfarben

Die T2LT-Maße sind Startwerte zum Abgleichen; die Spulenformel ist zwischen 24 und 160 MHz an veröffentlichte Werte angepasst. Enthält Firmware 1.2.

## 1.5 (17.12.2026)
- Neue Seite „Assistenten“: geführte Messungen mit Erklärung, Anschlussbild, Schritten und Urteil in Klartext
- Antennen (Dipol, Inverted V, Endfed, Vertikal, Moxon, CB/Mobil, LoRa, andere), Mantelwellensperre, Balun/Unun, Übertragerverlust, Kabeldämpfung, λ/4- und λ/2-Stücke, Spulen und Kondensatoren, Sperrkreis, Anpassglied
- Moxon-Maße berechnen, Antennen-Tagebuch mit Vergleichskurve, Messbericht als PDF, Abstimmen nach Gehör

- Sicherheitshinweise in den Assistenten; wurde durch das Antennenkabel gemessen, wird nur das SWR bewertet

Die Assistenten laufen am PC, nicht auf dem Gerät. Enthält Firmware 1.2.

## 1.4 (17.12.2026)
- Startbild auf dem Gerät mit demselben Zeichen wie am PC
- Kalibrierungen gehören jetzt zu einem bestimmten VNA: ohne Gerät wird nicht mehr „Kalibriert“ angezeigt, bei einem anderen Gerät wird dessen eigene Kalibrierung geladen oder neu verlangt
- An- und Abstecken wird selbst erkannt
- Überschriften im Menü deutlich von den Einträgen abgesetzt
- Schreibfehler in der Meldung „Kein LiteVNA gefunden“ berichtigt

Enthält Firmware 1.2.

## 1.3 (17.12.2026)
- Installationsprogramm mit wählbarem Zielordner, eigenem Zeichen und Hinweisseite
- Neues Programmsymbol, überarbeitete Seitenleiste
- Anleitung zum Handgriff am Gerät erscheint nur noch, wenn es vom PC aus nicht klappt

Enthält Firmware 1.1.

## 1.2 (17.12.2026)
- Windows-Installationsprogramm
- Firmware aus dem Programm aufspielen, Gerät wird selbst gesucht
- Hinweis auf neue Versionen von Programm und Firmware

Enthält Firmware 1.1.

## 1.1 (17.12.2026)
- Messfehler werden nicht mehr als gute Werte angezeigt
- Kalibrierungen werden vollständig geprüft
- Kabelende, Zeitbereich und logarithmisches Raster korrigiert

## 1.0 (17.12.2026)
- Erste Fassung unter dem Namen Easy-VNA
