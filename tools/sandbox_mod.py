"""Fabrique le mod de mesure (bac à sable) : une même bataille, un relevé par heure dans game.log.

    python tools/sandbox_mod.py                  # sandbox_mod/ : réglages du jeu
    python tools/sandbox_mod.py --no-dice        # sans hasard : dés à une face, aucune chance d'éviter les coups
    python tools/probe_read.py <game.log>        # relevés en CSV

Dans le jeu (console) : `event athena_probe.1`, puis `observe`. Le Brésil et l'Uruguay (frontière en plaine sans
rivière) reçoivent les mêmes divisions, se déclarent la guerre et chaque division est relevée à chaque heure.
Le mod est séparé de tout autre mod. Rien ici ne lance le jeu ni n'écrit dans le dossier des mods.
Lancement sans console : tools/run_probe.py."""
import argparse
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIDES = (("BRA", 502), ("URG", 946))        # État frontalier de chaque camp (plaine des deux côtés, sans rivière)
DIVISIONS = 4                               # par camp
BATTALIONS = 9
BITS = 9                                    # précision d'un relevé : 1 / 512 (le jeu ne lit que trois décimales)
HOURS = 24 * 45                             # durée relevée ; une échéance par heure, posée dès le départ
NO_DICE = {"BASE_CHANCE_TO_AVOID_HIT": 0, "CHANCE_TO_AVOID_HIT_AT_NO_DEF": 0,
           "LAND_COMBAT_ORG_DICE_SIZE": 1, "LAND_COMBAT_STR_DICE_SIZE": 1}


def bisect(trigger, name, low, step, depth, indent):
    """Le script ne sait pas lire une valeur d'une division, seulement la comparer : on la cherche par moitiés."""
    pad = "\t" * indent
    if depth == 0:
        return f"{pad}set_temp_variable = {{ {name} = {low + step:.3f} }}\n"
    middle = low + step
    return (f"{pad}if = {{\n{pad}\tlimit = {{ {trigger} > {middle:.3f} }}\n"
            + bisect(trigger, name, middle, step / 2, depth - 1, indent + 1)
            + f"{pad}}}\n{pad}else = {{\n"
            + bisect(trigger, name, low, step / 2, depth - 1, indent + 1)
            + f"{pad}}}\n")


def effects():
    out = ""
    for name, trigger in (("org", "unit_organization"), ("str", "unit_strength")):
        out += f"athena_probe_read_{name} = {{\n" + bisect(trigger, f"athena_{name}", 0.0, 0.5, BITS, 1) + "}\n"
    return out


def events():
    setup, hourly = "", ""
    for i, (tag, state) in enumerate(SIDES):
        other = SIDES[1 - i][0]
        regiments = "".join(f"\t\t\t\t\tinfantry = {{ x = {k // 3} y = {k % 3} }}\n" for k in range(BATTALIONS))
        setup += f"""		{tag} = {{
			every_country_division = {{ destroy_unit = yes }}
			division_template = {{
				name = "Probe"
				regiments = {{
{regiments}				}}
			}}
			add_equipment_to_stockpile = {{ type = infantry_equipment amount = 100000 producer = {tag} }}
			add_manpower = 1000000
			{state} = {{
				create_unit = {{
					division = "name = \\"Probe\\" division_template = \\"Probe\\" start_experience_factor = 0.0 start_equipment_factor = 1.0"
					owner = {tag}
					count = {DIVISIONS}
				}}
			}}
			declare_war_on = {{ target = {other} type = annex_everything }}
		}}
""" if i == 0 else f"""		{tag} = {{
			every_country_division = {{ destroy_unit = yes }}
			division_template = {{
				name = "Probe"
				regiments = {{
{regiments}				}}
			}}
			add_equipment_to_stockpile = {{ type = infantry_equipment amount = 100000 producer = {tag} }}
			add_manpower = 1000000
			{state} = {{
				create_unit = {{
					division = "name = \\"Probe\\" division_template = \\"Probe\\" start_experience_factor = 0.0 start_equipment_factor = 1.0"
					owner = {tag}
					count = {DIVISIONS}
				}}
			}}
		}}
"""
        hourly += f"""			{tag} = {{
				every_country_division = {{
					athena_probe_read_org = yes
					athena_probe_read_str = yes
					log = "PROBE|{tag}|org=[?athena_org|4]|str=[?athena_str|4]"
				}}
			}}
"""
    # un événement qui se relance lui-même « dans une heure » boucle dans la même heure : essayé le 16/12/2026
    schedule = "".join(f"\t\tcountry_event = {{ id = athena_probe.2 hours = {h} }}\n" for h in range(1, HOURS + 1))
    return f"""add_namespace = athena_probe

country_event = {{
	id = athena_probe.1
	hidden = yes
	is_triggered_only = yes
	immediate = {{
{setup}		log = "PROBE_START|divisions={DIVISIONS}|battalions={BATTALIONS}"
{schedule}	}}
}}

country_event = {{
	id = athena_probe.2
	hidden = yes
	is_triggered_only = yes
	immediate = {{
		hidden_effect = {{
{hourly}		}}
	}}
}}
"""


def write(folder, path, text, bom=False):
    full = os.path.join(folder, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8-sig" if bom else "utf-8", newline="\n") as f:
        f.write(text)


def build(folder, no_dice=False, auto=False):
    write(folder, "descriptor.mod", 'name="Athena Probe"\ntags={ "Utilities" }\nsupported_version="1.20.*"\n')
    write(folder, "common/scripted_effects/athena_probe_effects.txt", effects())
    write(folder, "events/athena_probe.txt", events(), bom=True)
    start = os.path.join(folder, "common", "on_actions", "zz_athena_probe.txt")
    if auto:                                # sans joueur ni console (-hands_off) : la bataille part au lancement
        write(folder, "common/on_actions/zz_athena_probe.txt",
              "on_actions = {\n\ton_startup = {\n\t\teffect = {\n\t\t\tBRA = { country_event = { id = athena_probe.1 } }\n\t\t}\n\t}\n}\n")
    elif os.path.exists(start):
        os.remove(start)
    defines = os.path.join(folder, "common", "defines", "zz_athena_probe.lua")
    if no_dice:
        write(folder, "common/defines/zz_athena_probe.lua",
              "".join(f"NDefines.NMilitary.{k} = {v}\n" for k, v in NO_DICE.items()))
    elif os.path.exists(defines):
        os.remove(defines)
    return folder


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "sandbox_mod"))
    ap.add_argument("--no-dice", action="store_true")
    ap.add_argument("--auto", action="store_true", help="la bataille part toute seule au lancement")
    a = ap.parse_args()
    print(build(a.out, a.no_dice, a.auto))
