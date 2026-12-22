"""Build both distributions, install the wheel offline and exercise its actual entry point."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile


class DistributionTest(unittest.TestCase):
    def test_build_and_install(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            target = tmp / "installed"
            subprocess.run(
                [sys.executable, "-m", "build", "--no-isolation", "--outdir", folder],
                check=True,
                capture_output=False,
            )
            (wheel,) = tmp.glob("*.whl")
            with ZipFile(wheel) as archive:
                (notice,) = [p for p in archive.namelist() if p.endswith("/licenses/LICENSE")]
                self.assertEqual(
                    archive.read(notice).decode().splitlines(),
                    Path("LICENSE").read_text(encoding="utf8").splitlines(),
                )
            self.assertEqual(len(list(tmp.glob("*.tar.gz"))), 1)
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pip",
                    "install",
                    "--no-index",
                    "--no-deps",
                    "--target",
                    str(target),
                    str(wheel),
                ],
                check=True,
            )
            env = dict(os.environ, PYTHONPATH=str(target), PYTHONUTF8="1", PYTHONNOUSERSITE="1")
            code = "from text_cleaner import normalize; print(normalize('Ａ  B')); print(normalize('  '))"
            output = subprocess.check_output(
                [sys.executable, "-S", "-c", code], cwd=tmp, env=env, encoding="utf8"
            )
            self.assertEqual(output, "A B\n\n")
            name = "clean-text.exe" if os.name == "nt" else "clean-text"
            (cli,) = target.rglob(name)
            output = subprocess.check_output(
                [str(cli), "--casefold", " Ｈi  世界 "], cwd=tmp, env=env, encoding="utf8"
            )
            self.assertEqual(output.strip(), "hi 世界")
