# Network methodology

Use this self-contained summary when interpreting the installed Skill's network output.

- A target cohort comes from the strongest daily burst whose densest 30-minute window contains at
  least 8 accounts and at least 25% of that day's Stars.
- A deterministic same-size baseline is time-stratified outside all qualifying windows.
- Collection requests one most-recent public Star-history page per selected account and records
  unavailable and truncated histories.
- Analysis excludes the audited repository and compares repository overlap plus maximum 30-minute
  synchrony between cohorts.
- A repository qualifies only if target overlap is at least 8 accounts and 25%, overlap excess is
  at least 20 percentage points, target synchrony is at least 5 accounts and 15%, and synchrony
  excess is at least 10 percentage points.
- Both cohorts need at least 20 completed accounts and 80% request coverage. One or two qualifying
  repositories yield a moderate network family; three or more yield a strong network family.

This matched baseline reduces false positives from broadly popular repositories, but it is not a
global GitHub control. First-page histories can omit older activity. Treat the result as one anomaly
family, never an exact fake-account count or owner-attribution claim.
