"""Écrit MECANIQUES_INCONNUES.md : ce que le moteur suppose faute de connaître la règle du jeu, et comment le mesurer.

    python tools/inconnues.py

La liste complète vient des `ASSUMPTIONS` déclarées par les modules de `hoi/` ; les priorités sont tenues ici."""
import glob
import importlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# mécanique, ce que les fichiers donnent, ce qui manque, expérience dans le jeu
PRIORITIES = [
    ("Décisions de l'IA : nombre de divisions, ordre de construction, lois, recherche",
     "poids `ai_will_do`, `ai_strategy`, constantes `NAI`", "la façon dont le programme combine ces poids et à quelle fréquence",
     "parties IA seule, une sauvegarde par mois : l'état avant et le choix fait ; plusieurs tirages"),
    ("Déclenchement des guerres par l'IA", "focus, `ai_strategy`, coût de justification",
     "le délai et les conditions entre l'obtention du but de guerre et la déclaration",
     "parties IA seule : date du but de guerre, date de la déclaration, armées des deux côtés"),
    ("Combat terrestre : dégâts, pertes, percée, tactiques, plan",
     "statistiques des unités, constantes `NMilitary`, fichiers de tactiques", "l'ordre des calculs, les arrondis et les tirages",
     "batailles provoquées à la console entre deux modèles connus, un seul facteur changé à la fois, relevé chaque jour"),
    ("Ravitaillement et usure", "constantes `NSupply`, rail, dépôts", "la répartition du ravitaillement entre divisions et la perte qui en résulte",
     "un nombre croissant de divisions sur une même province, organisation et pertes relevées chaque jour"),
    ("Autonomie des sujets", "niveaux, gains, constantes `NDiplomacy`",
     "l'échelle (5 000 points, lue dans les sauvegardes) et les sources de gain non simulées",
     "un sujet en paix puis en guerre, une source à la fois, sauvegarde chaque mois"),
    ("Résistance et soumission", "constantes `NResistance`, lois d'occupation", "le calcul de la cible et la vitesse de convergence",
     "une région occupée, une loi à la fois, relevé chaque semaine"),
    ("Conférences de paix", "coûts et types d'actions", "le partage des points et les choix de l'IA",
     "la même guerre rejouée plusieurs fois, sauvegarde avant et après la paix"),
    ("Combat naval et aérien", "statistiques des navires et avions, constantes `NNavy`, `NAir`",
     "la détection, l'engagement et le ciblage", "duels à effectifs fixés à la console, plusieurs répétitions"),
]

HEAD = """# Mécaniques que le moteur suppose

Généré par `python tools/inconnues.py`. Ne pas modifier à la main.

Les fichiers du jeu donnent les données et une partie des constantes. Les formules sont dans le programme du jeu, que
le moteur ne lit pas : tout ce qui suit est supposé et peut être faux.

## Comment trouver la vraie règle
1. Isoler la mécanique dans le vrai jeu : un seul facteur change, le reste est fixé (console, sauvegarde de départ).
2. Relever l'entrée et la sortie à chaque pas, sur plusieurs répétitions si la règle tire au hasard.
3. Ajuster des formules candidates construites avec les constantes des fichiers, et garder la plus simple qui prédit
   des cas non utilisés pour l'ajustement.
4. Si aucune ne tient, un modèle appris (gradient boosting) sert à voir quelles variables comptent et à prédire en
   attendant. Il ne donne pas la formule et il extrapole mal hors des cas observés.

## Priorités
| Mécanique | Ce que les fichiers donnent | Ce qui manque | Mesure dans le jeu |
|---|---|---|---|
"""


def declared():
    out, seen = {}, set()
    names = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "hoi", "*.py")))
    names.sort(key=lambda n: n == "engine")           # its list repeats the other modules'
    for name in names:
        if name.startswith("_"):
            continue
        for text in getattr(importlib.import_module("hoi." + name), "ASSUMPTIONS", []):
            if text not in seen:
                seen.add(text)
                out.setdefault(name, []).append(text)
    return out


def main():
    found = declared()
    lines = [HEAD + "\n".join("| " + " | ".join(row) + " |" for row in PRIORITIES), "",
             f"## Toutes les hypothèses déclarées ({sum(map(len, found.values()))})",
             "Une règle fausse que personne n'a déclarée comme hypothèse n'apparaît pas ici."]
    for name, texts in sorted(found.items()):
        lines += ["", f"### `hoi/{name}.py`"] + ["- " + " ".join(t.split()) for t in texts]
    with open(os.path.join(ROOT, "notes", "MECANIQUES_INCONNUES.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(sum(map(len, found.values())), "hypothèses,", len(found), "modules")


if __name__ == "__main__":
    main()
