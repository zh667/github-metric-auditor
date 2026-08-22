---
name: github-metric-auditor
description: Audit, compare, or track public GitHub repository Star activity using reproducible evidence, coverage checks, local snapshots, and calibrated language. Use when a user asks whether Stars look manipulated, fake, bought, anomalous, inconsistent with Issues or Forks, different from a matched repository, or changed over time; do not use for ordinary popularity rankings or code-quality reviews.
---

# GitHub Metric Auditor

Produce an evidence-first audit without accusing repository owners or individual users. Use the
bundled deterministic engine for collection and calculations, then add dated external-event
research when web access is available.

## Non-negotiable boundaries

- Audit public data read-only. Never comment on, report, follow, star, or otherwise mutate a target.
- Treat unusual interactions as observations about the data, not proof of owner intent.
- Never estimate an exact number of fake Stars.
- Keep usernames in local `raw.json` only. Do not reproduce them in the public-facing answer.
- Never request or place a GitHub token on the command line. The engine uses `GITHUB_TOKEN`,
  `GH_TOKEN`, or the authenticated `gh` CLI without serializing credentials.
- Say `not_checked` when an evidence source was not inspected; do not silently treat it as absent.

Read [methodology.md](references/methodology.md) and
[privacy-and-language.md](references/privacy-and-language.md) before interpreting results. Read
[network-methodology.md](references/network-methodology.md) when a network cohort was collected, and
[community-methodology.md](references/community-methodology.md) when Issue/Fork pages were collected.
Read [participation-methodology.md](references/participation-methodology.md) when Issue,
pull-request, or contributor provenance was collected.
Read [comparison-methodology.md](references/comparison-methodology.md) before comparing repositories
or interpreting snapshot changes.
Read [operations-methodology.md](references/operations-methodology.md) before attaching external
events, planning a collection, or verifying artifacts.
Read
[github-api-notes.md](references/github-api-notes.md) when collection fails or rate limits matter.
Use [signal-catalog.md](references/signal-catalog.md) for signal definitions and
[report-schema.md](references/report-schema.md) when consuming JSON programmatically.

## Workflow

1. Validate that the target is one public repository expressed as `owner/repo` or an HTTPS
   `github.com/owner/repo` URL.
2. Use `standard` depth by default. Use `triage` only for a fast initial pass or tight rate limits;
   it skips profile and network sampling but still collects bounded Issue/Fork pages.
3. Pick an artifact directory outside the Skill folder. Do not overwrite a completed audit unless
   the user explicitly wants a rerun.
4. Run the engine from this Skill directory:

   ```powershell
   python scripts/ghma.py audit owner/repo --depth standard --output-dir audit-output/owner-repo
   ```

   On macOS or Linux, use the same command in the current shell. The script requires Python 3.10+
   and has no third-party runtime dependency.
5. If collection stops at a GitHub rate limit, preserve `raw.partial.json`, report the reset time if
   provided, and rerun the same command later. It resumes completed pages, profiles, and account
   histories and Issue/pull-request/contributor/Fork pages.
   If only the Stargazer list returns 404 for an otherwise public repository, treat the Star phase
   as GitHub access-restricted, continue metadata/community analysis, and do not call it zero Stars.
6. Inspect `manifest.json`, `analysis.json`, and `report.md`. Lead with coverage and omitted signals
   before discussing the evidence level.
7. If burst days exist and browsing is available, search the repository name plus each burst date
   for releases, launch posts, Hacker News, Reddit, Product Hunt, conference talks, articles, and
   major social posts. Prefer primary dated sources. Clearly label an event match as a plausible
   alternative explanation, not automatic exoneration or confirmation.
   Record checked sources in schema `1.0` and use `events` to create a new event-enriched audit.
8. Deliver a concise finding with the evidence level, strongest observations, strongest alternative
   explanation, coverage, limitations, and what additional evidence would change the conclusion.
   Link the local Markdown report and machine-readable artifacts when useful.

For multiple repositories, audit them at matching depth and budgets, then use `compare`. Require
both collection compatibility and analytical comparability before treating one repository as a
baseline. Do not manually compare mismatched reports after the command rejects their coverage contract. For changes
over time, use `diff` with two completed raw artifacts or `monitor` to append one explicit read-only
snapshot. Keep `changes.local.json` private because it contains account identifiers. Do not create a
schedule unless the user separately asks for recurring monitoring.

## Useful commands

Fast triage:

```powershell
python scripts/ghma.py audit owner/repo --depth triage --output-dir audit-output/owner-repo
```

Re-analyze preserved evidence after a methodology or renderer update:

```powershell
python scripts/ghma.py analyze path/to/raw.json --output-dir audit-output/reanalysis
```

Matched repository comparison:

```powershell
python scripts/ghma.py compare path/to/audit-a path/to/audit-b --output-dir comparison-output
```

Same-repository snapshot diff:

```powershell
python scripts/ghma.py diff path/to/earlier path/to/later --output-dir diff-output
```

Append one local monitoring snapshot:

```powershell
python scripts/ghma.py monitor owner/repo --history-dir audit-history/owner-repo
```

Identity-free collection preflight:

```powershell
python scripts/ghma.py plan owner/repo --depth standard
```

Attach checked external evidence and verify the result:

```powershell
python scripts/ghma.py events path/to/audit external-events.json --output-dir enriched-audit
python scripts/ghma.py verify enriched-audit
```

Use `--restart` only to discard a partial checkpoint or overwrite completed artifacts. Use
`--seed`, `--profile-sample`, `--network-sample`, `--max-star-pages`, and
`--max-community-pages` only when the user needs an explicitly bounded or repeatable variant;
report every override. `--network-sample` is the requested size of each target/control cohort, not
their combined size. `--max-community-pages` independently caps Issue, pull-request, contributor,
and Fork page plans.

## Interpretation contract

Maintain three separate layers:

1. **Observation:** API facts and computed aggregates.
2. **Inference:** patterns consistent with anomalous or coordinated activity.
3. **Attribution:** who caused or purchased activity; out of scope without direct evidence.

The auditor emits `insufficient`, `low`, or `moderate`. `high` remains reserved for a later validated
model with independent evaluation and alternative-explanation coverage. A `low` result does not
prove interactions are organic, and `moderate` does not prove fraud.
