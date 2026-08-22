# Report contract

Every standard report includes:

1. repository, retrieval time, software version, and methodology version;
2. analysis depth and data coverage;
3. anomaly-evidence level;
4. repository metrics with correct GitHub field semantics;
5. star timeline, daily bursts, and 1/5/10/30/60-minute concentration;
6. profile sample method, seed, strata, and completion rate;
7. account-quality and creation-clustering aggregates;
8. network cohort coverage, history truncation, and anonymized background-adjusted ranks;
9. Issue/Fork page coverage, aggregate descriptors, and Star-cohort overlap;
10. Issue/pull-request author-source aggregates and contributor concentration;
11. release correlations and external-event check status;
12. missing evidence and limitations;
13. strongest alternative explanation;
14. facts that would change the interpretation;
15. a clear non-attribution disclaimer.

Machine-readable artifacts use explicit schema and methodology version fields. Public Markdown
reports contain aggregate values by default. Raw local evidence may retain account identifiers and
co-starred repository names for reproducibility. Those identities are omitted from Markdown ranks.
Issue titles and bodies are never retained; normalized title fingerprints remain only in raw local
evidence and are not copied to analysis or Markdown. Pull-request titles, bodies, branch names, and
commit details are discarded. Contributor names and email addresses are not stored.

Matched repository comparisons write `comparison.json`, aggregate `report.md`, and `manifest.json`.
The command refuses inputs with mismatched methodology, depth, completeness class, phase
availability, or materially different coverage.

Snapshot differences write aggregate `diff.json`, aggregate `report.md`, local-only
`changes.local.json`, and `manifest.json`. Added, removed, and timestamp-changed account identifiers
appear only in the local file. Every change is described as an observed state transition rather
than evidence of intent.

Local monitoring stores each successful audit in a timestamped directory and maintains
`history.json` with software/methodology versions, depth, coverage, and raw-artifact hashes.
