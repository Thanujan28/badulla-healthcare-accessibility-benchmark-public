import heapq
import math


def build_tagged_reverse_adjacency(arcs, routing_nodes):
    """
    Build reverse adjacency once, retaining physical-road identity.

    Each entry:
        reverse_adj[v] = [
            (predecessor, travel_time_sec, source_d8_fid)
        ]

    Original arc:
        u -> v

    Reverse traversal:
        v -> u
    """

    routing_nodes = set(int(node) for node in routing_nodes)

    reverse_adj = {
        node_id: []
        for node_id in routing_nodes
    }

    for arc in arcs:

        u = int(arc["from_node"])
        v = int(arc["to_node"])

        weight = float(arc["travel_time_sec"])

        road_id = arc.get("source_d8_fid")

        if road_id is None:
            raise ValueError(
                "Arc has NULL source_d8_fid."
            )

        road_id = int(road_id)

        if u not in routing_nodes or v not in routing_nodes:
            raise ValueError(
                f"Arc references missing node: {u} -> {v}"
            )

        if not math.isfinite(weight) or weight < 0:
            raise ValueError(
                f"Invalid travel time: {weight}"
            )

        reverse_adj[v].append(
            (u, weight, road_id)
        )

    return reverse_adj


def run_single_road_dijkstra(
    reverse_adj,
    eligible_facility_ids,
    facility_mapping,
    disrupted_road_id=None,
    tie_tolerance_sec=1e-10,
):
    """
    Reverse multi-source Dijkstra with optional physical-road exclusion.

    All arcs belonging to disrupted_road_id are ignored.

    Returns:
        distances: node_id -> shortest travel time
        nearest_facility: node_id -> facility_uid

    Tie-breaking exactly follows the existing accessibility engine:
      - Strict improvement when candidate is more than tolerance shorter.
      - Within tolerance, lexicographically smaller facility ID wins.
    """

    if tie_tolerance_sec < 0 or not math.isfinite(tie_tolerance_sec):
        raise ValueError("Invalid tie tolerance.")

    if disrupted_road_id is not None:
        if isinstance(disrupted_road_id, bool):
            raise ValueError("Invalid disrupted road ID.")
        disrupted_road_id = int(disrupted_road_id)

    eligible_nodes = {}

    for facility_id in sorted(eligible_facility_ids):

        facility_id = str(facility_id)

        if facility_id not in facility_mapping:
            raise ValueError(
                f"Eligible facility missing from mapping: {facility_id}"
            )

        node_id = int(facility_mapping[facility_id])

        if node_id not in reverse_adj:
            raise ValueError(
                f"Eligible facility node missing from graph: "
                f"{facility_id}, node={node_id}"
            )

        if node_id in eligible_nodes:
            raise ValueError(
                "Two eligible facilities share a routing node: "
                f"{eligible_nodes[node_id]} and {facility_id}"
            )

        eligible_nodes[node_id] = facility_id

    if not eligible_nodes:
        raise ValueError("No eligible facility sources supplied.")

    distances = {}
    nearest_facility = {}
    heap = []

    for node_id, facility_id in sorted(
        eligible_nodes.items(),
        key=lambda item: item[1]
    ):

        distances[node_id] = 0.0
        nearest_facility[node_id] = facility_id

        heapq.heappush(
            heap,
            (0.0, facility_id, node_id)
        )

    settled_count = 0

    while heap:

        current_dist, current_uid, node = heapq.heappop(heap)

        known_dist = distances.get(node)
        known_uid = nearest_facility.get(node)

        if known_dist is None:
            continue

        if current_dist > known_dist + tie_tolerance_sec:
            continue

        if (
            abs(current_dist - known_dist) <= tie_tolerance_sec
            and current_uid != known_uid
        ):
            continue

        settled_count += 1

        for predecessor, weight, road_id in reverse_adj[node]:

            if (
                disrupted_road_id is not None
                and road_id == disrupted_road_id
            ):
                continue

            candidate_dist = current_dist + weight

            previous_dist = distances.get(predecessor)
            previous_uid = nearest_facility.get(predecessor)

            better = False

            if previous_dist is None:
                better = True

            elif (
                candidate_dist
                < previous_dist - tie_tolerance_sec
            ):
                better = True

            elif (
                abs(candidate_dist - previous_dist)
                <= tie_tolerance_sec
                and current_uid < previous_uid
            ):
                better = True

            if better:

                distances[predecessor] = candidate_dist
                nearest_facility[predecessor] = current_uid

                heapq.heappush(
                    heap,
                    (
                        candidate_dist,
                        current_uid,
                        predecessor
                    )
                )

    return {
        "distances": distances,
        "nearest_facility": nearest_facility,
        "settled_count": settled_count,
        "disrupted_road_id": disrupted_road_id,
    }
