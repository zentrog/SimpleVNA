"""Datenschutzhinweis. Eine Quelle fuer das Programm (Knopf im Feedback-Fenster) und docs/DATENSCHUTZ.md.
Entwurf: Stellen in [eckigen Klammern] muessen vor der Veroeffentlichung ausgefuellt werden."""

from .i18n import _t

STAND = "22.12.2026"

TEXT = _t("""DATENSCHUTZ BEI SIMPLEVNA
Stand: {0}

1. KURZ GESAGT
SimpleVNA arbeitet auf deinem Rechner. Es gibt kein Konto, kein Tracking, keine Werbung und keine automatische
Meldung deiner Messungen. Nur in zwei Fällen verlassen Daten deinen Rechner: bei der Suche nach neuen Fassungen
(Update-Prüfung) und wenn du selbst auf "Senden" im Feedback-Fenster drückst.

2. WER IST VERANTWORTLICH?
Andreas Bodyn (DO1ANB), Kettelerstr. 7, 48712 Gescher, E-Mail: andreas.bodyn@gmx.de
SimpleVNA ist ein privates, nicht kommerzielles Hobbyprojekt. Es ist experimentell, die Nutzung erfolgt auf eigene Gefahr.

3. WAS BLEIBT AUF DEINEM RECHNER?
Ordner: Windows %APPDATA%\\SimpleVNA, Linux und Mac ~/.config/SimpleVNA.
Darin liegen: deine Kalibrierung (mit der Kennung des Messgeräts, das ist die Seriennummer des USB-Chips), Farben
und Schrift, Fensterposition und -größe, die Update- und Tonauswahl sowie heruntergeladene Updates. Diese Daten
werden von SimpleVNA nicht verschickt. Zum Löschen den Ordner entfernen. Messungen, die du als Datei speicherst,
liegen dort, wo du sie speicherst.

4. UPDATE-PRÜFUNG
Beim Start fragt SimpleVNA bei GitHub (api.github.com) an, ob es eine neue Fassung gibt. Das kannst du auf der Seite
"Firmware & Updates" abschalten. GitHub erhält dabei technisch bedingt deine IP-Adresse, den Zeitpunkt und die
Angabe "SimpleVNA/<Versionsnummer>". Anbieter ist GitHub Inc., USA (Microsoft). Es wird nur die Liste der
Veröffentlichungen abgefragt. Heruntergeladen wird nur nach deinem Klick, und der Download wird mit einer Prüfsumme
kontrolliert. Auf der Seite "Firmware & Updates" gibt es außerdem den Knopf "DipStick-Fassungen suchen".
Nur wenn du darauf klickst, fragt SimpleVNA bei GitHub (api.github.com) die Liste der Veröffentlichungen des
DipStick-Projekts (HamRadioDude/NanoVNA-DipStick) ab, mit denselben technischen Daten wie oben. Eine Datei wird nur
nach deinem Klick geladen und vor dem Speichern auf Name und Größe geprüft. Rechtsgrundlage: berechtigtes
Interesse an sicheren und aktuellen Programmen (Art. 6 Abs. 1 lit. f DSGVO). Datenschutzhinweise von GitHub: https://docs.github.com/de/site-policy/privacy-policies/github-general-privacy-statement

5. FEEDBACK SENDEN
Nur wenn du auf "Senden" drückst, geht die Meldung an einen Server unter do1anb.de und von dort per E-Mail an den
Bearbeiter. Gesendet werden: die Art der Meldung (Fehler, Idee, Frage, Lob), dein Text, auf Wunsch dein Name oder
Rufzeichen, auf Wunsch deine E-Mail-Adresse (damit ich antworten kann) und, solange der Haken gesetzt ist, die
technischen Angaben. Du siehst vor dem Senden genau, was in den technischen Angaben steht: Programmversion,
Firmware-Zeile, Betriebssystem, Python- und Qt-Version, Gerätetyp, Anschluss, Hardware-Register, Akkuspannung,
Kalibrierungsstatus, die letzte Fehlermeldung und eine Prüfsumme (8 Zeichen) der Geräte-Seriennummer, nie die
Seriennummer selbst. Name, E-Mail und technische Angaben sind freiwillig.
Gegen Missbrauch merkt sich der Server eine Prüfsumme deiner Internetadresse (nach 24 Stunden wird sie nicht mehr benutzt und bei der nächsten Meldung an den Server gelöscht), um die Anzahl der
Meldungen zu begrenzen. Der Webspace-Anbieter (Alfahosting) kann technisch bedingt Zugriffsdaten (zum Beispiel
IP-Adresse) in Server-Protokollen speichern; siehe dessen Datenschutzhinweise.
Zweck: Fehler beheben, Fragen beantworten. Rechtsgrundlage: deine Einwilligung durch das Absenden
(Art. 6 Abs. 1 lit. a DSGVO). Gespeichert wird die Meldung im Postfach des Bearbeiters, so lange sie gebraucht wird,
höchstens 12 Monate nach Abschluss. Es gibt keine Weitergabe an Dritte.

6. WAS ES NICHT GIBT
Keine Cookies, kein Tracking, keine Analyse-Dienste, kein Konto, keine Weitergabe von Messdaten.

7. DEINE RECHTE
Du hast das Recht auf Auskunft, Berichtigung, Löschung, Einschränkung der Verarbeitung, Datenübertragbarkeit und
Widerspruch. Eine Einwilligung kannst du jederzeit widerrufen. Schreibe dazu an die oben genannte E-Mail-Adresse.
Du kannst dich außerdem bei der Datenschutz-Aufsichtsbehörde beschweren, zuständig ist die Behörde des
Bundeslandes, in dem du wohnst (für den Verantwortlichen in Nordrhein-Westfalen die Landesbeauftragte für Datenschutz und Informationsfreiheit NRW).

8. HINWEIS
Beim Besuch der Projektseite oder beim Laden von Dateien auf github.com gelten die Datenschutzhinweise von GitHub.
Dieser Text beschreibt, was die Software tut. Ändert sich das, ändert sich auch dieser Text.
""").format(STAND)
