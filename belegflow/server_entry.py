"""Start the Windows local app on its requested or an available loopback port."""

import argparse
import secrets
from threading import Thread
import time
import webbrowser

import uvicorn

from .launch_runtime import DEFAULT_PORT, LOCAL_HOST, bind_listener, running_port
from .main import DB_PATH, app


def announce(port, open_browser, *, existing=False):
    url = f"http://{LOCAL_HOST}:{port}/ui/"
    print("BelegFlow AI laeuft bereits:" if existing else "BELEGFLOW AI READY", flush=True)
    print(url, flush=True)
    if open_browser:
        def open_local_ui():
            try:
                if webbrowser.open(url):
                    return
            except (OSError, webbrowser.Error):
                pass
            print("Browser bitte mit der angezeigten Adresse oeffnen.", flush=True)

        if existing:
            open_local_ui()
        else:
            Thread(target=open_local_ui, daemon=True).start()


class LaunchServer(uvicorn.Server):
    def __init__(self, config, port, open_browser):
        super().__init__(config)
        self.port = port
        self.open_browser = open_browser

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            announce(self.port, self.open_browser)
            print("Dieses Fenster geoeffnet lassen. Strg+C beendet BelegFlow.", flush=True)


def valid_port(value):
    try:
        port = int(value)
    except ValueError:
        port = 0
    if not 1024 <= port <= 65535:
        raise argparse.ArgumentTypeError("Port muss zwischen 1024 und 65535 liegen.")
    return port


def main():
    parser = argparse.ArgumentParser(description="BelegFlow AI: lokaler Windows-Starter")
    parser.add_argument("--port", type=valid_port, default=DEFAULT_PORT)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    existing = running_port(DB_PATH)
    if existing is not None:
        announce(existing, args.open_browser, existing=True)
        return 0
    try:
        listener = bind_listener(args.port)
    except OSError:
        print("Kein lokaler Port verfuegbar. Kein anderer Dienst wurde beendet.", flush=True)
        return 1
    with listener:
        port = listener.getsockname()[1]
        app.state.local_port = port
        app.state.launch_token = secrets.token_hex(32)
        config = uvicorn.Config(
            app, host=LOCAL_HOST, port=port, access_log=False,
            workers=1, lifespan="on", proxy_headers=False,
        )
        server = LaunchServer(config, port, args.open_browser)
        try:
            server.run(sockets=[listener])
        except SystemExit as error:
            if server.started:
                raise
            # A simultaneous starter may lose the workspace lock just
            # before the first listener begins answering.
            for _ in range(10):
                existing = running_port(DB_PATH)
                if existing is not None:
                    announce(existing, args.open_browser, existing=True)
                    return 0
                time.sleep(0.10)
            print("Arbeitsbereich oder Start nicht verfuegbar. Laufende Programme bleiben unveraendert.", flush=True)
            return error.code or 1
        finally:
            app.state.local_port = DEFAULT_PORT
            app.state.launch_token = None
        return 0 if server.started else 1


if __name__ == "__main__":
    raise SystemExit(main())
