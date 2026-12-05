import uvicorn

from .main import app


def main():
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8765,
        access_log=False,
        workers=1,
        lifespan="on",
    )


if __name__ == "__main__":
    main()
