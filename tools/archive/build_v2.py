"""Assemble docs/paper_v2.tex à partir de docs/paper_outline.tex (énoncés et preuves repris tels quels) et du nouveau texte de liaison.
Usage : python tools/build_v2.py   (écrit docs/paper_v2.tex). Les blocs sont extraits par étiquette : blk('thm:sim')."""
import re, sys
B = chr(92); NL = chr(10)
OLD = open("docs/paper_outline.tex", encoding="utf-8").read()
ENVS = ("theorem", "proposition", "lemma", "corollary", "definition", "assumption", "procedure", "remark", "example", "figure", "table")


def blk(label, proof=True, comment=True, title=None):
    """Bloc complet contenant \\label{label} : environnement, preuve qui suit, et paragraphe de commentaire \\noindent qui suit."""
    k = OLD.index(B + "label{" + label + "}")
    best = None
    for e in ENVS:
        i = OLD.rfind(B + "begin{" + e + "}", 0, k)
        if i != -1 and (best is None or i > best[0]):
            best = (i, e)
    i, e = best
    j = OLD.index(B + "end{" + e + "}", k) + len(B + "end{" + e + "}")
    if e in ("figure", "table"):
        return OLD[i:j] + NL
    rest = OLD[j:j + 200]
    if proof and rest.lstrip().startswith(B + "begin{proof}"):
        j = OLD.index(B + "end{proof}", j) + len(B + "end{proof}")
    if comment:
        m = re.match(r"\s*" + re.escape(B) + r"noindent[^\n]*", OLD[j:])
        if m: j += m.end()
    t = OLD[i:j]
    if title is not None:
        t = re.sub(r"(" + re.escape(B) + r"begin\{" + e + r"\})\[[^\]\n]*(\[[^\]\n]*\][^\]\n]*)*\]", lambda mm: mm.group(1) + "[" + title + "]", t, count=1)
    return t + NL


def span(start, end):
    """Texte de l'ancien papier entre deux ancres (start inclus, end exclu)."""
    i = OLD.index(start); j = OLD.index(end, i)
    return OLD[i:j]


parts = []
add = parts.append
exec(open("tools/v2_sections.py", encoding="utf-8").read())

pre = OLD[:OLD.index(B + "begin{document}")]
pre = pre.replace(B + "title{Optimal Strategy in a Closed-Source Grand-Strategy Game" + B + B + " through a Calibrated White-Box Simulator}",
                  B + "title{Choosing a Strategy Through an Audited Simulator:" + B + B + " a Rank-Invariant Guarantee, with Application to a Closed-Source War Game}")
bib = OLD[OLD.index(B + "begin{thebibliography}"):OLD.index(B + "end{thebibliography}") + len(B + "end{thebibliography}")]
doc = pre + B + "begin{document}" + NL + NL.join(parts) + NL + NL + bib + NL + B + "end{document}" + NL

MAP = {"sec:loops":"sec:loop","sec:growth":"sec:fit","sec:align":"sec:transfer","sec:conv":"sec:loop","sec:stat":"sec:transfer","sec:blackbox":"sec:loop","sec:param":"sec:fit","sec:psiupdate":"sec:fit","sec:bilevel":"sec:loop","sec:funnel":"sec:search","sec:beam":"sec:search","sec:rtree":"sec:search","sec:choose":"sec:search","sec:exist":"app:zger","sec:obj":"app:zger","sec:valid":"app:zger","part:method":"sec:loop","part:status":"sec:experiments","part:param":"sec:fit","part:math":"sec:transfer","part:searchm":"sec:search","part:frame":"sec:setting","part:beyond":"sec:discussion"}
for a,b in MAP.items():
    doc = doc.replace("Part~"+B+"ref{"+a+"}", "Section~"+B+"ref{"+b+"}").replace("ref{"+a+"}", "ref{"+b+"}")

FIX = [("(Remark~"+B+"ref{rem:treeplace})", "(Section~"+B+"ref{sec:search})"),
       ("Remark~"+B+"ref{rem:convscope}(a)", "the remark following Theorem~"+B+"ref{thm:conv}"),
       ("Remark~"+B+"ref{rem:convscope}(b)", "the remark following Theorem~"+B+"ref{thm:conv}"),
       ("Remark~"+B+"ref{rem:convscope}", "the remark following Theorem~"+B+"ref{thm:conv}"),
       ("Remark~"+B+"ref{rem:myopia}", "Section~"+B+"ref{sec:search}"),
       ("Remark~"+B+"ref{rem:treeplace}", "Section~"+B+"ref{sec:search}")]
for a,b in FIX: doc = doc.replace(a,b)
open("docs/paper_v2.tex", "w", encoding="utf-8").write(doc)
print("paper_v2.tex", len(doc), "caractères")
