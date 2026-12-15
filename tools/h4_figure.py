"""Figure de H4 (output/h4/result.json -> docs/figures/h4_discover.png) : scores de Rao des 18 candidates du registre, sur le vrai
moteur, quand une dimension manque (nupos) et quand rien ne manque (nu0), avec les seuils du χ²₁. Aucun lancement du jeu."""
import json
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import chi2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, 'docs', 'figures')
BLUE, RED, GREY, INK, GREEN = '#2a6fb0', '#c0392b', '#7f8c8d', '#333333', '#1e8449'
plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': '#e6e6e6', 'axes.axisbelow': True})

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'output', 'h4', 'result.json')
R = json.load(open(SRC, encoding='utf-8'))
OUTF = sys.argv[2] if len(sys.argv) > 2 else 'h4_discover.png'
cases = [('nupos', 'one constant missing (efficiency gain)'), ('nu0', 'nothing missing (control)')]
names = list(R['cases']['nupos']['scores'])
S_ = np.array(R['sens']); allnames = R['names']
live = {k for k in names if np.abs(S_[:, allnames.index(k)]).max() > 1e-12}     # candidates with an effect before the horizon
m = len(names); mlive = len(live)
HUMAN_H4 = {
    'industry.efficiency_gain': 'Line efficiency gain (hidden constant)',
    'industry.model_change_keep': 'Efficiency kept on equipment switch',
    'industry.resource_lack_penalty': 'Resource shortage penalty',
    'combat.retreat_org': 'Retreat organization threshold',
    'supply.river_penalty': 'River supply penalty',
    'combat.str_damage': 'Land strength damage scale',
    'combat.org_damage': 'Land organization damage scale',
    'combat.reinforce_chance': 'Combat reinforcement rate',
    'supply.base_mult': 'Base supply flow multiplier',
    'supply.infra_to_supply': 'Infrastructure supply bonus',
    'supply.rail_flow_per_level': 'Rail flow per level',
    'supply.rail_base_flow': 'Base rail flow',
    'legacy.land_casualty_scale': 'Land casualty scale',
    'legacy.pocket_loss_scale': 'Encirclement loss scale',
    'legacy.air_loss_scale': 'Air combat loss scale',
    'legacy.sub_raid_scale': 'Submarine raid scale',
    'legacy.supply_attrition_scale': 'Out-of-supply attrition',
    'legacy.industry_speed_scale': 'Construction speed scale',
}

live_order = sorted([k for k in names if k in live], key=lambda k: -R['cases']['nupos']['scores'][k])
n_inactive = m - len(live_order)
display_keys = live_order + ['__inactive__']
ys = np.arange(len(display_keys))[::-1]

fig, ax = plt.subplots(1, 2, figsize=(10.8, 3.3), sharey=True)
for a, (case, title) in zip(ax, cases):
    c = R['cases'][case]
    v = np.array([max(c['scores'][k], 1e-3) if k != '__inactive__' else 0.0 for k in display_keys])
    cols = [GREEN if k == 'industry.efficiency_gain' else GREY for k in display_keys]
    a.barh(ys, v, color=cols, height=0.56)
    a.text(1.3e-3, ys[-1], f'{n_inactive} war & supply constants (inactive before {R["end"][:7]})',
           va='center', fontsize=7.8, color=GREY, style='italic')
    a.set_xscale('log')
    a.axvline(chi2.ppf(0.95, 1), color=INK, ls=':', lw=1)
    a.axvline(chi2.ppf(1 - 0.05 / mlive, 1), color=RED, ls='--', lw=1)
    for idx_k, (k, y) in enumerate(zip(display_keys, ys)):
        if k != 'industry.efficiency_gain':
            continue
        t = c['tests'].get(k)
        if t:
            a.text(v[idx_k] * 1.18, y, 'held-out: %s' % ('passes' if t['passes'] else 'rejected'),
                   va='center', fontsize=7.8, color=GREEN if t['passes'] else INK)
    a.set_title('(%s) %s\n$R$ = %.2f (global alarm > %.2f)' % ('a' if case == 'nupos' else 'b', title, c['R'], c['thr']), fontsize=9.8)
    a.set_xlabel('directional score $T_j$ (log scale)'); a.set_xlim(1e-3, 120)
ax[0].set_yticks(ys)
ax[0].set_yticklabels([HUMAN_H4.get(k, k) if k != '__inactive__' else f'Other constants ({n_inactive})' for k in display_keys], fontsize=8.5)
ax[1].text(chi2.ppf(0.95, 1) * 0.88, ys[2], '$\\chi^2_1$ 95%', fontsize=7.5, color=INK, ha='right')
ax[1].text(chi2.ppf(1 - 0.05 / mlive, 1) * 1.15, ys[2], f'Bonferroni ({mlive} active)', fontsize=7.5, color=RED)
fig.suptitle('Takeaway: On the real HOI4 replica, score $T_j$ ranks the hidden constant #1; held-out test skips it when factory speeds absorb its effect.',
             fontsize=9.3, fontweight='bold', y=1.04)
fig.tight_layout()
fig.savefig(os.path.join(FIG, OUTF), dpi=160, bbox_inches='tight')
print('wrote', os.path.join(FIG, OUTF))

# résumé chiffré pour le papier (tools/paper_numbers.py lit output/h4/summary.json)
if len(sys.argv) <= 2:
    a, b = R['cases']['nupos'], R['cases']['nu0']
    diff = np.array(a['Y']) - np.array(b['Y'])
    sv = np.array(R['sens'])[:, allnames.index('industry.efficiency_gain')]
    X = np.array(R['sens'])[:, [allnames.index('industry.speed_civ'), allnames.index('industry.speed_mil')]]
    Q, _ = np.linalg.qr(X)
    sp = sv - Q @ (Q.T @ sv)
    R16 = json.load(open(os.path.join(ROOT, 'output', 'h4', 'result_n16.json'), encoding='utf-8'))
    summ = dict(n=R['n'], n16_rank=R16['cases']['nupos']['rank_eff'], n16_T=R16['cases']['nupos']['scores']['industry.efficiency_gain'],
                rank=a['rank_eff'], T=a['scores']['industry.efficiency_gain'], T_next=sorted(a['scores'].values())[-2],
                R_pos=a['R'], R_zero=b['R'], thr=a['thr'], T0_max=max(b['scores'].values()), passes_pos=any(t['passes'] for t in a['tests'].values()),
                passes_zero=any(t['passes'] for t in b['tests'].values()), live=mlive, cands=m,
                effect_mean=float(diff.mean()), effect_sd=float(diff.std()), noise_audit=float(np.sqrt(np.mean(a['V']) / 3)),
                collinear=float(1 - (np.linalg.norm(sp) / np.linalg.norm(sv)) ** 2), games=R.get('games'))
    json.dump(summ, open(os.path.join(ROOT, 'output', 'h4', 'summary.json'), 'w'), indent=1)
    print(summ)

# H4b : le même secret à x3 (output/h4/result_b.json), sur les mêmes audits
PB = os.path.join(ROOT, 'output', 'h4', 'result_b.json')
if len(sys.argv) <= 2 and os.path.exists(PB):
    B = json.load(open(PB, encoding='utf-8'))['cases']['nupos3']
    Y0 = np.array(R['cases']['nu0']['Y'])
    d3 = np.array(B['Y']) - Y0
    c3 = np.linalg.lstsq(X, d3, rcond=None)[0]
    r3 = d3 - X @ c3
    summ.update(b_R=B['R'], b_T=B['scores']['industry.efficiency_gain'], b_rank=B['rank_eff'], b_passes=any(t['passes'] for t in B['tests'].values()),
                b_effect=float(d3.mean()), b_explained=float(1 - (r3 ** 2).sum() / (d3 ** 2).sum()), b_speedmil=float(c3[1]),
                b_resid_sd=float(r3.std()), b_corr_sens=float(np.corrcoef(d3, sv)[0, 1]))
    json.dump(summ, open(os.path.join(ROOT, 'output', 'h4', 'summary.json'), 'w'), indent=1)
    print('b:', {k: v for k, v in summ.items() if k.startswith('b_')})

# H4c : sensibilités h = 0,5, moyenne de 3 graines, linéarisées en ψ = 1 (output/h4/result_c.json)
PC = os.path.join(ROOT, 'output', 'h4', 'result_c.json')
if len(sys.argv) <= 2 and os.path.exists(PC):
    C_ = json.load(open(PC, encoding='utf-8'))['cases']
    summ.update(c_T_pos=C_['nupos']['scores']['industry.efficiency_gain'], c_T_zero=C_['nu0']['scores']['industry.efficiency_gain'],
                c_T_three=C_['nupos3']['scores']['industry.efficiency_gain'], c_R_zero=C_['nu0']['R'], c_R_three=C_['nupos3']['R'],
                c_passes=any(t['passes'] for c in C_.values() for t in c['tests'].values()))
    json.dump(summ, open(os.path.join(ROOT, 'output', 'h4', 'summary.json'), 'w'), indent=1)
    print('c:', {k: v for k, v in summ.items() if k.startswith('c_')})

# H4d : sensibilités au point ajusté (output/h4/result_d.json)
PD = os.path.join(ROOT, 'output', 'h4', 'result_d.json')
if len(sys.argv) <= 2 and os.path.exists(PD):
    D_ = json.load(open(PD, encoding='utf-8'))['cases']
    summ.update(d_T_pos=D_['nupos']['scores']['industry.efficiency_gain'], d_T_three=D_['nupos3']['scores']['industry.efficiency_gain'],
                d_T0_max=max(D_['nu0']['scores'].values()), d_R_pos=D_['nupos']['R'], d_R_three=D_['nupos3']['R'],
                d_passes=any(t['passes'] for c in D_.values() for t in c['tests'].values()))
    json.dump(summ, open(os.path.join(ROOT, 'output', 'h4', 'summary.json'), 'w'), indent=1)
    print('d:', {k: v for k, v in summ.items() if k.startswith('d_')})
