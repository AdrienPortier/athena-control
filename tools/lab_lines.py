"""Laboratoire économique : des chaînes de production tirées au sort, injectées au premier jour.

Chaque pays qui a au moins une usine militaire reçoit, dans sa capitale, des usines et du charbon, puis 1 à 4 chaînes de
matériel et de taille tirés au sort (graine). Les ressources ne sont pas données : la pénurie vient d'elle-même."""
import glob
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gamedata as g  # noqa: E402

EQUIPMENT = ("infantry_equipment_1", "support_equipment_1", "artillery_equipment_1", "motorized_equipment_1",
             "anti_air_equipment_1", "anti_tank_equipment_1")
TECHS = ("infantry_weapons", "infantry_weapons1", "tech_support", "gw_artillery", "motorised_infantry",
         "interwar_antiair", "interwar_antitank")


def draw(seed, countries):
    """{pays: [(matériel, usines demandées, efficacité de départ)]}, tiré avec la graine."""
    rng = random.Random(seed)
    return {c: [(rng.choice(EQUIPMENT), rng.randint(1, 8), rng.randint(20, 90)) for _ in range(rng.randint(1, 4))]
            for c in countries}


LACK = (-0.5, -0.25, 0.25)        # valeurs du facteur de pénurie données à un pays sur deux


def ideas():
    """Fichier d'idées : une idée par valeur du facteur de pénurie."""
    return "ideas = {\n\tcountry = {\n%s\t}\n}\n" % "".join(
        "\t\tathena_lack_%d = { modifier = { production_lack_of_resource_penalty_factor = %s } }\n" % (i, v)
        for i, v in enumerate(LACK))


def script(seed, countries):
    """Le fichier on_actions : les chaînes tirées, pays par pays."""
    blocks, rng = [], random.Random("f%d" % seed)
    for country, lines in draw(seed, countries).items():
        idea = "add_ideas = athena_lack_%d " % rng.randrange(len(LACK)) if rng.random() < 0.5 else ""
        total = sum(n for _, n, _ in lines)
        made = "".join(
            "add_equipment_production = { equipment = { type = %s creator = %s } requested_factories = %d efficiency = %d } "
            % (equipment, country, n, efficiency) for equipment, n, efficiency in lines)
        blocks.append(
            "if = { limit = { country_exists = %s } %s = { set_technology = { %s popup = no } "
            "capital_scope = { add_extra_state_shared_building_slots = %d add_building_construction = "
            "{ type = arms_factory level = %d instant_build = yes } add_resource = { type = coal amount = 200 } } "
            "%s%s} }" % (country, country, " ".join(t + " = 1" for t in TECHS), total + 2, total, idea, made))
    return "on_actions = {\n\ton_startup = {\n\t\teffect = {\n\t\t\t%s\n\t\t}\n\t}\n}\n" % "\n\t\t\t".join(blocks)


def countries():
    """Les pays dont un ordre de bataille de départ lance au moins une chaîne de production."""
    out = set()
    for path in glob.glob(os.path.join(g.path(), "history", "units", "*.txt")):
        with open(path, encoding="utf-8", errors="replace") as f:
            tag = os.path.basename(path)[:3]
            if tag.isupper() and "add_equipment_production" in f.read():
                out.add(tag)
    return sorted(out)
