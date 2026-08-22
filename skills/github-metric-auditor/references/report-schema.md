# Report schema

All JSON files are UTF-8 and use explicit `schema_version`, `software_version`, and
`methodology_version` fields where applicable.

Methodology `0.7` writes raw and analysis schema `1.5`. The analyzer accepts older evidence that
lacks `network_sample`, `issue_pages`, `pull_pages`, `contributor_pages`, or `fork_pages` and records
those phases as `not_run`.

## raw.json

Contains sanitized repository metadata, community counts, GitHub releases, timestamped Stargazer
pages, minimal account-type/numeric/boolean profile observations, bounded public Star-history events,
privacy-minimized Issue descriptors, minimal pull-request/contributor/Fork metadata, collection
options, progress, and
collection errors. It may contain public GitHub usernames, co-starred repository names, and Issue
title fingerprints. It never contains Issue titles/bodies, profile text, a credential, or a request
authorization header.

An event-enriched raw artifact may add `external_event_evidence` schema `1.0`: exact repository,
checked timestamp/status, and sanitized source type/publication timestamp/HTTPS URL rows only.

`collection.star_timeline_availability` distinguishes available collection from GitHub's
admin/collaborator restriction. A restricted result retains the public declared count but contains
no inferred Star identities or timestamps.

`raw.partial.json` has the same evolving structure and is safe to resume. A successful artifact write
renames the evidence into `raw.json` and removes the partial file.

## analysis.json

Contains:

- `coverage`: declared and collected Star counts, completeness, external-attribution state;
- `engagement`: counts and descriptive ratios;
- `timing`: daily series, robust baseline, threshold, and burst observations;
- `profiles`: sampling design, overall and burst/baseline account-type rates, numeric distributions,
  correlated activity indicators, and Wilson intervals;
- `network`: cohort coverage, truncation, background-adjusted repository aggregates, and signal;
- `community_consistency`: Issue/Fork coverage, aggregate descriptors, cross-cohort overlap, and
  one calibrated evidence-family result;
- `participation_provenance`: aggregate Issue/pull-request author-source categories, merge context,
  Star-cohort overlap, contributor coverage, and contribution concentration;
- `release_correlations`: releases up to seven days before burst candidates;
- `external_events`: checked state and deterministic date/window correlation for submitted sources;
- `evidence`: calibrated level and qualifying evidence families;
- `limitations`: omitted, incomplete, and unsupported evidence.

## report.md

An aggregate human-readable view. It intentionally excludes account identifiers and co-starred
repository names, and separates observations from inferences and attribution boundaries.
It also excludes Issue/pull-request/Fork/contributor account identifiers and title fingerprints.

## manifest.json

Records generation time, versions, repository, seed, coverage, and SHA-256 hashes for the three
primary artifacts. Verify these hashes before treating a copied report and raw evidence as one audit.

## comparison.json

Contains only aggregate rows from two or more collection-compatible `analysis.json` artifacts.
Collection compatibility requires matched methodology, depth, completeness class, signal
availability, and bounded coverage differences. `analytical_comparability` separately records
minimum-evidence, scale, age, history-span, and profile-sample gates. Its companion report is
aggregate and its manifest hashes every source analysis.

## diff.json and changes.local.json

`diff.json` contains aggregate declared and observed Star-state changes between two snapshots of the
same repository. `changes.local.json` contains the corresponding public account identifiers and must
remain local by default. The companion manifest hashes both source raw artifacts and every output.

## history.json

Indexes timestamped local snapshots with collection time, software/methodology versions, depth,
coverage, and the raw artifact hash. It contains no account identifiers.
