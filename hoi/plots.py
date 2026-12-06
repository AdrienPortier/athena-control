"""Follow one simulated world and draw it: curves of the majors and dated maps of the front.

Run from sim/:  python -m hoi.plots [end date] [seed]
Add --mode historical|non_historical and --policy <search.json>, or --baseline for a diagnostic.
Writes output/suivi_courbes_<seed>.png and output/suivi_cartes_<seed>.png.
"""
import argparse
import datetime as dt
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates
import matplotlib.pyplot as plt
import numpy as np

import gamedata as g

from . import forces
from .ai import AI
from .engine import Engine
from .player import Player
from .setup import new_world
from .world import Settings

OUTPUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
# categorical slots in fixed order (validated reference palette); the colour follows the country
COUNTRIES = (("GER", "Allemagne", "#2a78d6"), ("FRA", "France", "#1baf7a"), ("ENG", "Royaume-Uni", "#eda100"),
             ("SOV", "URSS", "#008300"), ("ITA", "Italie", "#4a3aa7"), ("POL", "Pologne", "#e34948"))
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e5e4e0", "#fcfcfb"
OTHER_LAND, SEA = "#dedcd5", "#f3f3f0"
EUROPE = (2550, 3650, 150, 900)          # pixel window of provinces.bmp: left, right, top, bottom


def policy_caption(info):
    info = info or {}
    kind = info.get("kind")
    label = ("Candidate de recherche (optimalité non certifiée)" if kind == "searched_candidate" else
             "Diagnostic heuristique (non optimisé)" if kind == "heuristic_baseline" else
             "Enregistrement antérieur : politique non vérifiée")
    mode = {"historical": "IA historique", "non_historical": "IA non historique"}.get(info.get("mode"), "mode non renseigné")
    return f"{label} · {mode} · non validé en jeu"


def run_parser(description, *, tail=None):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("end", nargs="?", type=dt.date.fromisoformat, default=dt.date(1940, 7, 1))
    parser.add_argument("seed", nargs="?", type=int, default=1)
    if tail == "view":
        parser.add_argument("view", nargs="?", choices=("europe", "front"), default="europe")
    elif tail == "draw":
        parser.add_argument("action", nargs="?", choices=("draw",))
        parser.add_argument("--draw", action="store_true", help="Redessiner l'enregistrement sans recalculer la partie")
    parser.add_argument("--mode", choices=("historical", "non_historical"), default="historical")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--baseline", action="store_true", help="Diagnostic heuristique explicite, sans politique calculée")
    selection.add_argument("--policy", help="Artefact de recherche du mode demandé")
    return parser


def validate_selection(baseline, policy_path):
    if baseline and policy_path is not None:
        raise ValueError("Choisir une recherche ou un diagnostic baseline")


def supply_share(world, theatre, tag):
    """Share of the demand its coalition receives, or None in peace."""
    if not world.enemies(tag):
        return None
    demand, got = theatre.supply_log.get(theatre.coalition(tag), (0, 0))
    return got / demand if demand else None


class Follow:
    def __init__(self, seed=1, historical=True, *, baseline=False, policy_path=None):
        validate_selection(baseline, policy_path)
        if baseline:
            strategy = None
            self.policy_info = dict(kind="heuristic_baseline", mode="historical" if historical else "non_historical")
        else:
            from .policy import load_search
            selected = load_search(policy_path, historical)
            strategy, self.policy_info = selected["strategy"], selected["info"]
        self.w = new_world(Settings(seed=seed, historical=historical, player="GER"))
        ai = AI(self.w)                      # Germany uses the selected candidate or explicit diagnostic
        self.engine = Engine(self.w, ai, {"GER": Player(ai, strategy)})
        self.engine.start()
        self.w.log("GER", "policy", self.policy_info["kind"], str(strategy or "diagnostic heuristic"))
        self.dates = []
        self.series = {tag: {k: [] for k in ("div", "mil", "lost", "supply")} for tag, _, _ in COUNTRIES}
        self.maps = []                       # (date, {province: tag}, {province: (tag, divisions)})

    def run(self, end, map_dates=()):
        w = self.w
        map_dates = sorted(d for d in map_dates if d <= end)
        while w.date < end:
            self.engine.day()
            if w.date.day in (1, 15):
                self.record()
            while map_dates and w.date >= map_dates[0]:
                map_dates.pop(0)
                self.snapshot()
        return self

    def record(self):
        w = self.w
        self.dates.append(w.date)
        for tag, _, _ in COUNTRIES:
            c, s = w.countries[tag], self.series[tag]
            alive = bool(w.owned[tag]) and not c.capitulated
            s["div"].append(len(c.divisions) if alive else np.nan)
            s["mil"].append(c.eco["mil"] if alive and c.eco else np.nan)
            s["lost"].append(c.casualties / 1000)
            share = supply_share(w, self.engine.theatre, tag) if alive else None
            s["supply"].append(np.nan if share is None else 100 * share)

    def snapshot(self):
        th = self.engine.theatre
        th._control_map()
        troops = {}
        for tag, c in self.w.countries.items():
            for d in c.divisions:
                p = d.get("province")
                if p in th.geo.land:
                    held = troops.get(p, (tag, 0))
                    troops[p] = (held[0], held[1] + 1)
        self.maps.append((self.w.date, dict(th.ctrl), troops))

    # ------------------------------------------------------------------
    def curves(self, path):
        panels = (("div", "Divisions"), ("mil", "Usines militaires"), ("lost", "Pertes cumulées (milliers d'hommes)"),
                  ("supply", "Ravitaillement reçu par le camp en guerre (%)"))
        fig, axes = plt.subplots(2, 2, figsize=(12, 7.5), sharex=True, facecolor=SURFACE)
        for ax, (key, title) in zip(axes.ravel(), panels):
            ax.set_facecolor(SURFACE)
            for tag, name, colour in COUNTRIES:
                ax.plot(self.dates, self.series[tag][key], color=colour, linewidth=2, label=name)
            ax.set_title(title, loc="left", color=INK, fontsize=11)
            ax.grid(axis="y", color=GRID, linewidth=0.8)
            ax.set_axisbelow(True)
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.spines["bottom"].set_color(GRID)
            ax.tick_params(colors=MUTED, length=0)
            ax.set_ylim(bottom=0)
            ax.xaxis.set_major_locator(matplotlib.dates.YearLocator())
            ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
        handles, labels = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="upper center", ncol=6, frameon=False, labelcolor=INK)
        fig.text(0.01, 0.005, policy_caption(self.policy_info), color=MUTED, fontsize=9)
        fig.tight_layout(rect=(0, 0.02, 1, 0.94))
        fig.savefig(path, dpi=130, facecolor=SURFACE)
        plt.close(fig)

    def front_maps(self, path):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        left, right, top, bottom = EUROPE
        rgb = np.asarray(Image.open(g.path("map", "provinces.bmp")).convert("RGB"), dtype=np.int64)[top:bottom, left:right]
        code = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
        table = np.zeros(1 << 24, dtype=np.int32)
        for p, d in self.w.c.provinces.items():
            table[(d[0] << 16) | (d[1] << 8) | d[2]] = p
        prov = table[code]
        ids = np.unique(prov)
        geo = self.engine.theatre.geo
        colour = {tag: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for tag, _, c in COUNTRIES}
        grey = lambda c: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
        rows = (len(self.maps) + 1) // 2
        fig, axes = plt.subplots(rows, 2, figsize=(12, 4.4 * rows + 0.6), facecolor=SURFACE, squeeze=False)
        for ax in axes.ravel():
            ax.axis("off")
        for ax, (date, ctrl, troops) in zip(axes.ravel(), self.maps):
            lut = np.zeros((int(ids.max()) + 1, 3), dtype=np.uint8)
            for p in ids.tolist():
                if p in geo.land:
                    lut[p] = colour.get(ctrl.get(p), grey(OTHER_LAND))
                else:
                    lut[p] = grey(SEA)
            picture = lut[prov]
            edge = np.zeros(prov.shape, dtype=bool)
            holder = np.full(int(ids.max()) + 1, "", dtype=object)
            for p in ids.tolist():
                holder[p] = ctrl.get(p, "") if p in geo.land else "~"
            names, number = np.unique(holder.astype(str), return_inverse=True)
            who = number[prov]
            edge[:, 1:] |= who[:, 1:] != who[:, :-1]
            edge[1:, :] |= who[1:, :] != who[:-1, :]
            picture[edge] = (90, 90, 86)
            ax.imshow(picture, interpolation="antialiased")
            for p, (tag, n) in troops.items():
                x, y = geo.centre[p]
                if left <= x < right and top <= y < bottom:
                    ax.plot(x - left, y - top, "o", markersize=min(7, 1.6 + 0.8 * n), color=INK, alpha=0.75,
                            markeredgecolor=SURFACE, markeredgewidth=0.4)
            ax.set_title(date.strftime("%d/%m/%Y"), loc="left", color=INK, fontsize=11)
        from matplotlib.patches import Patch
        handles = [Patch(color=c, label=n) for _, n, c in COUNTRIES] + [Patch(color=OTHER_LAND, label="autres")]
        fig.legend(handles=handles, loc="upper center", ncol=7, frameon=False, labelcolor=INK)
        fig.text(0.01, 0.004, policy_caption(self.policy_info), color=MUTED, fontsize=9)
        fig.tight_layout(rect=(0, 0.015, 1, 0.965))
        fig.savefig(path, dpi=130, facecolor=SURFACE)
        plt.close(fig)


def main(end=dt.date(1940, 7, 1), seed=1, baseline=False, *, historical=True, policy_path=None):
    validate_selection(baseline, policy_path)
    os.makedirs(OUTPUT, exist_ok=True)
    dates = [dt.date(1936, 1, 2), dt.date(1939, 7, 1), dt.date(1939, 8, 5), dt.date(1940, 1, 15),
             dt.date(1940, 2, 15), dt.date(1940, 7, 1), dt.date(1941, 7, 1), dt.date(1942, 7, 1)]
    follow = Follow(seed, historical=historical, baseline=baseline, policy_path=policy_path).run(end, dates)
    suffix = "" if historical else "_non_historical"
    a = os.path.join(OUTPUT, f"suivi_courbes_{seed}{suffix}.png")
    b = os.path.join(OUTPUT, f"suivi_cartes_{seed}{suffix}.png")
    follow.curves(a)
    follow.front_maps(b)
    for r in follow.w.journal.rows:
        if r[3] in ("declare_war", "capitulation", "peace", "annex"):
            print(r[0], r[1], r[3], r[4][:90])
    print(a)
    print(b)
    return follow


def cli(argv=None):
    args = run_parser(__doc__).parse_args(argv)
    return main(args.end, args.seed, args.baseline,
                historical=args.mode == "historical", policy_path=args.policy)


if __name__ == "__main__":
    from .repro import pin
    pin()
    cli()
