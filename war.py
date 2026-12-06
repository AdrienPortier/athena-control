"""Land war between two countries on the province map. First version, not validated.

From the files: map, terrain widths and attack modifiers, division statistics, combat dice, damage
factors, hit avoidance, piercing table, victory points, surrender limit.
Assumed (the engine hides them or they are not written yet): see ASSUMPTIONS.
No air, navy, supply, forts, doctrines or planning.
"""
import os
from collections import Counter, deque
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import gamedata as g
import maps
from clausewitz import parse_file, items, get

ASSUMPTIONS = {
    "recovery": "organisation regained per day out of combat = default_morale x 24",
    "retreat": "a division leaves a battle below 10% of its organisation",
    "targets": "each side's attacks are spread evenly over the enemy divisions engaged",
    "reserves": "defenders in neighbouring provinces that are not attacked join the same day, one stays behind",
    "advance": "a province is taken once its defenders broke and 2 x movement cost days of progress passed "
               "(a day in combat counts for a third, COMBAT_MOVEMENT_SPEED)",
    "counter": "idle divisions attack an enemy province when they outnumber its divisions two to one",
    "rivers": "two provinces are separated by a river when 40% of their common border carries one",
    "movement": "one province every 2 x terrain movement cost days when not fighting",
    "attack": "the attacker attacks every adjacent province with divisions above half organisation",
    "random": "hits per hour follow a Poisson law around their expected value",
    "surrender": "the defender gives up when 80% of its victory points are held (BASE_SURRENDER_LIMIT)",
}
RETREAT = 0.10
ORG_DICE, STR_DICE, ORG_DMG, STR_DMG = 2.5, 1.5, 0.053, 0.060       # mean of d4 and d2, damage factors
ARMOR_ORG_DICE = 3.5                                                # mean of d6
HIT_DEFENDED, HIT_UNDEFENDED = 0.10, 0.40
SURRENDER = 0.80
RIVER_PENALTY = {1: -0.3, 2: -0.6}                                  # RIVER_CROSSING_PENALTY(_LARGE)
COUNTER_RATIO = 2.0
DIG_IN, DIG_CAP = 0.02, 5                                          # DIG_IN_FACTOR, UNIT_DIGIN_CAP
LAND_COST = {}


class Map:
    """Land provinces, their neighbours, terrain and victory points."""

    def __init__(self):
        w = maps.World()
        self.world = w
        pairs = set()
        for a, b in ((w.prov[:, 1:], w.prov[:, :-1]), (w.prov[1:, :], w.prov[:-1, :])):
            d = a != b
            pairs.update(zip(a[d].tolist(), b[d].tolist()))
        land = {p for p, (_, kind, _c, _t) in w.defs.items() if kind == "land"}
        self.near = {p: set() for p in land}
        for a, b in pairs:
            if a in land and b in land:
                self.near[a].add(b)
                self.near[b].add(a)
        # fixed neighbour order: a set can iterate differently once copied to another process
        self.near = {p: tuple(sorted(q)) for p, q in self.near.items()}
        self.rivers = self._rivers(w, land)
        self.terrain = {p: w.defs[p][3] for p in land}
        cats = {}
        for _, block in items(parse_file(g.path("common", "terrain", "00_terrain.txt")), "categories"):
            for name, body in items(block):
                units = get(body, "units", [])
                cats[name] = dict(width=float(get(body, "combat_width", 70)), cost=float(get(body, "movement_cost", 1)),
                                  attack=float(get(units, "attack", 0)))
        self.cats = cats
        self.owner = {p: s.owner for s in w.states.values() for p in s.provinces}
        self.vp = {p: v for s in w.states.values() for p, v in s.victory_points.items()}


def _rivers(self, w, land):
    """(province, province) -> 1 small river, 2 large river, from rivers.bmp along common borders."""
    index = np.asarray(maps.Image.open(g.path("map", "rivers.bmp")))
    total, wet, large = Counter(), Counter(), Counter()
    for axis in (1, 0):
        cut = (slice(None), slice(1, None)) if axis else (slice(1, None), slice(None))
        base = (slice(None), slice(None, -1)) if axis else (slice(None, -1), slice(None))
        a, b = w.prov[cut], w.prov[base]
        d = a != b
        ia, ib = index[cut][d], index[base][d]
        river = (ia <= 11) | (ib <= 11)
        big = ((ia >= 7) & (ia <= 11)) | ((ib >= 7) & (ib <= 11))
        keys = np.minimum(a[d], b[d]).astype(np.int64) * 100000 + np.maximum(a[d], b[d])
        for target, mask in ((total, None), (wet, river), (large, big)):
            k, n = np.unique(keys if mask is None else keys[mask], return_counts=True)
            target.update(dict(zip(k.tolist(), n.tolist())))
    out = {}
    for key, n in wet.items():
        a, b = divmod(key, 100000)
        if a in land and b in land and n >= 0.4 * total[key]:
            out[a, b] = out[b, a] = 2 if large[key] > n / 2 else 1
    return out


Map._rivers = _rivers


# one map per worker process: only the light tables travel, not the province raster
def _light(world_map):
    light = Map.__new__(Map)
    light.__dict__.update({k: v for k, v in world_map.__dict__.items() if k != "world"})
    return light


_WORKER_MAP = None


def _start_worker(light):
    global _WORKER_MAP
    _WORKER_MAP = light


def _campaign(job):
    attacker, defender, attack_army, defend_army, seed, days = job[:6]
    w = War(_WORKER_MAP, attacker, defender, attack_army, defend_army, seed=seed,
            owner=job[6] if len(job) > 6 else None)
    return w.run(days), w.held_vp(), w.lost[attacker]


def campaigns(world_map, jobs, workers=None):
    """Runs (attacker, defender, attack_army, defend_army, seed, days) jobs on all cores, in order."""
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    with ProcessPoolExecutor(workers, initializer=_start_worker, initargs=(_light(world_map),)) as pool:
        return list(pool.map(_campaign, jobs, chunksize=4))


class Div:
    __slots__ = ("side", "s", "org", "str", "at", "wait", "dug", "dug_at")

    def __init__(self, side, stats, at):
        self.side, self.s, self.at = side, stats, at
        self.org, self.str, self.wait = stats["org"], 1.0, 0
        self.dug, self.dug_at = 5, at


class War:
    def __init__(self, world_map, attacker, defender, attack_army, defend_army, seed=0, owner=None):
        """armies: list of (number, division statistics)."""
        self.m = world_map
        self.rng = np.random.default_rng(seed)
        self.sides = (attacker, defender)
        owners = {**world_map.owner, **(owner or {})}        # owner: provinces changed hands before the war
        self.control = {p: o for p, o in owners.items() if o in self.sides and p in world_map.near}
        self.vp_total = sum(v for p, v in world_map.vp.items() if self.control.get(p) == defender)
        self.divs = []
        for side, army in zip(self.sides, (attack_army, defend_army)):
            front = sorted(self.front(side))
            if not front:
                raise ValueError(f"{side} has no land border with the enemy")
            units = [s for n, s in army for _ in range(n)]
            self.rng.shuffle(units)
            for k, stats in enumerate(units):
                self.divs.append(Div(side, stats, front[k % len(front)]))
        self.progress = {}
        self.day = 0
        self.lost = {attacker: 0.0, defender: 0.0}      # equipment cost lost (IC)
        self.history = []

    def enemy(self, side):
        return self.sides[1] if side == self.sides[0] else self.sides[0]

    def front(self, side):
        other = self.enemy(side)
        return {p for p, c in self.control.items() if c == side
                and any(self.control.get(q) == other for q in self.m.near[p])}

    def held_vp(self):
        return sum(v for p, v in self.m.vp.items()
                   if self.control.get(p) == self.sides[0] and self.m.owner.get(p) == self.sides[1]) / self.vp_total

    # ---------- one battle, one day ----------
    def engaged(self, divisions, width):
        chosen, used = [], 0.0
        for d in sorted(divisions, key=lambda d: -d.org / d.s["org"]):
            if used + d.s["width"] <= width * 1.2:
                chosen.append(d)
                used += d.s["width"]
        return chosen, max(0.0, used / width - 1)

    def strike(self, shooters, targets, factor, defending):
        """One hour of fire from shooters onto targets."""
        soft = hard = pierce = armor = 0.0
        for d in shooters:
            soft += d.s["soft_attack"] * d.str
            hard += d.s["hard_attack"] * d.str
            pierce = max(pierce, d.s["piercing"])
            armor = max(armor, d.s["armor"])
        n = len(targets)
        for t in targets:
            h = t.s["hardness"]
            attacks = (soft * (1 - h) + hard * h) * factor / 10 / n
            cover = t.s["defense" if defending else "breakthrough"] * t.str / 10
            if defending:
                cover *= 1 + DIG_IN * t.dug
            expected = min(attacks, cover) * HIT_DEFENDED + max(0.0, attacks - cover) * HIT_UNDEFENDED
            hits = self.rng.poisson(expected)
            if not hits:
                continue
            scale = 1.0
            if t.s["armor"] > pierce:
                ratio = pierce / t.s["armor"]
                scale = 0.8 if ratio >= 0.75 else 0.65 if ratio >= 0.5 else 0.5
            dice = ARMOR_ORG_DICE if armor > t.s["piercing"] else ORG_DICE
            t.org -= hits * dice * ORG_DMG * scale
            damage = min(t.str, hits * STR_DICE * STR_DMG * scale / t.s["hp"])
            t.str -= damage
            self.lost[t.side] += damage * t.s["ic"]

    def battle(self, target, attackers, defenders):
        cat = self.m.cats.get(self.m.terrain[target], self.m.cats["plains"])
        directions = len({d.at for d in attackers})
        width = cat["width"] * (1 + 0.5 * (directions - 1))
        terrain = self.m.terrain[target]
        for hour in range(24):
            a, over_a = self.engaged([d for d in attackers if d.org > RETREAT * d.s["org"] and d.str > 0.1], width)
            b, over_b = self.engaged([d for d in defenders if d.org > RETREAT * d.s["org"] and d.str > 0.1], width)
            if not a or not b:
                break
            own = sum(d.s["terrain"].get((terrain, "attack"), 0) for d in a) / len(a)
            own += sum(RIVER_PENALTY.get(self.m.rivers.get((d.at, target)), 0) for d in a) / len(a)
            keep = sum(d.s["terrain"].get((terrain, "defence"), 0) for d in b) / len(b)
            fa = max(0.2, (1 + cat["attack"] + own) * (1 - over_a) * (1 - 0.02 * max(0, len(a) - 5)))
            fb = max(0.2, (1 + keep) * (1 - over_b) * (1 - 0.02 * max(0, len(b) - 5)))
            self.strike(a, b, fa, defending=True)
            self.strike(b, a, fb * (1 + DIG_IN * sum(d.dug for d in b) / len(b)), defending=False)

    # ---------- one day ----------
    def alive(self, d):
        return d.org > RETREAT * d.s["org"] and d.str > 0.1

    def step(self):
        attacker, defender = self.sides
        here = {}
        for d in self.divs:
            here.setdefault(d.at, []).append(d)
        attacks = {}
        for d in self.divs:
            if d.side != attacker or d.org < 0.5 * d.s["org"] or d.wait:
                continue
            options = [q for q in self.m.near[d.at] if self.control.get(q) == defender]
            if options:
                target = min(options, key=lambda q: (len(here.get(q, [])), -self.m.vp.get(q, 0), q))
                attacks.setdefault(target, []).append(d)
        fighting = set()
        broken = []
        for target, group in attacks.items():
            defenders = [d for d in here.get(target, []) if d.side == defender and id(d) not in fighting]
            # neighbours that are not attacked themselves send reserves into the battle
            for q in self.m.near[target]:
                if self.control.get(q) == defender and q not in attacks:
                    spare = [d for d in here.get(q, []) if d.side == defender and not d.wait and d.at == q
                             and d.org >= 0.5 * d.s["org"] and id(d) not in fighting]
                    for d in spare[:max(0, len(spare) - 1)]:
                        d.at = target
                        defenders.append(d)
            self.battle(target, group, defenders)
            fighting.update(map(id, group + defenders))
            holding = any(self.alive(d) for d in defenders)
            cost = self.m.cats.get(self.m.terrain[target], {"cost": 1})["cost"]
            self.progress[target] = self.progress.get(target, 0) + (1 / 3 if holding else 1)
            if not holding and self.progress[target] >= 2 * cost:
                broken.append((target, group, defenders, defender))
        for target in list(self.progress):
            if target not in attacks:
                del self.progress[target]
        self.counter_attacks(attacks, fighting, broken)
        for target, group, defenders, loser in broken:
            self.take(target, group, loser)
            self.progress.pop(target, None)
        # destroyed divisions
        self.divs = [d for d in self.divs if d.str > 0.1 and d.at is not None]
        for d in self.divs:
            if id(d) not in fighting:
                d.org = min(d.s["org"], d.org + d.s["recovery"] * 24)
        self.redeploy(fighting)
        for d in self.divs:                         # entrenchment: one level per day in place, five at most
            d.dug = min(DIG_CAP, d.dug + 1) if d.at == d.dug_at else 0
            d.dug_at = d.at
        self.day += 1
        self.history.append((self.day, self.held_vp()))

    def counter_attacks(self, attacks, fighting, broken):
        """Idle divisions of either side strike a neighbouring enemy province they clearly outnumber."""
        here = {}
        for d in self.divs:
            if d.at is not None:
                here.setdefault(d.at, []).append(d)
        plans = {}
        for d in self.divs:
            if id(d) in fighting or d.wait or d.at is None or d.org < 0.8 * d.s["org"] or d.side != self.sides[1]:
                continue
            for q in self.m.near[d.at]:
                if self.control.get(q) == self.sides[0] and here.get(q) and q not in attacks:
                    plans.setdefault(q, []).append(d)
                    break
        for target, group in plans.items():
            holders = [d for d in here[target] if id(d) not in fighting]
            if not holders or len(group) < COUNTER_RATIO * len(holders):
                continue
            self.battle(target, group, holders)
            fighting.update(map(id, group + holders))
            if not any(self.alive(d) for d in holders):
                broken.append((target, group, holders, self.sides[0]))

    def take(self, target, group, loser):
        winner = self.enemy(loser)
        for d in [d for d in self.divs if d.at == target and d.side == loser]:
            back = [q for q in self.m.near[target] if self.control.get(q) == loser]
            if back:
                d.at = max(back, key=lambda q: (len(self.m.near[q]), q))
                d.wait = 1
            else:                                   # encircled
                self.lost[loser] += d.str * d.s["ic"]
                d.at = None
        self.control[target] = winner
        movers = sorted((d for d in group if d.str > 0.1 and d.at is not None), key=lambda d: -d.org)
        for d in movers[:max(1, len(movers) // 2)]:
            d.at = target
            d.org -= 0.2 * d.s["org"]               # ORG_LOSS_FACTOR_ON_CONQUER
            d.wait = 1

    def redeploy(self, fighting):
        """Idle divisions move one province towards the thinnest part of their front."""
        for side in self.sides:
            front = self.front(side)
            if not front:
                continue
            count = {p: 0 for p in front}
            mine = [d for d in self.divs if d.side == side]
            for d in mine:
                if d.at in count:
                    count[d.at] += 1
            share = len(mine) / len(front)
            # distance field from under-manned front provinces, inside own territory
            towards, queue = {}, deque(sorted(p for p in front if count[p] < share))
            seen = set(queue)
            while queue:
                p = queue.popleft()
                for q in self.m.near[p]:
                    if q not in seen and self.control.get(q) == side:
                        seen.add(q)
                        towards[q] = p
                        queue.append(q)
            for d in mine:
                if d.wait:
                    d.wait -= 1
                    continue
                if id(d) in fighting or d.at not in towards:
                    continue
                if d.at in count:
                    if count[d.at] <= max(1.0, share):
                        continue
                    count[d.at] -= 1
                d.at = towards[d.at]
                d.wait = int(round(2 * self.m.cats.get(self.m.terrain[d.at], {"cost": 1})["cost"]))

    def run(self, days=120):
        while self.day < days:
            self.step()
            if self.held_vp() >= SURRENDER:
                return self.day
        return None
