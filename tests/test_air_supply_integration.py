"""Air supply integration in Theatre.supply_all: range, fuel, local relief, no double counting."""
import unittest

from hoi import war
from hoi.setup import new_world


class AirSupplyIntegration(unittest.TestCase):
    def test_air_supply_relieves_in_range_shortfall_without_reusing_planes(self):
        w = new_world()
        th = war.Theatre(w)
        ger = w.countries["GER"]
        ger.fuel = 10000.0
        # Pick a GER-controlled province with an air base and place two hungry divisions there and nearby
        bases = th.air.bases("GER")
        self.assertTrue(bases)
        base_prov = bases[0][0]
        # Force an isolated pocket / zero land supply by removing capitals/ports temporarily on a copy or calling deliver_supply
        deficits = {base_prov: 4.0}
        ger.air["transport_plane_equipment"] = 200.0  # 200 * 0.01 = 2.0 supply capacity

        delivered = th.air.deliver_supply("GER", deficits, th.geo)
        self.assertAlmostEqual(delivered.get(base_prov, 0.0), 2.0, delta=1e-6)
        self.assertLess(ger.fuel, 10000.0)
        self.assertGreater(th.air.fuel_used["GER"], 0.0)
        self.assertAlmostEqual(th.air.air_supplied["GER"], 2.0, delta=1e-6)

        # Out-of-range province gets nothing
        far_prov = next(p for p in th.geo.centre
                        if ((th.geo.centre[p][0] - th.geo.centre[base_prov][0]) ** 2
                            + (th.geo.centre[p][1] - th.geo.centre[base_prov][1]) ** 2) ** 0.5
                        * th.geo.km_per_pixel > 5000.0)
        self.assertEqual(th.air.deliver_supply("GER", {far_prov: 5.0}, th.geo), {})

    def test_supply_all_applies_air_supply_and_preserves_fuel_accounting(self):
        w = new_world()
        th = war.Theatre(w)
        th._control_map()
        ger = w.countries["GER"]
        ger.fuel = 10000.0
        ger.air["transport_plane_equipment"] = 500.0
        w.add_war("GER", "POL")
        bases = th.air.bases("GER")
        base_prov = bases[0][0]
        # Find an isolated GER province or overload one province so land supply < 1.0
        for _ in range(40):
            ger.divisions.append(dict(ger.divisions[0], province=base_prov, held=dict(ger.divisions[0]["held"])))
        where = {base_prov: [("GER", d) for d in ger.divisions if d["province"] == base_prov]}
        group = th.coalition("GER")
        ger.air["transport_plane_equipment"] = 0.0
        th.supply_all({"GER": {"POL"}}, where)
        without_air = th.ratios[(group, base_prov)]
        self.assertLess(without_air, 1.0)

        ger.air["transport_plane_equipment"] = 500.0
        th.supply_all({"GER": {"POL"}}, where)
        with_air = th.ratios[(group, base_prov)]
        self.assertGreater(with_air, without_air)
        # Verify AirWar.day keeps supply_fuel_used rather than wiping it before fuel.daily
        self.assertGreater(th.air.supply_fuel_used.get("GER", 0.0), 0.0)
        th.air.day({"GER": {"POL"}}, th.borders(), where)
        self.assertGreater(th.air.fuel_used.get("GER", 0.0), 0.0)
        self.assertEqual(th.air.supply_fuel_used, {})


if __name__ == "__main__":
    unittest.main()
