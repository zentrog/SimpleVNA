import re, json, sys, io
S = r'"(?:[^"\\]|\\.)*"'
LIT = rf'(?:{S}(?:\s*{S})*)'
pat = re.compile(rf'TR\(\s*({LIT})\s*,\s*({LIT})\s*\)', re.S)
def join(l):
    return "".join(re.findall(S, l))  # keep escapes, drop quotes joins -> '"a""b"' pieces
def norm(l):
    parts = re.findall(S, l)
    return "".join(p[1:-1] for p in parts)
pairs = {}
base = r"D:\SimpleVNA\projekt-easy-VNA\firmware"
import glob
files = glob.glob(base + r"\vna_modules\*.c") + glob.glob(base + r"\LITEVNA64\*.c")
n = 0
for f in files:
    t = open(f, encoding="utf-8", errors="replace").read()
    for m in pat.finditer(t):
        en, de = norm(m.group(1)), norm(m.group(2))
        n += 1
        pairs.setdefault(en, de)
print("TR gefunden:", n, "einzigartig:", len(pairs))
json.dump(pairs, open(r"D:\SimpleVNA\projekt-easy-VNA\eigene-daten\h4\paare.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
# Abdeckung im Upstream
up = r"D:\SimpleVNA\quellen-extern\dipstick-upstream\repo"
for rel in ["vna_modules/dt_screens.c", "vna_modules/dt_ui.c", "ui.c", "vna_modules/dt_plot.c", "vna_modules/dt_starter.c", "vna_modules/dt_analyzer.c"]:
    try:
        t = open(up + "\\" + rel.replace("/", "\\"), encoding="utf-8", errors="replace").read()
    except Exception as e:
        print(rel, "fehlt"); continue
    lits = [norm(x) for x in re.findall(S, t)]
    lits = [x for x in lits if re.search(r"[A-Za-z]{3}", x)]
    hit = [x for x in lits if x in pairs]
    print(rel, "Literale:", len(lits), "mit deutscher Entsprechung:", len(hit))
