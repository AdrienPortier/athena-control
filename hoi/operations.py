"""Special projects, intelligence agency operations, paradrops and raids (lots 7.5, 7.6, 8.4).

Reads special projects (`common/special_projects/projects/*.txt`, `common/script_constants/special_project_constants.txt`)
and agency operations (`common/operations/*.txt`), and executes the weekly cycles on a `World` (and `Theatre`).
"""
import math

import gamedata as g
from clausewitz import get, items, parse_file, values

from . import air, air_doctrine, effects_economy, fuel, intel
from .arsenal import arsenal, num
from .content import each
from .geography import geography
from .script import EFFECTS, Ctx, check, run

COLLABORATION_DEFAULT_GAIN = 0.30
RAID_DAMAGE_BUILDINGS = (
    "arms_factory", "industrial_complex", "dockyard", "synthetic_refinery",
    "fuel_silo", "rocket_site", "nuclear_reactor", "air_base",
    "infrastructure", "anti_air_building",
)

_SP_TIMES = {}
_SPECIAL_PROJECTS = {}
_OPERATIONS = {}


def state(w):
    """Operations state stored on `w.operations` (created on first use, pickle-safe)."""
    s = getattr(w, "operations", None)
    if s is None:
        s = dict(projects={}, operations=[], paradrops=[], raids=[], collaboration={})
        w.operations = s
    return s


# ------------------------------------------------------------------ special projects (lot 7.6)
def _sp_times():
    if not _SP_TIMES:
        tree = parse_file(g.path("common", "script_constants", "special_project_constants.txt"))
        proto = get(get(tree, "sp_time", []), "prototype", [])
        for k, v in items(proto):
            try:
                _SP_TIMES[f"sp_time.prototype.{k}"] = float(v)
            except (TypeError, ValueError):
                pass
    return _SP_TIMES


def _resolve_sp_time(val):
    if isinstance(val, str):
        times = _sp_times()
        if val in times:
            return times[val]
    return float(num(val, 60.0))


def special_projects():
    """project_id -> dict(id, specialization, breakthrough_cost, prototype_time, project_output, allowed, available)."""
    if not _SPECIAL_PROJECTS:
        for _, root in each("common", "special_projects", "projects", "*.txt"):
            for name, body in items(root):
                if not isinstance(body, list):
                    continue
                cost = {}
                for k, v in items(get(body, "breakthrough_cost") or []):
                    try:
                        cost[k] = float(v)
                    except (TypeError, ValueError):
                        pass
                _SPECIAL_PROJECTS[name] = dict(
                    id=name,
                    specialization=get(body, "specialization"),
                    breakthrough_cost=cost,
                    prototype_time=_resolve_sp_time(get(body, "prototype_time")),
                    project_output=get(body, "project_output") or [],
                    allowed=get(body, "allowed") or [],
                    available=get(body, "available") or [],
                    body=body,
                )
    return _SPECIAL_PROJECTS


def start_project(w, tag, project_id):
    """Start a special project for `tag` if legal and breakthrough points suffice; returns True on start."""
    c = w.countries.get(tag)
    proj = special_projects().get(project_id)
    if c is None or proj is None:
        return False
    active = state(w)["projects"].get(tag, {})
    if project_id in c.projects or project_id in active:
        return False
    if proj["allowed"] and check(Ctx(w, c), proj["allowed"]) is not True:
        return False
    if proj["available"] and check(Ctx(w, c, froms=(c,)), proj["available"]) is not True:
        return False
    for spec, cost in proj["breakthrough_cost"].items():
        if c.breakthrough_points.get(spec, 0) < cost:
            return False
    for spec, cost in proj["breakthrough_cost"].items():
        c.breakthrough_points[spec] = c.breakthrough_points.get(spec, 0) - (int(cost) if cost == int(cost) else cost)
    state(w)["projects"].setdefault(tag, {})[project_id] = dict(
        days=0.0,
        total=float(proj["prototype_time"]),
        spec=proj["specialization"],
    )
    return True


def _complete_project(w, c, project_id, proj):
    if project_id in effects_economy.projects(w.c):
        EFFECTS["complete_special_project"](Ctx(w, c), "sp:" + project_id)
    elif project_id not in c.projects:
        c.projects.add(project_id)
        output = proj.get("project_output") or []
        a = arsenal(w.c)
        enabled = [x for _, block in items(output, "enable_equipments") for x in values(block)]
        pseudo = "sp:" + project_id
        a.enables[pseudo] = enabled
        c.techs.add(pseudo)
        c.tech_mods = None
        c.design_cache.clear()
        effects = get(output, "country_effects")
        if isinstance(effects, list):
            run(Ctx(w, c), effects)
    w.log(c.tag, "research", "special_project_done", project_id)


def weekly_projects(w):
    """Advance active special projects by 7 days and apply outputs upon completion."""
    projs = special_projects()
    all_active = state(w)["projects"]
    for tag in sorted(all_active):
        c = w.countries.get(tag)
        if c is None:
            continue
        active = all_active[tag]
        for project_id in list(active):
            rec = active[project_id]
            rec["days"] += 7.0
            if rec["days"] >= rec["total"]:
                del active[project_id]
                _complete_project(w, c, project_id, projs.get(project_id, {}))


# ------------------------------------------------------------------ agency operations (lot 8.4)
def agency_operations():
    """op_id -> dict(id, days, operatives, network_strength, cost_multiplier, allowed, available, outcome_execute)."""
    if not _OPERATIONS:
        for _, root in each("common", "operations", "*.txt"):
            for name, body in items(root):
                if not isinstance(body, list):
                    continue
                _OPERATIONS[name] = dict(
                    id=name,
                    days=float(num(get(body, "days"), 30.0)),
                    operatives=max(1, int(num(get(body, "operatives"), 1.0))),
                    network_strength=float(num(get(body, "network_strength"), 0.0)),
                    cost_multiplier=float(num(get(body, "cost_multiplier"), 1.0)),
                    allowed=get(body, "allowed") or [],
                    available=get(body, "available") or [],
                    outcome_execute=get(body, "outcome_execute") or [],
                    body=body,
                )
    return _OPERATIONS


def start_operation(w, tag, target, op_id):
    """Start an intelligence operation by `tag` against `target`; returns True when launched."""
    c = w.countries.get(tag)
    op = agency_operations().get(op_id)
    if c is None or op is None or target not in w.countries or tag == target:
        return False
    if not intel.has_agency(c):
        return False
    if op["network_strength"] > 0 and intel.network_strength(c, target) < op["network_strength"]:
        return False
    busy = {oid for rec in state(w)["operations"] for oid in rec["operative_ids"]}
    free_ops = [o for o in intel.operatives(c, active_only=True) if o.id not in busy]
    if len(free_ops) < op["operatives"]:
        return False
    ctx = Ctx(w, c, froms=(target,))
    if op["allowed"] and check(ctx, op["allowed"]) is not True:
        return False
    if op["available"] and check(ctx, op["available"]) is not True:
        return False
    state(w)["operations"].append(dict(
        tag=tag,
        target=target,
        op_id=op_id,
        days=0.0,
        total=op["days"],
        operative_ids=[o.id for o in free_ops[:op["operatives"]]],
    ))
    return True


def _sync_collaboration(w, tag, target, delta=0.0):
    c = w.countries[tag]
    if delta:
        intel.add_collaboration(c, target, delta)
    val = min(1.0, max(0.0, intel.collaboration(c, target)))
    state(w)["collaboration"][(tag, target)] = val
    return val


def weekly_operations(w):
    """Advance active agency operations by 7 days, releasing operatives and executing outcomes on completion."""
    ops_defs = agency_operations()
    active = state(w)["operations"]
    remaining = []
    for rec in active:
        rec["days"] += 7.0
        if rec["days"] < rec["total"]:
            remaining.append(rec)
            continue
        tag, target, op_id = rec["tag"], rec["target"], rec["op_id"]
        c = w.countries.get(tag)
        if c is None or target not in w.countries:
            continue
        op = ops_defs.get(op_id)
        before = intel.collaboration(c, target)
        if op and op["outcome_execute"]:
            run(Ctx(w, c, froms=(target,)), op["outcome_execute"])
        after = intel.collaboration(c, target)
        if op_id == "operation_collaboration_government" and after == before:
            _sync_collaboration(w, tag, target, COLLABORATION_DEFAULT_GAIN)
        else:
            _sync_collaboration(w, tag, target)
        w.log(tag, "intel", "operation_done", f"{target}:{op_id}")
    state(w)["operations"] = remaining


def collaboration_bonus(w, occupier, owner):
    """Collaboration factor in [0.0, 1.0] held by `occupier` over `owner`."""
    c = w.countries.get(occupier)
    if c is None:
        return 0.0
    val = max(intel.collaboration(c, owner), state(w)["collaboration"].get((occupier, owner), 0.0))
    return max(0.0, min(1.0, float(val)))


# ------------------------------------------------------------------ paradrops (lot 7.5)
def plan_paradrop(w, tag, division_idx, target_prov):
    """Queue a paradrop of division `division_idx` of `tag` onto `target_prov`."""
    c = w.countries.get(tag)
    if c is None or not (0 <= division_idx < len(c.divisions)):
        return False
    if target_prov not in geography(w.c).land:
        return False
    state(w)["paradrops"].append(dict(tag=tag, division_idx=division_idx, target_prov=target_prov))
    return True


def _province_in_range(theatre, tag, target_prov):
    geo = theatre.geo
    if target_prov not in geo.centre:
        return False
    c = theatre.w.countries[tag]
    a = arsenal(theatre.w.c)
    reach = a.raw(a.best_model(air.TRANSPORT, c.techs)).get("air_range", 1000.0)
    px, py = geo.centre[target_prov]
    for base, _ in theatre.air.bases(tag):
        bx, by = geo.centre[base]
        dx = abs(px - bx)
        dx = min(dx, geo.width_pixels - dx)
        if math.hypot(dx, py - by) * geo.km_per_pixel <= reach:
            return True
    return False


def _burn_paradrop_fuel(w, theatre, tag):
    c = w.countries[tag]
    used = max(
        air._define(w, "MIN_PLANE_COUNT_PARADROP", 50),
        air._define(w, "BASE_UNIT_WEIGHT_IN_TRANSPORT_PLANES", 45.0),
    )
    a = arsenal(w.c)
    fc = a.raw(a.best_model(air.TRANSPORT, c.techs)).get("fuel_consumption", 0.2)
    burn = fc * used * theatre.air.d.get("FUEL_COST_MULT", 0.35) * 24
    have = fuel.stock(w, c)
    c.fuel = max(0.0, have - burn)
    theatre.air.fuel_used[tag] = theatre.air.fuel_used.get(tag, 0.0) + min(have, burn)


def execute_paradrops(w, theatre):
    """Execute all planned paradrops that meet transport, superiority, range and war-target checks."""
    plans = state(w)["paradrops"][:]
    state(w)["paradrops"].clear()
    if not plans:
        return
    if not theatre.ctrl:
        theatre._control_map()
    for plan in plans:
        tag, idx, target_prov = plan["tag"], plan["division_idx"], plan["target_prov"]
        c = w.countries.get(tag)
        if c is None or not (0 <= idx < len(c.divisions)):
            continue
        region = theatre.air.region_of.get(target_prov)
        if region is None:
            continue
        ok, _ = theatre.air.paradrop(tag, region, divisions=1)
        if not ok or not _province_in_range(theatre, tag, target_prov):
            continue
        ctrl = theatre.controller(target_prov)
        enemies = w.enemies(tag)
        if ctrl not in enemies and ctrl not in theatre.friends(tag):
            continue
        theatre.prepare(c)
        d = c.divisions[idx]
        _burn_paradrop_fuel(w, theatre, tag)
        defenders = [
            (t, x) for t in sorted(enemies)
            for x in w.countries[t].divisions
            if x["province"] == target_prov
        ]
        d["province"] = target_prov
        d["step"] = None
        d["dug"] = 0
        if defenders:
            for t, _ in defenders:
                theatre.prepare(w.countries[t])
            broken = theatre.battle(target_prov, [(tag, d)], defenders)
            still_defended = any(
                x["province"] == target_prov
                for t in enemies
                for x in w.countries[t].divisions
            )
            if (broken or not still_defended) and d in c.divisions and ctrl in enemies:
                theatre.take(target_prov, tag)
        elif ctrl in enemies:
            theatre.take(target_prov, tag)
        w.log(tag, "war", "paradrop", str(target_prov))


# ------------------------------------------------------------------ raids (lot 7.5)
def plan_raid(w, tag, raid_id, target_tag, target_state=None):
    """Queue a raid of type `raid_id` by `tag` against `target_tag` (optionally targeting `target_state`)."""
    if tag not in w.countries or target_tag not in w.countries:
        return False
    if raid_id not in air.raid_types():
        return False
    if target_state is not None and target_state not in w.states:
        return False
    state(w)["raids"].append(dict(tag=tag, raid_id=raid_id, target_tag=target_tag, target_state=target_state))
    return True


def _pick_target_state(w, theatre, target_tag, target_state):
    if target_state is not None:
        return target_state, theatre.air.state_region.get(target_state)
    c = w.countries[target_tag]
    candidates = []
    if c.capital is not None:
        candidates.append(c.capital)
    candidates.extend(sorted(w.controlled.get(target_tag, ())))
    candidates.extend(sorted(w.owned.get(target_tag, ())))
    for sid in candidates:
        if sid in theatre.air.state_region:
            return sid, theatre.air.state_region[sid]
    return (c.capital, None) if c.capital in w.states else (None, None)


def _walk_effects(block, key):
    out = []
    for k, _, v in block:
        if k == key and isinstance(v, list):
            out.append(v)
        elif isinstance(v, list):
            out.extend(_walk_effects(v, key))
    return out


def _apply_raid_losses(theatre, tag, raid, outcome):
    c = theatre.w.countries[tag]
    level_body = raid.levels.get(outcome, [])
    actor = get(level_body, "actor_effects") or []
    dmg_blocks = _walk_effects(actor, "raid_damage_units")
    loss_val = raid.plane_loss(outcome)
    is_ratio = any(get(b, "ratio") == "yes" for b in dmg_blocks)
    if loss_val <= 0:
        return
    pool = [i for i in raid.essential if c.air.get(i, 0.0) > 0]
    if not pool and raid.requirements:
        req_types = {t for req in raid.requirements for types, _ in req["equipment"] for t in types}
        pool = [i for i, n in c.air.items() if n > 0 and air_doctrine.TYPES.get(i, ("",))[0] in req_types]
    if not pool:
        pool = [i for i, n in c.air.items() if n > 0 and (air.role_of(i) or i == air.TRANSPORT)]
    total_air = sum(c.air.get(i, 0.0) for i in pool)
    if total_air <= 0:
        return
    total_loss = min(total_air, total_air * loss_val if is_ratio else loss_val)
    for item in pool:
        share = total_loss * c.air.get(item, 0.0) / total_air
        if share > 0:
            theatre.air.lose(tag, item, share)


def _damage_state_building(theatre, st, target_tag, kind, amt):
    avail = max(0.0, st.buildings[kind] - st.damage[kind])
    dealt = min(avail, amt)
    if dealt > 0:
        st.damage[kind] += dealt
        theatre.air.bombed[target_tag] += dealt
    return dealt


def _apply_raid_damage(w, theatre, target_tag, target_state, raid, outcome):
    st = w.states.get(target_state)
    if st is None:
        return
    level_body = raid.levels.get(outcome, [])
    victim = get(level_body, "victim_effects") or []
    dealt_total = 0.0
    for block in _walk_effects(victim, "damage_building"):
        amt = float(num(get(block, "damage"), 0.0))
        if amt <= 0:
            continue
        btype = get(block, "type")
        if btype and btype in st.buildings:
            dealt_total += _damage_state_building(theatre, st, target_tag, btype, amt)
        else:
            for kind in RAID_DAMAGE_BUILDINGS:
                if st.buildings[kind] - st.damage[kind] > 0:
                    dealt_total += _damage_state_building(theatre, st, target_tag, kind, amt)
                    break
    if dealt_total == 0.0 and outcome in ("success", "critical_success") and raid.category == "air_raids":
        fallback_amt = 0.5 if outcome == "success" else 0.85
        for kind in ("synthetic_refinery", "fuel_silo") + RAID_DAMAGE_BUILDINGS:
            if st.buildings[kind] - st.damage[kind] > 0:
                _damage_state_building(theatre, st, target_tag, kind, fallback_amt)
                break


def execute_raids(w, theatre):
    """Execute planned raids: verify launch legality, pay command power, roll outcome and apply effects."""
    plans = state(w)["raids"][:]
    state(w)["raids"].clear()
    raids = air.raid_types()
    for plan in plans:
        tag, raid_id, target_tag = plan["tag"], plan["raid_id"], plan["target_tag"]
        raid = raids.get(raid_id)
        if raid is None or tag not in w.countries or target_tag not in w.countries:
            continue
        st_id, region = _pick_target_state(w, theatre, target_tag, plan["target_state"])
        ok, _ = theatre.air.raid_can_launch(tag, raid_id, target_tag, region=region)
        if not ok:
            continue
        c = w.countries[tag]
        if raid.command_power > 0:
            if c.command_power < raid.command_power:
                continue
            c.command_power -= raid.command_power
        success_p, crit_p = theatre.air.raid_chance(tag, raid_id, region=region)
        if w.rng.random() < success_p:
            outcome = "critical_success" if ("critical_success" in raid.levels and w.rng.random() < crit_p) else "success"
        else:
            outcome = "failure"
        _apply_raid_losses(theatre, tag, raid, outcome)
        _apply_raid_damage(w, theatre, target_tag, st_id, raid, outcome)
        w.log(tag, "air", "raid", f"{raid_id}:{target_tag}", outcome)


# ------------------------------------------------------------------ unified weekly step
def weekly(w, theatre=None):
    """Run weekly special projects, agency operations, and (when `theatre` is given) paradrops and raids."""
    # special projects now run in hoi/projects.py (Engine.day)
    weekly_operations(w)
    if theatre is not None:
        execute_paradrops(w, theatre)
        execute_raids(w, theatre)
