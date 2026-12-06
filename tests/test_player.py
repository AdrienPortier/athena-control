"""The player's heuristic differs from the AI only in the choices it makes."""
import unittest

from hoi.ai import AI
from hoi.engine import Engine
from hoi.player import Player
from hoi.setup import new_world


class Heuristic(unittest.TestCase):
    def test_growth_is_taken_first_and_the_rest_stays_the_ai(self):
        w = new_world()
        ai = AI(w)
        player = Player(ai)
        Engine(w, ai, {"GER": player}).start()
        germany = w.countries["GER"]
        self.assertEqual(player.choose_focus(germany), "GER_prioritize_economic_growth")
        self.assertEqual(player.choose_training.__func__, AI.choose_training)
        self.assertTrue(player.ai_wars)

    def test_unknown_choice_is_refused(self):
        with self.assertRaises(ValueError):
            Player(None, dict(economie="growth"))


if __name__ == "__main__":
    unittest.main()
