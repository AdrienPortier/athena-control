"""Build the A0 landscape poster and publish Poster.pdf + docs/figures/poster.png.

    python tools/poster.py

Every plotted value comes from tracked files in output/, verified paper tables
(docs/sections/numbers.tex), or tracked figures in docs/figures/, so the poster
rebuilds cleanly from a fresh clone.
"""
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
NAVY, GREEN, RED, GREY = "#16365c", "#1e8449", "#c0392b", "#7f8c8d"
BLUE, ORANGE, PURPLE, SKY, DARK = "#2471a3", "#d98324", "#7d3c98", "#5dade2", "#2c3e50"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["cmr10"],
    "mathtext.fontset": "cm",
    "font.size": 17,
    "axes.formatter.use_mathtext": True,
    "axes.unicode_minus": False,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#666666",
    "axes.linewidth": 1.1,
    "pdf.fonttype": 42,
})


def result(name):
    with open(os.path.join(ROOT, "output", name), encoding="utf-8") as f:
        return json.load(f)


def save(fig, out, name, rect=None, pad=0.4):
    if rect is not None:
        fig.tight_layout(rect=rect, pad=pad)
    else:
        fig.tight_layout(pad=pad)
    fig.savefig(os.path.join(out, name + ".pdf"))
    plt.close(fig)


def search_compare(out):
    """Redraw the paper's equal-budget search comparison from tracked search_summary.json."""
    data = result(os.path.join("control", "search_summary.json"))
    budgets = [3000, 10000, 30000, 100000, 300000, 1000000, 3000000]
    bticks = ["3k", "10k", "30k", "100k", "300k", "1M", "3M"]
    series = [
        ("tree", "Rollout tree (paper)", GREEN, "s", "-", 3.8, 8.5),
        ("funnel", "Funnel (paper)", BLUE, "o", "-", 3.2, 7.5),
        ("bo", "Bayesian opt.", ORANGE, "D", "--", 3.4, 7.5),
        ("cmaes", "CMA-ES", PURPLE, "^", "--", 3.2, 8.0),
        ("vtree", "Tree + learned value", RED, "P", "--", 3.0, 8.0),
        ("flat", "Flat search", "#95a5a6", ".", ":", 2.4, 7.0),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(17.6, 5.75), sharex=True, sharey=True)
    for ax, metric, title in (
        (axes[0], "gapA", "(a) Gap inside calibrated replica (lower is better)"),
        (axes[1], "gstar", r"(b) True gap $G^\star$ in the game (calibrated vs. uncalibrated)"),
    ):
        ax.axvspan(2400, 4100, color="#dde3ea", alpha=0.85, zorder=0,
                   label="HOI4 realistic budget (1 day)")
        for key, label, color, marker, ls, lw, ms in series:
            ys = [data["calibrated"][f"{key}_{b}"][metric] for b in budgets]
            ax.plot(budgets, ys, color=color, marker=marker, ls=ls, lw=lw, ms=ms,
                    label=label if ax is axes[0] else None, zorder=3)
        oracle = data["calibrated"]["oracle_0"][metric]
        ax.axhline(oracle, color="#111111", ls="-.", lw=2.0, zorder=2,
                   label="Yardstick (known formula)" if ax is axes[0] else None)
        ax.text(3.1e6, oracle * 0.86, f"yardstick {oracle:.3f}", ha="right", va="top",
                fontsize=14, color="#222222")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(2100, 3.6e6)
        ax.set_ylim(0.005, 0.56)
        ax.set_xticks(budgets, bticks, fontsize=15)
        ax.set_yticks([0.01, 0.02, 0.05, 0.1, 0.2, 0.4],
                      ["0.01", "0.02", "0.05", "0.1", "0.2", "0.4"], fontsize=15)
        ax.minorticks_off()
        ax.grid(True, which="major", color="#e0e4e8", lw=0.8, zorder=0)
        ax.set_xlabel("budget (simulated periods of the replica)", fontsize=16)
        ax.set_title(title, fontsize=17.5, fontweight="bold", color=NAVY, pad=12)

    # Highlight uncalibrated rollout tree worsening as budget grows
    uncal = [data["default"][f"tree_{b}"]["gstar"] for b in budgets]
    axes[1].plot(budgets, uncal, color="#333333", ls=":", lw=3.2, marker="s",
                 mfc="white", mew=2.0, ms=8.0, zorder=4,
                 label="Tree on uncalibrated replica")
    axes[1].annotate(
        "uncalibrated replica:\nmore search worsens $G^\\star$",
        xy=(300000, uncal[4]), xytext=(7500, 0.365),
        arrowprops=dict(arrowstyle="->", color="#333333", lw=1.8),
        fontsize=14.0, fontweight="bold", color="#222222",
        bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.88),
    )
    axes[0].annotate(
        "HOI4 budget:\ntree wins (0.14)",
        xy=(3000, data["calibrated"]["tree_3000"]["gapA"]), xytext=(12000, 0.028),
        arrowprops=dict(arrowstyle="->", color=GREEN, lw=1.8),
        fontsize=14.0, fontweight="bold", color=GREEN,
    )
    axes[0].annotate(
        "100x budget:\nBO wins (0.068)",
        xy=(300000, data["calibrated"]["bo_300000"]["gapA"]), xytext=(110000, 0.017),
        arrowprops=dict(arrowstyle="->", color=ORANGE, lw=1.8),
        fontsize=14.0, fontweight="bold", color="#b96d12",
    )
    axes[0].annotate(
        "learned value\nhurts",
        xy=(300000, data["calibrated"]["vtree_300000"]["gapA"]), xytext=(42000, 0.295),
        arrowprops=dict(arrowstyle="->", color=RED, lw=1.8),
        fontsize=14.0, fontweight="bold", color=RED,
    )
    axes[0].set_ylabel("gap (lower is better)", fontsize=16)

    handles, labels = [], []
    for ax in axes:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in labels:
                handles.append(h)
                labels.append(l)
    fig.legend(handles, labels, loc="lower center", ncol=5, frameon=False,
               fontsize=13.8, columnspacing=1.2, handlelength=2.2,
               bbox_to_anchor=(0.5, 0.005))
    save(fig, out, "search_compare", rect=(0, 0.125, 1, 1), pad=0.45)


def exploits(out):
    """Exploit discovery rates from Papier.pdf Table tab:exploit (docs/sections/numbers.tex)."""
    methods = [
        "Rollout tree",
        "CMA-ES",
        "Random search",
        "Bayesian opt.",
        "Archive only",
        "Archive + Qwen-7B",
        "Archive + Qwen-7B\n(+ reports)",
    ]
    case_a = [0, 10, 35, 35, 30, 25, 20]   # rare choice + threshold
    case_b = [0, 10, 10, 35, 40, 25, 25]   # early loss + late switch

    fig, ax = plt.subplots(figsize=(8.6, 5.7))
    y = np.arange(len(methods))[::-1]
    h = 0.36
    b1 = ax.barh(y + h / 2, case_a, height=h, color=BLUE, label="Case A: rare choice + threshold")
    b2 = ax.barh(y - h / 2, case_b, height=h, color=ORANGE, label="Case B: early loss + late switch")
    for bars in (b1, b2):
        for bar in bars:
            v = bar.get_width()
            ax.text(v + 1.0, bar.get_y() + bar.get_height() / 2, f"{v:.0f}%",
                    va="center", ha="left", fontsize=13.5, color="#222222")
    ax.set_yticks(y, methods, fontsize=14.2)
    ax.set_xlim(0, 52)
    ax.set_xticks([0, 10, 20, 30, 40, 50], ["0%", "10%", "20%", "30%", "40%", "50%"], fontsize=14)
    ax.set_xlabel("runs finding the exploit in 128 evaluations", fontsize=14.5)
    ax.grid(axis="x", color="#e0e4e8", lw=0.8, zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.45, 1.15),
              ncol=1, fontsize=13.5)
    save(fig, out, "exploits", rect=(0, 0, 1, 0.96), pad=0.35)


def discovery(out):
    """Rule discovery counts from tracked output/control/discover.json."""
    runs = [r for r in result(os.path.join("control", "discover.json"))["runs"]
            if r["variant"] == "discover"]
    count = {}
    for r in runs:
        for h in r["hist"]:
            for e in (h["event"] or []):
                if "accepted" in e:
                    count[e["accepted"]] = count.get(e["accepted"], 0) + 1
    any_delay = sum(
        any(e.get("accepted") in ("delay1", "delay2") for h in r["hist"] for e in (h["event"] or []))
        for r in runs
    )
    false_top = sorted(
        (v for k, v in count.items() if k not in ("eff:bal", "delay1", "delay2", "adapt", "capital:opp")),
        reverse=True,
    )[0]
    labels = [
        "mixing units pays\n(true rule)",
        "build delay 1 or 2\n(true rule)",
        "opponent adapts\n(true rule)",
        "enemy raids\n(true rule)",
        "best proxy rule\n(false positive)",
    ]
    values = [count.get("eff:bal", 0), any_delay, count.get("adapt", 0),
              count.get("capital:opp", 0), false_top]
    colors = [GREEN] * 4 + [GREY]
    fig, ax = plt.subplots(figsize=(8.6, 5.4))
    y = np.arange(len(values))[::-1]
    ax.barh(y, values, color=colors, height=0.62, zorder=3)
    for yy, v in zip(y, values):
        ax.text(v + 0.35, yy, f"{v}/20", va="center", fontsize=14.5, fontweight="bold",
                color="#222222")
    ax.set_yticks(y, labels, fontsize=13.8)
    ax.set_xlim(0, 21.5)
    ax.set_xticks([0, 5, 10, 15, 20], ["0", "5", "10", "15", "20"], fontsize=14)
    ax.set_xlabel("runs out of 20 where rule is added", fontsize=14.5)
    ax.grid(axis="x", color="#e0e4e8", lw=0.8, zorder=0)
    ax.tick_params(axis="y", length=0)
    save(fig, out, "discovery", pad=0.35)


def distance(out):
    """Exact values from tools/calibration_progress_figure.py (played country)."""
    labels = ["peace Q1 '36\nfirst version", "peace Q1 '36\nrules fixed",
              "war '36-'42\nbefore fixes", "war '36-'42\nrules fixed"]
    values = [0.436, 0.305, 0.744, 0.701]
    floors = [0.258, 0.258, 0.421, 0.421]
    colors = [GREY, GREEN, "#d98880", RED]
    x = np.array([0, 1.0, 2.25, 3.25])
    fig, ax = plt.subplots(figsize=(8.6, 4.15))
    ax.bar(x, values, width=0.72, color=colors, zorder=3)
    for xx, v, fl in zip(x, values, floors):
        ax.text(xx, v + 0.025, f"{v + 1e-9:.2f}", ha="center", fontsize=14.5, fontweight="bold")
        ax.plot([xx - 0.44, xx + 0.44], [fl, fl], color="#111111", lw=3.0, ls=(0, (3, 2)), zorder=4)
    ax.set_xticks(x, labels, fontsize=12.6)
    ax.set_ylabel("mean relative error $e$", fontsize=14.5)
    ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0], ["0.0", "0.2", "0.4", "0.6", "0.8", "1.0"], fontsize=13.5)
    ax.set_ylim(0, 0.98)
    ax.grid(axis="y", color="#e0e4e8", lw=0.8, zorder=0)
    ax.plot([], [], color="#111111", lw=2.8, ls=(0, (3, 2)),
            label="game-to-game noise floor (same seeds diff.)")
    ax.legend(frameon=False, loc="upper left", fontsize=12.6)
    save(fig, out, "distance", pad=0.3)


def scheme(name):
    with open(os.path.join(DOCS, "figures", "schemes", name + ".tex"), encoding="utf-8") as f:
        return f.read()


def fig_path(path):
    return path.replace("\\", "/")


PAGE = r"""\documentclass{article}
\usepackage[paperwidth=1189mm,paperheight=841mm,margin=0mm]{geometry}
\usepackage[T1]{fontenc}\usepackage{lmodern}
\usepackage{exscale,amsmath,amssymb,graphicx,xcolor}
\newcommand{\Forge}{\textsc{Forge}}
STYLES
\definecolor{navy}{HTML}{16365C}
\definecolor{paper}{HTML}{EEF2F7}
\definecolor{warn}{HTML}{8E2A23}
\definecolor{warnbg}{HTML}{F9ECEA}
\pagestyle{empty}\setlength{\parindent}{0pt}\setlength{\fboxsep}{0pt}
\newcommand{\sz}[1]{\fontsize{#1mm}{\dimexpr#1mm*13/10\relax}\selectfont}
\newcommand{\card}[7]{\begin{minipage}[t][304mm][t]{#1}
{\color{navy}\rule{#1}{1.5mm}}\par\vspace{3.5mm}
{\color{navy}\sz{15.5}\textbf{#2.\quad #3}\par}\vspace{2.8mm}
\colorbox{paper}{\begin{minipage}[t][54mm][t]{#1}\vspace{3.2mm}\leftskip5mm\rightskip5mm
\sz{10.2}#4\par\abovedisplayskip=2.5mm\belowdisplayskip=0mm\abovedisplayshortskip=2.5mm\belowdisplayshortskip=0mm #5\end{minipage}}\par\vspace{3.5mm}
\begin{minipage}[c][194mm][c]{#1}\centering #6\end{minipage}\par\vspace{2mm}
{\sz{9.2}\itshape\color{black!72}#7\par}
\end{minipage}}
\begin{document}
\input{sections/numbers}%
\colorbox{navy}{\begin{minipage}[c][72mm][c]{1189mm}\color{white}%
\hspace*{22mm}\begin{minipage}[c]{860mm}
{\sz{28.5}Finding a good strategy in a game whose engine is closed\par}\vspace{4mm}
{\sz{11.8}Adrien Portier\quad$\cdot$\quad Optimal Strategy in a Closed Game through an Audited White-Box Replica\quad$\cdot$\quad
\texttt{github.com/AdrienPortier/athena-control}\par}
\end{minipage}\hspace{25mm}\begin{minipage}[c]{260mm}\centering
\fcolorbox{warnbg}{warn}{\begin{minipage}[c][26mm][c]{250mm}\centering\color{white}
\vspace*{0pt}\vfill
{\sz{11.5}\textbf{ABANDONED $\cdot$ DEC 2026}\par}\vspace{1.8mm}
{\sz{7.6}compute cost $\cdot$ black-box reconstruction\par}
\vfill
\end{minipage}}
\end{minipage}%
\end{minipage}}\par\nointerlineskip
\vspace{7mm}
\hspace*{22mm}\begin{minipage}[c][104mm][c]{555mm}
\sz{11.8}The game gives a value $J_{\mathrm H}(\theta)=\mathbb E[Z]\in[0,1]$ to a strategy $\theta\in\Pi$, and one play takes more
than an hour. We seek a small \emph{gap to the optimum}
$G^\star(\hat\theta)=\sup_{\theta\in\Pi}J_{\mathrm H}(\theta)-J_{\mathrm H}(\hat\theta)$.
We rewrite readable rules as a fast replica, \textbf{Athena} ($J_{\mathrm A}(\theta;\psi)$), search inside it, and audit a few
finalists in the game to correct $\psi$ and grow the model. Panels~1--6 use \Forge{}, a separate synthetic game with known truth;
panel~7 reports \emph{Hearts of Iron IV}.
\end{minipage}\hspace{25mm}\begin{minipage}[c][104mm][c]{565mm}\centering
\resizebox{555mm}{!}{HERO}
\end{minipage}\par
\vspace{7mm}
ROWONE
\vspace{8mm}
ROWTWO
\vspace{7mm}
\colorbox{paper}{\begin{minipage}[t][28mm][t]{1189mm}%
{\color{navy}\rule{1189mm}{0.7mm}}\par
\begin{minipage}[c][27mm][c]{1189mm}\centering
\begin{minipage}[c]{1135mm}\centering\sz{8.4}\color{black!80}
\textbf{Status: Abandoned (December 2026).} Stopped due to computational cost
($>$1\,h per real campaign, 38--47\,min in Athena, 200k-term cap in rule synthesis)
and the limits of reconstructing a compiled engine from external observations alone (without reading or disassembling the binary).\par\vspace{1.3mm}
\textbf{Disclosure:} almost entirely vibe coded beyond the initial approach; \texttt{Papier.pdf} was only loosely skimmed (not high quality, collects facts and a few decent basic properties).
\quad$\cdot$\quad
\textbf{Hidden-exploit check (\Forge{}):} 78\% found vs.\ 0\% greedy.
\quad$\cdot$\quad
\textbf{Code:} 420 Python files (\textasciitilde72.8k lines).
\end{minipage}
\end{minipage}
\end{minipage}}
\end{document}
"""


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as out:
        for draw in (search_compare, exploits, discovery, distance):
            draw(out)

        paper_tex = open(os.path.join(DOCS, "paper_outline.tex"), encoding="utf-8").read()
        styles = paper_tex[paper_tex.index("\\usepackage{tikz}"):paper_tex.index("\\usepackage[colorlinks")]

        ref_error = fig_path(os.path.join(DOCS, "figures", "ref_error.png"))
        ref_rate = fig_path(os.path.join(DOCS, "figures", "ref_rate.png"))
        ref_strategy = fig_path(os.path.join(DOCS, "figures", "ref_strategy.png"))
        p_search = fig_path(os.path.join(out, "search_compare.pdf"))
        p_exploits = fig_path(os.path.join(out, "exploits.pdf"))
        p_discovery = fig_path(os.path.join(out, "discovery.pdf"))
        p_distance = fig_path(os.path.join(out, "distance.pdf"))

        hoi_box = (
            r"\includegraphics[width=269mm,height=115mm,keepaspectratio]{__DIST__}\par\vspace{3.0mm}"
            r"\fcolorbox{navy}{warnbg}{\begin{minipage}[t][69mm][t]{267mm}\vspace{3.0mm}\leftskip4.5mm\rightskip4.5mm\sz{7.5}\color{black!85}"
            r"\textbf{\color{warn}Real-game \& \texttt{autoengine} status (v1.20.2.1):}\par\vspace{1.6mm}"
            r"$\bullet$ \textbf{Level 0 not passed:} 6/42 day-1 counters off $>$1\%.\par\vspace{0.8mm}"
            r"$\bullet$ \textbf{Full loop:} never run on real HOI4.\par\vspace{0.8mm}"
            r"$\bullet$ \textbf{Lab rule \texttt{C-res2}:} 325/325 lines ($p_f\!\le\!4.3\%$); 6/95 off outside.\par\vspace{0.8mm}"
            r"$\bullet$ \textbf{Synthesis Step 1:} 99.3\%/95.8\% peace; 200k-term cap on war.\par\vspace{0.8mm}"
            r"$\bullet$ \textbf{Blockers:} CLI save load failed; 2.9\% seed drift (Jan 12)."
            r"\end{minipage}}"
        ).replace("__DIST__", p_distance)

        card1 = (
            r"\card{272mm}{1}{Must the replica be exact?}"
            r"{Only its \emph{ranking} matters. For $\hat\theta\in\arg\max_{\mathcal C}J_{\mathrm A}$,}"
            r"{\[J_{\mathrm H}(\hat\theta)\ge\max_{\mathcal C}J_{\mathrm H}-2\,\delta_{\mathrm{rank}}\]}"
            r"{\includegraphics[width=268mm,height=188mm,keepaspectratio]{__FIG__}}"
            r"{On \Forge{} (20 runs): median ratio of bound to loss is 7.6 for $2\delta_{\mathrm{rank}}$ vs.\ 18 for $2\delta$. A constant shift costs nothing.}"
        ).replace("__FIG__", ref_error)
        card2 = (
            r"\card{565mm}{2}{Which search algorithm wins at equal budget?}"
            r"{Search inside the replica, then replay the $K$ finalists on fresh seeds (unbiased evaluation):}"
            r"{\[n\ge\frac{\ln(2K/\gamma)}{2t^2}\ \Longrightarrow\ \text{best finalist found within }2t\quad(\text{prob.}\ge1-\gamma)\]}"
            r"{\includegraphics[width=559mm,height=188mm,keepaspectratio]{__FIG__}}"
            r"{On \Forge{} (medians of 20 runs). Rollout tree wins at 3k periods (HOI4 1-day budget); Bayesian opt.\ wins at 3M. "
            r"Optimizing harder in an uncalibrated replica makes $G^\star$ \emph{worse} (0.22 $\to$ 0.34); learned value hurts at every budget.}"
        ).replace("__FIG__", p_search)
        card3 = (
            r"\card{272mm}{3}{Exploits \& local LLM?}"
            r"{Planted exploits (budget 128, 20 runs, zero hints). Does Qwen-7B beat a plain archive?}"
            r"{\vspace{2mm}\centering{\sz{11}\color{warn}\textbf{Rollout tree: 0\% on both cases}}\par}"
            r"{\includegraphics[width=268mm,height=188mm,keepaspectratio]{__FIG__}}"
            r"{On \Forge{} (Table 5.3). Archive, BO, and random search find 20--40\%; Qwen-7B adds no clear gain (max diff.\ 3/20 runs).}"
        ).replace("__FIG__", p_exploits)

        card4 = (
            r"\card{272.75mm}{4}{Can audits correct it?}"
            r"{Fit $\psi$ to audits. Without the missing rule, $\nu$ stays large:}"
            r"{\[G^\star(\hat\theta_k)\le 2\delta_k\xrightarrow[t_k,h_k\to0]{}2\nu\]}"
            r"{\includegraphics[width=269mm,height=188mm,keepaspectratio]{__FIG__}}"
            r"{On \Forge{} (20 runs): gap falls 0.25 $\to$ 0.063 with rule, worsens to 0.31 without. 95\% certificates valid (100\%) but loose (0.85 / 0.61).}"
        ).replace("__FIG__", ref_rate)
        card5 = (
            r"\card{272.75mm}{5}{Finding missing rules?}"
            r"{Score candidate $g$ on residuals $r_a$, confirm on new games:}"
            r"{\[T_g=\frac{\bigl(\sum_a r_a\,s_g^\perp(a)\bigr)^2}{\sigma^2\sum_a s_g^\perp(a)^2}\sim\chi^2_1\]}"
            r"{\includegraphics[width=269mm,height=188mm,keepaspectratio]{__FIG__}}"
            r"{On \Forge{} (43-rule grammar, 4 true). Median 9.5 dims (70\% converged); only 2/20 runs find the first three together.}"
        ).replace("__FIG__", p_discovery)
        card6 = (
            r"\card{272.75mm}{6}{Growing the strategy?}"
            r"{Add a group of choices only if paired games confirm gain $\ge\varepsilon$:}"
            r"{\[\Pi_0\!\to\!\Pi_1\!\to\!\Pi_2\!\to\!\Pi_3,\quad\text{decoy accepted: }0/20\]}"
            r"{\includegraphics[width=269mm,height=188mm,keepaspectratio]{__FIG__}}"
            r"{On \Forge{} ($\varepsilon\!=\!0.01$): value rises 0.39 $\to$ 0.48 $\to$ 0.53 $\to$ 0.86. Splits \& upgrades accepted 20/20; reaction rule only 2/20.}"
        ).replace("__FIG__", ref_strategy)
        card7 = (
            r"\card{272.75mm}{7}{Hearts of Iron IV?}"
            r"{Not reached. Mean relative error over $m$ indicators $x_i$:}"
            r"{\[e=\frac1m\sum_{i=1}^m\min\Bigl(1,\frac{|x_i^{\mathrm A}-x_i^{\mathrm H}|}{|x_i^{\mathrm H}|}\Bigr)\]}"
            r"{__BOX__}"
            r"{Peace approaches game noise (0.31 vs.\ 0.26); war stays far above (0.70 vs.\ 0.42). Combat switches suspended.}"
        ).replace("__BOX__", hoi_box)

        row1 = "\\hspace*{22mm}" + "\\hspace{18mm}".join((card1, card2, card3)) + "\\par"
        row2 = "\\hspace*{22mm}" + "\\hspace{18mm}".join((card4, card5, card6, card7)) + "\\par"
        page = (PAGE.replace("STYLES", styles)
                .replace("HERO", scheme("hero_overview"))
                .replace("ROWONE", row1)
                .replace("ROWTWO", row2))
        tex = os.path.join(out, "poster.tex")
        with open(tex, "w", encoding="utf-8") as f:
            f.write(page)
        run = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-output-directory", out, tex],
            cwd=DOCS, capture_output=True, text=True, errors="replace",
        )
        if run.returncode:
            raise RuntimeError(run.stdout[-3500:])
        shutil.copyfile(os.path.join(out, "poster.pdf"), os.path.join(DOCS, "poster.pdf"))
    subprocess.run(["python", os.path.join(ROOT, "tools", "publier.py")], check=True)


if __name__ == "__main__":
    main()
