"""Animate one simulated world on the map of Europe.

Run from sim/:  python -m hoi.animate [end date] [seed] [front]
Add --mode historical|non_historical and --policy <search.json>, or --baseline for a diagnostic.
Colours are the game's (common/countries/colors.txt); every province ("case") is outlined. With
`front`, a close-up of central Europe, one frame a day for the 90 days after Germany's first war.
Writes output/carte_animee_<seed>.gif and, if ffmpeg is installed, .mp4: one frame a month in peace, every 5 days while Germany is at war.
"""
import colorsys
import datetime as dt
import os
import re
import shutil
import subprocess
import sys

import matplotlib.font_manager
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import gamedata as g

from .plots import EUROPE, INK, MUTED, OUTPUT, SURFACE, Follow, policy_caption, run_parser, validate_selection

PANEL = 330                      # pixels of the faction panel
HEADER, FOOTER = 40, 92
EVENTS = {"declare_war": "{0} déclare la guerre : {1}", "capitulation": "{0} capitule devant {1}",
          "annex": "{0} annexe {1}", "join_faction": "{0} rejoint : {1}"}
# view -> (window of provinces.bmp: left, right, top, bottom ; pixels per map pixel)
VIEWS = {"europe": (EUROPE, 1.0), "front": ((2870, 3330, 270, 620), 2.4)}
RIVER, RIVER_LARGE = (96, 150, 214), (40, 100, 190)
FACTION_NAMES = {"axis": "Axe", "allies": "Alliés", "comintern": "Komintern"}     # the game's French names


def rgb(code):
    return tuple(int(code[i:i + 2], 16) for i in (1, 3, 5))


def french_names():
    """tag (and tag_ideology) -> country name in the game's French localisation."""
    out = {}
    with open(g.path("localisation", "french", "countries_l_french.yml"), encoding="utf-8-sig") as f:
        for line in f:
            found = re.match(r'\s*([A-Z0-9]{3}(?:_(?:fascism|neutrality|democratic|communism))?):\d*\s+"(.*)"', line)
            if found:
                out[found.group(1)] = found.group(2)
    return out


def game_colours():
    """tag -> map colour, from common/countries/colors.txt (rgb or HSV blocks)."""
    with open(g.path("common", "countries", "colors.txt"), encoding="utf-8-sig") as f:
        text = re.sub(r"#.*", "", f.read())
    out = {}
    for tag, kind, values in re.findall(
            r"^([A-Z0-9]{3})\s*=\s*\{\s*color\s*=\s*(rgb|RGB|HSV|hsv)?\s*\{\s*([^}]*?)\s*\}", text, re.M):
        a, b, c = (float(v) for v in values.split()[:3])
        if kind.lower() == "hsv":
            a, b, c = (255 * v for v in colorsys.hsv_to_rgb(a, b, c))
        out[tag] = (round(a), round(b), round(c))
    return out


def sides(world):
    """Who is with whom today: tag -> camp, and the member lists for the panel."""
    camp, members = {}, {key: [] for key in ("ger", "axis", "allies", "comintern", "other", "none")}
    leaders = {"GER": "axis", "ENG": "allies", "SOV": "comintern"}
    for faction in world.factions.values():
        kind = "other"
        for tag, name in leaders.items():
            if tag in faction.members:
                kind = name
        for tag in faction.members:
            if world.exists(tag):
                camp[tag] = kind
    for tag, c in world.countries.items():            # subjects stand with their master
        if c.overlord and world.exists(tag):
            camp[tag] = "axis" if c.overlord == "GER" else camp.get(c.overlord, "none")
    camp["GER"] = "ger"
    for tag, kind in sorted(camp.items()):
        if kind != "ger":
            members[kind].append((tag, world.countries[tag].government, bool(world.countries[tag].overlord),
                                  world.countries[tag].capitulated))
    war = sorted((t, world.countries[t].government) for t in world.enemies("GER")
                 if world.exists(t) and not world.countries[t].capitulated)
    return camp, members, war


class Painter:
    def __init__(self, world, geo, view="europe"):
        Image.MAX_IMAGE_PIXELS = None
        self.window, self.scale = VIEWS[view]
        self.view = view
        left, right, top, bottom = self.window
        image = Image.open(g.path("map", "provinces.bmp")).convert("RGB").crop((left, top, right, bottom))
        self.size = (round((right - left) * self.scale), round((bottom - top) * self.scale))
        pixels = np.asarray(image.resize(self.size, Image.NEAREST), dtype=np.int64)
        table = np.zeros(1 << 24, dtype=np.int32)
        for p, d in world.c.provinces.items():
            table[(d[0] << 16) | (d[1] << 8) | d[2]] = p
        self.prov = table[(pixels[..., 0] << 16) | (pixels[..., 1] << 8) | pixels[..., 2]]
        self.ids = np.unique(self.prov).tolist()
        self.geo = geo
        self.rivers = self.river_masks(left, right, top, bottom)
        self.names, self.colours = french_names(), game_colours()
        self.numbers = {}
        font = matplotlib.font_manager.findfont("DejaVu Sans")
        self.big, self.small = ImageFont.truetype(font, 22), ImageFont.truetype(font, 13)
        self.tiny = ImageFont.truetype(matplotlib.font_manager.findfont("DejaVu Sans:bold"), 11)
        self.bold = ImageFont.truetype(matplotlib.font_manager.findfont("DejaVu Sans:bold"), 13)

    def river_masks(self, left, right, top, bottom):
        """Rivers of rivers.bmp (indices 0-6 small, 7-11 large) at the size of the map; one pixel of river
        in a block is enough to keep the block, so thin rivers survive the reduction."""
        index = np.asarray(Image.open(g.path("map", "rivers.bmp")).crop((left, top, right, bottom)))
        out = []
        for mask in (index <= 6, (index >= 7) & (index <= 11)):
            picture = Image.fromarray(mask.astype(np.uint8) * 255).resize(self.size, Image.BOX)
            out.append(np.asarray(picture) > 0)
        return out

    def name(self, tag, government=None):
        return self.names.get(f"{tag}_{government}") or self.names.get(tag, tag)

    def colour(self, tag):
        return self.colours.get(tag, (150, 150, 145))

    def map(self, ctrl, paint=None):
        """Political map; `paint` (tag -> colour) replaces the country colours (faction map)."""
        top = self.ids[-1] + 1
        colour = np.zeros((top, 3), dtype=np.uint8)
        holder = np.zeros(top, dtype=np.int32)          # 0 for sea
        for p in self.ids:
            if p in self.geo.land:
                tag = ctrl.get(p)
                colour[p] = self.colour(tag) if paint is None else paint.get(tag, (205, 203, 196))
                holder[p] = self.numbers.setdefault(tag, len(self.numbers) + 1)
            else:
                colour[p] = (118, 150, 176)
        picture = colour[self.prov]

        def edges(grid):
            edge = np.zeros(grid.shape, dtype=bool)
            edge[:, 1:] |= grid[:, 1:] != grid[:, :-1]
            edge[1:, :] |= grid[1:, :] != grid[:-1, :]
            return edge

        who = holder[self.prov]
        if paint is None:                               # the cases of the game
            cells = edges(self.prov) & (who > 0)
            picture[cells] = (picture[cells] * 0.62).astype(np.uint8)
        small, large = self.rivers
        picture[small & (who > 0)] = RIVER
        picture[large & (who > 0)] = RIVER_LARGE
        border = edges(who)
        if paint is None:
            border[:, :-1] |= border[:, 1:]             # countries: a thicker line
        picture[border] = (25, 25, 22)
        return Image.fromarray(picture)

    def counters(self, draw, troops, offset):
        """One counter per province with divisions: the owner's colour and how many."""
        left, right, top, bottom = self.window
        for p, (tag, n) in troops.items():
            x, y = self.geo.centre[p]
            if not (left <= x < right and top <= y < bottom):
                continue
            x, y = (x - left) * self.scale, (y - top) * self.scale + offset
            if self.view == "front":
                draw.rectangle((x - 9, y - 7, x + 9, y + 7), fill=self.colour(tag), outline=(255, 255, 255))
                text = str(n)
                draw.text((x - draw.textlength(text, font=self.tiny) / 2, y - 7), text, font=self.tiny,
                          fill=(255, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0))
            else:
                r = min(6.0, 1.5 + 0.45 * n)
                draw.rectangle((x - r, y - r, x + r, y + r), fill=(15, 15, 12), outline=(255, 255, 255))

    def frame(self, date, ctrl, troops, who, events, policy_info=None):
        camp, members, war = who
        w, h = self.size
        out = Image.new("RGB", (w + PANEL, max(h + HEADER + FOOTER, 780)), rgb(SURFACE))
        out.paste(self.map(ctrl), (0, HEADER))
        draw = ImageDraw.Draw(out)
        self.counters(draw, troops, HEADER)
        draw.text((12, 8), date.strftime("%d/%m/%Y"), font=self.big, fill=rgb(INK))

        # the faction map mode of the game: members painted in their leader's colour
        leaders = {"ger": "GER", "axis": "GER", "allies": "ENG", "comintern": "SOV"}
        paint = {tag: self.colour(leaders[kind]) for tag, kind in camp.items() if kind in leaders}
        small = self.map(ctrl, paint).resize((PANEL - 20, round((PANEL - 20) * h / w)), Image.LANCZOS)
        draw.text((w + 10, 12), "Carte des factions", font=self.bold, fill=rgb(INK))
        out.paste(small, (w + 10, 32))

        y = 40 + small.height
        def section(title, colour, lines, limit):
            nonlocal y
            draw.rectangle((w + 14, y + 2, w + 25, y + 13), fill=colour, outline=rgb(MUTED))
            draw.text((w + 31, y), title, font=self.bold, fill=rgb(INK))
            y += 18
            shown = lines if len(lines) <= limit else lines[:limit - 1] + [f"et {len(lines) - limit + 1} autres"]
            for line in shown or ["aucun"]:
                draw.text((w + 31, y), line[:38], font=self.small, fill=rgb(INK if lines else MUTED))
                y += 16
            y += 7

        def listed(kind):
            return [self.name(t, gov) + (" (satellite)" if subject else "") + (" (capitulé)" if gone else "")
                    for t, gov, subject, gone in sorted(members[kind], key=lambda m: (m[2], m[3], m[0] != "ITA"))]

        section("Axe : alliés de l'Allemagne", self.colour("GER"), listed("axis"), 7)
        section("En guerre contre l'Allemagne", rgb(INK), [self.name(t, gov) for t, gov in war], 9)
        section("Alliés", self.colour("ENG"), listed("allies"), 8)
        section("Komintern", self.colour("SOV"), listed("comintern"), 4)

        for i, (when, text) in enumerate(events[-4:]):
            draw.text((12, h + HEADER + 6 + 17 * i), f"{when:%d/%m/%Y}  {text}", font=self.small, fill=rgb(INK))
        draw.text((12, h + HEADER + FOOTER - 18),
                  policy_caption(policy_info),
                  font=self.small, fill=rgb(MUTED))
        return out


def record(follow, end, view="europe", days=90):
    """Run the world, keeping (date, control, troops, sides) for each frame."""
    w = follow.w
    last = None
    frames = []
    first = None                      # Germany's first war
    while w.date < end and not (view == "front" and first and (w.date - first).days > days):
        follow.engine.day()
        war = bool(w.enemies("GER"))
        if war and first is None:
            first = w.date
        if view == "front":
            wanted = first is not None
        else:
            wanted = last is None or (war and (w.date - last).days >= 5) or w.date.day == 1
        if wanted:
            follow.snapshot()
            frames.append(follow.maps[-1] + (sides(w),))
            last = w.date
    return frames


def video(frames, path, per_second=5, hold=4):
    """H.264 through ffmpeg, the frames piped in; the last one stays `hold` seconds."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    w, h = (v - v % 2 for v in frames[0].size)                  # yuv420p wants even sides
    command = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
               "-r", str(per_second), "-i", "-", "-vf", "fps=30", "-c:v", "libx264", "-pix_fmt", "yuv420p",
               "-crf", "20", "-movflags", "+faststart", path]
    data = b"".join(f.crop((0, 0, w, h)).tobytes() for f in frames + [frames[-1]] * (per_second * hold))
    subprocess.run(command, input=data, check=True)
    return path


def main(end=dt.date(1940, 7, 1), seed=1, view="europe", baseline=False, *, historical=True, policy_path=None):
    validate_selection(baseline, policy_path)
    os.makedirs(OUTPUT, exist_ok=True)
    follow = Follow(seed, historical=historical, baseline=baseline, policy_path=policy_path)
    maps = record(follow, end, view)
    painter = Painter(follow.w, follow.engine.theatre.geo, view)
    names = dict(painter.names)
    factions = {f.id: (FACTION_NAMES["axis"] if "GER" in f.members else
                       FACTION_NAMES["allies"] if "ENG" in f.members else
                       FACTION_NAMES["comintern"] if "SOV" in f.members else "faction de " + names.get(f.leader, f.leader))
                for f in follow.w.factions.values()}
    events = [(r[0], EVENTS[r[3]].format(names.get(r[1], r[1]), factions.get(r[4], names.get(r[4], r[4]))))
              for r in follow.w.journal.rows if r[3] in EVENTS]
    frames = [painter.frame(date, ctrl, troops, who, [e for e in events if e[0] <= date], policy_info=follow.policy_info)
              for date, ctrl, troops, who in maps]
    stem = f"carte_animee_{seed}" if view == "europe" else f"front_{seed}"
    if not historical:
        stem += "_non_historical"
    movie = video(frames, os.path.join(OUTPUT, f"{stem}.mp4"))
    # one palette for every frame, built from the first one: all six countries are still on the map there
    palette = frames[-1].quantize(colors=128, method=Image.MAXCOVERAGE)
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    path = os.path.join(OUTPUT, f"{stem}.gif")
    durations = [220] * len(frames)
    durations[0], durations[-1] = 1500, 4000
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)
    for made in (path, movie):
        if made:
            print(len(frames), "images", round(os.path.getsize(made) / 1e6, 1), "Mo", made)
    for when, text in events:
        print(when, text)
    return path


def cli(argv=None):
    args = run_parser(__doc__, tail="view").parse_args(argv)
    return main(args.end, args.seed, args.view, args.baseline,
                historical=args.mode == "historical", policy_path=args.policy)


if __name__ == "__main__":
    from .repro import pin
    pin()
    cli()
