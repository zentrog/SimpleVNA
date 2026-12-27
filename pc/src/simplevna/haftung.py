"""Haftungsausschluss. Eine Quelle fuer das Programm (Ueber-Seite) und docs/HAFTUNG.md.
Entwurf, keine Rechtsberatung."""
from .i18n import _t

FREMDE_FIRMWARE = _t("Fremde Firmware ist nicht von SimpleVNA und liegt nicht in unserer Verantwortung. Du spielst sie auf eigenes Risiko auf; SimpleVNA haftet nicht für Inhalt, Funktion oder Folgen.")

STAND = "22.12.2026"

TEXT = _t("""HAFTUNGSAUSSCHLUSS BEI SIMPLEVNA
Stand: 22.12.2026

1. PRIVATES HOBBYPROJEKT
SimpleVNA (Programm, Firmware, Webseite und Anleitungen) ist ein privates, nicht kommerzielles Hobbyprojekt von
Andreas Bodyn (DO1ANB). Es wird kostenlos und ohne jede Gewähr bereitgestellt, so wie es ist. Es ist inoffiziell und
steht in keiner Verbindung zu den Herstellern der unterstützten Messgeräte.

2. NUTZUNG AUF EIGENE VERANTWORTUNG
Du nutzt SimpleVNA auf eigene Verantwortung. Es gibt keine Zusicherung, dass die Software fehlerfrei ist, ununterbrochen
läuft oder für einen bestimmten Zweck geeignet ist.

3. MESSWERTE, HINWEISE, BAUANLEITUNGEN
Messergebnisse, Bewertungen ("Sehr gut" und Ähnliches), Rechenwerte und Bauanleitungen sind Hilfen. Sie sind keine
zugesicherten Eigenschaften. Bauteilangaben (zum Beispiel für Ringkerne) sind Durchschnittswerte, erst die Messung am
eigenen Aufbau zeigt, was wirklich vorliegt. Prüfe wichtige Ergebnisse selbst nach, auch mit einem zweiten Gerät.
Für die Sicherheit beim Senden, bei hohen Spannungen und Leistungen und beim Aufbau von Antennen bist du selbst
verantwortlich. Beachte die Vorschriften für den Amateurfunk und für elektrische Anlagen.

4. FIRMWARE UND GERÄTE
Das Aufspielen von Firmware geschieht auf eigenes Risiko. Es kann ein Gerät unbrauchbar machen. Zurück zur Werksfirmware
kommst du beim LiteVNA 64 und beim NanoVNA-H4 jederzeit. Das Aufspielen ist für den Zeenko LiteVNA 64 (nicht für den LiteVNA 67), den NanoVNA-H4 und den NanoVNA-F V2
vorgesehen, nicht für andere Geräte. Mit anderen Geräten wird nur gemessen, soweit sie erkannt werden (Beta). Akku vor dem Aufspielen
laden und währenddessen nichts ausschalten oder abziehen.
Firmware anderer Entwickler (zum Beispiel DipStick, DiSlord, hugen79) und die Original-Firmware der Hersteller ist nicht von
SimpleVNA und liegt nicht in unserer Verantwortung. SimpleVNA prüft solche Dateien nur auf Plausibilität und hilft beim
Sichern und Zurückspielen; für Inhalt, Funktion und Folgen fremder Firmware übernehmen wir keine Haftung.

5. HAFTUNG
Für Schäden an Geräten, Zubehör, Daten oder Antennenanlagen wird nicht gehaftet, soweit das gesetzlich zulässig ist.
Unberührt bleibt die Haftung für Vorsatz und grobe Fahrlässigkeit sowie für Schäden an Leben, Körper und Gesundheit,
soweit das Gesetz sie vorschreibt.

6. LIZENZ UND DRITTE
SimpleVNA steht unter der GPL (Version 3). Deren Lizenztext gilt zusätzlich und ebenfalls ohne Gewähr. Es enthält
Teile anderer freier Projekte, deren Lizenzhinweise im Programm unter "Über SimpleVNA" und im Quelltext liegen.
Für Inhalte und Dienste Dritter (zum Beispiel GitHub) sind deren Betreiber verantwortlich.
""")
