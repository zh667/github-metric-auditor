# Comparison and monitoring methodology

## Two-stage repository comparison

The collection-compatibility gate refuses cross-repository comparison unless every input has:

- the same analysis schema, methodology version, and analysis depth;
- the same data-completeness class;
- Star timeline coverage within five percentage points;
- the same profile, network, and Issue/Fork phase availability;
- completion rates within ten percentage points for phases that ran.

The analytical-comparability gate then labels the matched artifacts unsuitable as a baseline when
any repository has fewer than 10 Stars, Star scale differs by more than 10x, repository ages differ
by more than 4x and one year, observed history is extremely mismatched, or a profile phase has fewer
than 20 completed accounts. This second gate does not discard the aggregate table; it prevents the
table from being presented as a meaningful control.

Passing both gates still does not make repositories identical in audience, purpose, or external
exposure, and the output is not a popularity ranking.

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
