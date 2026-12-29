import re, json
S = r'"(?:[^"\\]|\\.)*"'
pairs = json.load(open(r"D:\SimpleVNA\projekt-easy-VNA\eigene-daten\h4\paare.json", encoding="utf-8"))
pairs.update(json.load(open(r"D:\SimpleVNA\projekt-easy-VNA\eigene-daten\h4\neu.json", encoding="utf-8")))
W = r"E:\h4de\repo"
rx = re.compile(rf'TR\(\s*{S}\s*,\s*{S}\s*\)|{S}')
for rel in ("vna_modules\\dt_screens.c", "vna_modules\\dt_ui.c"):
    p = W + "\\" + rel
    t = open(p, encoding="utf-8", errors="replace", newline="").read()
    n = 0
    out = []
    for z in t.split("\n"):
        s = z.lstrip()
        if s.startswith("#include") or s.startswith("//") or s.startswith("*") or s.startswith("/*") or s.startswith("#define"):
            out.append(z); continue
        def f(m):
            global n
            g = m.group(0)
            if g.startswith("TR("): return g
            inner = g[1:-1]
            if inner in pairs and re.search(r"[A-Za-z]{2}", inner):
                n += 1
                return 'TR(%s, "%s")' % (g, pairs[inner])
            return g
        out.append(rx.sub(f, z))
    open(p, "w", encoding="utf-8", newline="").write("\n".join(out))
    print(rel, "neu ersetzt:", n)
