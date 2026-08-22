# Methodology

Methodology version starts at `0.1` for the MVP and changes whenever the interpretation of a report changes.

## Data completeness first

A report states the number of stars declared by GitHub, the number of timestamped stargazers collected, profile requests attempted and completed, and every signal omitted due to rate limits or unavailable data.

Incomplete evidence cannot produce a strong conclusion.

## Sampling

- Small repositories prefer a complete star timeline.
- Account profiles use deterministic time-stratified sampling.
- Burst and non-burst periods are represented separately when possible.
- The random seed, strata, requested sample, and successful sample are recorded.
- A non-random first-page sample is never extrapolated to the whole repository.

## Statistical treatment

- Timing anomalies use robust statistics such as the median and median absolute deviation.
- Proportions include Wilson intervals when the sample supports them.
- Related profile fields are reported as one signal family instead of repeatedly adding independent points.
- Deleted or unavailable accounts are `unknown`, not automatically fraudulent.
- The MVP reports evidence families and does not estimate an exact fake-star count.

## Alternative explanations

Release dates are checked deterministically. Web-enabled Agent runs additionally search for dated launch posts, community discussions, media coverage, and other events near a burst.

If web search is unavailable, external attribution is `not_checked`, not “none found.”

## Evidence levels

- `insufficient`: coverage is too low for interpretation;
- `low`: no strong multi-family anomaly is observed, or one weak signal exists;
- `moderate`: multiple independent signal families show consistent anomalies;
- `high`: reserved for later calibrated methods with strong timing, profile, network, and alternative-explanation coverage.

These levels describe anomalous interaction evidence, not owner intent.

