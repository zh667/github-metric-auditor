# Methodology

Methodology version `0.1` is an exploratory Star-audit method, not a trained fraud classifier.

## Order of operations

1. Establish collection coverage and failed or skipped requests.
2. Report raw repository and community metrics with their API semantics.
3. Inspect the Star timeline with median/MAD-based burst candidates.
4. Inspect deterministic, time-stratified public profile aggregates when standard depth ran.
5. Treat related profile fields as one evidence family rather than independent votes.
6. Correlate bursts with GitHub releases and research dated external events.
7. State the strongest alternative explanation and missing evidence.

## Sampling

- Complete timestamped timelines are preferred for small repositories.
- Bounded collection samples evenly spaced pages across the full timeline; it never treats the
  first page as representative.
- Profile sampling is deterministic from a recorded seed and represents burst and baseline periods.
- Profile rates include Wilson 95% intervals. Deleted or unavailable profiles are unknown rather
  than suspicious.

## Evidence levels

- `insufficient`: declared Stars, collected Stars, or timeline coverage cannot support inference.
- `low`: no multi-family anomaly crossed the exploratory rules.
- `moderate`: at least two independent evidence families cross the exploratory rules.
- `high`: intentionally unavailable in methodology `0.1`.

The level describes evidence of anomalous interaction patterns. It does not describe repository
quality and does not attribute behavior to a repository owner.

## Reproducibility

Retain `raw.json`, `analysis.json`, `report.md`, and `manifest.json` together. The manifest records
software and methodology versions, the sample seed, coverage, and SHA-256 hashes. Re-analysis may
change an interpretation when methodology changes even if the raw evidence remains identical.
