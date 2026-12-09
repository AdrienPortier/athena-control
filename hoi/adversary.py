"""Adversaires (porte ouverte, PLAN_V3 §6) : qui contrôle les pays qui ne sont pas le joueur.

L'interface est volontairement minimale : un `Adversary` fournit au moteur un dictionnaire de politiques pour certains
pays (les autres restent à l'IA native). Deux implémentations existent :
  - `NativeAdversary` : tout est à l'IA native (comportement actuel, aucune politique ajoutée) ;
  - `PassiveAdversary` : les pays choisis ne déclarent aucune guerre et ne choisissent aucun focus (adversaire factice,
    utile pour tester l'ouverture vers un mode non historique ou des adversaires qui ne sont pas l'IA).
Un adversaire humain (joueurs réels) est un travail à part : il aurait la même interface, avec des décisions reçues de l'extérieur.
"""
from __future__ import annotations

from typing import Protocol


class Adversary(Protocol):
    def policies(self, world, ai, tags) -> dict: ...


class NativeAdversary:
    name = "native"

    def policies(self, world, ai, tags) -> dict:
        return {}


class PassivePolicy:
    """Politique inerte : aucun focus, aucune guerre ; tout le reste est délégué à l'IA native."""
    ai_wars = False

    def __init__(self, ai):
        self.ai = ai

    def choose_focus(self, country):
        return None

    def __getattr__(self, name):
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        ai = self.__dict__.get("ai")
        if ai is None:
            raise AttributeError(name)
        return getattr(ai, name)


class PassiveAdversary:
    name = "passive"

    def __init__(self, tags=None):
        self.tags = None if tags is None else set(tags)

    def policies(self, world, ai, tags) -> dict:
        chosen = tags if self.tags is None else [t for t in tags if t in self.tags]
        return {t: PassivePolicy(ai) for t in chosen}


class ParametricPolicy(PassivePolicy):
    """Adversaire paramétré par un comportement β ∈ [0, 1] (papier, § opposing players) : β = agressivité.

    Chaque mois, pour chaque pays contrôlé, un tirage déterministe (indépendant de PYTHONHASHSEED : crc32 de (graine, pays, année, mois))
    décide si le pays peut déclarer des guerres (`ai_wars`) et s'il choisit un focus ce mois-ci, avec probabilité β.
    β = 1 : l'IA native ; β = 0 : l'adversaire passif ; entre les deux, un adversaire qui agit par intermittence (plans variables)."""

    def __init__(self, ai, beta, tag, seed=0):
        super().__init__(ai)
        self.beta, self.tag, self.seed = float(beta), tag, int(seed)

    def _u(self, salt):
        import zlib
        d = self.ai.w.date
        h = zlib.crc32(f"{self.seed}|{self.tag}|{d.year}|{d.month}|{salt}".encode())
        return (h & 0xFFFFFFFF) / 2**32

    @property
    def ai_wars(self):
        return self._u("war") < self.beta

    def choose_focus(self, country):
        return self.ai.choose_focus(country) if self._u("focus") < self.beta else None


class ParametricAdversary:
    name = "parametric"

    def __init__(self, beta, tags=None, seed=0):
        self.beta, self.seed = float(beta), int(seed)
        self.tags = None if tags is None else set(tags)

    def policies(self, world, ai, tags) -> dict:
        chosen = tags if self.tags is None else [t for t in tags if t in self.tags]
        return {t: ParametricPolicy(ai, self.beta, t, self.seed) for t in chosen}


def build_engine(world, player_policies: dict, adversary: Adversary | None = None, ai=None):
    """Moteur avec les politiques du joueur et celles de l'adversaire (sans écraser celles du joueur)."""
    from .ai import AI
    from .engine import Engine
    ai = ai or AI(world)
    adv = (adversary or NativeAdversary()).policies(world, ai, [t for t in world.countries if t not in player_policies])
    pol = dict(adv)
    pol.update(player_policies)
    return Engine(world, ai, pol)
