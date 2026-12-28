"""Synthetic-only implementation checks."""

import numpy as np

from core import self_test
from segmentation import serial_road_groups
from destinations import signatures, metrics


def segmentation_tests():

    arcs = [
        {"source_d8_fid": r, "from_node": u, "to_node": v}
        for r, u, v in [
            (1, 1, 2),
            (1, 2, 1),
            (2, 2, 3),
            (2, 3, 2)
        ]
    ]

    classes = {1: "road", 2: "road"}

    groups, _, _ = serial_road_groups(
        arcs, classes, set(), "A"
    )

    assert groups[1] == groups[2]

    groups, _, _ = serial_road_groups(
        arcs, classes, {2}, "A"
    )

    assert groups[1] != groups[2]

    classes = {1: "road", 2: "other"}

    groups, _, _ = serial_road_groups(
        arcs, classes, set(), "A"
    )

    assert groups[1] != groups[2]

    groups, _, _ = serial_road_groups(
        arcs, classes, set(), "B"
    )

    assert groups[1] == groups[2]

    print("Synthetic serial-road grouping: PASS")


def destination_tests():

    dtype = [
        ("r", "u1"),
        ("t", "<f8"),
        ("f", "<i4")
    ]

    data = np.zeros((4, 2), dtype=dtype)

    data["r"][:] = 1
    data["t"][:] = 100
    data["f"][:] = 1

    data[1, 0] = (0, 0, 0)
    data[2, 0] = (0, 0, 0)

    data[3, 0] = (1, 100, 2)

    hashes = signatures(data)

    assert hashes[1] == hashes[2]
    assert hashes[0] != hashes[3]

    population = np.array([10, 20])

    summary, weighted = metrics(
        data, hashes, "SYNTHETIC", population
    )

    assert summary["distinct_changed_outcomes"] == 2
    assert summary["changed_configs_in_repeated_classes"] == 2

    result = {
        (r["filter"], r["weighting"]): r
        for r in weighted
    }

    assert abs(
        result[
            ("ALL", "PHYSICAL_CONFIGURATION")
        ]["mean_newly_disconnected_population"] - 20/3
    ) < 1e-9

    assert result[
        ("ALL", "DISTINCT_OUTCOME")
    ]["mean_newly_disconnected_population"] == 5

    print("Synthetic destination signatures and weighting: PASS")


if __name__ == "__main__":

    self_test()
    segmentation_tests()
    destination_tests()

    print("ALL OUTCOME EQUIVALENCE SYNTHETIC TESTS: PASS")
