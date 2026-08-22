# External evidence and operations methodology

## Plan before collection

`plan` performs one repository-metadata request. It derives Star/Fork page plans, infers likely
Stargazer access from the authenticated account's repository permission flags, and calculates a
minimum/worst-case audit request range. Issue, pull-request, and contributor totals remain unknown
until the audit's paginated count phase, so the plan reports their configured ceilings. It does not
fetch or retain a Stargazer identity and creates no audit artifact.

## Attach dated external evidence

`events` accepts schema `1.0` with an exact repository, `checked` status, ISO-8601 `checked_at`, and
up to 100 events. Each event contains only `source_type`, `published_at`, and an ordinary HTTPS URL.
Titles, page bodies, notes, credentials, and redirects are not stored. The command writes a new
artifact quartet and leaves the source audit unchanged.
See [`examples/external-events.example.json`](examples/external-events.example.json) for the exact
minimal shape.

The analyzer classifies each event as inside the strongest 30-minute Star window, same day, within
seven days before/after the nearest burst, outside seven days, or no detected burst. Matches at or
before a burst are plausible alternative explanations. They never erase timing/network evidence or
establish a causal referral path.

An empty checked event list means no dated event was submitted from the checked source set. It is
not an exhaustive claim that no public or private explanation exists. Without an attached checked
file the state remains `not_checked`.

## Verify copied artifacts

`verify` reads `manifest.json`, confines every listed relative path to the manifest directory, and
recomputes SHA-256. It returns nonzero for a missing or changed file and never mutates artifacts.
The manifest itself is not self-hashed, so provenance of the manifest still depends on the trusted
channel used to obtain it.
