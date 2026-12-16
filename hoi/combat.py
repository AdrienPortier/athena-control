"""One battle for one day, hour by hour (compiled with numba).

Read from the files: hit-avoidance chances, damage dice and modifiers, width and over-width
rules, stacking, night penalty, reinforce chance. The piercing and armour effects follow the
published table (ASSUMED: the engine's exact rule is not in the files).
"""
import numpy as np
from numba import njit

# columns of a side's array
ORG, ORG_MAX, STR, SOFT, HARD, DEFENSE, BREAK, ARMOR, PIERCE, HARDNESS, HP, WIDTH, ATK_F, DEF_F = range(14)
COLUMNS = 14

ASSUMPTIONS = [
    "combat : une division touche d'abord la défense (attaquant visé : percée) de la cible ; "
    "DAMAGE_SPLIT_ON_FIRST_TARGET (35 %, plus la coordination) des attaques d'un camp vont à la première division ennemie engagée, "
    "le reste se répartit également entre les autres",
    "blindage non percé : dégâts reçus x 0,5 à 0,8 selon perçage / blindage ; blindage supérieur au "
    "perçage ennemi : dés d'organisation plus gros (6 faces)",
    "une division quitte le combat sous 5 % d'organisation ; les réserves entrent avec REINFORCE_CHANCE par heure",
    "nuit : 10 heures sur 24",
    "météo, généraux, tactiques, doctrines et aviation sont appliqués par la guerre terrestre aux tableaux "
    "de combat ; ce cœur horaire ne gère pas lui-même ces systèmes",
]
RETREAT_ORG = 0.05
NIGHT_HOURS = 10


@njit(cache=True)
def seed(value):
    np.random.seed(value)


@njit(cache=True)
def _fill(side, engaged, width, over_max, reinforce, start, retreat):
    """Put divisions in the line while their width fits; later arrivals need the reinforce roll."""
    used = 0.0
    for i in range(side.shape[0]):
        if engaged[i]:
            if side[i, ORG] <= retreat * side[i, ORG_MAX] or side[i, STR] <= 0.05:
                engaged[i] = False
            else:
                used += side[i, WIDTH]
    for i in range(side.shape[0]):
        if engaged[i] or side[i, ORG] <= retreat * side[i, ORG_MAX] or side[i, STR] <= 0.05:
            continue
        if used >= width or used + side[i, WIDTH] > width * (1 + over_max):
            continue
        if start or np.random.random() < reinforce:
            engaged[i] = True
            used += side[i, WIDTH]
    return used


@njit(cache=True)
def _fire(shooters, firing, targets, hit, factor, cover_column, c, focus):
    """One hour of fire. c: see Constants below."""
    soft = 0.0
    hard = 0.0
    pierce = 0.0
    armor = 0.0
    for i in range(shooters.shape[0]):
        if firing[i]:
            power = shooters[i, STR] * factor * shooters[i, ATK_F if cover_column == DEFENSE else DEF_F]
            soft += shooters[i, SOFT] * power
            hard += shooters[i, HARD] * power
            pierce = max(pierce, shooters[i, PIERCE])
            armor = max(armor, shooters[i, ARMOR])
    n = 0
    first = -1
    for i in range(targets.shape[0]):
        if hit[i]:
            n += 1
            if first < 0:
                first = i
    if n == 0:
        return
    # DAMAGE_SPLIT_ON_FIRST_TARGET of the damage goes to the first target, the rest is split among the others
    on_first = 1.0 if n == 1 else max(1.0 / n, focus)
    for i in range(targets.shape[0]):
        if not hit[i]:
            continue
        h = targets[i, HARDNESS]
        share = on_first if i == first else (1.0 - on_first) / (n - 1)
        attacks = (soft * (1 - h) + hard * h) / 10.0 * share
        own = DEF_F if cover_column == DEFENSE else ATK_F
        cover = targets[i, cover_column] * targets[i, STR] * targets[i, own] / 10.0
        expected = min(attacks, cover) * c[0] + max(0.0, attacks - cover) * c[1]
        hits = np.random.poisson(expected)
        if hits == 0:
            continue
        scale = 1.0
        if targets[i, ARMOR] > pierce:
            ratio = pierce / targets[i, ARMOR]
            scale = 0.8 if ratio >= 0.75 else (0.65 if ratio >= 0.5 else 0.5)
        dice = c[2]
        if armor > targets[i, PIERCE]:
            dice = c[6]
        targets[i, ORG] -= hits * dice * c[3] * scale
        targets[i, STR] -= min(targets[i, STR], hits * c[4] * c[5] * scale / targets[i, HP])


@njit(cache=True)
def day(attackers, defenders, width, c):
    """24 hours. Returns (hours fought, True if the defender has nobody left in the fight).

    c = [hit chance defended, undefended, org dice mean, org damage, str dice mean, str damage,
         armoured org dice mean, night penalty, over width penalty max, stacking start,
         stacking penalty, reinforce chance, retreat org threshold,
         reinforce chance added to the attacker, to the defender, share of the damage on the first target (attacker, defender)]
    """
    a_in = np.zeros(attackers.shape[0], dtype=np.bool_)
    b_in = np.zeros(defenders.shape[0], dtype=np.bool_)
    over_max = c[8]
    hours = 0
    for hour in range(24):
        used_a = _fill(attackers, a_in, width, over_max, c[11] + c[13], hour == 0, c[12])
        used_b = _fill(defenders, b_in, width, over_max, c[11] + c[14], hour == 0, c[12])
        if not b_in.any():
            broken = True
            for i in range(defenders.shape[0]):
                if defenders[i, ORG] > c[12] * defenders[i, ORG_MAX] and defenders[i, STR] > 0.05:
                    broken = False
            if broken:
                return hours, True
        if not a_in.any():
            return hours, False
        factor_a = 1.0 - min(over_max, max(0.0, used_a / width - 1.0))
        factor_b = 1.0 - min(over_max, max(0.0, used_b / width - 1.0))
        factor_a *= max(0.2, 1.0 + c[10] * max(0, int(a_in.sum()) - int(c[9])))
        factor_b *= max(0.2, 1.0 + c[10] * max(0, int(b_in.sum()) - int(c[9])))
        if hour < NIGHT_HOURS:
            factor_a *= 1.0 + c[7]
        if b_in.any():
            _fire(attackers, a_in, defenders, b_in, factor_a, DEFENSE, c, c[15])
            _fire(defenders, b_in, attackers, a_in, factor_b, BREAK, c, c[16])
        hours += 1
    broken = True
    for i in range(defenders.shape[0]):
        if defenders[i, ORG] > c[12] * defenders[i, ORG_MAX] and defenders[i, STR] > 0.05:
            broken = False
    return hours, broken


def constants(w):
    from . import psi
    d = psi.defines(w, "NMilitary")
    return np.array([1 - d.get("BASE_CHANCE_TO_AVOID_HIT", 90) / 100,
                     1 - d.get("CHANCE_TO_AVOID_HIT_AT_NO_DEF", 60) / 100,
                     (1 + d.get("LAND_COMBAT_ORG_DICE_SIZE", 4)) / 2,
                     d.get("LAND_COMBAT_ORG_DAMAGE_MODIFIER", 0.053),
                     (1 + d.get("LAND_COMBAT_STR_DICE_SIZE", 2)) / 2,
                     d.get("LAND_COMBAT_STR_DAMAGE_MODIFIER", 0.060),
                     3.5,
                     d.get("BASE_NIGHT_ATTACK_PENALTY", -0.5),
                     -d.get("COMBAT_OVER_WIDTH_PENALTY_MAX", -0.33),
                     d.get("COMBAT_STACKING_START", 5),
                     d.get("COMBAT_STACKING_PENALTY", -0.02),
                     d.get("REINFORCE_CHANCE", 0.02),
                     RETREAT_ORG * psi.factor(w, "combat.retreat_org"), 0.0, 0.0,
                     d.get("DAMAGE_SPLIT_ON_FIRST_TARGET", 0.35), d.get("DAMAGE_SPLIT_ON_FIRST_TARGET", 0.35)], dtype=np.float64)
