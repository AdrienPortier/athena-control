"""Étape 0 : quelle ligne de commande charge une sauvegarde et la fait avancer ? Puis répétition et modification.

    python -m autoengine.step0_load <sauvegarde source>
"""
import sys

from autoengine import harness
from autoengine.step0_grip import DAYS, add_stock

L = harness.LOADED
VARIANTS = {
    "sans_hands_off": ["-start_save=" + L],
    "sans_extension": ["-hands_off", "-start_save=" + L[:-5]],
    "auto_run": ["-start_save=" + L, "-auto_run"],
}


def main(source):
    works = None
    for name, flags in VARIANTS.items():
        r = harness.run("step0_load_" + name, DAYS, load=source, flags=flags, timeout=200)
        print(name, "dates vues :", r.get("dates", [])[:6], flush=True)
        if r["saves"]:
            works = flags
            harness.run("step0_B", DAYS, load=source, flags=flags, timeout=300)
            break
    if not works:
        print("aucune variante ne fait avancer une sauvegarde chargée", flush=True)
        return
    harness.run("step0_C", DAYS, load=source, flags=works, timeout=300)
    harness.run("step0_D", DAYS, load=source, flags=works, edit=add_stock, timeout=300)


if __name__ == "__main__":
    main(sys.argv[1])
