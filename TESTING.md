# BelegFlow AI - Testing

## Baseline regression suite

Run from the repository root:

    .venv/Scripts/python.exe scripts/quality_gate.py

## Individual test execution

    .venv/Scripts/python.exe -m unittest discover -s tests -p test_*.py -v

## Test isolation

Security tests create temporary synthetic databases.
The production workspace must never be used for test data.

## Test coverage

- Python syntax and required API registration
- Navigation handler availability
- JavaScript syntax and local import paths
- Static frontend resources
- Cookie-based browser authentication
- Session restoration and expiration
- Logout invalidation
- Cross-origin request rejection
- Basic encrypted storage checks

## Limitations

This baseline is not a complete release certification.
Browser interactions, OCR, financial workflows, recovery,
vulnerability scanning and measured code coverage require
additional tests.

The existing finance_api_regression.py remains unchanged
until its isolation and execution contract are verified.

## Release policy

A failed mandatory check blocks the release.
No test failure may be silently ignored.
