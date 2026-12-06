"""Script effects and conditions of the intelligence agency (lot 8): see hoi/intel.py for the state and the rules.

Agency: create_intelligence_agency, upgrade_intelligence_agency; has_intelligence_agency, has_done_agency_upgrade,
agency_upgrade_number. Agents: create_operative_leader, capture/free/turn/kill_operative, free_random_operative,
harm_operative_leader, every_/random_/any_operative(_leader); num_of_operatives, has_operative, is_operative,
is_operative_captured. Networks and intel: network_strength(_add), network_national_coverage, add_intel,
add_decryption, intel_level_over. Exile: add/set_legitimacy, become_exiled_in; has_legitimacy, is_exiled_in,
is_hosting_exile, is_government_in_exile. Collaboration: add_collaboration, has_collaboration.
"""
from clausewitz import get

from . import intel
from .script import DEFERRED, COLLECTIONS, effect, trigger, compare, value, tag_of
from .effects import country_effect
from .triggers import country_trigger, yes

ASSUMPTIONS = intel.ASSUMPTIONS + [
    "scripts : agents et personnages sont distincts ; every_operative, random_operative et any_operative_leader "
    "parcourent les agents du pays courant non morts (captifs compris) ; is_operative vaut oui dans un agent seulement",
    "capture_operative (captured_by) met l'agent en captivité chez le geôlier sans effet sur son renseignement ; "
    "free_operative le libère ; free_random_operative libère un (ou tous avec all = yes) agent du pays courant "
    "capturé par captured_by ; turn_operative passe l'agent au pays turned_by (il ne travaille plus pour son pays) ; "
    "harm_operative_leader ajoute des points de blessure (sur 100), la mort à 100",
    "has_operative et num_of_operatives comptent les agents non morts du pays ; create_operative_leader ignore "
    "bypass_recruitment, portrait et traits sauf la nationalité et le nom",
    "has_legitimacy et legitimacy lisent la légitimité de l'exil du pays courant (0-100, 0 hors exil) ; "
    "is_government_in_exile : le pays a un hôte",
]


def _cmp(block, *keys):
    for k, op, v in block:
        if k in keys:
            return op, v
    return None


def _target(ctx, v):
    t = get(v, "target") if isinstance(v, list) else None
    tag = tag_of(ctx, t) if t is not None else None
    return tag if tag in ctx.w.countries else None


def _num(ctx, v, default=0.0):
    return float(value(ctx, v, default))


# ------------------------------------------------------------------ agency
@country_effect("create_intelligence_agency")
def _create_agency(ctx, c, v):
    if isinstance(v, list):
        intel.create_agency(ctx.w, c, get(v, "name"), get(v, "icon"))
    elif v != "no":
        intel.create_agency(ctx.w, c)


@country_effect("upgrade_intelligence_agency", "add_intelligence_agency_upgrade")
def _upgrade(ctx, c, v):
    name = get(v, "upgrade") if isinstance(v, list) else v
    if isinstance(name, str) and not intel.add_upgrade(c, name):
        ctx.w.errors["agency upgrade without agency or unknown"] += 1


@country_trigger("has_intelligence_agency")
def _has_agency(ctx, c, op, v):
    return yes(v, intel.has_agency(c))


@country_trigger("has_done_agency_upgrade")
def _done_upgrade(ctx, c, op, v):
    known = intel.upgrades().get(v)
    return None if known is None else intel.upgrade_level(c, v) >= 1


@country_trigger("agency_upgrade_number")
def _upgrade_number(ctx, c, op, v):
    if isinstance(v, list):
        size = _cmp(v, "size")
        return None if size is None else compare(float(intel.upgrade_count(c)), size[0], _num(ctx, size[1]))
    return compare(float(intel.upgrade_count(c)), op, _num(ctx, v))


# ------------------------------------------------------------------ operatives
def _operative(ctx):
    return ctx.this if isinstance(ctx.this, intel.Operative) else None


def _own(ctx, body=None):
    c = ctx.country
    return [] if c is None else list(intel.operatives(c))


COLLECTIONS["operative"] = _own
COLLECTIONS["operative_leader"] = _own


@country_effect("create_operative_leader")
def _create_operative(ctx, c, v):
    nation, name = None, None
    if isinstance(v, list):
        nats = get(v, "nationalities")
        if isinstance(nats, list) and nats:
            nation = tag_of(ctx, nats[0][2] if isinstance(nats[0], tuple) and len(nats[0]) == 3 else nats[0][0])
        name = get(v, "name")
    intel.create_operative(ctx.w, c, nation, name if isinstance(name, str) else None)


def _captor(ctx, v, key):
    t = get(v, key) if isinstance(v, list) else v
    tag = tag_of(ctx, t) if t is not None else None
    return tag if tag in ctx.w.countries else None


@effect("capture_operative")
def _capture(ctx, v):
    o = _operative(ctx)
    if o is not None and o.status == "free":
        o.status, o.captured_by = "captured", _captor(ctx, v, "captured_by")


@effect("free_operative")
def _free(ctx, v):
    o = _operative(ctx)
    if o is not None and o.status == "captured":
        o.status, o.captured_by = "free", None


@country_effect("free_random_operative")
def _free_random(ctx, c, v):
    by = _captor(ctx, v, "captured_by")
    held = [o for o in intel.operatives(c) if o.status == "captured" and (by is None or o.captured_by == by)]
    if not held:
        return
    if not (isinstance(v, list) and get(v, "all") == "yes"):
        ctx.w.rng.shuffle(held)
        held = held[:1]
    for o in held:
        o.status, o.captured_by = "free", None


@effect("kill_operative")
def _kill(ctx, v):
    o = _operative(ctx)
    if o is not None:
        o.status = "dead"


@effect("turn_operative")
def _turn(ctx, v):
    o = _operative(ctx)
    by = _captor(ctx, v, "turned_by")
    if o is not None and by is not None:
        o.turned_by = by
        o.nationality = by


@effect("harm_operative_leader")
def _harm(ctx, v):
    o = _operative(ctx)
    if o is not None:
        o.harm += _num(ctx, v)
        if o.harm >= 100.0:
            o.status = "dead"


@country_trigger("num_of_operatives")
def _num_ops(ctx, c, op, v):
    return compare(float(len(intel.operatives(c))), op, _num(ctx, v))


@country_trigger("has_operative")
def _has_op(ctx, c, op, v):
    return yes(v, bool(intel.operatives(c)))


@trigger("is_operative")
def _is_operative(ctx, op, v):
    return yes(v, _operative(ctx) is not None)


@trigger("is_operative_captured")
def _is_captured(ctx, op, v):
    o = _operative(ctx)
    return None if o is None else yes(v, o.status == "captured")


# ------------------------------------------------------------------ networks and intel
@country_effect("network_strength_add")
def _net_add(ctx, c, v):
    t = _target(ctx, v)
    if t:
        intel.add_network(c, t, _num(ctx, get(v, "value", get(v, "strength", 0))))


@country_trigger("network_strength")
def _net_strength(ctx, c, op, v):
    t, want = _target(ctx, v), _cmp(v, "value") if isinstance(v, list) else None
    return None if t is None or want is None else compare(intel.network_strength(c, t), want[0], _num(ctx, want[1]))


@country_trigger("network_national_coverage")
def _net_coverage(ctx, c, op, v):
    t, want = _target(ctx, v), _cmp(v, "value") if isinstance(v, list) else None
    return None if t is None or want is None else compare(intel.coverage(c, t), want[0], _num(ctx, want[1]))


@country_effect("add_intel")
def _add_intel(ctx, c, v):
    t = _target(ctx, v)
    if t is None:
        return
    for key, kind in intel.TARGET_KEY.items():
        x = get(v, key)
        if x is not None:
            intel.add_event_intel(c, t, kind, _num(ctx, x))


@country_effect("add_decryption")
def _add_decryption(ctx, c, v):
    t = _target(ctx, v)
    if t is not None:
        intel.add_cypher(c, t, _num(ctx, get(v, "ratio", 0)))


@country_trigger("intel_level_over")
def _intel_over(ctx, c, op, v):
    t = _target(ctx, v)
    if t is None:
        return None
    levels = intel.level(ctx.w, c.tag, t)
    checks = [compare(levels[kind], o, _num(ctx, x)) for key, o, x in v if (kind := intel.TARGET_KEY.get(key))]
    return None if not checks else all(checks)


# ------------------------------------------------------------------ exile and collaboration
@country_effect("add_legitimacy")
def _add_legitimacy(ctx, c, v):
    intel.add_legitimacy(c, _num(ctx, v))


@country_effect("set_legitimacy")
def _set_legitimacy(ctx, c, v):
    intel.state(c)["legitimacy"] = max(0.0, min(100.0, _num(ctx, v)))


@country_effect("become_exiled_in")
def _become_exiled(ctx, c, v):
    host = _target(ctx, v)
    if host is not None and host != c.tag:
        intel.become_exiled(c, host, _num(ctx, get(v, "legitimacy"), intel.state(c)["legitimacy"]))


@country_trigger("has_legitimacy", "legitimacy")
def _has_legitimacy(ctx, c, op, v):
    return compare(intel.state(c)["legitimacy"], op, _num(ctx, v))


@country_trigger("is_exiled_in")
def _is_exiled_in(ctx, c, op, v):
    return intel.exile_in(c) == tag_of(ctx, v)


@country_trigger("is_hosting_exile")
def _is_hosting(ctx, c, op, v):
    t = tag_of(ctx, v)
    return None if t is None else intel.hosts_exile(ctx.w, c.tag, t)


@country_trigger("is_government_in_exile")
def _in_exile(ctx, c, op, v):
    return yes(v, intel.exile_in(c) is not None)


@country_effect("add_collaboration")
def _add_collaboration(ctx, c, v):
    t = _target(ctx, v)
    if t is not None:
        intel.add_collaboration(c, t, _num(ctx, get(v, "value", 0)))


@country_trigger("has_collaboration")
def _has_collaboration(ctx, c, op, v):
    t, want = _target(ctx, v), _cmp(v, "value") if isinstance(v, list) else None
    return None if t is None or want is None else compare(intel.collaboration(c, t), want[0], _num(ctx, want[1]))


for _name in ("create_intelligence_agency", "upgrade_intelligence_agency", "add_intelligence_agency_upgrade",
              "has_intelligence_agency", "has_done_agency_upgrade", "agency_upgrade_number", "create_operative_leader",
              "capture_operative", "free_operative", "free_random_operative", "kill_operative", "turn_operative",
              "harm_operative_leader", "num_of_operatives", "has_operative", "is_operative", "is_operative_captured",
              "network_strength_add", "network_strength", "network_national_coverage", "add_intel", "add_decryption",
              "intel_level_over", "add_legitimacy", "set_legitimacy", "become_exiled_in", "has_legitimacy", "legitimacy",
              "is_exiled_in", "is_hosting_exile", "is_government_in_exile", "add_collaboration", "has_collaboration",
              "any_operative_leader"):
    DEFERRED.pop(_name, None)
