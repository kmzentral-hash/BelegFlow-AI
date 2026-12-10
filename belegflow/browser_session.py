from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.responses import JSONResponse

from .launch_runtime import DEFAULT_PORT, allowed_local_hosts

COOKIE_NAME = "belegflow_session"

BROWSER_HEADER = "X-BelegFlow-Browser"


def browser_login_response(request, result, status_code):
    if request.headers.get(BROWSER_HEADER) != "1":
        # Preserve compatibility with existing API clients.
        return result

    token = result.get("token")

    if not isinstance(token, str) or not token:
        raise RuntimeError("Invalid server session")

    response = JSONResponse(
        {
            "authenticated": True,
            "expires_in": result.get("expires_in"),
        },
        status_code=status_code,
    )

    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
        path="/api",
    )

    response.headers["Cache-Control"] = "no-store"

    return response


class BrowserSessionMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        request = Request(scope)

        token = request.cookies.get(COOKIE_NAME)

        browser_mode = headers.get(BROWSER_HEADER) == "1"

        explicit_auth = bool(headers.get("authorization"))

        cookie_auth = bool(token) and not explicit_auth

        if browser_mode or cookie_auth:
            host = headers.get("host", "")

            origin = headers.get("origin")

            expected_origin = scope.get("scheme", "http") + "://" + host

            fetch_site = headers.get("sec-fetch-site")

            app = scope.get("app")
            port = getattr(getattr(app, "state", None), "local_port", DEFAULT_PORT)
            invalid = (
                host not in allowed_local_hosts(port)
                or not browser_mode
                or (origin is not None and origin != expected_origin)
                or (
                    fetch_site is not None and fetch_site not in {"same-origin", "none"}
                )
                or (
                    scope["method"] not in {"GET", "HEAD", "OPTIONS"}
                    and origin != expected_origin
                )
            )

            if invalid:
                response = JSONResponse(
                    {"detail": "Browser request rejected"},
                    status_code=403,
                    headers={"Cache-Control": "no-store"},
                )

                await response(scope, receive, send)
                return

        if cookie_auth and token is not None:
            try:
                encoded = token.encode("ascii")

                if (
                    len(encoded) > 256
                    or not encoded
                    or any(
                        byte not in b"ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                        b"abcdefghijklmnopqrstuvwxyz"
                        b"0123456789-_"
                        for byte in encoded
                    )
                ):
                    raise ValueError("Invalid token")

            except (UnicodeError, ValueError):
                response = JSONResponse(
                    {"detail": "Invalid session"},
                    status_code=401,
                )

                await response(scope, receive, send)
                return

            scope = dict(scope)

            scope["headers"] = [
                *scope["headers"],
                (
                    b"authorization",
                    b"Bearer " + encoded,
                ),
            ]

        async def send_response(message):
            if message["type"] == "http.response.start":
                response_headers = list(message.get("headers", []))

                response_headers = [
                    (key, value)
                    for key, value in response_headers
                    if key.lower() != b"cache-control"
                ]

                response_headers.append((b"cache-control", b"no-store"))

                if scope["path"] == "/api/lock" and message["status"] == 200:
                    deletion = JSONResponse({})

                    deletion.delete_cookie(
                        COOKIE_NAME,
                        path="/api",
                        httponly=True,
                        secure=(scope.get("scheme") == "https"),
                        samesite="strict",
                    )

                    response_headers.extend(
                        (key, value)
                        for key, value in deletion.raw_headers
                        if key.lower() == b"set-cookie"
                    )

                message = {
                    **message,
                    "headers": response_headers,
                }

            await send(message)

        await self.app(
            scope,
            receive,
            send_response,
        )
