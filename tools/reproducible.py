"""Conditions communes aux outils qui jouent des parties : les extensions des parties enregistrées et un ordre de parcours fixe.

Sans PYTHONHASHSEED, deux parties de même graine diffèrent (ordre des ensembles Python) ; sans HOI4_WITHOUT_DLC, Athena joue avec des
extensions absentes des parties du jeu auxquelles on la compare. Une variable déjà définie est respectée."""
import os
import subprocess
import sys


def ensure():
    """À appeler en tête d'un `if __name__ == "__main__"` : relance le programme si l'environnement n'est pas le bon."""
    os.environ.setdefault("HOI4_WITHOUT_DLC", "recorded")
    if os.environ.get("PYTHONHASHSEED", "random") == "random":
        os.environ["PYTHONHASHSEED"] = "0"
        sys.exit(subprocess.call([sys.executable] + sys.argv))
