"""Video of one simulated world: the map beside Germany's state variables.

Run from sim/:  python -m hoi.dashboard [end date] [seed] [draw]
Add --mode historical|non_historical and --policy <search.json>, or --baseline for a diagnostic.
The saved recording supplies policy provenance in draw mode; --policy cannot replace it.
Records one frame a month in peace and one a day while Germany is at war into
output/tableau_<seed>.pickle, then writes output/tableau_<seed>.mp4. With `draw`, only the video is
redrawn from the recorded file. Everything shown comes from the state and the journal of the run.
"""
import collections
import contextlib
import datetime as dt
import glob
import math
import multiprocessing
import os
import pickle
import re
import shutil
import subprocess
import sys
import types

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from PIL import Image, ImageDraw

import gamedata as g
from clausewitz import get

from . import animate, focus as focuses, forces, fuel, industry
from .air import regions as air_regions
from .plots import EUROPE, INK, MUTED, OUTPUT, SURFACE, Follow, policy_caption, run_parser, validate_selection

W, H = 2400, 1080
SIDE, SIDE_WIDTH = 1928, 460      # the right column: focus, fuel, air superiority
AIR_AT, AIR_SCALE = (SIDE, 650), SIDE_WIDTH / (EUROPE[1] - EUROPE[0])
AIR_MINE, AIR_EVEN, AIR_THEIRS = (42, 120, 214), (216, 215, 210), (227, 73, 72)
MAP_SCALE = 1.2                   # the Europe window (1100 x 750) drawn at 1320 x 900: 57 % of the screen
MAP_AT = (8, 110)
INSET_AT, INSET_WIDTH = (998, 122), 320       # the Ethiopian war, over the Soviet interior (top right)
EAST_AFRICA = (550, 559, 844)                 # Eritrea, Somaliland, Jubaland: the Italian side of that war
GRID = "#e5e4e0"
SLOTS = ["#2a78d6", "#008300", "#e87ba4", "#eda100", "#1baf7a", "#eb6834", "#4a3aa7", "#e34948"]
ITEMS = {"infantry_equipment": "Équip. d'infanterie", "support_equipment": "Équip. de soutien",
         "artillery_equipment": "Artillerie", "anti_air_equipment": "DCA", "anti_tank_equipment": "Antichars",
         "rocket_artillery_equipment": "Lance-roquettes", "motorized_rocket_equipment": "Roquettes mot.",
         "motorized_equipment": "Camions", "mechanized_equipment": "Semi-chenillés", "train_equipment": "Trains",
         "light_tank_chassis": "Chars légers", "medium_tank_chassis": "Chars moyens", "heavy_tank_chassis": "Chars lourds",
         "small_plane_airframe": "Chasseurs", "small_plane_cas_airframe": "Appui au sol",
         "small_plane_naval_bomber_airframe": "Bombardiers navals", "medium_plane_airframe": "Bombardiers moy.",
         "large_plane_airframe": "Bombardiers strat.", "transport_plane_equipment": "Avions de transport"}
UNITS = {"Infanterie-Division": "Infanterie", "Panzer-Division": "Panzer", "Infanterie-Division (mot.)": "Motorisée",
         "Kavallerie-Brigade": "Cavalerie", "Gebirgs-Brigade": "Montagne"}
ORDER = ["infantry_equipment", "support_equipment", "artillery_equipment", "anti_air_equipment", "anti_tank_equipment",
         "rocket_artillery_equipment", "motorized_rocket_equipment", "motorized_equipment", "mechanized_equipment",
         "light_tank_chassis", "medium_tank_chassis", "heavy_tank_chassis",
         "small_plane_airframe", "small_plane_cas_airframe", "small_plane_naval_bomber_airframe",
         "medium_plane_airframe", "large_plane_airframe", "transport_plane_equipment", "train_equipment"]
EQUIP_SPRITES = {
    "infantry_equipment": ("GFX_GER_infantry_weapons_medium", "GFX_infantry_weapons_medium"),
    "support_equipment": ("GFX_tech_support_medium",),
    "artillery_equipment": ("GFX_GER_gw_artillery_medium", "GFX_gw_artillery_medium"),
    "anti_air_equipment": ("GFX_GER_interwar_antiair_medium", "GFX_interwar_antiair_medium"),
    "anti_tank_equipment": ("GFX_GER_interwar_antitank_medium", "GFX_interwar_antitank_medium"),
    "rocket_artillery_equipment": ("GFX_unit_rocket_artillery_brigade_icon_medium", "GFX_rocket_artillery_medium"),
    "motorized_rocket_equipment": ("GFX_unit_mot_rocket_artillery_brigade_icon_medium", "GFX_unit_rocket_artillery_brigade_icon_medium"),
    "motorized_equipment": ("GFX_GER_motorized_equipment_0_medium", "GFX_motorized_equipment_1_medium"),
    "mechanized_equipment": ("GFX_unit_mechanized_icon_medium",),
    "train_equipment": ("GFX_train_equipment_1_medium", "GFX_train_equipment_medium"),
    "light_tank_chassis": ("GFX_GER_basic_light_tank_chassis_medium", "GFX_basic_light_tank_chassis_medium"),
    "medium_tank_chassis": ("GFX_GER_basic_medium_tank_chassis_medium", "GFX_medium_tank_chassis_0_medium"),
    "heavy_tank_chassis": ("GFX_GER_basic_heavy_tank_chassis_medium", "GFX_heavy_tank_chassis_0_medium"),
    "small_plane_airframe": ("GFX_GER_fighter1_medium", "GFX_fighter1_medium", "GFX_small_plane_airframe_5_medium"),
    "small_plane_cas_airframe": ("GFX_GER_CAS1_medium", "GFX_CAS1_medium", "GFX_SOV_CAS1_medium"),
    "small_plane_naval_bomber_airframe": ("GFX_GER_naval_bomber1_medium", "GFX_naval_bomber1_medium", "GFX_SOV_naval_bomber1_medium"),
    "medium_plane_airframe": ("GFX_GER_tactical_bomber1_medium", "GFX_tactical_bomber1_medium", "GFX_SOV_tactical_bomber1_medium"),
    "large_plane_airframe": ("GFX_GER_strategic_bomber1_medium", "GFX_strategic_bomber1_medium", "GFX_SOV_strategic_bomber1_medium"),
    "transport_plane_equipment": ("GFX_transport_plane_equipment_medium", "GFX_early_transport_plane_medium"),
}
DEAD = [("GER", "Allemagne", "#666057"), ("POL", "Pologne", "#d6668b"), ("FRA", "France", "#3971e4"),
        ("ENG", "Royaume-Uni", "#c8385a"), ("ITA", "Italie", "#437f3f"), ("SOV", "URSS", "#7d0d18")]


_NAMES = {}


def localised(key):
    """The game's French name of a key (focus names), `$other$` references resolved."""
    if not _NAMES:
        line = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s+"(.*)"')
        for path in sorted(glob.glob(g.path("localisation", "french", "**", "*.yml"), recursive=True)):
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                for found in map(line.match, f):
                    if found:
                        _NAMES[found[1]] = found[2]
    text = _NAMES.get(key, key)
    for _ in range(3):
        text = re.sub(r"\$([A-Za-z0-9_.\-]+)\$", lambda m: _NAMES.get(m[1], m[1]), text)
    return text


def current_focus(w, c):
    """(French name, days done, days needed, icon) of the focus in progress, or None."""
    if c.focus is None:
        return None
    icon = get(focuses.body_of(w, c, c.focus) or [], "icon")
    return (localised(c.focus), c.focus_days, focuses.duration(w, c, c.focus),
            icon if isinstance(icon, str) else None)


def equipment_name(w, c, line):
    """What the line really builds: the variant's name, else the country's name for the model."""
    found = industry.line_design(w, c, line)
    model = line.get("model") or (found or {}).get("model")
    if model is None:
        return ""
    modules = line.get("modules")
    for name in reversed(list(c.variants)):
        v = c.variants[name]
        if v["model"] == model and not v["obsolete"] and (not modules or v["modules"] == modules):
            return localised(name)
    for key in (f"{c.original_tag}_{model}_short", f"{c.original_tag}_{model}", f"{model}_short", model):
        text = localised(key)
        if text != key:
            return text
    return model


_SPRITES = {}


def icon_picture(name):
    """The game's picture of a sprite (focus icons), or None."""
    if not _SPRITES:
        pair = re.compile(r'name\s*=\s*"([^"]+)"\s*[\r\n\s]*texture[fF]ile\s*=\s*"([^"]+)"')
        for path in glob.glob(g.path("interface", "*.gfx")):
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                _SPRITES.update(pair.findall(f.read()))
    found = _SPRITES.get(name)
    if not found:
        return None
    try:
        return Image.open(g.path(*[part for part in found.split("/") if part])).convert("RGBA")
    except (OSError, ValueError, NotImplementedError):
        return None


def equipment_icon(key):
    """Return the HOI4 game sprite (PIL RGBA Image) for an equipment archetype, or None."""
    for sp_name in EQUIP_SPRITES.get(key, (f"GFX_{key}_medium",)):
        pic = icon_picture(sp_name)
        if pic is not None:
            return pic
    return None


def state(w):
    """Germany's state variables today."""
    c = w.countries["GER"]
    lines, weighted = collections.Counter(), collections.Counter()
    models = collections.defaultdict(collections.Counter)
    for line in c.lines:
        models[line["item"]][equipment_name(w, c, line)] += line["factories"]
        lines[line["item"]] += line["factories"]
        weighted[line["item"]] += line["factories"] * line["efficiency"]
    done = [n for n, d in c.done.items() if d.year > 1935]
    raw_stock = dict(c.equipment + c.air)
    raw_deficit = forces.deficit(c)
    for d in getattr(c, "training", ()):
        tmpl = c.templates.get(d.get("template"))
        if tmpl:
            for item, need in tmpl["need"].items():
                missing = need - d.get("held", {}).get(item, 0.0)
                if missing > 0:
                    raw_deficit[item] += missing
    balance = {
        k: raw_stock.get(k, 0.0) - raw_deficit.get(k, 0.0)
        for k in set(raw_stock) | set(raw_deficit)
    }
    laws = {}
    for idea in c.ideas:
        slot = w.c.ideas.get(idea, (None,))[0]
        if slot == "economy":
            laws["economy"] = localised(idea)
        elif slot == "trade_laws":
            laws["trade"] = localised(idea)
        elif slot == "mobilization_laws":
            laws["manpower"] = localised(idea)
    return dict(focus=current_focus(w, c), last_focus=localised(max(done, key=c.done.get)) if done else None,
                laws=laws,
                civ=c.eco.get("civ", 0), mil=c.eco.get("mil", 0), dock=c.eco.get("dock", 0),
                consumer=c.eco.get("consumer", 0), lines=dict(lines),
                models={item: found.most_common(1)[0][0] for item, found in models.items()},
                stock=raw_stock, balance=balance, produced=dict(c.produced),
                efficiency={k: weighted[k] / n for k, n in lines.items() if n},
                efficiency_cap=industry.efficiency_cap(c.eco) if c.eco else 0.5,
                divs=dict(collections.Counter(d["template"] for d in c.divisions)), training=len(c.training),
                dead={tag: w.countries[tag].casualties for tag, _, _ in DEAD},
                fuel=fuel.stock(w, c), fuel_cap=fuel.capacity(w, c), fuel_burn=c.fuel_burn,
                fuel_gain=fuel.gain_per_day(w, c),
                at_sea={tag: sum(1 for d in w.countries[tag].divisions if d.get("sea")) for tag in ("GER", "ITA")})


def battles_state(w, tag="GER"):
    """Active ground battles involving `tag`: list of (province_id, ger_win_score_0_to_100, unit_summary)."""
    theatre = getattr(w, "theatre", None)
    if theatre is None or not w.enemies(tag):
        return []
    enemies = w.enemies(tag)
    ger_fighting = {}
    for d in w.countries[tag].divisions:
        if d.get("fighting") and d.get("province") is not None:
            p = d.get("step") or d["province"]
            ger_fighting.setdefault(p, []).append(d)
    if not ger_fighting:
        return []
    enemy_at = {}
    for e in enemies:
        for d in w.countries[e].divisions:
            p = d.get("province")
            if p in ger_fighting:
                enemy_at.setdefault(p, []).append(d)
    out = []
    for p, ours in ger_fighting.items():
        theirs = enemy_at.get(p)
        if not theirs:
            continue
        our_p = sum(d.get("org", 0.5) * d.get("str", 0.5) for d in ours)
        their_p = sum(d.get("org", 0.5) * d.get("str", 0.5) for d in theirs)
        score = int(round(100.0 * our_p / max(1e-6, our_p + their_p)))
        n_arm = sum(1 for d in ours if any(tok in d.get("template", "").lower() for tok in ("panzer", "tank", "armor")))
        utype = f"{n_arm} Pz/{len(ours)} div" if n_arm else f"{len(ours)} inf"
        out.append((p, max(1, min(99, score)), utype))
    return out


def armor_positions(w):
    """province -> (tag, armor_div_count) for provinces containing armored/panzer divisions."""
    out = {}
    for tag, c in w.countries.items():
        for d in c.divisions:
            p = d.get("province")
            if p is None or d.get("sea"):
                continue
            tpl = d.get("template", "").lower()
            if any(tok in tpl for tok in ("panzer", "tank", "armor")):
                cur = out.get(p)
                out[p] = (tag, (cur[1] if cur and cur[0] == tag else 0) + 1)
    return out


def naval_state(w, tag="GER"):
    """Naval summary & cumulative enemy losses for map sink markers and combat log."""
    from . import navy
    st = navy.state(w)
    enemies = w.enemies(tag)
    ger_surf, ger_sub = navy.power(w.countries[tag].fleet, w, w.countries[tag])
    foe_sunk = sum(float(st["sunk"].get(e, 0.0)) for e in enemies)
    foe_convoys = sum(float(st["sunk_convoys"].get(e, 0.0)) for e in enemies)
    ger_sunk = float(st["sunk"].get(tag, 0.0))
    zones = list(st.get("master", {}).keys())
    return dict(
        surf=float(ger_surf), subs=float(ger_sub),
        foe_sunk=foe_sunk, foe_convoys=foe_convoys, ger_sunk=ger_sunk,
        zones=zones[:4],
    )


def enemy_intel_state(w, tag="GER"):
    """Fog-of-war enemy estimates strictly from `view.snapshot(w, tag)` plus public war losses."""
    from . import navy, view
    snap = view.snapshot(w, tag)
    enemies = sorted(w.enemies(tag))
    majors = ("ENG", "SOV", "FRA", "USA", "POL")
    targets = sorted(enemies, key=lambda t: (majors.index(t) if t in majors else 99, t))[:3]
    if not targets:
        targets = [t for t in ("FRA", "POL", "SOV") if t in snap["countries"] and not snap["countries"][t]["capitulated"]][:3]
    nst = navy.state(w)
    my_divs = int(snap["me"]["divisions"])
    rows = []
    tot_lo = tot_hi = 0.0
    known_any = False
    for t in targets:
        info = snap["countries"].get(t)
        if not info or info["capitulated"]:
            continue
        divs = info["divisions"]
        ships = info["ships"]
        if divs is not None:
            tot_lo += divs[0]
            tot_hi += divs[1]
            known_any = True
        rows.append(dict(
            tag=t,
            divs=(round(divs[0]), round(divs[1])) if divs is not None else None,
            ships=(round(ships[0]), round(ships[1])) if ships is not None else None,
            army_intel=round(100 * info["intel"]["army"]),
            navy_intel=round(100 * info["intel"]["navy"]),
            casualties_k=round(w.countries[t].casualties / 1000.0, 1),
            ships_lost=round(float(nst["sunk"].get(t, 0.0)), 1),
        ))
    rel_div = (round(my_divs / max(1.0, tot_hi), 2), round(my_divs / max(1.0, tot_lo), 2)) if known_any and tot_hi > 0 else None
    return dict(at_war=bool(enemies), my_divs=my_divs, rel_div=rel_div, enemies=rows)


def air_state(w):
    """Aircraft, losses, support in battles, weight of enemy superiority on the front, share per region."""
    theatre = w.theatre
    air = theatre.air
    enemies = w.enemies("GER")
    camps = dict(ger=["GER"], foes=sorted(enemies))
    weight = {}
    for camp, tags in camps.items():
        found = []
        for tag in tags:
            others = w.enemies(tag)
            for d in w.countries[tag].divisions:
                p = d["province"]
                if p is None or not any(theatre.ctrl.get(n) in others for n in theatre.geo.near.get(p, ())):
                    continue
                found.append(air.pressure(tag, p, theatre.stats(w.countries[tag], d["template"])["air_attack"]))
        weight[camp] = sum(found) / len(found) if found else 0.0
    share = {r: (1 - air.advantage("GER", r)) / 2 for r, side in air.superiority.items()
             if enemies and sum(side.values()) >= 1 and any(t == "GER" or t in enemies for t in side)}
    return dict(stock=sum(w.countries["GER"].air.values()), lost=air.lost["GER"],
                foes_lost=sum(air.lost[t] for t in camps["foes"]), bombed=air.bombed["GER"],
                supported={c: sum(air.supported[t] for t in tags) for c, tags in camps.items()},
                flown={c: sum(air.flown[t] for t in tags) for c, tags in camps.items()},
                weight=weight, share=share)


def record(end, seed, path, *, baseline=False, historical=True, policy_path=None, stop_on_majors_defeated=True,
           war_stride=1):
    validate_selection(baseline, policy_path)
    follow = Follow(seed, historical=historical, baseline=baseline, policy_path=policy_path)
    w, geo = follow.w, follow.engine.theatre.geo
    theatre = east_africa(w, geo)
    frames, last = [], None
    while w.date < end:
        follow.engine.day()
        war = bool(w.enemies("GER"))
        majors_down = (
            stop_on_majors_defeated
            and all(w.countries[t].capitulated or not w.exists(t) for t in ("ENG", "SOV"))
            and all(w.countries[e].capitulated or not w.is_major(e) for e in w.enemies("GER"))
        )
        war_tick = war and (last is None or (w.date - last).days >= max(1, int(war_stride)))
        if last is None or war_tick or w.date.day == 1 or majors_down:
            follow.snapshot()
            now = state(w)
            now["air"] = air_state(w)
            now["battles"] = battles_state(w, "GER")
            now["armor"] = armor_positions(w)
            now["navy"] = naval_state(w, "GER")
            now["enemy_intel"] = enemy_intel_state(w, "GER")
            now["ethiopia"] = w.at_war("ITA", "ETH") and dict(
                ITA=w.countries["ITA"].casualties, ETH=w.countries["ETH"].casualties)
            frames.append(follow.maps.pop() + (animate.sides(w), now))
            last = w.date
            if w.date.day == 1 and w.date.month == 1:
                print(w.date, flush=True)
        if majors_down:
            break
    names = animate.french_names()
    factions = {f.id: next((animate.FACTION_NAMES[kind] for tag, kind in
                            (("GER", "axis"), ("ENG", "allies"), ("SOV", "comintern")) if tag in f.members),
                           "faction de " + names.get(f.leader, f.leader)) for f in w.factions.values()}
    events = [(r[0], animate.EVENTS[r[3]].format(names.get(r[1], r[1]), factions.get(r[4], names.get(r[4], r[4]))))
              for r in w.journal.rows if r[3] in animate.EVENTS]
    # what the painter needs, so the video can be redrawn without running the world again
    data = dict(frames=frames, events=events, end=end, policy=follow.policy_info,
                aliases={t: (c.cosmetic or c.original_tag, c.government)
                         for t, c in w.countries.items() if c.original_tag != t},
                region_of={p: r for r, ps in air_regions().items() for p in ps}, provinces=dict(w.c.provinces), land=set(geo.land),
                centre=dict(geo.centre), journal=list(w.journal.rows), ethiopia=theatre,
                regions={r: (float(x), float(y)) for r, (x, y) in follow.engine.theatre.air.centre.items()})
    with open(path, "wb") as f:
        pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
    return data


def east_africa(w, geo):
    """Land provinces of the Ethiopian theatre, read at the start of the game."""
    states = {i for i in w.owned["ETH"]} | set(EAST_AFRICA)
    return [p for i in states for p in w.states[i].provinces if p in geo.land]


def aliases(painter, made):
    """Give the countries founded during the game (Vichy...) the name and colour of what they are."""
    with open(g.path("common", "countries", "cosmetic.txt"), encoding="utf-8-sig") as f:
        text = f.read()
    for tag, (like, government) in made.items():
        key = f"{like}_{government}"
        painter.names[tag] = localised(key) if localised(key) != key else localised(like)
        found = re.search(r"^%s = \{\s*color = rgb\s*\{\s*(\d+)\s+(\d+)\s+(\d+)" % like, text, re.M)
        if found:
            painter.colours[tag] = tuple(map(int, found.groups()))
        elif like in painter.colours:
            painter.colours[tag] = painter.colours[like]


def readable(text):
    """Names the game computes while playing (`[GER.GetTheUSSRName]`), written out."""
    text = re.sub(r"\[[^\]]*USSR[^\]]*\]", "l'URSS", text)
    return re.sub(r"\[([A-Z]{3})\.[^\]]*\]", lambda m: localised(m[1]), text)


def number(value):
    return f"{value:,.0f}".replace(",", " ")


class Board:
    def __init__(self, data):
        animate.VIEWS["tableau"] = (EUROPE, MAP_SCALE)
        world = types.SimpleNamespace(c=types.SimpleNamespace(provinces=data["provinces"]))
        geo = types.SimpleNamespace(land=data["land"], centre=data["centre"])
        self.painter = animate.Painter(world, geo, "tableau")
        xs, ys = zip(*(data["centre"][p] for p in data["ethiopia"]))
        left, right, top, bottom = int(min(xs)) - 12, int(max(xs)) + 12, int(min(ys)) - 12, int(max(ys)) + 12
        animate.VIEWS["ethiopie"] = ((left, right, top, bottom), INSET_WIDTH / (right - left))
        self.inset = animate.Painter(world, geo, "ethiopie")
        self.inset.view = "front"                              # counters with their number
        self.inset_theatre = set(data["ethiopia"])
        self.icons = {}
        animate.VIEWS["air"] = (EUROPE, AIR_SCALE)
        self.sky = animate.Painter(world, geo, "air")
        animate.VIEWS["mini_world"] = ((0, 5632, 0, 2048), 296 / 5632)
        self.world_map = animate.Painter(world, geo, "mini_world")
        table = np.zeros(self.sky.ids[-1] + 1, dtype=np.int32)
        for p in self.sky.ids:
            table[p] = data["region_of"].get(p, 0)
        self.sky_region = table[self.sky.prov]                  # strategic region of every pixel
        for painter in (self.painter, self.inset, self.world_map):
            aliases(painter, data.get("aliases", {}))
        self.data = data
        frames = data["frames"]
        states = [f[4] for f in frames]
        self.dates = [f[0] for f in frames]
        self.states = states
        # fixed categories, order and scales for the whole video
        made = {k for s in states for k, n in s["lines"].items() if n}
        self.items = sorted(made, key=lambda k: (ORDER.index(k) if k in ORDER else len(ORDER), k))
        self.rates = {k: [0.0] for k in self.items}          # pieces delivered per day between two records
        for i in range(1, len(frames)):
            days = (self.dates[i] - self.dates[i - 1]).days or 1
            for k in self.items:
                j, span = i - 1, days
                least = 30 if "airframe" in k else 7        # few pieces a day: average over some days at least
                while j and span < least:
                    j -= 1
                    span = (self.dates[i] - self.dates[j]).days
                self.rates[k].append((states[i]["produced"].get(k, 0) - states[j]["produced"].get(k, 0)) / span)
        self.units = sorted({k for s in states for k in s["divs"]},
                            key=lambda k: -max(s["divs"].get(k, 0) for s in states))[:7]
        self.unit_max = max(1, max(s["divs"].get(k, 0) for s in states for k in self.units))
        self.factory_max = 1.2 * max(max(s["civ"], s["mil"], s["dock"]) for s in states)
        self.dead_max = 1.08 * max(1, max(v for s in states for v in s["dead"].values())) / 1000
    def frame(self, i):
        date, ctrl, troops, who, s = self.data["frames"][i]
        fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=SURFACE)

        def text(x, y, string, size=11, colour=INK, **kw):           # pixels from the top left
            fig.text(x / W, 1 - y / H, string, fontsize=size, color=colour, va="baseline", **kw)

        def box(x, y, width, height, title):
            ax = fig.add_axes([x / W, 1 - (y + height) / H, width / W, height / H])
            ax.set_facecolor(SURFACE)
            ax.set_title(title, loc="left", fontsize=12, color=INK, fontweight="bold")
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.spines["bottom"].set_color(GRID)
            ax.tick_params(colors=MUTED, length=0, labelsize=9)
            return ax

        text(14, 46, f"Allemagne — {date:%d/%m/%Y}", 22, fontweight="bold")
        pol_info = self.data.get("policy") or {}
        mode_lbl = "Historique" if pol_info.get("mode", "historical") == "historical" else "Non historique"
        text(14, 74, "Athena · Alpha test", 9.5, MUTED, fontweight="bold")
        text(14, 94, f"Mode : {mode_lbl}", 8.5, MUTED)
        tiles = [("Usines civiles", number(s["civ"]), f"dont {s['consumer']} biens de conso."),
                 ("Usines militaires", number(s["mil"]), f"{sum(s['lines'].values())} sur une ligne"),
                 ("Chantiers navals", number(s["dock"]), ""),
                 ("Divisions", number(sum(s["divs"].values())), f"{s['training']} en formation"),
                 ("Morts", number(s["dead"]["GER"] / 1000) + " k", "cumul Allemagne"),
                 ("Avions", number(s["air"]["stock"]),
                  f"{number(s['air']['lost'])} perdus · ennemis : {number(s['air']['foes_lost'])}")]
        for n, (label, value, note) in enumerate(tiles):
            x = 500 + n * 202
            text(x, 28, label, 11, MUTED)
            text(x, 66, value, 26, fontweight="bold")
            text(x, 87, note, 9, MUTED)

        dates = self.dates[:i + 1]

        def years(ax, high):
            ax.set_xlim(self.dates[0], self.data["end"])
            ax.xaxis.set_major_locator(mdates.YearLocator())
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
            ax.set_ylim(0, high)
            ax.grid(axis="y", color=GRID)
            ax.set_axisbelow(True)

        # production lines, one row per item, as in the game
        text(1342, 128, "Production", 13, fontweight="bold")
        text(1342, 722, "Efficacité : vert = acquise, rouge = encore à gagner", 9, MUTED)
        for x, label in ((1488, "usines"), (1545, "pièces par jour"), (1730, "produit au total"), (1835, "bilan (+/−)")):
            text(x, 128, label, 9, MUTED)
        # production lines: show ONLY actively produced items at frame i, with game icons & net balance
        active_items = [k for k in self.items if s["lines"].get(k, 0) > 0]
        if not active_items:
            active_items = self.items[:8]
        row = min(74, 570 // max(1, len(active_items)))
        cap = s["efficiency_cap"]
        full = max(1.0, max(x["efficiency_cap"] for x in self.states))        # what the whole bar stands for

        def bar(x, y, width, height, colour):                                # pixels from the top left
            fig.add_artist(Rectangle((x / W, 1 - (y + height) / H), width / W, height / H, color=colour, lw=0,
                                     transform=fig.transFigure))
        for n, key in enumerate(active_items):
            top = 142 + n * row
            used = s["lines"].get(key, 0)
            colour = SLOTS[n % len(SLOTS)]
            fig.add_artist(Line2D([1342 / W, 1912 / W], [1 - top / H] * 2, color=GRID, lw=1))
            if key not in self.icons:
                self.icons[key] = equipment_icon(key)
            pic = self.icons[key]
            x_txt = 1342
            if pic is not None:
                iw, ih = 46, min(32, max(20, row - 18))
                ax_ic = fig.add_axes([1342 / W, 1 - (top + 6 + ih) / H, iw / W, ih / H])
                ax_ic.imshow(pic)
                ax_ic.axis("off")
                x_txt = 1394
            model = s["models"].get(key, "")
            bar_w = 1474 - x_txt
            text(x_txt, top + 13, ITEMS.get(key, key), 8.2, MUTED)
            max_ch = 16 if x_txt > 1342 else 22
            text(x_txt, top + 26, model if len(model) <= max_ch else model[:max_ch - 1] + "…", 8.8 if len(model) <= 13 else 7.4, INK,
                 fontweight="bold")
            now_eff = s["efficiency"].get(key, 0.0)
            bar(x_txt, top + 34, bar_w, 9, "#d9d8d3")                         # beyond the cap: not reachable yet
            bar(x_txt, top + 34, bar_w * cap / full, 9, "#d03b3b")            # still to be gained
            bar(x_txt, top + 34, bar_w * min(now_eff, cap) / full, 9, "#2e9e4f")
            bar(x_txt + bar_w * cap / full - 1, top + 31, 2, 15, INK)         # the cap
            if row >= 52:
                text(x_txt, top + 56, f"{100 * now_eff:.0f} % / max {100 * cap:.0f} %", 8.0, MUTED)
            text(1524, top + min(43, row * 0.65), str(used), 18 if row >= 52 else 14, INK, fontweight="bold", ha="right")
            ax = fig.add_axes([1545 / W, 1 - (top + row - 7) / H, 170 / W, (row - 14) / H])
            ax.axis("off")
            ax.fill_between(dates, self.rates[key][:i + 1], color=colour, alpha=0.25, lw=0)
            ax.plot(dates, self.rates[key][:i + 1], color=colour, lw=1.6)
            ax.set_xlim(self.dates[0], self.data["end"])
            top_rate = max(1e-9, max(self.rates[key][:i + 1]))
            ax.set_ylim(0, 1.1 * top_rate)
            now = self.rates[key][i]
            text(1545, top + 13, f"{now:.2f}" if now < 1 else f"{now:.1f}" if now < 10 else number(now), 8.5, INK)
            y_val = top + min(40, row * 0.62)
            text(1790, y_val, number(s["produced"].get(key, 0)), 10.5, ha="right")
            bal = s.get("balance", s["stock"]).get(key, 0.0)
            if bal > 0.5:
                bal_txt, bal_col = f"+{number(bal)}", "#2e9e4f"
            elif bal < -0.5:
                bal_txt, bal_col = f"-{number(-bal)}", "#d03b3b"
            else:
                bal_txt, bal_col = "0", MUTED
            text(1900, y_val, bal_txt, 10.5, bal_col, fontweight="bold", ha="right")

        ax = box(1378, 755, 325, 116, "Usines")
        for key, label, colour in (("civ", "civiles", SLOTS[0]), ("mil", "militaires", SLOTS[5]),
                                   ("dock", "navales", SLOTS[4])):
            ax.plot(dates, [x[key] for x in self.states[:i + 1]], color=colour, lw=2, label=label)
        fac_high = max(10.0, max(max(x["civ"], x["mil"], x["dock"]) for x in self.states[:i + 1])) * 1.15
        years(ax, fac_high)
        ax.legend(frameon=False, fontsize=8, loc="upper left", ncol=3)

        ax = box(1792, 755, 85, 116, "")
        ax.set_title("Divisions par type", loc="right", fontsize=12, color=INK, fontweight="bold")
        counts = [s["divs"].get(k, 0) for k in self.units]
        ax.barh([UNITS.get(k, k) for k in self.units], counts, color=SLOTS[6], height=0.65)
        ax.invert_yaxis()
        ax.set_xticks([])
        u_max = max(5.0, max((max(x["divs"].values(), default=0) for x in self.states[:i + 1]), default=5))
        ax.set_xlim(0, u_max * 1.35)
        for y, v in enumerate(counts):
            ax.text(v + u_max * 0.04, y, number(v), va="center", fontsize=9, color=INK)

        fig.add_artist(Line2D([(SIDE - 10) / W] * 2, [1 - 10 / H, 1 - 1070 / H], color=GRID, lw=1.5))

        # national focus in progress, framed as in the game
        fig.add_artist(Rectangle(((SIDE - 4) / W, 1 - 146 / H), (SIDE_WIDTH + 8) / W, 138 / H, fill=False,
                                 edgecolor=INK, lw=1.4, transform=fig.transFigure))
        bar(SIDE - 4, 8, SIDE_WIDTH + 8, 28, "#2b2b27")
        text(SIDE + SIDE_WIDTH / 2, 28, "PRIORITÉ NATIONALE", 12, "#f2e6bf", fontweight="bold", ha="center")
        inside = SIDE + 92
        if s["focus"]:
            label, done, need, _ = s["focus"]
            label = readable(label)
            left = max(0, int(np.ceil(need - done)))
            text(inside, 60, label if len(label) <= 38 else label[:37] + "…", 11.5, fontweight="bold")
            width = SIDE + SIDE_WIDTH - 6 - inside
            share = min(1.0, done / need)
            bar(inside, 72, width, 20, "#d9d8d3")
            bar(inside, 72, width * share, 20, "#2e9e4f")
            text(inside + width / 2, 87, f"{100 * share:.0f} %", 9.5, fontweight="bold", ha="center")
            s_ = "s" if left > 1 else ""
            text(inside, 112, f"{left} jour{s_} restant{s_} sur {need:.0f} · fin le "
                 f"{date + dt.timedelta(days=left):%d/%m/%Y}", 10)
        else:
            text(inside, 80, "aucune", 12, MUTED)
        if s["last_focus"]:
            text(inside, 136, f"Précédente : {readable(s['last_focus'])}"[:60], 8.5, MUTED)

        # political laws panel (economy, trade, conscription)
        laws = s.get("laws") or {}
        fig.add_artist(Rectangle((SIDE / W, 1 - 210 / H), SIDE_WIDTH / W, 56 / H,
                                 facecolor="#f4f3ee", edgecolor=GRID, lw=1.0, transform=fig.transFigure))
        text(SIDE + 8, 170, "Politique & Lois", 10.5, INK, fontweight="bold")
        law_eco = (laws.get("economy") or "—")[:24]
        law_trd = (laws.get("trade") or "—")[:24]
        law_man = (laws.get("manpower") or "—")[:36]
        text(SIDE + 8, 187, f"Éco : {law_eco}", 8.5, INK)
        text(SIDE + 228, 187, f"Comm. : {law_trd}", 8.5, INK)
        text(SIDE + 8, 203, f"Conscription : {law_man}", 8.5, MUTED)

        # fuel: stock against capacity, and what the reserve gains or loses a day
        net = s["fuel_gain"] - s["fuel_burn"]
        full_tank = s["fuel"] >= s["fuel_cap"] - 1 and net > 0
        share = s["fuel"] / s["fuel_cap"] if s["fuel_cap"] else 0.0
        text(SIDE, 232, "Carburant", 12.5, fontweight="bold")
        text(SIDE + SIDE_WIDTH, 232, f"{number(s['fuel'] / 1000)} k / {number(s['fuel_cap'] / 1000)} k  "
             f"({100 * share:.0f} %)", 10, ha="right")
        bar(SIDE, 242, SIDE_WIDTH, 16, "#d9d8d3")
        bar(SIDE, 242, SIDE_WIDTH * min(1.0, share), 16, "#2e9e4f" if share > 0.25 else "#d03b3b")
        sign = "+" if net >= 0 else "−"
        text(SIDE, 286, f"{sign}{number(abs(net))} / jour", 20, "#1f7a3d" if net >= 0 else "#b02a2a",
             fontweight="bold")
        note = ("réserve pleine" if full_tank else
                "la réserve augmente" if net > 0 else
                "réserve vide" if s["fuel"] < 1 else
                f"vide dans {number(s['fuel'] / -net)} j" if net < 0 else "à l'équilibre")
        text(SIDE + SIDE_WIDTH, 286, note, 9, INK, ha="right")
        text(SIDE, 304, f"entrées +{number(s['fuel_gain'])}/j · conso −{number(s['fuel_burn'])}/j",
             9.2, MUTED)
        ax = box(SIDE + 40, 326, SIDE_WIDTH - 42, 68, "")
        ax.set_title("Réserve carburant (milliers)", loc="left", fontsize=9.0, color=INK)
        ax.fill_between(dates, [x["fuel"] / 1000 for x in self.states[:i + 1]], color=SLOTS[4], alpha=0.25, lw=0)
        ax.plot(dates, [x["fuel"] / 1000 for x in self.states[:i + 1]], color=SLOTS[4], lw=1.8)
        years(ax, max(10.0, 1.1 * max(x["fuel_cap"] for x in self.states[:i + 1]) / 1000))

        # Compact combat log panel (land, air, naval) replacing the redundant 2nd fuel plot
        fig.add_artist(Rectangle((SIDE / W, 1 - 608 / H), SIDE_WIDTH / W, 194 / H,
                                 facecolor="#f4f3ee", edgecolor=GRID, lw=1.0, transform=fig.transFigure))
        text(SIDE + 8, 432, "Journal de combat", 11.5, INK, fontweight="bold")
        nv = s.get("navy") or {}
        if nv:
            text(SIDE + SIDE_WIDTH - 8, 432,
                 f"Flotte : {number(nv.get('surf', 0))} surf · {nv.get('subs', 0):.0f} U-boot",
                 8.5, MUTED, ha="right")
        log_lines = self._combat_log(i)
        for k_idx, (col_c, txt_c) in enumerate(log_lines[:7]):
            text(SIDE + 10, 456 + k_idx * 21, txt_c[:66], 8.8, col_c)

        text(SIDE, 632, "Supériorité aérienne par région", 13, fontweight="bold")
        legend = AIR_AT[1] + self.sky.size[1] + 26
        for n, (colour, label) in enumerate((("#2a78d6", "Allemagne"), ("#d8d7d2", "disputée"),
                                             ("#e34948", "ennemis"), ("#f1f0ec", "pas d'avions"))):
            bar(SIDE + n * 118, legend - 11, 13, 13, colour)
            text(SIDE + n * 118 + 19, legend, label, 9.5)
        text(SIDE, legend + 22, "Le chiffre est la part allemande de la supériorité dans la région.", 9, MUTED)

        ax = box(1378, 925, 527, 123, "Morts cumulés (milliers)")
        for tag, label, colour in DEAD:
            ax.plot(dates, [x["dead"][tag] / 1000 for x in self.states[:i + 1]], color=colour, lw=2, label=label)
        dead_high = max(10.0, max(max(x["dead"].values()) for x in self.states[:i + 1]) / 1000 * 1.15)
        years(ax, dead_high)
        ax.legend(frameon=False, fontsize=8, loc="upper left", ncol=3)

        camp, members, war = who
        name = self.painter.name

        def listed(names, limit):
            if not names:
                return "aucun"
            return ", ".join(names[:limit]) + (f" et {len(names) - limit} autres" if len(names) > limit else "")

        def of(kind):
            return [name(t, gov) + (" (satellite)" if subject else "")
                    for t, gov, subject, gone in sorted(members[kind], key=lambda m: (m[2], m[3], m[0] != "ITA"))
                    if not gone]

        majors = ["FRA", "ENG", "SOV", "POL", "USA", "ITA"]
        enemies = sorted(war, key=lambda e: majors.index(e[0]) if e[0] in majors else len(majors))
        text(14, 1030, f"Axe, avec l'Allemagne : {listed(of('axis'), 4)}", 11)
        text(14, 1051, f"En guerre contre l'Allemagne : {listed([name(t, gov) for t, gov in enemies], 3)}", 11)
        past = [e for e in self.data["events"] if e[0] <= date and
                ("rejoint" not in e[1] or e[1].rsplit(": ", 1)[-1] in animate.FACTION_NAMES.values())][-2:]
        a = s["air"]
        text(SIDE, 1038, f"Batailles au sol appuyées (jours) : Allemagne {number(a['supported']['ger'])}, "
             f"ennemis {number(a['supported']['foes'])}", 9.5)
        text(SIDE, 1058, f"Malus de supériorité adverse au front : Allemagne {100 * a['weight']['ger']:.0f} %, "
             f"ennemis {100 * a['weight']['foes']:.0f} %", 9.5)
        text(14, 1072, "    ·    ".join(f"{when:%d/%m/%Y}  {what}" for when, what in past), 10.5, MUTED)

        fig.canvas.draw()
        picture = Image.frombuffer("RGBA", (W, H), fig.canvas.buffer_rgba()).convert("RGB")
        plt.close(fig)
        picture.paste(self.painter.map(ctrl), MAP_AT)
        layer = Image.new("RGB", self.painter.size)
        layer.paste(picture.crop((MAP_AT[0], MAP_AT[1], MAP_AT[0] + layer.width, MAP_AT[1] + layer.height)))
        self.painter.counters(ImageDraw.Draw(layer), troops, 0)      # drawn apart: no spill past the map
        if s.get("armor"):
            self.draw_armor(ImageDraw.Draw(layer), s["armor"])
        if s.get("battles"):
            self.draw_battles(ImageDraw.Draw(layer), s["battles"])
        self.draw_naval_hits(ImageDraw.Draw(layer), i)
        picture.paste(layer, MAP_AT)
        picture.paste(self.air_map(ctrl, s["air"]["share"]), AIR_AT)
        if s["focus"] and s["focus"][3]:
            icon = self.icon(s["focus"][3])
            if icon:
                picture.paste(icon, (SIDE + 42 - icon.width // 2, 90 - icon.height // 2), icon)
        if s["ethiopia"]:
            self.draw_inset(picture, ctrl, troops, s["ethiopia"], s["at_sea"]["ITA"])
        # World minimap inset in bottom-left Atlantic corner (does not cover Europe)
        wmap = self.world_map.map(ctrl)
        wx, wy = MAP_AT[0] + 10, MAP_AT[1] + self.painter.size[1] - wmap.height - 26
        draw_p = ImageDraw.Draw(picture)
        draw_p.rectangle((wx - 3, wy - 18, wx + wmap.width + 3, wy + wmap.height + 3),
                         fill=(248, 247, 243), outline=(50, 50, 46), width=2)
        draw_p.text((wx + 4, wy - 15), "Carte du monde", fill=(30, 30, 28))
        picture.paste(wmap, (wx, wy))
        return picture

    def _combat_log(self, i):
        """Stabilized combat log (refreshed every 20 frames ~1s on screen so text stays readable)."""
        out = []
        win = 20
        snap_i = (i // win) * win
        prev_i = max(0, snap_i - win)
        s = self.states[snap_i]
        # 1. Active land battles at snapshot
        battles = s.get("battles") or []
        if battles:
            wins = sum(1 for b in battles if b[1] >= 55)
            losses = sum(1 for b in battles if b[1] < 45)
            col = "#1f7a3d" if wins >= losses else "#b02a2a"
            sample = ", ".join(f"{b[2]} ({b[1]}%)" for b in sorted(battles, key=lambda x: -x[1])[:2])
            out.append((col, f"[Terre] {len(battles)} combats ({wins}G/{losses}P) : {sample}"))
        # 2. Air war delta over the 20-frame window
        a = s.get("air") or {}
        if snap_i > 0 and (a.get("lost", 0) or a.get("foes_lost", 0)):
            prev_a = self.states[prev_i].get("air") or {}
            dl = max(0.0, a.get("lost", 0.0) - prev_a.get("lost", 0.0))
            df = max(0.0, a.get("foes_lost", 0.0) - prev_a.get("foes_lost", 0.0))
            if dl >= 1 or df >= 1:
                col = "#1f7a3d" if df >= dl else "#b02a2a"
                verdict = "Gagné" if df >= dl else "Difficile"
                out.append((col, f"[Air · {verdict}] abattus +{df:.0f} ennemis / −{dl:.0f} GER"))
        # 3. Naval sinkings delta over the 20-frame window
        nv = s.get("navy") or {}
        if snap_i > 0 and nv:
            prev_nv = self.states[prev_i].get("navy") or {}
            ds = max(0.0, nv.get("foe_sunk", 0.0) - prev_nv.get("foe_sunk", 0.0))
            dc = max(0.0, nv.get("foe_convoys", 0.0) - prev_nv.get("foe_convoys", 0.0))
            dg = max(0.0, nv.get("ger_sunk", 0.0) - prev_nv.get("ger_sunk", 0.0))
            if ds >= 0.5 or dc >= 1.0 or dg >= 0.5:
                col = "#1f7a3d" if (ds + dc * 0.2) >= dg else "#b02a2a"
                out.append((col, f"[Mer] coulés : {ds:.1f} nav. · {dc:.0f} conv. (pertes GER {dg:.1f})"))
        # 3b. Fog-of-war enemy intelligence estimates (strictly via view.snapshot)
        ei = s.get("enemy_intel") or {}
        if ei and ei.get("enemies"):
            rel = ei.get("rel_div")
            rel_s = f"ratio div {rel[0]:.2f}–{rel[1]:.2f}×" if rel else "ratio div ?"
            out.append((INK, f"[Rens. brouillard] {rel_s}"))
            for r in ei["enemies"][:2]:
                d_s = f"{r['divs'][0]}–{r['divs'][1]} div" if r["divs"] else f"? div ({r['army_intel']}%)"
                n_s = f"{r['ships'][0]}–{r['ships'][1]} nav" if r["ships"] else f"? nav"
                out.append((MUTED, f"  {r['tag']} : {d_s} · {n_s} · pertes {r['casualties_k']:.0f}k / {r['ships_lost']:.0f} nav"))
        # 4. Recent major events (capitulations / war declarations)
        date = self.dates[i]
        recent = [e for e in self.data["events"] if e[0] <= date][-4:]
        for when, what in reversed(recent):
            col = "#1f7a3d" if "capitule devant Allemagne" in what else ("#b02a2a" if "Allemagne capitule" in what else INK)
            out.append((col, f"{when:%d/%m/%y} · {what}"))
        if not out:
            out.append((MUTED, "Aucun engagement majeur enregistré."))
        return out

    def draw_armor(self, draw, armor):
        """Mark provinces containing armored/panzer divisions with a distinct gold diamond badge."""
        left, right, top, bottom = self.painter.window
        scale = self.painter.scale
        centre = self.data["centre"]
        for p, (tag, cnt) in armor.items():
            if p not in centre or cnt <= 0:
                continue
            cx, cy = centre[p]
            if not (left < cx < right and top < cy < bottom):
                continue
            x, y = (cx - left) * scale + 10, (cy - top) * scale - 9
            fill = (218, 165, 32) if tag == "GER" else (180, 120, 60)
            draw.polygon([(x, y - 6), (x + 6, y), (x, y + 6), (x - 6, y)], fill=fill, outline=(30, 30, 28))

    def draw_naval_hits(self, draw, i):
        """Draw scaled sea-battle sinking markers (small convoy/escort -> medium -> large gold/red capital)."""
        if i <= 0:
            return
        nv = self.states[i].get("navy") or {}
        prev_idx = max(0, i - 3)                      # 3-frame persistence (~9 days) so markers stay readable
        prev_nv = self.states[prev_idx].get("navy") or {}
        ds = max(0.0, nv.get("foe_sunk", 0.0) - prev_nv.get("foe_sunk", 0.0))
        dc = max(0.0, nv.get("foe_convoys", 0.0) - prev_nv.get("foe_convoys", 0.0))
        if ds < 0.25 and dc < 1.5:
            return
        left, right, top, bottom = self.painter.window
        scale = self.painter.scale
        regions = self.data.get("regions") or {}
        in_view = []
        for z in (nv.get("zones") or []) + [16, 18, 47, 60, 29]:
            if z in regions and z not in in_view:
                cx, cy = regions[z]
                if left < cx < right and top < cy < bottom:
                    in_view.append(z)
            if len(in_view) >= 2:
                break
        for idx_z, z in enumerate(in_view):
            cx, cy = regions[z]
            x, y = (cx - left) * scale, (cy - top) * scale
            if ds >= 3.0 and idx_z == 0:
                # Major naval sinking / capital-scale loss: large double-ring red/gold beacon
                r = 15
                draw.ellipse((x - r - 3, y - r - 3, x + r + 3, y + r + 3),
                             fill=(218, 165, 32), outline=(255, 255, 255), width=2)
                draw.ellipse((x - r, y - r, x + r, y + r), fill=(195, 35, 35), outline=(255, 255, 255), width=1)
                lbl = f"-{ds:.0f}"
                w_txt = draw.textlength(lbl, font=self.sky.tiny)
                draw.text((x - w_txt / 2, y - 5), lbl, font=self.sky.tiny, fill=(255, 255, 255))
            elif ds >= 1.0:
                # Medium red naval sinking circle
                r = 10
                draw.ellipse((x - r, y - r, x + r, y + r), fill=(208, 59, 59), outline=(255, 255, 255), width=2)
                lbl = f"-{ds:.0f}"
                w_txt = draw.textlength(lbl, font=self.sky.tiny)
                draw.text((x - w_txt / 2, y - 5), lbl, font=self.sky.tiny, fill=(255, 255, 255))
            else:
                # Small orange dot for light ship / convoy raiding
                r = 6
                draw.ellipse((x - r, y - r, x + r, y + r), fill=(230, 126, 34), outline=(255, 255, 255), width=1)

    def draw_battles(self, draw, battles):
        """Draw HOI4-style combat bubbles on the map (green = GER winning, yellow = even, red = losing)."""
        left, right, top, bottom = self.painter.window
        scale = self.painter.scale
        centre = self.data["centre"]
        for b in battles:
            p, score = b[0], b[1]
            if p not in centre:
                continue
            cx, cy = centre[p]
            if not (left < cx < right and top < cy < bottom):
                continue
            x, y = (cx - left) * scale, (cy - top) * scale
            fill = (46, 158, 79) if score >= 55 else ((218, 165, 32) if score >= 45 else (208, 59, 59))
            r = 11
            draw.ellipse((x - r, y - r, x + r, y + r), fill=fill, outline=(255, 255, 255), width=2)
            lbl = str(score)
            w_txt = draw.textlength(lbl, font=self.sky.tiny)
            draw.text((x - w_txt / 2, y - 5), lbl, font=self.sky.tiny, fill=(255, 255, 255))

    def icon(self, name):
        found = self.icons.get(name, False)
        if found is False:
            found = icon_picture(name)
            if found:
                found.thumbnail((82, 82), Image.LANCZOS)
            self.icons[name] = found
        return found

    def air_map(self, ctrl, share):
        """Europe by strategic region, coloured by who holds the sky (blue Germany, red its enemies)."""
        land = np.zeros(self.sky.ids[-1] + 1, dtype=bool)
        owner = np.zeros(self.sky.ids[-1] + 1, dtype=np.int32)
        for p in self.sky.ids:
            if p in self.sky.geo.land:
                land[p] = True
                owner[p] = self.sky.numbers.setdefault(ctrl.get(p), len(self.sky.numbers) + 1)
        regions = self.sky_region
        on_land = land[self.sky.prov]
        picture = np.where(on_land[..., None], (241, 240, 236), (196, 212, 226)).astype(np.uint8)
        for region, value in share.items():
            end, weight = (AIR_MINE, 2 * value - 1) if value >= 0.5 else (AIR_THEIRS, 1 - 2 * value)
            colour = np.array(AIR_EVEN) * (1 - weight) + np.array(end) * weight
            here = regions == region
            picture[here & on_land] = colour
            picture[here & ~on_land] = (colour + np.array((196, 212, 226)) * 2) / 3     # sea: paler
        for grid, colour in ((regions, (255, 255, 255)), (owner[self.sky.prov], (60, 60, 56))):
            edge = np.zeros(grid.shape, dtype=bool)
            edge[:, 1:] |= grid[:, 1:] != grid[:, :-1]
            edge[1:, :] |= grid[1:, :] != grid[:-1, :]
            picture[edge] = colour
        image = Image.fromarray(picture)
        draw = ImageDraw.Draw(image)
        left, right, top, bottom = self.sky.window
        for region, value in share.items():
            if region not in self.data["regions"]:
                continue
            x, y = self.data["regions"][region]
            if not (left < x < right and top < y < bottom):
                continue
            x, y = (x - left) * self.sky.scale, (y - top) * self.sky.scale
            label = f"{100 * value:.0f}"
            width = draw.textlength(label, font=self.sky.tiny)
            draw.text((x - width / 2, y - 6), label, font=self.sky.tiny, fill=(255, 255, 255),
                      stroke_width=2, stroke_fill=(30, 30, 28))
        if not share:
            draw.text((8, 8), "pas de guerre aérienne", font=self.sky.small, fill=animate.rgb(INK))
        return image

    def draw_inset(self, picture, ctrl, troops, dead, at_sea=0):
        inset = self.inset.map(ctrl)
        here = {p: v for p, v in troops.items() if p in self.inset_theatre and v[0] in ("ITA", "ETH")}
        self.inset.counters(ImageDraw.Draw(inset), here, 0)
        count = {tag: sum(n for t, n in here.values() if t == tag) for tag in ("ITA", "ETH")}
        x, y = INSET_AT
        w, h = inset.size
        draw = ImageDraw.Draw(picture)
        draw.rectangle((x - 4, y - 4, x + w + 3, y + h + 72), fill=animate.rgb(SURFACE), outline=animate.rgb(INK), width=2)
        draw.text((x + 4, y + 2), "Guerre d'Éthiopie", font=self.painter.big, fill=animate.rgb(INK))
        picture.paste(inset, (x, y + 32))
        for i, (tag, label) in enumerate((("ITA", "Italie"), ("ETH", "Éthiopie"))):
            line = y + h + 36 + 15 * i
            draw.rectangle((x + 4, line + 2, x + 15, line + 13), fill=self.painter.colour(tag), outline=animate.rgb(MUTED))
            sailing = f" (+{at_sea} en mer)" if tag == "ITA" and at_sea else ""
            draw.text((x + 22, line), f"{label} : {count[tag]} divisions{sailing}, {dead[tag] / 1000:.0f} k morts",
                      font=self.painter.small, fill=animate.rgb(INK))


_BOARD = None


def _load(recorded):
    global _BOARD
    with open(recorded, "rb") as f:
        _BOARD = Board(pickle.load(f))


def _draw(i):
    return _BOARD.frame(i).tobytes()


def video(recorded, path, seconds=140, hold=3, workers=None, peace_repeat=4, fast_preview=False, max_mb=9.5):
    """H.264 through ffmpeg; `fast_preview=True` renders 720p consultative video guaranteed under `max_mb` MB."""
    with open(recorded, "rb") as f:
        frames = pickle.load(f)["frames"]
    count = len(frames)
    repeats = []
    for i in range(count):
        if peace_repeat > 1 and count > 1:
            gap = (frames[i + 1][0] - frames[i][0]).days if i + 1 < count else (frames[i][0] - frames[i - 1][0]).days
            repeats.append(peace_repeat if gap > 5 else 1)
        else:
            repeats.append(1)
    effective = sum(repeats)
    per_second = max(3, math.ceil(effective / max(10, seconds - hold - 1)))     # slower, readable war speed
    vf = f"scale=1280:720,fps={max(24, per_second)}" if fast_preview else f"fps={max(30, per_second)}"
    if max_mb:
        target_kbps = max(250, min(600, int((max_mb * 7600.0) / max(15, seconds))))
        preset = "fast" if fast_preview else "medium"
        preset_args = ["-preset", preset, "-b:v", f"{target_kbps}k", "-maxrate", f"{int(target_kbps * 1.35)}k",
                       "-bufsize", f"{int(target_kbps * 2.5)}k"]
    else:
        preset_args = ["-crf", "20"]
    command = [shutil.which("ffmpeg"), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{W}x{H}", "-r", str(per_second), "-i", "-", "-vf", vf, "-c:v", "libx264",
               "-pix_fmt", "yuv420p", *preset_args, "-movflags", "+faststart", path]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    workers = workers or max(1, min(4, (os.cpu_count() or 2) - 2))
    with (multiprocessing.Pool(workers, _load, (recorded,)) if workers > 1 else contextlib.nullcontext()) as pool:
        if pool is None:
            _load(recorded)
        pictures = pool.imap(_draw, range(count), chunksize=2) if pool else map(_draw, range(count))
        for i, picture in enumerate(pictures):
            n_write = repeats[i] + (per_second * hold if i == count - 1 else 0)
            for _ in range(n_write):
                process.stdin.write(picture)
            if (i + 1) % 100 == 0:
                print(f"Rendu : {i + 1}/{count} images", flush=True)
    Image.frombytes("RGB", (W, H), picture).save(os.path.splitext(path)[0] + "_fin.png")
    process.stdin.close()
    if process.wait():
        raise RuntimeError("ffmpeg failed")
    return path


def main(end=dt.date(1940, 7, 1), seed=1, draw=False, baseline=False, *, historical=True, policy_path=None):
    validate_selection(baseline, policy_path)
    if draw and policy_path is not None:
        raise ValueError("--policy sélectionne une nouvelle partie ; le redessin utilise la politique enregistrée")
    os.makedirs(OUTPUT, exist_ok=True)
    suffix = "" if historical else "_non_historical"
    recorded = os.path.join(OUTPUT, f"tableau_{seed}{suffix}.pickle")
    if draw:
        with open(recorded, "rb") as f:
            data = pickle.load(f)
        info = data.get("policy", {})
        mode = "historical" if historical else "non_historical"
        if info.get("mode") not in (None, mode) or (not historical and info.get("mode") is None):
            raise ValueError("Le mode de l'enregistrement ne correspond pas au mode demandé")
        if baseline and info.get("kind") != "heuristic_baseline":
            raise ValueError("L'enregistrement n'est pas un diagnostic baseline identifié")
    else:
        data = record(end, seed, recorded, baseline=baseline, historical=historical, policy_path=policy_path)
    path = video(recorded, os.path.join(OUTPUT, f"tableau_{seed}{suffix}.mp4"))
    print(len(data["frames"]), "images", round(os.path.getsize(path) / 1e6, 1), "Mo", path)
    for when, what in data["events"]:
        print(when, what)
    return path


def cli(argv=None):
    parser = run_parser(__doc__, tail="draw")
    args = parser.parse_args(argv)
    draw = args.draw or args.action == "draw"
    if draw and args.policy is not None:
        parser.error("--policy ne s'applique pas au redessin d'un enregistrement")
    return main(args.end, args.seed, draw, args.baseline,
                historical=args.mode == "historical", policy_path=args.policy)


if __name__ == "__main__":
    from .repro import pin
    pin()
    cli()
