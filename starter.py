"""List and export independent templates. Python 3.10+, Git, no external dependencies."""

import argparse
import subprocess
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
TEMPLATES = {
    p.name.removesuffix("-starter"): p
    for p in ROOT.glob("*/*-starter")
    if (p / "requirements.txt").is_file()
}


def create(name, target):
    source = TEMPLATES[name].relative_to(ROOT).as_posix()
    if target.exists():
        raise FileExistsError(f"Destination already exists: {target}")
    # HEAD intentionally excludes local secrets, edits, caches and generated artifacts.
    archive = subprocess.check_output(
        ["git", "archive", "--format=zip", f"HEAD:{source}"], cwd=ROOT
    )
    target.mkdir(parents=True, exist_ok=False)
    with ZipFile(BytesIO(archive)) as z:
        z.extractall(target)
    print(target.resolve())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name", nargs="?", choices=sorted(TEMPLATES))
    parser.add_argument("target", nargs="?", type=Path)
    args = parser.parse_args()
    if args.name is None:
        for key, folder in sorted(TEMPLATES.items()):
            print(f"{key:20} {folder.relative_to(ROOT)}")
    elif args.target is None:
        parser.error("Specify a new directory")
    else:
        create(args.name, args.target)
