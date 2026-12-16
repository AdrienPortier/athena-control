"""Figures de la section des expériences, à partir de output/control/loop.json (tools/control_loop.py).

    python tools/control_figures.py   # écrit docs/figures/ref_rate.png, ref_error.png, ref_extension.png
"""
import json, os, sys

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from hoi import control_game as G

FIG = os.path.join(ROOT, 'docs', 'figures')
D = json.load(open(os.path.join(ROOT, 'output', 'control', 'loop.json')))
OPT = json.load(open(os.path.join(ROOT, 'output', 'control', 'optimum.json')))
BLUE, RED, GREY, INK, GREEN = '#2a6fb0', '#c0392b', '#7f8c8d', '#333333', '#1e8449'
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True,
                     'grid.color': '#e6e6e6', 'grid.linewidth': 0.6, 'axes.edgecolor': '#999999'})


def series(variant, key):
    runs = [r for r in D['runs'] if r['variant'] == variant]
    X = np.array([[h[key] for h in r['hist']] for r in runs], float)
    B = np.array([h['games'] for h in runs[0]['hist']], float)
    return B, X


FLOOR = 1e-3   # échelle log : un écart nul ou négatif est tracé à ce plancher (dit dans la légende de la figure)


def band(ax, x, X, color, label, ls='-', floor=None):
    q1, q2, q3 = np.quantile(X, [0.25, 0.5, 0.75], axis=0)
    if floor:
        q1, q2, q3 = (np.maximum(q, floor) for q in (q1, q2, q3))
    ax.plot(x, q2, ls, color=color, lw=2, marker='o', ms=4, label=label)
    ax.fill_between(x, q1, q3, color=color, alpha=0.15, lw=0)
    return q2


def logy(ax, lo=FLOOR):
    from matplotlib.ticker import FuncFormatter
    ax.set_yscale('log'); ax.set_ylim(bottom=lo * 0.8)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:g}'))


# ---------------------------------------------------------------------------- 1. asymptotique
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter
fig, ax = plt.subplots(figsize=(7.4, 4.2))
B, Gs = series('auto', 'gap'); _, Gs0 = series('none', 'gap'); _, Gs7 = series('seven', 'gap')
band(ax, B, Gs0, GREY, 'six constants only')
band(ax, B, Gs, RED, 'the loop may add a rule')
band(ax, B, Gs7, GREEN, 'the rule is given from the start')
ax.axhline(0, color=INK, lw=0.8); ax.set_xscale('log'); ax.set_ylim(bottom=-0.01)
ax.xaxis.set_major_locator(FixedLocator([300, 500, 1000, 2000])); ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:g}')); ax.xaxis.set_minor_formatter(NullFormatter())
ax.set_xlabel('games played in the game, $B$'); ax.set_ylabel('gap to the optimum $G^\\star$')
ax.legend(frameon=False, fontsize=9, loc='upper right', bbox_to_anchor=(1.0, 0.86))
fig.tight_layout(); fig.savefig(os.path.join(FIG, 'ref_rate.png'), dpi=170, bbox_inches='tight'); plt.close(fig)

# ---------------------------------------------------------------------------- 2. analyse de l'erreur (2 panneaux clairs)
fig, ax_ = plt.subplots(figsize=(7.4, 4.2)); ax = [ax_]
rows = [h for r in D['runs'] for h in r['hist']]
gC = np.array([h['gapC'] for h in rows]); d = np.array([h['delta'] for h in rows]); dr = np.array([h['delta_rank'] for h in rows])
ratio_v = np.median(2 * d / np.maximum(gC, 1e-3)); ratio_r = np.median(2 * dr / np.maximum(gC, 1e-3))
x = np.arange(len(D['runs'][0]['hist']))
_, Dl = series('auto', 'delta'); _, Dr = series('auto', 'delta_rank'); _, Gc = series('auto', 'gapC')
band(ax[0], x, 2 * Dl, GREY, 'usual bound $2\\delta$')
band(ax[0], x, 2 * Dr, BLUE, 'rank bound $2\\delta_{\\mathrm{rank}}$')
band(ax[0], x, Gc, RED, 'loss actually suffered')
ax[0].axhline(0, color=INK, lw=0.8)
ax[0].set_xlabel('iteration'); ax[0].set_ylabel('loss of the replica\'s choice')
ax[0].legend(fontsize=8, loc='upper right', frameon=False)

_, Ch = series('auto', 'cert_h'); _, Cs = series('auto', 'cert_s')
rows_a = [h for r in D['runs'] if r['variant'] == 'auto' for h in r['hist']]
cert_valid = float(np.mean([h['gapA'] <= h['cert_h'] for h in rows_a])); cert_valid_s = float(np.mean([h['gapA'] <= h['cert_s'] for h in rows_a]))
fav_theta = float(np.mean([h['fav_is_theta'] for h in rows_a]))
fig.tight_layout(); fig.savefig(os.path.join(FIG, 'ref_error.png'), dpi=170, bbox_inches='tight'); plt.close(fig)

# ---------------------------------------------------------------------------- 3. extension
run = next(r for r in D['runs'] if r['variant'] == 'auto' and any(h['event'] and 'freed' in h['event'] for h in r['hist']))
kf = next(h['k'] for h in run['hist'] if h['event'] and 'freed' in h['event'])
psi_before = np.array(run['hist'][kf]['psi']); psi_after = np.array(run['hist'][-1]['psi'])
u0 = np.array(OPT['u']); c0 = np.array(OPT['c'])
s = np.linspace(0.02, 0.98, 120)
U = np.repeat(u0[None], len(s), 0)
for j in (9, 11, 13, 15):                          # part de A dans la production des périodes 4 à 7
    U[:, j] = s
C = np.repeat(c0[None], len(s), 0)
fig, ax = plt.subplots(1, 3, figsize=(14, 4))
ax[0].plot(s, G.jh(U, C), color=INK, lw=2.2, label='game $J_H$')
ax[0].plot(s, G.ja(U, C, psi_before), color=GREY, lw=1.8, ls='--', label='replica with 6 constants')
ax[0].plot(s, G.ja(U, C, psi_after), color=RED, lw=1.8, label='replica with 7 constants ($\\psi_7$ freed)')
ax[0].axvline(np.mean(u0[[9, 11, 13, 15]]), color=GREY, lw=0.8, ls=':')
ax[0].set_xlabel('share of A in production, periods 4 to 7'); ax[0].set_ylabel('loss of the replica\'s choice')
ax[0].set_title('(a) The engine before and after it grows:\nvalue along one line of strategies', fontsize=10)
ax[0].legend(fontsize=8)
x = np.arange(len(run['hist']))
_, R = series('auto', 'R'); _, R0 = series('none', 'R')
band(ax[1], x, R0, GREY, 'six constants only')
band(ax[1], x, R, RED, 'with extension')
ax[1].plot(x, [h['thr'] for h in run['hist']], color=INK, lw=1, ls='--', label='threshold $1+2\\sqrt{2/N}$')
ax[1].axhline(1, color=INK, lw=0.8)
ax[1].set_yscale('log'); ax[1].set_xlabel('iteration'); ax[1].set_ylabel('$R_k$ = mean squared residual / audit noise')
ax[1].set_title('(b) The residuals signal that the engine misses a mechanism\n(1 = pure noise)', fontsize=10)
ax[1].legend(fontsize=8)
ev = [h['k'] for r in D['runs'] if r['variant'] == 'auto' for h in r['hist'] if h['event'] and 'freed' in h['event']]
named7 = sum(1 for r in D['runs'] if r['variant'] == 'auto' for h in r['hist'] if h['event'] and h['event'].get('freed') == 6)
rej8 = sum(1 for r in D['runs'] if r['variant'] == 'auto' for h in r['hist'] if h['event'] and h['event'].get('freed') == 7)
ax[2].hist(ev, bins=np.arange(-0.5, len(x) + 0.5), color=RED, alpha=0.8)
ax[2].set_xticks(range(0, len(x), 2)); ax[2].set_xlabel('iteration at which $\\psi_7$ is freed'); ax[2].set_ylabel('runs')
ax[2].set_title('(c) When the engine grows from 6 to 7 constants\n($\\psi_7$ freed in %d runs, decoy $\\psi_8$ in %d)' % (named7, rej8), fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(FIG, 'ref_extension.png'), dpi=160, bbox_inches='tight'); plt.close(fig)

# ---------------------------------------------------------------------------- 4. domaine des stratégies
S = json.load(open(os.path.join(ROOT, 'output', 'control', 'strategy.json')))
names = ['P0', 'P1', 'P2', 'P3']
DIM = {'P0': (2, 0), 'P1': (16, 0), 'P2': (19, 0), 'P3': (19, 3)}
OPTS = [{1: 'faster growth', 2: 'stronger A', 3: 'stronger B'}, {1: 'slower wear', 2: 'mix bonus', 3: 'shorter delay'},
        {1: 'final surge', 2: 'counter adaptation', 3: 'capital to units'}]
TINV, TA, TB = '#b8b8b8', BLUE, '#e08e2b'
fig = plt.figure(figsize=(12, 3.7))
gs = fig.add_gridspec(1, 4, wspace=0.28)
ex_seed = int(np.argsort(S['spaces']['P3']['JH_pick'])[len(S['spaces']['P3']['JH_pick']) // 2])   # a median search
for k, n in enumerate(names):
    a_ = fig.add_subplot(gs[0, k])
    u = np.array(S['spaces'][n]['u_pick'][ex_seed]); c = S['spaces'][n]['c_pick'][ex_seed]
    i_, A_, B_ = G._stick(u[0:16:2], u[1:16:2]); t_ = np.arange(8)
    react = n in ('P2', 'P3')
    xp = t_ - np.where(react & (t_ >= 4), 0.21, 0.0); wd = np.where(react & (t_ >= 4), 0.4, 0.8)
    a_.bar(xp, i_, color=TINV, width=wd, label='invest'); a_.bar(xp, A_, bottom=i_, color=TA, width=wd, label='produce A')
    a_.bar(xp, B_, bottom=i_ + A_, color=TB, width=wd, label='produce B')
    if react:
        ie, ae, be = G._stick(u[17], u[18]); tf = np.arange(4, 8) + 0.21
        for y0, h, col in ((0, ie, TINV), (ie, ae, TA), (ie + ae, be, TB)):
            a_.bar(tf, [h] * 4, bottom=y0, width=0.4, color=col, hatch='////', edgecolor='white', lw=0)
        a_.text(5.6, 1.04, 'right bars (hatched): fallback\nif behind at the end of period 3', ha='center', fontsize=7, color=INK)
    if n == 'P3':
        for q, (tq, cq) in enumerate(zip((0, 2, 5), c)):
            if cq > 0:
                a_.annotate(OPTS[q][cq], (tq, 0.02), xytext=(tq, -0.36 - 0.17 * (q % 2)), ha='center', fontsize=7, color=GREEN,
                            arrowprops=dict(arrowstyle='->', color=GREEN, lw=0.8), annotation_clip=False)
    d, dd = DIM[n]
    a_.set_title('$\\Pi_%d$: %s' % (k, ['one split', 'one split per period', '+ reaction if behind', '+ three upgrades'][k]), fontsize=10)
    a_.set_ylim(0, 1.25 if n in ('P2', 'P3') else 1.0); a_.set_xticks(t_); a_.set_yticks([0, 0.5, 1]); a_.grid(False)
    a_.set_xlabel('period', fontsize=8.5)
    if k == 0:
        a_.set_ylabel('share of output')
        fig.legend(*a_.get_legend_handles_labels(), loc='upper center', bbox_to_anchor=(0.5, 1.09), ncol=3, fontsize=8.5, frameon=False)
ex = S['expansions']
fig.savefig(os.path.join(FIG, 'ref_strategy.png'), dpi=170, bbox_inches='tight'); plt.close(fig)
strat = dict(acc={e['to'] + ('_' if 'decoy' in e['label'] else ''): float(np.mean(e['accepted'])) for e in ex},
             gain={e['to'] + ('_' if 'decoy' in e['label'] else ''): float(np.median(e['true_gain'])) for e in ex},
             sup={n: S['spaces'][n]['sup_JH'] for n in names}, pick={n: float(np.median(S['spaces'][n]['JH_pick'])) for n in names})

fin = lambda v, key: float(np.median(series(v, key)[1][:, -1]))
summary = dict(ratio_value=float(ratio_v), ratio_rank=float(ratio_r), named7=named7, freed8=rej8, runs_auto=20,
               gap_end={v: fin(v, 'gap') for v in ('auto', 'none', 'seven')}, pred_end={v: fin(v, 'pred') for v in ('auto', 'none', 'seven')},
               gap_start=float(np.median(series('auto', 'gap')[1][:, 0])), pred_start=float(np.median(series('auto', 'pred')[1][:, 0])),
               iter_freed_median=float(np.median(ev)) if ev else -1, floor6=D['floors']['six']['pred'], floor7=D['floors']['seven']['pred'],
               kf_example=kf, cert_valid_h=cert_valid, cert_valid_s=cert_valid_s, fav_is_theta=fav_theta, cert_h_end=fin('auto', 'cert_h'), cert_s_end=fin('auto', 'cert_s'), cert_h_start=float(np.median(series('auto', 'cert_h')[1][:, 0])), cert_s_start=float(np.median(series('auto', 'cert_s')[1][:, 0])), gapA_end=fin('auto', 'gapA'), below_diag_value=float(np.mean(gC <= 2 * d + 1e-12)), below_diag_rank=float(np.mean(gC <= 2 * dr + 1e-12)))
summary['strategy'] = strat
json.dump(summary, open(os.path.join(ROOT, 'output', 'control', 'figures_summary.json'), 'w'), indent=1)
print(summary)

# ---------------------------------------------------------------------------- 5. découverte de dimensions du moteur
DP = os.path.join(ROOT, 'output', 'control', 'discover.json')
if os.path.exists(DP):
    DD = json.load(open(DP))
    TRUE = set(DD['truth'])
    MECH = {'eff:bal': 'mix bonus', 'capital:opp': 'raids', 'delay1': 'delay', 'delay2': 'delay', 'adapt': 'adaptation'}
    rd = [r for r in DD['runs'] if r['variant'] == 'discover']; rn = [r for r in DD['runs'] if r['variant'] == 'none']
    K = len(rd[0]['hist']); it = np.arange(K)
    ndim = np.array([[h['n_dims'] for h in r['hist']] + [6 + sum(1 for h in r['hist'] if h['event'] for e in h['event'] if 'accepted' in e)] for r in rd])
    pr_d = np.array([[h['pred'] for h in r['hist']] for r in rd]); pr_n = np.array([[h['pred'] for h in r['hist']] for r in rn])
    gp_d = np.array([[h['gap'] for h in r['hist']] for r in rd]); gp_n = np.array([[h['gap'] for h in r['hist']] for r in rn])
    acc = {}; first = []
    top3_true = []; n_alarm_steps = 0
    for r in rd:
        got = []
        for h in r['hist']:
            for e in (h['event'] or []):
                n_alarm_steps += 1
                top3_true.append(any(n in TRUE for n, _ in e['top']))
                if 'accepted' in e:
                    got.append(e['accepted']); acc[e['accepted']] = acc.get(e['accepted'], 0) + 1
        first.append(got[0] if got else None)
    fig, ax_ = plt.subplots(figsize=(7.8, 3.6)); ax = [None, None, ax_]
    HUMAN = {
        'eff:bal': 'A-B mix bonus (true rule)',
        'adapt': 'Opponent adapts (true rule)',
        'delay2': '2-period build delay (true rule)',
        'delay1': '1-period build delay (true rule)',
        'capital:opp': 'Capital raids (true rule)',
        'wear:opp': 'Unit wear x enemy pressure (proxy)',
        'wear:one': 'Baseline unit wear (proxy)',
        'wear:time': 'Late-game unit wear (proxy)',
        'grow:opp': 'Growth x enemy pressure (proxy)',
        'grow:time': 'Late-game growth (proxy)',
        'eff:cap': 'Efficiency x capital (proxy)',
        'capital:cap': 'Capital feedback (proxy)',
        'eff:opp': 'Efficiency x pressure (proxy)',
    }
    items = sorted(acc.items(), key=lambda kv: -kv[1])[:8]
    ys = np.arange(len(items))[::-1]
    ax[2].barh(ys, [v for _, v in items], color=[GREEN if n in TRUE else GREY for n, _ in items], height=0.6)
    ax[2].set_yticks(ys); ax[2].set_yticklabels([HUMAN.get(n, n) for n, _ in items], fontsize=8.2)
    ax[2].set_xlabel('runs (of %d) in which the rule is added' % len(rd)); ax[2].set_xlim(0, len(rd))
    fig.tight_layout(); fig.savefig(os.path.join(FIG, 'ref_discover.png'), dpi=170, bbox_inches='tight'); plt.close(fig)
    found = lambda keys: float(np.mean([any(any(e.get('accepted') in keys for e in (h['event'] or [])) for h in r['hist']) for r in rd]))
    last_add = [max([h['k'] for h in r['hist'] if h['event'] and any('accepted' in e for e in h['event'])] or [-1]) for r in rd]
    disc = dict(dims_end=float(np.median(ndim[:, -1])), dims_min=int(ndim[:, -1].min()), dims_max=int(ndim[:, -1].max()),
                found_mix=found({'eff:bal'}), found_delay=found({'delay1', 'delay2'}), found_raids=found({'capital:opp'}), found_adapt=found({'adapt'}),
                first_mix=float(np.mean([f == 'eff:bal' for f in first])), first_true=float(np.mean([f in TRUE for f in first if f])),
                distractors=float(np.median([sum(1 for h in r['hist'] for e in (h['event'] or []) if e.get('accepted') and e['accepted'] not in TRUE) for r in rd])),
                top3_true=float(np.mean(top3_true)) if top3_true else 0.0,
                pred_end_d=float(np.median(pr_d[:, -1])), pred_end_n=float(np.median(pr_n[:, -1])),
                gap_end_d=float(np.median(gp_d[:, -1])), gap_end_n=float(np.median(gp_n[:, -1])),
                converged=float(np.mean([len(r['final']['passes']) == 0 for r in rd])), last_add=float(np.median(last_add)),
                floor_base=DD['oracle']['base']['pred'], floor_mix=DD['oracle']['mix']['pred'], floor_truth=DD['oracle']['truth']['pred'],
                games_d=float(np.median([r['games'] for r in rd])), games_n=float(np.median([r['games'] for r in rn])))
    S2 = json.load(open(os.path.join(ROOT, 'output', 'control', 'figures_summary.json')))
    S2['discover'] = disc
    json.dump(S2, open(os.path.join(ROOT, 'output', 'control', 'figures_summary.json'), 'w'), indent=1)
    print('discover', disc)
