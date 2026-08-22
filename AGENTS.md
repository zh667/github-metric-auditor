# AGENTS.md

## Scope

Build a secure, reproducible GitHub metric auditing engine and its Codex Skill adapter.

## Workflow

- Work on a focused branch and open a pull request to `main`.
- Do not push feature work directly to `main`.
- Keep numerical analysis deterministic and covered by tests.
- Preserve the distinction between observation, inference, and attribution.
- Never describe an account or repository as fraudulent without direct evidence.

## Security and privacy

- Accept only `owner/repo` or `https://github.com/owner/repo` inputs.
- Never print, serialize, or accept a GitHub token as a command-line argument.
- Do not construct shell command strings from repository input.
- Keep account-level evidence local and aggregated in public reports by default.
- Do not automatically upload results, comment on target repositories, or report users.

## Verification

Before claiming completion:

- run the unit test suite;
- run lint and package validation;
- validate the Codex Skill;
- exercise the CLI against synthetic fixtures;
- when a live GitHub audit is performed, report API coverage and omitted signals.

