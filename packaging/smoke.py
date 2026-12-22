"""Start a packaged build and confirm it can serve the address book."""

from __future__ import annotations

import os
import platform
import subprocess
import tempfile
from pathlib import Path

from christmas_cards.database import sqlite_url

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
APP_NAME = "Christmas Cards"


def main() -> int:
    binary = packaged_binary()
    with tempfile.TemporaryDirectory() as folder:
        database = Path(folder) / "cards.db"
        env = os.environ.copy()
        env["CARDS_DATABASE_URL"] = sqlite_url(database)
        subprocess.run([str(binary), "--smoke"], check=True, env=env)
        if not database.is_file():
            raise SystemExit(f"{binary} did not create {database}")
    print(f"Smoke test passed for {binary}")
    return 0


def packaged_binary() -> Path:
    system = platform.system()
    if system == "Darwin":
        path = DIST / f"{APP_NAME}.app" / "Contents" / "MacOS" / APP_NAME
    elif system == "Windows":
        path = DIST / APP_NAME / f"{APP_NAME}.exe"
    else:
        path = DIST / APP_NAME / APP_NAME
    if not path.is_file():
        raise SystemExit(f"Missing packaged binary at {path}")
    return path


if __name__ == "__main__":
    raise SystemExit(main())
