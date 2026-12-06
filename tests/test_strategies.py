"""Lot 2 : le catalogue des stratégies cite des objets qui existent, et ses verdicts viennent de conditions évaluées."""
import datetime as dt
import unittest

from hoi import strategies as S
from hoi.strategies import NODES, SKELETONS, IMPOSSIBLE, POSSIBLE, UNEVALUATED


class Catalogue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = S.Atlas()

    def test_every_reference_exists_in_the_files(self):
        self.assertEqual(self.a.validate(), [])

    def test_size_and_shape(self):
        kinds = {n.kind for n in NODES.values()}
        self.assertGreaterEqual(len(NODES), 100)
        self.assertGreaterEqual(len(SKELETONS), 12)
        self.assertTrue({"economie", "armee", "politique", "diplomatie", "guerre", "allie"} <= kinds)
        for n in NODES.values():
            if n.kind == "guerre":
                self.assertGreaterEqual(len(n.means), 1 if n.id == "g_invasion_royaume_uni" else 2, n.id)
                self.assertTrue(n.target, n.id)
                self.assertTrue({m.kind for m in n.means} <= {"focus", "justification", "evenement", "appel", "garantie"}, n.id)
            else:
                self.assertTrue(n.focuses, f"{n.id} ne cite aucun focus")
        wars = [n for n in NODES.values() if n.kind == "guerre"]
        self.assertTrue(all(any(m.kind == "justification" for m in n.means) or n.id == "g_invasion_royaume_uni" for n in wars))

    def test_decisions_are_read_from_the_files(self):
        self.assertIn("GER_invite_to_faction_decision", self.a.decisions_of("GER_sway_the_balkans"))
        self.assertTrue(any(n.decisions for n in NODES.values()))
        self.assertIn("GER_sway_the_austrians_decision", NODES["dip_anschluss"].decisions)

    def test_what_a_focus_does_is_read_from_its_reward(self):
        r = self.a.reads("GER_war_with_france")
        self.assertIn("take_state_focus->FRA", r["wargoals"])
        self.assertTrue(r["expire0"])
        r = self.a.reads("GER_war_with_the_ussr")
        self.assertIn("annex_everything->SOV", r["wargoals"])
        self.assertEqual(self.a.reads("GER_operation_sea_lion")["needs_war"], ["ENG"])
        self.assertIn("germany.86", self.a.reads("GER_danzig_or_war")["events"])

    def test_exclusivities_come_from_the_files(self):
        a = self.a
        self.assertIsNone(a.solve(["GER_form_rome_berlin_axis", "GER_invade_italy"]))
        self.assertIsNone(a.solve(["GER_danzig_or_war", "GER_danzig_for_slovakia"]))
        self.assertIsNone(a.solve(["GER_molotov_ribbentrop_pact", "GER_anti_soviet_pact"]))
        self.assertIsNone(a.solve(["GER_alliance_with_the_ussr", "GER_war_with_the_ussr"]))
        self.assertIsNone(a.solve(["GER_prioritize_economic_growth", "GER_the_four_year_plan"]))
        self.assertIsNotNone(a.solve(["GER_danzig_or_war", "GER_around_maginot", "GER_war_with_france", "GER_operation_sea_lion"]))
        pairs = {frozenset((x, y)) for x, y, _ in a.exclusions()}
        self.assertIn(frozenset(("eco_croissance", "eco_plan_quatre_ans")), pairs)
        self.assertIn(frozenset(("dip_pacte_molotov", "dip_pacte_anti_sovietique")), pairs)
        self.assertIn(frozenset(("dip_alliance_urss", "dip_pacte_anti_sovietique")), pairs)

    def test_verdicts_are_evaluated_not_assumed(self):
        a = self.a
        v = a.node_verdict(NODES["pol_historique"])
        self.assertEqual(v.status, POSSIBLE)
        v = a.node_verdict(NODES["pol_ancienne_opposition"])
        self.assertEqual(v.status, IMPOSSIBLE)
        self.assertIn("has_dlc", " ".join(v.reasons))
        # 725 000 hommes exigés pour les Sudètes : faux au départ mais variable, donc pas de rejet
        v = a.node_verdict(NODES["dip_sudetes"])
        self.assertEqual(v.status, UNEVALUATED)
        self.assertIn("has_army_manpower", " ".join(v.reasons))
        self.assertEqual(a.node_verdict(NODES["eco_croissance"]).status, POSSIBLE)

    def test_a_rejection_always_names_an_evaluated_reason(self):
        for n in NODES.values():
            v = self.a.node_verdict(n)
            if v.status != POSSIBLE:
                self.assertTrue(v.reasons, n.id)
            if v.status == IMPOSSIBLE:
                text = " ".join(v.reasons)
                self.assertTrue(any(k in text for k in ("caché", "s'excluent", "exclusions", "permanente", "absent", "sans chaîne")),
                                (n.id, text))
        # l'état supposé ne fuit pas : après les évaluations le monde est comme au départ
        self.assertEqual(self.a.w.date, dt.date(1936, 1, 1))
        self.assertEqual(self.a.g.done, {})

    def test_wars_and_their_legal_means(self):
        a = self.a
        poland = NODES["g_pologne"]
        kinds = [m.kind for m in poland.means]
        self.assertIn("focus", kinds)
        self.assertIn("justification", kinds)
        self.assertIn("evenement", kinds)
        days, why = a.justification("POL")
        self.assertIsNone(why)
        self.assertEqual(days[0.0], 250)
        self.assertLess(days[50.0], days[0.0])
        days, _ = a.justification("ITA")
        self.assertLess(days[0.0], 250)
        v = a.means_verdict(poland, poland.means[2])
        self.assertEqual(v.status, POSSIBLE)
        v = a.means_verdict(NODES["g_royaume_uni"], NODES["g_royaume_uni"].means[0])
        self.assertEqual(v.status, UNEVALUATED)
        self.assertIn("enable = False au départ, True après", " ".join(v.reasons))
        self.assertEqual(a.node_verdict(NODES["g_urss"]).status, POSSIBLE)

    def test_order_of_wars(self):
        count, example = self.a.war_orders()
        self.assertTrue(0 < count < 720)
        pos = {w: i for i, w in enumerate(example)}
        for w in example:
            for other, _ in NODES[w].needs:
                if other in pos:
                    self.assertLess(pos[other], pos[w])

    def test_skeletons(self):
        a = self.a
        for s in SKELETONS:
            self.assertTrue(1 <= s.interest <= 5, s.id)
            v, _ = a.skeleton_verdict(s)
            self.assertIn(v.status, (POSSIBLE, IMPOSSIBLE, UNEVALUATED))
            if v.status == IMPOSSIBLE:
                self.assertIsNone(a.solve(a.skeleton_goals(s)), s.id)
        by_id = {s.id: s for s in SKELETONS}
        self.assertIsNotNone(a.solve(a.skeleton_goals(by_id["S1"])))
        self.assertIsNotNone(a.solve(a.skeleton_goals(by_id["S3"])))     # Pologne précoce par justification
        # un squelette qui prend deux focus exclusifs est impossible, avec la paire en cause
        bad = S.Skeleton("T", "test", ("dip_pacte_molotov", "dip_pacte_anti_sovietique"), (), (), 1, "test")
        v, _ = a.skeleton_verdict(bad)
        self.assertEqual(v.status, IMPOSSIBLE)
        self.assertIn("s'excluent", v.reasons[0])

    def test_exploits_cite_rules_that_check_out(self):
        kept, dropped = self.a.exploits()
        self.assertGreaterEqual(len(kept), 5)
        self.assertTrue(all(ok for _, _, _, ok in kept), [i for i, _, _, ok in kept if not ok])
        self.assertTrue(all(rule for _, _, rule, _ in kept))
        self.assertTrue(dropped and all(reason for _, _, reason in dropped))
        by_id = {i: (t, r) for i, t, r, _ in kept}
        self.assertIn("expire = 0", by_id["X1"][1])
        self.assertIn("-0.75", by_id["X2"][1])

    def test_report_is_written_in_the_document_format(self):
        text = S.render(self.a)
        for part in ("possible", "impossible", "non évalué", "À VALIDER", "## 6. Exploits", "## 3. Guerres"):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
