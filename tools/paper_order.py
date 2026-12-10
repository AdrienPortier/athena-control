r"""Audit d'ordre du papier : toute référence (\ref, \eqref) doit viser une étiquette définie plus haut dans le document."""
import re, sys
bs = chr(92)
import os
def _expand(path):
    txt = open(path, encoding="utf-8").read()
    base = os.path.dirname(path)
    def sub(m):
        q = os.path.join(base, m.group(1) + ("" if m.group(1).endswith(".tex") else ".tex"))
        return _expand(q) if os.path.exists(q) else m.group(0)
    return re.sub(re.escape(bs) + r"input\{([^}]+)\}", sub, txt)
src = _expand(sys.argv[1] if len(sys.argv) > 1 else "docs/paper_outline.tex")
body = src[:src.index(bs + "begin{thebibliography}")] if bs + "begin{thebibliography}" in src else src
lab = {m.group(1): m.start() for m in re.finditer(re.escape(bs) + r"label\{([^}]+)\}", body)}
lab.update({m.group(1): m.start() for m in re.finditer(re.escape(bs) + r"exper\{[^}]*\}\{([^}]+)\}", body)})
line = lambda pos: body.count("\n", 0, pos) + 1
fwd, undefined = [], []
for m in re.finditer(re.escape(bs) + r"(?:ref|eqref|autoref)\{([^}]+)\}", body):
    for key in m.group(1).split(","):
        if key not in lab: undefined.append((line(m.start()), key))
        elif lab[key] > m.start() and not key.startswith(("fig:", "tab:")): fwd.append((line(m.start()), key, line(lab[key]), body[max(0, m.start() - 60):m.start() + 40].replace(chr(10), " ")))
print("étiquettes:", len(lab), " références vers l'avant:", len(fwd), " non définies:", len(undefined))
for l, k, d, c in fwd: print(f"  l.{l} cite {k} défini l.{d} :: {c}")
for l, k in undefined: print(f"  l.{l} non défini {k}")
