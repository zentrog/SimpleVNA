"""H4: Generatorchip erkennen und fuer das Geraet merken (core.h4_chip_abgleichen), gegen ein nachgebautes Geraet.
Laeuft mit: python pc/tests/test_h4_generatorchip.py (Windows, Linux, Raspberry Pi, Mac)."""

import os
import random
import sys
import tempfile
import threading
import types

os.environ.setdefault("SIMPLEVNA_LANG", "de")
os.environ["APPDATA"] = tempfile.mkdtemp()   # eigener Datenordner: das echte Merkbuch bleibt unberuehrt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from simplevna import core  # noqa: E402


class FakeH4:
    """Antwortet wie die H4-Firmware auf gen und scan. `rau[m]` ist der Pegel (|S11|) im oberen Bereich mit Tabelle m."""

    def __init__(self, rau, start=0):
        self.lock = threading.Lock()
        self.timeout = 0.05
        self.rau, self.chip, self.gespeichert = rau, start, start
        self.raus = b""
        self.rng = random.Random(1)

    def reset_input_buffer(self):
        self.raus = b""

    def write(self, daten):
        c = daten.decode().strip()
        t = c.split()
        ant = c + "\r\n"
        if t[0] == "gen":
            if len(t) >= 2:
                self.chip = int(t[1])
                if len(t) >= 3 and t[2] != "0":
                    self.gespeichert = self.chip
            ant += f"gen {self.chip}\r\n"
        elif t[0] == "scan":
            a, b, n = int(t[1]), int(t[2]), int(t[3])
            for i in range(n):
                f = a + (b - a) * i // (n - 1)
                s = (0.6 if i < 0.6 * n else self.rau[self.chip]) + 0.002 * self.rng.uniform(-1, 1)
                ant += f"{f} {s:.6f} 0.100000 -1000.0 2000.0 \r\n"
        ant += "ch> "
        self.raus += ant.encode()

    def read(self, n=1):
        d, self.raus = self.raus[:n], self.raus[n:]
        return d


def geraet(rau, start=0, serial="SN12345"):
    d = core.Device.__new__(core.Device)
    d.vna = types.SimpleNamespace(serial=FakeH4(rau, start), sweep_method=None)
    d.erkennung = types.SimpleNamespace(profil=types.SimpleNamespace(key="nanovna_h4"))
    d._fwart = "simplevna"
    d.serial = serial
    return d


def main():
    # Auswahl
    assert core.h4_chip_waehlen([0.41, 0.61, 0.41]) == 1
    assert core.h4_chip_waehlen([0.61, 0.41, 0.41]) == 0
    assert core.h4_chip_waehlen([0.41, 0.41, 0.61]) == 2
    assert core.h4_chip_waehlen([0.55, 0.61, 0.58]) is None, "zu knapp"
    assert core.h4_chip_waehlen([0.55, None, 0.58]) is None
    assert core.h4_chip_waehlen([0, 0.6, 0.3]) is None
    assert core.h4_chip_pegel([1.0] * 10) == 1.0
    assert core.h4_chip_pegel([1, 2]) is None

    # klarer Unterschied: richtige Tabelle wird gewaehlt, im Geraet gespeichert und fuer dieses Geraet gemerkt
    d = geraet([0.41, 0.61, 0.41], start=0)
    text = d.h4_chip_abgleichen()
    s = d.vna.serial
    assert (s.chip, s.gespeichert) == (1, 1), (s.chip, s.gespeichert)
    assert d.h4_chip_gemerkt() == 1
    assert "MS5351" in text and "Si5351" in text and "stärksten" in text, text

    # bestaetigt: Einstellung stimmt schon, nichts wird umgespeichert
    d = geraet([0.41, 0.61, 0.41], start=1)
    text = d.h4_chip_abgleichen()
    assert d.vna.serial.chip == 1 and "bestätigt" in text, text

    # nicht eindeutig: Einstellung bleibt, gemerkter Wert (dieses Geraet) hat Vorrang vor dem Geraetewert
    d = geraet([0.50, 0.52, 0.51], start=0)
    text = d.h4_chip_abgleichen()
    s = d.vna.serial
    assert s.chip == 1 and s.gespeichert == 1, "gemerkter Wert (MS5351) wird eingestellt"
    assert "nicht sicher" in text

    # anderes Geraet (andere Seriennummer) ohne Merkbuch-Eintrag: unklar -> Einstellung bleibt
    d = geraet([0.50, 0.52, 0.51], start=2, serial="SN99999")
    d.h4_chip_abgleichen()
    assert d.vna.serial.chip == 2 and d.h4_chip_gemerkt() is None

    # Ersatzname statt echter Seriennummer: nichts merken (haette fuer alle H4 gegolten)
    d = geraet([0.41, 0.61, 0.41], start=0, serial="NanoVNAH4")
    d.h4_chip_abgleichen()
    assert d.vna.serial.chip == 1 and d.h4_chip_gemerkt() is None

    # fremde Firmware / anderes Geraet: nichts anfassen
    d = geraet([0.41, 0.61, 0.41], start=0)
    d._fwart = "dipstick"
    assert d.h4_chip_abgleichen() == "" and d.vna.serial.chip == 0
    # Fehler mitten in der Probe: die Tabelle von vorher wird wieder eingestellt, es gibt eine ehrliche Meldung
    d = geraet([0.41, 0.61, 0.41], start=2)
    echt = d._h4_kurve
    zaehler = []

    def kaputt():
        zaehler.append(1)
        if len(zaehler) == 2:
            raise OSError("USB weg")
        return echt()
    d._h4_kurve = kaputt
    text = d.h4_chip_abgleichen()
    assert d.vna.serial.chip == 2 and d.vna.serial.gespeichert == 2, "Tabelle von vorher muss wieder gelten"
    assert "ging schief" in text and "SWC5351" in text, text

    # Abbruch durch den Nutzer: ebenfalls zurueck auf vorher, keine Meldung
    d = geraet([0.41, 0.61, 0.41], start=1)
    n = []
    text = d.h4_chip_abgleichen(lambda: bool(n.append(1)) or len(n) > 1)
    assert d.vna.serial.chip == 1 and text == "", (d.vna.serial.chip, text)

    # Version der H4-Firmware aus dem Info-Text
    d = geraet([0.5, 0.5, 0.5])
    d._fwinfo = "Kernel: 4.0\r\nSimpleVNA H4 V1.1 (Deutsch)  simplevna@do1anb.de\r\n"
    assert d.h4_firmware_version() == "1.1"
    d._fwinfo = "SimpleVNA H4 V1.0 (Deutsch)"
    assert d.h4_firmware_version() == "1.0"
    d._fwart = "dipstick"
    assert d.h4_firmware_version() == ""
    print("H4-Generatorchip: alle Pruefungen bestanden")


if __name__ == "__main__":
    main()
