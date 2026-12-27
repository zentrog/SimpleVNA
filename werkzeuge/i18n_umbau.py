"""Umbau fuer die Zweisprachigkeit: packt jeden sichtbaren deutschen Text im Programm in _t(...).

Aufruf:  python werkzeuge/i18n_umbau.py schreiben   (Dateien umbauen)
         python werkzeuge/i18n_umbau.py zaehlen    (nur zaehlen)
Schluessel fuer die Liste: python werkzeuge/i18n_umbau.py schluessel  -> werkzeuge/schluessel.json
"""

import ast
import json
import re
import sys
from pathlib import Path

QUELLE = Path(__file__).resolve().parent.parent / "pc" / "src" / "simplevna"
AUSNAHME = {"i18n.py", "lang_en.py", "__init__.py", "__main__.py"}
# Methoden, deren Textargumente nie angezeigt werden
STILL = {"get", "startswith", "endswith", "split", "rsplit", "join", "replace", "strip", "lstrip", "rstrip",
         "find", "rfind", "count", "index", "encode", "decode", "open", "getattr", "setattr", "hasattr", "pop",
         "setdefault", "match", "search", "sub", "findall", "compile", "fullmatch", "lower", "upper", "casefold",
         "isinstance", "write", "read_text", "write_text", "joinpath", "glob", "rglob", "with_suffix", "setObjectName",
         "setProperty", "property", "connect", "debug", "info", "warning", "error", "exception", "addAction_",
         "setStyleSheet", "setFont", "setFamily", "format_exc", "getenv", "environ", "load", "loads", "dumps",
         "removeprefix", "removesuffix", "partition", "rpartition", "setCurrentText_", "unpack", "pack", "run",
         "namedtuple", "Enum", "TypeVar", "QFont", "Popen", "check_output", "call", "setFormat", "setNameFilter_", "exists", "is_file", "mkdir", "stem"}


TECHNISCH = re.compile(r"(://|^--|^color:|\.(png|pdf|bin|txt|npz|wav|html|json|csv|s1p|s2p|exe|zip|py)\b|^0x|VID_|^[A-Za-z]+\.[A-Za-z]+\.|\{\d+\}\.\w+$|^zeile)")
ECHT_ENGLISCH = {"Consolas", "Fusion", "Cable", "Contents", "MacOS", "DipStick", "DipStickPC", "EasyVNA", "SimpleVNA",
                 "LiteVNA", "NanoVNA-F", "NanoVNA-H", "NanoVNA-H4", "NanoVNAH4", "Touchstone", "Eco", "Moxon", "Balun", "Unun",
                 "Ruthroff", "FT-240", "RG-58", "Phosphor", "FW-Haupt", "FW-Neben"}
VERGLEICH = set()


def kandidat(s: str) -> bool:
    if TECHNISCH.search(s) or s.strip() in ECHT_ENGLISCH:
        return False
    if not re.search(r"[A-Za-zÄÖÜäöüß]{2}", s):
        return False
    t = s.strip()
    if " " in t or "\n" in t:
        return bool(re.search(r"[A-Za-zÄÖÜäöüß]{3}", t))
    # einzelnes Wort: nur wenn gross geschrieben oder mit Umlaut
    return len(t) >= 3 and (t[0].isupper() or bool(re.search(r"[äöüÄÖÜß]", t))) and not (re.fullmatch(r"[A-Z0-9_]+", t) and len(t) < 5)


def stumm_aufruf(call: ast.Call) -> bool:
    f = call.func
    name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
    return name in STILL


class Sammler(ast.NodeVisitor):
    def __init__(self, quelle: bytes, zeilenstart):
        self.q = quelle
        self.zs = zeilenstart
        self.ersatz = []      # (start, ende, neuer Text)
        self.schluessel = set()
        self.uebersprungen = []

    def pos(self, n):
        return self.zs[n.lineno - 1] + n.col_offset, self.zs[n.end_lineno - 1] + n.end_col_offset

    def seg(self, n):
        a, b = self.pos(n)
        return self.q[a:b].decode("utf-8")

    def visit_Module(self, n):
        self._doc(n.body)
        self.generic_visit_docs(n)

    def generic_visit_docs(self, n):
        for ch in ast.iter_child_nodes(n):
            self.visit(ch)

    def _doc(self, body):
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                and isinstance(body[0].value.value, str):
            self.docs.add(id(body[0].value))

    docs = set()

    def visit_FunctionDef(self, n):
        self._doc(n.body)
        self.generic_visit(n)

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef

    def visit_Compare(self, n):
        # Vergleiche mit Texten bleiben unveraendert (kein Anzeigetext)
        for ch in [n.left, *n.comparators]:
            if isinstance(ch, ast.Constant):
                self.docs.add(id(ch))
                if isinstance(ch.value, str):
                    VERGLEICH.add(ch.value)
            if isinstance(ch, (ast.Tuple, ast.List, ast.Set)):
                for e in ch.elts:
                    if isinstance(e, ast.Constant):
                        self.docs.add(id(e))
                        if isinstance(e.value, str):
                            VERGLEICH.add(e.value)
        self.generic_visit(n)

    def visit_Subscript(self, n):
        if isinstance(n.slice, ast.Constant):
            self.docs.add(id(n.slice))
        self.generic_visit(n)

    def visit_Dict(self, n):
        for k in n.keys:
            if isinstance(k, ast.Constant):
                self.docs.add(id(k))
        self.generic_visit(n)

    def visit_Call(self, n):
        if stumm_aufruf(n):
            for a in [*n.args, *[k.value for k in n.keywords]]:
                for x in ast.walk(a):
                    if isinstance(x, ast.Constant):
                        self.docs.add(id(x))
        self.generic_visit(n)

    def visit_keyword(self, n):
        if n.arg in ("name", "objectName", "key", "mode", "encoding", "errors", "sep", "end", "flush", "dtype",
                     "style", "kind", "role", "fmt", "format_"):
            if isinstance(n.value, ast.Constant):
                self.docs.add(id(n.value))
        self.generic_visit(n)

    def visit_Constant(self, n):
        if not isinstance(n.value, str) or id(n) in self.docs:
            return
        if not kandidat(n.value):
            return
        a, b = self.pos(n)
        self.ersatz.append((a, b, "_t(" + self.q[a:b].decode("utf-8") + ")"))
        self.schluessel.add(n.value)

    def visit_JoinedStr(self, n):
        if id(n) in self.docs:
            return
        vorlage, args = [], []
        text_da = False
        for v in n.values:
            if isinstance(v, ast.Constant):
                vorlage.append(v.value.replace("{", "{{").replace("}", "}}"))
                if re.search(r"[A-Za-zÄÖÜäöüß]{2}", v.value):
                    text_da = True
            else:
                spec = ""
                if v.format_spec is not None:
                    if not all(isinstance(x, ast.Constant) for x in v.format_spec.values):
                        self.uebersprungen.append((n.lineno, "verschachteltes Format"))
                        return
                    spec = ":" + "".join(x.value for x in v.format_spec.values)
                conv = {-1: "", 115: "!s", 114: "!r", 97: "!a"}[v.conversion]
                vorlage.append("{" + str(len(args)) + conv + spec + "}")
                args.append(self.seg(v.value))
        if not text_da:
            return
        tmpl = "".join(vorlage)
        if TECHNISCH.search(tmpl):
            return
        if not kandidat(re.sub(r"\{\d+[^}]*\}", "", tmpl)) and not re.search(r"[A-Za-zÄÖÜäöüß]{3}", re.sub(r"\{\d+[^}]*\}", "", tmpl)):
            return
        a, b = self.pos(n)
        neu = "_t(" + repr(tmpl) + ").format(" + ", ".join("(" + x + ")" if "\n" in x else x for x in args) + ")"
        if "\n" in neu and "\n" not in self.q[a:b].decode("utf-8"):
            pass
        self.ersatz.append((a, b, neu))
        self.schluessel.add(tmpl)
        # innere Texte nicht noch einmal anfassen
        for x in ast.walk(n):
            if isinstance(x, (ast.Constant, ast.JoinedStr)) and x is not n:
                self.docs.add(id(x))


def bearbeite(datei: Path, schreiben: bool):
    roh = datei.read_bytes()
    bom = roh.startswith(b"\xef\xbb\xbf")
    q = roh[3:] if bom else roh
    zs = [0]
    for m in re.finditer(rb"\n", q):
        zs.append(m.end())
    baum = ast.parse(q.decode("utf-8"))
    s = Sammler(q, zs)
    s.docs = set()
    s.visit(baum)
    # Beim Visit werden Constants vor ihren Eltern-Markierungen besucht? -> zweiter Durchlauf mit Markierungen
    s2 = Sammler(q, zs)
    s2.docs = s.docs
    s2.visit(baum)
    ers = sorted(set(s2.ersatz), key=lambda x: x[0])
    # ueberlappende (verschachtelte) Ersetzungen entfernen: aeusserste behalten
    frei, ende = [], -1
    for a, b, t in ers:
        if a >= ende:
            frei.append((a, b, t))
            ende = b
    if schreiben and frei:
        out = bytearray(q)
        for a, b, t in reversed(frei):
            out[a:b] = t.encode("utf-8")
        text = out.decode("utf-8")
        kopf = "from .i18n import _t\n"
        if "from .i18n import _t" not in text:
            # nach dem Modul-Docstring und den __future__-Importen einfuegen
            t2 = ast.parse(text)
            letzte = 0
            for i, nd in enumerate(t2.body):
                if (i == 0 and isinstance(nd, ast.Expr) and isinstance(nd.value, ast.Constant)) or \
                        (isinstance(nd, ast.ImportFrom) and nd.module == "__future__"):
                    letzte = nd.end_lineno
                else:
                    break
            zeilen = text.splitlines(keepends=True)
            nl = "\r\n" if b"\r\n" in q else "\n"
            zeilen.insert(letzte, kopf.replace("\n", nl))
            text = "".join(zeilen)
        datei.write_bytes((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"))
    return len(frei), s2.schluessel, s2.uebersprungen


def main():
    modus = sys.argv[1] if len(sys.argv) > 1 else "zaehlen"
    alle, gesamt = set(), 0
    for f in sorted(QUELLE.glob("*.py")):
        if f.name in AUSNAHME:
            continue
        n, keys, skip = bearbeite(f, modus == "schreiben")
        gesamt += n
        alle |= keys
        print(f"{f.name:28} {n:5} Stellen", ("  uebersprungen: %s" % skip) if skip else "")
    print("Stellen", gesamt, "eindeutige Texte", len(alle))
    print("ACHTUNG angezeigt UND verglichen:", sorted(alle & VERGLEICH))
    if modus == "schluessel":
        pass
    (Path(__file__).parent / "schluessel.json").write_text(
        json.dumps(sorted(alle), ensure_ascii=False, indent=0), encoding="utf-8")


main()
