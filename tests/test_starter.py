"""Non-interactive Windows batch checks, without a data workspace or browser."""

import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@unittest.skipUnless(os.name == "nt", "Windows batch launcher")
class StarterTests(unittest.TestCase):
    def run_starter(self, caller, starter, *args):
        env = {**os.environ, "LOCALAPPDATA": str(caller / "isolated app data")}
        return subprocess.run(
            [os.environ["ComSpec"], "/d", "/v:on", "/c", str(starter), *args],
            cwd=caller, env=env, timeout=15, capture_output=True,
            encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
        )

    def test_check_help_and_unknown_flags_without_workspace(self):
        with TemporaryDirectory(prefix="belegflow starter !-") as directory:
            caller = Path(directory)
            starter = ROOT / "start.bat"
            expected = (
                (("--check-only",), 0, "Laufzeitcheck bestanden"),
                (("--help",), 0, "--check-only"),
                (("--bogus",), 2, "Unbekannte"),
                (("--check-only", "--bogus"), 2, "Unbekannte"),
            )
            for flags, code, message in expected:
                with self.subTest(flags=flags):
                    run = self.run_starter(caller, starter, *flags)
                    self.assertEqual(run.returncode, code, (run.stdout, run.stderr))
                    self.assertIn(message, run.stdout + run.stderr)
            self.assertFalse((caller / "isolated app data").exists())

    def test_check_only_does_not_create_missing_environment(self):
        with TemporaryDirectory(prefix="belegflow starter !-") as directory:
            caller = Path(directory)
            shutil.copyfile(ROOT / "start.bat", caller / "start.bat")
            run = self.run_starter(caller, "start.bat", "--check-only")
            self.assertEqual(run.returncode, 1, (run.stdout, run.stderr))
            self.assertIn(".venv fehlt", run.stderr)
            self.assertFalse((caller / ".venv").exists())
            self.assertFalse((caller / "isolated app data").exists())


if __name__ == "__main__":
    unittest.main()
