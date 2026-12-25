"""Virtuelles NanoVNA-D-artiges Geraet (Textschnittstelle) mit echtem Fehlermodell fuer Pruefungen ohne Hardware.
Wirkt wie ein pyserial-Objekt (write / read / in_waiting / reset_input_buffer / close / timeout / lock).
Befehle: version, info, sweep [start stop [punkte]], frequencies, cal on|off, data 0|1.
Das Pruefobjekt ist ein Reflexionsfaktor G(f) (Standard: offener Anschluss, G=1). Mit 'cal off' liefert das
Geraet den Rohwert des Fehlermodells, mit 'cal on' den korrigierten Wert (S11 in data 0; data 1 = 0)."""
import threading

import numpy as np

EOL, PROMPT = "\r\n", "ch> "


class FakeSerial:
    def __init__(self, modell, start=None, stop=None, punkte=101, dut=lambda f: np.ones_like(f, dtype=complex), version="simulator 0.1"):
        self.m, self.dut, self.version = modell, dut, version
        self.start = int(start if start is not None else modell.f[0])
        self.stop = int(stop if stop is not None else modell.f[-1])
        self.punkte, self.cal_an = punkte, True
        self.lock, self.timeout, self.is_open = threading.RLock(), 1.0, True
        self._ein, self._aus = b"", b""

    def write(self, daten):
        self._ein += daten
        while b"\r" in self._ein:
            z, self._ein = self._ein.split(b"\r", 1)
            self._aus += self._befehl(z.decode("latin-1").strip()).encode("latin-1")
        return len(daten)

    def read(self, n=1):
        b, self._aus = self._aus[:n], self._aus[n:]
        return b

    @property
    def in_waiting(self):
        return len(self._aus)

    def reset_input_buffer(self):
        self._aus = b""

    def close(self):
        self.is_open = False

    def freqs(self):
        return np.round(np.linspace(self.start, self.stop, self.punkte)).astype(np.int64)

    def messwerte(self):
        f = self.freqs().astype(float)
        G = self.dut(f)
        return self.m.korrigiert(self.m.roh(G, f), f) if self.cal_an else self.m.roh(G, f)

    def _befehl(self, c):
        echo = c + EOL
        if not c:
            return PROMPT
        t = c.split(); n = t[0]
        if n == "version":
            return echo + self.version + EOL + PROMPT
        if n == "sweep" and len(t) >= 3:
            self.start, self.stop = int(t[1]), int(t[2])
            if len(t) > 3:
                self.punkte = int(t[3])
            return echo + PROMPT
        if n == "sweep":
            return echo + f"{self.start} {self.stop} {self.punkte}" + EOL + PROMPT
        if n == "frequencies":
            return echo + EOL.join(str(int(f)) for f in self.freqs()) + EOL + PROMPT
        if n == "cal" and len(t) > 1 and t[1] in ("on", "off"):
            self.cal_an = t[1] == "on"
            return echo + PROMPT
        if n == "data":
            k = int(t[1]) if len(t) > 1 else 0
            w = self.messwerte() if k == 0 else np.zeros(self.punkte, complex)
            return echo + EOL.join("%.9f %.9f" % (v.real, v.imag) for v in w) + EOL + PROMPT
        return echo + f"{n}?" + EOL + PROMPT
