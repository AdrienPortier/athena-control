"""The sea: which ports can reach which, through which canals and straits, and how far.

Read from the files: provinces.bmp (which sea provinces touch), adjacencies.csv and adjacency_rules.txt
(canals, straits and who may pass), the naval bases of the states and NAVAL_TRANSFER_BASE_SPEED,
SUPPLY_CONVOY_FACTOR, the `weight` of the battalions. The rest is in ASSUMPTIONS.
"""
import heapq
import math

import numpy as np

import gamedata as g
from clausewitz import parse_file, items, get, values
from .content import each

ASSUMPTIONS = [
    "mer : un détroit ou un canal est fermé à qui est en guerre avec le détenteur d'une de ses provinces "
    "requises ; les blocages posés par script et l'interception des convois ne sont pas encore simulés",
    "transport : durée = distance en mer / NAVAL_TRANSFER_BASE_SPEED (lu comme des km/h) ; une division occupe "
    "un convoi par unité de `weight` de ses bataillons, au moins un, pendant le trajet",
    "ravitaillement outre-mer : demande x SUPPLY_CONVOY_FACTOR convois, sans effet de la distance ; faute de "
    "convois ou de route, la part qui passe par la mer est réduite d'autant",
    "renforts : en guerre, un pays envoie chaque semaine sur chaque théâtre outre-mer jusqu'à 4 divisions sans "
    "poste au front, tant qu'il y a moins de divisions que de cases de front ou que de divisions ennemies en face",
    "la production de convois par les chantiers est simulée par navy.py (ligne « convoy » du chantier) ; les "
    "régions stratégiques maritimes (map/strategicregions) servent de zones de combat naval, deux régions sont "
    "voisines quand deux de leurs provinces maritimes se touchent (détroits et canaux sans condition de passage)",
]


class Sea:
    def __init__(self, c, geo):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        rgb = np.asarray(Image.open(g.path("map", "provinces.bmp")).convert("RGB"), dtype=np.int64)
        code = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
        table = np.zeros(1 << 24, dtype=np.int32)
        water = set()
        for p, d in c.provinces.items():
            table[(d[0] << 16) | (d[1] << 8) | d[2]] = p
            if d[3] == "sea":
                water.add(p)
        prov = table[code]
        self.width = prov.shape[1]
        self.km = geo.km_per_pixel
        flat = prov.ravel()
        count = np.bincount(flat)
        ys, xs = np.indices(prov.shape)
        sx, sy = np.bincount(flat, xs.ravel()), np.bincount(flat, ys.ravel())
        self.centre = {p: (float(sx[p] / count[p]), float(sy[p] / count[p]))
                       for p in water | geo.land if p < len(count) and count[p]}
        pairs = set()
        # columns, rows, and the seam where the map wraps round the world
        for a, b in ((prov[:, 1:], prov[:, :-1]), (prov[1:, :], prov[:-1, :]), (prov[:, 0], prov[:, -1])):
            d = a != b
            keys = np.minimum(a[d], b[d]).astype(np.int64) * 100000 + np.maximum(a[d], b[d])
            pairs.update(np.unique(keys).tolist())
        self.near = {p: set() for p in water}
        self.coast = {}                          # land province -> sea provinces that touch it
        for key in pairs:
            a, b = divmod(key, 100000)
            if a in water and b in water:
                self.near[a].add(b)
                self.near[b].add(a)
            elif a in water and b in geo.land:
                self.coast.setdefault(b, set()).add(a)
            elif b in water and a in geo.land:
                self.coast.setdefault(a, set()).add(b)
        self.gates = {}                          # (a, b) -> rule name
        self.required = self._rules()
        with open(g.path("map", "adjacencies.csv"), encoding="utf-8", errors="replace") as f:
            for line in f:
                col = line.split(";")
                if len(col) < 9 or not col[0].lstrip("-").isdigit():
                    continue
                a, b, rule = int(col[0]), int(col[1]), col[8].strip()
                if a in water and b in water:
                    self.near[a].add(b)
                    self.near[b].add(a)
                    if rule:
                        self.gates[a, b] = self.gates[b, a] = rule
        self._routes = {}
        self._zone = None
        self._paths = {}

    def zones(self):
        """(sea province -> strategic region, region -> neighbouring regions), maritime regions only."""
        if self._zone is None:
            owner = {p: r for r, ps in regions().items() for p in ps if p in self.near}
            adj = {}
            for a, bs in self.near.items():
                ra = owner.get(a)
                for b in bs:
                    rb = owner.get(b)
                    if ra is not None and rb is not None and ra != rb:
                        adj.setdefault(ra, set()).add(rb)
                        adj.setdefault(rb, set()).add(ra)
            self._zone = (owner, adj)
        return self._zone

    def zone_of_port(self, province):
        """Strategic region of the sea next to a coastal province (lowest id when it touches several)."""
        owner = self.zones()[0]
        found = sorted(owner[s] for s in self.coast.get(province, ()) if s in owner)
        return found[0] if found else None

    def zone_path(self, a, b):
        """Shortest chain of regions from a to b, both included; None when the seas are not joined."""
        if a == b:
            return [a]
        key = (a, b)
        if key not in self._paths:
            adj = self.zones()[1]
            back, queue = {a: None}, [a]
            for r in queue:
                if r == b:
                    break
                for q in sorted(adj.get(r, ())):
                    if q not in back:
                        back[q] = r
                        queue.append(q)
            path = None
            if b in back:
                path, r = [], b
                while r is not None:
                    path.append(r)
                    r = back[r]
                path.reverse()
            self._paths[key] = path
            self._paths[b, a] = path[::-1] if path else None
        return self._paths[key]

    @staticmethod
    def _rules():
        out = {}
        for _, body in items(parse_file(g.path("map", "adjacency_rules.txt")), "adjacency_rule"):
            out[get(body, "name").strip('"')] = tuple(int(p) for p in values(get(body, "required_provinces", [])))
        return out

    def closed(self, hostile):
        """Names of the rules whose canal or strait `hostile(province)` closes."""
        return frozenset(name for name, required in self.required.items() if any(hostile(p) for p in required))

    def step(self, a, b):
        (x1, y1), (x2, y2) = self.centre[a], self.centre[b]
        dx = abs(x1 - x2)
        return math.hypot(min(dx, self.width - dx), y1 - y2) * self.km

    def distances(self, port, closed=frozenset()):
        """land province -> km by sea from this port, for every coast that can be reached."""
        key = (port, closed)
        found = self._routes.get(key)
        if found is None:
            best = {p: self.step(port, p) for p in self.coast.get(port, ())}
            queue = [(d, p) for p, d in best.items()]
            heapq.heapify(queue)
            while queue:
                d, p = heapq.heappop(queue)
                if d > best[p]:
                    continue
                for q in self.near[p]:
                    if self.gates.get((p, q)) in closed:
                        continue
                    far = d + self.step(p, q)
                    if far < best.get(q, math.inf):
                        best[q] = far
                        heapq.heappush(queue, (far, q))
            found = self._routes[key] = {}
            for land, seas in self.coast.items():
                reach = [best[s] + self.step(s, land) for s in seas if s in best]
                if reach:
                    found[land] = min(reach)
            found.pop(port, None)
            if len(self._routes) > 400:
                self._routes.pop(next(iter(self._routes)))
        return found


_REGIONS = {}


def regions():
    """strategic region id -> provinces (land and sea), read from map/strategicregions."""
    if not _REGIONS:
        for _, root in each("map", "strategicregions", "*.txt"):
            for _, block in items(root, "strategic_region"):
                _REGIONS[int(get(block, "id"))] = [int(p) for p in values(get(block, "provinces", []))]
    return _REGIONS


_SEA = None


def current(w):
    """The shared Sea, built on first use from the world's content (navy.py needs it without a theatre)."""
    if _SEA is None:
        from .geography import geography
        sea(w.c, geography(w.c))
    return _SEA


def sea(c, geo):
    global _SEA
    if _SEA is None:
        _SEA = Sea(c, geo)
    return _SEA
