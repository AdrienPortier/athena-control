"""Étape 0 : le pays du joueur suit-il les choix qu'un script lui impose ?

    python -m autoengine.actuator run       # une partie (environ 3 min)
    python -m autoengine.actuator report

Choix imposés à la France, volontairement inhabituels : premiers focus (aviation puis marine), recherche navale,
une construction (DCA) dans la capitale et une chaîne de canons antichars."""
import json
import os
import sys

import clausewitz
from autoengine import harness

TAG = "FRA"
FOCUSES = ["FRA_air_focus", "FRA_naval_rearmament"]
PLAN = """athena_plan = {
\tname = "athena"
\tdesc = "athena"
\tallowed = { original_tag = %s }
\tenable = { always = yes }
\tabort = { always = no }
\tai_national_focuses = { %s }
\tresearch = { naval_equipment = 1000.0 }
\tai_strategy = { type = building_level_target id = anti_air_building target = 16 value = 5 }
\tai_strategy = { type = equipment_production_min_factories_archetype id = anti_tank_equipment value = 5 }
\tweight = { factor = 100.0 }
}
""" % (TAG, " ".join(FOCUSES))
ORDERS = """on_actions = {
\ton_startup = {
\t\teffect = {
\t\t\t%s = {
\t\t\t\tset_technology = { interwar_antitank = 1 popup = no }
\t\t\t\tadd_equipment_production = { equipment = { type = anti_tank_equipment_1 creator = %s } requested_factories = 5 }
\t\t\t}
\t\t}
\t}
}
""" % (TAG, TAG)


def mod(mod_dir):
    plans = os.path.join(mod_dir, "common", "ai_strategy_plans")
    os.makedirs(plans, exist_ok=True)
    for name, text in (("FRA_historical_strategy_plan.txt", PLAN), ("FRA_alternate_strategy_plan.txt", "")):
        with open(os.path.join(plans, name), "w", encoding="utf-8") as f:
            f.write(text)
    with open(os.path.join(mod_dir, "common", "on_actions", "zz_athena_orders.txt"), "w", encoding="utf-8") as f:
        f.write(ORDERS)


def run(name="step0_orders", extra=mod):
    """Sans `extra`, partie témoin : même mod de mesure, aucun ordre."""
    harness.run(name, ["1936.1.10", "1936.3.1"], extra=extra, timeout=400)


def block(node, *keys):
    for key in keys:
        found = [i[-1] for i in node if isinstance(i, tuple) and len(i) >= 2 and i[0] == key]
        if not found:
            return None
        node = found[0]
    return node


def report():
    with open(os.path.join(harness.OUT, "step0_orders", "run.json"), encoding="utf-8") as f:
        saves = json.load(f)["saves"]
    for path in saves[1::2]:
        with open(path, encoding="utf-8", errors="replace") as f:
            tree = clausewitz.parse_text(f.read())
        country = block(tree, "countries", TAG)
        print("==", os.path.basename(path))
        for keys in (("focus",), ("research_slot",), ("production", "military_lines"), ("production", "general_lines")):
            print(" ", "/".join(keys), ":", str(block(country, *keys)).replace("None, ", "")[:900])


if __name__ == "__main__":
    {"run": run, "report": report}[sys.argv[1]]()
