"""Name, Fassung und Herkunft des Programms."""
from .i18n import _t

NAME = "SimpleVNA"
APP = _t("SimpleVNA PC")
VERSION = "1.19"


def klassisch():
    """Ist das die Classic-Fassung fuer Windows 7/8/8.1 (Python 3.8, Qt 5)? In der normalen Fassung immer falsch."""
    import sys
    return bool(getattr(sys.modules.get("PySide6"), "__classic__", False))

REPO = "zentrog/SimpleVNA"
DATE = "22.12.2026"
AUTHOR = _t("Andreas Bodyn")
CALL = "DO1ANB"
MAIL = "simplevna@do1anb.de"
SPENDE_URL = "https://paypal.me/andreasbodyn"

ABOUT = "\n".join([
    _t("""<h3>{0} {1} ({2})</h3>""").format(APP, VERSION, DATE),
    _t("""<h2>Weißt du, wie gut deine Antenne wirklich ist?</h2>"""),
    _t("""<p>Mit SimpleVNA siehst du es in einer Minute. Und das Programm sagt dir in einfachen Worten, was du tun kannst.
Ohne Vorwissen und ohne Fachchinesisch.</p>"""),
    _t("""<h4>So einfach geht es</h4>"""),
    _t("""<p>1. Dein Messgerät (einen VNA, das ist ein kleines Messgerät für Antennen, Kabel und Bauteile) anstecken.<br>
2. Band und Antennenart wählen.<br>
3. Auf „Messen“ drücken.</p>"""),
    _t("""<p>Du bekommst eine klare Antwort. Zum Beispiel: „Gut, so kannst du senden.“ Oder: „Die Antenne ist zu kurz, so änderst
du das.“</p>"""),
    _t("""<h4>Und noch mehr</h4>"""),
    _t("""<p>Kabel prüfen, Filter messen, Bauteile bestimmen, Baluns und Mantelwellensperren berechnen und bauen. Das Programm
hilft auch ohne Messgerät beim Lernen und Rechnen.</p>"""),
    _t("""<p>Mit dem LiteVNA 64 kannst du außerdem das Gerät bequem am PC einstellen und die Firmware wechseln: SimpleVNA,
DipStick oder die Original-Firmware des Herstellers. Vor jedem Wechsel wird die laufende Firmware gesichert.</p>"""),
    _t("""<h4>Darauf kannst du dich verlassen</h4>"""),
    _t("""<p>Die Messwerte wurden mit Referenzteilen nachgeprüft, den Nachweis kannst du offen nachlesen. SimpleVNA kostet nichts
und läuft auf Windows, Linux, Raspberry Pi und Mac.</p>"""),
    _t("""<p>Ein Hobbyprojekt von <b>{0}, {1}</b> für alle, die selbst messen wollen. Einige Bausteine stammen von anderen
freiwilligen Entwicklern, die unten genannt sind. Danke dafür! Ideen und Fehler gern über „Feedback senden“ oder an
{2}. Das Projekt gehört nicht zum DipStick-Team oder zu NanoVNA-Saver, bitte wendet euch mit Fragen an mich.</p>""").format(AUTHOR, CALL, MAIL),
    _t("""<p><b>Grundlage dieses Programms</b></p>"""),
    """<ul>""",
    _t("""<li>NanoVNA-Saver, Copyright &copy; 2019, 2020 Rune B. Broberg, Copyright &copy; 2020 ff. NanoVNA-Saver Authors.
SimpleVNA PC verwendet teilweise dessen Geräteansteuerung (die Messung über die Geräteklassen). Alles andere ist eigen, zum Beispiel Bedienung, Assistenten, Kalibrierung, Gerät einstellen und Firmware.<br>https://github.com/NanoVNA-Saver/nanovna-saver</li>"""),
    """</ul>""",
    _t("""<p><b>Grundlage der zugehörigen Geräte-Firmware {0}</b></p>""").format(NAME),
    _t("""<p>Die Firmware entstand aus der Arbeit der folgenden Projekte (Vorbild war DipStick in Fassung 1.6) und geht seitdem eigene Wege.</p>"""),
    """<ul>""",
    """<li>DipStick for the LiteVNA 64, „Erik's Guided Edition“, Erik Salo<br>https://github.com/eriksalo/LiteVNA64-DipStick</li>""",
    """<li>NanoVNA-DipStick, HamRadioDude<br>https://github.com/HamRadioDude/NanoVNA-DipStick</li>""",
    """<li>NanoVNA-D, DiSlord; NanoVNA, edy555</li>""",
    """<li>AetherVNA, Copyright &copy; 2026 the AetherSDR project</li>""",
    """</ul>""",
    _t("""<p><b>Verwendete Bibliotheken</b></p>"""),
    _t("""<p>Qt und PySide6 6.12.1, The Qt Company und weitere Mitwirkende, unter LGPLv3.
NumPy, SciPy und pyserial stehen unter BSD-Lizenzen, Python unter der PSF-Lizenz.
Einzelheiten und Quelltextverweise stehen in HERKUNFT-UND-LIZENZEN.md und im Ordner lizenzen.</p>"""),
    _t("""<p><b>Lizenz:</b> GNU General Public License Version 3 oder neuer. Du darfst das Programm nutzen, ändern und
weitergeben, wenn der Quelltext mitgegeben wird und die Vermerke erhalten bleiben. Es gibt
<b>keine Gewährleistung</b>. Die Lizenztexte liegen im Ordner „lizenzen“ beim Programm.</p>"""),
    _t("""<p><b>Quellen für fremde Firmware im Programm</b></p>"""),
    """<ul>""",
    """<li>NanoVNA-DipStick (LiteVNA 64, F V2), HamRadioDude<br>https://github.com/HamRadioDude/NanoVNA-DipStick</li>""",
    """<li>NanoVNA-D (H4), DiSlord<br>https://github.com/DiSlord/NanoVNA-D</li>""",
    """<li>NanoVNA-H / H4, hugen79<br>https://github.com/hugen79/NanoVNA-H</li>""",
    _t("""<li>NanoVNA-F V2: Herstellerseite von Zeenko / Sysjoint<br>https://www.sysjoint.com/NanoVNA-F_V2.html</li>"""),
    _t("""<li>NanoVNA-F V2: Forum der Anwender<br>https://groups.io/g/nanovna-f-v2</li>"""),
    """</ul>""",
    _t("""<p>Diese Seiten werden nur auf deinen Klick besucht. Geladen wird nur, was du auswählst.</p>"""),
    _t("""<p>Fremde Firmware, die du in der Firmware-Bibliothek ablegst oder lädst (zum Beispiel DipStick oder die Original-Firmware
von Zeenko), gehört ihren jeweiligen Autoren und Herstellern und wird immer als fremd gekennzeichnet.</p>"""),
    _t("""<p>Die ursprünglichen Autoren haben SimpleVNA weder geprüft noch unterstützen sie es.</p>"""),
])

