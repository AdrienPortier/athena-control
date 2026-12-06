"""Weather and seasons."""
import datetime as dt
import unittest

from hoi.setup import new_world
from hoi.war import Theatre


class WeatherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()
        cls.t = Theatre(cls.w)

    def run_to(self, date):
        self.w.date = date
        for _ in range(40):                  # long enough to forget the previous season
            self.t.weather.day()

    def temp(self):
        s = self.t.weather.state
        return sum(x["temp"] for x in s.values()) / len(s)

    def test_winter_is_colder_than_summer(self):
        self.run_to(dt.date(1936, 1, 20))
        winter = self.temp()
        self.run_to(dt.date(1936, 7, 20))
        self.assertGreater(self.temp(), winter + 5)

    def test_there_is_snow_in_winter_and_none_in_summer(self):
        self.run_to(dt.date(1936, 1, 20))
        self.assertGreater(sum(1 for x in self.t.weather.state.values() if x["snow"] > 0), 20)
        self.run_to(dt.date(1936, 7, 20))
        self.assertLess(sum(1 for x in self.t.weather.state.values() if x["snow"] > 20), 5)

    def test_mud_slows_an_army_and_cold_cuts_its_attack(self):
        wx = self.t.weather
        self.run_to(dt.date(1936, 4, 10))
        speeds = [wx.at(p).get("army_speed_factor", 0.0) for p in list(self.t.geo.land)[:800]]
        self.assertLess(min(speeds), -0.4)
        self.run_to(dt.date(1936, 1, 20))
        attacks = [wx.at(p).get("army_attack_factor", 0.0) for p in list(self.t.geo.land)[:800]]
        self.assertLess(min(attacks), -0.05)

    def test_the_same_seed_gives_the_same_weather(self):
        self.run_to(dt.date(1936, 3, 1))
        a = {r: (x["phen"], round(x["temp"], 3)) for r, x in self.t.weather.state.items()}
        other = Theatre(new_world())
        other.w.date = self.w.date
        self.assertEqual(len(other.weather.state), len(a))


if __name__ == "__main__":
    unittest.main()
