import re, json, shutil, sys
S = r'"(?:[^"\\]|\\.)*"'
W = r"E:\h4de\repo"
SRC = r"D:\SimpleVNA\projekt-easy-VNA\firmware\vna_modules"
pairs = json.load(open(r"D:\SimpleVNA\projekt-easy-VNA\eigene-daten\h4\paare.json", encoding="utf-8"))
extra = {}
try:
    extra = json.load(open(r"D:\SimpleVNA\projekt-easy-VNA\eigene-daten\h4\neu.json", encoding="utf-8"))
except Exception:
    pass
pairs.update(extra)

def uebertrage(rel, ausgabe_unmatched):
    pfad = W + "\\" + rel
    t = open(pfad, encoding="utf-8", errors="replace", newline="").read()
    if "TR(" in t and "dt_lang.h" in t:
        print(rel, "schon bearbeitet"); return
    anz = 0
    unmatched = []
    out = []
    pos = 0
    # Zeilenweise, damit #include und Kommentare nicht angefasst werden
    zeilen = t.split("\n")
    neu = []
    for z in zeilen:
        s = z.lstrip()
        if s.startswith("#include") or s.startswith("//") or s.startswith("*") or s.startswith("/*"):
            neu.append(z); continue
        def ersetze(m):
            nonlocal anz
            lit = m.group(0)
            inner = lit[1:-1]
            if inner in pairs and re.search(r"[A-Za-z]{2}", inner):
                anz += 1
                de = pairs[inner]
                return 'TR(%s, "%s")' % (lit, de)
            if re.search(r"[A-Za-z]{3}", inner):
                unmatched.append(inner)
            return lit
        # Literale nicht anfassen, wenn schon in TR(
        if "TR(" in z:
            neu.append(z); continue
        neu.append(re.sub(S, ersetze, z))
    t2 = "\n".join(neu)
    # dt_lang.h einbinden
    m = re.search(r'#include[^\n]*\n(?!#include)', t2)
    idx = [x.end() for x in re.finditer(r'#include[^\n]*\n', t2)]
    ins = idx[-1] if idx else 0
    t2 = t2[:ins] + '#include "dt_lang.h"\n' + t2[ins:]
    open(pfad, "w", encoding="utf-8", newline="").write(t2)
    print(rel, "ersetzt:", anz, "offen:", len(unmatched))
    open(ausgabe_unmatched, "w", encoding="utf-8").write("\n".join(dict.fromkeys(unmatched)))

if __name__ == "__main__":
    # Grunddateien
    for f in ("dt_lang.h", "dt_fonts_de.c", "dt_fonts.c"):
        shutil.copyfile(SRC + "\\" + f, W + "\\vna_modules\\" + f)
    mk = open(W + "\\Makefile", encoding="utf-8", newline="").read()
    if "dt_fonts_de.c" not in mk:
        mk = mk.replace("vna_modules/dt_fonts.c", "vna_modules/dt_fonts.c vna_modules/dt_fonts_de.c", 1)
        mk = mk.replace("UDEFS = -DARM_MATH_CM4 -DVERSION=", "UDEFS = -DDT_LANG_DE -DARM_MATH_CM4 -DVERSION=", 1)
        open(W + "\\Makefile", "w", encoding="utf-8", newline="").write(mk)
    for rel, name in (("vna_modules\\dt_screens.c", "offen_screens.txt"), ("ui.c", "offen_ui.txt")):
        uebertrage(rel, r"D:\SimpleVNA\projekt-easy-VNA\eigene-daten\h4\\" + name)
