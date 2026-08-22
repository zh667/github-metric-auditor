# Comparison and monitoring methodology

## Compare repositories only on a matched contract

Use the deterministic `compare` command. It requires equal analysis schema, methodology, depth,
completeness class, and signal-phase availability. Star timeline coverage must be within five
percentage points; completion rates for collected profile, network, and Issue/Fork phases must be
within ten percentage points. If the gate fails, report the mismatch and recollect rather than
manually ranking unlike artifacts.

The output is a descriptive table, not a popularity or quality ranking. Repository age, audience,
purpose, and external exposure remain possible confounders.

## Interpret snapshot changes as observed state

`diff` requires two chronological raw artifacts for the same repository. `exact_current_state_comparison`
is true only when both Star timelines have complete coverage. Otherwise added and removed counts
refer only to identifiers present in the collected pages.

Keep `changes.local.json` private. Its account identifiers support local reproducibility; the public
Markdown report and `diff.json` remain aggregate. Never treat a disappeared Star as proof of
manipulation or owner involvement.

## Monitoring is one-shot and local

Each `monitor` invocation performs one read-only audit, appends a UTC-stamped local snapshot, updates
`history.json`, and writes an aggregate diff from the preceding snapshot when available. It does not
schedule itself, send notifications, or interact with the target repository. Preserve `.pending`
when rate-limited so the same collection options can resume.
