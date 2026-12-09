"""Arbre à checkpoints dont les nœuds sont notés par ROLLOUT jusqu'à l'échéance (et non par un score intermédiaire).

Défaut de l'ancien arbre (continuous_tree) : un nœud était classé sur un indicateur au point de contrôle (usines, conquêtes
précoces), qui prédit mal la valeur finale ; la branche optimale pouvait être éliminée (papier, Remarque « myopie »).
Correction : la valeur d'un nœud est l'estimation de J en continuant sa politique jusqu'à l'échéance, sur R graines
communes ; on garde les meilleurs (élimination successive), puis on raffine la politique de la phase suivante.

Un nœud = (chemin de politiques par phase, checkpoint du moteur à la date de phase). Le préfixe n'est simulé qu'une fois.
"""
from __future__ import annotations

import copy
import datetime as dt
import os
import pickle
import random
from concurrent.futures import ProcessPoolExecutor

TAG = "GER"


def _advance(eng, until, tag=TAG):
    w = eng.w
    while w.date < until:
        eng.day()
        if w.countries[tag].capitulated or not w.owned.get(tag):
            break


def result_of(eng, tag=TAG) -> dict:
    """Résultat au format attendu par `objective.outcome_vector`."""
    w = eng.w
    friends = {tag} | set(w.allies(tag))
    caps = [dict(date=str(d), loser=l, victor=v, credited=v in friends) for d, l, v in eng.capitulations]
    return {"capitulations": caps, "survived": not w.countries[tag].capitulated and bool(w.owned.get(tag))}


def _new_engine(strategy, seed, tag=TAG):
    from .ai import AI
    from .engine import Engine
    from .player import Player
    from .setup import new_world
    from .world import Settings
    w = new_world(Settings(seed=seed, historical=True, player=tag), journal=False)
    ai = AI(w)
    player = Player(ai, dict(strategy))
    eng = Engine(w, ai, {tag: player})
    eng.start()
    return eng


def _reseed(eng, seed):
    """Autre futur à partir du même état : nouvelles suites aléatoires du monde et du combat."""
    eng.w.rng = random.Random(seed)
    th = getattr(eng, "theatre", None)
    if th is not None:
        th._combat_rng = random.Random(seed % (2 ** 31))


def z_score(eng, end, tag=TAG) -> float:
    """Score Z de l'objectif de l'Allemagne (hoi/objective_ger.py, papier : éq. peace_obj)."""
    from . import objective_ger
    return objective_ger.get().score(eng, end)


def mean_cvar(scores, eta=0.30, alpha=0.25):
    """J = (1-η)·moyenne + η·CVaR_α sur des graines hors sélection (définition unique : objective_ger.mean_cvar)."""
    from . import objective_ger
    return objective_ger.mean_cvar(scores, eta, alpha)


def seg_task(args):
    """(clé, stratégie de la phase, graine, date de fin, checkpoint parent ou None, checkpoint de sortie)."""
    key, strat, seed, end_iso, parent, out = args
    if parent is None:
        eng = _new_engine(strat, seed)
    else:
        with open(parent, "rb") as f:
            eng = pickle.load(f)
        eng.policies[TAG].update_strategy(strat)
    _advance(eng, dt.date.fromisoformat(end_iso))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        pickle.dump(eng, f, protocol=pickle.HIGHEST_PROTOCOL)
    return key, out


def rollout_task(args):
    """Continue le nœud jusqu'à l'échéance avec sa politique ; renvoie le score de ω (0..1) pour cette graine."""
    ckpt, seed, end_iso, omega = args
    with open(ckpt, "rb") as f:
        eng = pickle.load(f)
    _reseed(eng, seed)
    end = dt.date.fromisoformat(end_iso)
    _advance(eng, end)
    return z_score(eng, end)


def full_task(args):
    """Rejoue de 1936 une politique par phases (liste de stratégies, dates de bascule) sur une graine ; score de ω."""
    patches, switches, seed, end_iso, omega = args
    eng = _new_engine(patches[0], seed)
    pl = eng.policies[TAG]
    w = eng.w
    end = dt.date.fromisoformat(end_iso)
    sw = [dt.date.fromisoformat(s) for s in switches]
    k = 0
    while w.date < end:
        if k < len(sw) and w.date >= sw[k]:
            k += 1
            if k < len(patches):
                pl.update_strategy(patches[k])
        eng.day()
        if w.countries[TAG].capitulated or not w.owned.get(TAG):
            break
    return z_score(eng, end)


def _mean(xs):
    return sum(xs) / len(xs)


def cut_date(base_iso, jitter_days, key, seed, prev_iso=None):
    """Date de coupe d'un nœud : la date de phase `base` décalée d'un entier uniforme dans [-jitter, +jitter] jours (tirage
    déterministe en (graine, clé du nœud)), et strictement après la date de coupe du parent. jitter = 0 : date fixe."""
    base = dt.date.fromisoformat(base_iso)
    if jitter_days > 0:
        base = base + dt.timedelta(days=random.Random(f"{seed}/{key}").randint(-jitter_days, jitter_days))
    if prev_iso is not None:
        base = max(base, dt.date.fromisoformat(prev_iso) + dt.timedelta(days=1))
    return base.isoformat()


def tree_search(omega, switches, n_root, beam, children, rollouts, seeds, workdir, workers, progress=None, seed=7, jitter_days=0):
    """Arbre à rollouts. `switches` : dates de bascule de phase (ex. 1938-01-01, 1939-07-01) ; dernière phase = jusqu'à l'échéance.

    `jitter_days` > 0 : dates de coupe aléatoires, tirées par nœud autour de `switches` (les nœuds sont comparables car notés à
    l'échéance) ; le chemin final est rejoué avec les dates de coupe de son propre nœud.

    Retourne (meilleur chemin = liste de stratégies, valeur estimée, journal des phases).
    """
    from .continuous_tree import _retune_continuous, _sample_full_day1
    end = omega['deadline']
    log = []
    frontier = []                                    # nœuds : dict(path, ckpt, value)
    roots = _sample_full_day1(n_root, seed=seed)
    with ProcessPoolExecutor(workers) as ex:
        base_seed = 1
        for phase in range(len(switches) + 1):
            if phase == 0:
                cands = [dict(path=[s], parent=None, key=f"p0_{i}", sw=[]) for i, s in enumerate(roots)]
            else:
                cands = []
                for node in frontier:
                    kids = _retune_continuous(node["path"][-1], children, phase, seed + 31 * phase)
                    for j, s in enumerate(kids):
                        cands.append(dict(path=node["path"] + [s], parent=node["ckpt"], key=f"{node['key']}_{phase}_{j}", sw=list(node["sw"])))
            if phase < len(switches):
                for c in cands:
                    c["sw"].append(cut_date(switches[phase], jitter_days, c["key"], seed, c["sw"][-1] if c["sw"] else None))
                out = list(ex.map(seg_task, [(c["key"], c["path"][-1], base_seed, c["sw"][phase], c["parent"],
                                              os.path.join(workdir, c["key"] + ".pkl")) for c in cands]))
                ck = dict(out)
                for c in cands:
                    c["ckpt"] = ck[c["key"]]
                jobs = [(c["ckpt"], 1000 * phase + r + 1, end, omega) for c in cands for r in range(rollouts)]
            else:                                       # dernière phase : le « nœud » est le chemin complet, évalué de 1936
                jobs = None
            if jobs is not None:
                sc = list(ex.map(rollout_task, jobs))
                for i, c in enumerate(cands):
                    c["value"] = _mean(sc[i * rollouts:(i + 1) * rollouts])
                cands.sort(key=lambda c: -c["value"])
                keep = beam if phase < len(switches) - 1 else max(1, beam // 2)
                frontier = cands[:keep]
            else:
                full = [(c["path"], c["sw"], 500 + r, end, omega) for c in cands for r in range(rollouts)]
                sc = list(ex.map(full_task, full))
                for i, c in enumerate(cands):
                    c["value"] = _mean(sc[i * rollouts:(i + 1) * rollouts])
                cands.sort(key=lambda c: -c["value"])
                frontier = cands[:1]
            log.append(dict(phase=phase, n=len(cands), best=cands[0]["value"], values=[round(c["value"], 4) for c in cands]
                            if phase < len(switches) or True else None))
            if progress:
                progress(f"phase {phase}: {len(cands)} nœuds, meilleur {cands[0]['value']:.4f}")
    best = frontier[0]
    return best["path"], best["value"], log


def flat_search(omega, n_cand, seeds_per, workers, progress=None, seed=7):
    """Recherche à plat de même budget : chaque candidat est joué de 1936 à l'échéance sur `seeds_per` graines."""
    from .continuous_tree import _sample_full_day1
    cands = _sample_full_day1(n_cand, seed=seed)
    with ProcessPoolExecutor(workers) as ex:
        jobs = [([c], [], 500 + r, omega['deadline'], omega) for c in cands for r in range(seeds_per)]
        sc = list(ex.map(full_task, jobs))
    vals = [_mean(sc[i * seeds_per:(i + 1) * seeds_per]) for i in range(len(cands))]
    best = max(range(len(cands)), key=lambda i: vals[i])
    return cands[best], vals[best], vals
