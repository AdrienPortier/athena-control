"""Figure fig:progress (docs/figures/calibration_progress.png), redessinée au style des autres figures (13/12/2026).

Les valeurs sont celles de la figure d'archive (mesures d'avant la méthode du papier, itérations 0 à 4 de la calibration
manuelle) : erreur relative moyenne, écrêtée à 1, entre des indicateurs d'Athena et du jeu ; 26 indicateurs de l'Allemagne,
182 des sept grandes puissances. Plancher de bruit : la même mesure entre deux parties du jeu de graines différentes.
    python tools/calibration_progress_figure.py
"""
import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLUE, ORANGE, INK, GREY = '#2471a3', '#e08e2b', '#222222', '#7f8c8d'
PEACE = dict(labels=['iteration 0\nbaseline', 'iteration 1\nstructural repairs'], ger=[0.436, 0.305], all=[0.506, 0.392],
             floor_ger=0.258, floor_all=None)
WAR = dict(labels=['iteration 2\nbefore repairs', 'iteration 3\nwar-time repairs', 'iteration 4\nother seeds'],
           ger=[0.744, 0.701, 0.730], all=[0.832, 0.811, 0.827], floor_ger=0.421, floor_all=0.348)

plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False})
fig, ax = plt.subplots(1, 2, figsize=(12, 4.3), gridspec_kw=dict(width_ratios=[2, 3]), sharey=True)
for a, d, title in ((ax[0], PEACE, '(a) Peace, first quarter of 1936'), (ax[1], WAR, '(b) Full campaign, 1936 to 1942')):
    x = np.arange(len(d['labels'])); w = 0.36
    b1 = a.bar(x - w / 2, d['ger'], w, color=BLUE, label='played country (26 indicators)')
    b2 = a.bar(x + w / 2, d['all'], w, color=ORANGE, label='seven major powers (182 indicators)')
    for bars in (b1, b2):
        for r in bars:
            a.text(r.get_x() + r.get_width() / 2, r.get_height() + 0.012, f'{r.get_height() + 1e-9:.2f}', ha='center', fontsize=8.5)
    a.axhline(d['floor_ger'], color='#0b2e4f', ls='--', lw=1.4, zorder=3, label='noise floor of the game, played country')
    if d['floor_all']:
        a.axhline(d['floor_all'], color='#8a4b08', ls=':', lw=1.8, zorder=3, label='noise floor of the game, seven powers')
    a.set_xticks(x); a.set_xticklabels(d['labels'], fontsize=9)
    a.set_title(title, fontsize=10); a.grid(axis='y', alpha=0.3); a.set_ylim(0, 1)
ax[0].set_ylabel('mean relative error, clipped at 1')
h, l = ax[1].get_legend_handles_labels()
fig.legend(h, l, loc='lower center', ncol=4, fontsize=8.5, frameon=False)
fig.tight_layout(rect=(0, 0.08, 1, 1))
fig.savefig(os.path.join(ROOT, 'docs', 'figures', 'calibration_progress.png'), dpi=160)
