# Issue and Fork consistency methodology

Use this summary when interpreting the installed Skill's Issue/Fork output.

- Issues are collected oldest first with `state=all`; pull requests returned by the endpoint are
  excluded. Titles become Unicode-normalized exact-match SHA-256 fingerprints in memory, and titles
  and bodies are discarded before checkpointing.
- Forks are collected oldest first. A push more than five minutes after Fork creation is reported as
  a visible later repository push, not attributed authorship.
- Each stream uses independently capped, deterministic 100-item page plans and reports coverage.
- Aggregate output includes densest 24-hour/seven-day windows, exact-title groups, old open
  zero-response Issues, later-push context, and overlap with the Star microburst cohort.
- A stream with eight or more declared events requires at least 80% coverage. Issue qualification
  requires concentrated multi-author exact-title events plus Star overlap. Fork qualification
  requires concentrated owners, mostly no visible later push, and Star overlap.
- One qualifying campaign yields a moderate Issue/Fork family; both yield a strong family. Low
  participation or a passive Fork is never independently qualifying.

Usernames and title fingerprints stay out of analysis JSON, Markdown, and ordinary answers. Check
dated launch, migration, classroom, hackathon, support-drive, and onboarding events as alternative
explanations. Never turn this family into an exact artificial-interaction count or owner attribution.
Fingerprints are pseudonymous exact-match keys rather than encryption, so common titles may remain
guessable and raw evidence must stay local.
