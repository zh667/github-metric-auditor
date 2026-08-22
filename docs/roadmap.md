# Roadmap

## Milestone 1 — Star MVP

- repository and community metric collection;
- complete or bounded star timeline;
- robust burst detection;
- deterministic profile sampling;
- release correlation;
- JSON, Markdown, and manifest artifacts;
- Codex Skill adapter;
- Windows and Ubuntu CI.

## Milestone 2 — Network analysis

- [x] 1/5/10/30/60-minute concentration on daily burst candidates;
- [x] deterministic microburst and same-size time-stratified baseline cohorts;
- [x] resumable, bounded public Star-history collection;
- [x] co-starred repository overlap and 30-minute synchrony;
- [x] popular-repository background correction;
- [x] calibrated evidence rules, controls, and a holdout fixture.

## Milestone 3 — Issue and Fork consistency

- [x] deterministic, bounded Issue and Fork page collection;
- [x] privacy-minimized Issue timing and exact-duplicate descriptors;
- [x] Fork creation concentration and visible later-push context;
- [x] overlap with the Star microburst cohort;
- [x] per-stream coverage, calibrated controls, and a holdout fixture.

## Milestone 4 — Comparison and monitoring

- [x] repeatable repository comparison with compatibility gates;
- [x] versioned local snapshot history;
- [x] aggregate added and removed Star observations with local-only identities;
- [x] one-shot local monitoring with no built-in scheduler or target interaction;
- [x] retain monitoring in the main Skill until recurring use justifies a narrower Skill.

## Milestone 5 — Community provenance

- [x] classify Issue and pull-request authors from GitHub's public association fields;
- [x] distinguish repository-owner, internal, prior-contributor, first-time, external, bot, and
  unknown participation;
- [x] summarize pull-request merge context and contributor concentration;
- [x] keep identities in local raw evidence and aggregate public outputs;
- [x] treat provenance as descriptive context rather than anomaly evidence.

## Milestone 6 — Pre-1.0 calibration and operations

- [x] stratified Star-account profile summaries and analytical comparison gates;
- [x] structured external-event evidence and artifact verification/planning tools.

## Milestone 7 — 1.0 stabilization

- broader holdout and real-repository regression coverage;
- compatibility and upgrade guarantees for public artifact schemas;
- installation, release, and migration documentation;
- tagged release after Windows and Ubuntu forward validation.
