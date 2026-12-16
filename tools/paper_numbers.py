r"""Nombres du papier générés depuis les résultats archivés.

Chaque entrée de NUMBERS donne une macro LaTeX, le fichier JSON d'où vient la valeur,
une fonction qui l'extrait et un format. Le script écrit docs/sections/numbers.tex ;
le texte cite \numXxx au lieu de recopier la valeur, si bien qu'un run refait met le
papier à jour et qu'un nombre ne peut pas diverger de son run.

    python tools/paper_numbers.py          # régénère numbers.tex
    python tools/paper_numbers.py --check  # échoue si numbers.tex n'est pas à jour

Pour ajouter un nombre : une ligne dans NUMBERS, puis remplacer la valeur dans le .tex
par la macro. Les noms de macro sont en lettres seulement (contrainte de LaTeX).
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'docs', 'sections', 'numbers.tex')


def load(rel):
    with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
        return json.load(f)


# macro, fichier, extraction, format
NUMBERS = [
    # Banc de référence : critères d'acceptation, tools/control_check.py
    ('numShortChains', 'output/control/penurie.json', lambda d: d['lab5']['chains'], '{:d}'),
    ('numShortCountries', 'output/control/penurie.json', lambda d: d['lab5']['countries'], '{:d}'),
    ('numShortBound', 'output/control/penurie.json', lambda d: d['lab5']['bound_percent'], '{:.1f}'),
    ('numShortLongFail', 'output/control/penurie.json', lambda d: d['grand1']['failed_rule'], '{:d}'),
    ('numShortLongChains', 'output/control/penurie.json', lambda d: d['grand1']['chains'], '{:d}'),
    ('numShortAllocCases', 'output/control/allocation.json', lambda d: d['cases'], '{:d}'),
    ('numShortAlone', 'output/control/penurie.json', lambda d: d['lab5']['failed']['R'], '{:d}'),
    ('numShortWeighted', 'output/control/penurie.json', lambda d: d['lab5']['failed']['C-max'], '{:d}'),
    ('numShortFactoryMax', 'output/control/penurie.json', lambda d: d['lab5']['failed']['C-moy'], '{:d}'),
    ('numOptValue', 'output/control/check.json', lambda d: d['opt']['value'], '{:.3f}'),
    ('numChkMargin', 'output/control/check.json', lambda d: d['c1']['min_margin'], '{:.3f}'),
    ('numChkRandGap', 'output/control/check.json', lambda d: d['c2']['gap'], '{:.3f}'),
    ('numChkVertexGap', 'output/control/check.json', lambda d: d['c3']['gap_vertex'], '{:.2f}'),
    ('numChkCoordGap', 'output/control/check.json', lambda d: d['c3']['gap_coord'], '{:.2f}'),
    ('numChkRmsSix', 'output/control/check.json', lambda d: d['c4']['rms_best'], '{:.3f}'),
    ('numChkGapSix', 'output/control/check.json', lambda d: d['c4']['gap_athena'], '{:.2f}'),
    ('numChkGapSeven', 'output/control/check.json', lambda d: d['c4']['gap_athena_useful'], '{:.3f}'),
    ('numChkRedUseful', 'output/control/check.json', lambda d: 100 * d['c5']['reduction_useful'], '{:.0f}'),
    ('numChkRedDecoy', 'output/control/check.json', lambda d: round(100 * d['c5']['reduction_decoy']), '{:d}'),
    ('numChkUs', 'output/control/check.json', lambda d: d['c6']['us_per_game'], '{:.0f}'),
    # Boucle sur le banc de référence, tools/control_loop.py puis tools/control_figures.py
    ('numGapStart', 'output/control/figures_summary.json', lambda d: d['gap_start'], '{:.2f}'),
    ('numGapEndAuto', 'output/control/figures_summary.json', lambda d: d['gap_end']['auto'], '{:.3f}'),
    ('numGapEndNone', 'output/control/figures_summary.json', lambda d: d['gap_end']['none'], '{:.2f}'),
    ('numGapEndSeven', 'output/control/figures_summary.json', lambda d: d['gap_end']['seven'], '{:.3f}'),
    ('numPredStart', 'output/control/figures_summary.json', lambda d: d['pred_start'], '{:.3f}'),
    ('numPredEndAuto', 'output/control/figures_summary.json', lambda d: d['pred_end']['auto'], '{:.3f}'),
    ('numPredEndNone', 'output/control/figures_summary.json', lambda d: d['pred_end']['none'], '{:.2f}'),
    ('numPredEndSeven', 'output/control/figures_summary.json', lambda d: d['pred_end']['seven'], '{:.3f}'),
    ('numNamedSeven', 'output/control/figures_summary.json', lambda d: d['named7'], '{:d}'),
    ('numFreedDecoy', 'output/control/figures_summary.json', lambda d: d['freed8'], '{:d}'),
    ('numIterFreed', 'output/control/figures_summary.json', lambda d: d['iter_freed_median'], '{:.0f}'),
    ('numRatioValue', 'output/control/figures_summary.json', lambda d: d['ratio_value'], '{:.0f}'),
    ('numRatioRank', 'output/control/figures_summary.json', lambda d: d['ratio_rank'], '{:.1f}'),
    ('numCertValid', 'output/control/figures_summary.json', lambda d: 100 * d['cert_valid_h'], '{:.0f}'),
    ('numCertValidSub', 'output/control/figures_summary.json', lambda d: 100 * d['cert_valid_s'], '{:.0f}'),
    ('numCertHStart', 'output/control/figures_summary.json', lambda d: d['cert_h_start'], '{:.2f}'),
    ('numCertHEnd', 'output/control/figures_summary.json', lambda d: d['cert_h_end'], '{:.2f}'),
    ('numCertSStart', 'output/control/figures_summary.json', lambda d: d['cert_s_start'], '{:.2f}'),
    ('numCertSEnd', 'output/control/figures_summary.json', lambda d: d['cert_s_end'], '{:.2f}'),
    ('numGapAEnd', 'output/control/figures_summary.json', lambda d: d['gapA_end'], '{:.3f}'),
    ('numFavTheta', 'output/control/figures_summary.json', lambda d: 100 * d['fav_is_theta'], '{:.0f}'),
    # Croissance du domaine des stratégies, tools/control_strategy.py puis tools/control_figures.py
    ('numSupPzero', 'output/control/figures_summary.json', lambda d: d['strategy']['sup']['P0'], '{:.3f}'),
    ('numSupPone', 'output/control/figures_summary.json', lambda d: d['strategy']['sup']['P1'], '{:.3f}'),
    ('numSupPtwo', 'output/control/figures_summary.json', lambda d: d['strategy']['sup']['P2'], '{:.3f}'),
    ('numSupPthree', 'output/control/figures_summary.json', lambda d: d['strategy']['sup']['P3'], '{:.3f}'),
    ('numDiscFloorBase', 'output/control/figures_summary.json', lambda d: d['discover']['floor_base'], '{:.3f}'),
    ('numDiscFloorMix', 'output/control/figures_summary.json', lambda d: d['discover']['floor_mix'], '{:.3f}'),
    ('numDiscFloorTruth', 'output/control/figures_summary.json', lambda d: d['discover']['floor_truth'], '{:.4f}'),
    ('numDiscDimsEnd', 'output/control/figures_summary.json', lambda d: d['discover']['dims_end'], '{:.1f}'),
    ('numDiscDimsMin', 'output/control/figures_summary.json', lambda d: d['discover']['dims_min'], '{:d}'),
    ('numDiscDimsMax', 'output/control/figures_summary.json', lambda d: d['discover']['dims_max'], '{:d}'),
    ('numDiscFoundMix', 'output/control/figures_summary.json', lambda d: 20*d['discover']['found_mix'], '{:.0f}'),
    ('numDiscFoundDelay', 'output/control/figures_summary.json', lambda d: 20*d['discover']['found_delay'], '{:.0f}'),
    ('numDiscFoundRaids', 'output/control/figures_summary.json', lambda d: 20*d['discover']['found_raids'], '{:.0f}'),
    ('numDiscFoundAdapt', 'output/control/figures_summary.json', lambda d: 20*d['discover']['found_adapt'], '{:.0f}'),
    ('numDiscFirstTrue', 'output/control/figures_summary.json', lambda d: 100*d['discover']['first_true'], '{:.0f}'),
    ('numDiscFirstMix', 'output/control/figures_summary.json', lambda d: 100*d['discover']['first_mix'], '{:.0f}'),
    ('numDiscTopThree', 'output/control/figures_summary.json', lambda d: 100*d['discover']['top3_true'], '{:.0f}'),
    ('numDiscDistract', 'output/control/figures_summary.json', lambda d: d['discover']['distractors'], '{:.0f}'),
    ('numDiscPredD', 'output/control/figures_summary.json', lambda d: d['discover']['pred_end_d'], '{:.3f}'),
    ('numDiscPredN', 'output/control/figures_summary.json', lambda d: d['discover']['pred_end_n'], '{:.3f}'),
    ('numDiscGapD', 'output/control/figures_summary.json', lambda d: d['discover']['gap_end_d'], '{:.3f}'),
    ('numDiscGapN', 'output/control/figures_summary.json', lambda d: d['discover']['gap_end_n'], '{:.3f}'),
    ('numDiscConverged', 'output/control/figures_summary.json', lambda d: 100*d['discover']['converged'], '{:.0f}'),
    ('numDiscLastAdd', 'output/control/figures_summary.json', lambda d: d['discover']['last_add'], '{:.1f}'),
    ('numDiscGamesD', 'output/control/figures_summary.json', lambda d: d['discover']['games_d'], '{:.0f}'),
    ('numDiscGamesN', 'output/control/figures_summary.json', lambda d: d['discover']['games_n'], '{:.0f}'),
    ('numHfRank', 'output/h4/summary.json', lambda d: d['rank'], '{:d}'),
    ('numHfT', 'output/h4/summary.json', lambda d: d['T'], '{:.1f}'),
    ('numHfTnext', 'output/h4/summary.json', lambda d: d['T_next'], '{:.2f}'),
    ('numHfTsixteen', 'output/h4/summary.json', lambda d: d['n16_T'], '{:.1f}'),
    ('numHfRpos', 'output/h4/summary.json', lambda d: d['R_pos'], '{:.2f}'),
    ('numHfRzero', 'output/h4/summary.json', lambda d: d['R_zero'], '{:.2f}'),
    ('numHfThr', 'output/h4/summary.json', lambda d: d['thr'], '{:.2f}'),
    ('numHfTzeroMax', 'output/h4/summary.json', lambda d: d['T0_max'], '{:.2f}'),
    ('numHfLive', 'output/h4/summary.json', lambda d: d['live'], '{:d}'),
    ('numHfCands', 'output/h4/summary.json', lambda d: d['cands'], '{:d}'),
    ('numHfEffect', 'output/h4/summary.json', lambda d: d['effect_mean'], '{:.3f}'),
    ('numHfEffectSd', 'output/h4/summary.json', lambda d: d['effect_sd'], '{:.3f}'),
    ('numHfNoise', 'output/h4/summary.json', lambda d: d['noise_audit'], '{:.3f}'),
    ('numHfCollinear', 'output/h4/summary.json', lambda d: 100*d['collinear'], '{:.0f}'),
    ('numHfAudits', 'output/h4/summary.json', lambda d: d['n'], '{:d}'),
    ('numHfbR', 'output/h4/summary.json', lambda d: d['b_R'], '{:.2f}'),
    ('numHfbEffect', 'output/h4/summary.json', lambda d: d['b_effect'], '{:.3f}'),
    ('numHfbExplained', 'output/h4/summary.json', lambda d: 100*d['b_explained'], '{:.0f}'),
    ('numHfbSpeedMil', 'output/h4/summary.json', lambda d: d['b_speedmil'], '{:.2f}'),
    ('numHfbCorr', 'output/h4/summary.json', lambda d: d['b_corr_sens'], '{:.2f}'),
    ('numHfbT', 'output/h4/summary.json', lambda d: d['b_T'], '{:.1f}'),
    ('numHfcTpos', 'output/h4/summary.json', lambda d: d['c_T_pos'], '{:.1f}'),
    ('numHfcTzero', 'output/h4/summary.json', lambda d: d['c_T_zero'], '{:.1f}'),
    ('numHfcTthree', 'output/h4/summary.json', lambda d: d['c_T_three'], '{:.1f}'),
    ('numHfdTpos', 'output/h4/summary.json', lambda d: d['d_T_pos'], '{:.1f}'),
    ('numHfdTthree', 'output/h4/summary.json', lambda d: d['d_T_three'], '{:.1f}'),
    ('numHfdTzeroMax', 'output/h4/summary.json', lambda d: d['d_T0_max'], '{:.1f}'),
    ('numPickPzero', 'output/control/figures_summary.json', lambda d: d['strategy']['pick']['P0'], '{:.3f}'),
    ('numPickPone', 'output/control/figures_summary.json', lambda d: d['strategy']['pick']['P1'], '{:.3f}'),
    ('numPickPtwo', 'output/control/figures_summary.json', lambda d: d['strategy']['pick']['P2'], '{:.3f}'),
    ('numPickPthree', 'output/control/figures_summary.json', lambda d: d['strategy']['pick']['P3'], '{:.3f}'),
    ('numAccPone', 'output/control/figures_summary.json', lambda d: round(20 * d['strategy']['acc']['P1']), '{:d}'),
    ('numAccDecoy', 'output/control/figures_summary.json', lambda d: round(20 * d['strategy']['acc']['P1d_']), '{:d}'),
    ('numAccPtwo', 'output/control/figures_summary.json', lambda d: round(20 * d['strategy']['acc']['P2']), '{:d}'),
    ('numAccPthree', 'output/control/figures_summary.json', lambda d: round(20 * d['strategy']['acc']['P3']), '{:d}'),
    ('numGainPtwo', 'output/control/figures_summary.json', lambda d: d['strategy']['gain']['P2'], '{:.3f}'),
    # Comparaison des méthodes de recherche, tools/search_compare.py, search_refined.py puis search_compare_figure.py
    ('numSrchTreeSmall', 'output/control/search_summary.json', lambda d: d['default']['tree_3000']['gapA'], '{:.2f}'),
    ('numSrchOthSmallLo', 'output/control/search_summary.json', lambda d: min(v['gapA'] for k, v in d['default'].items() if k.endswith('_3000') and not k.startswith('tree_')), '{:.2f}'),
    ('numSrchOthSmallHi', 'output/control/search_summary.json', lambda d: max(v['gapA'] for k, v in d['default'].items() if k.endswith('_3000') and not k.startswith('tree_')), '{:.2f}'),
    ('numSrchTreeSmallCal', 'output/control/search_summary.json', lambda d: d['calibrated']['tree_3000']['gapA'], '{:.2f}'),
    ('numSrchTreeGsSmallCal', 'output/control/search_summary.json', lambda d: d['calibrated']['tree_3000']['gstar'], '{:.2f}'),
    ('numSrchBoLarge', 'output/control/search_summary.json', lambda d: d['default']['bo_3000000']['gapA'], '{:.3f}'),
    ('numSrchCmaLarge', 'output/control/search_summary.json', lambda d: d['default']['cmaes_3000000']['gapA'], '{:.3f}'),
    ('numSrchOracle', 'output/control/search_summary.json', lambda d: d['default']['oracle_0']['gapA'], '{:.3f}'),
    ('numSrchOracleCal', 'output/control/search_summary.json', lambda d: d['calibrated']['oracle_0']['gapA'], '{:.3f}'),
    ('numSrchVtreeRmse', 'output/control/search_summary.json', lambda d: d['default']['vtree_rmse'], '{:.2f}'),
    ('numSrchVtreeRmseCal', 'output/control/search_summary.json', lambda d: d['calibrated']['vtree_rmse'], '{:.2f}'),
    ('numSrchTreeGsSmall', 'output/control/search_summary.json', lambda d: d['default']['tree_3000']['gstar'], '{:.2f}'),
    ('numSrchTreeGsLarge', 'output/control/search_summary.json', lambda d: d['default']['tree_3000000']['gstar'], '{:.2f}'),
    ('numSrchBoGsLargeCal', 'output/control/search_summary.json', lambda d: d['calibrated']['bo_3000000']['gstar'], '{:.3f}'),
    ('numSrchOracleGsCal', 'output/control/search_summary.json', lambda d: d['calibrated']['oracle_0']['gstar'], '{:.3f}'),
    ('numSrchFunMid', 'output/control/search_summary.json', lambda d: d['default']['funnel_300000']['gapA'], '{:.3f}'),
    ('numSrchFunCeMid', 'output/control/search_summary.json', lambda d: d['default']['funnel_ce_300000']['gapA'], '{:.3f}'),
    ('numSrchMixSmallCal', 'output/control/search_summary.json', lambda d: d['calibrated']['mix_3000']['gapA'], '{:.2f}'),
    ('numBudget', 'output/control/loop.json', lambda d: d['runs'][0]['hist'][-1]['games'] + 4 * d['n_games'], '{:d}'),
    # Expérience 6 : exploits plantés sur Forge (sans indices codés en dur + vrai Qwen2.5-Coder-7B local), tools/exp_vi6_exploit_compare.py
    ('numExpBudget', 'output/exp_vi6_forge.json', lambda d: d['budget'], '{:d}'),
    ('numExpLlmSeeds', 'output/exp_vi6_forge.json', lambda d: d['llm_seeds'], '{:d}'),
    ('numExpDiscRand', 'output/exp_vi6_forge.json', lambda d: 100 * d['discrete_rare']['random']['found_rate'], '{:.0f}'),
    ('numExpDiscTree', 'output/exp_vi6_forge.json', lambda d: 100 * d['discrete_rare']['tree']['found_rate'], '{:.0f}'),
    ('numExpDiscCma', 'output/exp_vi6_forge.json', lambda d: 100 * d['discrete_rare']['cmaes']['found_rate'], '{:.0f}'),
    ('numExpDiscBo', 'output/exp_vi6_forge.json', lambda d: 100 * d['discrete_rare']['bo']['found_rate'], '{:.0f}'),
    ('numExpDiscArch', 'output/exp_vi6_forge.json', lambda d: 100 * d['discrete_rare']['archive_only']['found_rate'], '{:.0f}'),
    ('numExpDiscLlmNoRep', 'output/exp_vi6_forge.json', lambda d: 100 * d['discrete_rare']['llm_no_report']['found_rate'], '{:.1f}'),
    ('numExpDiscLlmRep', 'output/exp_vi6_forge.json', lambda d: 100 * d['discrete_rare']['llm_with_report']['found_rate'], '{:.1f}'),
    ('numExpDiscBoHit', 'output/exp_vi6_forge.json', lambda d: d['discrete_rare']['bo']['median_first_hit'], '{:.0f}'),
    ('numExpDiscLlmRepHit', 'output/exp_vi6_forge.json', lambda d: d['discrete_rare']['llm_with_report']['median_first_hit'], '{:.0f}'),
    ('numExpDiscBoBest', 'output/exp_vi6_forge.json', lambda d: d['discrete_rare']['bo']['mean_best'], '{:.3f}'),
    ('numExpDiscLlmRepBest', 'output/exp_vi6_forge.json', lambda d: d['discrete_rare']['llm_with_report']['mean_best'], '{:.3f}'),
    ('numExpMultiRand', 'output/exp_vi6_forge.json', lambda d: 100 * d['multiphase']['random']['found_rate'], '{:.0f}'),
    ('numExpMultiTree', 'output/exp_vi6_forge.json', lambda d: 100 * d['multiphase']['tree']['found_rate'], '{:.0f}'),
    ('numExpMultiCma', 'output/exp_vi6_forge.json', lambda d: 100 * d['multiphase']['cmaes']['found_rate'], '{:.0f}'),
    ('numExpMultiBo', 'output/exp_vi6_forge.json', lambda d: 100 * d['multiphase']['bo']['found_rate'], '{:.0f}'),
    ('numExpMultiArch', 'output/exp_vi6_forge.json', lambda d: 100 * d['multiphase']['archive_only']['found_rate'], '{:.0f}'),
    ('numExpMultiLlmNoRep', 'output/exp_vi6_forge.json', lambda d: 100 * d['multiphase']['llm_no_report']['found_rate'], '{:.1f}'),
    ('numExpMultiLlmRep', 'output/exp_vi6_forge.json', lambda d: 100 * d['multiphase']['llm_with_report']['found_rate'], '{:.1f}'),
    ('numExpMultiBoHit', 'output/exp_vi6_forge.json', lambda d: d['multiphase']['bo']['median_first_hit'], '{:.0f}'),
    ('numExpMultiArchHit', 'output/exp_vi6_forge.json', lambda d: d['multiphase']['archive_only']['median_first_hit'], '{:.0f}'),
    ('numExpMultiLlmNoRepHit', 'output/exp_vi6_forge.json', lambda d: d['multiphase']['llm_no_report']['median_first_hit'], '{:.0f}'),
    ('numExpMultiLlmRepHit', 'output/exp_vi6_forge.json', lambda d: d['multiphase']['llm_with_report']['median_first_hit'], '{:.1f}'),
    # Expérience 7 : exploit caché absent d'Athena (budget strictement égal), tools/exp_hidden_exploit.py
    ('numHidSeeds', 'output/exp_hidden_exploit.json', lambda d: d['seeds'], '{:d}'),
    ('numHidGreedyRate', 'output/exp_hidden_exploit.json', lambda d: 100 * d['greedy']['found_rate'], '{:.0f}'),
    ('numHidGreedyGap', 'output/exp_hidden_exploit.json', lambda d: d['greedy']['median_final_gap'], '{:.3f}'),
    ('numHidExpRate', 'output/exp_hidden_exploit.json', lambda d: 100 * d['explorers']['found_rate'], '{:.0f}'),
    ('numHidExpIter', 'output/exp_hidden_exploit.json', lambda d: d['explorers']['median_hit_iter'], '{:.0f}'),
    ('numHidExpGap', 'output/exp_hidden_exploit.json', lambda d: d['explorers']['median_final_gap'], '{:.3f}'),
    # Raffinements méthodologiques A, B, C, tools/refinements_bench.py
    ('numRefGapUnc', 'output/control/refinements.json', lambda d: d['refinement_A_level_shift']['median_gap_uncentered'], '{:.3f}'),
    ('numRefGapCen', 'output/control/refinements.json', lambda d: d['refinement_A_level_shift']['median_gap_centered'], '{:.3f}'),
    ('numRefCertHoeff', 'output/control/refinements.json', lambda d: d['refinement_B_certificates']['hoeffding_end_median'], '{:.2f}'),
    ('numRefCertPairDf', 'output/control/refinements.json', lambda d: d['refinement_B_certificates']['paired_all40_end_median'], '{:.2f}'),
    ('numRefCertRaceSg', 'output/control/refinements.json', lambda d: d['refinement_B_certificates']['twostage_sg_end_median'], '{:.2f}'),
    ('numRefAlarmNull', 'output/control/refinements.json', lambda d: 100 * d['refinement_C_hybrid_alarm']['null_false_alarm_rate'], '{:.1f}'),
    ('numRefAlarmGlob', 'output/control/refinements.json', lambda d: 100 * d['refinement_C_hybrid_alarm']['pocket_detected_global_only'], '{:.0f}'),
    ('numRefAlarmHyb', 'output/control/refinements.json', lambda d: 100 * d['refinement_C_hybrid_alarm']['pocket_detected_hybrid'], '{:.1f}'),
]


def render():
    lines = ['% Généré par tools/paper_numbers.py, ne pas éditer à la main.']
    for name, rel, get, fmt in NUMBERS:
        assert re.fullmatch(r'num[A-Za-z]+', name), name
        lines.append('\\newcommand{\\%s}{%s}%% %s' % (name, fmt.format(get(load(rel))), rel))
    return '\n'.join(lines) + '\n'


def main():
    text = render()
    if '--check' in sys.argv:
        cur = open(OUT, encoding='utf-8').read() if os.path.exists(OUT) else ''
        if cur != text:
            print('numbers.tex is out of date: run python tools/paper_numbers.py')
            sys.exit(1)
        print('numbers.tex up to date (%d numbers)' % len(NUMBERS))
        return
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote', OUT, '(%d numbers)' % len(NUMBERS))


if __name__ == '__main__':
    main()
