"""Identité de rejeu : clé de cache par contenu (V3-0).

Cause établie le 2026-12-08 : l'ancien cache nommait les points de reprise par nom de nœud
(`ger_p1_01_HOL.pkl`), sans tenir compte de la graine, de ψ, des stratégies appliquées ni de la
version du moteur. Un fichier d'une exécution antérieure pouvait donc être rechargé sous le même
nom. Le test de reprise (sérialisation + application du patch) est, lui, identique à l'exécution
continue (voir tests/test_replay_identity.py).

La clé ci-dessous dépend de tout ce qui détermine l'état : version du moteur, joueur, graine, ψ,
et la chaîne complète des stratégies par phase.
"""
from __future__ import annotations

import functools
import glob
import hashlib
import json
import os

_PKG = os.path.dirname(os.path.abspath(__file__))


# Modules d'outillage : ils n'influencent aucune trajectoire de simulation (suivi, statistiques, boucle, base de données,
# compilateur de paquet, etc.). Les exclure garde la version du moteur stable quand on les modifie.
NON_ENGINE = frozenset({
    "progress.py", "evaluation.py", "racing.py", "loop.py", "convergence.py", "experiment_db.py", "replay_identity.py",
    "objective.py", "pilot.py", "patchdiff.py", "formula_fit.py", "attribution.py", "rule_search.py", "athena_problem.py",
    "adversary.py", "choices.py", "rules.py", "qd_archive.py", "llm_operator.py",
})


def engine_files() -> list[str]:
    return [fn for fn in sorted(glob.glob(os.path.join(_PKG, "*.py"))) if os.path.basename(fn) not in NON_ENGINE]


@functools.lru_cache(maxsize=1)
def engine_version() -> str:
    """Empreinte du code qui détermine les trajectoires (tous les .py du paquet hoi sauf l'outillage `NON_ENGINE`)."""
    h = hashlib.sha256()
    for fn in engine_files():
        with open(fn, "rb") as f:
            h.update(os.path.basename(fn).encode() + b"\0" + f.read())
    return h.hexdigest()[:12]


def _canon(x):
    return json.dumps(x, sort_keys=True, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))


def _psi_canon(psi):
    if psi is None:
        return None
    if isinstance(psi, dict):
        return {k: round(float(v), 12) for k, v in sorted(psi.items())}
    return [round(float(v), 12) for v in psi]


def ckpt_key(tag: str, seed: int, psi, chain: list[dict], end_iso: str, version: str | None = None) -> str:
    """Clé de contenu d'un point de reprise : (moteur, joueur, graine, ψ, stratégies jusqu'ici, date)."""
    payload = _canon({"v": version or engine_version(), "tag": tag, "seed": seed,
                      "psi": _psi_canon(psi),
                      "chain": chain, "end": end_iso})
    return hashlib.sha256(payload.encode()).hexdigest()[:20]
