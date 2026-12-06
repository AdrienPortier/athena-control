"""1936 maps drawn from the installed game files. Run: python maps.py  (writes output/*.png)"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, Normalize
from PIL import Image

import gamedata as g
from clausewitz import parse_file, items, get, values

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
SEA = (0.80, 0.86, 0.91)
LAKE = (0.70, 0.80, 0.90)
TERRAIN_COLOURS = {
    "plains": (0.87, 0.84, 0.62), "forest": (0.45, 0.62, 0.38), "hills": (0.72, 0.62, 0.42),
    "mountain": (0.52, 0.42, 0.34), "marsh": (0.50, 0.66, 0.62), "urban": (0.35, 0.35, 0.38),
    "jungle": (0.20, 0.45, 0.25), "desert": (0.93, 0.80, 0.52),
}


class World:
    def __init__(self):
        self.states, _ = g.load_states()
        self.defs = g.province_definitions()
        Image.MAX_IMAGE_PIXELS = None
        rgb = np.asarray(Image.open(g.path("map", "provinces.bmp")).convert("RGB"), dtype=np.uint32)
        packed = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
        lut = np.zeros(1 << 24, dtype=np.int32)
        for pid, (c, *_rest) in self.defs.items():
            lut[(c[0] << 16) | (c[1] << 8) | c[2]] = pid
        self.prov = lut[packed]
        n = max(self.defs) + 1
        self.state_of = np.zeros(n, dtype=np.int32)
        for s in self.states.values():
            for p in s.provinces:
                self.state_of[p] = s.id
        self.state = self.state_of[self.prov]
        self.kind = np.zeros(n, dtype=np.int8)          # 0 land, 1 sea, 2 lake
        for pid, (_, kind, _c, _t) in self.defs.items():
            self.kind[pid] = {"land": 0, "sea": 1, "lake": 2}.get(kind, 0)
        # province centroids (pixels)
        h, w = self.prov.shape
        flat = self.prov.ravel()
        count = np.bincount(flat, minlength=n).astype(float)
        yy, xx = np.divmod(np.arange(h * w), w)
        count[count == 0] = np.nan
        self.cx = np.bincount(flat, weights=xx, minlength=n) / count
        self.cy = np.bincount(flat, weights=yy, minlength=n) / count
        self.colours = self._country_colours()

    @staticmethod
    def _country_colours():
        out = {}
        for tag, body in items(parse_file(g.path("common", "countries", "colors.txt"))):
            if isinstance(body, list):
                c = get(body, "color")
                if isinstance(c, list):
                    v = [float(x) for x in values(c)[:3]]
                    if max(v) <= 1.0:
                        v = [x * 255 for x in v]
                    out[tag] = tuple(x / 255 for x in v)
        return out

    def europe(self):
        """Crop window around Berlin (province 6521), in pixels: x0, x1, y0, y1."""
        x, y = int(self.cx[6521]), int(self.cy[6521])
        return x - 470, x + 430, y - 270, y + 330

    # ---- drawing ----
    def paint(self, ax, state_rgb, crop=None, title=None, borders=True, base=None):
        """state_rgb: array (n_states+1, 3) of colours per state id."""
        ys, xs = (slice(None), slice(None)) if crop is None else (slice(crop[2], crop[3]), slice(crop[0], crop[1]))
        prov = self.prov[ys, xs]
        state = self.state[ys, xs]
        img = state_rgb[state] if base is None else base[prov]
        img = np.array(img, dtype=float)
        img[self.kind[prov] == 1] = SEA
        img[self.kind[prov] == 2] = LAKE
        if borders:
            edge = np.zeros(state.shape, bool)
            edge[1:, :] |= state[1:, :] != state[:-1, :]
            edge[:, 1:] |= state[:, 1:] != state[:, :-1]
            img[edge & (self.kind[prov] == 0)] *= 0.55
        if crop is None:
            img = img[::2, ::2]
            ax.imshow(img, extent=(0, self.prov.shape[1], self.prov.shape[0], 0), interpolation="nearest")
        else:
            ax.imshow(img, extent=(crop[0], crop[1], crop[3], crop[2]), interpolation="nearest")
        ax.set_xticks([])
        ax.set_yticks([])
        if title:
            ax.set_title(title, fontsize=10)

    def choropleth(self, ax, fig, value, label, crop=None, cmap="YlOrRd"):
        ids = np.array(sorted(self.states))
        v = np.array([value(self.states[i]) for i in ids], float)
        if crop is None:
            visible = ids
        else:
            visible = np.unique(self.state[crop[2]:crop[3], crop[0]:crop[1]])
        vmax = max([value(self.states[i]) for i in visible if i in self.states] + [1])
        cm = plt.get_cmap(cmap) if isinstance(cmap, str) else cmap
        norm = Normalize(0, vmax)
        rgb = np.ones((ids.max() + 1, 3)) * 0.93
        for i, x in zip(ids, v):
            if x > 0:
                rgb[i] = cm(norm(x))[:3]
        self.paint(ax, rgb, crop, label)
        bar = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cm), ax=ax, shrink=0.75, pad=0.01)
        bar.ax.tick_params(labelsize=7)

    def political_rgb(self):
        rgb = np.ones((max(self.states) + 1, 3)) * 0.85
        for s in self.states.values():
            c = np.array(self.colours.get(s.owner, (0.6, 0.6, 0.6)))
            rgb[s.id] = 0.25 + 0.75 * c       # lightened for readability
        return rgb

    def label_countries(self, ax, tags, crop):
        for tag in tags:
            pts = [(self.cx[p], self.cy[p]) for s in self.states.values() if s.owner == tag for p in s.provinces
                   if crop[0] < self.cx[p] < crop[1] and crop[2] < self.cy[p] < crop[3]]
            if pts:
                x, y = np.median(np.array(pts), axis=0)
                ax.text(x, y, tag, ha="center", va="center", fontsize=8, weight="bold",
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.7))


MAJORS_AND_NEIGHBOURS = ["GER", "FRA", "ENG", "ITA", "SOV", "POL", "CZE", "AUS", "SPR", "HOL", "BEL",
                         "SWE", "NOR", "DEN", "SWI", "HUN", "ROM", "YUG"]


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=190, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


def industry_maps(w, crop, suffix, title):
    fig, axs = plt.subplots(2, 3, figsize=(15, 7.6 if crop is not None else 6.2), layout="constrained")
    panels = [
        (lambda s: s.buildings["industrial_complex"], "Civilian factories"),
        (lambda s: s.buildings["arms_factory"], "Military factories"),
        (lambda s: s.buildings["dockyard"], "Dockyards"),
        (lambda s: s.buildings["infrastructure"], "Infrastructure level"),
        (lambda s: max(0, s.slots - s.used_slots()), "Free building slots (base)"),
        (lambda s: sum(s.resources.values()), "Resources (all kinds, units)"),
    ]
    for ax, (fn, label) in zip(axs.ravel(), panels):
        w.choropleth(ax, fig, fn, label, crop)
    fig.suptitle(title, fontsize=12)
    save(fig, f"industry_1936_{suffix}.png")


def political_map(w, crop):
    fig, axs = plt.subplots(1, 2, figsize=(15, 4.7), layout="constrained", gridspec_kw=dict(width_ratios=[1.5, 2.75]))
    w.paint(axs[0], w.political_rgb(), crop, "Europe")
    w.label_countries(axs[0], MAJORS_AND_NEIGHBOURS, crop)
    w.paint(axs[1], w.political_rgb(), None, "World", borders=False)
    fig.suptitle("Owners of the states, 1 January 1936", fontsize=12)
    save(fig, "political_1936.png")


def logistics_map(w, crop):
    n = len(w.cx)
    base = np.ones((n, 3)) * 0.9
    for pid, (_, kind, _c, terrain) in w.defs.items():
        base[pid] = TERRAIN_COLOURS.get(terrain, (0.88, 0.88, 0.88))
    fig, ax = plt.subplots(figsize=(13, 8.7), layout="constrained")
    w.paint(ax, None, crop, base=base, borders=True)
    for level, provs in g.railways():
        ax.plot(w.cx[provs], w.cy[provs], color="black", lw=0.25 + 0.3 * level, alpha=0.75, solid_capstyle="round")
    nodes = [p for p in g.supply_nodes() if p < n]
    ax.scatter(w.cx[nodes], w.cy[nodes], s=22, c="crimson", edgecolors="white", linewidths=0.5, zorder=3, label="supply hub")
    ax.set_xlim(crop[0], crop[1])
    ax.set_ylim(crop[3], crop[2])
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in TERRAIN_COLOURS.values()]
    handles += [plt.Line2D([], [], color="black", lw=1.5), plt.Line2D([], [], marker="o", ls="", color="crimson")]
    ax.legend(handles, list(TERRAIN_COLOURS) + ["railway (width = level)", "supply hub"], fontsize=8, ncol=5,
              loc="upper center", bbox_to_anchor=(0.5, -0.005), frameon=False)
    ax.set_title("Terrain, railways and supply hubs, 1936 (state borders)", fontsize=12)
    save(fig, "logistics_1936_europe.png")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    w = World()
    crop = w.europe()
    industry_maps(w, crop, "europe", "Industry and resources in Europe, 1 January 1936 (game history files)")
    industry_maps(w, None, "world", "Industry and resources, 1 January 1936 (game history files)")
    political_map(w, crop)
    logistics_map(w, crop)
