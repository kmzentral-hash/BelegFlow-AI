# Third-party components

BelegFlow AI uses separately licensed dependencies.

See licenses/inventory.json and collected notices.

## SQLCipher

SQLCipher is developed by Zetetic LLC.

https://www.zetetic.net/sqlcipher/license/

## Python bindings

https://github.com/coleifer/sqlcipher3

## Review status

Dependency license and binary provenance review is pending final verification.

## Test-only dependencies

httpx2 2.18.0 and httpcore2 2.18.0 are BSD-3-Clause according to their PyPI metadata.
They are used by Starlette TestClient and are not installed by the launcher.
See https://pypi.org/project/httpx2/2.18.0/ and https://pypi.org/project/httpcore2/2.18.0/.
