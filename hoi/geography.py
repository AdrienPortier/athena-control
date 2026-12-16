"""The province map, read once from the installation and cached.

From map/: provinces.bmp, definition.csv, adjacencies.csv (straits and impassable borders),
rivers.bmp, railways.txt, supply_nodes.txt, and common/terrain.
"""
import os
import pickle
from collections import Counter

import numpy as np

import gamedata as g
from clausewitz import items, get

from .content import CACHE, load

CACHED = os.path.join(CACHE, "geography.pickle")
RIVER_SHARE = 0.4             # ASSUMED: a border is a river crossing when this share of it carries one
VERSION = 3


class Geography:
    def __init__(self, c):
        self.state_of = c.state_of
        self.land = {p for p, d in c.provinces.items() if d[3] == "land" and p in c.state_of}
        self.terrain = {p: c.provinces[p][5] for p in self.land}
        self.categories = self._terrain()
        self.km_per_pixel = next((b["MAP_SCALE_PIXEL_TO_KM"] for b in c.defines.values()
                                  if "MAP_SCALE_PIXEL_TO_KM" in b), 7.114)
        self._pixels(c)
        self._adjacencies()
        self.near = {p: tuple(sorted(q)) for p, q in self.near.items()}      # stable order
        self._network()

    @staticmethod
    def _terrain():
        out = {}
        for _, block in items(load(g.path("common", "terrain", "00_terrain.txt")), "categories"):
            for name, body in items(block):
                units = get(body, "units", [])
                out[name] = dict(width=float(get(body, "combat_width", 70) or 70),
                                 extra=float(get(body, "combat_support_width", 35) or 35),
                                 cost=float(get(body, "movement_cost", 1) or 1),
                                 attack=float(get(units, "attack", 0) or 0),
                                 attrition=float(get(body, "attrition", 0) or 0),
                                 supply=float(get(body, "supply_flow_penalty_factor", 0) or 0),
                                air=float(get(body, "enemy_army_bonus_air_superiority_factor", 0) or 0))
        return out

    def _pixels(self, c):
        """Neighbours, rivers and centres from the two bitmaps."""
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        rgb = np.asarray(Image.open(g.path("map", "provinces.bmp")).convert("RGB"), dtype=np.int64)
        code = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
        table = np.zeros(1 << 24, dtype=np.int32)
        for p, d in c.provinces.items():
            table[(d[0] << 16) | (d[1] << 8) | d[2]] = p
        prov = table[code]
        flat = prov.ravel()
        count = np.bincount(flat)
        ys, xs = np.indices(prov.shape)
        sx, sy = np.bincount(flat, xs.ravel()), np.bincount(flat, ys.ravel())
        self.centre = {p: (float(sx[p] / count[p]), float(sy[p] / count[p]))
                       for p in self.land if p < len(count) and count[p]}
        self.width_pixels = prov.shape[1]
        self.size = {p: int(n) for p, n in enumerate(count.tolist()) if p and n}      # pixels, sea included

        index = np.asarray(Image.open(g.path("map", "rivers.bmp")))
        total, wet, large = Counter(), Counter(), Counter()
        pairs = set()
        for axis in (1, 0):
            cut = (slice(None), slice(1, None)) if axis else (slice(1, None), slice(None))
            base = (slice(None), slice(None, -1)) if axis else (slice(None, -1), slice(None))
            a, b = prov[cut], prov[base]
            d = a != b
            ia, ib = index[cut][d], index[base][d]
            river = (ia <= 11) | (ib <= 11)
            big = ((ia >= 7) & (ia <= 11)) | ((ib >= 7) & (ib <= 11))
            keys = np.minimum(a[d], b[d]).astype(np.int64) * 100000 + np.maximum(a[d], b[d])
            values_, counts = np.unique(keys, return_counts=True)
            total.update(dict(zip(values_.tolist(), counts.tolist())))
            pairs.update(values_.tolist())
            for target, mask in ((wet, river), (large, big)):
                k, n = np.unique(keys[mask], return_counts=True)
                target.update(dict(zip(k.tolist(), n.tolist())))
        self.near = {p: set() for p in self.land}
        self.rivers = {}
        for key in pairs:
            a, b = divmod(key, 100000)
            if a in self.land and b in self.land:
                self.near[a].add(b)
                self.near[b].add(a)
                if wet[key] >= RIVER_SHARE * total[key]:
                    self.rivers[a, b] = self.rivers[b, a] = 2 if large[key] > wet[key] / 2 else 1

    def _adjacencies(self):
        self.straits = set()
        with open(g.path("map", "adjacencies.csv"), encoding="utf-8", errors="replace") as f:
            for line in f:
                c = line.split(";")
                if len(c) < 3 or not c[0].lstrip("-").isdigit() or not c[1].lstrip("-").isdigit():
                    continue
                a, b = int(c[0]), int(c[1])
                if a not in self.land or b not in self.land:
                    continue
                if c[2] == "impassable":
                    self.near[a].discard(b)
                    self.near[b].discard(a)
                else:
                    self.near[a].add(b)
                    self.near[b].add(a)
                    self.straits.update(((a, b), (b, a)))

    def _network(self):
        """Railway links (province -> {province: level}) and supply hubs."""
        self.rails = {}
        with open(g.path("map", "railways.txt"), encoding="utf-8", errors="replace") as f:
            for line in f:
                c = line.split("#")[0].split()
                if len(c) < 3:
                    continue
                level, path = int(c[0]), [int(x) for x in c[2:]]
                for a, b in zip(path, path[1:]):
                    for x, y in ((a, b), (b, a)):
                        self.rails.setdefault(x, {})[y] = max(level, self.rails.get(x, {}).get(y, 0))
        self.hubs = {}
        with open(g.path("map", "supply_nodes.txt"), encoding="utf-8", errors="replace") as f:
            for line in f:
                c = line.split("#")[0].split()
                if len(c) >= 2:
                    self.hubs[int(c[1])] = int(c[0])

    def distance(self, a, b):
        """Kilometres between two province centres."""
        (x1, y1), (x2, y2) = self.centre[a], self.centre[b]
        dx = abs(x1 - x2)
        dx = min(dx, self.width_pixels - dx)
        return float(np.hypot(dx, y1 - y2)) * self.km_per_pixel


_GEOGRAPHY = None


def geography(c):
    global _GEOGRAPHY
    if _GEOGRAPHY is None:
        source = max(os.path.getmtime(g.path("map", name)) for name in ("provinces.bmp", "railways.txt"))
        if os.path.exists(CACHED) and os.path.getmtime(CACHED) > source:
            with open(CACHED, "rb") as f:
                version, found = pickle.load(f)
            if version == VERSION:
                _GEOGRAPHY = found
        if _GEOGRAPHY is None:
            os.makedirs(CACHE, exist_ok=True)
            _GEOGRAPHY = Geography(c)
            with open(CACHED, "wb") as f:
                pickle.dump((VERSION, _GEOGRAPHY), f)
    return _GEOGRAPHY
