# Security Policy

## Supported versions

The project is pre-release. Security fixes are applied to the latest `main` branch.

## Reporting a vulnerability

Please use GitHub private vulnerability reporting when available. Do not include live tokens, private repository data, or unnecessary personal data in a public issue.

## Security boundaries

- The auditor reads public GitHub data only.
- Authentication is obtained from the `GITHUB_TOKEN` environment variable or the authenticated GitHub CLI without logging the token.
- Reports are stored locally and are not uploaded automatically.
- Repository inputs are restricted to GitHub repository identifiers and HTTPS GitHub URLs.
- The tool does not execute code from audited repositories.
