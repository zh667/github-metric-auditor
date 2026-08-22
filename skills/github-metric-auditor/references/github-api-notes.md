# GitHub API notes

## Authentication

The engine checks `GITHUB_TOKEN`, then `GH_TOKEN`, then `gh auth token`. Never pass a token as a CLI
argument or place it in a repository URL. Unauthenticated collection has a much smaller hourly
limit, so authenticated `gh` is recommended for standard audits.

## Collection semantics

- Star timestamps require the `application/vnd.github.star+json` media type.
- Watchers use `subscribers_count`; `watchers_count` is historically an alias for Stars.
- The Issues REST endpoint includes pull requests.
- Stargazer pages are checkpointed after each successful request.
- Profile results are checkpointed individually.
- Network results request only page 1 (up to 100 events) of each selected account's public Star
  history and are checkpointed individually. A `Link` last page greater than 1 marks truncation.
- Repository Issues are requested with `state=all`, `sort=created`, and `direction=asc`; entries
  containing `pull_request` are excluded because GitHub's Issues endpoint returns both types.
- GitHub may return cursor-only pagination for Issue counts. The collector follows `rel="next"`
  links within the configured community-page budget instead of assuming that a missing `rel="last"`
  means one result.
- Repository Forks are requested with `sort=oldest`. Issue and Fork pages use independent,
  deterministic page plans and are checkpointed page by page.

## Resuming and failures

`raw.partial.json` is an intentional resumable artifact. On a primary rate limit, preserve it and
rerun the identical command after reset. Do not loop or sleep for long periods inside an agent run.
Transient network and 5xx failures receive short bounded retries.

If the repository was renamed, the checkpoint belongs to the original input. Start a new output
directory or explicitly use `--restart`. A 404 may mean private, missing, or inaccessible; do not
claim deletion without corroboration.

## Coverage

For repositories larger than the configured page cap, the engine selects pages across the timeline.
Timeline coverage below 80% forces `insufficient` evidence in methodology `0.4`, even if sampled
pages look unusual. Raise the cap or use a later network method before making a stronger inference.
An Issue/Fork stream with at least eight declared events also requires 80% page coverage before it
can contribute a consistency signal.
