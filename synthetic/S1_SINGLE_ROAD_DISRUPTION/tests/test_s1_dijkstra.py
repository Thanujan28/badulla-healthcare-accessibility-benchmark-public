import unittest

from S1_SINGLE_ROAD_DISRUPTION.scripts.s1_dijkstra import (
    build_tagged_reverse_adjacency,
    run_single_road_dijkstra,
)


class TestS1Dijkstra(unittest.TestCase):

    def setUp(self):
        self.arcs = [
            {"from_node": 1, "to_node": 2, "travel_time_sec": 10.0, "source_d8_fid": 1},
            {"from_node": 1, "to_node": 3, "travel_time_sec": 4.0, "source_d8_fid": 2},
            {"from_node": 3, "to_node": 2, "travel_time_sec": 3.0, "source_d8_fid": 3},
            {"from_node": 4, "to_node": 2, "travel_time_sec": 2.0, "source_d8_fid": 4},
        ]

        self.nodes = {1, 2, 3, 4, 5, 6}
        self.facility_ids = {"A", "B"}
        self.facility_mapping = {"A": 2, "B": 5}

        self.reverse_adj = build_tagged_reverse_adjacency(
            self.arcs,
            self.nodes
        )

    def test_baseline_shortest_path(self):
        result = run_single_road_dijkstra(
            self.reverse_adj,
            self.facility_ids,
            self.facility_mapping
        )
        self.assertAlmostEqual(result["distances"][1], 7.0)

    def test_disrupted_road_is_excluded(self):
        result = run_single_road_dijkstra(
            self.reverse_adj,
            self.facility_ids,
            self.facility_mapping,
            disrupted_road_id=1
        )

        # Road 1 is the direct 1 -> 2 connection.
        # Its removal must not leave that direct connection available.
        # The alternative route through nodes 3 and 2 takes 7 seconds.
        self.assertAlmostEqual(result["distances"][1], 7.0)

        # Removing road 2 instead should force the direct 10-second route.
        direct_route = run_single_road_dijkstra(
            self.reverse_adj,
            self.facility_ids,
            self.facility_mapping,
            disrupted_road_id=2
        )

        self.assertAlmostEqual(direct_route["distances"][1], 10.0)

    def test_removing_alternative_road_changes_accessibility(self):
        result = run_single_road_dijkstra(
            self.reverse_adj,
            self.facility_ids,
            self.facility_mapping,
            disrupted_road_id=2
        )
        self.assertAlmostEqual(result["distances"][1], 10.0)

    def test_unreachable_node_remains_unreachable(self):
        result = run_single_road_dijkstra(
            self.reverse_adj,
            self.facility_ids,
            self.facility_mapping
        )
        self.assertNotIn(6, result["distances"])

    def test_unknown_disruption_id_has_no_effect(self):
        baseline = run_single_road_dijkstra(
            self.reverse_adj,
            self.facility_ids,
            self.facility_mapping
        )
        result = run_single_road_dijkstra(
            self.reverse_adj,
            self.facility_ids,
            self.facility_mapping,
            disrupted_road_id=999
        )
        self.assertEqual(baseline["distances"], result["distances"])
        self.assertEqual(
            baseline["nearest_facility"],
            result["nearest_facility"]
        )

    def test_null_physical_road_id_is_rejected(self):
        bad_arcs = [
            {
                "from_node": 1,
                "to_node": 2,
                "travel_time_sec": 1.0,
                "source_d8_fid": None
            }
        ]
        with self.assertRaises(ValueError):
            build_tagged_reverse_adjacency(bad_arcs, {1, 2})


if __name__ == "__main__":
    unittest.main(verbosity=2)
