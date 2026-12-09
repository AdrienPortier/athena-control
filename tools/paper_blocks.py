"""Blocs (sections et sous-sections) du papier et dépendances entre blocs, pour réorganiser dans un ordre cohérent."""
import re, sys
bs = chr(92)
E = re.escape(bs)
src = open("docs/paper_outline.tex", encoding="utf-8").read()
body = src[:src.index(bs + "begin{thebibliography}")]
L = body.split("\n")
cut = [i for i, l in enumerate(L) if re.match(E + r"(section|subsection|part)\*?\{", l)] + [len(L)]
blocks = []
for a, b in zip(cut, cut[1:]):
    blocks.append((a + 1, b, re.sub(E + "label.*", "", L[a])[:62], "\n".join(L[a:b])))
lab = {}
for n, (a, b, name, txt) in enumerate(blocks):
    for m in re.finditer(E + r"label\{([^}]+)\}", txt):
        lab[m.group(1)] = n
for n, (a, b, name, txt) in enumerate(blocks):
    deps = {}
    for m in re.finditer(E + r"(?:ref|eqref)\{([^}]+)\}", txt):
        k = m.group(1)
        if k in lab and lab[k] != n:
            deps.setdefault(lab[k], set()).add(k)
    print(f"[{n}] l.{a}-{b} {name}")
    for d, ks in sorted(deps.items()):
        mark = "FWD" if d > n else "ok "
        print(f"     {mark} [{d}] {blocks[d][2][:34]} : {','.join(sorted(ks))}")
