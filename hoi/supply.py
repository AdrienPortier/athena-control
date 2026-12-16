"""Supply of one coalition: capital -> railways and ports -> hubs -> provinces -> divisions.

Read from the files: hub and rail positions, rail levels, infrastructure, terrain penalties and
every constant of NSupply. How the engine combines them is not written: see ASSUMPTIONS.
"""
import heapq
import math

ASSUMPTIONS = [
    "un dépôt reçoit au plus RAILWAY_BASE_FLOW + RAILWAY_FLOW_PER_LEVEL x le plus faible niveau de rail "
    "qui le relie à une capitale de la coalition ; un port : NAVAL_BASE_FLOW + NAVAL_FLOW_PER_LEVEL x niveau",
    "à partir d'un dépôt le flux perd, à la k-ième province, (pénalité de départ + pénalité ajoutée x (k-1)) "
    "x l'atténuation logistique de la distance x (1 + terrain + rivière) x (1 - 0,3 x infrastructure / 5)",
    "une province dont la portée (meilleur flux d'un seul dépôt) vaut au moins 1 est entièrement "
    "ravitaillée (commentaire des fichiers), tant que la demande de toutes les provinces du dépôt ne "
    "dépasse pas sa capacité ; sinon au prorata. Apport local en plus : SUPPLY_BASE_MULT x "
    "(INFRA_TO_SUPPLY x infrastructure) et les points de victoire, et la population : AVAILABLE_MANPOWER_STATE_SUPPLY "
    "(NON_CORE_MANPOWER_STATE_SUPPLY de ce chiffre en territoire occupé) par million d'habitants (unité ASSUMED, paramètre supply.population)",
    "portée d'un dépôt : NODE_INITIAL_SUPPLY_FLOW + NODE_FLOW_BONUS_PER_RAIL_LEVEL x niveau du rail, fois (1 + supply_node_range)",
    "tous les dépôts utiles sont motorisés tant qu'il reste des camions (60 par dépôt) ; les trains ne "
    "manquent pas ; les camions ne s'usent pas",
    "les ports alliés sont reliés par mer (convois : voir la section mer) ; pas de blocus ni de ravitaillement aérien",
]


def constants(c):
    return c.defines["NSupply"]


def logistic_scale(d, k):
    fall = 1 / (1 + math.exp(-d["SUPPLY_FLOW_DIST_LOGISTICS_FALLOFF_K"]
                             * (k - d["SUPPLY_FLOW_DIST_LOGISTICS_FALLOFF_MIDPOINT"])))
    return max(d["SUPPLY_FLOW_DIST_LOGISTICS_FALLOFF_MIN_PENALTY_SCALE"],
               1 - d["SUPPLY_FLOW_DIST_LOGISTICS_FALLOFF_SCALAR"] * fall)


def truck_attrition(used_trucks, days=1, rate=0.002):
    """Return number of trucks lost to supply-line attrition over `days`."""
    return max(0.0, float(used_trucks) * float(rate) * float(days))


class Network:
    """Which hubs and ports of a coalition are connected, and with what capacity."""

    def __init__(self, geo, d, friendly, capitals, ports, range_factor=1.0):
        """friendly: set of provinces; capitals: {province: supply}; ports: {province: level}."""
        self.geo, self.d, self.friendly = geo, d, friendly
        self.truck_wish = 0.0                # lorries all the hubs near the front would use
        # widest path along controlled railways from the capitals
        width = {p: 99 for p in capitals if p in friendly}
        queue = [(-99, p) for p in width]
        heapq.heapify(queue)
        rails = geo.rails
        while queue:
            w, p = heapq.heappop(queue)
            if -w < width[p]:
                continue
            for q, level in rails.get(p, {}).items():
                if q not in friendly:
                    continue
                bottleneck = min(-w, level)
                if bottleneck > width.get(q, 0):
                    width[q] = bottleneck
                    heapq.heappush(queue, (-bottleneck, q))
        # a connected port opens every other port of the coalition (sea link)
        if any(p in width for p in ports):
            for p, level in ports.items():
                if p in friendly and p not in width:
                    self._extend(width, p, min(5, level))
        self.sources = {}                    # province -> (kind, initial flow, capacity)
        for p, supply in capitals.items():
            if p in friendly:
                self.sources[p] = ("CAPITAL", d["CAPITAL_INITIAL_SUPPLY_FLOW"], supply)
        for p in geo.hubs:
            if p in width and p in friendly and p not in self.sources:
                capacity = d["RAILWAY_BASE_FLOW"] + d["RAILWAY_FLOW_PER_LEVEL"] * min(width[p], 5)
                flow = d["NODE_INITIAL_SUPPLY_FLOW"] + d.get("NODE_FLOW_BONUS_PER_RAIL_LEVEL", 0.34) * min(width[p], 5)
                self.sources[p] = ("NODE", flow * range_factor, capacity)
        for p, level in ports.items():
            if p in width and p in friendly and p not in self.sources:
                self.sources[p] = ("NAVAL_BASE", d["NAVAL_BASE_INITIAL_SUPPLY_FLOW"],
                                   d["NAVAL_BASE_FLOW"] + d["NAVAL_FLOW_PER_LEVEL"] * level)
        # Precompute logistic decay table and per-province terrain supply penalties for inner loops
        self._logistic_table = tuple(logistic_scale(d, k) for k in range(65))
        cats_supply = {name: cat.get("supply", 0.0) for name, cat in geo.categories.items()}
        self._min_terrain = min(0.0, min(cats_supply.values(), default=0.0))
        terrain_get = geo.terrain.get
        self._terrain_pen = {p: cats_supply.get(terrain_get(p), 0.0) for p in friendly}

    def _extend(self, width, start, level):
        queue = [start]
        width[start] = level
        while queue:
            p = queue.pop()
            for q, rail in self.geo.rails.get(p, {}).items():
                if q in self.friendly and q not in width:
                    width[q] = min(width[p], rail)
                    queue.append(q)

    # ------------------------------------------------------------------
    def reach(self, source, infra, bonus=0.0, _infra_factors=None, _min_infra=None):
        """province -> flow delivered by one hub (positive values only)."""
        kind, flow, _ = self.sources[source]
        d, geo = self.d, self.geo
        start = d[f"{kind}_STARTING_PENALTY_PER_PROVINCE"]
        added = d[f"{kind}_ADDED_PENALTY_PER_PROVINCE"]
        infra_cut = d["SUPPLY_FLOW_DROP_REDUCTION_AT_MAX_INFRA"]
        river = d["SUPPLY_FLOW_PENALTY_CROSSING_RIVERS"]
        init_flow = flow + bonus
        out = {source: init_flow}
        steps = {source: 0}
        queue = [(-init_flow, source)]
        heappop = heapq.heappop
        heappush = heapq.heappush
        log_table = self._logistic_table
        log_len = len(log_table)
        friendly = self.friendly
        near_get = geo.near.get
        rivers = geo.rivers
        terrain_pen = self._terrain_pen
        if _infra_factors is None:
            _infra_factors = {p: 1.0 - infra_cut * v / 5.0 for p, v in infra.items()} if infra else {}
        if _min_infra is None:
            _min_infra = min(_infra_factors.values(), default=1.0) if _infra_factors else 1.0
        min_edge_mult = (1.0 + self._min_terrain) * min(1.0, _min_infra)
        infra_get = _infra_factors.get
        out_get = out.get
        while queue:
            value, p = heappop(queue)
            value = -value
            if value < out[p]:
                continue
            k = steps[p] + 1
            scale = log_table[k] if k < log_len else logistic_scale(d, k)
            base = (start + added * (k - 1)) * scale
            if min_edge_mult > 0.0 and base > 0.0 and value <= base * min_edge_mult:
                continue
            for q in near_get(p, ()):
                if q not in friendly:
                    continue
                terrain = terrain_pen.get(q, 0.0)
                crossing = river if (p, q) in rivers else 0.0
                loss = base * (1.0 + terrain + crossing) * infra_get(q, 1.0)
                left = value - loss
                if left > out_get(q, 0.0):
                    out[q] = left
                    steps[q] = k
                    heappush(queue, (-left, q))
        return out


def _max_reach_hops(network, d, min_edge_mult, bonus):
    """Exact upper bound on graph hops any hub can propagate positive flow."""
    if min_edge_mult <= 0.0 or not network.sources:
        return None
    log_table = network._logistic_table
    log_len = len(log_table)
    max_hops = 0
    best_by_kind = {}
    for _, (kind, flow, _) in network.sources.items():
        if flow > best_by_kind.get(kind, float("-inf")):
            best_by_kind[kind] = flow
    for kind, flow in best_by_kind.items():
        start = d[f"{kind}_STARTING_PENALTY_PER_PROVINCE"]
        added = d[f"{kind}_ADDED_PENALTY_PER_PROVINCE"]
        if start <= 0.0 and added <= 0.0:
            return None
        rem = flow + bonus
        k = 1
        while rem > 0.0:
            scale = log_table[k] if k < log_len else logistic_scale(d, k)
            step_min = (start + added * (k - 1)) * scale * min_edge_mult
            if step_min <= 0.0:
                return None
            rem -= step_min
            if rem > 0.0:
                k += 1
                if k > 64:
                    return None
        if k > max_hops:
            max_hops = k
    return max_hops


def _provinces_within_hops(geo, friendly, targets, max_hops):
    """Return set of provinces within `max_hops` of `targets` along `geo.near`."""
    seen = set(targets)
    frontier = list(targets)
    near_get = geo.near.get
    for _ in range(max_hops):
        if not frontier:
            break
        next_frontier = []
        for p in frontier:
            for q in near_get(p, ()):
                if q in friendly and q not in seen:
                    seen.add(q)
                    next_frontier.append(q)
        frontier = next_frontier
    return seen


def distribute(geo, d, network, demand, infra, victory_points, trucks, trains=None, people=None):
    """Share the hubs between the provinces that hold divisions.

    demand: {province: supply wanted}. Returns ({province: ratio served 0..1}, trucks used).
    When `trains` is given, non-capital railway hubs ("NODE") are scaled down if trains are short.
    """
    if not demand:
        return {}, 0.0
    best = {}                                   # province -> (flow, hub)
    used = 0.0
    cost = d["SUPPLY_HUB_FULL_MOTORIZATION_TRUCK_COST"]
    bonus = d["SUPPLY_HUB_FULL_MOTORIZATION_BONUS"]
    infra_cut = d["SUPPLY_FLOW_DROP_REDUCTION_AT_MAX_INFRA"]
    infra_factors = {p: 1.0 - infra_cut * v / 5.0 for p, v in infra.items()} if infra else {}
    min_infra = min(infra_factors.values(), default=1.0) if infra_factors else 1.0
    min_edge_mult = (1.0 + network._min_terrain) * min(1.0, min_infra)

    max_hops_motor = _max_reach_hops(network, d, min_edge_mult, bonus if trucks >= cost else 0.0)
    candidate_hubs = sorted(network.sources)
    if max_hops_motor is not None and len(candidate_hubs) > 1:
        near_demand = _provinces_within_hops(geo, network.friendly, demand, max_hops_motor)
        candidate_hubs = [h for h in candidate_hubs if h in near_demand]

    n_demand = len(demand)
    for hub in candidate_hubs:
        reach = network.reach(hub, infra, 0.0, infra_factors, min_infra)
        extended = None
        # motorize a hub when some demand sits at the edge of its reach and trucks remain
        if any(0 < reach.get(p, 0.0) < 1.0 for p in demand):
            network.truck_wish += cost
        if trucks - used >= cost:
            motorised = network.reach(hub, infra, bonus, infra_factors, min_infra)
            if any(p in motorised and reach.get(p, 0.0) < demand[p] for p in demand):
                extended = motorised
        if extended is not None:
            used += cost
            reach = extended
        if len(reach) <= n_demand:
            for p, flow in reach.items():
                if p in demand and flow > best.get(p, (0.0, None))[0]:
                    best[p] = (flow, hub)
        else:
            for p in demand:
                flow = reach.get(p, 0.0)
                if flow > best.get(p, (0.0, None))[0]:
                    best[p] = (flow, hub)
    load = {}
    for p, (_, hub) in best.items():
        load[hub] = load.get(hub, 0.0) + demand[p]

    train_scale = 1.0
    if trains is not None:
        train_cost = d.get("SUPPLY_HUB_TRAIN_COST")
        denom = float(train_cost) if train_cost is not None and float(train_cost) > 0.0 else 5.0
        needed_trains = sum(
            max(1.0, cap / denom)
            for _, (kind, _, cap) in network.sources.items()
            if kind == "NODE"
        )
        if needed_trains > 0.0 and trains < needed_trains:
            train_scale = max(0.0, float(trains) / needed_trains)

    out = {}
    base_local = d["SUPPLY_BASE_MULT"] * d["INFRA_TO_SUPPLY"]
    vp_bonus = d["VP_TO_SUPPLY_BASE"]
    for p, wanted in demand.items():
        local = base_local * infra.get(p, 0)
        if p in victory_points:
            local += vp_bonus
        if people:
            local += people.get(p, 0.0)
        flow, hub = best.get(p, (0.0, None))
        delivered = wanted * min(1.0, flow)          # reach >= 1: "perfect" (NSupply comment)
        if hub is not None:
            kind, _, capacity = network.sources[hub]
            if load[hub] > capacity:
                delivered *= capacity / load[hub]
            if train_scale < 1.0 and kind == "NODE":
                delivered *= train_scale
        out[p] = min(1.0, (delivered + local) / wanted) if wanted > 0 else 1.0
    return out, used
