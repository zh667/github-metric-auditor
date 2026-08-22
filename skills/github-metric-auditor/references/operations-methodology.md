# External evidence and operations

- `plan owner/repo` makes one repository-metadata request, infers likely Stargazer access from
  permission flags, and reports deterministic page/account request ceilings. It does not fetch or
  retain a Stargazer identity and creates no artifacts.
- `events AUDIT EVENTS_JSON --output-dir NEW` requires schema `1.0`, exact repository match,
  `checked` status, ISO-8601 timestamps, supported source types, and ordinary HTTPS URLs. It retains
  no title/body/note and never edits the source audit in place.
- Event alignment inside the primary 30-minute window, on the same day, or within seven preceding
  days is a plausible alternative explanation only. It does not lower evidence automatically or
  establish causation. An empty checked list is scoped, not exhaustive; absent evidence is
  `not_checked`.
- `verify PATH` confines manifest paths to the artifact directory and recomputes every listed
  SHA-256 without modification. A missing or changed file returns failure. The manifest is not
  self-hashed and still needs a trusted delivery channel.
