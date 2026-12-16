"""Compile le poster (docs/poster.tex), puis publie les PDF à la racine.

    python tools/poster.py

Les schémas TikZ du papier sont d'abord compilés seuls : tikzposter ne les accepte pas en l'état."""
import os
import subprocess

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
SCHEMES = ("hero_overview", "growth_clean", "rtree")


def latex(name, source):
    subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-jobname=" + name, source],
                   cwd=DOCS, check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main = open(os.path.join(DOCS, "paper_outline.tex"), encoding="utf-8").read()
    styles = main[main.index("\\usepackage{tikz}"):main.index("\\usepackage[colorlinks")]
    for scheme in SCHEMES:
        wrapper = os.path.join(DOCS, "poster_wrapper.tex")
        with open(wrapper, "w", encoding="utf-8") as f:
            f.write("\\documentclass[border=2pt,varwidth=30cm]{standalone}\n\\usepackage[T1]{fontenc}\\usepackage{lmodern}\n"
                    "\\usepackage{amsmath,amssymb}\n\\newcommand{\\Forge}{\\textsc{Forge}}\n"
                    "\\newcommand{\\JH}{J_{\\mathrm H}}\\newcommand{\\JA}{J_{\\mathrm A}}\n" + styles
                    + "\\begin{document}\n\\input{sections/numbers}\\input{figures/schemes/" + scheme + "}\n\\end{document}\n")
        latex("poster_" + scheme, "poster_wrapper.tex")
        os.replace(os.path.join(DOCS, f"poster_{scheme}.pdf"), os.path.join(DOCS, "figures", f"poster_{scheme}.pdf"))
    latex("poster", "poster.tex")
    for f in os.listdir(DOCS):
        if f.startswith("poster_") or f in ("poster.aux", "poster.log", "poster.out"):
            os.remove(os.path.join(DOCS, f))
    subprocess.run(["python", os.path.join(os.path.dirname(os.path.abspath(__file__)), "publier.py")], check=True)
