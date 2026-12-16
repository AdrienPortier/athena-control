"""Construit le poster (A0 paysage), puis publie les PDF à la racine.

    python tools/poster.py

La page est écrite en LaTeX, avec la police du papier. Chaque case donne un énoncé avec sa formule, puis une figure. Les
courbes sont redessinées ici, en grands caractères et avec un seul message chacune, à partir des mêmes résultats archivés
que celles du papier ; les deux schémas sont ceux du papier."""
import json
import os
import shutil
import subprocess
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
NAVY, GREEN, RED, GREY, ORANGE = "#16365c", "#1e8449", "#c0392b", "#8c969d", "#d98324"

plt.rcParams.update({"font.family": "serif", "font.serif": ["cmr10"], "mathtext.fontset": "cm", "font.size": 20,
                     "axes.formatter.use_mathtext": True, "axes.unicode_minus": False, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#777777", "pdf.fonttype": 42, "axes.linewidth": 1.2})


def result(name):
    return json.load(open(os.path.join(ROOT, "output", name), encoding="utf-8"))


def save(fig, out, name):
    fig.tight_layout(pad=0.4)
    fig.savefig(os.path.join(out, name + ".pdf"))
    plt.close(fig)


def ranking(out):
    x = np.linspace(0, 1, 300)
    game = 0.3 + 0.5 * np.exp(-((x - 0.62) / 0.17) ** 2)
    shifted = game + 0.17
    wrong = game + 0.5 * np.exp(-((x - 0.2) / 0.07) ** 2)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
    for ax, replica, title, colour, verdict in (
            (axes[0], shifted, "wrong values, right order", GREEN, "same choice: nothing lost"),
            (axes[1], wrong, "one invented peak", RED, "wrong choice: value lost")):
        ax.plot(x, game, color="#222222", lw=4)
        ax.plot(x, replica, color=NAVY, lw=4, ls=(0, (4, 2)))
        k = int(np.argmax(replica))
        ax.plot([x[k], x[k]], [0.2, replica[k]], color=colour, lw=2.5, ls=":")
        ax.plot(x[k], game[k], "o", color=colour, ms=17)
        ax.set_title(title, fontsize=21)
        ax.set_xlabel(verdict, color=colour, fontsize=23)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_ylim(0.2, 1.12)
    axes[0].set_ylabel(r"value $J(\theta)$")
    axes[0].text(0.02, 0.33, r"$J_{\mathrm{H}}$ game", color="#222222")
    axes[0].text(0.02, 0.57, r"$J_{\mathrm{A}}$ replica", color=NAVY)
    save(fig, out, "ranking")


def calibration(out):
    runs = result(os.path.join("control", "loop.json"))["runs"]
    fig, ax = plt.subplots(figsize=(11, 5.6))
    games = None
    for variant, colour, label in (("none", GREY, "constants fitted, rule still missing"),
                                   ("auto", RED, "the loop may add the rule"),
                                   ("seven", GREEN, "rule written from the start")):
        chosen = [r for r in runs if r["variant"] == variant]
        games = [h["games"] for h in chosen[0]["hist"]]
        gap = np.median([[h["gap"] for h in r["hist"]] for r in chosen], axis=0)
        ax.plot(games, gap, color=colour, lw=5, marker="o", ms=9, label=label)
    ax.set_xscale("log")
    ax.set_xticks([300, 1000, 2500], ["300", "1000", "2500"])
    ax.minorticks_off()
    ax.set_xlabel("games played in the real game $B$")
    ax.set_ylabel(r"gap to the optimum $G^\star$")
    ax.set_ylim(0, 0.56)
    ax.legend(frameon=False, loc="upper right", fontsize=18)
    save(fig, out, "calibration")


def discovery(out):
    runs = [r for r in result(os.path.join("control", "discover.json"))["runs"] if r["variant"] == "discover"]
    count = {}
    for r in runs:
        for h in r["hist"]:
            for e in h["event"] or []:
                if "accepted" in e:
                    count[e["accepted"]] = count.get(e["accepted"], 0) + 1
    names = (("eff:bal", "mixing units pays"), ("delay2", "building takes time"), ("adapt", "the enemy adapts"),
             ("capital:opp", "the enemy raids"))
    false = sorted((v for k, v in count.items() if k not in ("eff:bal", "delay1", "delay2", "adapt", "capital:opp")),
                   reverse=True)
    values = [count.get("eff:bal", 0), sum(any(e.get("accepted") in ("delay1", "delay2") for h in r["hist"] for e in h["event"] or []) for r in runs), count.get("adapt", 0),
              count.get("capital:opp", 0), false[0]]
    labels = [n for _, n in names] + ["best false rule"]
    fig, ax = plt.subplots(figsize=(11, 5.2))
    y = np.arange(len(values))[::-1]
    ax.barh(y, values, color=[GREEN] * 4 + [GREY], height=0.66)
    for yy, v in zip(y, values):
        ax.text(v + 0.25, yy, "%d" % v, va="center", fontsize=21)
    ax.set_yticks(y, labels, fontsize=21)
    ax.set_xlim(0, 20)
    ax.set_xticks([0, 5, 10, 15, 20])
    ax.set_xlabel("runs out of 20 in which the rule is added")
    ax.tick_params(axis="y", length=0)
    save(fig, out, "discovery")


def explorers(out):
    d = result("exp_hidden_exploit.json")
    k = np.arange(1, d["iters"] + 1)
    fig, ax = plt.subplots(figsize=(11, 5.6))
    for key, colour, label in (("explorers", GREEN, "half of the games try random strategies"),
                               ("greedy", RED, "only the replica's favourites are tried")):
        rate = 100 * np.array(d[key]["cum_found_rate"])
        ax.plot(k, rate, color=colour, lw=5, label=label)
        ax.text(k[-1] + 0.4, rate[-1], "%.0f%%" % rate[-1], color=colour, va="center", fontsize=24)
    ax.set_xlim(1, d["iters"] + 3.5)
    ax.set_ylim(-4, 110)
    ax.set_xlabel("iteration $k$")
    ax.set_ylabel("runs that found the trick (%)")
    ax.legend(frameon=False, loc="upper left", fontsize=18)
    save(fig, out, "explorers")


def distance(out):
    # mêmes mesures que tools/calibration_progress_figure.py (pays joué)
    fig, ax = plt.subplots(figsize=(11, 5.2))
    values, floor = [0.436, 0.3051, 0.730], [0.258, 0.258, 0.421]
    x = np.array([0, 1, 2.4])
    ax.bar(x, values, width=0.72, color=[GREY, GREEN, RED])
    for xx, v, f in zip(x, values, floor):
        ax.text(xx, v + 0.02, "%.2f" % v, ha="center", fontsize=23)
        ax.plot([xx - 0.45, xx + 0.45], [f, f], color="#111111", lw=4, ls=(0, (3, 2)))
    ax.set_xticks(x, ["peace,\nfirst version", "peace,\nrules repaired", "war,\nrules repaired"])
    ax.set_ylabel("error $e$")
    ax.set_ylim(0, 0.95)
    ax.text(-0.45, 0.88, "dashed: difference between two runs of the game itself", fontsize=18)
    save(fig, out, "distance")


def enlarge(source):
    """La vue d'ensemble des méthodes, lisible à deux mètres : titres et verdicts seulement, en plus grand."""
    lines = [l for l in source.split("\n") if not l.startswith("\\node[how]")]
    source = "\n".join(lines).replace("ttl/.style={font=\\footnotesize\\bfseries", "ttl/.style={font=\\Large\\bfseries")
    source = source.replace("res/.style={font=\\scriptsize", "res/.style={font=\\normalsize")
    return source.replace("\\node[ttl] at (0,3.55)", "\\node[ttl] at (0,3.3)")


def scheme(name):
    source = open(os.path.join(DOCS, "figures", "schemes", name + ".tex"), encoding="utf-8").read()
    return enlarge(source) if name == "search_methods" else source


# (question, énoncé, formule, figure, remarque)
CARDS = (
    ("Must the replica be exact?",
     r"Only its \emph{ranking} matters. For $\hat\theta\in\arg\max_{\mathcal C}J_{\mathrm A}$,",
     r"\[J_{\mathrm H}(\hat\theta)\ge\max_{\mathcal C}J_{\mathrm H}-2\,\delta_{\mathrm{rank}},\quad"
     r"\delta_{\mathrm{rank}}=\tfrac12\max_{J_{\mathrm A}(a)\le J_{\mathrm A}(b)}\{J_{\mathrm H}(a)-J_{\mathrm H}(b)\}^{+}\]",
     "ranking", r"A shift or an increasing distortion of $J_{\mathrm A}$ costs nothing."),
    ("How is a good strategy found?",
     r"Search in the replica, then replay the finalists on fresh seeds. With $K$ finalists,",
     r"\[n\ge\frac{\ln(2K/\gamma)}{2t^2}\ \Longrightarrow\ \text{the best of them is found within }2t\quad(\text{prob.}\ge1-\gamma)\]",
     "search_methods", r"Ranking measured on \Forge. The guarantee does not depend on it."),
    ("Can a few real games correct it?",
     r"The constants $\psi$ are fitted to the audits. With $\delta_k=\nu+2t_k+(L_{\mathrm H}+L_{\mathrm A})h_k$,",
     r"\[G^\star(\hat\theta_k)\le 2\,\delta_k\ \xrightarrow[t_k,\,h_k\to0]{}\ 2\nu,\qquad"
     r"\nu=\inf_\psi\sup_\theta|J_{\mathrm H}-J_{\mathrm A}(\cdot;\psi)|\]",
     "calibration", r"On \Forge. A missing rule keeps $\nu$ large, whatever the number of games."),
    ("Can it find a missing rule?",
     r"A candidate rule $g$ is scored on the residuals $r_a$, then tested on new games.",
     r"\[T_g=\frac{\bigl(\sum_a r_a\,s_g^{\perp}(a)\bigr)^2}{\sigma^2\sum_a s_g^{\perp}(a)^2}"
     r"\ \sim\ \chi^2_1\ \text{if }g\text{ explains nothing}\]",
     "discovery", r"On \Forge: four of its rules were hidden from its replica."),
    ("What if the game has a trick?",
     r"If each iteration draws a random strategy, with density at least $\varepsilon$, a region $E$ is reached:",
     r"\[\mathbb P\bigl(\text{an audit in }E\text{ by iteration }k\bigr)\ge1-\bigl(1-\varepsilon\,\mu(E)\bigr)^{k}\]",
     "explorers", r"On \Forge. The replica cannot suggest a trick that it does not know."),
    ("Does it work on Hearts of Iron IV?",
     r"Not yet. Over $m$ indicators $x_i$ of the game and of the replica,",
     r"\[e=\frac1m\sum_{i=1}^{m}\min\Bigl(1,\frac{|x_i^{\mathrm A}-x_i^{\mathrm H}|}{|x_i^{\mathrm H}|}\Bigr)\]",
     "distance", r"One game rule, how lines share a shortage, fits \numShortChains{} random lines."),
)

PAGE = r"""\documentclass{article}
\usepackage[paperwidth=1189mm,paperheight=841mm,margin=0mm]{geometry}
\usepackage[T1]{fontenc}\usepackage{lmodern}
\usepackage{exscale,amsmath,amssymb,graphicx,xcolor}
\newcommand{\Forge}{\textsc{Forge}}
STYLES
\definecolor{navy}{HTML}{16365C}\definecolor{paper}{HTML}{EEF2F7}
\pagestyle{empty}\setlength{\parindent}{0pt}\setlength{\fboxsep}{0pt}
\newcommand{\sz}[1]{\fontsize{#1mm}{\dimexpr#1mm*13/10\relax}\selectfont}
\newcommand{\card}[6]{\begin{minipage}[t][288mm][t]{366mm}
{\color{navy}\rule{366mm}{1.6mm}}\par\vspace{5mm}
{\color{navy}\sz{17}\textbf{#1.\quad #2}\par}\vspace{3mm}
\colorbox{paper}{\begin{minipage}[t][70mm][t]{366mm}\vspace{4mm}\leftskip6mm\rightskip6mm
\sz{11}#3\par\abovedisplayskip=3mm\belowdisplayskip=0mm\abovedisplayshortskip=3mm\belowdisplayshortskip=0mm #4\end{minipage}}\par\vspace{4mm}
\begin{minipage}[c][161mm][c]{366mm}\centering #5\end{minipage}\par\vspace{2mm}
{\sz{10.5}\itshape\color{black!70}#6\par}
\end{minipage}}
\begin{document}
\input{sections/numbers}%
\colorbox{navy}{\begin{minipage}[c][88mm][c]{1189mm}\color{white}\leftskip26mm
{\sz{31}Finding a good strategy in a game whose engine is closed\par}\vspace{5mm}
{\sz{13}Adrien Portier\quad$\cdot$\quad Optimal Strategy in a Closed Game through an Audited White-Box Replica\quad$\cdot$\quad
\texttt{github.com/AdrienPortier/athena-control}\par}
\end{minipage}}\par\nointerlineskip
\vspace{9mm}
\hspace*{26mm}\begin{minipage}[c][128mm][c]{560mm}
\sz{13.5}The game gives a value $J_{\mathrm H}(\theta)=\mathbb E[Z]\in[0,1]$ to a strategy $\theta\in\Pi$, and one play takes more
than an hour. We seek a small \emph{gap to the optimum}
\[G^\star(\hat\theta)=\sup_{\theta\in\Pi}J_{\mathrm H}(\theta)-J_{\mathrm H}(\hat\theta).\]
We rewrite the readable rules as a fast replica, \textbf{Athena}, with value $J_{\mathrm A}(\theta;\psi)$ and unknown
constants $\psi$. We search in Athena and play only a few strategies in the game, to correct $\psi$. Panels 2 to 5 are measured on \Forge, a separate toy game that plays both parts and shares nothing with Athena; panel 6 is about \emph{Hearts of Iron IV}.
\end{minipage}\hspace{27mm}\begin{minipage}[c][128mm][c]{550mm}\centering
\resizebox{540mm}{!}{HERO}
\end{minipage}\par
\vspace{8mm}
CARDS
\end{document}
"""


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as out:
        for draw in (ranking, calibration, discovery, explorers, distance):
            draw(out)
        paper = open(os.path.join(DOCS, "paper_outline.tex"), encoding="utf-8").read()
        styles = paper[paper.index("\\usepackage{tikz}"):paper.index("\\usepackage[colorlinks")]
        cards = []
        for number, (question, statement, formula, figure, note) in enumerate(CARDS, 1):
            if figure == "search_methods":
                drawing = "\\resizebox{!}{158mm}{%s}" % scheme(figure)
            else:
                drawing = "\\includegraphics[width=362mm,height=160mm,keepaspectratio]{%s}" % (
                    os.path.join(out, figure + ".pdf").replace("\\", "/"))
            cards.append("\\card{%d}{%s}{%s}{%s}{%s}{%s}" % (number, question, statement, formula, drawing, note))
        rows = ["\\hspace*{26mm}" + "\\hspace{19.5mm}".join(cards[i:i + 3]) + "\\par" for i in (0, 3)]
        page = (PAGE.replace("STYLES", styles).replace("HERO", scheme("hero_overview"))
                .replace("CARDS", "\n\\vspace{7mm}\n".join(rows)))
        tex = os.path.join(out, "poster.tex")
        with open(tex, "w", encoding="utf-8") as f:
            f.write(page)
        run = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-output-directory", out, tex],
                             cwd=DOCS, capture_output=True, text=True, errors="replace")
        if run.returncode:
            raise RuntimeError(run.stdout[-3000:])
        shutil.copyfile(os.path.join(out, "poster.pdf"), os.path.join(DOCS, "poster.pdf"))
    subprocess.run(["python", os.path.join(ROOT, "tools", "publier.py")], check=True)


if __name__ == "__main__":
    main()
