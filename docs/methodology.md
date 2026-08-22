# Methodology

Methodology version `0.7` adds structured external-event correlation, identity-free collection
planning, and artifact verification. The version changes whenever report interpretation changes.

## Data completeness first

A report states the number of stars declared by GitHub, the number of timestamped stargazers collected, profile requests attempted and completed, and every signal omitted due to rate limits or unavailable data.

Incomplete evidence cannot produce a strong conclusion.

GitHub's July 2026 Stargazer-list restriction means an unaffiliated public repository can expose a
declared Star count while withholding Star identities and timestamps. The collector records this as
`restricted`, continues metadata/community phases, and forces Star evidence to `insufficient`; it
never interprets the empty timeline as zero Stars.

## Sampling

- Small repositories prefer a complete star timeline.
- Account profiles use a recorded seed, split burst and baseline strata when possible, and use
  time-stratified baseline buckets rather than a first-page sample.
- A qualifying 30-minute microburst supplies the target network cohort. A deterministic,
  same-size sample outside all qualifying windows supplies the background cohort.
- Network collection uses only the most recent public Star-history page per selected account and
  records truncation explicitly.
- Issue, pull-request, contributor, and Fork pages are collected with independent deterministic
  page caps.
- Issue titles become normalized SHA-256 descriptors at collection time; raw titles and bodies are
  discarded. Pull requests returned by the Issues endpoint are excluded.
- Burst and non-burst periods are represented separately when possible.
- The random seed, strata, requested sample, and successful sample are recorded.
- A non-random first-page sample is never extrapolated to the whole repository.

## Statistical treatment

- Timing anomalies use robust statistics such as the median and median absolute deviation.
- Every burst day reports densest inclusive rolling windows at 1, 5, 10, 30, and 60 minutes.
- Network evidence requires both excess co-starring overlap and excess 30-minute synchrony relative
  to the baseline. High raw overlap with a popular repository is not sufficient.
- Issue/Fork evidence requires coverage, a concentrated community-event pattern, and overlap with
  the Star microburst cohort. Low participation, old unanswered Issues, and passive Forks are not
  independently qualifying signals.
- Author associations and contributor concentration are descriptive participation context. They
  never increase the anomaly-evidence level on their own.
- Proportions include Wilson intervals when the sample supports them.
- Related profile fields are reported as one signal family instead of repeatedly adding independent points.
- Profile output includes aggregate account types and numeric age/repository/follower distributions;
  no profile text or account identifiers enter analysis JSON or Markdown.
- Deleted or unavailable accounts are `unknown`, not automatically fraudulent.
- The auditor reports evidence families and does not estimate an exact fake-star count.

## Alternative explanations

Release dates are checked deterministically. Web-enabled Agent runs additionally search for dated
launch posts, community discussions, media coverage, and other events near a burst. Checked sources
can be attached with `events`; only source type, publication timestamp, and HTTPS URL are retained.
Alignment inside the primary 30-minute window, on the same day, or within seven preceding days is a
plausible alternative explanation, not proof of causation or automatic exoneration.

If web search is unavailable, external attribution is `not_checked`, not “none found.”

## Evidence levels

- `insufficient`: coverage is too low for interpretation;
- `low`: no strong multi-family anomaly is observed, or one weak signal exists;
- `moderate`: multiple independent signal families show consistent anomalies;
- `high`: reserved for later calibrated methods with strong timing, profile, network, and alternative-explanation coverage.

These levels describe anomalous interaction evidence, not owner intent.
