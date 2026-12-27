"""Englische Oberflaeche: Vollstaendigkeit und Grundverhalten (ohne Geraet).
Aufruf: python pc/tests/test_englisch.py   (laeuft auf Windows, Linux, Raspberry Pi und Mac gleich)."""
import ast
import os
import re
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
os.environ["SIMPLEVNA_LANG"] = "en"


def _schluessel():
    keys = set()
    for f in (SRC / "simplevna").glob("*.py"):
        if f.name == "lang_en.py":
            continue
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8-sig"))):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_t" and n.args
                    and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                keys.add(n.args[0].value)
    return keys


def _marken(s):
    return sorted(re.findall(r"\{\d*[^{}]*\}", s)), sorted(re.findall(r"</?(?:b|i|u|p|br|h\d|ul|ol|li|tr|td|th|table|span|img|div|style|title|html|head|body|a|code|small|meta)\b", s)), s.count("\n")


def test_jeder_text_ist_uebersetzt():
    from simplevna.lang_en import EN
    fehlt = [k for k in _schluessel() if k not in EN]
    assert not fehlt, fehlt[:5]


def test_platzhalter_und_tags_stimmen():
    from simplevna.lang_en import EN
    schlecht = [k for k, v in EN.items() if _marken(k) != _marken(v)]
    assert not schlecht, schlecht[:3]


def test_zahlen_mit_punkt():
    from simplevna import core, i18n
    assert i18n.ist_englisch()
    assert core.num(1.5, 2) == "1.50"
    assert core.fmt_freq(14.2e6) == "14.200 MHz"


def test_deutsch_bleibt_deutsch():
    code = ("import os; os.environ['SIMPLEVNA_LANG']='de'; import sys; sys.path.insert(0, %r); "
            "from simplevna import core, i18n; assert not i18n.ist_englisch(); "
            "assert core.num(1.5, 2) == '1,50'; assert i18n._t('Messen') == 'Messen'" % str(SRC))
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


if __name__ == "__main__":
    fehler = 0
    laeufe = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    for name, fn in laeufe:
        try:
            fn()
            print("ok    ", name)
        except Exception as e:
            fehler += 1
            print("FEHLER", name, type(e).__name__, e)
    print(len(laeufe) - fehler, "von", len(laeufe), "in Ordnung")
    sys.exit(1 if fehler else 0)
