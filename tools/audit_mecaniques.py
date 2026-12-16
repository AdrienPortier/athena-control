"""Audit des mécaniques : ce que le jeu contient et que le moteur ne lit pas.

    python tools/audit_mecaniques.py --end 1941-01-01      # écrit output/audit_mecaniques.json et AUDIT_MECANIQUES.md

1. Modificateurs : on joue une partie d'Athena en notant chaque nom demandé au moteur (`modifiers.total`, lecture d'un
   modèle, texte du code). Chaque mois, pour les sept puissances, on relève les modificateurs portés par leurs idées,
   technologies, décisions, conseillers et modificateurs dynamiques. Ceux qui ne sont jamais lus sont sans effet dans
   Athena. Poids = nombre de mois-pays où ils sont actifs.
2. Constantes (`common/defines`) des blocs du monde simulé dont le nom n'apparaît pas dans le code.
3. Effets et conditions de script non interprétés, par nombre d'emplois dans les fichiers du jeu.
Un nom lu n'est pas pour autant bien appliqué : cet audit trouve les absents, pas les erreurs de formule.
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
MAJORS = ("GER", "FRA", "ENG", "SOV", "ITA", "USA", "JAP")
DOMAINS = [  # premier motif trouvé
    ("affichage ou IA", r"^ai_|tooltip|_gui|hidden"),
    ("occupation", r"resistance|compliance|occupation|garrison|non_core_manpower|required_garrison|local_factories|foreign_subversive"),
    ("renseignement", r"intel|agency|operative|cipher|encrypt|decrypt|spy|subversive|root_out|network|propaganda|boost_|operation"),
    ("marine", r"nav|ship|submarine|convoy|sub_|carrier|fleet|screen|capital|mine|dockyard|sortie|critical|repair_speed|amphib|invasion|positioning|sea"),
    ("aviation", r"^air|_air|air_|bomb|ace|cas_|paradrop|strategic"),
    ("recherche et doctrine", r"research|doctrine|mastery|breakthrough_progress|scientist|project|experience_loss|design"),
    ("industrie et construction", r"production|factory|industrial|construct|building|conversion|line_change|efficiency|equipment_c|cost_factor|license|resource|energy|coal|fuel|slots|consumer|repair"),
    ("commerce et diplomatie", r"trade|lend|opinion|justify|wargoal|tension|faction|diplomacy|guarantee|volunteer|subject|autonomy|market|embargo|influence|call_|license"),
    ("politique", r"political|stability|war_support|drift|party|ideolog|advisor|minister|law|surrender|election|acceptance|coup|power|_cost"),
    ("terre", r"army|land|org|attack|defen|speed|planning|entrench|dig_in|recon|supply|attrition|training|experience|conscription|manpower|division|unit|leader|command|combat|breakthrough|armor|artillery|infantry|motor|special_forces|terrain|winter|heat|reinforce|coordination|initiative|max_"),
]


def domain(name):
    return next((d for d, rx in DOMAINS if re.search(rx, name)), "autre")


def code_text():
    skip = ("dashboard", "plots", "dossier", "inventory", "coverage_script", "audit", "viewer", "animate", "schema")
    return "\n".join(open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(ROOT, "hoi", "*.py"))
                     if not any(s in os.path.basename(p) for s in skip))


def patterns(code):
    """Motifs des noms composés dans le code : f"production_speed_{kind}_factor"."""
    out = []
    for lit in re.findall(r'f"([a-zA-Z_{}\[\]\'.()0-9]*_[a-zA-Z_{}\[\]\'.()0-9]*)"', code):
        if "{" in lit and len(re.sub(r"\{[^}]*\}", "", lit)) >= 6:
            out.append(re.compile("^" + "".join(".+" if x.startswith("{") else re.escape(x) for x in re.split(r"(\{[^}]*\})", lit)) + "$"))
    return out


def active(w, c):
    """(nom du modificateur, origine) portés aujourd'hui par le pays."""
    from clausewitz import get, items
    from hoi import characters, modifiers as m
    for tech in c.techs:
        for k, v in items(w.c.technologies.get(tech, [])):
            if not isinstance(v, list) and k not in ("start_year", "research_cost", "doctrine", "xp_research_type", "xp_boost_cost",
                                                     "force_use_small_tech_layout", "show_equipment_icon", "show_effect_as_desc",
                                                     "desc", "enable_building", "ai_research_weights", "xor", "is_special_project_tech", "special_project_specialization", "doctrine_name"):
                yield k, v, f"technologie {tech}"
    for idea in c.ideas:
        body = w.c.ideas.get(idea, (None, []))[1]
        for k, v in items(get(body, "modifier", [])):
            yield k, v, f"idée {idea}"
        for k, v in items(get(body, "research_bonus", [])):
            yield "research_bonus:" + k, v, f"idée {idea}"
        for k, v in items(get(body, "equipment_bonus", [])):
            yield "equipment_bonus", v, f"idée {idea}"
        for tm in ("targeted_modifier",):
            for k, v in items(body, tm):
                yield "targeted_modifier", v, f"idée {idea}"
    for name in c.dynamic:
        for k, v in items(w.c.dynamic_modifiers.get(name, [])):
            if k not in ("enable", "icon", "remove_trigger", "attacker_modifier"):
                yield k, v, f"dynamique {name}"
    for k, v in characters.modifiers(w, c).items():
        yield k, v, "chef ou conseiller"
    for dkey, st in c.decisions.items():
        found = w.c.decisions.get(dkey[0] if isinstance(dkey, tuple) else dkey)
        if found and st.get("running"):
            for k, v in items(get(found[1], "modifier", [])):
                yield k, v, f"décision {dkey}"


def play(end, seed):
    from hoi.engine import Engine                                # d'abord le moteur : modifiers seul crée un import circulaire
    from hoi.setup import new_world
    from hoi.world import Settings
    from hoi import modifiers as m
    asked, real = Counter(), m.total

    def spy(w, c, *names):
        asked.update(names)
        return real(w, c, *names)
    for mod in list(sys.modules.values()):                       # `from .modifiers import total` a copié la fonction
        if getattr(mod, "__name__", "").startswith("hoi") and getattr(mod, "total", None) is real:
            mod.total = spy
    w = new_world(Settings(seed=seed, historical=True, player=None), journal=False)
    for mod in list(sys.modules.values()):
        if getattr(mod, "__name__", "").startswith("hoi") and getattr(mod, "total", None) is real:
            mod.total = spy
    e = Engine(w)
    e.start()
    months, sources, size = Counter(), defaultdict(Counter), defaultdict(float)
    while w.date < end:
        if w.date.day == 1:
            for t in MAJORS:
                seen = set()
                for k, v, src in active(w, w.countries[t]):
                    sources[k][src] += 1
                    try:
                        size[k] = max(size[k], abs(float(v)))
                    except (TypeError, ValueError):
                        pass
                    seen.add(k)
                months.update(seen)
        e.day()
    return asked, months, sources, size, w


def scripts(c):
    from hoi.coverage_script import scan
    s = scan(c)
    return {kind: [(n, u, sorted(s.where[kind][n])[:3]) for n, u in s.uses[kind].most_common()
                   if s.classify(kind, n) not in ("interprété", "affichage")] for kind in s.uses}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default="1941-01-01")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    asked, months, sources, size, w = play(dt.date.fromisoformat(a.end), a.seed)
    code = code_text()
    pats = patterns(code)
    words = set(re.findall(r"[A-Za-z_0-9]+", code))
    known = lambda k: k in asked or k in words or k.split(":")[0] in words and ":" in k or any(p.match(k) for p in pats)
    missing = [dict(nom=k, domaine=domain(k), mois_pays=n, taille=size[k], origines=[s for s, _ in sources[k].most_common(4)])
               for k, n in months.most_common() if not known(k)]
    total_w, read_w = sum(months.values()), sum(n for k, n in months.items() if known(k))
    blocks = {b: d for b, d in w.c.defines.items() if isinstance(d, dict)}
    defines = {b: sorted(k for k in d if k not in words) for b, d in blocks.items()}
    out = dict(fin=a.end, modificateurs=dict(actifs=len(months), lus=sum(known(k) for k in months),
                                             part_ponderee=read_w / max(1, total_w), absents=missing),
               constantes={b: dict(total=len(blocks[b]), absentes=v) for b, v in defines.items()})
    try:
        out["script"] = scripts(w.c)
    except Exception as exc:                                     # le balayage des scripts reste dans hoi.coverage_script
        out["script"] = {"erreur": repr(exc)}
    with open(os.path.join(ROOT, "output", "audit_mecaniques.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    by = defaultdict(list)
    for r in missing:
        by[r["domaine"]].append(r)
    L = ["# Mécaniques du jeu que le moteur ne lit pas", "",
         f"Généré par `tools/audit_mecaniques.py` (partie d'Athena jusqu'au {a.end}).", "",
         f"Modificateurs actifs chez les sept puissances : {len(months)}, dont {out['modificateurs']['lus']} lus "
         f"({100 * read_w / max(1, total_w):.0f} % en mois-pays). Un nom lu peut encore être mal appliqué.", ""]
    for d, rows in sorted(by.items(), key=lambda x: -sum(r["mois_pays"] for r in x[1])):
        L += [f"## {d} : {len(rows)} absents", "", "| Modificateur | Mois-pays | Taille max | Origine |", "|---|---:|---:|---|"]
        L += [f"| `{r['nom']}` | {r['mois_pays']} | {r['taille']:g} | {', '.join(r['origines'][:2])} |" for r in rows] + [""]
    with open(os.path.join(ROOT, "notes", "AUDIT_MECANIQUES.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L))
    print(f"modificateurs : {out['modificateurs']['lus']}/{len(months)} lus, {100 * read_w / max(1, total_w):.1f} % pondéré")
    print({d: len(r) for d, r in by.items()})
    print({b: f"{len(v['absentes'])}/{v['total']}" for b, v in out["constantes"].items()})


if __name__ == "__main__":
    main()
