# Privacy and language

## Data handling

- Public account identifiers may remain in local raw evidence for reproducibility and future graph
  analysis.
- Issue titles and bodies are discarded during collection. Normalized title fingerprints remain
  local and must not appear in Markdown or chat answers.
- Markdown reports and ordinary chat answers use aggregates, not lists of suspected users.
- Do not upload artifacts, create gists, post Issues, or comment on target repositories unless the
  user separately requests that specific action after reviewing the content.
- Store only the profile fields required for aggregates. Never persist access tokens, authorization
  headers, cookies, email addresses, profile text, names, locations, or private account fields.
- Structured external evidence stores only source type, public timestamp, and an HTTPS URL. Do not
  copy article text, social content, author profiles, credentials, or speculative notes into raw
  evidence.

## Calibrated wording

Prefer:

- “The collected timeline contains an anomalous burst.”
- “This pattern is consistent with coordinated or externally driven activity.”
- “No dated public event was found in the checked sources.”
- “The evidence is incomplete.”

Avoid:

- “These are fake accounts.”
- “The owner bought Stars.”
- “Exactly N Stars are fake.”
- “No explanation exists” when external-event research was not exhaustive.

Explicitly note that repository owners can receive unwanted artificial activity and that popularity
metrics do not measure code quality or trustworthiness.
