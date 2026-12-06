"""CLI and rendering entry points preserve policy provenance without running a world."""
import contextlib
import datetime as dt
import io
import unittest
from unittest import mock

from hoi import animate, dashboard, plots


END = dt.date(1943, 12, 31)
POLICY = "output/optimisation_non_historical.json"
INFO = dict(kind="searched_candidate", mode="non_historical")


class RouteStopped(Exception):
    pass


class PolicyEntrypoints(unittest.TestCase):
    def test_all_clis_forward_non_historical_policy(self):
        for module in (plots, animate, dashboard):
            with self.subTest(module=module.__name__), mock.patch.object(module, "main") as main:
                module.cli(["1943-12-31", "7", "--mode", "non_historical", "--policy", POLICY])
                self.assertEqual(main.call_args.kwargs, dict(historical=False, policy_path=POLICY))
                self.assertEqual(main.call_args.args[:2], (END, 7))

    def test_baseline_remains_explicit_and_excludes_policy(self):
        for module in (plots, animate, dashboard):
            with self.subTest(module=module.__name__), mock.patch.object(module, "main") as main:
                module.cli(["--baseline", "--mode", "non_historical"])
                self.assertEqual(main.call_args.kwargs, dict(historical=False, policy_path=None))
                self.assertIs(main.call_args.args[-1], True)
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    module.cli(["--baseline", "--policy", POLICY])

    def test_front_and_both_redraw_spellings_are_preserved(self):
        with mock.patch.object(animate, "main") as main:
            animate.cli(["1943-12-31", "7", "front", "--baseline"])
            self.assertEqual(main.call_args.args, (END, 7, "front", True))
        for tail in (["draw"], ["--draw"]):
            with mock.patch.object(dashboard, "main") as main:
                dashboard.cli(["1943-12-31", "7", *tail, "--mode", "non_historical"])
                self.assertEqual(main.call_args.args, (END, 7, True, False))
                self.assertIs(main.call_args.kwargs["historical"], False)
        with mock.patch.object(dashboard, "main") as main:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                dashboard.cli(["--draw", "--policy", POLICY])
            main.assert_not_called()

    def test_default_cli_never_silently_selects_baseline(self):
        for module in (plots, animate, dashboard):
            with self.subTest(module=module.__name__), mock.patch.object(module, "main") as main:
                module.cli([])
                self.assertIs(main.call_args.args[-1], False)
                self.assertEqual(main.call_args.kwargs, dict(historical=True, policy_path=None))

    def test_plots_main_routes_policy_and_separates_mode_outputs(self):
        follow = mock.MagicMock()
        follow.run.return_value = follow
        follow.w.journal.rows = []
        with mock.patch.object(plots, "Follow", return_value=follow) as create, contextlib.redirect_stdout(io.StringIO()):
            plots.main(END, 7, historical=False, policy_path=POLICY)
        create.assert_called_once_with(7, historical=False, baseline=False, policy_path=POLICY)
        self.assertTrue(follow.curves.call_args.args[0].endswith("suivi_courbes_7_non_historical.png"))
        self.assertTrue(follow.front_maps.call_args.args[0].endswith("suivi_cartes_7_non_historical.png"))

    def test_animate_routes_policy_and_supplies_provenance_to_frames(self):
        follow = mock.MagicMock()
        follow.policy_info = INFO
        follow.w.factions = {}
        follow.w.journal.rows = []
        painter = mock.MagicMock()
        painter.names = {}
        frame = painter.frame.return_value
        frame.quantize.return_value = frame
        frames = [(END, {}, {}, ({}, {}, []))]
        with mock.patch.object(animate, "Follow", return_value=follow) as create, \
             mock.patch.object(animate, "record", return_value=frames), \
             mock.patch.object(animate, "Painter", return_value=painter), \
             mock.patch.object(animate, "video", return_value=None), \
             mock.patch.object(animate.os.path, "getsize", return_value=100), \
             contextlib.redirect_stdout(io.StringIO()):
            path = animate.main(END, 7, "front", historical=False, policy_path=POLICY)
        create.assert_called_once_with(7, historical=False, baseline=False, policy_path=POLICY)
        self.assertEqual(painter.frame.call_args.kwargs["policy_info"], INFO)
        self.assertTrue(path.endswith("front_7_non_historical.gif"))

    def test_dashboard_main_and_record_forward_mode_and_policy(self):
        data = dict(frames=[], events=[])
        with mock.patch.object(dashboard, "record", return_value=data) as record, \
             mock.patch.object(dashboard, "video", return_value="mock.mp4"), \
             mock.patch.object(dashboard.os.path, "getsize", return_value=100), \
             contextlib.redirect_stdout(io.StringIO()):
            dashboard.main(END, 7, historical=False, policy_path=POLICY)
        self.assertEqual(record.call_args.kwargs, dict(baseline=False, historical=False, policy_path=POLICY))
        self.assertTrue(record.call_args.args[2].endswith("tableau_7_non_historical.pickle"))
        with mock.patch.object(dashboard, "Follow", side_effect=RouteStopped) as create:
            with self.assertRaises(RouteStopped):
                dashboard.record(END, 7, "unused", historical=False, policy_path=POLICY)
        create.assert_called_once_with(7, historical=False, baseline=False, policy_path=POLICY)

    def test_main_rejects_policy_baseline_conflicts_before_a_world(self):
        for module in (plots, animate, dashboard):
            with self.subTest(module=module.__name__), mock.patch.object(module, "Follow") as create:
                with self.assertRaises(ValueError):
                    module.main(END, 7, baseline=True, policy_path=POLICY)
                create.assert_not_called()

    def test_redraw_checks_saved_mode_and_baseline_without_recalculating(self):
        data = dict(frames=[], events=[], policy=INFO)
        with mock.patch("builtins.open", mock.mock_open(read_data=b"")), \
             mock.patch.object(dashboard.pickle, "load", return_value=data), \
             mock.patch.object(dashboard, "record") as record, \
             mock.patch.object(dashboard, "video", return_value="mock.mp4") as video, \
             mock.patch.object(dashboard.os.path, "getsize", return_value=100), \
             contextlib.redirect_stdout(io.StringIO()):
            dashboard.main(END, 7, draw=True, historical=False)
            record.assert_not_called()
            video.assert_called_once()
            with self.assertRaises(ValueError):
                dashboard.main(END, 7, draw=True, historical=True)
            with self.assertRaises(ValueError):
                dashboard.main(END, 7, draw=True, historical=False, baseline=True)
            with self.assertRaises(ValueError):
                dashboard.main(END, 7, draw=True, policy_path=POLICY)

    def test_captions_identify_candidate_baseline_mode_and_uncertainty(self):
        candidate = plots.policy_caption(INFO)
        self.assertIn("Candidate", candidate)
        self.assertIn("non certifiée", candidate)
        self.assertIn("IA non historique", candidate)
        baseline = plots.policy_caption(dict(kind="heuristic_baseline", mode="historical"))
        self.assertIn("non optimisé", baseline)
        self.assertIn("IA historique", baseline)
        self.assertIn("politique non vérifiée", plots.policy_caption(None))


if __name__ == "__main__":
    unittest.main()
