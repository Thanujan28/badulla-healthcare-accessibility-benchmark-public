import unittest
from random import Random

from engine.s2c_selection import Road, build_ranked_roads
from engine.s2c_tournament import (
    create_tournament_order,
    create_tournament_order_from_ranked,
)


class TestS2CTournament(unittest.TestCase):

    def make_roads(self, count=500):
        rng = Random(20261204)
        return [
            Road(
                road_id=i,
                length_m=rng.uniform(10, 1500),
                unreachable=rng.randrange(0, 1000),
                loss15=rng.randrange(0, 2000),
                added_person_minutes=rng.randrange(0, 100000),
            )
            for i in range(1, count + 1)
        ]

    def test_same_seed_is_reproducible(self):
        roads = self.make_roads()
        a = create_tournament_order(roads, 123, 20, 4)
        b = create_tournament_order(roads, 123, 20, 4)
        self.assertEqual(
            [x.road.road_id for x in a],
            [x.road.road_id for x in b],
        )

    def test_different_seeds_change_order(self):
        roads = self.make_roads()
        a = create_tournament_order(roads, 101, 20, 4)
        b = create_tournament_order(roads, 202, 20, 4)
        self.assertNotEqual(
            [x.road.road_id for x in a],
            [x.road.road_id for x in b],
        )

    def test_all_roads_appear_exactly_once(self):
        roads = self.make_roads()
        order = create_tournament_order(roads, 42, 50, 8)
        ids = [x.road.road_id for x in order]
        self.assertEqual(len(ids), len(roads))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), {x.road_id for x in roads})

    def test_precomputed_ranking_matches_wrapper(self):
        roads = self.make_roads()
        ranked = build_ranked_roads(roads)
        a = create_tournament_order(
            roads, 77, 20, 4, ranked_roads=ranked
        )
        b = create_tournament_order_from_ranked(
            ranked, 77, 20, 4
        )
        self.assertEqual(
            [x.road.road_id for x in a],
            [x.road.road_id for x in b],
        )

    def test_nested_severity_prefixes(self):
        from engine.s2c_selection import select_nested_severities

        roads = self.make_roads()
        order = create_tournament_order(roads, 55, 50, 4)
        results = select_nested_severities(order)
        levels = (1, 2.5, 5, 10, 20)

        for low, high in zip(levels, levels[1:]):
            self.assertTrue(
                set(results[low]["road_ids"]).issubset(
                    results[high]["road_ids"]
                )
            )

    def test_invalid_parameters(self):
        roads = self.make_roads(20)
        with self.assertRaises(ValueError):
            create_tournament_order(roads, 1, 0, 4)
        with self.assertRaises(ValueError):
            create_tournament_order(roads, 1, 20, 1)

    def test_duplicate_ranked_ids_rejected(self):
        roads = self.make_roads(20)
        ranked = build_ranked_roads(roads)
        with self.assertRaises(ValueError):
            create_tournament_order_from_ranked(
                [ranked[0], ranked[0]], 1, 2, 2
            )


if __name__ == "__main__":
    unittest.main()
