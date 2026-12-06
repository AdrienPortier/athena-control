"""Every definition the world needs, read once from the installation."""
import os
import pickle
import re

import numpy as np

import gamedata as g
from clausewitz import parse_file, items, get, values

CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache")


def load(path):
    """Parsed file with its file-level @constants substituted."""
    block = parse_file(path)
    consts = {k: v for k, v in items(block) if k.startswith("@") and isinstance(v, str)}
    if not consts:
        return block

    def sub(b):
        return [(k, op, sub(v) if isinstance(v, list) else consts.get(v, v)) for k, op, v in b]

    return sub(block)


def each(*pattern):
    for f in g.files(*pattern):
        yield f, load(f)


def named(pattern, container=None):
    """name -> block for the blocks at top level, or inside every `container` block."""
    out = {}
    for _, root in each(*pattern):
        blocks = [root] if container is None else [v for _, v in items(root, container) if isinstance(v, list)]
        for block in blocks:
            for k, v in items(block):
                if isinstance(v, list) and not k.startswith("@"):
                    out[k] = v
    return out


class Content:
    def __init__(self):
        self.dlcs = g.installed_dlcs()
        self._countries()
        self._states()
        self._map()
        self._ideas()
        self._focuses()
        self._events()
        self._decisions()
        self.scripted_effects = named(("common", "scripted_effects", "*.txt"))
        self.scripted_triggers = named(("common", "scripted_triggers", "*.txt"))
        self.on_actions = {}
        for _, root in each("common", "on_actions", "*.txt"):
            for _, block in items(root, "on_actions"):
                for name, body in items(block):
                    if isinstance(body, list):
                        self.on_actions.setdefault(name, []).append(body)
        characters = named(("common", "characters", "*.txt"), "characters")
        self.characters = set(characters)
        group = {}
        for _, root in each("common", "ideologies", "*.txt"):
            for _, block in items(root, "ideologies"):
                for ideology, body in items(block):
                    group[ideology] = ideology
                    for kind, _ in items(get(body, "types", [])):
                        group[kind] = ideology
        self.leads = {}                       # character -> ideology groups it can lead for
        for name, body in characters.items():
            roles = [v for k, v in items(body, "country_leader")]
            roles += [v for _, inst in items(body, "instance") for _, v in items(inst, "country_leader")]
            groups = {group.get(get(r, "ideology"), get(r, "ideology")) for r in roles}
            if groups:
                self.leads[name] = groups
        self.dynamic_modifiers = named(("common", "dynamic_modifiers", "*.txt"))
        self.opinion_modifiers = named(("common", "opinion_modifiers", "*.txt"), "opinion_modifiers")
        self.technologies = named(("common", "technologies", "*.txt"), "technologies")
        self.buildings = named(("common", "buildings", "*.txt"), "buildings")
        self.game_rules = {}
        for _, root in each("common", "game_rules", "*.txt"):
            for name, body in items(root):
                if not isinstance(body, list):
                    continue
                default = get(body, "default", [])
                self.game_rules[name] = get(default, "name") if isinstance(default, list) else default
        self.plans = named(("common", "ai_strategy_plans", "*.txt"))
        self.strategies = named(("common", "ai_strategy", "*.txt"))
        self.ideology_rules = {}
        for _, root in each("common", "ideologies", "*.txt"):
            for _, block in items(root, "ideologies"):
                for ideology, body in items(block):
                    self.ideology_rules[ideology] = {k: v == "yes" for k, v in items(get(body, "rules", []))}
        self.defines = self._defines()

    # ------------------------------------------------------------------
    def _countries(self):
        self.tags = []
        for _, root in each("common", "country_tags", "*.txt"):
            if get(root, "dynamic_tags") == "yes":
                continue
            self.tags += [k for k, v in items(root) if isinstance(v, str) and len(k) == 3]
        self.history = {}
        for f, root in each("history", "countries", "*.txt"):
            self.history[os.path.basename(f)[:3]] = root

    def _states(self):
        self.state_history = {}
        for _, root in each("history", "states", "*.txt"):
            for _, block in items(root, "state"):
                self.state_history[int(get(block, "id"))] = block
        self.state_categories = g.state_categories()

    def _map(self):
        defs = {}
        with open(g.path("map", "definition.csv"), encoding="utf-8", errors="replace") as f:
            for line in f:
                c = line.rstrip("\n").split(";")
                if len(c) >= 8 and c[0].isdigit():
                    defs[int(c[0])] = (int(c[1]), int(c[2]), int(c[3]), c[4], c[5] == "true", c[6], int(c[7] or 0))
        self.provinces = defs
        self.state_of = {}
        for i, block in self.state_history.items():
            for p in values(get(block, "provinces", [])):
                self.state_of[int(p)] = i
        self.coastal_states = {self.state_of[p] for p, d in defs.items() if d[4] and d[3] == "land" and p in self.state_of}
        self.continents = values(get(load(g.path("map", "continent.txt")), "continents", []))
        self.state_continent = {}
        for p, d in defs.items():
            if p in self.state_of and d[3] == "land" and 0 < d[6] <= len(self.continents):
                self.state_continent.setdefault(self.state_of[p], self.continents[d[6] - 1])
        self.state_region = {}
        for _, root in each("map", "strategicregions", "*.txt"):
            for _, block in items(root, "strategic_region"):
                region = int(get(block, "id"))
                for p in values(get(block, "provinces", [])):
                    if int(p) in self.state_of:
                        self.state_region[self.state_of[int(p)]] = region
        self.state_neighbours = self._neighbours()

    def _neighbours(self):
        """States sharing a land border, from provinces.bmp and adjacencies.csv (cached)."""
        os.makedirs(CACHE, exist_ok=True)
        cached = os.path.join(CACHE, "neighbours.pickle")
        source = g.path("map", "provinces.bmp")
        if os.path.exists(cached) and os.path.getmtime(cached) > os.path.getmtime(source):
            with open(cached, "rb") as f:
                return pickle.load(f)
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        rgb = np.asarray(Image.open(source).convert("RGB"), dtype=np.int64)
        code = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
        table = np.zeros(1 << 24, dtype=np.int32)
        for p, d in self.provinces.items():
            if d[3] == "land":
                table[(d[0] << 16) | (d[1] << 8) | d[2]] = self.state_of.get(p, 0)
        state = table[code]
        out = {i: set() for i in self.state_history}
        for a, b in ((state[:, :-1], state[:, 1:]), (state[:-1, :], state[1:, :])):
            mask = (a != b) & (a > 0) & (b > 0)
            for x, y in set(zip(a[mask].tolist(), b[mask].tolist())):
                out[x].add(y)
                out[y].add(x)
        with open(g.path("map", "adjacencies.csv"), encoding="utf-8", errors="replace") as f:
            for line in f:
                c = line.split(";")
                if len(c) > 2 and c[0].isdigit() and c[1].isdigit():
                    x, y = self.state_of.get(int(c[0])), self.state_of.get(int(c[1]))
                    if x and y and x != y and c[2] != "impassable":
                        out[x].add(y)
                        out[y].add(x)
        with open(cached, "wb") as f:
            pickle.dump(out, f)
        return out

    def _ideas(self):
        self.ideas = {}
        self.law_slots = set()
        for _, root in each("common", "ideas", "*.txt"):
            for _, block in items(root, "ideas"):
                for slot, category in items(block):
                    if not isinstance(category, list):
                        continue
                    law = get(category, "law") == "yes"
                    if law:
                        self.law_slots.add(slot)
                    for name, body in items(category):
                        if isinstance(body, list):
                            self.ideas[name] = (slot, body)

    def _focuses(self):
        self.shared = {}
        self.trees = {}
        pending = []
        for f, root in each("common", "national_focus", "*.txt"):
            for k, v in items(root):
                if k in ("shared_focus", "joint_focus") and isinstance(v, list):
                    self.shared[get(v, "id")] = v
                elif k == "focus_tree":
                    focuses, refs = {}, []
                    for a, b in items(v):
                        if a == "focus" and isinstance(b, list):
                            focuses[get(b, "id")] = b
                        elif a == "shared_focus":
                            refs.append(b)
                    self.trees[get(v, "id")] = dict(select=get(v, "country", []), default=get(v, "default") == "yes",
                                                    focuses=focuses)
                    pending.append((get(v, "id"), refs))
        # a referenced shared focus brings every shared focus that depends on it
        children = {}
        for ident, body in self.shared.items():
            for _, pre in items(body, "prerequisite"):
                for _, parent in items(pre, "focus"):
                    children.setdefault(parent, []).append(ident)
        for tree, refs in pending:
            todo = list(refs)
            while todo:
                ident = todo.pop()
                focuses = self.trees[tree]["focuses"]
                if ident in self.shared and ident not in focuses:
                    focuses[ident] = self.shared[ident]
                    todo += children.get(ident, [])
        self.focus_index = {}
        for tree in self.trees.values():
            self.focus_index.update(tree["focuses"])

    def _events(self):
        self.events = {}
        for _, root in each("events", "*.txt"):
            for k, v in items(root):
                if k.endswith("_event") and isinstance(v, list) and get(v, "id"):
                    self.events[get(v, "id")] = (k, v)

    def _decisions(self):
        self.categories = named(("common", "decisions", "categories", "*.txt"))
        self.decisions = {}
        for _, root in each("common", "decisions", "*.txt"):
            for category, block in items(root):
                if isinstance(block, list):
                    for name, body in items(block):
                        if isinstance(body, list):
                            self.decisions[name] = (category, body)

    def _defines(self):
        """block -> name -> number, for the numeric constants of 00_defines.lua."""
        out, block = {}, None
        with open(g.path("common", "defines", "00_defines.lua"), encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.split("--")[0]
                m = re.match(r"\s*(N[A-Z][A-Za-z]+)\s*=\s*\{", line)
                if m:
                    block = out.setdefault(m.group(1), {})
                    continue
                m = re.match(r"\s*([A-Z][A-Z0-9_]+)\s*=\s*(-?[\d.]+)\s*,?\s*$", line)
                if m and block is not None:
                    block[m.group(1)] = float(m.group(2))
        return out


_CONTENT = None


def content():
    global _CONTENT
    if _CONTENT is None:
        _CONTENT = Content()
    return _CONTENT
