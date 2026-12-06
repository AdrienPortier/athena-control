"""Civil-war script interface: add_civil_war_target and the conditions has_civil_war, civil_war_involved_tag,
is_in_civil_war (lot 1.5). The split itself (`start_civil_war`) is in civil_war.py (ses ASSUMPTIONS valent aussi). Rules read of the game files:
`start_civil_war` 287 uses, `add_civil_war_target` 24 (always right after a `declare_war_on type = civil_war`),
`has_civil_war` 940 (almost always `= no`); `civil_war_involved_tag`, `civil_war_target` and `is_in_civil_war` appear
in no file of common/, events/ or history/ of 1.20.1 (ASSUMPTIONS)."""
from .script import DEFERRED, resolve
from .effects import country_effect
from .triggers import country_trigger, yes
from .world import Country

ASSUMPTIONS = [
    "add_civil_war_target : désigne l'autre camp de la guerre civile du pays courant ; si aucune guerre civile n'est "
    "enregistrée et que la cible existe, la paire est enregistrée (la guerre elle-même vient de declare_war_on)",
    "has_civil_war : vrai tant qu'une guerre civile enregistrée est en cours pour le pays (origine ou rebelle) ; "
    "civil_war_involved_tag = TAG : l'adversaire est ce tag ou a ce original_tag ; is_in_civil_war : alias de "
    "has_civil_war (absent des fichiers du jeu, ajouté par prudence)",
]

DEFERRED.pop("add_civil_war_target", None)


@country_effect("add_civil_war_target")
def _add_target(ctx, c, v):
    obj = resolve(ctx, v) if isinstance(v, str) else None
    tag = obj.tag if isinstance(obj, Country) else (v if isinstance(v, str) and v.isupper() else None)
    if tag is None:
        ctx.w.errors["add_civil_war_target without target"] += 1
        return
    from . import civil_war
    civil_war.add_target(ctx.w, c.tag, tag)


@country_trigger("has_civil_war", "is_in_civil_war")
def _has_civil_war(ctx, c, op, v):
    from . import civil_war
    return yes(v, bool(civil_war.active_wars(ctx.w, c.tag)))


@country_trigger("civil_war_involved_tag")
def _involved(ctx, c, op, v):
    from . import civil_war
    obj = resolve(ctx, v) if isinstance(v, str) else None
    want = obj.tag if isinstance(obj, Country) else v
    for t in civil_war.opponents(ctx.w, c.tag):
        if t == want or (t in ctx.w.countries and ctx.w.countries[t].original_tag == want):
            return True
    return False
