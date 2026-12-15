"""Figure de l'expérience « Comparing the search methods » (exp:search) : docs/figures/search_compare.png.

(a) écart dans Athena, max J_A - J_A(choix), contre le budget (échelle log), Athena par défaut ; (b) idem, Athena calibré ;
(c) G* dans le jeu, Athena calibré. Médiane et quartiles de 20 runs ; méthodes du papier en traits pleins, méthodes de
l'apprentissage automatique en tirets (groupe à part, couleurs à part) ; l'étalon (énumération + gradient) en ligne horizontale.
    python tools/search_compare_figure.py
"""
import json, os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
res = json.load(open(os.path.join(ROOT, 'output', 'control', 'search_all.json')))
ref_p = os.path.join(ROOT, 'output', 'control', 'search_refined.json')
if os.path.exists(ref_p):                                    # second run : l'entonnoir et l'arbre raffinés (tools/search_refined.py)
    ref = json.load(open(ref_p))
    for name in ('default', 'calibrated'):
        if name in ref:
            res[name]['runs'] += ref[name]['runs']
STYLE = {  # méthodes du papier : bleus/verts pleins ; apprentissage automatique : orange/rouge/violet en tirets
    'funnel': ('#1f5fa8', '-', 'o', 'funnel'), 'tree': ('#2e8b57', '-', 's', 'tree'), 'mix': ('#5a3e9b', '-', 'D', 'mix'),
    'flat': ('#8a8a8a', ':', 'v', 'flat search (control)'),
    'funnel_ce': ('#1f5fa8', '-', 'o', 'funnel + cross-entropy'), 'tree_pi': ('#2e8b57', '-', 's', 'tree + policy iteration'),
    'cmaes': ('#d9600b', '--', '^', 'CMA-ES'), 'vtree': ('#b8233a', '--', 'P', 'tree, learned value'), 'bo': ('#c28a00', '--', 'X', 'Bayesian opt.'),
}


PLOT_METHODS = {
    'tree': ('#2e8b57', '-', 's', 'Rollout tree (paper)'),
    'funnel': ('#1f5fa8', '-', 'o', 'Funnel (paper)'),
    'bo': ('#c28a00', '--', 'X', 'Bayesian opt.'),
    'cmaes': ('#d9600b', '--', '^', 'CMA-ES'),
    'vtree': ('#b8233a', '--', 'P', 'Tree + learned value'),
}


def panel(ax, name, game):
    r = res[name]; vA = r['vA']; B = res['budgets']
    gap = (lambda q: res['vopt'] - q['jh']) if game else (lambda q: vA - q['ja'])
    for m, (col, ls, mk, lab) in PLOT_METHODS.items():
        med, lo, hi = [], [], []
        for b in B:
            g = np.array([gap(q) for q in r['runs'] if q['method'] == m and q['budget'] == b])
            if len(g) == 0:
                med.append(np.nan); lo.append(np.nan); hi.append(np.nan); continue
            med.append(np.median(g)); lo.append(np.quantile(g, .25)); hi.append(np.quantile(g, .75))
        if not med or np.isnan(med).all():
            continue
        ax.plot(B, med, ls, color=col, marker=mk, ms=5.5, lw=2.0, label=lab)
        ax.fill_between(B, np.maximum(lo, 0.006), hi, color=col, alpha=0.10, lw=0)
    o = np.median([gap(q) for q in r['runs'] if q['method'] == 'oracle'])
    ax.axhline(o, color='black', lw=1.4, ls='-.', label='Yardstick (known formula)')
    ax.text(3.2e6, o * 0.88, f'yardstick {o:.3f}', ha='right', va='top', fontsize=8.5)
    ax.axvspan(2.5e3, 4.5e3, color='#999999', alpha=0.18, lw=0, label='HOI4 realistic budget (1 day)')
    ax.set_xscale('log'); ax.set_yscale('log'); ax.set_xlabel('budget (simulated periods of Athena)')
    from matplotlib.ticker import FixedLocator, FuncFormatter
    ax.yaxis.set_major_locator(FixedLocator([0.01, 0.02, 0.05, 0.1, 0.2, 0.4]))
    ax.yaxis.set_minor_locator(FixedLocator([0.006, 0.007, 0.008, 0.009, 0.03, 0.04, 0.06, 0.07, 0.08, 0.09, 0.3]))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:g}')); ax.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: ''))
    ax.grid(which='minor', axis='y', alpha=0.15, lw=0.4)
    ax.set_ylim(0.006, 0.45)
    ax.grid(alpha=0.25, lw=0.5)


fig, axs = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=True)
panel(axs[0], 'calibrated', False)
axs[0].set_title('(a) Gap inside calibrated Athena (lower is better)', fontsize=10)
axs[0].set_ylabel(r'gap to best strategy ($\max J_A - J_A$)')
axs[0].annotate('HOI4 budget:\ntree wins', xy=(3.2e3, 0.14), xytext=(1.2e4, 0.03),
                arrowprops=dict(arrowstyle='->', color='#2e8b57', lw=1.2), fontsize=8.5, color='#2e8b57', fontweight='bold')
axs[0].annotate('100x budget:\nBO wins', xy=(3e5, 0.065), xytext=(6e4, 0.018),
                arrowprops=dict(arrowstyle='->', color='#c28a00', lw=1.2), fontsize=8.5, color='#9a6e00', fontweight='bold')
axs[0].annotate('learned value\nhurts', xy=(3e5, 0.17), xytext=(5e4, 0.28),
                arrowprops=dict(arrowstyle='->', color='#b8233a', lw=1.2), fontsize=8.5, color='#b8233a', fontweight='bold')

panel(axs[1], 'calibrated', True)
# Overlay uncalibrated tree G* to show visually that better search without calibration worsens real-game gap
B_all = res['budgets']
uncal_med = [np.median([res['vopt'] - q['jh'] for q in res['default']['runs'] if q['method'] == 'tree' and q['budget'] == b]) for b in B_all]
axs[1].plot(B_all, uncal_med, ':', color='#666666', marker='s', mfc='none', ms=5, lw=1.8, label='Tree on uncalibrated Athena')
axs[1].annotate('uncalibrated Athena:\nmore search worsens $G^\\star$', xy=(3e5, uncal_med[3]), xytext=(1.4e4, 0.36),
                arrowprops=dict(arrowstyle='->', color='#555555', lw=1.1), fontsize=8.2, color='#444444', fontweight='bold')
axs[1].set_title(r'(b) True gap $G^\star$ in the game (calibrated vs uncalibrated)', fontsize=10)
axs[1].set_ylabel(r'gap to optimum $G^\star$')
axs[1].yaxis.set_tick_params(labelleft=True)

h, l = axs[1].get_legend_handles_labels()
fig.suptitle('Takeaway: At HOI4 budgets the rollout tree wins; without calibration, searching harder exploits simulator errors and worsens G*.',
             fontsize=10.0, fontweight='bold', y=0.99)
fig.legend(h, l, loc='lower center', ncol=4, fontsize=8.3, frameon=False, bbox_to_anchor=(0.5, -0.03))
fig.tight_layout(rect=(0, 0.08, 1, 0.94))
out = os.path.join(ROOT, 'docs', 'figures', 'search_compare.png')
fig.savefig(out, dpi=170); print(out)

# résumé chiffré pour le papier (tools/paper_numbers.py) : médianes par méthode et budget, Athena par défaut et calibré
summ = {}
for name in ('default', 'calibrated'):
    r = res[name]; d = summ.setdefault(name, {})
    for m in list(STYLE) + ['oracle']:
        for b in (res['budgets'] if m != 'oracle' else [0]):
            q = [x for x in r['runs'] if x['method'] == m and x['budget'] == b]
            if q:
                d[f'{m}_{int(b)}'] = dict(gapA=float(np.median([r['vA'] - x['ja'] for x in q])),
                                         gstar=float(np.median([res['vopt'] - x['jh'] for x in q])))
    e = [np.mean(x['value_rmse']) for x in r['runs'] if x['method'] == 'vtree' and x.get('value_rmse')]
    d['vtree_rmse'] = float(np.median(e)) if e else None
json.dump(summ, open(os.path.join(ROOT, 'output', 'control', 'search_summary.json'), 'w'), indent=1)
