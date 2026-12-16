"""German policy candidates: searched choices, with explicit reconstructed baseline fallbacks.

For now the player follows a HEURISTIC, not an optimum: it takes the economic growth branch from
day one, which ends the MEFO bills before their consumer goods penalty piles up. The choices will
be compared by simulation (`optimise.py`) once the simulator is complete (PLAN.md).

A strategy is a few named choices. Whatever it does not decide is decided as the game's AI would,
so that two strategies differ only by the choices compared. Other countries keep the unchanged
Python opponent policy reconstructed from vanilla files; this is not the native HOI4 AI.
"""
import datetime as dt
import math
from collections import Counter
from collections.abc import Mapping, Sequence
from numbers import Real

from clausewitz import get, items, values

from . import characters, focus as focuses, forces, industry, research, view
from .ai import draw
from .script import Ctx, weight

# the branch of `GER_prioritize_economic_growth`, in its prerequisite order
GROWTH = ("GER_prioritize_economic_growth", "GER_currency_reforms", "GER_lower_taxes", "GER_abolish_price_controls")
ARMOR_ITEMS = ("tank", "armor", "motorized", "mechanized")
REACTIVE_KEYS = frozenset({"civ_switch_tension", "ussr_after_france_days", "ussr_min_army_ratio", "program_rules"})

DEFAULT = dict(economy="growth",        # HEURISTIC. "ai": the historical plan (four year plan) | "growth": the branch above
               growth_after=None,       # focus to complete before starting the branch, None: from day one
               civ_until="1937-07-01",  # civilian factories until this date (or war), military after
               refineries=None,         # synthetic refineries wanted, None: the target of the AI files
               refineries_from=None,    # optional ISO date to start building synthetic refineries
               silos=None,              # fuel silos wanted, None: the target of the AI files
               ussr_date=None,          # day Germany declares war on the USSR, None: only when the AI rules do
               production="ai",         # baseline heuristic; "retain" is a candidate, not an optimal policy
               production_weights=None, # optional {archetype: weight >= 0} per-equipment military factory weights
               nav_bomber_cap=None,     # optional nonnegative int: pause naval bomber line once stock >= cap
               production_schedule=None,  # optional {ISO date: {equipment archetype: nonnegative weight}}
               dockyards_build=None,    # optional nonnegative int additional dockyard target
               upgrade_panzer_to_medium=None,  # optional bool: upgrade Panzer-Division to medium_armor once unlocked
               upgrade_panzer_to_heavy=None,   # optional bool: upgrade Panzer-Division to heavy_armor once unlocked
               upgrade_mot_to_mech=None,       # optional bool: upgrade motorized battalions to mechanized once unlocked
               focus_priorities=None,   # optional ordered list of focus names to take when available
               air_share=None,          # optional float in [0.0, 0.8]
               armor_share=None,        # optional float in [0.0, 0.6]
               research_priorities=None,  # optional {category_or_keyword: nonnegative multiplier}
               training_cap_factor=None,  # optional float in [0.25, 3.0]
               armor_training_weight=None,  # optional float in [0.0, 5.0]
               law_priorities=None,     # optional {law_name: nonnegative weight}
               trade_law_peace=None,    # optional target trade law in peace ("free_trade", "export_focus", "limited_exports", "closed_economy")
               trade_law_war=None,      # optional target trade law in war / resource stress
               trade_import_civ_ratio=None,  # optional float in [0.05, 0.80]: step down trade openness if civ spent on trade / civ > ratio
               economy_law_target=None, # optional target economy law ("partial_economic_mobilisation", "war_economy", "tot_economic_mobilisation", "totaler_krieg_economy")
               tot_mob_min_manpower_k=None,  # optional float in [50.0, 3000.0]: min free manpower (k) before taking tot_economic_mobilisation
               conscription_law_cap=None,    # optional max conscription law ("limited_conscription", ..., "scraping_the_barrel")
               conscription_trigger_k=None,  # optional float in [50.0, 2000.0]: step up conscription only when free manpower (k) < threshold
               advisor_focus=None,      # optional dynamic advisor focus ("industry", "pp", "army", "air", "balanced")
               advisors=None,           # optional ordered list of advisor idea_tokens
               reactive_rules=None,     # optional dict of rules read strictly from view.snapshot
               intel_priorities=None,   # optional {base, war, front, occupied, resistance, counter, operations: weight >= 0}
               create_agency=None,      # optional bool: create intelligence agency early
               occupation_law=None,     # optional occupation law name (e.g. "civilian_oversight", "harsh_quotas")
               coastal_garrison_share=None,  # optional float in [0.0, 0.35]: share of divisions guarding coastal VPs/ports
               neutral_threat_floor=None,    # optional float in [0.0, 1.0]: min border weight on dangerous neutral neighbours
               attack_exchange_ratio=None,   # optional float in [0.8, 5.0]: min def/atk org-loss ratio to launch assault
               armor_spearhead=None,         # optional bool: restrict infantry-only assaults to high exchange ratios
               min_attack_ready=None,        # optional float in [0.3, 0.95]: min avg attacker str/equip fill to attack
               tactical_doctrine=None,       # optional maneuver/encirclement doctrine ("broad_front", "armored_pincers", "elastic_trap", "deep_infiltration")
               land_doctrine=None,           # optional grand land doctrine
               air_doctrine=None,            # optional grand air doctrine
               naval_doctrine=None,          # optional grand naval doctrine
               naval_mix=None,               # optional naval ship mix ("subs", "surface", "carriers", "balanced")
               adaptive_production_gain=None,  # optional float in [0.0, 2.5]: closed-loop deficit boost on military production
               use_paradrops=None,           # optional bool: proactively win air superiority & paradrop enemy ports/VPs
               paradrop_share=None,          # optional float in [0.0, 0.30]: continuous airborne effort (0=off, >0.02=active)
               paradrop_air_threshold=None,  # optional float in [0.55, 0.90]: min air superiority ratio to launch paradrop
               spearhead_concentration=None, # optional float in [0.0, 1.0]: continuous armor spearhead focus (replaces binary armor_spearhead)
               agency_start_year=None,       # optional float in [1936.0, 1945.0]: continuous year to open intel agency (>=1944.5=never)
               naval_mix_weights=None,       # optional tuple (w_sub, w_surf, w_cv) on simplex Delta^2
               inf_support=None,             # optional list of support companies (anti_air, anti_tank, artillery, rocket_artillery, ...)
               inf_line_extra=None,          # optional line battalion added to infantry template once unlocked
               special_forces_focus=None,    # optional str: "paratrooper" | "mountaineers" | "marine"
               early_justify_target=None,  # optional non-historical manual wargoal target tag (e.g. "HOL", "POL")
               early_justify_date=None,    # optional ISO date to start justifying on early_justify_target
               manual_justifications=None)  # optional list of {"target": TAG, "date": ISO, "declare": True}

# the values the search tries for each choice
CHOICES = dict(economy=("ai", "growth"),
               growth_after=(None, "GER_remilitarize_the_rhineland"),
               civ_until=("1937-07-01", "1938-07-01", "1939-07-01"),
               refineries=(None, 0, 16),
               ussr_date=(None, "1940-09-01", "1941-06-22", "1942-06-01"),
               production=("ai", "retain"))


def _finite_real(value, name, low=None, high=None, *, strict_low=False):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite real number")
    out = float(value)
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite")
    if low is not None and (out <= low if strict_low else out < low):
        raise ValueError(f"{name} out of bounds: {out}")
    if high is not None and out > high:
        raise ValueError(f"{name} out of bounds: {out}")
    return out


def _iso_date(value, name):
    try:
        day = dt.date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError as exc:
        raise ValueError(f"invalid {name}: {value!r}") from exc
    if day is None or day.isoformat() != value:
        raise ValueError(f"invalid {name}: {value!r}")
    return value


def _nonneg_int(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")
    return value


def _str_list(value, name):
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError(f"{name} must be a sequence of strings")
    out = []
    for item in value:
        if not isinstance(item, str) or not item or item.strip() != item:
            raise ValueError(f"invalid {name} entry: {item!r}")
        out.append(item)
    return out


def _weight_map(value, name):
    if not isinstance(value, Mapping):
        raise ValueError(f"{name} must be a mapping")
    out = {}
    for k, v in value.items():
        if not isinstance(k, str) or not k or k.strip() != k:
            raise ValueError(f"invalid {name} key: {k!r}")
        out[k] = _finite_real(v, f"{name}[{k}]", low=0.0)
    return out


def _reactive_rules(value):
    if not isinstance(value, Mapping):
        raise ValueError("reactive_rules must be a mapping")
    unknown = set(value) - REACTIVE_KEYS
    if unknown:
        raise ValueError(f"unknown reactive_rules: {sorted(unknown)}")
    out = {}
    if value.get("civ_switch_tension") is not None:
        out["civ_switch_tension"] = _finite_real(value["civ_switch_tension"], "civ_switch_tension", low=0.0, high=1.0)
    if value.get("ussr_after_france_days") is not None:
        out["ussr_after_france_days"] = _nonneg_int(value["ussr_after_france_days"], "ussr_after_france_days")
    if value.get("ussr_min_army_ratio") is not None:
        out["ussr_min_army_ratio"] = _finite_real(value["ussr_min_army_ratio"], "ussr_min_army_ratio", low=0.0, strict_low=True)
    if value.get("program_rules") is not None:
        from . import grammar
        errs = grammar.validate_rules(value["program_rules"])
        if errs:
            raise ValueError("invalid program_rules: " + "; ".join(errs))
        out["program_rules"] = [dict(r) for r in value["program_rules"]]
    return out


def _production_schedule(schedule):
    """Validate and copy dated allocation weights; the last dated choice persists until its successor.

    Weights are relative shares, not factories: each review apportions the capacity actually held.
    Explicit zeros may close a line. No schedule is selected or claimed beneficial without comparison.
    """
    if schedule is None:
        return []
    if not isinstance(schedule, Mapping):
        raise ValueError("production_schedule must map ISO dates to equipment weights")
    out = []
    for date, weights in schedule.items():
        try:
            day = dt.date.fromisoformat(date) if isinstance(date, str) else None
        except ValueError as exc:
            raise ValueError(f"invalid production date: {date!r}") from exc
        if day is None or day.isoformat() != date:
            raise ValueError(f"invalid production date: {date!r}")
        if not isinstance(weights, Mapping) or not weights:
            raise ValueError(f"production weights on {date} must be a nonempty mapping")
        checked = {}
        for item, weight in weights.items():
            if not isinstance(item, str) or not item or item.strip() != item:
                raise ValueError(f"invalid production equipment: {item!r}")
            if isinstance(weight, bool) or not isinstance(weight, Real):
                raise ValueError(f"production weight for {item} must be finite and nonnegative")
            try:
                value = float(weight)
            except (OverflowError, ValueError) as exc:
                raise ValueError(f"production weight for {item} must be finite and nonnegative") from exc
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"production weight for {item} must be finite and nonnegative")
            checked[item] = value
        scale = max(checked.values())
        if scale <= 0:
            raise ValueError(f"production weights on {date} need a positive allocation")
        # Scale first so otherwise-valid large weights do not overflow their sum.
        total = sum(v / scale for v in checked.values())
        out.append((day, {k: (v / scale) / total for k, v in checked.items()}))
    return sorted(out, key=lambda row: row[0])


def _country_tag(value, name):
    if not isinstance(value, str) or len(value) != 3 or not value.isalpha() or not value.isupper():
        raise ValueError(f"{name} must be a 3-letter uppercase country tag, got {value!r}")
    return value


def _manual_justifications(items):
    if isinstance(items, (str, bytes)) or not isinstance(items, Sequence):
        raise ValueError("manual_justifications must be a sequence of mappings")
    normalized = []
    for idx, entry in enumerate(items):
        if not isinstance(entry, Mapping):
            raise ValueError(f"manual_justifications[{idx}] must be a mapping")
        unknown = set(entry) - {"target", "date", "declare"}
        if unknown:
            raise ValueError(f"unknown manual_justifications keys: {sorted(unknown)}")
        target = _country_tag(entry.get("target"), f"manual_justifications[{idx}].target")
        raw_date = entry.get("date", "1936-02-01")
        day = _iso_date(raw_date, f"manual_justifications[{idx}].date")
        declare = entry.get("declare", True)
        if not isinstance(declare, bool):
            raise ValueError(f"manual_justifications[{idx}].declare must be a bool")
        normalized.append({"target": target, "date": day, "declare": declare})
    return sorted(normalized, key=lambda row: (row["date"], row["target"]))


class Player:
    def set_air_orders(self, orders):
        from . import air_aces
        self.air_orders = air_aces.check(orders)

    def push_air_orders(self, w, tag):
        """Hand `air_orders` to the world for country `tag` (air.py and carriers.py read them there)."""
        if self.air_orders is not None:
            from . import air_aces
            air_aces.set_orders(w, tag, self.air_orders)

    tag = "GER"                         # pays joué (attribut de classe : anciens points de reprise)
    ai_wars = True                      # war declarations are not searched yet: the AI rules apply

    def __init__(self, ai, strategy=None, tag=None):
        self.ai = ai
        self.tag = tag or "GER"
        self.strategy = dict(DEFAULT, **(strategy or {}))
        unknown = set(self.strategy) - set(DEFAULT)
        if unknown:
            raise ValueError(f"unknown choices: {sorted(unknown)}")
        if self.strategy["economy"] not in CHOICES["economy"]:
            raise ValueError("economy must be 'ai' or 'growth'")
        if self.strategy["growth_after"] is not None and (not isinstance(self.strategy["growth_after"], str) or not self.strategy["growth_after"]):
            raise ValueError("growth_after must be None or a focus name")
        _iso_date(self.strategy["civ_until"], "civ_until")
        if self.strategy["refineries"] is not None:
            self.strategy["refineries"] = _nonneg_int(self.strategy["refineries"], "refineries")
        if self.strategy["silos"] is not None:
            self.strategy["silos"] = _nonneg_int(self.strategy["silos"], "silos")
        if self.strategy["ussr_date"] is not None:
            _iso_date(self.strategy["ussr_date"], "ussr_date")
        if self.strategy["production"] not in CHOICES["production"]:
            raise ValueError("production must be 'ai' or 'retain'")
        if self.strategy["production_weights"] is not None:
            self.strategy["production_weights"] = _weight_map(self.strategy["production_weights"], "production_weights")
        if self.strategy["nav_bomber_cap"] is not None:
            self.strategy["nav_bomber_cap"] = _nonneg_int(self.strategy["nav_bomber_cap"], "nav_bomber_cap")
        if self.strategy["dockyards_build"] is not None:
            self.strategy["dockyards_build"] = _nonneg_int(self.strategy["dockyards_build"], "dockyards_build")
        if self.strategy["upgrade_panzer_to_medium"] is not None and not isinstance(self.strategy["upgrade_panzer_to_medium"], bool):
            raise ValueError("upgrade_panzer_to_medium must be None or a bool")
        if self.strategy["upgrade_panzer_to_heavy"] is not None and not isinstance(self.strategy["upgrade_panzer_to_heavy"], bool):
            raise ValueError("upgrade_panzer_to_heavy must be None or a bool")
        if self.strategy["upgrade_mot_to_mech"] is not None and not isinstance(self.strategy["upgrade_mot_to_mech"], bool):
            raise ValueError("upgrade_mot_to_mech must be None or a bool")
        self.production_schedule = _production_schedule(self.strategy["production_schedule"])
        if self.strategy["production_schedule"] is not None:
            self.strategy["production_schedule"] = {day.isoformat(): dict(weights)
                                                    for day, weights in self.production_schedule}
        if self.strategy["focus_priorities"] is not None:
            self.strategy["focus_priorities"] = _str_list(self.strategy["focus_priorities"], "focus_priorities")
        if self.strategy["air_share"] is not None:
            self.strategy["air_share"] = _finite_real(self.strategy["air_share"], "air_share", low=0.0, high=0.8)
        if self.strategy["armor_share"] is not None:
            self.strategy["armor_share"] = _finite_real(self.strategy["armor_share"], "armor_share", low=0.0, high=0.6)
        if self.strategy["research_priorities"] is not None:
            self.strategy["research_priorities"] = _weight_map(self.strategy["research_priorities"], "research_priorities")
            self.choose_research = self._parametric_research
        if self.strategy["training_cap_factor"] is not None:
            self.strategy["training_cap_factor"] = _finite_real(self.strategy["training_cap_factor"], "training_cap_factor", low=0.25, high=3.0)
        if self.strategy["armor_training_weight"] is not None:
            self.strategy["armor_training_weight"] = _finite_real(self.strategy["armor_training_weight"], "armor_training_weight", low=0.0, high=5.0)
        if self.strategy["training_cap_factor"] is not None or self.strategy["armor_training_weight"] is not None:
            self.choose_training = self._parametric_training
        if self.strategy["law_priorities"] is not None:
            self.strategy["law_priorities"] = _weight_map(self.strategy["law_priorities"], "law_priorities")
            self.choose_law = self._parametric_law
            self.has_law_priorities = True
        _TRADE_CHOICES = ("free_trade", "export_focus", "limited_exports", "closed_economy",
                          "autarkic_economy", "autarkic_economy_improved")
        _ECO_CHOICES = ("civilian_economy", "low_economic_mobilisation", "partial_economic_mobilisation",
                        "war_economy", "tot_economic_mobilisation", "totaler_krieg_economy")
        _MAN_CHOICES = ("volunteer_only", "limited_conscription", "extensive_conscription",
                        "service_by_requirement", "all_adults_serve", "scraping_the_barrel")
        if self.strategy["trade_law_peace"] is not None and self.strategy["trade_law_peace"] not in _TRADE_CHOICES:
            raise ValueError(f"invalid trade_law_peace: {self.strategy['trade_law_peace']!r}")
        if self.strategy["trade_law_war"] is not None and self.strategy["trade_law_war"] not in _TRADE_CHOICES:
            raise ValueError(f"invalid trade_law_war: {self.strategy['trade_law_war']!r}")
        if self.strategy["trade_import_civ_ratio"] is not None:
            self.strategy["trade_import_civ_ratio"] = _finite_real(
                self.strategy["trade_import_civ_ratio"], "trade_import_civ_ratio", low=0.05, high=0.80)
        if self.strategy["economy_law_target"] is not None and self.strategy["economy_law_target"] not in _ECO_CHOICES:
            raise ValueError(f"invalid economy_law_target: {self.strategy['economy_law_target']!r}")
        if self.strategy["tot_mob_min_manpower_k"] is not None:
            self.strategy["tot_mob_min_manpower_k"] = _finite_real(
                self.strategy["tot_mob_min_manpower_k"], "tot_mob_min_manpower_k", low=50.0, high=3000.0)
        if self.strategy["conscription_law_cap"] is not None and self.strategy["conscription_law_cap"] not in _MAN_CHOICES:
            raise ValueError(f"invalid conscription_law_cap: {self.strategy['conscription_law_cap']!r}")
        if self.strategy["conscription_trigger_k"] is not None:
            self.strategy["conscription_trigger_k"] = _finite_real(
                self.strategy["conscription_trigger_k"], "conscription_trigger_k", low=50.0, high=2000.0)
        if any(self.strategy[k] is not None for k in (
            "trade_law_peace", "trade_law_war", "trade_import_civ_ratio",
            "economy_law_target", "tot_mob_min_manpower_k",
            "conscription_law_cap", "conscription_trigger_k"
        )):
            self.choose_law = self._closed_loop_law
            self.has_law_policy = True
        if self.strategy["advisor_focus"] is not None:
            if self.strategy["advisor_focus"] not in ("industry", "pp", "army", "air", "balanced"):
                raise ValueError(f"invalid advisor_focus: {self.strategy['advisor_focus']!r}")
        if self.strategy["advisors"] is not None:
            self.strategy["advisors"] = _str_list(self.strategy["advisors"], "advisors")
            self.choose_advisors = self._choose_advisors
        elif self.strategy["advisor_focus"] is not None:
            self.choose_advisors = self._choose_advisors_dynamic
        if self.strategy["reactive_rules"] is not None:
            self.strategy["reactive_rules"] = _reactive_rules(self.strategy["reactive_rules"])
        if self.strategy["intel_priorities"] is not None:
            from . import intel
            self.strategy["intel_priorities"] = _weight_map(self.strategy["intel_priorities"], "intel_priorities")
            unknown = set(self.strategy["intel_priorities"]) - set(intel.DEFAULT_WEIGHTS)
            if unknown:
                raise ValueError(f"unknown intel_priorities: {sorted(unknown)}")
        if self.strategy["create_agency"] is not None and not isinstance(self.strategy["create_agency"], bool):
            raise ValueError("create_agency must be None or a bool")
        if self.strategy["occupation_law"] is not None:
            if not isinstance(self.strategy["occupation_law"], str) or not self.strategy["occupation_law"].strip():
                raise ValueError("occupation_law must be a nonempty string")
        if self.strategy["coastal_garrison_share"] is not None:
            self.strategy["coastal_garrison_share"] = _finite_real(
                self.strategy["coastal_garrison_share"], "coastal_garrison_share", low=0.0, high=0.35)
        if self.strategy["neutral_threat_floor"] is not None:
            self.strategy["neutral_threat_floor"] = _finite_real(
                self.strategy["neutral_threat_floor"], "neutral_threat_floor", low=0.0, high=1.0)
        if self.strategy["attack_exchange_ratio"] is not None:
            self.strategy["attack_exchange_ratio"] = _finite_real(
                self.strategy["attack_exchange_ratio"], "attack_exchange_ratio", low=0.8, high=5.0)
        if self.strategy["armor_spearhead"] is not None and not isinstance(self.strategy["armor_spearhead"], bool):
            raise ValueError("armor_spearhead must be None or a bool")
        if self.strategy["min_attack_ready"] is not None:
            self.strategy["min_attack_ready"] = _finite_real(
                self.strategy["min_attack_ready"], "min_attack_ready", low=0.3, high=0.95)
        if self.strategy["tactical_doctrine"] is not None:
            if self.strategy["tactical_doctrine"] not in ("broad_front", "armored_pincers", "elastic_trap", "deep_infiltration"):
                raise ValueError(f"invalid tactical_doctrine: {self.strategy['tactical_doctrine']!r}")
        if self.strategy["land_doctrine"] is not None:
            if self.strategy["land_doctrine"] not in ("new_mobile_warfare", "superior_firepower", "grand_battleplan", "mass_assault"):
                raise ValueError(f"invalid land_doctrine: {self.strategy['land_doctrine']!r}")
        if self.strategy["air_doctrine"] is not None:
            if self.strategy["air_doctrine"] not in ("new_battlefield_support", "new_operational_integrity", "new_strategic_destruction"):
                raise ValueError(f"invalid air_doctrine: {self.strategy['air_doctrine']!r}")
        if self.strategy["naval_doctrine"] is not None:
            if self.strategy["naval_doctrine"] not in ("new_convoy_raiding", "new_fleet_in_being", "new_base_strike"):
                raise ValueError(f"invalid naval_doctrine: {self.strategy['naval_doctrine']!r}")
        if self.strategy["naval_mix"] is not None:
            if self.strategy["naval_mix"] not in ("subs", "surface", "carriers", "balanced"):
                raise ValueError(f"invalid naval_mix: {self.strategy['naval_mix']!r}")
        if self.strategy["adaptive_production_gain"] is not None:
            self.strategy["adaptive_production_gain"] = _finite_real(
                self.strategy["adaptive_production_gain"], "adaptive_production_gain", low=0.0, high=2.5)
        if self.strategy["refineries_from"] is not None:
            self.strategy["refineries_from"] = _iso_date(self.strategy["refineries_from"], "refineries_from")
        if self.strategy["use_paradrops"] is not None and not isinstance(self.strategy["use_paradrops"], bool):
            raise ValueError("use_paradrops must be None or a bool")
        if self.strategy["inf_support"] is not None:
            self.strategy["inf_support"] = _str_list(self.strategy["inf_support"], "inf_support")
        if self.strategy["inf_line_extra"] is not None:
            if not isinstance(self.strategy["inf_line_extra"], str) or not self.strategy["inf_line_extra"].strip():
                raise ValueError("inf_line_extra must be a nonempty string")
        if self.strategy["special_forces_focus"] is not None:
            if self.strategy["special_forces_focus"] not in ("paratrooper", "mountaineers", "marine"):
                raise ValueError("special_forces_focus must be paratrooper, mountaineers, or marine")
        if self.strategy["early_justify_target"] is not None:
            self.strategy["early_justify_target"] = _country_tag(self.strategy["early_justify_target"], "early_justify_target")
        if self.strategy["early_justify_date"] is not None:
            self.strategy["early_justify_date"] = _iso_date(self.strategy["early_justify_date"], "early_justify_date")
        if self.strategy["manual_justifications"] is not None:
            self.strategy["manual_justifications"] = _manual_justifications(self.strategy["manual_justifications"])
        self.air_orders = None          # optional dict read by air.py/carriers.py (hoi/air_aces.py: carrier_stance, ...)
        self._obs_cache = None
        self._france_cap_date = None
        self._started_justifications = set()
        self._panzer_upgraded = False
        self._last_law_switch = {}
        self._fired_program_rules = set()

    def __getattr__(self, name):        # every choice not redefined here is the AI's
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        ai = self.__dict__.get("ai")
        if ai is None:
            raise AttributeError(name)
        return getattr(ai, name)

    def observe(self, w):
        """Filtered observation for the played country strictly through view.snapshot (no direct world access)."""
        if self._obs_cache is not None and self._obs_cache[0] == w.date:
            return self._obs_cache[1]
        snap = view.snapshot(w, self.tag)
        self._obs_cache = (w.date, snap)
        fra = snap["countries"].get("FRA")
        if fra and fra["capitulated"] and self._france_cap_date is None:
            self._france_cap_date = w.date
        return snap

    def update_strategy(self, patch):
        """Dynamically update continuous/phase parameters at a checkpoint node t_k without resetting world state."""
        if not patch:
            return
        for k, v in patch.items():
            if k in self.strategy:
                self.strategy[k] = v
        # Refresh cached derived attributes if civ_until or ussr_date changed
        if "civ_until" in patch and patch["civ_until"] is not None:
            self.civ_until = dt.date.fromisoformat(patch["civ_until"]) if isinstance(patch["civ_until"], str) else patch["civ_until"]
        if "ussr_date" in patch:
            self.ussr_date = dt.date.fromisoformat(patch["ussr_date"]) if isinstance(patch["ussr_date"], str) else patch["ussr_date"]

    def apply_intel(self, w, tag="GER"):
        """Apply weekly intel, occupation law and coastal/border defense settings for `tag`."""
        self._apply_program_rules(w)
        from . import intel
        country = w.countries.get(tag)
        cur_year = w.date.year + (w.date.month - 1) / 12.0
        agency_yr = self.strategy.get("agency_start_year")
        want_agency = bool(self.strategy["create_agency"]) or (agency_yr is not None and float(agency_yr) < 1944.5 and cur_year >= float(agency_yr))
        if country is not None and want_agency and not intel.has_agency(country):
            intel.create_agency(w, country)
        if country is not None and self.strategy["occupation_law"] is not None:
            country.occupation_law = self.strategy["occupation_law"]
        weights = self.strategy["intel_priorities"]
        if weights is not None:
            if getattr(w, "intel_weights", None) is None:
                w.intel_weights = {}
            w.intel_weights[tag] = dict(weights)
        spear = self.strategy.get("spearhead_concentration")
        if spear is None and self.strategy["armor_spearhead"] is not None:
            spear = 0.9 if self.strategy["armor_spearhead"] else 0.0
        if (
            self.strategy["coastal_garrison_share"] is not None
            or self.strategy["neutral_threat_floor"] is not None
            or self.strategy["attack_exchange_ratio"] is not None
            or spear is not None
            or self.strategy["min_attack_ready"] is not None
            or self.strategy["tactical_doctrine"] is not None
        ):
            if getattr(w, "defense_policy", None) is None:
                w.defense_policy = {}
            w.defense_policy[tag] = dict(
                coastal_garrison_share=self.strategy["coastal_garrison_share"] or 0.0,
                neutral_threat_floor=self.strategy["neutral_threat_floor"] or 0.0,
                attack_exchange_ratio=self.strategy["attack_exchange_ratio"],
                armor_spearhead=bool(spear and spear > 0.5),
                spearhead_concentration=float(spear) if spear is not None else 0.0,
                min_attack_ready=self.strategy["min_attack_ready"] or 0.0,
                tactical_doctrine=self.strategy["tactical_doctrine"],
            )
        if self.strategy["land_doctrine"] or self.strategy["air_doctrine"] or self.strategy["naval_doctrine"]:
            if getattr(w, "doctrine_policy", None) is None:
                w.doctrine_policy = {}
            w.doctrine_policy[tag] = dict(
                land=self.strategy["land_doctrine"],
                air=self.strategy["air_doctrine"],
                sea=self.strategy["naval_doctrine"],
            )
        nmw = self.strategy.get("naval_mix_weights")
        if nmw is not None and len(nmw) == 3:
            ws, wsu, wcv = (float(nmw[0]), float(nmw[1]), float(nmw[2]))
            best_nm = "subs" if ws >= max(wsu, wcv) + 0.12 else ("carriers" if wcv >= max(ws, wsu) + 0.12 else ("surface" if wsu >= max(ws, wcv) + 0.12 else "balanced"))
            if getattr(w, "naval_policy", None) is None:
                w.naval_policy = {}
            w.naval_policy[tag] = best_nm
        elif self.strategy["naval_mix"] is not None:
            if getattr(w, "naval_policy", None) is None:
                w.naval_policy = {}
            w.naval_policy[tag] = self.strategy["naval_mix"]
        p_share = self.strategy.get("paradrop_share")
        if (self.strategy["use_paradrops"] or (p_share is not None and float(p_share) > 0.02)) and country is not None:
            self._maybe_plan_paradrop(w, country, tag)
        if country is not None and (
            self.strategy["inf_support"] or self.strategy["inf_line_extra"]
            or self.strategy["special_forces_focus"] or self.strategy["upgrade_mot_to_mech"]
        ):
            self._maybe_customize_templates(w, country)

    def _apply_program_rules(self, w):
        """Evaluate typed `program_rules` strictly on `view.snapshot` and patch strategy on match."""
        rr = self.strategy.get("reactive_rules") or {}
        prules = rr.get("program_rules")
        if not prules:
            return
        from . import grammar
        snap = self.observe(w)
        for idx, rule in enumerate(prules):
            key = (idx, rule.get("name", ""))
            if rule.get("once", True) and key in self._fired_program_rules:
                continue
            if grammar.evaluate_rule(snap, rule):
                self.update_strategy(rule.get("then") or {})
                if rule.get("once", True):
                    self._fired_program_rules.add(key)

    def _maybe_customize_templates(self, w, country):
        """Apply division template upgrades (support AA/AT/art/rockets, line battalion, special forces) once unlocked."""
        ars = forces.arsenal(w.c)
        inf_name = next((n for n in ("Infanterie-Division", "Division d'Infanterie", "Infantry Division")
                         if n in country.templates), None)
        if inf_name is not None:
            tmpl = country.templates[inf_name]
            bats = list(tmpl["battalions"])
            sups = list(tmpl["support"])
            changed = False
            for sup in (self.strategy["inf_support"] or ()):
                if sup not in sups and sup in ars.units:
                    need_eq = ars.template([], [sup])["need"]
                    if all(industry.design(w, country, eq) is not None for eq in need_eq):
                        if len(sups) < 5:
                            sups.append(sup)
                            changed = True
            extra = self.strategy["inf_line_extra"]
            if extra and extra not in bats and extra in ars.units:
                need_eq = ars.template([extra], [])["need"]
                if all(industry.design(w, country, eq) is not None for eq in need_eq):
                    bats.append(extra)
                    changed = True
            if changed:
                country.templates[inf_name] = ars.template(bats, sups)
        sf = self.strategy["special_forces_focus"]
        if sf and sf in ars.units:
            sf_name = f"Special-{sf.capitalize()}"
            if sf_name not in country.templates:
                need_eq = ars.template([sf], [])["need"]
                if all(industry.design(w, country, eq) is not None for eq in need_eq):
                    country.templates[sf_name] = ars.template([sf] * 6, ["engineer", "artillery"])
        if self.strategy["upgrade_mot_to_mech"] and "mechanized" in ars.units:
            if industry.design(w, country, "mechanized_equipment") is not None:
                for tname, tmpl in list(country.templates.items()):
                    bats = tmpl.get("battalions", ())
                    if "motorized" in bats:
                        new_bats = ["mechanized" if b == "motorized" else b for b in bats]
                        country.templates[tname] = ars.template(new_bats, list(tmpl.get("support", ())))

    def _maybe_plan_paradrop(self, w, country, tag):
        """Proactively direct air superiority & queue paradrops onto enemy coastal ports/VPs when >=70% air."""
        from . import air, operations
        theatre = getattr(w, "theatre", None)
        if theatre is None or not w.enemies(tag):
            return
        if country.air.get(air.TRANSPORT, 0.0) < 50:
            return
        enemies = w.enemies(tag)
        # Prefer island/overseas major ports (e.g. ENG) within transport air range
        ctrl = theatre.ctrl
        coast = getattr(getattr(theatre, "sea", None), "coast", ())
        target_prov = None
        target_region = None
        for e_tag in sorted(enemies, key=lambda t: (0 if t == "ENG" else (1 if w.is_major(t) else 2), t)):
            if w.countries[e_tag].capitulated:
                continue
            for p in coast:
                if ctrl.get(p) == e_tag and operations._province_in_range(theatre, tag, p):
                    reg = theatre.air.region_of.get(p)
                    if reg is not None:
                        target_prov = p
                        target_region = reg
                        break
            if target_prov is not None:
                break
        if target_prov is None:
            return
        # Signal proactive fighter focus on target_region
        if getattr(w, "paradrop_region", None) is None:
            w.paradrop_region = {}
        w.paradrop_region[tag] = target_region
        air_thr = float(self.strategy.get("paradrop_air_threshold") or 0.70)
        if theatre.air.superiority_ratio(tag, target_region) < air_thr:
            return
        # Continuous paradrop commitment: scales from 1 to 6 divisions with paradrop_share
        p_share = self.strategy.get("paradrop_share")
        max_divs = max(1, min(6, int(round(1 + 16.0 * float(p_share))))) if p_share is not None else 2
        queued = {q["division_idx"] for q in operations.state(w)["paradrops"] if q["tag"] == tag}
        if len(queued) >= max_divs:
            return
        cands = [
            idx for idx, d in enumerate(country.divisions)
            if idx not in queued and not d.get("fighting") and not d.get("sea")
        ]
        cands.sort(key=lambda idx: (0 if "paratrooper" in country.divisions[idx].get("template", "").lower() else 1, idx))
        for idx in cands[:max_divs - len(queued)]:
            operations.plan_paradrop(w, tag, idx, target_prov)

    def _manual_entries(self):
        """Normalized [(target, date_obj, declare_bool)] for configured manual justifications."""
        entries = []
        if self.strategy["early_justify_target"]:
            j_day = dt.date.fromisoformat(self.strategy["early_justify_date"] or "1936-02-01")
            entries.append((self.strategy["early_justify_target"], j_day, True))
        for item in self.strategy["manual_justifications"] or ():
            entries.append((item["target"], dt.date.fromisoformat(item["date"]), item["declare"]))
        return entries

    def scheduled_justifications(self, w, tag="GER"):
        """Targets to start justifying on today according to the player's manual justification strategy."""
        from . import justify
        c = w.countries[tag]
        targets = []
        seen = set()
        allies = w.allies(tag)
        for target, j_day, _ in self._manual_entries():
            key = (target, j_day)
            if target in seen or key in self._started_justifications or w.date < j_day:
                continue
            if not w.exists(target) or w.countries[target].capitulated:
                continue
            if w.at_war(tag, target) or target in allies or target in c.pacts:
                continue
            if target in c.justifying or target in c.wargoals:
                self._started_justifications.add(key)
                continue
            if justify.refusal(w, tag, target) is None:
                seen.add(target)
                targets.append(target)
                self._started_justifications.add(key)
        return targets

    def scheduled_wars(self, w):
        """Targets Germany declares war on today because the strategy says so (war declarations are a choice)."""
        targets = []
        c = w.countries[self.tag]
        for target, _, declare in self._manual_entries():
            if (declare and target in c.wargoals and target not in targets
                    and w.exists(target) and not w.countries[target].capitulated
                    and not w.at_war(self.tag, target)):
                targets.append(target)
        rules = self.strategy["reactive_rules"] or {}
        want = False
        day = self.strategy["ussr_date"]
        if day and w.date >= dt.date.fromisoformat(day):
            want = True
        after_fra = rules.get("ussr_after_france_days")
        if after_fra is not None:
            self.observe(w)
            if self._france_cap_date is not None and (w.date - self._france_cap_date).days >= after_fra:
                want = True
        if want:
            min_ratio = rules.get("ussr_min_army_ratio")
            ok_ratio = True
            if min_ratio is not None:
                obs = self.observe(w)
                sov = obs["countries"].get("SOV")
                if sov and sov["divisions"] is not None:
                    est_sov = 0.5 * (sov["divisions"][0] + sov["divisions"][1])
                    if est_sov > 0 and obs["me"]["divisions"] / est_sov < min_ratio:
                        ok_ratio = False
            if ok_ratio and "SOV" not in targets:
                targets.append("SOV")
        return targets

    def choose_focus(self, country):
        wanted = self.strategy
        if country.tag == self.tag and wanted["focus_priorities"]:
            available = set(focuses.available(self.ai.w, country))
            for name in wanted["focus_priorities"]:
                if name in available:
                    return name
        after = wanted["growth_after"]
        if wanted["economy"] == "growth" and (after is None or after in country.done):
            available = set(focuses.available(self.ai.w, country))
            for name in GROWTH:
                if name in available:
                    return name
        name = self.ai.choose_focus(country)
        if wanted["economy"] == "growth" and name == "GER_the_four_year_plan":
            # exclusive with the branch: it must not be taken while waiting for `growth_after`
            others = [n for n in focuses.available(self.ai.w, country) if n != name]
            name = after if after in others else (others[0] if others else None)
        return name

    def choose_construction(self, w, country, queued):
        if country.tag != self.tag:
            return self.ai.choose_construction(w, country, queued)
        targets = None
        if (self.strategy["refineries"] is not None or self.strategy["silos"] is not None
                or self.strategy["dockyards_build"] is not None):
            targets = {}
            if self.strategy["refineries"] is not None:
                ref_from = self.strategy["refineries_from"]
                if ref_from is not None and w.date < dt.date.fromisoformat(ref_from):
                    targets["synthetic_refinery"] = 0
                else:
                    targets["synthetic_refinery"] = self.strategy["refineries"]
            elif self.ai is not None:
                ai_targets = self.ai.strategy_values(country, "building_target")
                if "synthetic_refinery" in ai_targets:
                    targets["synthetic_refinery"] = ai_targets["synthetic_refinery"]
            if self.strategy["silos"] is not None:
                targets["fuel_silo"] = self.strategy["silos"]
            if self.strategy["dockyards_build"] is not None:
                targets["dockyard"] = self.strategy["dockyards_build"]
        until = dt.date.fromisoformat(self.strategy["civ_until"])
        rules = self.strategy["reactive_rules"] or {}
        if rules.get("civ_switch_tension") is not None:
            obs = self.observe(w)
            if obs["tension"] >= rules["civ_switch_tension"] and until > w.date:
                until = w.date
        return self.ai.choose_construction(w, country, queued, until, targets)

    def _parametric_production(self, w, country, capacity):
        if not capacity:
            return {}
        air_mix = {}
        for line in country.lines:
            if industry.PLANE in line["item"]:
                air_mix[line["item"]] = air_mix.get(line["item"], 0.0) + max(1.0, float(line["factories"]))
        if not air_mix:
            for cand in ("small_plane_airframe", "small_plane_cas_airframe"):
                if industry.design(w, country, cand) is not None:
                    air_mix[cand] = 1.0
        air_share = self.strategy["air_share"]
        if air_share is None:
            used = sum(line["factories"] for line in country.lines)
            air_share = sum(line["factories"] for line in country.lines if industry.PLANE in line["item"]) / used if used else 0.0
        air_seats = min(capacity, round(air_share * capacity)) if air_mix else 0
        wanted = industry.apportion(air_mix, air_seats) if air_seats > 0 else {}
        ground = capacity - sum(wanted.values())
        if ground <= 0:
            return wanted
        base = {k: v for k, v in self.ai.choose_production(w, country).items() if industry.PLANE not in k}
        if not base:
            base = {"infantry_equipment": 1.0}
        armor_share = self.strategy["armor_share"]
        if armor_share is None:
            wanted.update(industry.apportion(base, ground))
            return wanted
        armor = {k: v for k, v in base.items() if any(tok in k for tok in ARMOR_ITEMS)}
        other = {k: v for k, v in base.items() if k not in armor}
        if not armor and armor_share > 0:
            for cand in ("medium_tank_chassis", "light_tank_chassis", "motorized_equipment", "mechanized_equipment"):
                if industry.design(w, country, cand) is not None:
                    armor[cand] = 1.0
        armor_seats = min(ground, round(armor_share * ground)) if armor else 0
        other_seats = ground - armor_seats
        if armor_seats > 0:
            wanted.update(industry.apportion(armor, armor_seats))
        if other_seats > 0:
            wanted.update(industry.apportion(other or base, other_seats))
        return wanted

    def _has_real_medium_tank(self, w, country):
        """True once a combat-capable medium tank chassis (not 1936 gwtank soft_attack=0) is unlocked."""
        if "basic_medium_tank_chassis" in country.techs:
            return True
        design = industry.design(w, country, "medium_tank_chassis")
        if design is None:
            return False
        return design.get("model") != "medium_tank_chassis_0" and design.get("stats", {}).get("soft_attack", 0.0) > 0.0

    def _has_real_heavy_tank(self, w, country):
        if "basic_heavy_tank_chassis" in country.techs:
            return True
        design = industry.design(w, country, "heavy_tank_chassis")
        return design is not None and design.get("stats", {}).get("soft_attack", 0.0) > 0.0

    def _maybe_upgrade_panzer_template(self, w, country):
        if self._panzer_upgraded:
            return
        if "Panzer-Division" not in country.templates:
            return
        target_bat = None
        if self.strategy["upgrade_panzer_to_heavy"] and self._has_real_heavy_tank(w, country):
            target_bat = "heavy_armor"
        elif self.strategy["upgrade_panzer_to_medium"] and self._has_real_medium_tank(w, country):
            target_bat = "medium_armor"
        if not target_bat:
            return
        tmpl = country.templates["Panzer-Division"]
        battalions = [target_bat if b == "light_armor" else b for b in tmpl["battalions"]]
        support = list(tmpl["support"])
        country.templates["Panzer-Division"] = forces.arsenal(w.c).template(battalions, support)
        self._panzer_upgraded = True

    def _granular_production(self, w, country, capacity):
        if not capacity:
            return {}
        active = {}
        nav_cap = self.strategy["nav_bomber_cap"]
        for item, wt in (self.strategy["production_weights"] or {}).items():
            if wt <= 0:
                continue
            if item == "small_plane_naval_bomber_airframe" and nav_cap is not None:
                if country.air.get(item, 0.0) >= nav_cap:
                    continue
            if item == "medium_tank_chassis":
                if self._has_real_medium_tank(w, country):
                    active[item] = active.get(item, 0.0) + wt
                elif industry.design(w, country, "light_tank_chassis") is not None:
                    active["light_tank_chassis"] = active.get("light_tank_chassis", 0.0) + wt
            elif item != "convoy" and not item.startswith("ship_") and industry.design(w, country, item) is not None:
                active[item] = active.get(item, 0.0) + wt
        if not active:
            active = {"infantry_equipment": 1.0}
        gain = self.strategy["adaptive_production_gain"]
        if gain and gain > 0.0:
            raw_def = forces.deficit(country)
            stock = country.equipment + country.air
            for item in list(active):
                need = raw_def.get(item, 0.0)
                shortage = need - stock.get(item, 0.0)
                if shortage > 0.0:
                    active[item] *= 1.0 + gain * min(2.0, shortage / max(100.0, need))
        return industry.apportion(active, capacity)

    def choose_production(self, w, country):
        """Germany's candidate allocation; other countries retain the unchanged AI choice.

        'retain' protects the factories on current equipment types when capacity permits; spare
        factories follow the baseline's unmet target. Capacity losses shrink allocations, and an
        explicit schedule or the 'ai' candidate may close a line deliberately. industry.allocate
        remains responsible for model selection, efficiency dilution and recording the changes.
        """
        if country.tag != self.tag:
            return self.ai.choose_production(w, country)
        self._maybe_upgrade_panzer_template(w, country)
        capacity = max(0, int(country.eco["mil"]))
        for day, weights in reversed(self.production_schedule):
            if day <= w.date:
                for item, weight in weights.items():
                    if weight and (item == "convoy" or item.startswith("ship_") or industry.design(w, country, item) is None):
                        raise ValueError(f"scheduled military equipment unavailable on {w.date}: {item}")
                return industry.apportion(weights, capacity)
        if self.strategy["production_weights"] is not None:
            return self._granular_production(w, country, capacity)
        if self.strategy["air_share"] is not None or self.strategy["armor_share"] is not None:
            return self._parametric_production(w, country, capacity)
        if self.strategy["production"] == "ai":
            return self.ai.choose_production(w, country)
        if not capacity:
            return {}
        current = Counter()
        for line in country.lines:
            if line["factories"] > 0:
                current[line["item"]] += line["factories"]
        used = sum(current.values())
        if used > capacity:
            return industry.apportion(current, capacity)
        if used == capacity:
            return dict(current)
        target = self.ai.choose_production(w, country)
        deficit = {item: max(0, n - current[item]) for item, n in target.items()}
        weights = deficit if any(deficit.values()) else (target or current)
        current.update(industry.apportion(weights, capacity - used))
        return dict(current)

    def _parametric_research(self, w, country, options):
        if country.tag != self.tag or not options:
            return self.ai.choose_research(w, country, options)
        prios = self.strategy["research_priorities"]
        ctx = Ctx(w, country)
        techs = research.tree(w.c).techs
        weights = []
        for name in options:
            body = techs[name]
            ahead = research.years_ahead(w, body)
            x = weight(ctx, get(body, "ai_will_do", []), 1.0) if ahead <= 1 else 0.0
            x = max(0.0, x) * (0.5 if ahead > 0 else 1.0)
            if x > 0 and prios:
                cats = {v for _, block in items(body, "categories") for v in values(block)}
                for key, mult in prios.items():
                    if key == name or key in cats or key in name:
                        x *= mult
            weights.append(x)
        picked = draw(w.rng, options, weights)
        return picked if picked is not None else self.ai.choose_research(w, country, options)

    def _parametric_training(self, w, country):
        if country.tag != self.tag:
            return self.ai.choose_training(w, country)
        mix = dict(forces.training_mix(country))
        cap_factor = self.strategy["training_cap_factor"] if self.strategy["training_cap_factor"] is not None else 1.0
        cap = max(2, round(cap_factor * (country.eco["mil"] // 3)))
        if not mix or len(country.training) >= cap:
            return None
        armor_w = self.strategy["armor_training_weight"]
        if armor_w is not None:
            adjusted = {}
            for name, count in mix.items():
                tpl = country.templates.get(name, {})
                bats = " ".join(tpl.get("battalions", []))
                is_mobile = any(tok in name.lower() or tok in bats for tok in ("tank", "armor", "panzer", "motorized", "mechanized"))
                adjusted[name] = count * armor_w if is_mobile else float(count)
            if any(v > 0 for v in adjusted.values()):
                mix = {k: v for k, v in adjusted.items() if v > 0}
        have = Counter(d["template"] for d in country.divisions + country.training)
        ready = [name for name in mix if forces.can_train(w, country, name)]
        return min(ready, key=lambda n: (have[n] / max(1e-6, mix[n]), n)) if ready else None

    def _parametric_law(self, country, candidates):
        if country.tag != self.tag:
            return self.ai.choose_law(country, candidates)
        prios = self.strategy["law_priorities"]
        ranked = [(prios.get(name, 0.0), name) for name, _ in candidates if prios.get(name, 0.0) > 0]
        if ranked:
            return max(ranked)[1]
        return self.ai.choose_law(country, candidates)

    def _closed_loop_law(self, country, candidates):
        """Country-agnostic closed-loop controller with hysteresis across economy, trade, and conscription laws."""
        w = self.ai.w
        if not candidates:
            return None
        cand_names = [name for name, _ in candidates]
        slot = w.c.ideas.get(cand_names[0], (None,))[0]
        current = next((i for i in country.ideas if w.c.ideas.get(i, (None,))[0] == slot), None)

        if slot == "trade_laws":
            t_peace = self.strategy["trade_law_peace"]
            t_war = self.strategy["trade_law_war"]
            t_ratio = self.strategy["trade_import_civ_ratio"]
            if t_peace is None and t_war is None and t_ratio is None:
                return self._parametric_law(country, candidates) if self.strategy["law_priorities"] else self.ai.choose_law(country, candidates)
            # 180-day hysteresis cooldown to prevent wasting 150 PP oscillating
            last_t = self._last_law_switch.get("trade_laws")
            if last_t is not None and (w.date - last_t).days < 180:
                return None
            order = ("free_trade", "export_focus", "limited_exports", "closed_economy")
            at_war = bool(w.enemies(country.tag))
            desired = (t_war or t_peace) if at_war else (t_peace or t_war)
            if desired is None:
                desired = current if current in order else "export_focus"
            # Bidirectional closed-loop hysteresis on resource import cost ratio (import_civs / civ)
            if t_ratio is not None and desired in order:
                civ_tot = max(1, country.eco.get("civ", 1))
                trade_cost = country.eco.get("import_civs", 0)
                ratio_now = trade_cost / civ_tot
                base_idx = order.index(current) if current in order else order.index(desired)
                if ratio_now > t_ratio:
                    desired = order[min(len(order) - 1, base_idx + 1)]
                elif ratio_now < 0.5 * t_ratio:
                    desired = order[max(0, min(base_idx - 1, order.index(desired)))]
            if desired == current:
                return None
            if desired in cand_names:
                self._last_law_switch["trade_laws"] = w.date
                return desired
            # Fallback to nearest available tier if desired is unavailable (e.g. closed_economy requires war)
            if desired in order:
                d_idx = order.index(desired)
                avail = sorted((abs(order.index(n) - d_idx), n) for n in cand_names if n in order)
                if avail and avail[0][1] != current:
                    cur_idx = order.index(current) if current in order else -1
                    if cur_idx < 0 or abs(order.index(avail[0][1]) - d_idx) < abs(cur_idx - d_idx):
                        self._last_law_switch["trade_laws"] = w.date
                        return avail[0][1]
            return None

        if slot == "economy":
            target = self.strategy["economy_law_target"]
            if target is None:
                return self._parametric_law(country, candidates) if self.strategy["law_priorities"] else self.ai.choose_law(country, candidates)
            last_e = self._last_law_switch.get("economy")
            if last_e is not None and (w.date - last_e).days < 180:
                return None
            eco_order = (
                "undisturbed_isolation", "isolation", "civilian_economy",
                "low_economic_mobilisation", "partial_economic_mobilisation",
                "war_economy", "tot_economic_mobilisation", "totaler_krieg_economy",
            )
            if target not in eco_order:
                if target in cand_names:
                    self._last_law_switch["economy"] = w.date
                    return target
                return None
            t_idx = eco_order.index(target)
            cur_idx = eco_order.index(current) if current in eco_order else -1
            min_mp_k = self.strategy["tot_mob_min_manpower_k"]
            mp_floor = min_mp_k if min_mp_k is not None else 500.0
            mp_k = forces.manpower_free(w, country) / 1000.0
            # Bidirectional step-down: leave total mobilisation if manpower drops below 50% of floor
            if current in ("tot_economic_mobilisation", "totaler_krieg_economy") and mp_k < 0.5 * mp_floor:
                if "war_economy" in cand_names:
                    self._last_law_switch["economy"] = w.date
                    return "war_economy"
                return None
            if cur_idx >= t_idx:
                return None
            best = None
            for n in cand_names:
                if n not in eco_order:
                    continue
                idx = eco_order.index(n)
                if idx <= cur_idx or idx > t_idx:
                    continue
                if n in ("tot_economic_mobilisation", "totaler_krieg_economy") and mp_k < mp_floor:
                    continue
                if best is None or idx > eco_order.index(best):
                    best = n
            if best:
                self._last_law_switch["economy"] = w.date
            return best

        if slot == "mobilization_laws":
            cap = self.strategy["conscription_law_cap"]
            trig_k = self.strategy["conscription_trigger_k"]
            if cap is None and trig_k is None:
                return self._parametric_law(country, candidates) if self.strategy["law_priorities"] else self.ai.choose_law(country, candidates)
            last_m = self._last_law_switch.get("mobilization_laws")
            if last_m is not None and (w.date - last_m).days < 180:
                return None
            man_order = (
                "disarmed_nation", "volunteer_only", "limited_conscription",
                "extensive_conscription", "service_by_requirement",
                "all_adults_serve", "scraping_the_barrel",
            )
            cur_idx = man_order.index(current) if current in man_order else -1
            cap_idx = man_order.index(cap) if cap in man_order else len(man_order) - 1
            mp_k = forces.manpower_free(w, country) / 1000.0
            threshold = trig_k if trig_k is not None else 400.0
            # Bidirectional step-down: demobilize from industrial-penalty laws once manpower recovers cleanly
            if cur_idx >= man_order.index("service_by_requirement") and mp_k > 2.5 * threshold:
                lower = sorted((man_order.index(n), n) for n in cand_names if n in man_order and man_order.index("extensive_conscription") <= man_order.index(n) < cur_idx)
                if lower:
                    self._last_law_switch["mobilization_laws"] = w.date
                    return lower[-1][1]
            if cur_idx >= cap_idx or mp_k >= threshold:
                return None
            # Step up by the lowest available tier above current (avoid jumping straight to scraping_the_barrel)
            higher = sorted((man_order.index(n), n) for n in cand_names if n in man_order and cur_idx < man_order.index(n) <= cap_idx)
            if higher:
                self._last_law_switch["mobilization_laws"] = w.date
                return higher[0][1]
            return None

        return self._parametric_law(country, candidates) if self.strategy["law_priorities"] else self.ai.choose_law(country, candidates)

    def _choose_advisors_dynamic(self, w, country):
        """Country-agnostic dynamic advisor selector based on `advisor_focus` trait weights."""
        focus = self.strategy["advisor_focus"]
        if not focus or country.political_power < 180:
            return []
        trait_defs = characters.defs().traits
        focus_keys = {
            "industry": ("production_speed", "industrial_capacity", "consumer_goods", "factory", "line_change", "research_speed"),
            "pp": ("political_power", "stability", "war_support", "compliance"),
            "army": ("army_", "armor", "motorized", "artillery", "org", "breakthrough", "planning", "experience_gain_army"),
            "air": ("air_", "cas", "fighter", "experience_gain_air", "ace"),
            "balanced": ("production_speed", "industrial_capacity", "political_power", "army_attack", "air_superiority", "research_speed"),
        }[focus]
        best_score, best_token = 0.0, None
        for cid in sorted(country.characters):
            ch = w.chars.get(cid)
            if ch is None or ch.dead:
                continue
            for token, role in ch.advisor_roles.items():
                if token in country.ideas:
                    continue
                if country.political_power < role.get("cost", 150.0) + 30.0:
                    continue
                score = 0.0
                for tr in role.get("traits", ()):
                    mods = trait_defs.get(tr, {})
                    for k, val in mods.items():
                        if any(fk in k for fk in focus_keys):
                            score += abs(val) * (10.0 if "consumer_goods" in k and val < 0 else 5.0 if val > 0 else 0.0)
                if score > best_score:
                    best_score, best_token = score, token
        if best_token and characters.hire_advisor(w, country, best_token) is None:
            w.log(country.tag, "advisor", "hire", best_token)
            return [best_token]
        return []

    def _choose_advisors(self, w, country):
        if country.tag != self.tag or not self.strategy["advisors"]:
            return []
        hired = []
        for token in self.strategy["advisors"]:
            if token not in country.ideas and characters.hire_advisor(w, country, token) is None:
                w.log(country.tag, "advisor", "hire", token)
                hired.append(token)
        return hired
