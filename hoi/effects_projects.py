"""Script effects and conditions of special projects, scientists and nuclear weapons (lot 7.6).

A scientist is a character scope (`ctx.this` is a `characters.Char`; every_scientist, random_scientist, any_scientist
walk the scientists of the current country). Inside a project, scripts see the project through `ctx.temps["__sp"]`
(`FROM = { add_project_progress_ratio = ... }`, `has_project_flag`), the main scientist as `var:scientist` and the
facility state as `var:facility_state`. The model is in `projects.py` (assumptions there).
"""
from clausewitz import get, items, values

from . import characters as C
from . import projects as P
from .arsenal import num
from .effects import country_effect, state_effect
from .script import DEFERRED, COLLECTIONS, check, compare, effect, run, trigger, state_of


def _num(ctx, token, default=0.0):
    """Number of a token, `constant:...` included (effects_economy._num; imported late, script.py imports this module first)."""
    from .effects_economy import _num as economy_num
    return economy_num(ctx, token, default)


def _argument(ctx, v, *names):
    from .effects_economy import _argument as economy_argument
    return economy_argument(ctx, v, *names)

ASSUMPTIONS = [
    "scientifiques : add_scientist_xp, add_scientist_level, add_scientist_trait, injure_scientist_for_days, "
    "has_scientist_level (level, specialization), is_active_scientist, is_main_scientist, has_scientist_trait ; "
    "any/every/random_scientist parcourent les scientifiques recrutés du pays ; sans `specialization`, le niveau lu "
    "est le plus haut",
    "projets : add_project_progress_ratio (ratio x PROTOTYPE_PHASE_MAX_PROGRESS points, négatif = recul), "
    "add_project_progress (points), set_project_flag / clr_project_flag / has_project_flag agissent sur le projet "
    "courant (rien hors d'un projet), raid_reduce_project_progress_ratio sur le projet de l'installation de l'état ; "
    "les constantes `constant:sp_progress.*` sont lues dans common/script_constants",
    "bombes : add_nuclear_bombs / add_nukes ajoutent au stock du pays ; launch_nuke (state ou province, use_nuke, "
    "nuke_type) : voir projects.launch_nuke ; generate_scientist_character : skills, traits (portraits ignorés)",
]

for _name in ("random_scientist", "add_nukes", "launch_nuke", "add_scientist_xp", "add_scientist_level",
              "generate_scientist_character", "add_nuclear_bombs", "set_project_flag", "add_project_progress_ratio"):
    DEFERRED.pop(_name, None)


# ------------------------------------------------------------------ collections and scopes
def _scientists(ctx, body=None):
    c = ctx.country
    return [] if c is None else P.scientists(ctx.w, c)


def _in_project(ctx, body=None):
    rec = ctx.temps.get("__sp")
    ch = C.char(ctx.w, rec["scientist"]) if rec else None
    return [ch] if ch is not None else []


COLLECTIONS["scientist"] = _scientists
COLLECTIONS["scientist_in_facility"] = _in_project
COLLECTIONS["scientist_in_project"] = _in_project


@effect("var:scientist", "main_scientist")
def _scientist_scope(ctx, v):
    ch = ctx.temps.get("__sp_sci")
    if ch is not None and isinstance(v, list):
        run(ctx.into(ch), v)


@trigger("var:scientist", "main_scientist")
def _scientist_scope_trigger(ctx, op, v):
    ch = ctx.temps.get("__sp_sci")
    if ch is None or not isinstance(v, list):
        return False
    return check(ctx.into(ch), v)


@effect("var:facility_state", "facility_state")
def _facility_scope(ctx, v):
    st = ctx.temps.get("__sp_state")
    if st is not None and isinstance(v, list):
        run(ctx.into(st), v)


@trigger("var:facility_state", "facility_state")
def _facility_scope_trigger(ctx, op, v):
    st = ctx.temps.get("__sp_state")
    if st is None or not isinstance(v, list):
        return False
    return check(ctx.into(st), v)


def _scientist(ctx):
    ch = ctx.this
    return ch if isinstance(ch, C.Char) else None


# ------------------------------------------------------------------ scientist effects
@effect("add_scientist_xp")
def _xp(ctx, v):
    ch = _scientist(ctx)
    if ch is None or not isinstance(v, list):
        return
    spec = get(v, "specialization")
    amount = _num(ctx, get(v, "experience", 0), 0.0)
    r = P.role(ctx.w, ch)
    if r is None:
        return
    for s in ([spec] if spec else list(r["skills"]) or list(P.FACILITY)):
        P.add_xp(ctx.w, ch, s, amount)


@effect("add_scientist_level")
def _level(ctx, v):
    ch = _scientist(ctx)
    if ch is None or not isinstance(v, list):
        return
    P.add_level(ctx.w, ch, get(v, "specialization"), int(_num(ctx, get(v, "level", 1), 1)))


@effect("add_scientist_trait")
def _trait(ctx, v):
    ch = _scientist(ctx)
    r = P.role(ctx.w, ch) if ch is not None else None
    name = v if isinstance(v, str) else get(v, "trait")
    if r is not None and name and name not in r["traits"]:
        r["traits"].append(name)


@effect("injure_scientist_for_days")
def _injure(ctx, v):
    ch = _scientist(ctx)
    if ch is not None:
        P.injure(ctx.w, ch, _num(ctx, v, 0.0))


@country_effect("generate_scientist_character")
def _generate(ctx, c, v):
    if not isinstance(v, list):
        return
    skills = {k: int(num(x, 0)) for k, x in items(get(v, "skills", []))}
    traits = list(values(get(v, "traits", [])))
    P.generate(ctx.w, c, skills, traits)


# ------------------------------------------------------------------ scientist conditions
@trigger("has_scientist_level")
def _has_level(ctx, op, v):
    ch = _scientist(ctx)
    if ch is None or not isinstance(v, list):
        return False
    spec = get(v, "specialization")
    here = P.level(ctx.w, ch, spec)
    ok = True
    for k, o, x in v:
        if k == "level":
            ok = ok and bool(compare(float(here), o, _num(ctx, x, 0.0)))
    return ok


@trigger("is_active_scientist")
def _is_active(ctx, op, v):
    ch = _scientist(ctx)
    r = P.role(ctx.w, ch) if ch is not None else None
    ok = r is not None and not r["retired"] and not ch.dead
    return ok if v != "no" else not ok


@trigger("is_main_scientist")
def _is_main(ctx, op, v):
    ch = _scientist(ctx)
    rec = ctx.temps.get("__sp")
    ok = ch is not None and rec is not None and rec["scientist"] == ch.name
    return ok if v != "no" else not ok


@trigger("has_scientist_trait")
def _has_scientist_trait(ctx, op, v):
    ch = _scientist(ctx)
    r = P.role(ctx.w, ch) if ch is not None else None
    name = v if isinstance(v, str) else get(v, "trait")
    return bool(r and name in r["traits"])


# ------------------------------------------------------------------ project effects and conditions
def _record(ctx):
    rec = ctx.temps.get("__sp")
    if rec is None:
        c = ctx.country
        s = ctx.state
        if s is not None and c is not None:
            return P.active(ctx.w, c.tag).get(s.id)
    return rec


@effect("add_project_progress_ratio")
def _progress_ratio(ctx, v):
    rec = ctx.temps.get("__sp")
    if rec is not None:
        P.add_progress(ctx.w, rec, _num(ctx, v, 0.0) * P.max_progress(ctx.w))


@effect("add_project_progress")
def _progress_points(ctx, v):
    rec = ctx.temps.get("__sp")
    if rec is not None:
        P.add_progress(ctx.w, rec, _num(ctx, v, 0.0))


@effect("set_project_flag")
def _set_flag(ctx, v):
    rec = ctx.temps.get("__sp")
    name = v if isinstance(v, str) else get(v, "flag")
    if rec is not None and name and name not in rec["flags"]:
        rec["flags"].append(name)


@effect("clr_project_flag")
def _clr_flag(ctx, v):
    rec = ctx.temps.get("__sp")
    if rec is not None and v in rec["flags"]:
        rec["flags"].remove(v)


@trigger("has_project_flag")
def _has_flag(ctx, op, v):
    rec = ctx.temps.get("__sp")
    name = v if isinstance(v, str) else get(v, "flag")
    return bool(rec is not None and name in rec["flags"])


@state_effect("raid_reduce_project_progress_ratio")
def _raid_reduce(ctx, s, v):
    owner = s.controller or s.owner
    rec = P.active(ctx.w, owner).get(s.id) if owner else None
    if rec is not None:
        P.add_progress(ctx.w, rec, -_num(ctx, v, 0.0) * P.max_progress(ctx.w))


# ------------------------------------------------------------------ nuclear weapons
@country_effect("add_nuclear_bombs", "add_nukes")
def _add_nukes(ctx, c, v):
    amount = _argument(ctx, v, "amount", "value", "nukes")
    kind = get(v, "type") if isinstance(v, list) else None
    P.add_nukes(ctx.w, c.tag, amount, kind if kind in P.NUKE_KINDS else "nuclear_bomb")


@country_effect("add_design_template_bonus")
def _design_bonus(ctx, c, v):
    if isinstance(v, list):
        P.add_design_bonus(ctx.w, c.tag, get(v, "name"), [x for k, x in items(v) if k == "equipment"],
                           _num(ctx, get(v, "uses", 1), 1), _num(ctx, get(v, "cost_factor", 1.0), 1.0))


@country_effect("launch_nuke")
def _launch(ctx, c, v):
    if not isinstance(v, list):
        return
    target = get(v, "state")
    sid = state_of(ctx, target) if target is not None else None
    sid = getattr(sid, "id", sid)
    province = get(v, "province")
    prov = int(_num(ctx, province, 0)) if province is not None else None
    P.launch_nuke(ctx.w, c.tag, state_id=sid, province=prov, use_nuke=get(v, "use_nuke") == "yes",
                  nuke_type=get(v, "nuke_type", "nuclear_bomb"))
