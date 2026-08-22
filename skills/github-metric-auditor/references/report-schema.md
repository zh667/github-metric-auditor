# Report schema

All JSON files are UTF-8 and use explicit `schema_version`, `software_version`, and
`methodology_version` fields where applicable.

## raw.json

Contains sanitized repository metadata, community counts, GitHub releases, timestamped Stargazer
pages, minimal numeric/boolean profile observations, collection options, progress, and collection
errors. It may contain public GitHub usernames. It never contains profile text, a token, or a request
authorization header.

`raw.partial.json` has the same evolving structure and is safe to resume. A successful artifact write
renames the evidence into `raw.json` and removes the partial file.

## analysis.json

Contains:

- `coverage`: declared and collected Star counts, completeness, external-attribution state;
- `engagement`: counts and descriptive ratios;
- `timing`: daily series, robust baseline, threshold, and burst observations;
- `profiles`: overall and burst/baseline aggregate rates with Wilson intervals;
- `release_correlations`: releases up to seven days before burst candidates;
- `evidence`: calibrated level and qualifying evidence families;
- `limitations`: omitted, incomplete, and unsupported evidence.

## report.md

An aggregate human-readable view. It intentionally excludes account identifiers and separates
observations from inferences and attribution boundaries.

## manifest.json

Records generation time, versions, repository, seed, coverage, and SHA-256 hashes for the three
primary artifacts. Verify these hashes before treating a copied report and raw evidence as one audit.
