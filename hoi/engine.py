"""The world advanced day by day: focuses, events, decisions, laws, politics, war declarations.

Economy, research and armies of every country run daily; wars are fought on the province map.

Every rule that is not read from the files is listed in ASSUMPTIONS.
"""
import datetime as dt
from heapq import heappop

from clausewitz import items, get, values

from . import ai_templates, psi, balance_of_power, morale
from . import focus as focuses
from . import factions, justify, view
from . import armies, civil_war, combat, forces, fuel, industry, intel, lendlease, majors, projects, navy, occupation, operations, subjects, research, sea, supply
from . import war as land
from . import modifiers
from .ai import AI, draw
from .script import Ctx, check, run, value, weight
from .setup import new_world, choose_tree
from .world import Country

ASSUMPTIONS = [
    "stratégie `declare_war` de l'IA : somme négative = pas de déclaration contre cette cible ; 500 ou plus = "
    "déclaration même sans supériorité (commentaire d'un fichier du jeu) ; il faut toujours un but de guerre",
    "`conquer` plus `avoid_starting_wars` : somme négative = pas de déclaration ; sinon les buts de guerre sont "
    "examinés du plus voulu au moins voulu",
    "stratégies de l'IA lues : `protect`, `declare_war`, `conquer`, `avoid_starting_wars`, `alliance`, "
    "`dont_join_wars_with`, `diplo_action_*` pour l'appel et l'entrée en guerre ; ignorées pour l'instant : "
    "`antagonize`, `prepare_for_war`, `befriend` et les autres",
    "l'IA ne justifie pas elle-même de but de guerre : ils viennent des focus, décisions et événements",
    "l'IA tire focus, options, décisions et lois proportionnellement à leurs poids",
    "un focus ne coûte pas de pouvoir politique ; une condition `available` non évaluable le bloque",
    "pouvoir politique : 2 par jour, plus les modificateurs des idées et modificateurs dynamiques",
    "décisions de l'IA revues toutes les deux semaines (grandes puissances) ou tous les deux mois (autres), "
    "trois à la fois au plus ; une décision de poids nul pour l'IA n'est pas examinée",
    "les décisions à cible ne visent que les cibles listées, les pays existants ou les états du pays",
    "les événements spontanés sont tirés une fois par mois, p = 1 - 0,5^(30 / délai) ; sans délai écrit, 1 jour",
    "l'IA déclare la guerre 30 jours après avoir un but de guerre si elle a plus d'usines que la cible, "
    "sauf contre un allié, un satellite ou un partenaire de pacte",
    "l'IA ne justifie pas elle-même de but de guerre",
    "une grande puissance garantit les pays dont la somme des stratégies `protect` atteint 100",
    "élections, guerres civiles et conseillers ne sont pas simulés",
    "un pays créé en cours de partie (`create_dynamic_country`, Vichy) reprend la politique, les idées, les "
    "technologies et les modèles de l'original, sans armée ni stock",
    "l'IA ne revient jamais à une loi de mobilisation plus faible",
] + (justify.ASSUMPTIONS + factions.ASSUMPTIONS + view.ASSUMPTIONS + forces.ASSUMPTIONS + industry.ASSUMPTIONS + research.ASSUMPTIONS
     + land.ASSUMPTIONS + fuel.ASSUMPTIONS + sea.ASSUMPTIONS + supply.ASSUMPTIONS + combat.ASSUMPTIONS)

URGENT_LAW = 10.0      # ASSUMED: script weight that makes the AI change a conscription law without lacking men
LAW_SLOTS = ("economy", "trade_laws", "mobilization_laws")
IDEOLOGIES = ("democratic", "communism", "fascism", "neutrality")


class Engine:
    def __init__(self, world, ai=None, policies=None):
        self.w = world
        self.ai = ai or AI(world)
        world.human_tags = {t for t, p in (policies or {}).items() if not getattr(p, "ai_wars", False)}
        self.policies = policies or {}            # tag -> object with the AI's choosing methods
        if world.settings.player is None and len(self.policies) == 1:
            world.settings.player = next(iter(self.policies))
        self._monthly_events = self._index_events()
        self._decisions = {}                      # tag -> (name, category, body) not excluded for good
        self._root_part = {}                      # decision -> conditions that do not read the target
        self._wars_seen = set()
        self._factions_seen = {t: c.faction for t, c in world.countries.items()}
        self._government_seen = {t: c.government for t, c in world.countries.items()}
        self._owner_seen = {t: bool(world.owned[t]) for t in world.countries}
        self.capitulations = []
        self.theatre = land.Theatre(world, self._capitulated)
        world.theatre = self.theatre         # read by the surrender_progress condition
        self.theatre.ai = self.ai            # air priorities of the AI files

    def chooser(self, tag):
        return self.policies.get(tag, self.ai)

    # ---------------------------------------------------------------- start
    def start(self):
        w = self.w
        nobody = w.country("---")
        for block in w.c.on_actions.get("on_startup", []):
            for _, effects in items(block, "effect"):
                run(Ctx(w, nobody), effects)
        for tag in list(w.countries):
            if w.exists(tag):
                self.ai.refresh_plans(w.countries[tag])
        self._events()
        self._economy()
        self._remember()

    def _economy(self):
        """Weekly: balances and world market; monthly: factory allocation."""
        w = self.w
        industry.refresh(w)
        for country in self.existing():
            if country.ideas or country.dynamic:                      # weekly drifts of ideas (strikes...)
                m = modifiers.total(w, country, "stability_weekly", "war_support_weekly")
                country.stability = max(0.0, min(1.0, country.stability + m["stability_weekly"]))
                country.war_support = max(0.0, min(1.0, country.war_support + m["war_support_weekly"]))
            if country.eco["mil"] and (not country.lines or w.date.day <= 7):
                industry.allocate(w, country, self.chooser(country.tag).choose_production(w, country))

    def _remember(self):
        w = self.w
        self._wars_seen = set(w.wars)
        self._factions_seen = {t: c.faction for t, c in w.countries.items()}
        self._government_seen = {t: c.government for t, c in w.countries.items()}
        self._owner_seen = {t: bool(w.owned[t]) for t in w.countries}

    def existing(self):
        w = self.w
        return [c for t, c in w.countries.items() if w.owned[t]]

    # ---------------------------------------------------------------- time
    def run_until(self, end):
        while self.w.date < end:
            self.day()

    def day(self):
        w = self.w
        w.date += dt.timedelta(days=1)
        self._expiries()
        armies.daily_command_power(w)
        justify.daily(w)
        if (w.date.toordinal()) % 7 == 0:
            for _t, _p in self.policies.items():
                if hasattr(_p, 'apply_intel'):
                    _p.apply_intel(w, _t)
                if hasattr(_p, 'push_air_orders'):
                    _p.push_air_orders(w, _t)
            occupation.weekly(w)
            navy.weekly(w)
            balance_of_power.weekly(w)
            morale.weekly(w)
            intel.weekly(w)
            subjects.weekly(w)
            majors.weekly_majors(w)
            majors.weekly_volunteers(w, self.ai, {t for t, p in self.policies.items() if not getattr(p, "ai_wars", False)})
            lendlease.weekly(w, self.ai)
            operations.weekly(w, self.theatre)
            projects.weekly(w)
            self._air_strikes()
            self._economy()
            factions.weekly(w, self.ai, {t for t, p in self.policies.items() if not getattr(p, "ai_wars", False)})
        if w.date.day == 1:
            factions.invitations(w, self.ai)
            civil_war.civil_wars_monthly(w, lambda name, a, b: self._on_action(name, w.countries[a], w.countries[b]))
        civil_war.elections_monthly(w)
        first = w.date.day == 1
        for n, country in enumerate(self.existing()):
            self._politics(country)
            if country.focus is None:
                self._choose_focus(country)
            focuses.daily(w, country)
            self._on_action("on_daily_" + country.tag, country)
            if first:
                self._monthly(country)
            if (w.date.toordinal() + n) % 7 == 0:
                self._on_action("on_weekly", country)
                self._on_action("on_weekly_" + country.tag, country)
                self._missions(country)
                week = (w.date.toordinal() + n) // 7
                if week % (2 if w.is_major(country.tag) else 9) == 0:
                    self._take_decisions(country)
                elif self.chooser(country.tag) is self.ai:
                    self._take_decisions(country, urgent=True)
                self._declare_wars(country)
            self._running_decisions(country)
            if country.eco is not None:
                chooser = self.chooser(country.tag)
                industry.construction(w, country, chooser)
                industry.production(w, country)
                forces.daily(w, country)
                forces.mobilize(w, country)
                research.daily(w, country, chooser)
                if (w.date.toordinal() + n) % 7 == 3:
                    forces.weekly(w, country, chooser)
        self._events()
        self.theatre.day()
        self._notify()
        self._announce()
        self._events()

    def _monthly(self, country):
        w = self.w
        if country.tree and w.date.month in (1, 4, 7, 10):
            tree = choose_tree(w, country.tag)
            if tree and tree != country.tree and not country.done and not country.focus:
                country.tree = tree
        self.ai.refresh_plans(country)
        chooser = self.chooser(country.tag)
        self._laws(country)
        if hasattr(chooser, "choose_advisors") and (chooser is not self.ai or not self._needs_conscription_pp(country)):
            chooser.choose_advisors(w, country)
        if chooser is self.ai:
            ai_templates.monthly(w, country)
        self._drift(country)
        self._guarantees(country)
        self._timed_events(country)
        self._on_action("on_monthly", country)
        self._on_action("on_monthly_" + country.tag, country)

    def _expiries(self):
        w = self.w
        if w.flag_expiry:
            keep = []
            for when, flags, name in w.flag_expiry:
                if when <= w.date:
                    flags.pop(name, None)
                else:
                    keep.append((when, flags, name))
            w.flag_expiry = keep
        for country in w.countries.values():
            for name, when in list(country.idea_expiry.items()):
                if when <= w.date:
                    country.ideas.discard(name)
                    del country.idea_expiry[name]
            for name, when in list(country.dynamic.items()):
                if when is not None and when <= w.date:
                    del country.dynamic[name]
            for target, goal in list(country.wargoals.items()):
                if goal["expires"] is not None and goal["expires"] <= w.date:
                    del country.wargoals[target]
                    w.log(country.tag, "diplomacy", "wargoal_expired", target)

    # ---------------------------------------------------------------- politics
    def _politics(self, country):
        d = self.w.c.defines["NCountry"]
        if country.ideas or country.dynamic:
            m = modifiers.total(self.w, country, "political_power_gain", "political_power_factor",
                                "political_power_cost")
        else:
            m = {"political_power_gain": 0.0, "political_power_factor": 0.0, "political_power_cost": 0.0}
        gain = (d.get("BASE_POLITICAL_POWER_INCREASE", 2.0) + m["political_power_gain"]) * (
            1 + m["political_power_factor"]) - m["political_power_cost"]       # daily upkeep of ideas
        s = modifiers.stability(self.w, country)
        gain *= 1 + (industry.static("stability_good_modifier").get("political_power_factor", 0) * max(0, s - 0.5) * 2
                     + industry.static("stability_bad_modifier").get("political_power_factor", 0) * max(0, 0.5 - s) * 2)
        if country.focus is not None:
            gain -= float(self.w.c.defines.get("NFocus", {}).get("FOCUS_POINT_COST", 1.0))
        gain = max(0.0, gain)
        country.political_power = min(2000.0, country.political_power + gain)

    def _drift(self, country):
        m = modifiers.total(self.w, country, *[i + "_drift" for i in IDEOLOGIES])
        moved = False
        for ideology in IDEOLOGIES:
            drift = m[ideology + "_drift"]
            if drift:
                moved = True
                country.popularity[ideology] = max(0.0, country.popularity.get(ideology, 0.0) + drift * 30 / 100)
        if moved:
            total = sum(country.popularity.values())
            if total > 0:
                for k in country.popularity:
                    country.popularity[k] /= total

    def _short_of_men(self, country):
        """Free manpower under MANPOWER_RATIO_REQUIRED_TO_PRIO_MOBILIZATION_LAW of the men in the field, the present law being used up."""
        d = self.w.c.defines.get("NAI", {})
        if country.mobilized is not None and country.mobilized < d.get(
                "MOBILIZATION_RATIO_REQUIRED_TO_RAISE_MOBILIZATION_LAW", 0.95) * forces.recruitable(self.w, country):
            return False
        # ASSUMED: the men of the army the AI aims at count too; the recorded games raise the law before the divisions exist
        men = [country.templates[d["template"]]["manpower"] for d in country.divisions if d["template"] in country.templates]
        if self.w.is_major(country.tag) and men and (self.ai.wanted_divisions(self.w, country) * sum(men) / len(men) + forces.crews(self.w, country)
                                                     > forces.recruitable(self.w, country)):
            return True
        ratio = psi.literal(self.w, "ai.law_manpower", 0.55)
        return forces.manpower_free(self.w, country) < ratio * (forces.in_army(self.w, country) + forces.crews(self.w, country))

    def _laws(self, country):
        w = self.w
        if country.political_power < 150:
            return
        ctx = Ctx(w, country)
        chooser = self.chooser(country.tag)
        allow_step_back = getattr(chooser, "has_law_policy", False)
        for slot in LAW_SLOTS:
            current = next((i for i in country.ideas if w.c.ideas.get(i, (None,))[0] == slot), None)
            candidates = []
            for name, (s, body) in self._law_list(slot):
                if name == current or (current and not allow_step_back and self._weaker(slot, body, w.c.ideas[current][1])):
                    continue
                if country.political_power < value(ctx, get(body, "cost", "150"), 150):
                    continue
                if any(check(ctx, get(body, key, [])) is not True for key in ("allowed", "visible", "available")):
                    continue
                candidates.append((name, body))
            if not candidates:
                continue
            picked = chooser.choose_law(country, candidates)
            if not picked:
                continue
            body = w.c.ideas[picked][1]
            new = weight(ctx, get(body, "ai_will_do", []), 0.0)
            old = weight(ctx, get(w.c.ideas[current][1], "ai_will_do", []), 0.0) if current else 0.0
            override = (getattr(chooser, "has_law_policy", False)
                        or (getattr(chooser, "has_law_priorities", False)
                            and (chooser.strategy.get("law_priorities") or {}).get(picked, 0.0) > 0))
            short = slot == "mobilization_laws" and not override and self._short_of_men(country)
            if slot == "mobilization_laws" and new < URGENT_LAW and not override and not short:
                continue
            # NAI.CURRENT_LAW_SCORE_BONUS: the law in force keeps an advantage, so a country at peace seldom changes
            kept = 0.0 if short or getattr(chooser, "has_law_policy", False) else w.c.defines.get("NAI", {}).get("CURRENT_LAW_SCORE_BONUS", 50.0)
            if new > old + kept or override:
                country.political_power -= value(ctx, get(body, "cost", "150"), 150)
                run(ctx, [("add_ideas", "=", picked)])
                w.log(country.tag, "law", slot, picked)
                return

    # ---------------------------------------------------------------- diplomacy
    def may_guarantee(self, country, target):
        w = self.w
        d = w.c.defines["NDiplomacy"]
        other = w.countries.get(target)
        if other is None or other is country or not w.exists(target) or target in country.guarantees:
            return False
        if w.at_war(country.tag, target) or target in w.allies(country.tag) or country.overlord or other.overlord:
            return False
        rules = w.c.ideology_rules.get(country.government, {})
        if other.government != country.government and not rules.get("can_guarantee_other_ideologies"):
            return False
        if w.tension < w.c.defines.get("NAI", {}).get("TENSION_MIN_FOR_GUARANTEE_VS_MINOR", 10):
            return False
        from . import specials
        if specials.tension_gate(w, country.tag, "guarantee"):
            return False
        return country.political_power >= d["GUARANTEE_COST"] * (1 + len(country.guarantees))

    def guarantee(self, country, target):
        w = self.w
        d = w.c.defines["NDiplomacy"]
        country.political_power -= d["GUARANTEE_COST"] * (1 + len(country.guarantees))
        country.guarantees.add(target)
        w.add_tension(d["TENSION_GUARANTEE"] * w.tension_scale(country.tag), f"{country.tag} guarantees {target}")
        w.log(country.tag, "diplomacy", "guarantee", target)

    def _guarantees(self, country):
        if not self.w.is_major(country.tag):
            return
        for target in self.chooser(country.tag).choose_guarantees(country):
            if self.may_guarantee(country, target):
                self.guarantee(country, target)

    # ---------------------------------------------------------------- laws
    def _law_list(self, slot):
        cache = getattr(self, "_laws_by_slot", None)
        if cache is None:
            cache = self._laws_by_slot = {}
            for name, (s, body) in self.w.c.ideas.items():
                if s in LAW_SLOTS:
                    cache.setdefault(s, []).append((name, (s, body)))
        return cache.get(slot, [])

    def _weaker(self, slot, new, old):
        """ASSUMED: the AI never steps back in mobilisation (recruits or consumer goods)."""
        key, sign = {"mobilization_laws": ("conscription", 1), "economy": ("consumer_goods_expected_value", -1)
                     }.get(slot, (None, 0))
        if key is None:
            return False
        of = lambda body: float(get(get(body, "modifier", []), key, 0))
        return sign * of(new) < sign * of(old)

    # ---------------------------------------------------------------- focuses
    def _choose_focus(self, country):
        name = self.chooser(country.tag).choose_focus(country)
        if name:
            focuses.start(self.w, country, name, origin="policy" if country.tag in self.policies else "rule")

    # ---------------------------------------------------------------- events
    def _index_events(self):
        """Events that fire on their own, with the tag they are reserved to when they say so."""
        out = []
        for ident, (kind, body) in self.w.c.events.items():
            if kind != "country_event" or get(body, "is_triggered_only") == "yes":
                continue
            trigger = get(body, "trigger", [])
            mtth = get(body, "mean_time_to_happen")
            if mtth is None:
                if not trigger:
                    continue
                mtth = "1"
            tags = {v for k, v in items(trigger) if k in ("tag", "original_tag") and isinstance(v, str)}
            out.append((ident, tags.pop() if len(tags) == 1 else None, trigger, mtth))
        return out

    def _timed_events(self, country):
        w = self.w
        ctx = Ctx(w, country)
        for ident, tag, trigger, mtth in self._monthly_events:
            if tag is not None and tag != country.original_tag:
                continue
            body = w.c.events[ident][1]
            if get(body, "fire_only_once") == "yes" and w.fired[ident]:
                continue
            if check(ctx, trigger) is not True:
                continue
            days = weight(ctx, mtth, 1.0)
            if days > 0 and w.rng.random() < 1 - 0.5 ** (30.0 / days):
                w.schedule(country.tag, ident, 0, ((), {}))

    def _events(self):
        w = self.w
        guard = 0
        while w.queue and w.queue[0][0] <= w.date and guard < 5000:
            _, _, tag, ident, origin = heappop(w.queue)
            guard += 1
            self.fire(tag, ident, origin)

    def fire(self, tag, ident, origin=None):
        w = self.w
        found = w.c.events.get(ident)
        country = w.countries.get(tag)
        if found is None or country is None:
            w.errors["unknown event"] += 1
            return
        if not w.owned[tag]:
            return
        _, body = found
        if get(body, "fire_only_once") == "yes" and w.fired[ident]:
            return
        froms, targets = origin or ((), {})
        ctx = Ctx(w, country, froms=froms, targets=dict(targets))
        condition = get(body, "trigger")
        if condition is not None and check(ctx, condition) is False:
            return
        w.fired[ident] += 1
        immediate = get(body, "immediate")
        if immediate:
            run(ctx, immediate)
        options = [v for k, v in items(body, "option") if check(ctx, get(v, "trigger", [])) is True]
        if not options:
            w.log(tag, "event", ident)
            return
        index = self.chooser(tag).choose_option(country, ident, options, ctx) if len(options) > 1 else 0
        option = options[index]
        w.log(tag, "event", ident, get(option, "name", str(index)))
        run(ctx, [x for x in option if x[0] not in ("name", "trigger", "ai_chance", "original_recipient_only")])

    # ---------------------------------------------------------------- decisions and missions
    def decisions_of(self, country):
        found = self._decisions.get(country.tag)
        if found is None:
            w = self.w
            ctx = Ctx(w, country)
            found = []
            for name, (category, body) in w.c.decisions.items():
                if category.startswith("debug"):
                    continue
                head = w.c.categories.get(category, [])
                if any(isinstance(b, list) and check(ctx, b) is False
                       for b in (get(head, "allowed"), get(body, "allowed"))):
                    continue
                will = get(body, "ai_will_do")
                if (country.tag not in self.policies and isinstance(will, list)
                        and not any(k == "modifier" for k, _, _ in will)
                        and get(will, "factor", get(will, "base")) == "0"):
                    continue
                found.append((name, head, body))
            self._decisions[country.tag] = found
        return found

    @staticmethod
    def _dkey(name, target):
        if target is None:
            return name
        tid = getattr(target, "tag", getattr(target, "id", None))
        return (name, tid) if tid is not None else name

    def _targets(self, country, body):
        """Targets of a targeted decision, or [None] for an ordinary one."""
        w = self.w
        listed = get(body, "targets")
        trigger = get(body, "target_trigger")
        array = get(body, "target_array")
        if listed is None and trigger is None and array is None:
            return [None]
        if isinstance(listed, list):
            names = values(listed)
            return [t for x in names
                    for t in (w.countries.get(x) if not x.isdigit() else w.states.get(int(x)),)
                    if t is not None]
        if get(body, "state_target") is not None:
            return [w.states[i] for i in sorted(w.owned[country.tag] | w.controlled[country.tag])]
        return [c for c in w.countries.values() if c is not country and (w.owned[c.tag] or c.capitulated)]

    def takable(self, country, name, head, body, target):
        w = self.w
        cost = get(body, "cost")
        if cost is not None and country.political_power < value(Ctx(w, country), cost, 0):
            return False
        ctx = Ctx(w, country, froms=(target,) if target is not None else ())
        if target is not None:
            for key in ("target_root_trigger",):
                condition = get(body, key)
                if condition and check(Ctx(w, country), condition) is not True:
                    return False
            condition = get(body, "target_trigger")
            if condition and check(ctx, condition) is not True:
                return False
        for block in (get(head, "visible"), get(body, "visible"), get(body, "available")):
            if isinstance(block, list) and check(ctx, block) is not True:
                return False
        if industry.free_civs(w, country) < self._civ_use(ctx, body):
            return False
        custom = get(body, "custom_cost_trigger")
        return custom is None or check(ctx, custom) is True

    def _civ_use(self, ctx, body):
        """Civilian factories a decision holds while it runs."""
        use = get(get(body, "modifier", []), "civilian_factory_use")
        return value(ctx, use, 0) if use is not None else 0

    def _root_conditions_hold(self, country, name, head, body):
        """The conditions of a targeted decision that do not mention the target, checked once for all."""
        part = self._root_part.get(name)
        if part is None:
            part = self._root_part[name] = [
                x for key, source in (("visible", head), ("target_root_trigger", body), ("visible", body),
                                      ("available", body), ("custom_cost_trigger", body))
                for x in get(source, key, []) if x[0] is not None and x[0].lower() not in ("if", "else_if", "else")
                and "FROM" not in repr(x) and "PREV" not in repr(x)]
        return check(Ctx(self.w, country), part) is True

    def _critical_score(self):
        return self.w.c.defines.get("NAI", {}).get("CRITICAL_DECISION_PRIORITY", 200)

    def _may_be_critical(self, name, body, score):
        """Whether the numbers of `ai_will_do` can reach the score at all (read once per decision)."""
        known = self.__dict__.setdefault("_critical_decisions", {})
        if name not in known:
            best, up = 1.0, 1.0
            stack = [get(body, "ai_will_do", [])]
            while stack:
                for k, v in items(stack.pop() or []):
                    if isinstance(v, list):
                        stack.append(v)
                    elif k in ("base", "factor", "add"):
                        try:
                            x = float(v)
                        except (TypeError, ValueError):
                            x = float(score)                  # a variable: to be checked each time
                        best, up = best + max(0.0, x), up * max(1.0, x if k == "factor" else 1.0)
            known[name] = best * up >= score
        return known[name]

    def _candidates(self, country, at_least=None):
        w = self.w
        out = []
        open_heads = {}
        for name, head, body in self.decisions_of(country):
            if get(body, "activation") is not None or get(body, "days_mission_timeout") is not None:
                continue
            if at_least is not None and not self._may_be_critical(name, body, at_least):
                continue
            targets = self._targets(country, body)
            if targets == [None]:
                if name in country.decisions or country.decision_cooldown.get(name, w.date) > w.date:
                    continue
                if get(body, "fire_only_once") == "yes" and w.fired[(country.tag, name)]:
                    continue
            else:
                if not self._root_conditions_hold(country, name, head, body):
                    continue
            key = id(head)
            if key not in open_heads:
                visible = get(head, "visible")
                open_heads[key] = visible is None or check(Ctx(w, country), visible) is not False
            if not open_heads[key]:
                continue
            once = get(body, "fire_only_once") == "yes"
            for target in targets:
                dkey = self._dkey(name, target)
                if target is not None:
                    if dkey in country.decisions or country.decision_cooldown.get(dkey, w.date) > w.date:
                        continue
                    if once and w.fired[(country.tag, dkey)]:
                        continue
                if self.takable(country, name, head, body, target):
                    if at_least is not None and weight(Ctx(w, country, froms=(target,) if target is not None else ()),
                                                       get(body, "ai_will_do", []), 1.0) < at_least:
                        continue
                    out.append((name, body, target))
                    if target is None:
                        break
        return out

    def _needs_conscription_pp(self, country):
        """Reserve 150 PP when men are short (low reserve at war, or an army short of its target) so small spending doesn't starve the laws."""
        if country.political_power >= 150:
            return False
        if not (self.w.enemies(country.tag) and forces.manpower_free(self.w, country) < 350_000) and not self._short_of_men(country):
            return False
        ctx = Ctx(self.w, country)
        current = next((i for i in country.ideas if self.w.c.ideas.get(i, (None,))[0] == "mobilization_laws"), None)
        for name, (_, body) in self._law_list("mobilization_laws"):
            if name == current or (current and self._weaker("mobilization_laws", body, self.w.c.ideas[current][1])):
                continue
            if all(check(ctx, get(body, key, [])) is True for key in ("allowed", "visible", "available")):
                return True
        return False

    def _take_decisions(self, country, urgent=False):
        """`urgent`: between two regular looks, only what reaches NAI.CRITICAL_DECISION_PRIORITY."""
        if self._needs_conscription_pp(country):
            return
        candidates = self._candidates(country, self._critical_score() if urgent else None)
        if candidates:
            for name, body, target in self.chooser(country.tag).choose_decisions(country, candidates):
                self.take_decision(country, name, body, target)

    def take_decision(self, country, name, body, target=None):
        w = self.w
        dkey = self._dkey(name, target)
        ctx = Ctx(w, country, froms=(target,) if target is not None else ())
        cost = value(ctx, get(body, "cost", "0"), 0)
        civs = self._civ_use(ctx, body)
        if country.political_power < cost or industry.free_civs(w, country) < civs:
            return
        country.political_power -= cost
        w.fired[(country.tag, dkey)] += 1
        days = get(body, "days_remove")
        days = value(ctx, days, 0) if days is not None else 0
        w.log(country.tag, "decision", name, getattr(target, "tag", getattr(target, "id", "")))
        if days != 0:                      # a negative duration lasts until cancelled
            ends = w.date + dt.timedelta(days=int(days)) if days > 0 else None
            country.decisions[dkey] = dict(date=w.date, ends=ends, target=target, running=True, civs=int(civs))
        run(ctx, get(body, "complete_effect", []))
        if days == 0:
            self._cooldown(country, dkey, body, ctx)

    def _cooldown(self, country, dkey, body, ctx):
        again = get(body, "days_re_enable")
        wait = value(ctx, again, 0) if again is not None else 0
        country.decision_cooldown[dkey] = self.w.date + dt.timedelta(days=max(7, int(wait)))

    def _running_decisions(self, country):
        w = self.w
        for dkey, state in list(country.decisions.items()):
            name = dkey[0] if isinstance(dkey, tuple) else dkey
            ends = state.get("ends")
            found = w.c.decisions.get(name)
            if found and state.get("running") and (ends is None or ends > w.date):
                ends = self._interrupt(country, dkey, found, state)
            if ends is None or ends > w.date or dkey not in country.decisions:
                continue
            del country.decisions[dkey]
            if not found:
                continue
            body = found[1]
            target = state.get("target")
            ctx = Ctx(w, country, froms=(target,) if target is not None else ())
            if state.get("mission"):
                w.log(country.tag, "mission", "timeout", name)
                run(ctx, get(body, "timeout_effect", []))
            else:
                run(ctx, get(body, "remove_effect", []))
            self._cooldown(country, dkey, body, ctx)

    def _interrupt(self, country, dkey, found, state):
        """cancel_trigger, cancel_if_not_visible and remove_trigger of a running decision."""
        name = dkey[0] if isinstance(dkey, tuple) else dkey
        category, body = found
        target = state.get("target")
        ctx = Ctx(self.w, country, froms=(target,) if target is not None else ())
        cancel = get(body, "cancel_trigger")
        if (cancel and check(ctx, cancel) is True) or self._hidden(ctx, body):
            del country.decisions[dkey]
            self.w.log(country.tag, "decision", "cancelled", name)
            run(ctx, get(body, "cancel_effect", []))
            self._cooldown(country, dkey, body, ctx)
            return state.get("ends")
        remove = get(body, "remove_trigger")
        if remove and check(ctx, remove) is True:
            return self.w.date
        return state.get("ends")

    @staticmethod
    def _hidden(ctx, body):
        """`cancel_if_not_visible`: the decision or the mission goes away with its `visible` conditions."""
        visible = get(body, "visible")
        return get(body, "cancel_if_not_visible") == "yes" and isinstance(visible, list) and check(ctx, visible) is False

    def _missions(self, country):
        w = self.w
        ctx = Ctx(w, country)
        for name, head, body in self.decisions_of(country):
            activation = get(body, "activation")
            if activation is None or name in country.decisions or country.decision_cooldown.get(name, w.date) > w.date:
                continue
            if get(body, "fire_only_once") == "yes" and w.fired[(country.tag, name)]:
                continue
            if check(ctx, activation) is True and not self._hidden(ctx, body):
                country.decisions[name] = dict(date=w.date, target=None, active=True)
        for name, state in list(country.decisions.items()):
            found = w.c.decisions.get(name)
            if not found:
                continue
            body = found[1]
            timeout = get(body, "days_mission_timeout")
            if timeout is None:
                continue
            if not state.get("mission"):
                state["mission"] = True
                state["ends"] = state["date"] + dt.timedelta(days=int(value(ctx, timeout, 0)))
                w.fired[(country.tag, name)] += 1
            cancel = get(body, "cancel_trigger")
            if (cancel and check(ctx, cancel) is True) or self._hidden(ctx, body):
                del country.decisions[name]
                run(ctx, get(body, "cancel_effect", []))
                continue
            condition = get(body, "available")
            if condition and get(body, "selectable_mission") != "yes" and check(ctx, condition) is True:
                del country.decisions[name]
                w.log(country.tag, "mission", "done", name)
                run(ctx, get(body, "complete_effect", []))
                self._cooldown(country, name, body, ctx)

    # ---------------------------------------------------------------- on_actions
    def _announce(self):
        """Runs the on_actions reported since yesterday, then those of the states that changed hands."""
        w = self.w
        for _ in range(200):                  # a script may report another change
            if not w.notices:
                break
            name, root, origin, state = w.notices.pop(0)
            if root in w.countries:
                self._on_action(name, w.countries[root], w.countries.get(origin), w.states.get(state))
        rev = getattr(w, "ctrl_rev", 0)
        if rev == getattr(self, "_ctrl_rev", None):
            return
        now = {i: s.controller for i, s in w.states.items()}
        seen = getattr(self, "_ctrl_seen", now)
        self._ctrl_rev, self._ctrl_seen = rev, now
        for i, tag in now.items():
            old = seen.get(i)
            if tag != old and tag and old:
                self._on_action("on_state_control_changed", w.countries[tag], w.countries[old], w.states[i])

    def _on_action(self, name, root, origin=None, state=None):
        w = self.w
        froms = tuple(x for x in (origin, state) if x is not None)
        for block in w.c.on_actions.get(name, []):
            ctx = Ctx(w, root, froms=froms)
            for _, effects in items(block, "effect"):
                run(ctx, effects)
            for _, draws in items(block, "random_events"):
                entries = [(float(k), v) for k, v in items(draws) if k.replace(".", "").isdigit() and self._may_fire(ctx, v)]
                picked = draw(w.rng, [v for _, v in entries], [x for x, _ in entries])
                if picked and picked != "0":
                    w.schedule(ctx.root.tag, picked, 0, ((), {}))

    def _may_fire(self, ctx, ident):
        """An event of a draw counts only if its own conditions hold ("0" stands for no event)."""
        found = self.w.c.events.get(ident)
        if found is None:
            return True
        if get(found[1], "fire_only_once") == "yes" and self.w.fired[ident]:
            return False
        condition = get(found[1], "trigger")
        return condition is None or check(ctx, condition) is not False

    def _notify(self):
        """on_actions of what changed today."""
        w = self.w
        was_at_war = {t for pair in self._wars_seen for t in pair}
        for pair in w.wars - self._wars_seen:
            a, b = sorted(pair)
            attacker, target = (a, b) if a in w.aggressors else (b, a)
            self._on_action("on_war_relation_added", w.countries[attacker], w.countries[target])
            self._on_action("on_declare_war", w.countries[attacker], w.countries[target])
            for tag in (attacker, target):
                if tag not in was_at_war:
                    self._on_action("on_war", w.countries[tag])
                    was_at_war.add(tag)
        now_at_war = {t for pair in w.wars for t in pair}
        for tag in sorted(was_at_war - now_at_war):
            if tag in w.countries:
                self._on_action("on_peace", w.countries[tag])
        for tag, country in list(w.countries.items()):
            if country.government != self._government_seen.get(tag):
                self._on_action("on_government_change", country)
                self._on_action("on_ruling_party_change", country)
            faction = self._factions_seen.get(tag)
            if country.faction != faction:
                if country.faction:
                    leader = w.countries[w.factions[country.faction].leader]
                    self._on_action("on_join_faction", country, leader)
                else:
                    self._on_action("on_leave_faction", country)
            if self._owner_seen.get(tag) and not w.owned[tag]:
                country.divisions, country.training, country.lines = [], [], []
                taker = next((r[1] for r in reversed(w.journal.rows) if r[3] == "annex" and r[4] == tag), None)
                if taker:
                    self._on_action("on_annex", w.countries[taker], country)
        self._remember()

    # ---------------------------------------------------------------- war
    def _declare_wars(self, country):
        w = self.w
        policy = self.policies.get(country.tag)
        if country.capitulated or (policy and not getattr(policy, "ai_wars", False)):
            return
        for target in (policy.scheduled_justifications(w, country.tag) if hasattr(policy, "scheduled_justifications") else ()):
            justify.start(w, country.tag, target)
        for target in (policy.scheduled_wars(w) if hasattr(policy, "scheduled_wars") else ()):
            if w.exists(target) and not w.at_war(country.tag, target) and target not in w.allies(country.tag):
                w.declare_war(country.tag, target, "declared by the player's strategy")
        if not country.wargoals:
            return
        from . import specials
        if specials.tension_gate(w, country.tag, "declare_war"):      # the government waits for more world tension
            return
        stance = self.ai.strategy_values(country, "declare_war")
        conquer = self.ai.strategy_values(country, "conquer")
        avoid = sum(self.ai.strategy_values(country, "avoid_starting_wars").values())       # no target: for all
        wish = {target: conquer.get(target, 0) + avoid for target in country.wargoals}
        for target, goal in sorted(country.wargoals.items(), key=lambda x: -wish[x[0]]):
            if (not w.exists(target) or w.at_war(country.tag, target) or w.truce(country.tag, target) or stance.get(target, 0) < 0
                    or (wish[target] < 0 and stance.get(target, 0) < 500)):
                continue
            since = goal.setdefault("since", w.date)
            # ASSUMED: a goal given by a focus or an event is used at once (recorded games: Danzig done on 30 August 1939, war on 1 September)
            wait = 30 if goal.get("justified") else 1
            if (w.date - since).days < wait or target in w.allies(country.tag) or w.countries[target].overlord == country.tag or country.overlord:
                continue
            if target in country.pacts:
                if w.date.year >= 1941 and (stance.get(target, 0) >= 200 or goal.get("type") in ("annex_everything", "take_state_focus")):
                    country.pacts.discard(target)
                    w.countries[target].pacts.discard(country.tag)
                    w.log(country.tag, "diplomacy", "break_pact", target)
                else:
                    continue
            if not factions.may_declare(w, country.tag, target):
                continue
            if stance.get(target, 0) >= 500 or w.factories(country.tag) > w.factories(target):
                w.declare_war(country.tag, target, f"war goal {goal.get('type')}, declare_war {stance.get(target, 0):g}, "
                                                   f"conquer {wish[target]:g}")
                return

    def _air_strikes(self):
        """Torpedo bombers sink hulls and convoys of the countries their owner fights (air.naval_strikes)."""
        from .air import naval_strikes as air_strikes
        w = self.w
        for tag in sorted(w.countries):
            if w.countries[tag].capitulated or not w.enemies(tag):
                continue
            r = air_strikes(w, tag, self.theatre.air, apply=True)
            for victim, v in r["victims"].items():
                c = w.countries[victim]
                for hull, n in v["hulls"].items():
                    c.fleet[hull] = max(0.0, c.fleet[hull] - n)
                c.equipment["convoy"] = max(0.0, c.equipment["convoy"] - v["convoys"])

    def _capitulated(self, loser, victor):
        w = self.w
        self.capitulations.append((w.date, loser, victor))
        self._on_action("on_capitulation_immediate", w.countries[loser], w.countries[victor])
        self._on_action("on_capitulation", w.countries[loser], w.countries[victor])


def simulate(settings, end=dt.date(1939, 9, 1), journal=True):
    """A world from 1936 to `end`."""
    w = new_world(settings, journal=journal)
    engine = Engine(w)
    engine.start()
    engine.run_until(end)
    return engine
