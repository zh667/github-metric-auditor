# GitHub Metric Auditor

Evidence-first, reproducible audits of suspicious GitHub repository metrics.

> Status: Star-audit MVP. This project detects anomalous interaction patterns; it does not prove
> that a repository owner purchased or coordinated activity.

## Why

GitHub stars are useful popularity signals, but a raw count does not explain how the count was produced. Existing tools tend to fall into one of two groups:

- research systems with strong methods but heavy infrastructure requirements;
- convenient single-repository tools that rely on fixed thresholds or opaque scores.

GitHub Metric Auditor aims to connect those ends with a local, inspectable workflow that preserves raw evidence, reports coverage and uncertainty, and searches for legitimate release or publicity events before interpreting anomalies.

## What the MVP does

- Collects repository metrics, timestamped Stargazer pages, releases, and public profile samples.
- Detects robust daily burst candidates and compares burst-period profiles with a time-stratified
  baseline.
- Preserves raw evidence, analysis JSON, an aggregate Markdown report, and a SHA-256 manifest.
- Checkpoints every page and profile so rate-limited collection can resume.
- Runs with Python's standard library; development and tests use Pytest and Ruff.

Network analysis, Issue/Fork consistency analysis, comparisons, and monitoring are on the roadmap.

## Quick start

Python 3.10+ is required. An authenticated [GitHub CLI](https://cli.github.com/) session is
recommended to avoid the low unauthenticated API limit.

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

For a quick pass without profile requests:

```powershell
python skills/github-metric-auditor/scripts/ghma.py audit owner/repo --depth triage
```

If GitHub rate-limits a run, keep `raw.partial.json` and rerun the same command after reset. Use
`--restart` only when you intend to discard the checkpoint or overwrite completed artifacts.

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
of scope for the MVP. A `low` result does not prove organic activity, and a `moderate` result does
not prove fraud.

## Documentation

- [Architecture](docs/architecture.md)
- [Methodology](docs/methodology.md)
- [Report contract](docs/report-contract.md)
- [Roadmap](docs/roadmap.md)
- [Security policy](SECURITY.md)
- [Third-party research and licenses](THIRD_PARTY.md)

## License

Apache License 2.0. See [LICENSE](LICENSE).
