# GitHub Metric Auditor

Evidence-first, reproducible audits of suspicious GitHub repository metrics.

> Status: structured external-event evidence and reproducibility operations v0.7. This project detects anomalous interaction patterns; it does not prove
> that a repository owner purchased or coordinated activity.

## Why

GitHub stars are useful popularity signals, but a raw count does not explain how the count was produced. Existing tools tend to fall into one of two groups:

- research systems with strong methods but heavy infrastructure requirements;
- convenient single-repository tools that rely on fixed thresholds or opaque scores.

GitHub Metric Auditor aims to connect those ends with a local, inspectable workflow that preserves raw evidence, reports coverage and uncertainty, and searches for legitimate release or publicity events before interpreting anomalies.

## What the auditor does

- Collects repository metrics, timestamped Stargazer pages, releases, and public profile samples.
- Since GitHub's July 2026 restriction, full Star-timeline/profile/network analysis of another
  repository requires the authenticated account to be its admin or collaborator; otherwise the
  audit continues with metadata and community evidence and reports the Star phases as restricted.
- Detects robust daily bursts and measures their densest 1, 5, 10, 30, and 60-minute windows.
- Compares burst-period profiles with a seeded, time-stratified baseline and reports aggregate
  account types plus age, repository, and follower distributions.
- For qualifying microbursts, compares co-starring overlap and 30-minute synchrony against a
  same-size, time-stratified account cohort. Popular repositories do not qualify from raw overlap
  alone.
- Collects privacy-minimized Issue and Fork pages, then measures timing concentration, exact-title
  descriptor groups, visible post-Fork pushes, and overlap with the Star microburst cohort.
- Classifies Issue and pull-request authors by repository relationship and summarizes contributor
  concentration without exposing usernames in analysis or Markdown.
- Preserves raw evidence, analysis JSON, an aggregate Markdown report, and a SHA-256 manifest.
- Checkpoints every Star, Issue, pull-request, contributor, and Fork page, profile, and public
  account-history request.
- Separates reproducible collection compatibility from analytical comparability so tiny,
  scale-mismatched, age-mismatched, or weak-profile baselines are visibly rejected.
- Diffs two snapshots of one repository, keeping changed account identifiers in a local-only
  artifact and aggregate counts in the Markdown report.
- Appends one read-only snapshot per `monitor` invocation; scheduling remains outside the Skill.
- Previews access and request ceilings with `plan`, attaches sanitized dated sources with `events`,
  and verifies artifact hashes with `verify`.
- Runs with Python's standard library; development and tests use Pytest and Ruff.

The project does not automatically schedule collection or interact with target repositories.

## Quick start

Python 3.10+ is required. An authenticated [GitHub CLI](https://cli.github.com/) session is
recommended to avoid the low unauthenticated API limit.

GitHub now limits Stargazer-list access to repository admins and collaborators. Auditing an
unaffiliated public repository still produces a bounded metadata/community report, but cannot
inspect individual Star timestamps or sample those accounts unless access is granted.

```powershell
git clone https://github.com/zh667/github-metric-auditor.git
cd github-metric-auditor
gh auth login
python skills/github-metric-auditor/scripts/ghma.py audit owner/repo --depth standard
```

The default artifact directory is `audit-output/owner-repo/`. A successful run creates:

- `raw.json` — sanitized, reproducible source evidence; may contain public usernames;
- `analysis.json` — calculated aggregates, coverage, evidence families, and limitations;
- `report.md` — aggregate human-readable report without account identifiers;
- `manifest.json` — versions, seed, coverage, and artifact hashes.

For a quick pass without profile or account-history requests (Issue/Fork pages still run):

```powershell
python skills/github-metric-auditor/scripts/ghma.py audit owner/repo --depth triage
```

If GitHub rate-limits a run, keep `raw.partial.json` and rerun the same command after reset. Use
`--restart` only when you intend to discard the checkpoint or overwrite completed artifacts.
Standard mode requests up to 60 accounts per network cohort when a qualifying microburst exists.
Use `--network-sample 0` to skip that phase or another non-negative value to bound it explicitly.
Use `--max-community-pages` to bound the independently sampled Issue, pull-request, contributor,
and Fork page sets.

Compare two or more completed audits. The command first enforces a matching collection contract,
then labels whether the repositories form a meaningful analytical baseline:

```powershell
python skills/github-metric-auditor/scripts/ghma.py compare audit-a audit-b --output-dir comparison-output
```

Compare two snapshots of the same repository:

```powershell
python skills/github-metric-auditor/scripts/ghma.py diff earlier-audit later-audit --output-dir diff-output
```

Append one snapshot to a local history. The second and later runs also write an aggregate diff from
the previous snapshot:

```powershell
python skills/github-metric-auditor/scripts/ghma.py monitor owner/repo --history-dir audit-history/owner-repo
```

Preview access and worst-case request budgets without fetching Stargazer identities:

```powershell
python skills/github-metric-auditor/scripts/ghma.py plan owner/repo --depth standard
```

Attach a checked structured event file to an existing audit in a new artifact directory, then
verify every manifest hash:

```powershell
python skills/github-metric-auditor/scripts/ghma.py events audit-dir external-events.json --output-dir audit-with-events
python skills/github-metric-auditor/scripts/ghma.py verify audit-with-events
```

## Install the Codex Skill

The self-contained Skill is in [`skills/github-metric-auditor`](skills/github-metric-auditor). Copy
that directory into your Codex skills directory, or ask Codex to install the Skill from this GitHub
repository. Invoke it as `$github-metric-auditor`.

## Development

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest
```

CI runs the same checks on Windows and Ubuntu with Python 3.10 and 3.12.

## Evidence boundary

Reports separate:

1. **Observation** — facts returned by GitHub or recomputed from stored data.
2. **Inference** — patterns consistent with anomalous or coordinated behavior.
3. **Attribution** — a claim about who caused or purchased the activity.

The automated workflow covers the first two layers. Attribution requires direct evidence and is out
of scope. A `low` result does not prove organic activity, and a `moderate` result does
not prove fraud.

## Documentation

- [Architecture](docs/architecture.md)
- [Methodology](docs/methodology.md)
- [Network methodology](docs/network-methodology.md)
- [Issue/Fork methodology](docs/community-methodology.md)
- [Participation provenance methodology](docs/participation-methodology.md)
- [Comparison and monitoring methodology](docs/comparison-methodology.md)
- [External evidence and operations](docs/operations-methodology.md)
- [Report contract](docs/report-contract.md)
- [Roadmap](docs/roadmap.md)
- [Security policy](SECURITY.md)
- [Third-party research and licenses](THIRD_PARTY.md)

## License

Apache License 2.0. See [LICENSE](LICENSE).
