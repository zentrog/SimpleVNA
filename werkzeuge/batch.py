"""batch.py N [GROESSE]  zeigt Stapel N der festen Schluesselliste (nummeriert).
batch.py bauen         prueft die Uebersetzungen und schreibt pc/src/simplevna/lang_en.py"""
import json
import re
import sys
from pathlib import Path

H = Path(__file__).parent
KEYS = json.loads((H / "schluessel_fest.json").read_text(encoding="utf-8"))
GR = 100


def felder(s):
    return sorted(re.findall(r"\{\d*[^{}]*\}", s)), sorted(re.findall(r"</?(?:b|i|u|p|br|h\d|ul|ol|li|tr|td|th|table|span|img|div|style|title|html|head|body|a|code|small|meta)\b", s)), s.count("\n")


def bauen():
    en, fehler = {}, 0
    for j in sorted((H / "uebersetzung").glob("[0-9]*.json")):
        n = int(j.stem)
        liste = json.loads(j.read_text(encoding="utf-8"))
        ks = KEYS[n * GR:(n + 1) * GR]
        if len(liste) != len(ks):
            print(f"{j.name}: {len(liste)} Eintraege, erwartet {len(ks)}")
            fehler += 1
            continue
        for de, e in zip(ks, liste):
            if felder(de)[0] != felder(e)[0] or felder(de)[1] != felder(e)[1] or felder(de)[2] != felder(e)[2]:
                print(f"{j.name}: Platzhalter/Tags/Zeilen passen nicht:\n  DE {de[:120]!r}\n  EN {e[:120]!r}")
                fehler += 1
            en[de] = e
    for j in sorted((H / "uebersetzung").glob("x*.json")):   # Nachtraege als Schluessel -> Text
        en.update(json.loads(j.read_text(encoding="utf-8")))
    out = H.parent / "pc" / "src" / "simplevna" / "lang_en.py"
    out.write_text('"""Englische Texte (erzeugt aus werkzeuge/uebersetzung, nicht von Hand aendern)."""\n\nEN = '
                   + json.dumps(en, ensure_ascii=False, indent=0).replace("\n ", "\n") + "\n", encoding="utf-8")
    print(len(en), "Texte geschrieben,", fehler, "Fehler;", len(KEYS) - len([k for k in KEYS if k in en]), "fehlen noch")


if __name__ == "__main__":
    if sys.argv[1] == "bauen":
        bauen()
    else:
        n = int(sys.argv[1])
        for i, k in enumerate(KEYS[n * GR:(n + 1) * GR]):
            print(f"[{i}] {k}")
