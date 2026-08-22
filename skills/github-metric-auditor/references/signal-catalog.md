# Signal catalog

## Repository consistency

The report preserves Stars, Forks, watchers (`subscribers_count`), Issues, pull requests, and
contributors. Ratios are descriptive context only. There is no universal healthy Star-to-Issue or
Star-to-Fork ratio across libraries, applications, tutorials, lists, and launch-stage projects.

GitHub's Issues endpoint includes pull requests. The collector separately counts pull requests and
subtracts them from the issue-like total.

## Timing

The engine constructs daily counts including zero-Star days. It uses the median, median absolute
deviation, and conservative ratio/minimum-count floors to nominate burst days. Within-day interval
variation is descriptive and is not independently decisive.

## Public profile aggregates

The standard audit calculates account age at Star time, public repositories, gists, followers,
following, profile text presence, and rolling account-creation clusters. These fields are correlated,
so they form a small number of evidence families. A quiet, new, or minimal account is not by itself
evidence of automation.

## Burst-versus-baseline contrast

A difference between profiles sampled from burst periods and ordinary periods is more informative
than an isolated global percentage. Small strata are not scored.

## Alternative explanations

GitHub releases are checked by the engine. Launches, media coverage, community discussions,
conference talks, classroom assignments, migration announcements, and social posts require dated
web research. A legitimate event can explain a sharp burst but should match the timing and plausible
audience size.

## Deferred evidence

Methodology `0.1` does not collect co-starring graphs, lockstep groups, Issue-account clusters, Fork
activity after creation, Star removals, historical snapshots, or paid-service transaction evidence.
Do not imply those checks ran.
