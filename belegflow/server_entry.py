import uvicorn

from .main import DB_PATH, app
from .workspace_lock import workspace_lock, WorkspaceBusyError


def main():
    try:
        with workspace_lock(DB_PATH):
            uvicorn.run(
                app,
                host="127.0.0.1",
                port=8765,
                access_log=False,
                workers=1,
            )
    except WorkspaceBusyError:
        print("Workspace locked. Close the maintenance center.")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
