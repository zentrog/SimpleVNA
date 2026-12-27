"""Die Sprache darf nie bestimmen, WAS das Programm tut (Geraeteerkennung, Befehle, Vergleiche).
Haengt man _t(...) an einen Schluessel, Befehl oder Vergleich, erkennt das Programm in Englisch ein Geraet anders als in Deutsch."""
import ast
import os
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))


def _ist_t(n):
    return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_t"


def test_kein_t_als_schluessel_oder_vergleich():
    treffer = []
    # Geraete- und Protokollcode: hier darf die Sprache nie mitreden. (In Anzeigetabellen wie advice.py oder bauteile.py
    # sind uebersetzte Schluessel erlaubt, solange sie nur dort angezeigt werden.)
    for name in ("geraete.py", "flasher.py", "sdkarte.py", "update.py", "h4sicherung.py", "fv2box.py", "dfu.py"):
        f = SRC / "simplevna" / name
        if not f.exists():
            continue
        baum = ast.parse(f.read_text(encoding="utf-8-sig"))
        for n in ast.walk(baum):
            if isinstance(n, ast.Dict):
                treffer += [(f.name, k.lineno) for k in n.keys if k is not None and _ist_t(k)]
            elif isinstance(n, ast.Subscript) and _ist_t(n.slice):
                treffer.append((f.name, n.lineno))
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "pop", "setdefault") \
                    and n.args and _ist_t(n.args[0]):
                treffer.append((f.name, n.lineno))
            elif isinstance(n, ast.Compare) and (_ist_t(n.left) or any(_ist_t(c) for c in n.comparators)) \
                    and not all(isinstance(o, (ast.Is, ast.IsNot)) for o in n.ops):
                treffer.append((f.name, n.lineno))
    assert not treffer, treffer


def test_core_kennung_und_befehle():
    quelltext = (SRC / "simplevna" / "core.py").read_text(encoding="utf-8-sig")
    baum = ast.parse(quelltext)
    for n in ast.walk(baum):
        if isinstance(n, ast.FunctionDef) and n.name in ("identity", "_erkenne"):
            assert not any(_ist_t(x) for x in ast.walk(n) if isinstance(x, ast.Call) and _ist_t(x)
                           and x.args and isinstance(x.args[0], ast.Constant)
                           and x.args[0].value in ("Bauart", "Protokoll", "Hardware")), n.name
    for befehl in ("cal off", "cal on", "data 0", "data 1"):
        assert '_t("%s")' % befehl not in quelltext, befehl


def test_geraetekennung_gleich_in_beiden_sprachen():
    os.environ["SIMPLEVNA_LANG"] = "en"
    from simplevna import core, geraete

    class Dummy(core.Device):
        text_family = False
        def _ask(self, request, count, timeout=1.0):
            return {0xF0: [2], 0xF1: [1], 0xF2: [4], 0xF3: [2], 0xF4: [0]}[request[1]]
    d = Dummy()
    k = d.identity()
    assert set(k) == {"Bauart", "Protokoll", "Hardware", "FW-Haupt", "FW-Neben"}, k
    e = geraete.erkenne(0x04B4, 0x0008, "", "", k)
    assert len(e.kandidaten) == 3 and all(p.key.startswith("litevna") for p in e.kandidaten)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok    ", n)
    print("3 von 3 in Ordnung")
