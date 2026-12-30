"""Holt die anonyme Rueckmeldung vom Server (per FTPS, Zugang wie ftp_hochladen.py) und zeigt eine Uebersicht.

Aufruf:  python telemetrie_abholen.py
Die Rohdaten werden unter eigene-daten/telemetrie-abruf/ gesammelt (nicht im Repository).
"""
import io
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ftp_hochladen as f

ZIEL = Path(__file__).resolve().parents[2] / "eigene-daten" / "telemetrie-abruf"


def holen():
    ftp = f.verbinden()
    puffer = io.BytesIO()
    try:
        ftp.cwd("daten-telemetrie")
        ftp.retrbinary("RETR telemetrie.jsonl", puffer.write)
    except Exception as e:  # noch keine Datei = noch keine Meldungen
        print("Noch keine Meldungen auf dem Server (%s)." % e)
        return b""
    finally:
        try:
            ftp.quit()
        except Exception:
            pass
    return puffer.getvalue()


def uebersicht(zeilen):
    print("Meldungen insgesamt:", len(zeilen))
    if not zeilen:
        return

    def zaehle(titel, schluessel):
        c = Counter(str(z.get(schluessel, "?")) for z in zeilen if schluessel in z)
        if c:
            print("\n" + titel)
            for k, n in c.most_common(15):
                print("  %4d  %s" % (n, k))

    zaehle("Ereignisse", "ereignis")
    zaehle("Geraete (Modell)", "modell")
    zaehle("Firmware", "firmware")
    zaehle("SimpleVNA-Version", "version")
    zaehle("Betriebssystem", "system")
    zaehle("Sprache", "sprache")
    fehler = [z for z in zeilen if z.get("ok") is False]
    print("\nFehlgeschlagen:", len(fehler))
    for k, n in Counter((z.get("modell", "?"), z.get("ereignis", "?"), z.get("fehler", "")) for z in fehler).most_common(15):
        print("  %4d  %s / %s: %s" % (n, *k))
    kal = [z for z in zeilen if z.get("ereignis") == "kalibrierung"]
    if kal:
        print("\nKalibrierungen:", len(kal), "| davon gueltig:", sum(1 for z in kal if z.get("gueltig")))


def main():
    roh = holen()
    ZIEL.mkdir(parents=True, exist_ok=True)
    if roh:
        (ZIEL / "telemetrie.jsonl").write_bytes(roh)
    zeilen = []
    for z in roh.decode("utf-8", "replace").splitlines():
        try:
            zeilen.append(json.loads(z))
        except ValueError:
            pass
    uebersicht(zeilen)
    print("\nRohdaten:", ZIEL / "telemetrie.jsonl")


if __name__ == "__main__":
    main()
