# Security Policy

BelegFlow AI - STUDIO M360

## Security architecture

- Local-first application.
- SQLCipher encrypted workspace.
- Loopback-only application server.
- Local Ollama integration.
- Authenticated API access.
- Manual confirmation of financial operations.

## Reporting vulnerabilities

Do not publish confidential financial records,
database passwords, or authentication tokens.

Report vulnerabilities privately to the repository
maintainer.

## Release limitations

Recovery, password rotation and complete browser
acceptance require further validation.

Exported files are not encrypted automatically.
DATEV preparation is not a verified DATEV import.

## Dependency vulnerability scan

On 2026-12-10, pip-audit 2.10.1 (`pip-audit -r requirements-test.txt`) reported no known vulnerabilities in the declared runtime and test dependency set. This point-in-time scan is not an independent security review, does not cover local Ollama model weights, and does not establish production readiness.
