"""Reusable destination sensitivity routines adapted from OE14."""
import hashlib
from collections import Counter
import numpy as np

def req(condition, message):
    if not condition:
        raise RuntimeError(message)

def signatures(array):
    result = []
    reps = {}

    for i, v in enumerate(array):
        h = hashlib.sha256(v.tobytes()).hexdigest()

        if h in reps:
            req(np.array_equal(
                v, array[reps[h]]
            ), "Outcome hash collision")
        else:
            reps[h] = i

        result.append(h)

    return result

def metrics(a, hashes, scope, pop):
    counts = Counter(hashes[1:])

    changed = [
        i for i in range(1, len(a))
        if hashes[i] != hashes[0]
    ]

    repetition = sum(
        counts[hashes[i]] > 1 for i in changed
    )

    summary = {
        "scope": scope,
        "configurations": len(a)-1,
        "distinct_outcomes": len(counts),
        "baseline_equivalent":
            counts.get(hashes[0], 0),
        "changed_configurations": len(changed),
        "distinct_changed_outcomes":
            len({hashes[i] for i in changed}),
        "changed_configs_in_repeated_classes": repetition,
        "changed_repetition_pct":
            100 * repetition / len(changed) if changed else None
    }

    lost = (1 - a["r"]) @ pop

    base_coverage = (
        (a[0]["r"] == 1) &
        (a[0]["t"] <= 900)
    ) @ pop

    coverage_loss = base_coverage - (
        (a["r"] == 1) &
        (a["t"] <= 900)
    ) @ pop

    results = []

    for subset, ids in (
        ("ALL", list(range(1, len(a)))),
        ("CHANGED_ONLY", changed)
    ):
        if not ids:
            continue
        reps = {}

        for i in ids:
            reps.setdefault(hashes[i], i)

        for weight, seq in (
            ("PHYSICAL_CONFIGURATION", ids),
            ("DISTINCT_OUTCOME", list(reps.values()))
        ):
            results.append({
                "scope": scope,
                "filter": subset,
                "weighting": weight,
                "units": len(seq),
                "units_with_disconnection":
                    int(np.count_nonzero(lost[seq])),
                "disconnection_share_pct":
                    100 * np.count_nonzero(lost[seq]) /
                    len(seq),
                "mean_newly_disconnected_population":
                    float(np.mean(lost[seq])),
                "mean_15min_coverage_loss_population":
                    float(np.mean(coverage_loss[seq]))
            })

    return summary, results
