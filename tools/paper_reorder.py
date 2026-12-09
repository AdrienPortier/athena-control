"""Réordonne les blocs du papier pour que toute référence vise un élément défini plus haut (une seule fois, étape sauvegardée avant)."""
import re
bs = chr(92)
E = re.escape(bs)
path = "docs/paper_outline.tex"
src = open(path, encoding="utf-8").read()
cut_end = src.index(bs + "begin{thebibliography}")
body, tail = src[:cut_end], src[cut_end:]
L = body.split("\n")
cut = [i for i, l in enumerate(L) if re.match(E + r"(section|subsection|part)\*?\{", l)] + [len(L)]
blocks = ["\n".join(L[a:b]) for a, b in zip(cut, cut[1:])]
head = "\n".join(L[:cut[0]])
def part(title, label):
    return bs + "part{" + title + "}" + bs + "label{" + label + "}\n\n"
NEW = [
    (part("Framework", "part:frame"), [2, 3]),
    (part("Mathematical tools", "part:math"), [13, 14, 11, 16]),
    (part("Parameter spaces and search methods", "part:search"), [4, 5, 7, 8, 18]),
    (part("The two-loop method and its guarantees", "part:method"), [10, 6, 9, 15]),
    (part("Evidence: earlier experiments, checks and the planted game", "part:status"), [20, 21, 22]),
]
used = sorted(i for _, ids in NEW for i in ids)
assert used == [i for i in range(1, len(blocks)) if i not in (1, 12, 17, 19)], used
out = [head, blocks[0]]
for ptxt, ids in NEW:
    out.append(ptxt + "\n".join(blocks[i].rstrip("\n") + "\n" for i in ids))
open(path, "w", encoding="utf-8").write("\n".join(out) + "\n" + tail)
print("réordonné:", [i for _, ids in NEW for i in ids])
