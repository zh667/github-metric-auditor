# Comparison and monitoring methodology

## Matched repository comparison

Cross-repository comparison is descriptive and is allowed only when every input has:

- the same analysis schema, methodology version, and analysis depth;
- the same data-completeness class;
- Star timeline coverage within five percentage points;
- the same profile, network, and Issue/Fork phase availability;
- completion rates within ten percentage points for phases that ran.

The gate prevents a full standard audit from being presented beside a bounded triage audit as if
their missing evidence were equivalent. A successful comparison does not make repositories
identical in age, audience, purpose, or external exposure, and it is not a popularity ranking.

## Snapshot differences

Two raw artifacts must identify the same repository and be passed in chronological order. The
engine compares the collected Stargazer identifiers and timestamps and reports:

- identifiers observed only in the later snapshot;
- identifiers observed only in the earlier snapshot;
- retained identifiers whose public `starred_at` timestamp changed;
- the declared Star-count delta.

The exact-current-state flag is true only when both timestamped Star timelines have 100% coverage.
Otherwise all changes remain explicitly bounded to the collected pages. A disappeared Star may be
an ordinary unstar, account removal, moderation outcome, or sampling difference; it is never a
standalone anomaly family.

Account identifiers are stored in `changes.local.json` for reproducibility. The Markdown report and
`diff.json` remain aggregate.

## Local monitoring

`monitor` performs one ordinary read-only audit per explicit invocation. It stores successful runs
under a UTC timestamp, updates `history.json`, and creates a diff from the immediately preceding
snapshot. A `.pending` directory preserves resumable collection until the run succeeds.

The command has no scheduler, background service, notification transport, or write interaction with
the target repository. A separate `github-metric-monitor` Skill should be considered only after
repeated real use establishes distinct triggers and operational requirements.
