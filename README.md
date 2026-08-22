# GitHub Metric Auditor

Evidence-first, reproducible audits of suspicious GitHub repository metrics.

> Status: early development. This project detects anomalous interaction patterns; it does not prove that a repository owner purchased or coordinated activity.

## Why

GitHub stars are useful popularity signals, but a raw count does not explain how the count was produced. Existing tools tend to fall into one of two groups:

- research systems with strong methods but heavy infrastructure requirements;
- convenient single-repository tools that rely on fixed thresholds or opaque scores.

GitHub Metric Auditor aims to connect those ends with a local, inspectable workflow that preserves raw evidence, reports coverage and uncertainty, and searches for legitimate release or publicity events before interpreting anomalies.

## Planned deliverables

- A deterministic Python CLI for data collection, analysis, and Markdown/JSON reports.
- A self-contained Codex Skill under `skills/github-metric-auditor/`.
- Synthetic fixtures and a documented evaluation set.
- Windows and Ubuntu CI.
- Star analysis first; Issue, Fork, comparison, and monitoring modes later.

## Evidence boundary

Reports separate:

1. **Observation** — facts returned by GitHub or recomputed from stored data.
2. **Inference** — patterns consistent with anomalous or coordinated behavior.
3. **Attribution** — a claim about who caused or purchased the activity.

The automated workflow covers the first two layers. Attribution requires direct evidence and is out of scope for the MVP.

## Documentation

- [Architecture](docs/architecture.md)
- [Methodology](docs/methodology.md)
- [Report contract](docs/report-contract.md)
- [Roadmap](docs/roadmap.md)
- [Security policy](SECURITY.md)
- [Third-party research and licenses](THIRD_PARTY.md)

## License

Apache License 2.0. See [LICENSE](LICENSE).

