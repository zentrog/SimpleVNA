"""Erkennung der Geraete: nie ein falsches Profil "SICHER"; bei Unsicherheit nur WAHRSCHEINLICH/UNBEKANNT.
Lauf: python pc/tests/test_erkennung.py"""
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HIER, "..", "src"))
os.environ.setdefault("SIMPLEVNA_LANG", "de")

from simplevna import geraete as g  # noqa: E402

LITE, V2 = (0x04B4, 0x0008), (0x04B4, 0x0008)
TEXT = (0x0483, 0x5740)


def kennung(bauart=2, haupt=2, platine=0):
    return {"Bauart": bauart, "Protokoll": 1, "Hardware": platine, "FW-Haupt": haupt, "FW-Neben": 0}


def profil_key(e):
    return e.profil.key if e.profil else None


def pruefe(name, e, soll_stufe, soll_key=None, erlaubt_keys=None):
    fehler = []
    if e.stufe != soll_stufe:
        fehler.append("Stufe %s statt %s" % (e.stufe, soll_stufe))
    if soll_key is not None and profil_key(e) != soll_key:
        fehler.append("Profil %s statt %s" % (profil_key(e), soll_key))
    if soll_stufe != g.SICHER and e.profil is not None:
        fehler.append("Profil gewaehlt, obwohl nicht sicher")
    if erlaubt_keys is not None:
        falsch = [p.key for p in e.kandidaten if p.key not in erlaubt_keys]
        if falsch:
            fehler.append("Kandidaten ausserhalb der Familie: %s" % falsch)
    print(("FEHLER " if fehler else "ok     ") + name + ("  " + "; ".join(fehler) if fehler else ""))
    return not fehler


def main():
    ok = True
    binaer = {"litevna64", "litevna67", "litevna62", "nanovna_v2", "nanovna_v2plus", "nanovna_v2plus4"}
    lite = {"litevna64", "litevna67", "litevna62"}
    v2 = {"nanovna_v2", "nanovna_v2plus", "nanovna_v2plus4"}
    # Lite (Hersteller-FW, Register Hauptversion 2): nur wahrscheinlich, nur Lite-Kandidaten, kein V2
    ok &= pruefe("Lite Hersteller-FW", g.erkenne(*LITE, "", kennung=kennung(haupt=2)), g.WAHRSCHEINLICH, None, lite)
    # Lite mit unserer FW, Versionstext nennt "for LiteVNA 64"
    ok &= pruefe("Lite SimpleVNA-FW", g.erkenne(*LITE, "SimpleVNA ... for LiteVNA 64", kennung=kennung(haupt=2)), g.SICHER, "litevna64")
    # Lite mit Labor-/ESP-FW ohne diesen Text: nicht sicher, aber auch nicht als V2 erkannt
    ok &= pruefe("Lite Labor-FW ohne Text", g.erkenne(*LITE, "LABOR lite-esp", kennung=kennung(haupt=2)), g.WAHRSCHEINLICH, None, lite)
    # Register nicht lesbar (Anschluss gestoert): kein Profil, Kandidaten nur Binaerfamilie
    ok &= pruefe("Register nicht lesbar", g.erkenne(*LITE, "", kennung={}), g.WAHRSCHEINLICH, None, binaer)
    ok &= pruefe("Register unvollstaendig", g.erkenne(*LITE, "", kennung={"Bauart": 2}), g.WAHRSCHEINLICH, None, binaer)
    # V2-Familie
    for pl, key in ((0, "nanovna_v2"), (1, "nanovna_v2"), (2, "nanovna_v2"), (3, "nanovna_v2plus"), (4, "nanovna_v2plus4")):
        ok &= pruefe("V2 Platine %d" % pl, g.erkenne(*V2, "", kennung=kennung(haupt=1, platine=pl)), g.SICHER, key)
    ok &= pruefe("V2 unbekannte Platine", g.erkenne(*V2, "", kennung=kennung(haupt=1, platine=9)), g.WAHRSCHEINLICH, None, v2)
    # Bootloader
    ok &= pruefe("Bootloader", g.erkenne(*LITE, "", kennung=kennung(haupt=0xFF)), g.UNBEKANNT)
    # Fremde Bauart (Register 0xF0 != 2) darf nie als Lite/V2 sicher werden
    ok &= pruefe("Bauart 7", g.erkenne(*LITE, "", kennung=kennung(bauart=7, haupt=2)), g.WAHRSCHEINLICH, None, binaer)
    # Textfamilie: das Geraet sagt es selbst
    for modell, key in (("NanoVNA-H4", "nanovna_h4"), ("NanoVNA-H", "nanovna_h"), ("SV4401A", "sv4401a"),
                        ("SV6301A", "sv6301a"), ("NanoVNA-F_V2", "nanovna_f_v2"), ("NanoVNA-F_V3", "nanovna_f_v3"),
                        ("NanoVNA-F", "nanovna_f")):
        ok &= pruefe("Text %s" % modell, g.erkenne(*TEXT, "", modell=modell), g.SICHER, key)
    # Textfamilie ohne Modellname: nie sicher
    text_keys = {p.key for p in g.PROFILE if TEXT in p.usb}
    ok &= pruefe("Text ohne Modell", g.erkenne(*TEXT, ""), g.WAHRSCHEINLICH, None, text_keys)
    ok &= pruefe("Text F072 ohne Modell", g.erkenne(*TEXT, "", plattform="STM32F072"), g.WAHRSCHEINLICH, None, {"nanovna_h"})  # nur wahrscheinlich
    # Textgeraet darf nie als Binaergeraet und umgekehrt auftauchen
    for p in g.PROFILE:
        if TEXT in p.usb and p.protokoll != "text":
            ok = False; print("FEHLER Profil", p.key, "Protokoll")
    # Unbekannte USB-ID
    ok &= pruefe("Unbekannte ID", g.erkenne(0x1234, 0x5678, ""), g.UNBEKANNT)
    # Kein Modellname darf ein Binaergeraet in die Textfamilie ziehen
    ok &= pruefe("Modellname H4 auf Lite-USB-ID", g.erkenne(*LITE, "", modell="NanoVNA-H4", kennung=kennung(haupt=2)), g.WAHRSCHEINLICH, None, lite)
    print("ALLES OK" if ok else "FEHLER VORHANDEN")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
