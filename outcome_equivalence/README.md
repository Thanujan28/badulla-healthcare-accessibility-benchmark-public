# Outcome-equivalence implementation

Selected reusable implementation supporting outcome-equivalence analysis
in healthcare accessibility and transportation infrastructure resilience.

## Modules

- core.py: Exact outcome grouping, partition comparison, multiplicity,
  weighting and historical CSV identity verification.
- segmentation.py: Adapted road-grouping logic with two segmentation variants.
- destinations.py: Structured outcome signatures and descriptive weighting.
- test_synthetic.py: Synthetic-only verification.
- SOURCE_PROVENANCE.json: Historical source-code identity and adaptation record.

## Run tests

    python -B outcome_equivalence/test_synthetic.py

## Input conventions

Outcome arrays must use consistently ordered origins and destination
identifiers, and validated reachability and travel-time encodings.

Unreachable observations use zero travel time and destination sentinels
in the encoded arrays. This is an internal representation, not a finite
travel-time penalty.

Exact signatures are comparable only within compatible array encodings.
The two signature implementations do not imply interchangeable hash values.

## Reproducibility limitations

These modules expose selected analytical algorithms but exclude the
historical production graph, road-removal configurations, raw datasets
and complete experimental outcomes.

They do not independently reproduce the numerical findings of the
submitted manuscript.

Weighting alternatives are descriptive analytical definitions, not
estimated infrastructure failure probabilities.

## Licence

MIT applies to eligible research-owned code and synthetic tests.
CC BY 4.0 applies to author-created documentation.
