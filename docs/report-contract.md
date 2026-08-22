# Report contract

Every standard report includes:

1. repository, retrieval time, software version, and methodology version;
2. analysis depth and data coverage;
3. Star-timeline availability (`available`, `restricted`, or unknown for older evidence);
4. anomaly-evidence level;
5. repository metrics with correct GitHub field semantics;
6. star timeline, daily bursts, and 1/5/10/30/60-minute concentration;
7. profile sample method, seed, strata, and completion rate;
8. account-type, account-quality, numeric distribution, and creation-clustering aggregates;
9. network cohort coverage, history truncation, and anonymized background-adjusted ranks;
10. Issue/Fork page coverage, aggregate descriptors, and Star-cohort overlap;
11. Issue/pull-request author-source aggregates and contributor concentration;
12. release correlations and structured external-event check status/source alignment;
13. missing evidence and limitations;
14. strongest alternative explanation;
15. facts that would change the interpretation;
16. a clear non-attribution disclaimer.

Machine-readable artifacts use explicit schema and methodology version fields. Public Markdown
reports contain aggregate values by default. Raw local evidence may retain account identifiers and
co-starred repository names for reproducibility. Those identities are omitted from Markdown ranks.
Issue titles and bodies are never retained; normalized title fingerprints remain only in raw local
evidence and are not copied to analysis or Markdown. Pull-request titles, bodies, branch names, and
commit details are discarded. Contributor names and email addresses are not stored.

Matched repository comparisons write `comparison.json`, aggregate `report.md`, and `manifest.json`.
The command refuses inputs with mismatched methodology, depth, completeness class, phase
availability, or materially different coverage. Inputs that pass collection compatibility still
receive a separate analytical-comparability result based on minimum evidence, Star scale,
repository age, observed-history span, and profile sample size. A failed analytical gate retains
the aggregate table for transparency but explicitly forbids treating it as a valid baseline.

Snapshot differences write aggregate `diff.json`, aggregate `report.md`, local-only
`changes.local.json`, and `manifest.json`. Added, removed, and timestamp-changed account identifiers
appear only in the local file. Every change is described as an observed state transition rather
than evidence of intent.

Local monitoring stores each successful audit in a timestamped directory and maintains
`history.json` with software/methodology versions, depth, coverage, and raw-artifact hashes.

`events` writes a new ordinary audit quartet rather than editing a completed audit in place.
Structured evidence is repository-bound, status `checked`, and limited to source type, ISO-8601
publication/check timestamps, and HTTPS URL. `verify` recomputes every path in `manifest.files`,
rejects paths that escape the artifact directory, reports missing/mismatched files, and does not
modify any artifact.
