import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


ALLOWED_COMMANDS = (
    (sys.executable, "-m", "pip", "check"),
    (
        sys.executable,
        "-m",
        "unittest",
        "discover",
        "-s",
        "tests",
        "-p",
        "test_*.py",
        "-v",
    ),
)


def run_check(name, command, timeout):
    if tuple(command) not in ALLOWED_COMMANDS:
        raise ValueError("Unapproved quality command")

    if not Path(command[0]).is_absolute():
        raise ValueError("Executable must be absolute")
    started = time.monotonic()

    print("\n===", name, "===", flush=True)

    try:
        with TemporaryDirectory(prefix="belegflow-quality-") as directory:
            # Protect the real workspace even if a future test uses app defaults.
            env = {
                **os.environ,
                "LOCALAPPDATA": str(Path(directory) / "appdata"),
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            # Exact command allowlist checked above.
            result = subprocess.run(  # noqa: S603
                command,
                cwd=ROOT,
                env=env,
                shell=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )

        print(result.stdout)

        if result.stderr:
            print(result.stderr)

        passed = result.returncode == 0

        return {
            "name": name,
            "passed": passed,
            "exit_code": result.returncode,
            "duration_seconds": round(
                time.monotonic() - started,
                2,
            ),
        }

    except subprocess.TimeoutExpired:
        return {
            "name": name,
            "passed": False,
            "error": "TIMEOUT",
        }


def main():
    checks = [
        (
            "Dependency consistency",
            [sys.executable, "-m", "pip", "check"],
            120,
        ),
        (
            "Persistent regression suite",
            [
                sys.executable,
                "-m",
                "unittest",
                "discover",
                "-s",
                "tests",
                "-p",
                "test_*.py",
                "-v",
            ],
            300,
        ),
    ]

    results = [run_check(name, command, timeout) for name, command, timeout in checks]

    report = {
        "project": "BelegFlow AI",
        "created_at": datetime.now().isoformat(),
        "scope": "Baseline regression",
        "checks": results,
        "passed": all(item["passed"] for item in results),
        "release_ready": False,
        "pending": [
            "Authenticated functional API workflows",
            "Browser end-to-end testing",
            "Recovery testing",
            "Dependency vulnerability audit",
        ],
    }

    directory = ROOT / "reports"
    directory.mkdir(exist_ok=True)

    destination = directory / (
        "M7_2A_quality_gate_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json"
    )

    destination.write_text(
        json.dumps(
            report,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n=== QUALITY GATE SUMMARY ===")

    for item in results:
        print(item["name"] + ": " + ("PASS" if item["passed"] else "FAIL"))

    print("Report:", destination)

    print("BASELINE QUALITY GATE: " + ("PASS" if report["passed"] else "FAIL"))

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
