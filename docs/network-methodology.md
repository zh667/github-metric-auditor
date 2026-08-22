# Network methodology

Version `0.2` adds a bounded follow-up to daily Star bursts. It is exploratory anomaly analysis,
not identity classification or proof of coordination.

## Cohorts

For each daily burst, the analyzer calculates the densest inclusive rolling windows at 1, 5, 10,
30, and 60 minutes. A day is eligible for network sampling when its densest 30-minute window has at
least 8 accounts and contains at least 25% of that day's Stars. The largest eligible window is the
target cohort.

The control cohort is a deterministic, same-size, time-stratified sample of accounts outside every
eligible 30-minute interval. The recorded repository seed makes both cohorts reproducible. If there
are fewer eligible controls, coverage records the smaller cohort rather than silently replacing the
sampling frame.

## Public account histories

The collector requests one most-recent Star-history page, up to 100 events, for each selected
account. It checkpoints after each account and records response status, returned count, total page
count when GitHub exposes it, and truncation. Raw evidence retains the public account identifier and
repository name; Markdown reports retain only ranked aggregates.

## Background-adjusted signal

The target repository itself is excluded. For every other observed repository, the analyzer
compares:

- the share of completed target and baseline accounts that starred it;
- the largest number of each cohort's events inside a 30-minute window;
- target-minus-baseline differences for both measures.

Scoring requires at least 20 completed accounts and 80% request completion in each cohort. A
repository qualifies only when target overlap is at least 8 accounts and 25%, overlap exceeds the
baseline by at least 20 percentage points, target 30-minute synchrony is at least 5 accounts and
15%, and synchrony exceeds the baseline by at least 10 percentage points. One or two qualifying
repositories produce a moderate network family; three or more produce a strong network family.

These fixed exploratory thresholds are covered by coordinated, popular-exposure, organic-growth,
missing-data, and separately labelled holdout fixtures. They must be versioned if changed.

## Limits

The baseline corrects for shared exposure among people who starred the audited repository. It is
not a random sample of GitHub. First-page account histories can omit older events, especially for
active accounts. Repository popularity is contextualized through the matched baseline rather than
a universal Star-count cutoff. The method never estimates an exact number of artificial Stars or
attributes activity to the repository owner.
