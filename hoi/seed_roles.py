"""Carnet de graines (lot A2 de PLAN_V8) : une graine ne sert qu'à un seul rôle, et chaque accès au rôle « test » est journalisé.

Papier : « Statistical meaning of a funnel » et « Winner's curse » : une valeur rapportée doit être estimée sur des graines
qui n'ont pas servi à choisir la politique. Trois rôles :

    search   génération et réglage des candidats (jamais rapportés)
    select   choix parmi les candidats, passes de l'entonnoir, arrêt (tests de stagnation)
    test     estimation finale rapportée ; chaque tirage doit déclarer son but et reste dans le journal

Les tirages sont déterministes (flot de graines dérivé d'une graine maître et d'un compteur) : le même carnet et le même ordre
d'appels redonnent les mêmes graines. Le carnet est enregistré sur disque pour survivre à un redémarrage.
"""
from __future__ import annotations

import datetime as dt
import json
import os

import numpy as np

ROLES = ("search", "select", "test")
MAX_SEED = 2**31 - 1


class SeedReuse(Exception):
    """Une graine est utilisée dans un rôle différent de celui qui lui a été attribué."""


def _nth_seed(master: int, k: int) -> int:
    """k-ième graine du flot (indépendante du rôle) : entier dans [1, 2³¹−1)."""
    state = np.random.SeedSequence([int(master), int(k)]).generate_state(1, dtype=np.uint32)[0]
    return int(state % (MAX_SEED - 1)) + 1


class SeedBook:
    def __init__(self, path: str | None = None, master: int = 20261208):
        self.path = path
        self.master = int(master)
        self.next = 0
        self.roles: dict[str, list[int]] = {r: [] for r in ROLES}
        self.journal: list[dict] = []
        if path and os.path.exists(path):
            d = json.load(open(path, encoding="utf-8"))
            if int(d["master"]) != self.master:
                raise ValueError("carnet enregistré avec une autre graine maître")
            self.next, self.roles, self.journal = int(d["next"]), {r: list(d["roles"].get(r, [])) for r in ROLES}, list(d["journal"])
        self._owner = {s: r for r, ss in self.roles.items() for s in ss}

    # --- consultation -----------------------------------------------------------------------------------------------
    def role_of(self, seed: int) -> str | None:
        return self._owner.get(int(seed))

    def used(self, role: str) -> set[int]:
        return set(self.roles[self._check_role(role)])

    def check_disjoint(self) -> None:
        seen: dict[int, str] = {}
        for r, ss in self.roles.items():
            for s in ss:
                if s in seen and seen[s] != r:
                    raise SeedReuse(f"graine {s} dans les rôles {seen[s]} et {r}")
                seen[s] = r

    # --- écriture ---------------------------------------------------------------------------------------------------
    def draw(self, role: str, n: int, purpose: str = "") -> list[int]:
        """n graines jamais distribuées auparavant, attribuées à `role`. Pour « test », `purpose` est obligatoire."""
        role = self._check_role(role)
        if n < 1:
            raise ValueError("n >= 1")
        if role == "test" and not purpose.strip():
            raise ValueError("un tirage « test » doit déclarer son but (purpose)")
        out: list[int] = []
        while len(out) < n:
            s = _nth_seed(self.master, self.next)
            self.next += 1
            if s in self._owner:                       # déjà utilisée (tirage ou graine historique réservée)
                continue
            self._owner[s] = role
            self.roles[role].append(s)
            out.append(s)
        self._log(role, out, purpose or "tirage")
        self._save()
        return out

    def reserve(self, role: str, seeds, purpose: str = "graines historiques") -> None:
        """Enregistre des graines déjà utilisées auparavant (anciennes campagnes) sous un rôle, pour ne plus les redistribuer."""
        role = self._check_role(role)
        new = []
        for s in map(int, seeds):
            cur = self._owner.get(s)
            if cur is not None and cur != role:
                raise SeedReuse(f"graine {s} déjà au rôle {cur}, demandée au rôle {role}")
            if cur is None:
                self._owner[s] = role
                self.roles[role].append(s)
                new.append(s)
        if new:
            self._log(role, new, purpose)
            self._save()

    def require(self, role: str, seeds, what: str = "") -> None:
        """Garde : lève SeedReuse si une graine n'appartient pas au rôle demandé (à appeler avant d'utiliser des graines)."""
        role = self._check_role(role)
        for s in map(int, seeds):
            cur = self._owner.get(s)
            if cur != role:
                raise SeedReuse(f"{what or 'usage'} : la graine {s} est {'au rôle ' + cur if cur else 'inconnue du carnet'}, attendue au rôle {role}")

    def test_journal(self) -> list[dict]:
        return [e for e in self.journal if e["role"] == "test"]

    # --- interne ----------------------------------------------------------------------------------------------------
    @staticmethod
    def _check_role(role: str) -> str:
        if role not in ROLES:
            raise ValueError(f"rôle inconnu : {role} (attendu : {', '.join(ROLES)})")
        return role

    def _log(self, role: str, seeds, purpose: str) -> None:
        self.journal.append(dict(t=dt.datetime.now().isoformat(timespec="seconds"), role=role, seeds=list(map(int, seeds)), purpose=purpose))

    def _save(self) -> None:
        if not self.path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + ".tmp"
        json.dump(dict(master=self.master, next=self.next, roles=self.roles, journal=self.journal), open(tmp, "w", encoding="utf-8"))
        os.replace(tmp, self.path)                      # écriture atomique
