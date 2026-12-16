"""Pénalité de pénurie le long de la file de production (hypothèses tirées des parties du 16/12/2026).

    python tools/queue_penalty.py <dossier des sauvegardes datées> <journal>

Les usines d'un pays sont prises dans l'ordre : chaînes par `priority`, puis usines de la chaîne ; dans une chaîne, les
unités reçues vont aux premières usines. L'usine j subit p_j = 0,05 x D_j, et la chaîne produit
base x (1 + M) x somme_j e_j(D-1) x max(0, 1 - p_j). Variantes pour D_j (voir notes/PREDICTIONS_penurie.md) :
  C-max  le plus grand des manques cumulés (file entière, cette usine comprise) parmi les ressources qui lui manquent
  C-som  leur somme
  L-moy  seulement le manque moyen par usine de sa propre chaîne, toutes ressources (l'ancienne formule)"""
import collections
import datetime
import glob
import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools import shortage, step0  # noqa: E402
from tools.save_lines import licensed, lines  # noqa: E402

VARIANTS = ("C-max", "C-som", "R", "L-moy", "C-moy", "R-moy", "C-res", "C-res2")
# C-res2 : comme C-res, le facteur de pénurie étant appliqué avant le plafond de 100 % par usine
# C-res : la moyenne est prise ressource par ressource, puis la ressource la plus pénalisante est retenue
# C-moy et R-moy : mêmes pénalités par usine que C-max et R, mais la chaîne subit leur moyenne simple (non pondérée par e)


def factory_deficits(x):
    """Manque par ressource de chaque usine de la chaîne : les unités reçues servent les premières usines."""
    n = x["n"]
    out = [dict() for _ in range(n)]
    for name, amount, need in x["resources"]:
        per = (amount + need) / n
        left = amount
        for j in range(n):
            got = min(per, left)
            left -= got
            if per - got > 1e-9:
                out[j][name] = per - got
    return out


def predictions(queue, f=0.0):
    """queue : chaînes d'un pays dans l'ordre. Rend, par clé de chaîne, les pénalités par usine de chaque variante."""
    cumulated, out = collections.Counter(), {}
    for key, x in queue:
        deficits = factory_deficits(x)
        before_line = collections.Counter(cumulated)
        mean = sum(sum(d.values()) for d in deficits) / x["n"]
        per = {v: [] for v in VARIANTS}
        alone = collections.Counter()              # R : le cumul repart de zéro à chaque chaîne
        for d in deficits:
            alone.update(d)
            per["R"].append(0.05 * max((alone[r] for r in d), default=0))
            cumulated.update(d)
            per["C-max"].append(0.05 * max((cumulated[r] for r in d), default=0))
            per["C-som"].append(0.05 * sum(cumulated[r] for r in d))
            per["L-moy"].append(0.05 * mean if d else 0.0)
        out[key] = per
        running, sums, sums2 = collections.Counter(before_line), collections.Counter(), collections.Counter()
        for d in deficits:
            running.update(d)
            for r in d:
                sums[r] += min(1.0, 0.05 * running[r])          # plafond de 100 % par usine
                sums2[r] += min(1.0, 0.05 * running[r] * (1 + f))
        per["C-res"] = [max(sums.values(), default=0) / x["n"]] * x["n"]
        per["C-res2"] = [max(sums2.values(), default=0) / x["n"]] * x["n"]
    return out


def judge(folder, log_path):
    """Chaînes sans organisation dont le matériel ne change pas : (jugées, compatibles par variante, contre-exemples)."""
    saves, log, pairs = shortage.load(folder, log_path)
    total, ok, wrong = collections.Counter(), collections.Counter(), collections.defaultdict(list)
    seen, bad = set(), collections.defaultdict(set)      # chaînes distinctes jugées, et en échec au moins une fois
    under_license = {}                            # équipement sous licence : malus de production propre, non journalisé
    energy = {}                                   # pénurie d'électricité : cause distincte, ces pays sont écartés
    for path in glob.glob(folder + "/TEST_FAIL_*.hoi4"):
        found = {}
        for _ in lines(path, found):
            pass
        date = datetime.date(*map(int, path[:-5].rsplit("_", 3)[1:]))
        energy[date] = found
        under_license[date] = licensed(path)
    for before, after in pairs:
        said = log[after[0]]
        queues = collections.defaultdict(list)
        for key, x in after[2].items():
            queues[key[0]].append((key, x))
        for country, queue in queues.items():
            queue.sort(key=lambda kx: kx[1].get("priority", 0))
            per = predictions(queue, said.get((country, "production_lack_of_resource_penalty_factor"), 0.0))
            short = any(x["lack"] > 0 for _, x in queue)
            clean = collections.defaultdict(list)
            for key, x in queue:
                y = before[2].get(key)
                if not x["manufacturer"] and x["lack"] == 0 and shortage.unchanged(y, x):
                    clean[key[1]].append(x["speed"] / (step0.BASE[key[1]] * y["eff"]) - 1)
            for key, x in queue:
                y = before[2].get(key)
                x["energy_need"] = energy.get(after[0], {}).get(country, {}).get("need", 0)
                if x["manufacturer"] or not short or not shortage.unchanged(y, x) or not (x["lack"] > 0):
                    continue
                token = step0.TOKENS[0] if key[1] == "military_lines" else step0.TOKENS[1]
                values = clean.get(key[1])
                if values:
                    low, high = min(values) - 2e-5, max(values) + 2e-5
                elif (country, token) in said:
                    m = said[country, token]
                    low, high = (m if m > 0 else m - 0.001), (m if m < 0 else m + 0.001)
                else:
                    continue
                if x.get("energy_need") or x.get("variant") in under_license.get(after[0], ()):
                    continue
                total["chaînes"] += 1
                seen.add((country, key[2]))
                f = said.get((country, "production_lack_of_resource_penalty_factor"), 0.0)
                for v in VARIANTS:
                    if v in ("C-moy", "R-moy", "C-res", "C-res2"):
                        pen = per[key][{"C-moy": "C-max", "R-moy": "R", "C-res": "C-res", "C-res2": "C-res2"}[v]]
                        mean = sum(min(1.0, p * (1 if v == "C-res2" else 1 + f)) for p in pen) / len(pen)
                        written = step0.BASE[key[1]] * sum(y["efficiencies"][:x["n"]]) * (1 - mean)
                    else:
                        written = step0.BASE[key[1]] * sum(e * max(0.0, 1 - p * (1 + f)) for e, p in zip(y["efficiencies"], per[key][v]))
                    slack = 5e-5 + 5e-5 * x["n"]        # troncatures en virgule fixe du jeu (fixée après le laboratoire 1)
                    if written * (1 + low) - slack <= x["speed"] <= written * (1 + high) + slack:
                        ok[v] += 1
                    else:
                        bad[v].add((country, key[2]))
                        wrong[v].append((str(after[0]), country, key[2], x["n"], round(x["speed"], 5), round(written * (1 + (low + high) / 2), 5),
                                         [(r, a, m) for r, a, m in x["resources"] if a or m]))
    judge.distinct = (len(seen), {v: len(bad[v]) for v in VARIANTS}, len({c for c, _ in seen}))
    return total["chaînes"], ok, wrong


if __name__ == "__main__":
    total, ok, wrong = judge(sys.argv[1], sys.argv[2])
    print("chaînes en manque jugées :", total)
    print("chaînes distinctes : %d dans %d pays ; en échec : %s" % (judge.distinct[0], judge.distinct[2], judge.distinct[1]))
    for v in VARIANTS:
        print("  %-6s compatible %d/%d ; contre-exemples : %s" % (v, ok[v], total, wrong[v][:5]))
