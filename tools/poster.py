"""Construit le poster (A0 paysage), puis publie les PDF à la racine.

    python tools/poster.py

La page est écrite en HTML et imprimée en PDF par Edge. Les courbes sont redessinées ici, en grands caractères et avec un
seul message chacune, à partir des mêmes résultats archivés que celles du papier ; les deux schémas sont ceux du papier."""
import json
import os
import subprocess
import tempfile
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
NAVY, GREEN, RED, GREY, ORANGE = "#16365c", "#1e8449", "#c0392b", "#8c969d", "#d98324"

plt.rcParams.update({"font.family": "Segoe UI", "font.size": 19, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#777777", "svg.fonttype": "path", "axes.linewidth": 1.2})


def result(name):
    return json.load(open(os.path.join(ROOT, "output", name), encoding="utf-8"))


def save(fig, out, name):
    fig.tight_layout(pad=0.4)
    fig.savefig(os.path.join(out, name + ".svg"))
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
        ax.set_xlabel(verdict, color=colour, fontsize=22, fontweight="bold")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_ylim(0.2, 1.12)
    axes[0].set_ylabel("value of a strategy")
    axes[0].text(0.02, 0.33, "game", color="#222222")
    axes[0].text(0.02, 0.57, "replica", color=NAVY)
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
    ax.set_xlabel("games played in the real game")
    ax.set_ylabel("value lost (0 = optimum)")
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
        ax.text(k[-1] + 0.4, rate[-1], "%.0f%%" % rate[-1], color=colour, va="center", fontsize=24, fontweight="bold")
    ax.set_xlim(1, d["iters"] + 3.5)
    ax.set_ylim(-4, 110)
    ax.set_xlabel("round of the loop")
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
        ax.text(xx, v + 0.02, "%.2f" % v, ha="center", fontsize=23, fontweight="bold")
        ax.plot([xx - 0.45, xx + 0.45], [f, f], color="#111111", lw=4, ls=(0, (3, 2)))
    ax.set_xticks(x, ["peace,\nfirst version", "peace,\nrules repaired", "war,\nrules repaired"])
    ax.set_ylabel("error against the game")
    ax.set_ylim(0, 0.95)
    ax.text(-0.45, 0.88, "dashed: difference between two runs of the game itself", fontsize=18)
    save(fig, out, "distance")


def enlarge(source):
    """La vue d'ensemble des méthodes, lisible à deux mètres : titres et verdicts seulement, en plus grand."""
    lines = [l for l in source.split("\n") if not l.startswith("\\node[how]")]
    source = "\n".join(lines).replace("ttl/.style={font=\\footnotesize\\bfseries", "ttl/.style={font=\\Large\\bfseries")
    source = source.replace("res/.style={font=\\scriptsize", "res/.style={font=\\normalsize")
    return source.replace("\\node[ttl] at (0,3.55)", "\\node[ttl] at (0,3.3)")


def scheme(out, name):
    """Un schéma TikZ du papier, compilé seul puis converti en SVG."""
    main = open(os.path.join(DOCS, "paper_outline.tex"), encoding="utf-8").read()
    styles = main[main.index("\\usepackage{tikz}"):main.index("\\usepackage[colorlinks")]
    source = open(os.path.join(DOCS, "figures", "schemes", name + ".tex"), encoding="utf-8").read()
    if name == "search_methods":
        source = enlarge(source)
    tex = os.path.join(out, name + ".tex")
    with open(tex, "w", encoding="utf-8") as f:
        f.write("\\documentclass[border=2pt,varwidth=30cm]{standalone}\n\\usepackage[T1]{fontenc}\\usepackage{lmodern}\n"
                "\\usepackage{amsmath,amssymb}\n\\newcommand{\\Forge}{\\textsc{Forge}}\n" + styles
                + "\\begin{document}\n\\sffamily\\input{sections/numbers}\n" + source + "\n\\end{document}\n")
    subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-output-directory", out, tex],
                   cwd=DOCS, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["pdftocairo", "-svg", os.path.join(out, name + ".pdf"), os.path.join(out, name + ".svg")], check=True)


CARDS = (
    ("1", "Must the replica be exact?", "No. It only has to <b>rank</b> strategies in the right order.", "ranking",
     "We prove that the value lost is at most twice the largest ranking error."),
    ("2", "How is a good strategy found?", "By searching <b>inside the replica</b>, where games are cheap.", "search_methods",
     "Whatever the search proposes is replayed and then checked in the game."),
    ("3", "Can a few real games correct it?", "Only if the replica has <b>all the rules</b>.", "calibration",
     "Fitting constants around a missing rule makes the choice worse."),
    ("4", "Can it find a missing rule?", "Often. It adds a rule only if <b>new games</b> confirm it.", "discovery",
     "Four rules of the game were hidden from the replica."),
    ("5", "What if the game has a trick?", "Try some <b>random</b> strategies in the real game.", "explorers",
     "The replica cannot suggest a trick that it does not know."),
    ("6", "Does it work on Hearts of Iron IV?", "<b>Not yet.</b> Close in peace, far in war.", "distance",
     "Constants hidden in a copy of the replica are recovered within 2%."),
)

PAGE = """<!doctype html><meta charset="utf-8"><style>
@page {{ size: 1189mm 841mm; margin: 0 }}
html, body {{ margin: 0; width: 1189mm; height: 840mm; overflow: hidden; font-family: 'Segoe UI', sans-serif; color: #17212b;
  -webkit-print-color-adjust: exact; print-color-adjust: exact }}
header {{ background: {navy}; color: white; height: 92mm; padding: 0 26mm; display: flex; flex-direction: column;
  justify-content: center }}
h1 {{ margin: 0; font-size: 33mm; line-height: 1.1; font-weight: 600 }}
header p {{ margin: 3mm 0 0; font-size: 13mm; opacity: .85 }}
.top {{ display: flex; align-items: center; gap: 22mm; padding: 0 26mm; height: 158mm; background: #eef2f7 }}
.top div {{ width: 470mm; font-size: 15.5mm; line-height: 1.38 }}
.top img {{ flex: 1; min-width: 0; max-height: 140mm }}
main {{ display: grid; grid-template-columns: repeat(3, 1fr); grid-template-rows: 1fr 1fr; gap: 12mm 18mm;
  padding: 14mm 26mm; height: 562mm; box-sizing: border-box }}
section {{ display: flex; flex-direction: column; min-height: 0; border-top: 2.4mm solid {navy}; padding-top: 5mm }}
h2 {{ margin: 0; font-size: 16mm; color: {navy}; display: flex; gap: 7mm; align-items: baseline }}
h2 span {{ font-size: 25mm; line-height: .9; font-weight: 700 }}
.answer {{ font-size: 13.5mm; margin: 3mm 0 4mm }}
.fig {{ flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center }}
.fig img {{ width: 100%; height: 100%; object-fit: contain }}
.note {{ font-size: 10.5mm; color: #4a5560; margin-top: 3mm }}
</style>
<header><h1>Finding a good strategy in a game whose engine is closed</h1>
<p>Adrien Portier &nbsp;·&nbsp; Optimal Strategy in a Closed Game through an Audited White-Box Replica &nbsp;·&nbsp; github.com/AdrienPortier/athena-control</p></header>
<div class="top"><div><b>The problem.</b> One campaign of <i>Hearts of Iron IV</i> takes more than an hour, so millions of
tries are impossible.<br><br><b>The idea.</b> Rewrite the game's readable rules as a fast replica, <b>Athena</b>. Search
there, play only a few strategies in the real game, and use them to correct Athena.</div><img src="hero_overview.svg"></div>
<main>{cards}</main>
"""


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as out:
        for draw in (ranking, calibration, discovery, explorers, distance):
            draw(out)
        for name in ("hero_overview", "search_methods"):
            scheme(out, name)
        cards = "".join(
            '<section><h2><span>%s</span>%s</h2><div class="answer">%s</div><div class="fig"><img src="%s.svg"></div>'
            '<div class="note">%s</div></section>' % card for card in CARDS)
        page = os.path.join(out, "poster.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write(PAGE.format(navy=NAVY, cards=cards))
        pdf = os.path.join(DOCS, "poster.pdf")
        if os.path.exists(pdf):
            os.remove(pdf)
        subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                        "--user-data-dir=" + os.path.join(out, "profile"), "--print-to-pdf=" + pdf,
                        "file:///" + page.replace("\\", "/")], check=True, capture_output=True, timeout=120)
        # Edge rend parfois la main avant d'avoir fini d'écrire : attendre le fichier avant de vider le dossier temporaire
        size = -1
        for _ in range(120):
            time.sleep(1)
            if os.path.exists(pdf) and os.path.getsize(pdf) == size > 0:
                break
            size = os.path.getsize(pdf) if os.path.exists(pdf) else -1
        else:
            raise RuntimeError("Edge n'a pas écrit " + pdf)
    subprocess.run(["python", os.path.join(ROOT, "tools", "publier.py")], check=True)


if __name__ == "__main__":
    main()
