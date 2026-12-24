import sys
import unittest
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parents[2]

if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from S1_SINGLE_ROAD_DISRUPTION.scripts.s1_inventory import (
    build_inventory,
    validate_inventory,
)


class TestS1Inventory(unittest.TestCase):

    def test_groups_multiple_arcs_by_physical_road(self):

        arcs = [
            {"source_d8_fid": 10, "direction": "FORWARD"},
            {"source_d8_fid": 10, "direction": "REVERSE"},
            {"source_d8_fid": 20, "direction": "FORWARD"},
        ]

        inventory = build_inventory(arcs)

        self.assertEqual(len(inventory), 2)

        first = inventory[0]

        self.assertEqual(first["source_d8_fid"], 10)
        self.assertEqual(first["arc_count"], 2)
        self.assertEqual(first["forward_arc_count"], 1)
        self.assertEqual(first["reverse_arc_count"], 1)

    def test_preserves_single_direction_roads(self):

        arcs = [
            {"source_d8_fid": 10, "direction": "FORWARD"},
            {"source_d8_fid": 20, "direction": "REVERSE"},
        ]

        inventory = build_inventory(arcs)

        self.assertEqual(len(inventory), 2)

        self.assertEqual(inventory[0]["arc_count"], 1)
        self.assertEqual(inventory[1]["arc_count"], 1)

    def test_counts_unexpected_direction_values(self):

        arcs = [
            {"source_d8_fid": 10, "direction": "FORWARD"},
            {"source_d8_fid": 10, "direction": "UNKNOWN"},
        ]

        inventory = build_inventory(arcs)

        self.assertEqual(
            inventory[0]["other_direction_arc_count"],
            1
        )

    def test_null_road_id_is_rejected(self):

        arcs = [
            {"source_d8_fid": None, "direction": "FORWARD"},
        ]

        with self.assertRaises(ValueError):
            build_inventory(arcs)

    def test_inventory_conservation(self):

        arcs = [
            {"source_d8_fid": 10, "direction": "FORWARD"},
            {"source_d8_fid": 10, "direction": "REVERSE"},
            {"source_d8_fid": 20, "direction": "FORWARD"},
        ]

        inventory = build_inventory(arcs)

        result = validate_inventory(
            inventory,
            expected_roads=2,
            expected_arcs=3,
        )

        self.assertTrue(result["valid"])
        self.assertEqual(result["physical_road_count"], 2)
        self.assertEqual(result["directed_arc_count"], 3)

    def test_wrong_road_count_is_rejected(self):

        arcs = [
            {"source_d8_fid": 10, "direction": "FORWARD"},
        ]

        inventory = build_inventory(arcs)

        with self.assertRaises(ValueError):
            validate_inventory(
                inventory,
                expected_roads=2,
                expected_arcs=1,
            )

    def test_wrong_arc_count_is_rejected(self):

        arcs = [
            {"source_d8_fid": 10, "direction": "FORWARD"},
        ]

        inventory = build_inventory(arcs)

        with self.assertRaises(ValueError):
            validate_inventory(
                inventory,
                expected_roads=1,
                expected_arcs=2,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
