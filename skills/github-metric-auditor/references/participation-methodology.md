# Participation provenance methodology

Use this summary when interpreting Issue, pull-request, and contributor provenance output.

- Event authors are grouped from public GitHub `author_association` and account type into repository
  owner, member/collaborator, prior contributor, first-time participant, external, bot, or unknown.
- Pull-request output adds aggregate merged/draft context. Contributor output adds aggregate
  owner/top-one/top-three contribution shares when calculable.
- Each stream is bounded, deterministic, and coverage-labelled. Pull-request text, branch/commit
  details, contributor names, and email addresses are not stored.
- Usernames stay in local raw evidence. Analysis JSON, Markdown, and ordinary answers contain only
  aggregate counts and rates.
- Association values are event-time API descriptors, not proof of employment, current membership,
  identity, or coordination.

Treat every provenance result as descriptive community context. Owner-created Issues, external
participation, and maintainer-heavy contribution distributions are common legitimate patterns and
must not independently increase the anomaly-evidence level.
