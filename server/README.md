# Feedback-Skript

`feedback.php` nimmt die Meldungen aus „Feedback senden“ an und verschickt sie als Mail an den Bearbeiter.
Es braucht PHP 8 und die Funktion `mail()` auf dem Webspace, aber kein Passwort.

## Was übertragen wird

Nur nach Klick auf **Senden** und nur, was im Fenster steht: Art, Nachricht, freiwillig Name oder Rufzeichen und
E-Mail, außerdem (abwählbar) Programmversion, Firmwareversion und Windows-Version. Übertragung per HTTPS.
Gegen Missbrauch speichert das Skript höchstens einen Tag eine Prüfsumme der Internetadresse. Der Betreiber
des Webspace führt wie üblich eigene Serverprotokolle.

## Einrichten

1. Auf dem Webspace den Ordner `simplevna` anlegen und `feedback.php` hineinladen.
2. In der Datei die Empfängeradresse (`ZIEL`) prüfen.
3. Die Adresse der Datei steht im Programm in `pc/src/simplevna/feedback.py` (`URL`).

## telemetrie.php (anonyme Geräte- und Programmrückmeldung)

Nimmt die freiwillige, anonyme Rückmeldung aus SimpleVNA entgegen (nur Felder einer festen Liste, ohne IP-Adresse, ohne Nutzerkennung) und hängt sie als eine JSON-Zeile je Ereignis an `daten-telemetrie/telemetrie.jsonl` an. Der Ordner legt sich beim ersten Aufruf mit einer `.htaccess` (alles verboten) selbst an. **Vor dem Einsatz prüfen, dass die Datei von außen nicht abrufbar ist** (`https://do1anb.de/simplevna/daten-telemetrie/telemetrie.jsonl` muss 403 liefern; sonst den Ordner außerhalb des Webordners anlegen). Hochladen wie `feedback.php` (siehe ftp-zugang), erst nach Freigabe.
