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

Each detected burst day also reports the densest inclusive rolling 1, 5, 10, 30, and 60-minute
windows. A network cohort requires at least 8 accounts and 25% of that day's Stars inside the
densest 30-minute window.

## Public profile aggregates

The standard audit calculates account age at Star time, public repositories, gists, followers,
following, profile text presence, and rolling account-creation clusters. These fields are correlated,
so they form a small number of evidence families. A quiet, new, or minimal account is not by itself
evidence of automation.

## Burst-versus-baseline contrast

A difference between profiles sampled from burst periods and ordinary periods is more informative
than an isolated global percentage. Small strata are not scored.

## Co-starring and synchrony

For a qualifying microburst, standard mode selects a same-size time-stratified account cohort from
outside qualifying intervals. It compares repository overlap and maximum 30-minute co-starring
synchrony between the cohorts. A repository must exceed both target minimums and target-minus-
baseline margins. Raw overlap with a broadly popular repository cannot qualify by itself.

At least 20 completed accounts and 80% request coverage are required per cohort. One or two
qualifying repositories produce a moderate network signal; three or more produce a strong network
signal. This is one evidence family, not one vote per repository.

## Alternative explanations

GitHub releases are checked by the engine. Launches, media coverage, community discussions,
conference talks, classroom assignments, migration announcements, and social posts require dated
web research. A legitimate event can explain a sharp burst but should match the timing and plausible
audience size.

## Deferred evidence

Methodology `0.2` does not collect full multi-page account graphs, Issue-account clusters, Fork
activity after creation, Star removals, historical snapshots, or paid-service transaction evidence.
Do not imply those checks ran.
