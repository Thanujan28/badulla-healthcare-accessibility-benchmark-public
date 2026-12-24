
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from math import inf, isfinite
from random import Random
from typing import Sequence


@dataclass(frozen=True)
class Road:
    road_id: int
    length_m: float
    unreachable: float
    loss15: float
    added_person_minutes: float

    @property
    def objectives(self):
        return (
            self.unreachable,
            self.loss15,
            self.added_person_minutes,
        )


@dataclass(frozen=True)
class RankedRoad:
    road: Road
    pareto_layer: int
    crowding_distance: float


def validate_roads(roads: Sequence[Road]) -> None:
    if not roads:
        raise ValueError("No roads supplied.")

    ids = [road.road_id for road in roads]

    if any(not isinstance(road_id, int) for road_id in ids):
        raise ValueError("Road IDs must be integers.")

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate road IDs.")

    for road in roads:
        if not isfinite(road.length_m) or road.length_m <= 0:
            raise ValueError(
                f"Invalid length for road {road.road_id}"
            )

        for value in road.objectives:
            if not isfinite(value) or value < 0:
                raise ValueError(
                    f"Invalid impact value for road {road.road_id}"
                )


class Fenwick2DMax:
    """
    Offline-compressed 2D Fenwick tree.

    Supports:
      - Point update with maximum value.
      - Prefix maximum query.

    Coordinates are 1-based integer ranks.
    """

    def __init__(self, points: Sequence[tuple[int, int]]):
        if not points:
            raise ValueError("Fenwick tree requires points.")

        self.size = max(x for x, _ in points)

        self.coordinates = [
            [] for _ in range(self.size + 1)
        ]

        for x, y in points:
            i = x

            while i <= self.size:
                self.coordinates[i].append(y)
                i += i & -i

        self.trees = [
            [] for _ in range(self.size + 1)
        ]

        for i in range(1, self.size + 1):
            values = sorted(set(self.coordinates[i]))

            self.coordinates[i] = values
            self.trees[i] = [0] * (len(values) + 1)

    def update(self, x: int, y: int, value: int) -> None:
        i = x

        while i <= self.size:
            values = self.coordinates[i]
            position = bisect_left(values, y) + 1
            tree = self.trees[i]

            # Update every relevant inner Fenwick cell.
            while position < len(tree):
                if value > tree[position]:
                    tree[position] = value

                position += position & -position

            i += i & -i

    def query(self, x: int, y: int) -> int:
        result = 0
        i = x

        while i > 0:
            values = self.coordinates[i]
            position = bisect_right(values, y)
            tree = self.trees[i]

            while position > 0:
                if tree[position] > result:
                    result = tree[position]

                position -= position & -position

            i -= i & -i

        return result


def pareto_layers(roads: Sequence[Road]) -> dict[int, int]:
    """
    Calculate Pareto layers for three maximization objectives.

    A road dominates another road when it is:
      - At least as high on all three objectives.
      - Strictly higher on at least one objective.

    Exact duplicate objective vectors receive the same layer.

    Expected complexity: O(n log^2 n).
    """

    validate_roads(roads)

    y_values = sorted(
        {road.loss15 for road in roads},
        reverse=True,
    )

    z_values = sorted(
        {road.added_person_minutes for road in roads},
        reverse=True,
    )

    y_rank = {
        value: index + 1
        for index, value in enumerate(y_values)
    }

    z_rank = {
        value: index + 1
        for index, value in enumerate(z_values)
    }

    points = [
        (
            y_rank[road.loss15],
            z_rank[road.added_person_minutes],
        )
        for road in roads
    ]

    tree = Fenwick2DMax(points)

    ordered = sorted(
        roads,
        key=lambda road: (
            -road.unreachable,
            -road.loss15,
            -road.added_person_minutes,
            road.road_id,
        ),
    )

    layers: dict[int, int] = {}

    index = 0

    while index < len(ordered):
        road = ordered[index]
        objective_vector = road.objectives

        # Group exact objective duplicates.
        end = index + 1

        while (
            end < len(ordered)
            and ordered[end].objectives == objective_vector
        ):
            end += 1

        x = y_rank[road.loss15]
        y = z_rank[road.added_person_minutes]

        # Query before updating so exact duplicates do not
        # incorrectly dominate one another.
        layer = tree.query(x, y) + 1

        for duplicate in ordered[index:end]:
            layers[duplicate.road_id] = layer

        tree.update(x, y, layer)

        index = end

    return layers


def crowding_distances(
    front: Sequence[Road],
) -> dict[int, float]:

    distances = {
        road.road_id: 0.0
        for road in front
    }

    if len(front) <= 2:
        return {
            road.road_id: inf
            for road in front
        }

    for objective_index in range(3):
        ordered = sorted(
            front,
            key=lambda road: (
                road.objectives[objective_index],
                road.road_id,
            ),
        )

        minimum = ordered[0].objectives[objective_index]
        maximum = ordered[-1].objectives[objective_index]

        if maximum == minimum:
            continue

        distances[ordered[0].road_id] = inf
        distances[ordered[-1].road_id] = inf

        for i in range(1, len(ordered) - 1):
            road_id = ordered[i].road_id

            if distances[road_id] == inf:
                continue

            previous_value = (
                ordered[i - 1].objectives[objective_index]
            )

            next_value = (
                ordered[i + 1].objectives[objective_index]
            )

            distances[road_id] += (
                next_value - previous_value
            ) / (maximum - minimum)

    return distances


def build_ranked_roads(
    roads: Sequence[Road],
) -> list[RankedRoad]:

    layers = pareto_layers(roads)

    grouped: dict[int, list[Road]] = {}

    for road in roads:
        layer = layers[road.road_id]
        grouped.setdefault(layer, []).append(road)

    result = []

    for layer in sorted(grouped):
        front = grouped[layer]
        distances = crowding_distances(front)

        for road in front:
            result.append(
                RankedRoad(
                    road=road,
                    pareto_layer=layer,
                    crowding_distance=distances[road.road_id],
                )
            )

    return result



def create_selection_order(
    roads: Sequence[Road],
    seed: int,
    crowding_bands: int = 4,
) -> list[RankedRoad]:
    """
    Create a reproducible selection order.

    Rules:
      1. Strict Pareto-layer priority.
      2. Higher crowding-distance bands have higher priority.
      3. Randomized ordering within each crowding band.
      4. Randomization is controlled by the supplied seed.

    Equal crowding distances are never split across bands.
    """

    if crowding_bands < 1:
        raise ValueError("crowding_bands must be at least 1.")

    ranked = build_ranked_roads(roads)

    grouped: dict[int, list[RankedRoad]] = {}

    for item in ranked:
        grouped.setdefault(item.pareto_layer, []).append(item)

    rng = Random(seed)
    result = []

    for layer in sorted(grouped):
        front = grouped[layer]

        # Group equal crowding distances together.
        distance_groups: dict[float, list[RankedRoad]] = {}

        for item in front:
            distance_groups.setdefault(
                item.crowding_distance, []
            ).append(item)

        # Process crowding distances from highest to lowest.
        ordered_groups = sorted(
            distance_groups.items(),
            key=lambda pair: pair[0],
            reverse=True,
        )

        # Assign whole equal-distance groups to approximate
        # quantile bands. Never split an equal-distance group.
        bands: list[list[RankedRoad]] = [
            [] for _ in range(crowding_bands)
        ]

        total = len(front)
        cumulative = 0

        for _, tied in ordered_groups:
            midpoint = cumulative + len(tied) / 2
            band_index = min(
                crowding_bands - 1,
                int(midpoint / total * crowding_bands),
            )

            bands[band_index].extend(tied)
            cumulative += len(tied)

        # Higher crowding bands retain priority.
        # Randomize only within each band.
        for band in bands:
            band.sort(
                key=lambda item: item.road.road_id
            )

            rng.shuffle(band)
            result.extend(band)

    return result


def select_nested_severities(
    ordered_roads: Sequence[RankedRoad],
    severity_levels=(1, 2.5, 5, 10, 20),
    minimum_roads=2,
):
    if not ordered_roads:
        raise ValueError("Empty selection order.")

    if minimum_roads < 2:
        raise ValueError("At least two roads required.")

    levels = list(severity_levels)

    if not levels:
        raise ValueError("No severity levels supplied.")

    if levels != sorted(set(levels)):
        raise ValueError(
            "Severity levels must be unique and ascending."
        )

    if any(
        not isfinite(level) or level <= 0 or level > 100
        for level in levels
    ):
        raise ValueError("Invalid severity percentage.")

    road_ids = [
        item.road.road_id
        for item in ordered_roads
    ]

    if len(road_ids) != len(set(road_ids)):
        raise ValueError("Duplicate road IDs in selection order.")

    total_length = sum(
        item.road.length_m
        for item in ordered_roads
    )

    if not isfinite(total_length) or total_length <= 0:
        raise ValueError("Invalid total road length.")

    results = {}

    cumulative_length = 0.0
    selected_count = 0
    level_index = 0

    for item in ordered_roads:
        cumulative_length += item.road.length_m
        selected_count += 1

        while level_index < len(levels):
            severity = levels[level_index]

            target = total_length * severity / 100.0

            if (
                cumulative_length < target
                or selected_count < minimum_roads
            ):
                break

            selected = ordered_roads[:selected_count]

            results[severity] = {
                "road_ids": [
                    selected_item.road.road_id
                    for selected_item in selected
                ],
                "selected_road_count": selected_count,
                "selected_length_m": cumulative_length,
                "target_length_m": target,
                "achieved_percentage": (
                    cumulative_length / total_length * 100.0
                ),
                "overshoot_m": cumulative_length - target,
            }

            level_index += 1

    if level_index != len(levels):
        raise RuntimeError(
            "Not all severity targets were reached."
        )

    return results
