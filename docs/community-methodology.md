# Issue and Fork consistency methodology

Version `0.3` adds a privacy-minimized consistency check across Stars, Issues, and Forks. The method
does not treat low engagement as evidence of manipulation and does not infer account intent.

## Collection and privacy

The collector requests repository Issues with `state=all`, sorted by creation time ascending. GitHub
documents that this endpoint also returns pull requests, so entries containing `pull_request` are
excluded. Issue titles are Unicode-normalized and case-folded in memory, converted to a SHA-256
fingerprint, and then discarded together with bodies. Stored fields are limited to timestamps,
state/count descriptors, author identity for local overlap, association, text lengths, and the
fingerprint. See the official [Issues endpoint](https://docs.github.com/en/rest/issues/issues).
The fingerprint is a pseudonymous exact-match key, not encryption; common titles may be guessable,
which is why fingerprints remain local and never appear in analysis JSON or Markdown.

Forks are requested oldest first. The stored subset includes owner identity, timestamps, size, and
small public repository counters. A `pushed_at` value more than five minutes after `created_at` is
reported as a visible later repository push; it does not identify an author or prove independent
development. See the official [Forks endpoint](https://docs.github.com/en/rest/repos/forks).

Both streams use 100-item pages, independently bounded by `--max-community-pages`, distributed
across the available page range, and checkpointed after every page.

## Aggregate observations

The report includes per-stream coverage, unique account counts, densest 24-hour and seven-day
windows, normalized exact-title group counts, open zero-response Issues at least 30 days old, Forks
with and without a visible later push, and aggregate overlap with the selected Star microburst
cohort. Usernames and title fingerprints are omitted from analysis JSON and Markdown.

## Calibrated evidence family

Any stream with at least eight declared events needs at least 80% coverage. An Issue campaign needs
at least eight Issues, eight inside the densest 24 hours, at least half of all collected Issues in
that window, five authors in the window, an exact-title group of at least four Issues from three
authors, and Star-microburst overlap of at least five authors and 25% of Issue authors.

A Fork campaign needs at least eight Forks and owners, eight inside the densest 24 hours, at least
half of all collected Forks in that window, known push timestamps for at least eight Forks, at least
80% without a visible later push, and Star-microburst overlap of at least five owners and 40% of
Fork owners.

One qualifying campaign yields a moderate Issue/Fork consistency family; both yield a strong
family. These are fixed exploratory thresholds covered by coordinated, organic, passive-Fork,
low-participation, missing-coverage, and separately labelled holdout fixtures. Threshold changes
require a methodology version change.

## Limits and alternatives

Exact fingerprints do not detect semantic paraphrases. Fork push timestamps describe repositories,
not people. Support drives, migrations, classroom exercises, hackathons, launch campaigns, and
community onboarding can produce concentrated events and cross-cohort overlap. Those explanations
must be checked against dates before interpretation. The method never estimates an exact count of
artificial interactions or attributes activity to a repository owner.
