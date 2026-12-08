import numpy as np

from hoi import convergence as CV
from hoi import evaluation as E
from hoi import loop as L
from hoi import racing as R


def run_restarts(bs, n=4, cycles=25):
    b = R.PlantedBench(dim=4, n_decoys=4, seed=bs)
    b.widths[0] = 0.25
    lps = []
    for r in range(n):
        lp = L.Loop(L.PlantedProblem(b), L.LoopConfig(seed=100 * bs + r))
        lp.run(cycles)
        lps.append(lp)
    return b, lps


def test_plateau_rule():
    class Lg:
        def __init__(self, p): self.promoted = p
    assert not CV.plateau([Lg(False)] * 3, k=5)                 # pas assez de cycles
    assert CV.plateau([Lg(True), Lg(False), Lg(False), Lg(False)], k=3)
    assert not CV.plateau([Lg(False), Lg(True), Lg(False)], k=3)


def test_niche_overlap():
    assert CV.niche_overlap([{(0, 0), (1, 1)}, {(0, 0), (1, 1)}]) == 1.0
    assert abs(CV.niche_overlap([{(0, 0)}, {(1, 1)}])) == 0.0


def test_agreement_passes_when_all_restarts_find_the_peak_and_fails_when_they_diverge():
    fresh = E.make_seed_sets(master=999983, n_search=4, n_sel=4, n_test=200).test
    b, lps = run_restarts(0)                                     # paysage 0 : 4 relances sur 4 au pic
    ag = CV.restart_agreement(b.evaluate, [lp.incumbent for lp in lps], fresh, min_effect=0.05)
    assert ag["indistinguishable"], ag["J"]
    b2, lps2 = run_restarts(2)                                   # paysage 2 : 1 relance sur 4 au pic
    ag2 = CV.restart_agreement(b2.evaluate, [lp.incumbent for lp in lps2], fresh, min_effect=0.05)
    assert not ag2["indistinguishable"], ag2["J"]                # le critère détecte le désaccord


def test_converged_summary():
    fresh = E.make_seed_sets(master=999983, n_search=4, n_sel=4, n_test=200).test
    b, lps = run_restarts(0)
    ag = CV.restart_agreement(b.evaluate, [lp.incumbent for lp in lps], fresh, min_effect=0.05)
    niches = [{lp.p.descriptor(a) for a in lp.final_report()["near_optimal"]} for lp in lps]
    s = CV.converged(lps[0].logs, ag, CV.niche_overlap(niches), k=5, min_overlap=0.3)
    assert s["agreement"] and 0.0 <= s["niche_overlap"] <= 1.0


def test_few_seeds_do_not_prove_convergence():
    """Peu de graines : intervalle large, « indistinguable » mais PAS équivalent -> pas de convergence déclarée."""
    import numpy as np
    ev = lambda a, s: float(np.random.default_rng([ord(a[0]) + len(a), int(s)]).random() * 0.5)
    few = CV.restart_agreement(ev, ["A", "B", "AA"], seeds=list(range(5)), min_effect=0.05)
    assert few["indistinguishable"] and not few["equivalent"] and few["underpowered"]
    many = CV.restart_agreement(ev, ["A", "B", "AA"], seeds=list(range(400)), min_effect=0.05)
    assert many["equivalent"] is True or many["equivalent"] is False   # défini ; la preuve vient de la largeur
    class Lg: promoted = False
    s = CV.converged([Lg()] * 6, few, 1.0, k=5)
    assert not s["converged"] and s["underpowered_pairs"]
    s2 = CV.converged([Lg()] * 6, {**many, "n_restarts": 2}, 1.0, k=5)
    assert not s2["enough_restarts"] and not s2["converged"]
