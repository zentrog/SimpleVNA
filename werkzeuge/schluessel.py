"""Liest alle _t(...)-Texte aus dem Programm (deutsche Schluessel) und schreibt werkzeuge/schluessel.json.
Mit 'fehlend' werden nur die ohne englische Uebersetzung gezeigt."""
import ast
import json
import sys
from pathlib import Path

Q = Path(__file__).resolve().parent.parent / "pc" / "src" / "simplevna"


def schluessel():
    keys = {}
    for f in sorted(Q.glob("*.py")):
        if f.name in ("i18n.py", "lang_en.py"):
            continue
        t = ast.parse(f.read_text(encoding="utf-8-sig"))
        for n in ast.walk(t):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_t" and n.args \
                    and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                keys.setdefault(n.args[0].value, f.name)
    return keys


if __name__ == "__main__":
    k = schluessel()
    en = {}
    d = Path(__file__).parent / "uebersetzung"
    for j in sorted(d.glob("*.json")) if d.exists() else []:
        en.update(json.loads(j.read_text(encoding="utf-8")))
    fehlend = [s for s in k if s not in en]
    if len(sys.argv) > 1 and sys.argv[1] == "fehlend":
        print(json.dumps(fehlend, ensure_ascii=False, indent=1))
    print(len(k), "Texte,", len(en), "uebersetzt,", len(fehlend), "fehlen", file=sys.stderr)
