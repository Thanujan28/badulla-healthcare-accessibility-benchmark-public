from collections import Counter, defaultdict


def build_inventory(arcs):
    """
    Group all directed arcs by physical source_d8_fid.

    Does not modify the supplied arc records.
    """

    grouped = defaultdict(list)

    for arc in arcs:

        road_id = arc.get("source_d8_fid")

        if road_id is None:
            raise ValueError(
                "An integrated graph arc has NULL source_d8_fid."
            )

        road_id = int(road_id)

        direction = str(
            arc.get("direction") or "NULL"
        ).strip().upper()

        grouped[road_id].append(direction)

    inventory = []

    for road_id in sorted(grouped):

        directions = grouped[road_id]

        counts = Counter(directions)

        forward_count = sum(
            count for direction, count in counts.items()
            if direction in ("FORWARD", "FWD")
        )

        reverse_count = sum(
            count for direction, count in counts.items()
            if direction in ("REVERSE", "REV")
        )

        other_count = (
            len(directions) - forward_count - reverse_count
        )

        inventory.append({

            "source_d8_fid": road_id,

            "arc_count": len(directions),

            "forward_arc_count": forward_count,

            "reverse_arc_count": reverse_count,

            "other_direction_arc_count": other_count,

            "directions": ";".join(sorted(counts.keys())),

        })

    return inventory


def validate_inventory(
    inventory,
    expected_roads=16626,
    expected_arcs=34299
):
    """
    Validate inventory completeness and arc conservation.
    """

    road_ids = [
        int(row["source_d8_fid"])
        for row in inventory
    ]

    if len(road_ids) != len(set(road_ids)):
        raise ValueError("Duplicate physical-road IDs in inventory.")

    if len(road_ids) != expected_roads:
        raise ValueError(
            f"Expected {expected_roads} physical roads; "
            f"found {len(road_ids)}."
        )

    if any(
        int(row["arc_count"]) <= 0
        for row in inventory
    ):
        raise ValueError(
            "Inventory contains a physical road with no directed arcs."
        )

    total_arcs = sum(
        int(row["arc_count"])
        for row in inventory
    )

    if total_arcs != expected_arcs:
        raise ValueError(
            f"Expected {expected_arcs} arcs; found {total_arcs}."
        )

    direction_total = sum(
        int(row["forward_arc_count"])
        + int(row["reverse_arc_count"])
        + int(row["other_direction_arc_count"])
        for row in inventory
    )

    if direction_total != expected_arcs:
        raise ValueError(
            "Direction counts do not conserve the directed arcs."
        )

    return {

        "valid": True,

        "physical_road_count": len(road_ids),

        "directed_arc_count": total_arcs,

        "forward_arc_count": sum(
            int(row["forward_arc_count"])
            for row in inventory
        ),

        "reverse_arc_count": sum(
            int(row["reverse_arc_count"])
            for row in inventory
        ),

        "other_direction_arc_count": sum(
            int(row["other_direction_arc_count"])
            for row in inventory
        ),

        "single_arc_road_count": sum(
            1 for row in inventory
            if int(row["arc_count"]) == 1
        ),

        "multi_arc_road_count": sum(
            1 for row in inventory
            if int(row["arc_count"]) > 1
        ),

    }
