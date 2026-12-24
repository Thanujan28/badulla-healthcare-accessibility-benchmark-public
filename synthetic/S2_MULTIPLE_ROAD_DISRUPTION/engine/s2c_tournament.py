from __future__ import annotations

from random import Random
from typing import Sequence

from engine.s2c_selection import (
    RankedRoad,
    Road,
    build_ranked_roads,
    validate_roads,
)


def create_tournament_order_from_ranked(
    ranked_roads: Sequence[RankedRoad],
    seed: int,
    candidate_layer_window: int = 20,
    tournament_size: int = 4,
) -> list[RankedRoad]:
    """
    Build one seeded road order using stochastic Pareto tournaments.

    At each step:
      1. Find the best currently non-empty Pareto layers.
      2. Form a candidate pool from the first N non-empty layers.
      3. Draw up to tournament_size roads without replacement.
      4. Select the candidate with the best (lowest) Pareto layer;
         break that comparison using higher crowding distance.
      5. Randomly break exact ranking ties and remove the winner.

    The layer window is measured in distinct non-empty layers, not
    numeric layer IDs. The window advances as layers are exhausted.
    The same seed and inputs always produce the same order.

    This deliberately relaxes strict global layer priority. It does not
    replace the reference selector in s2c_selection.py.
    """
    if candidate_layer_window < 1:
        raise ValueError("candidate_layer_window must be at least 1.")
    if tournament_size < 2:
        raise ValueError("tournament_size must be at least 2.")
    if not ranked_roads:
        raise ValueError("No ranked roads supplied.")

    ids = [item.road.road_id for item in ranked_roads]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate road IDs in ranked roads.")

    remaining = list(ranked_roads)
    rng = Random(seed)
    ordered: list[RankedRoad] = []

    while remaining:
        layers = sorted({item.pareto_layer for item in remaining})
        active_layers = set(layers[:candidate_layer_window])
        pool = [
            item for item in remaining
            if item.pareto_layer in active_layers
        ]

        draw_size = min(tournament_size, len(pool))
        candidates = rng.sample(pool, draw_size)

        best_layer = min(item.pareto_layer for item in candidates)
        layer_candidates = [
            item for item in candidates
            if item.pareto_layer == best_layer
        ]
        best_crowding = max(
            item.crowding_distance for item in layer_candidates
        )
        finalists = [
            item for item in layer_candidates
            if item.crowding_distance == best_crowding
        ]
        winner = rng.choice(finalists)

        ordered.append(winner)
        remaining.remove(winner)

    return ordered


def create_tournament_order(
    roads: Sequence[Road],
    seed: int,
    candidate_layer_window: int = 20,
    tournament_size: int = 4,
    ranked_roads: Sequence[RankedRoad] | None = None,
) -> list[RankedRoad]:
    """Convenience wrapper; pass precomputed ranked_roads for batch runs."""
    validate_roads(roads)
    ranked = (
        list(ranked_roads)
        if ranked_roads is not None
        else build_ranked_roads(roads)
    )
    if len(ranked) != len(roads):
        raise ValueError("Ranked-road count does not match road inventory.")
    return create_tournament_order_from_ranked(
        ranked,
        seed=seed,
        candidate_layer_window=candidate_layer_window,
        tournament_size=tournament_size,
    )
