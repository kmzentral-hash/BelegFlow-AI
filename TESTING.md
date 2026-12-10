# BelegFlow AI - Testing

## Baseline regression suite

From an isolated development checkout with Python 3.13, install test dependencies and run the suite:

    python -m venv .venv
    .venv/Scripts/python.exe -m pip install -r requirements-test.txt
    .venv/Scripts/python.exe scripts/quality_gate.py

## Individual test execution

    .venv/Scripts/python.exe -m unittest discover -s tests -p test_*.py -v

## Test isolation

The tests that use an ASGI workspace or open a database create temporary synthetic data.
The quality gate supplies a temporary LOCALAPPDATA to each subprocess as an additional safeguard.
The production workspace must never be used for test data.

## Test coverage

- Python syntax and required API registration
- Navigation handler availability
- JavaScript syntax and local import paths
- Upload/parser format agreement and safe OOXML/XML type checks
- Static frontend resources
- Cookie-based browser authentication
- Session restoration and expiration
- Logout invalidation
- Cross-origin request rejection
- Basic encrypted storage checks

## Limitations

This baseline is not a complete release certification.
Authenticated financial workflows, export, password rotation and recovery are covered with synthetic data.
Full browser acceptance, live OCR/model validation and measured code coverage require additional checks. Release-specific evidence is published with the corresponding GitHub release.

## Release policy

A failed mandatory check blocks the release.
No test failure may be silently ignored.
