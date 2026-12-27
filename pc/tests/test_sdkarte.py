"""SD-Karte über USB (sdkarte.py) gegen ein nachgebautes Gerät, ohne echte Hardware.
Läuft mit: python pc/tests/test_sdkarte.py (Windows, Linux, Raspberry Pi, Mac)."""

import os
os.environ.setdefault("SIMPLEVNA_LANG", "de")   # die Pruefungen vergleichen deutsche Texte; mit SIMPLEVNA_LANG=en gibt es eigene Englisch-Pruefungen
import sys
import threading
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from simplevna import sdkarte  # noqa: E402


class FalschesGeraet:
    """Antwortet wie die Firmware: je Zeile eine Antwort und danach "ch> "."""

    def __init__(self):
        self.lock = threading.Lock()
        self.timeout = 0.05
        self.karte = {"UPDATE.BIN": (b"\x01\x02" * 700, "UPDATE.BIN"),
                      "LITEVN~1.BIN": (bytes(range(256)) * 10, "liteVNA64-20261218.bin")}
        self.raus = b""
        self.zeile = b""
        self.put = None
        self.kaputt = False  # Schreibfehler nachstellen

    @property
    def in_waiting(self):
        return len(self.raus)

    def reset_input_buffer(self):
        self.raus = b""

    def read(self, n):
        d, self.raus = self.raus[:n], self.raus[n:]
        return d

    def write(self, data):
        for c in data:
            if c == 0:
                self.zeile = b""
            elif c == 13:
                if self.zeile:
                    self.raus += self.befehl(self.zeile.decode()).encode() + b"ch> "
                self.zeile = b""
            else:
                self.zeile += bytes([c])

    def befehl(self, z):
        cmd, _, args = z.partition(" ")
        if cmd == "sdls":
            out = "".join(f"{k} {len(v[0])} {v[1]}\r\n" for k, v in self.karte.items())
            return out + "space 1000 15000000\r\nend\r\n"
        if cmd == "sdget":
            if args not in self.karte:
                return "sd error\r\n"
            d = self.karte[args][0]
            return "".join(d[i:i + 32].hex() + "\r\n" for i in range(0, len(d), 32)) + f"end {zlib.crc32(d):08x}\r\n"
        if cmd == "sdput":
            a = args.split()
            if a[0] in ("end", "abort"):
                name, size, buf = self.put
                self.put = None
                if a[0] == "end" and len(buf) == size and zlib.crc32(bytes(buf)) == int(a[1], 16) and not self.kaputt:
                    self.karte[name] = (bytes(buf), name)
                    return "ok\r\n"
                return "ok\r\n" if a[0] == "abort" else "error check\r\n"
            self.put = (a[0], int(a[1]), bytearray())
            return "ready\r\n"
        if cmd == "w":
            self.put[2].extend(bytes.fromhex(args))
            return ""
        if cmd == "sddel":
            return "ok\r\n" if self.karte.pop(args, None) else "error -4\r\n"
        return "?\r\n"


class Vna:
    def __init__(self):
        self.serial = FalschesGeraet()


class Dev:
    text_family = False

    def __init__(self):
        self.vna = Vna()


def test_liste():
    d = Dev()
    dateien, frei, gesamt = sdkarte.liste(d)
    assert [x.name for x in dateien] == ["UPDATE.BIN", "LITEVN~1.BIN"]
    assert dateien[1].lang == "liteVNA64-20261218.bin" and dateien[1].groesse == 2560
    assert frei == 1000 and gesamt == 15000000


def test_holen():
    d = Dev()
    assert sdkarte.holen(d, "LITEVN~1.BIN", 2560) == bytes(range(256)) * 10
    try:
        sdkarte.holen(d, "FEHLT.BIN")
        raise AssertionError("fehlende Datei nicht gemeldet")
    except sdkarte.KartenFehler:
        pass


def test_senden_und_loeschen():
    d = Dev()
    daten = os.urandom(5000)
    sdkarte.senden(d, daten, "NEU.BIN")
    assert d.vna.serial.karte["NEU.BIN"][0] == daten
    sdkarte.loeschen(d, "NEU.BIN")
    assert "NEU.BIN" not in d.vna.serial.karte


def test_senden_fehler_laesst_karte():
    d = Dev()
    d.vna.serial.kaputt = True
    try:
        sdkarte.senden(d, b"abc" * 100, "UPDATE.BIN")
        raise AssertionError("Fehler nicht gemeldet")
    except sdkarte.KartenFehler:
        pass
    assert d.vna.serial.karte["UPDATE.BIN"][0] == b"\x01\x02" * 700  # alte Datei unverändert


def test_name_geprueft():
    try:
        sdkarte.senden(Dev(), b"x", "zu_langer_name.bin")
        raise AssertionError("falscher Name angenommen")
    except ValueError:
        pass


def test_kurzname():
    assert sdkarte.kurzname("liteVNA64-20261218.bin") == "LITEVNA6.BIN"
    assert sdkarte.kurzname("liteVNA64-20261218.bin", ["LITEVNA6.BIN"]) == "LITEVN~1.BIN"
    assert sdkarte.kurzname("mess ung.s1p") == "MESSUNG.S1P"
    assert sdkarte.firmware_version("2SimpleVNA for LiteVNA 64 (DO1ANB) V1.9 Dec 20") == (1, 9)


if __name__ == "__main__":
    fehler = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_")]
    for name, f in tests:
        try:
            f()
            print("ok    ", name)
        except Exception as exc:  # noqa: BLE001
            fehler += 1
            print("FEHLER", name, type(exc).__name__, exc)
    print(f"{len(tests) - fehler} von {len(tests)} in Ordnung")
    sys.exit(1 if fehler else 0)
