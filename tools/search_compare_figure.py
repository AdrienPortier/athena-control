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
STYLE = {  # méthodes du papier : bleus/verts pleins ; apprentissage automatique : orange/rouge/violet en tirets
    'funnel': ('#1f5fa8', '-', 'o', 'funnel'), 'tree': ('#2e8b57', '-', 's', 'tree'), 'mix': ('#5a3e9b', '-', 'D', 'mix'),
    'flat': ('#8a8a8a', ':', 'v', 'flat search (control)'),
    'cmaes': ('#d9600b', '--', '^', 'CMA-ES'), 'vtree': ('#b8233a', '--', 'P', 'tree, learned value'), 'bo': ('#c28a00', '--', 'X', 'Bayesian opt.'),
}


def panel(ax, name, game):
    r = res[name]; vA = r['vA']; B = res['budgets']
    gap = (lambda q: res['vopt'] - q['jh']) if game else (lambda q: vA - q['ja'])
    for m, (col, ls, mk, lab) in STYLE.items():
        med, lo, hi = [], [], []
        for b in B:
            g = np.array([gap(q) for q in r['runs'] if q['method'] == m and q['budget'] == b])
            med.append(np.median(g)); lo.append(np.quantile(g, .25)); hi.append(np.quantile(g, .75))
        ax.plot(B, med, ls, color=col, marker=mk, ms=5, lw=1.6, label=lab)
        ax.fill_between(B, lo, hi, color=col, alpha=0.10, lw=0)
    o = np.array([gap(q) for q in r['runs'] if q['method'] == 'oracle'])
    ax.axhline(np.median(o), color='black', lw=1, ls='-.', label='yardstick (enumeration + gradient)')
    ax.axhline(0, color='black', lw=0.6)
    ax.set_xscale('log'); ax.set_xlabel('budget (simulated periods of Athena)')
    ax.grid(alpha=0.25, lw=0.5)


fig, axs = plt.subplots(1, 3, figsize=(15, 4.6), sharey=False)
panel(axs[0], 'default', False); axs[0].set_title('(a) gap in Athena, default constants', fontsize=10)
axs[0].set_ylabel(r'$\max J_A - J_A(\hat\theta)$')
panel(axs[1], 'calibrated', False); axs[1].set_title('(b) gap in Athena, calibrated constants', fontsize=10)
panel(axs[2], 'calibrated', True); axs[2].set_title(r'(c) gap to the optimum in the game $G^\star$, calibrated', fontsize=10)
axs[2].set_ylabel(r'$G^\star=J_H^\star - J_H(\hat\theta)$')
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc='lower center', ncol=8, fontsize=8.5, frameon=False)
fig.tight_layout(rect=(0, 0.08, 1, 1))
out = os.path.join(ROOT, 'docs', 'figures', 'search_compare.png')
fig.savefig(out, dpi=170); print(out)
