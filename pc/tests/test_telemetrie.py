"""Prüft die anonyme Rückmeldung: ohne Zustimmung nichts senden, mit Zustimmung nur einmal je Ereignis, nie eine Seriennummer.
Aufruf: python pc/tests/test_telemetrie.py (kein Netz, kein Gerät)."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["APPDATA"] = tempfile.mkdtemp()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402

from simplevna import core, telemetrie as t  # noqa: E402

gesendet = []


class _Antwort:
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def read(self, *a): return b'{"ok": true}'


t.netz.urlopen = lambda req, timeout=15: (gesendet.append(json.loads(req.data)), _Antwort())[1]


class _Dev:
    vna = object(); port = "COM9"; serial = "GEHEIMESERIENNUMMER123"
    def firmware_art(self): return "simplevna"


class _App:
    device = _Dev(); job = None; _tele_register = {"a": 1}
    class updates: device_fw = "SimpleVNA V2.0"


app = _App()


def warte(n):
    ende = time.time() + 3
    while len(gesendet) < n and time.time() < ende:
        time.sleep(0.05)
    time.sleep(0.15)


def test_ohne_zustimmung_nichts_senden():
    assert not t.entschieden() and not t.erlaubt()
    t.ereignis(app, "verbinden", ok=True)
    time.sleep(0.3)
    assert gesendet == []
    assert "verbinden" in t.liste_text()   # die lokale Liste gibt es immer


def test_mit_zustimmung_einmal_und_ohne_seriennummer():
    t.setze(True)
    t.ereignis(app, "verbinden", ok=True)
    warte(1)
    assert len(gesendet) == 1
    assert "GEHEIMESERIENNUMMER123" not in json.dumps(gesendet[0])
    t.ereignis(app, "verbinden", ok=True)
    warte(1)
    assert len(gesendet) == 1   # gleiches Ereignis nur einmal


def test_kalibrierung_nur_kennzahlen():
    cal = core.Calibration()
    cal.freq = np.linspace(1e6, 1e8, 11)
    cal.open = np.ones(11) * 0.99 + 0j
    cal.short = -np.ones(11) * 0.98 + 0j
    cal.load = np.ones(11) * 0.01 + 0j
    t.ereignis(app, "kalibrierung", ok=True, **t.kal_kennzahlen(cal))
    warte(2)
    assert len(gesendet) == 2
    satz = gesendet[1]
    assert satz["punkte"] == 11 and "open_median" in satz
    assert not any(isinstance(v, list) for v in satz.values())   # keine Kurven


def test_widerruf_stoppt_senden():
    t.setze(False)
    t.ereignis(app, "aufspielen", ok=True, nach="2.0")
    time.sleep(0.3)
    assert len(gesendet) == 2


if __name__ == "__main__":
    fehler = 0
    for name, fn in list(globals().items()):   # in der Reihenfolge der Datei (die Tests bauen aufeinander auf)
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok    ", name)
            except Exception as exc:   # noqa: BLE001
                fehler += 1
                print("FEHLER", name, repr(exc))
    print(("%d Fehler" % fehler) if fehler else "alle in Ordnung")
    sys.exit(1 if fehler else 0)
