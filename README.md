# Badulla Healthcare Accessibility and Road-Network Resilience Benchmark

Public research software implementation supporting healthcare accessibility
and transportation infrastructure resilience assessment in Badulla District,
Sri Lanka.

## Available releases

- v1.0.0: Initial licensed implementation release.
- v1.0.1: Archival metadata and software citation update.
- v1.1.0: Public outcome-equivalence and sensitivity implementation.

Existing releases remain preserved for research citation and provenance.

## Repository scope

The public repository contains:

- Selected single-road disruption algorithms.
- Selected multiple-road disruption algorithms.
- Synthetic validation tests.
- External data acquisition references.
- Software citation and licensing information.

Restricted production datasets, integrated road-network geometry,
experimental outcomes, trained models and publication figures are excluded.

The available implementation supports inspection and synthetic validation
of selected computational components. It does not independently reproduce
the numerical findings of the associated research manuscript.

## Installation

Python 3.12 is recommended.

    python -m pip install -r requirements.txt

## Synthetic validation

From the repository root:

    cd synthetic
    python -m unittest discover -s S1_SINGLE_ROAD_DISRUPTION/tests -v
    cd S2_MULTIPLE_ROAD_DISRUPTION
    python -m unittest discover -s tests -v

## Repository integrity

RELEASE_MANIFEST.csv contains file sizes and SHA-256 digests.

On systems with GNU coreutils, verify the repository contents using:

    sha256sum -c SHA256SUMS

## Licensing

Selected research-authored implementation code and synthetic tests are
licensed under the MIT License.

Author-created README documentation is licensed under CC BY 4.0.

External datasets, references and software dependencies retain their
applicable original licensing terms.

## Citation

See CITATION.cff for software citation information.

The historical archival identifier associated with the earlier release is:

https://doi.org/10.5281/zenodo.25602128

Consult the DOI landing page for the corresponding historical archival record. A separate DOI for v1.1.0 is not claimed here.

## Outcome-equivalence extension

The outcome_equivalence directory contains selected reusable algorithms
and synthetic checks supporting exact outcome grouping, multiplicity,
weighting, alternative road segmentation and destination-set sensitivity.

The public extension is adapted from the historical research
implementation. It contains no restricted production datasets or
private experimental outcomes.

Run the additional synthetic checks from the repository root:

    python -B outcome_equivalence/test_synthetic.py

See outcome_equivalence/README.md for the implementation scope,
input conventions and reproducibility limitations.