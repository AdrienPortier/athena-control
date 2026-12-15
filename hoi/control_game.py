"""Banc complet (lot J) : un jeu de contrôle non trivial, rapide, que le simulateur ne contient pas.

Aucune notion propre à un jeu existant : des ressources, deux usages productifs A et B, un adversaire.

Politique θ = (u, c) :
  u ∈ [0,1]^19, coordonnées continues
    u[2t], u[2t+1], t = 0..7 : répartition de la période t entre investir, produire A et produire B, sur le simplexe
                               par découpage du bâton : i = u0, a = (1-u0) u1, b = (1-u0)(1-u1)
    u[16]                    : seuil τ de la règle de réaction, τ' = -4 + 6 u[16] (écart en log)
    u[17], u[18]             : répartition de repli e, appliquée à partir de la période 4 avec le poids
                               w = σ((τ' - g)/0.15), g étant l'écart observé avec l'adversaire à la fin de la période 3
  c = (c1, c2, c3) ∈ {0..3}^3, trois choix discrets aux périodes 0, 2 et 5, avec prérequis (VALID : 23 combinaisons).

Jeu (f_H) : capital à saturation ; production à rendement décroissant ; A et B arrivent avec un délai de 2 périodes
(1 avec l'option c2 = 3) et se déprécient ; efficacité croisée contre le mélange de l'adversaire et bonus de mélange A–B ;
un choc de productivité partagé par toutes les périodes ; trois types d'adversaire, dont un qui adapte son mélange au nôtre ;
score d'une partie σ(κ m + s(θ) ε), ε de Student à 3 degrés (queues épaisses), s(θ) dépend du mélange joué.
J_H est calculé par quadrature (types × Gauss–Hermite × quantiles de ε), sans tirage.

Athena (f_A(·;ψ)) : même structure, sans délai, sans bonus de mélange, sans adaptation, sans bruit, sans raids.
Six paramètres actifs ψ1..ψ6 (1 = valeur neutre) et deux candidats gelés pour l'étape 4 :
ψ7 (bonus de mélange, gelé à 0 ; la valeur du jeu correspond à ψ7 = 1 : répare une partie de l'écart) et
ψ8 (leurre : surcoût des options, gelé à 0 ; le jeu n'en a pas). Le délai, l'adaptation, les raids et le bruit ne sont
réparables par aucun paramètre.
"""
from __future__ import annotations

import itertools

import numpy as np
from scipy.optimize import minimize
from scipy.stats import t as student_t

T = 8
D = 19
NPSI = 8
PSI0 = np.array([1, 1, 1, 1, 1, 1, 0, 0], float)
ACTIVE = list(range(6))

# --- adversaires ------------------------------------------------------------------------------------------------------
P_TYPE = np.array([0.35, 0.35, 0.30])
O0 = np.array([3.0, 0.5, 1.2])
R_O = np.array([0.0, 0.24, 0.12])
QX = np.array([0.8, 0.25, 0.5])
ADAPT = np.array([0.0, 0.0, 1.0])

# --- constantes du jeu --------------------------------------------------------------------------------------------------
ALPHA, GROW, KMAX, RHO, DEP, SYN, CROSS, KAPPA, SD_ETA, SD_EPS, COST = 0.7, 0.9, 12.0, 0.8, 0.12, 0.3, 0.6, 7.0, 0.15, 0.4, 0.15
IEXP = 0.6       # rendement de l'investissement
RAID = 0.15      # érosion du capital par l'adversaire, par période
OSC, LAM, PEND = 4.0, 1.0, 0.5     # échelle de l'adversaire, poids du capital final, poids des unités en route

_gh_x, _gh_w = np.polynomial.hermite_e.hermegauss(9)
ETA_Q = SD_ETA * _gh_x
W_ETA = _gh_w / _gh_w.sum()
EPS_Q = student_t.ppf((np.arange(32) + 0.5) / 32, 3) / np.sqrt(3.0)


def _valid(c1, c2, c3):
    if c2 == 2 and c1 not in (2, 3):
        return False
    if c2 == 3 and c1 != 1:
        return False
    if c3 == 1 and c2 == 0:
        return False
    if c3 == 2 and c2 != 2:
        return False
    if c3 == 3 and c1 != 1:
        return False
    return True


VALID = np.array([c for c in itertools.product(range(4), repeat=3) if _valid(*c)], int)


_DBG = {}

# --- exploit planté (expérience « exploit », tools/control_exploit.py) -------------------------------------------------------
# Une région étroite E de l'espace des stratégies où le jeu paie bien plus que ses règles ne le laissent attendre : la combinaison
# discrète `c` jouée avec une règle de réaction poussée à l'extrême (u[16] >= u16). Le score moyen d'une partie y gagne `delta`
# (en logit), avec une rampe de largeur `width` sur u[16]. Avec athena=True, Athena a le mécanisme (même bonus) ; sinon il lui manque.
# None : aucun exploit (le jeu de référence du papier).
EXPLOIT = None


def in_exploit(U, C):
    """Appartenance à E (seuil franc) : (P,) booléens ; tout faux sans exploit.

    Supporte deux géométries :
      - `kind='discrete_rare'` (défaut) : combinaison discrète `c` et `u[16] >= u16` ;
      - `kind='multiphase'` : sacrifice précoce (`u[0] >= early_i` et `u[2] >= early_i`) couplé à
        une bascule tardive (`u[16] >= u16` et `u[17] <= late_i_max`) avec `c[:, 0] == c1`.
    """
    U = np.atleast_2d(U); C = np.atleast_2d(C)
    if not EXPLOIT:
        return np.zeros(len(U), bool)
    kind = EXPLOIT.get('kind', 'discrete_rare')
    if kind == 'multiphase':
        early_i = EXPLOIT.get('early_i', 0.78)
        late_i_max = EXPLOIT.get('late_i_max', 0.25)
        c1_req = EXPLOIT.get('c1', 1)
        return (
            (C[:, 0] == c1_req)
            & (U[:, 0] >= early_i)
            & (U[:, 2] >= early_i)
            & (U[:, 16] >= EXPLOIT['u16'])
            & (U[:, 17] <= late_i_max)
        )
    return (C == np.asarray(EXPLOIT['c'])).all(1) & (U[:, 16] >= EXPLOIT['u16'])


def _exploit_bonus(U, C):
    e = EXPLOIT
    w = e.get('width', 0.03)
    kind = e.get('kind', 'discrete_rare')
    if kind == 'multiphase':
        early_i = e.get('early_i', 0.78)
        late_i_max = e.get('late_i_max', 0.25)
        c1_req = e.get('c1', 1)
        r0 = 1.0 / (1.0 + np.exp(-(U[:, 0] - early_i) / w))
        r2 = 1.0 / (1.0 + np.exp(-(U[:, 2] - early_i) / w))
        r16 = 1.0 / (1.0 + np.exp(-(U[:, 16] - e['u16']) / w))
        r17 = 1.0 / (1.0 + np.exp(-(late_i_max - U[:, 17]) / w))
        return (e['delta'] * (C[:, 0] == c1_req) * r0 * r2 * r16 * r17)[:, None]
    ramp = 1.0 / (1.0 + np.exp(-(U[:, 16] - e['u16']) / w))
    return (e['delta'] * (C == np.asarray(e['c'])).all(1) * ramp)[:, None]


def _stick(u0, u1):
    return u0, (1 - u0) * u1, (1 - u0) * (1 - u1)


def _sim(U, C, typ, eta, game=True, psi=PSI0, ext=None, horizon=T):
    """U (P,19), C (P,3), typ et eta de forme diffusable vers (P,S). Renvoie (m, s) de forme (P,S).
    ext (Athena seulement) : extensions de la grammaire, {nom: valeur}, chacune neutre à 0 (voir GRAMMAR).
    horizon < T : partie arrêtée après `horizon` périodes et notée à cette date (passes courtes de l'entonnoir) ; les règles de fin
    (unités en route, sursaut final) ne s'appliquent qu'à T."""
    ext = {} if (game or not ext) else ext
    U = np.atleast_2d(np.asarray(U, float)); C = np.atleast_2d(np.asarray(C, int))
    P = U.shape[0]
    typ = np.broadcast_to(np.asarray(typ), np.broadcast_shapes(np.shape(typ), np.shape(eta), (P, 1)))
    eta = np.broadcast_to(np.asarray(eta, float), typ.shape)
    shp = typ.shape
    c1, c2, c3 = (C[:, k:k + 1] for k in range(3))
    i_pl, a_pl, b_pl = _stick(U[:, 0:16:2], U[:, 1:16:2])            # (P,8)
    tau = -4.0 + 6.0 * U[:, 16:17]
    ie, ae, be = _stick(U[:, 17:18], U[:, 18:19])
    effA = 1 + 0.25 * (c1 == 2); effB = 1 + 0.25 * (c1 == 3)
    if game:
        alpha, grow, dep, cross, kappa = ALPHA, GROW * (1 + 0.3 * (c1 == 1)), DEP * (1 - 0.5 * (c2 == 1)), CROSS, KAPPA
        syn = SYN * (1 + (c2 == 2)); lag = 2 - (c2 == 3); oscale = 1.0; cost = COST; delayed = 1.0
    else:
        alpha, grow = 0.6 * psi[0], 0.8 * psi[1] * (1 + 0.3 * (c1 == 1))
        dep, cross, oscale, kappa = 0.1 * psi[2] * (1 - 0.5 * (c2 == 1)), min(0.4 * psi[3], 0.95), psi[4], 5.0 * psi[5]
        syn = 0.3 * psi[6] * (1 + (c2 == 2)); lag = np.full_like(c1, 2); cost = COST * (1 + psi[7])
        delayed = 0.0
    K = np.ones(shp); A = np.zeros(shp); B = np.zeros(shp)
    arrA = np.zeros((T + 3,) + shp); arrB = np.zeros((T + 3,) + shp)
    w = np.zeros(shp); g_obs = np.zeros(shp)
    shock = np.exp(eta) if game else 1.0
    for t in range(horizon):
        i, a, b = i_pl[:, t:t + 1], a_pl[:, t:t + 1], b_pl[:, t:t + 1]
        if ext:
            Ot0 = OSC * O0[typ] * np.exp(R_O[typ] * t) * oscale
            F = _features(t, A, B, K, Ot0)
            fx = lambda tg: _factor(ext, tg, F)
        if t >= 4:
            i, a, b = (1 - w) * i + w * ie, (1 - w) * a + w * ae, (1 - w) * b + w * be
        Y = K ** alpha * shock
        if ext:
            Y = Y * fx('Y')
        paid = (t == 0) * (c1 > 0) + (t == 2) * (c2 > 0) + (t == 5) * (c3 > 0)
        Yn = Y * (1 - cost * paid)
        pa = (a * Yn) ** RHO * effA; pb = (b * Yn) ** RHO * effB
        if ext:
            pa = pa * fx('prodA'); pb = pb * fx('prodB')
        if game:
            K = K + grow * (i * Yn) ** IEXP * (1 - K / KMAX)
            K = np.maximum(K, 1e-6)
            for L in (1, 2):
                sel = (lag == L)
                arrA[t + L] += np.where(sel, pa, 0.0); arrB[t + L] += np.where(sel, pb, 0.0)
        else:
            K = K + grow * (i * Yn) ** IEXP * (1 - K / KMAX) * (fx('grow') if ext else 1.0)
            K = np.maximum(K, 1e-6)
            d1, d2 = ext.get('delay1', 0.0), ext.get('delay2', 0.0)
            d0 = max(1.0 - d1 - d2, 0.0)
            arrA[t] += d0 * pa; arrB[t] += d0 * pb
            arrA[t + 1] += d1 * pa; arrB[t + 1] += d1 * pb
            arrA[t + 2] += d2 * pa; arrB[t + 2] += d2 * pb
        dep_t = dep * fx('wear') if ext else dep
        A = (1 - dep_t) * A + arrA[t]; B = (1 - dep_t) * B + arrB[t]
        raid = RAID if game else 0.0                                   # raids : l'adversaire érode le capital, moins si l'on a des unités
        Ot = OSC * O0[typ] * np.exp(R_O[typ] * t) * oscale
        K = K * (1 - raid * Ot / (Ot + A + B))
        if ext:
            K = K * fx('capital')
        if t == 5:
            conv = 0.3 * K * (c3 == 3)
            tot = A + B + 1e-9
            A = A + 0.5 * conv * A / tot; B = B + 0.5 * conv * B / tot; K = K - conv
        if t == 3:
            O3 = OSC * O0[typ] * np.exp(R_O[typ] * 4) * oscale
            g_obs = np.log((A + B + LAM * K) / O3)
            w = 1.0 / (1.0 + np.exp(-(tau - g_obs) / 0.15))
            _DBG['g'] = g_obs
    H = horizon
    if game:
        A = A + arrA[H] + PEND * arrA[H + 1]; B = B + arrB[H] + PEND * arrB[H + 1]
    elif ext:
        A = A + arrA[H] + 0.5 * arrA[H + 1]; B = B + arrB[H] + 0.5 * arrB[H + 1]
    surge = 0.2 * (c3 == 1) * (H == T)
    A = A + surge * np.where(A >= B, A, 0.0); B = B + surge * np.where(B > A, B, 0.0)
    OT = OSC * O0[typ] * np.exp(R_O[typ] * H) * oscale
    qx = QX[typ] * np.ones(shp)
    if game:
        adapt = ADAPT[typ] * (c3 != 2)
        qx = np.where(adapt > 0, 0.5 - 0.3 * np.tanh(3 * (A - B) / (A + B + 1e-9)), qx)
    elif ext.get('adapt', 0.0):
        qx = qx + ext['adapt'] * (0.5 - 0.3 * np.tanh(3 * (A - B) / (A + B + 1e-9)) - qx)
    E = A * ((1 + cross) * qx + (1 - cross) * (1 - qx)) + B * ((1 - cross) * qx + (1 + cross) * (1 - qx))
    E = E * (1 + syn * 2 * np.sqrt(A * B) / (A + B + 1e-9))
    if ext:
        E = E * _factor(ext, 'eff', _features(min(H, T - 1), A, B, K, OT))
    E = E + LAM * K
    m = kappa * (np.log(np.maximum(E, 0.0) + 1e-6) - np.log(OT))
    if EXPLOIT and (game or EXPLOIT.get('athena')):
        m = m + _exploit_bonus(U, C)
    s = SD_EPS * (1 + 0.5 * np.abs(A - B) / (A + B + 1e-9))
    return m, s


# --- grammaire d'extensions d'Athena (découverte de dimensions) ---------------------------------------------------------
# Une extension ajoute UN paramètre, neutre à 0 : l'ancien Athena est le cas particulier ψ_new = 0.
#   facteur (cible, variable) : la cible est multipliée par 1 + ψ·g(état), g dans FEATURES (normalisées dans [0,1])
#   retard delay1 / delay2    : la fraction ψ de la production arrive 1 / 2 périodes plus tard
#   adapt                     : le mélange de l'adversaire se déplace (fraction ψ) vers le contre de notre mélange
TARGETS = ('Y', 'grow', 'wear', 'prodA', 'prodB', 'capital')
FEATURES = ('one', 'time', 'mixA', 'bal', 'opp', 'cap')
GRAMMAR = [tg + ':' + f for tg in TARGETS for f in FEATURES] + ['eff:' + f for f in ('mixA', 'bal', 'opp', 'cap')] \
    + ['delay1', 'delay2', 'adapt']
TRUTH = {'eff:bal': 'mix bonus', 'capital:opp': 'raids', 'delay1': 'delay', 'delay2': 'delay', 'adapt': 'adaptation'}


def ext_bounds(name):
    if name in ('delay1', 'delay2', 'adapt'):
        return 0.0, 1.0
    return -0.9, 3.0


def _features(t, A, B, K, Ot):
    tot = A + B + 1e-9
    return {'one': 1.0, 'time': t / (T - 1), 'mixA': A / tot, 'bal': 2 * np.sqrt(A * B) / tot, 'opp': Ot / (Ot + A + B), 'cap': K / KMAX}


def _factor(ext, target, F):
    f = 1.0
    for name, v in ext.items():
        tg, _, ft = name.partition(':')
        if tg == target and v:
            f = f + v * F[ft]
    return np.maximum(f, 0.05)


def _sig(x):
    return 1.0 / (1.0 + np.exp(-x))


# --- valeurs exactes --------------------------------------------------------------------------------------------------
_TYP_H = np.repeat(np.arange(3), len(ETA_Q))[None, :]
_ETA_H = np.tile(ETA_Q, 3)[None, :]
_W_H = (P_TYPE[:, None] * W_ETA[None, :]).ravel()


def jh(U, C):
    """J_H exact (quadrature) pour un lot de politiques : (P,)."""
    m, s = _sim(U, C, _TYP_H, _ETA_H, game=True)
    z = _sig(m[..., None] + s[..., None] * EPS_Q).mean(-1)
    return z @ _W_H


def ja(U, C, psi=PSI0, ext=None):
    """J_A(θ;ψ) : Athena déterministe, espérance sur les seuls types d'adversaire : (P,). ext : extensions (GRAMMAR)."""
    m, _ = _sim(U, C, np.arange(3)[None, :], 0.0, game=False, psi=np.asarray(psi, float), ext=ext)
    return _sig(m) @ P_TYPE


def ja_play(U, C, n, rng, psi=PSI0, horizon=T):
    """n parties d'Athena par politique, notées à `horizon` : le seul hasard d'Athena est le type d'adversaire, tiré à chaque partie
    (comme le moteur de HOI tire ses graines). Sert aux méthodes de recherche de la partie IV (entonnoir, arbre) : (P,n)."""
    U = np.atleast_2d(U); P = U.shape[0]
    typ = rng.choice(3, size=(P, n), p=P_TYPE)
    m, _ = _sim(U, C, typ, 0.0, game=False, psi=np.asarray(psi, float), horizon=horizon)
    return _sig(m)


def play(U, C, n, rng):
    """n parties dans le jeu pour chaque politique : (P,n)."""
    U = np.atleast_2d(U); P = U.shape[0]
    typ = rng.choice(3, size=(P, n), p=P_TYPE)
    eta = SD_ETA * rng.normal(size=(P, n))
    m, s = _sim(U, C, typ, eta, game=True)
    eps = rng.standard_t(3, size=(P, n)) / np.sqrt(3.0)
    return _sig(m + s * eps)


def random_policies(P, rng):
    return rng.uniform(size=(P, D)), VALID[rng.integers(len(VALID), size=P)]


# --- optimum ----------------------------------------------------------------------------------------------------------
def _grad_fun(f, c, h=1e-5):
    eye = np.eye(D) * h

    def fg(u):
        X = np.vstack([u[None, :], u[None, :] + eye])
        Cc = np.repeat(c[None, :], D + 1, 0)
        v = f(X, Cc)
        return -v[0], -(v[1:] - v[0]) / h
    return fg


def optimum(f, starts=6, seed=0, combos=None, lo=1e-4):
    """max de f(U, C) : énumération des combinaisons discrètes, puis L-BFGS-B multi-départs. Renvoie (valeur, u, c, table)."""
    rng = np.random.default_rng(seed)
    combos = VALID if combos is None else combos
    best = (-np.inf, None, None); table = []
    for c in combos:
        fg = _grad_fun(f, c)
        bc = (-np.inf, None)
        for u0 in rng.uniform(0.1, 0.9, size=(starts, D)):
            o = minimize(fg, u0, jac=True, bounds=[(lo, 1 - lo)] * D, method="L-BFGS-B")
            if -o.fun > bc[0]:
                bc = (-o.fun, o.x)
        table.append((tuple(c), bc[0]))
        if bc[0] > best[0]:
            best = (bc[0], bc[1], np.array(c))
    return best[0], best[1], best[2], table
