# Architecture

## One engine, thin adapters

The deterministic Python engine lives inside the installable Skill directory so the Skill remains self-contained. The repository-level Python package exposes the same engine as a CLI rather than maintaining a second implementation.

```text
GitHub REST API
      |
      v
collector -> raw.json -> analyzer -> analysis.json -> renderer -> report.md
                            |
                            v
                       manifest.json

Codex Skill -> selects depth, runs the engine, checks external events, explains limits
```

## Responsibilities

### Collector

- validates repository identifiers;
- paginates GitHub REST responses;
- sanitizes Issue text into non-readable descriptors and minimizes pull-request/contributor fields
  before checkpointing;
- records API version, retrieval time, page counts, and coverage;
- saves resumable checkpoints;
- excludes authentication material from every artifact.

### Analyzer

- builds the star timeline;
- detects robust timing anomalies;
- selects deterministic time-stratified account samples;
- computes account-age, low-activity, and creation-clustering summaries;
- computes sub-hour concentration and deterministic target/baseline network cohorts;
- compares co-starring overlap and synchrony after within-repository background correction;
- measures Issue/Fork timing, privacy-safe descriptors, and Star-cohort overlap;
- summarizes Issue/pull-request author provenance and contributor concentration as descriptive
  context;
- correlates releases with bursts;
- emits observations and cautious inferences.

### Renderer

- writes aggregate Markdown and machine-readable JSON;
- records missing and unexecuted signals;
- keeps account identifiers out of the public report by default;
- never attributes intent to repository owners.

### Comparison and history

- validates matched methodology, analysis depth, signal availability, and coverage before a
  cross-repository comparison;
- separately evaluates Star scale, repository age, observation span, and profile sample adequacy
  before calling the matched inputs an analytically useful baseline;
- compares two raw snapshots of the same repository as observed public state, not causal evidence;
- keeps changed account identifiers in `changes.local.json` and out of aggregate reports;
- appends versioned snapshots and hashes to a local `history.json` index;
- performs one read-only collection per explicit `monitor` invocation and does not schedule itself.

### Evidence operations

- `plan` reads repository metadata and permission flags, then estimates page/account request
  ceilings without fetching or retaining a Stargazer identity;
- `events` validates a repository-bound HTTPS source list, copies sanitized dates/URLs into a new
  raw artifact, and deterministically aligns them with burst windows;
- `verify` recomputes every manifest file hash without modifying the artifact directory.

### Agent adapter

- chooses triage or standard depth;
- runs the deterministic engine;
- searches for external events when web access is available;
- distinguishes “not found” from “not checked”;
- presents alternative explanations and next checks.

## Future components

- optional HTML visualization.
