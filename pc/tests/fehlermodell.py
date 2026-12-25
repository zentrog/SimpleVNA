"""Ein-Tor-Fehlermodell (3 Terme) fuer die Simulation von Messgeraeten in den Pruefungen.

Rohwert  m = e00 + R*G / (1 - e11*G)   fuer ein Pruefobjekt mit Reflexionsfaktor G.
Die Terme lassen sich aus roher Offen/Kurz/Last-Messung gewinnen (Normale ideal: +1, -1, 0).
Dieses Modul enthaelt nur Rechnung, keine Geraetedaten. Lader fuer echte Aufnahmen stehen unten und
funktionieren nur, wenn die Aufnahmen im Arbeitsordner labor/ liegen (nicht Teil der Veroeffentlichung)."""
import json
import os
import struct
from pathlib import Path

import numpy as np

LABOR = Path(__file__).resolve().parents[2] / "labor"


class Fehlermodell:
    def __init__(self, f, e00, e11, R, name=""):
        self.f, self.e00, self.e11, self.R = (np.asarray(x) for x in (f, e00, e11, R))
        self.name = name

    def _at(self, f):
        if f is None:
            return self.e00, self.e11, self.R
        f = np.asarray(f, float)
        ip = lambda v: np.interp(f, self.f, v.real) + 1j * np.interp(f, self.f, v.imag)
        return ip(self.e00), ip(self.e11), ip(self.R)

    def roh(self, G, f=None):
        e00, e11, R = self._at(f)
        G = np.asarray(G, dtype=complex)
        return e00 + R * G / (1 - e11 * G)

    def korrigiert(self, m, f=None):
        e00, e11, R = self._at(f)
        d = np.asarray(m, dtype=complex) - e00
        return d / (R + e11 * d)


def aus_osl(f, offen, kurz, last, name=""):
    """3-Term-Modell aus roher Offen/Kurz/Last-Messung (ideale Normale +1, -1, 0)."""
    e00 = np.asarray(last, complex)
    a = np.asarray(offen, complex) - e00
    b = np.asarray(kurz, complex) - e00
    e11 = (a + b) / (a - b)
    return Fehlermodell(f, e00, e11, a * (1 - e11), name)


# ---- Lader fuer echte Aufnahmen (nur mit labor/-Daten) -------------------------------------------------
def h4(pfad=None):
    pfad = pfad or LABOR / "geraete" / "h4" / "messungen" / "fehlerterme_h4_23-12-2026.json"
    p = json.load(open(pfad, encoding="utf-8"))["punkte"]
    c = lambda k: np.array([complex(*x[k]) for x in p])
    return Fehlermodell([x["f"] for x in p], c("e00"), c("e11"), c("R"), "H4 Rohmessung 23.12.2026")


def lite64_band(nummer, ordner=None):
    """Band-Kalibrierdateien KB<nn>{O,S,L}.CAL der Lite-64-SD-Karte (Kopf 32 Byte, dann komplexe float32)."""
    ordner = Path(ordner or LABOR / "geraete" / "litevna64" / "sd_karte")
    teile = {}
    for t in "OSL":
        d = (ordner / f"KB{nummer}{t}.CAL").read_bytes()
        _, _, f0, f1, nv, _ = struct.unpack_from("<IIQQII", d, 0)
        n = nv & 0xFFFF
        z = np.frombuffer(d[32:32 + 8 * n], dtype="<f4").reshape(n, 2)
        teile[t] = z[:, 0] + 1j * z[:, 1]
    f = np.linspace(f0, f1, n)
    return aus_osl(f, teile["O"], teile["S"], teile["L"], f"Lite64 Band {nummer}")


def sv4401(datei):
    """.cal-Datei der 4401-SD-Karte; Felder 0/1/2 sind die rohen Messungen von Offen/Kurz/Last (erschlossen)."""
    d = Path(datei).read_bytes()
    n = struct.unpack_from("<H", d, 20)[0]
    f = np.array(struct.unpack_from("<%dQ" % n, d, 24), float)
    off = 24 + 1001 * 8
    z = np.frombuffer(d[off:off + 11 * 1001 * 8], dtype="<f4").reshape(11, 1001, 2)
    F = (z[..., 0] + 1j * z[..., 1])[:, :n]
    return aus_osl(f, F[0], F[1], F[2], "4401 " + Path(datei).name)
