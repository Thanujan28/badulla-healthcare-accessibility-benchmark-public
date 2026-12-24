
import unittest
from random import Random

from engine.s2c_selection import (
    Road,
    create_selection_order,
    pareto_layers,
    select_nested_severities,
)


def reference_pareto_layers(roads):
    """
    Simple O(n^2) reference implementation.
    Used only for small correctness tests.
    """

    remaining = list(roads)
    result = {}
    layer_number = 1

    def dominates(a, b):
        return (
            all(
                x >= y
                for x, y in zip(a.objectives, b.objectives)
            )
            and
            any(
                x > y
                for x, y in zip(a.objectives, b.objectives)
            )
        )

    while remaining:
        front = []

        for candidate in remaining:
            dominated = any(
                dominates(other, candidate)
                for other in remaining
                if other.road_id != candidate.road_id
            )

            if not dominated:
                front.append(candidate)

        if not front:
            raise RuntimeError("Reference Pareto sorting failed.")

        for road in front:
            result[road.road_id] = layer_number

        front_ids = {
            road.road_id for road in front
        }

        remaining = [
            road
            for road in remaining
            if road.road_id not in front_ids
        ]

        layer_number += 1

    return result


class TestS2CSelection(unittest.TestCase):

    def test_optimized_matches_reference(self):
        rng = Random(20261204)

        for dataset_number in range(20):
            roads = []

            for road_id in range(1, 81):
                roads.append(
                    Road(
                        road_id=road_id,
                        length_m=rng.uniform(5, 1500),
                        unreachable=rng.randrange(0, 30),
                        loss15=rng.randrange(0, 50),
                        added_person_minutes=rng.randrange(0, 100),
                    )
                )

            expected = reference_pareto_layers(roads)
            actual = pareto_layers(roads)

            self.assertEqual(
                actual,
                expected,
                msg=f"Mismatch in dataset {dataset_number}",
            )

    def test_duplicate_objective_vectors(self):
        roads = [
            Road(1, 100, 10, 20, 30),
            Road(2, 110, 10, 20, 30),
            Road(3, 120, 9, 19, 29),
            Road(4, 130, 8, 18, 28),
        ]

        layers = pareto_layers(roads)

        # Exact objective duplicates share a layer.
        self.assertEqual(layers[1], layers[2])

        # Road 3 is dominated by roads 1 and 2.
        self.assertGreater(layers[3], layers[1])

        # Road 4 is dominated by road 3.
        self.assertGreater(layers[4], layers[3])

    def test_full_inventory_scale(self):
        """
        Scalability smoke test using 16,626 synthetic roads.
        Does not read or modify the real S1 inventory.
        """

        rng = Random(20261204)

        roads = [
            Road(
                road_id=road_id,
                length_m=rng.uniform(5, 2000),
                unreachable=rng.randrange(0, 10000),
                loss15=rng.randrange(0, 20000),
                added_person_minutes=rng.randrange(0, 500000),
            )
            for road_id in range(1, 16627)
        ]

        layers = pareto_layers(roads)

        self.assertEqual(len(layers), 16626)
        self.assertEqual(
            set(layers),
            set(range(1, 16627)),
        )

        self.assertTrue(
            all(layer >= 1 for layer in layers.values())
        )

    def test_same_seed_is_reproducible(self):
        rng = Random(12345)

        roads = [
            Road(
                road_id=i,
                length_m=rng.uniform(10, 100),
                unreachable=rng.randrange(0, 100),
                loss15=rng.randrange(0, 100),
                added_person_minutes=rng.randrange(0, 1000),
            )
            for i in range(1, 201)
        ]

        first = create_selection_order(roads, seed=77)
        second = create_selection_order(roads, seed=77)

        first_ids = [
            item.road.road_id for item in first
        ]

        second_ids = [
            item.road.road_id for item in second
        ]

        self.assertEqual(first_ids, second_ids)

    def test_different_seeds_can_create_different_selections(self):
        """
        Equal objective vectors create one large tie group.
        Different seeds should produce different nested selections.

        This tests randomization mechanics, not real-inventory diversity.
        """

        roads = [
            Road(
                road_id=i,
                length_m=10.0,
                unreachable=100,
                loss15=200,
                added_person_minutes=300,
            )
            for i in range(1, 301)
        ]

        selections = set()

        for seed in range(30):
            order = create_selection_order(roads, seed=seed)

            selected = select_nested_severities(order)

            selections.add(
                tuple(selected[20]["road_ids"])
            )

        self.assertGreater(
            len(selections),
            1,
            "Different seeds produced identical 20% selections.",
        )

    def test_nested_severity(self):
        roads = [
            Road(
                road_id=i,
                length_m=10.0,
                unreachable=i,
                loss15=i * 2,
                added_person_minutes=i * 3,
            )
            for i in range(1, 101)
        ]

        order = create_selection_order(roads, seed=42)
        selections = select_nested_severities(order)

        levels = [1, 2.5, 5, 10, 20]

        for previous, current in zip(levels, levels[1:]):
            previous_ids = set(
                selections[previous]["road_ids"]
            )

            current_ids = set(
                selections[current]["road_ids"]
            )

            self.assertTrue(
                previous_ids.issubset(current_ids)
            )

        for level in levels:
            ids = selections[level]["road_ids"]

            self.assertGreaterEqual(len(ids), 2)
            self.assertEqual(len(ids), len(set(ids)))

    def test_invalid_duplicate_ids(self):
        roads = [
            Road(1, 100, 10, 20, 30),
            Road(1, 200, 20, 30, 40),
        ]

        with self.assertRaises(ValueError):
            pareto_layers(roads)


    def test_pareto_layer_priority_is_preserved(self):
        roads = [
            Road(1, 100, 100, 100, 100),
            Road(2, 100, 90, 90, 90),
            Road(3, 100, 80, 80, 80),
            Road(4, 100, 70, 70, 70),
            Road(5, 100, 60, 60, 60),
        ]

        order = create_selection_order(roads, seed=42)

        layers = [
            item.pareto_layer for item in order
        ]

        self.assertEqual(layers, sorted(layers))

    def test_strict_pareto_chain_seed_invariant(self):
        roads = [
            Road(
                road_id=i,
                length_m=10.0,
                unreachable=1000 - i,
                loss15=2000 - i * 2,
                added_person_minutes=3000 - i * 3,
            )
            for i in range(1, 301)
        ]

        first = create_selection_order(roads, seed=101)
        second = create_selection_order(roads, seed=202)

        first_ids = [
            item.road.road_id for item in first
        ]

        second_ids = [
            item.road.road_id for item in second
        ]

        self.assertEqual(first_ids, second_ids)

        for order in (first, second):
            layers = [
                item.pareto_layer for item in order
            ]

            self.assertEqual(
                layers,
                sorted(layers),
            )



    def test_realistic_front_randomization_mechanics(self):
        roads = [
            Road(
                road_id=i,
                length_m=10.0,
                unreachable=1000 - i,
                loss15=2000 + i * 2,
                added_person_minutes=3000 - i * 3,
            )
            for i in range(1, 301)
        ]

        first = create_selection_order(roads, seed=101)
        second = create_selection_order(roads, seed=202)

        first_ids = [
            item.road.road_id for item in first
        ]

        second_ids = [
            item.road.road_id for item in second
        ]

        self.assertNotEqual(first_ids, second_ids)

        for order in (first, second):
            layers = [
                item.pareto_layer for item in order
            ]

            self.assertEqual(
                layers,
                sorted(layers),
            )



if __name__ == "__main__":
    unittest.main()


