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


def band(ax, x, X, color, label, ls='-'):
    q1, q2, q3 = np.quantile(X, [0.25, 0.5, 0.75], axis=0)
    ax.plot(x, q2, ls, color=color, lw=2, marker='o', ms=4, label=label)
    ax.fill_between(x, q1, q3, color=color, alpha=0.15, lw=0)
    return q2


# ---------------------------------------------------------------------------- 1. asymptotique
fig, ax = plt.subplots(1, 2, figsize=(11, 4))
B, P = series('auto', 'pred'); _, P0 = series('none', 'pred'); _, P7 = series('seven', 'pred')
k = B > 0
band(ax[0], B[k], P7[:, k], GREEN, 'reference: $\\psi_7$ free from the start')
fl6, fl7 = D['floors']['six']['pred'], D['floors']['seven']['pred']
band(ax[0], B[k], P[:, k], RED, 'loop with extension')
band(ax[0], B[k], P0[:, k], GREY, 'loop, six constants only')
ax[0].axhline(fl7, color=RED, ls=':', lw=1.2); ax[0].text(B[k][-1], fl7 * 0.93, 'best fit of 7 constants to this region (oracle)', ha='right', va='top', fontsize=8, color=RED)
ax[0].axhline(fl6, color=GREY, ls=':', lw=1.2); ax[0].text(B[k][-1], fl6 * 1.04, 'best fit of 6 constants to this region (oracle)', ha='right', va='bottom', fontsize=8, color=GREY)
x0 = B[k][0]; y0 = np.median(P7[:, k][:, 0])
ax[0].plot(B[k], y0 * (B[k] / x0) ** -0.5, '--', color=INK, lw=1, label='slope $-1/2$')
ax[0].set_xscale('log'); ax[0].set_yscale('log')
ax[0].set_xlabel('games played in the game, $B$'); ax[0].set_ylabel('mean $|J_H-J_A|$ near the optimum')
ax[0].set_title('(a) Error of the calibrated simulator near the optimum:\nit falls once the model has the right mechanism', fontsize=10)
ax[0].legend(fontsize=8, loc='lower left')
_, Gs = series('auto', 'gap'); _, Gs0 = series('none', 'gap'); _, Gs7 = series('seven', 'gap')
band(ax[1], B, Gs7, GREEN, 'reference: $\\psi_7$ free from the start')
band(ax[1], B, Gs, RED, 'loop with extension')
band(ax[1], B, Gs0, GREY, 'loop, six constants only')
ax[1].axhline(0, color=INK, lw=0.8)
ax[1].set_xlabel('games played in the game, $B$'); ax[1].set_ylabel('gap to the optimum $G^\\star$ of the chosen strategy')
ax[1].set_title('(b) Value lost by the strategy chosen in the simulator\n(0 = best strategy of the game)', fontsize=10)
ax[1].legend(fontsize=8)
fig.text(0.5, -0.02, '20 runs per variant, medians and quartiles; 40 games per audit, 4 audits per iteration (8 at the first).', ha='center', fontsize=8, color=GREY)
fig.tight_layout(); fig.savefig(os.path.join(FIG, 'ref_rate.png'), dpi=160, bbox_inches='tight'); plt.close(fig)

# ---------------------------------------------------------------------------- 2. analyse de l'erreur
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
rows = [h for r in D['runs'] for h in r['hist']]
gC = np.array([h['gapC'] for h in rows]); d = np.array([h['delta'] for h in rows]); dr = np.array([h['delta_rank'] for h in rows])
m = max(2 * d.max(), 0.01)
ax[0].scatter(2 * d, gC, s=9, color=GREY, alpha=0.6, label='against $2\\delta$ (Theorem 1)')
ax[0].scatter(2 * dr, gC, s=9, color=BLUE, alpha=0.7, label='against $2\\delta_{\\mathrm{rank}}$ (Theorem 2)')
ax[0].plot([0, m], [0, m], color=INK, lw=1); ax[0].text(m * 0.62, m * 0.66, 'bound = loss', rotation=0, fontsize=8)
ax[0].set_xlabel('bound'); ax[0].set_ylabel('loss of Athena\'s choice among its candidates')
ax[0].set_title('(a) Every point lies below the diagonal;\nthe rank bound is the tighter one', fontsize=10)
ax[0].legend(fontsize=8, loc='upper left')
ratio_v = np.median(2 * d / np.maximum(gC, 1e-3)); ratio_r = np.median(2 * dr / np.maximum(gC, 1e-3))
x = np.arange(len(D['runs'][0]['hist']))
_, Dl = series('auto', 'delta'); _, Dr = series('auto', 'delta_rank'); _, Gc = series('auto', 'gapC')
band(ax[1], x, 2 * Dl, GREY, '$2\\delta$')
band(ax[1], x, 2 * Dr, BLUE, '$2\\delta_{\\mathrm{rank}}$')
band(ax[1], x, Gc, RED, 'actual loss')
ax[1].axhline(0, color=INK, lw=0.8)
ax[1].set_xlabel('iteration'); ax[1].set_ylabel('value')
ax[1].set_title('(b) Along the loop: the bounds fall with the loss\n(loop with extension)', fontsize=10)
ax[1].legend(fontsize=8)
fig.text(0.5, -0.02, 'Candidates: the best strategy of each of the 23 discrete combinations according to Athena; all %d runs, all iterations.' % len(D['runs']), ha='center', fontsize=8, color=GREY)
fig.tight_layout(); fig.savefig(os.path.join(FIG, 'ref_error.png'), dpi=160, bbox_inches='tight'); plt.close(fig)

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
ax[0].plot(s, G.ja(U, C, psi_before), color=GREY, lw=1.8, ls='--', label='Athena before extension')
ax[0].plot(s, G.ja(U, C, psi_after), color=RED, lw=1.8, label='Athena after freeing $\\psi_7$')
ax[0].axvline(np.mean(u0[[9, 11, 13, 15]]), color=GREY, lw=0.8, ls=':')
ax[0].set_xlabel('share of A in production, periods 4 to 7'); ax[0].set_ylabel('value')
ax[0].set_title('(a) One slice through the best strategy:\nafter the extension, Athena follows the game', fontsize=10)
ax[0].legend(fontsize=8)
x = np.arange(len(run['hist']))
_, R = series('auto', 'R'); _, R0 = series('none', 'R')
band(ax[1], x, R0, GREY, 'six constants only')
band(ax[1], x, R, RED, 'with extension')
ax[1].plot(x, [h['thr'] for h in run['hist']], color=INK, lw=1, ls='--', label='threshold $1+2\\sqrt{2/N}$')
ax[1].axhline(1, color=INK, lw=0.8)
ax[1].set_yscale('log'); ax[1].set_xlabel('iteration'); ax[1].set_ylabel('$R_k$ = mean squared residual / audit noise')
ax[1].set_title('(b) The residuals signal the missing mechanism\n(1 = pure noise)', fontsize=10)
ax[1].legend(fontsize=8)
ev = [h['k'] for r in D['runs'] if r['variant'] == 'auto' for h in r['hist'] if h['event'] and 'freed' in h['event']]
named7 = sum(1 for r in D['runs'] if r['variant'] == 'auto' for h in r['hist'] if h['event'] and h['event'].get('freed') == 6)
rej8 = sum(1 for r in D['runs'] if r['variant'] == 'auto' for h in r['hist'] if h['event'] and h['event'].get('freed') == 7)
ax[2].hist(ev, bins=np.arange(-0.5, len(x) + 0.5), color=RED, alpha=0.8)
ax[2].set_xticks(range(0, len(x), 2)); ax[2].set_xlabel('iteration at which $\\psi_7$ is freed'); ax[2].set_ylabel('runs')
ax[2].set_title('(c) When the loop extends the model\n($\\psi_7$ freed in %d runs, decoy $\\psi_8$ in %d)' % (named7, rej8), fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(FIG, 'ref_extension.png'), dpi=160, bbox_inches='tight'); plt.close(fig)

fin = lambda v, key: float(np.median(series(v, key)[1][:, -1]))
summary = dict(ratio_value=float(ratio_v), ratio_rank=float(ratio_r), named7=named7, freed8=rej8, runs_auto=20,
               gap_end={v: fin(v, 'gap') for v in ('auto', 'none', 'seven')}, pred_end={v: fin(v, 'pred') for v in ('auto', 'none', 'seven')},
               gap_start=float(np.median(series('auto', 'gap')[1][:, 0])), pred_start=float(np.median(series('auto', 'pred')[1][:, 0])),
               iter_freed_median=float(np.median(ev)) if ev else -1, floor6=D['floors']['six']['pred'], floor7=D['floors']['seven']['pred'],
               kf_example=kf, below_diag_value=float(np.mean(gC <= 2 * d + 1e-12)), below_diag_rank=float(np.mean(gC <= 2 * dr + 1e-12)))
json.dump(summary, open(os.path.join(ROOT, 'output', 'control', 'figures_summary.json'), 'w'), indent=1)
print(summary)
