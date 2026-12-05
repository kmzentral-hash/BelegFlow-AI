import json
from http.client import HTTPConnection, HTTPException

HOST = "127.0.0.1"
PORT = 11434

ALLOWED_ENDPOINTS = frozenset(
    {
        "/api/version",
        "/api/tags",
        "/api/generate",
        "/api/embed",
        "/api/chat",
    }
)


class LocalHTTPError(RuntimeError):
    """A local Ollama transport failure."""


def request_json(
    endpoint,
    payload=None,
    *,
    timeout=180,
    max_response=16 * 1024 * 1024,
):
    if endpoint not in ALLOWED_ENDPOINTS:
        raise ValueError("Invalid local endpoint")

    if timeout <= 0 or max_response <= 0:
        raise ValueError("Invalid transport limits")

    body = json.dumps(payload).encode("utf-8") if payload is not None else None

    method = "POST" if body is not None else "GET"

    connection = HTTPConnection(
        HOST,
        PORT,
        timeout=timeout,
    )

    try:
        connection.request(
            method,
            endpoint,
            body=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Connection": "close",
            },
        )

        with connection.getresponse() as response:
            if not 200 <= response.status < 300:
                raise LocalHTTPError("Local HTTP request rejected")

            raw = response.read(max_response + 1)

            if len(raw) > max_response:
                raise LocalHTTPError("Local response exceeds limit")

        result = json.loads(raw)

    except (OSError, HTTPException, ValueError) as error:
        raise LocalHTTPError("Local HTTP transport failed") from error

    finally:
        connection.close()

    if not isinstance(result, dict):
        raise LocalHTTPError("Invalid local JSON response")

    return result
