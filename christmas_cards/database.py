"""SQLite location and Alembic migrations."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import URL, make_url

APP_FOLDER_MAC = "Christmas Cards"
APP_FOLDER_WINDOWS = "Christmas Cards"
APP_FOLDER_LINUX = "christmas-cards"


def sqlite_url(path: Path) -> str:
    absolute = path.expanduser().resolve()
    return URL.create("sqlite", database=absolute.as_posix()).render_as_string(hide_password=False)


def sqlite_file(database_url: str) -> Path | None:
    parsed = make_url(database_url)
    if parsed.drivername != "sqlite" or not parsed.database or parsed.database == ":memory:":
        return None
    return Path(parsed.database)


def resource_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[1]


def alembic_ini_path() -> Path:
    return resource_root() / "alembic.ini"


def alembic_script_location() -> Path:
    return resource_root() / "alembic"


def user_data_dir(
    *,
    platform: str | None = None,
    home: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Path:
    system = platform if platform is not None else sys.platform
    root = home if home is not None else Path.home()
    env = environ if environ is not None else os.environ
    if system == "darwin":
        return root / "Library" / "Application Support" / APP_FOLDER_MAC
    if system == "win32":
        appdata = env.get("APPDATA")
        base = Path(appdata) if appdata else root / "AppData" / "Roaming"
        return base / APP_FOLDER_WINDOWS
    xdg = env.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else root / ".local" / "share"
    return base / APP_FOLDER_LINUX


def resolve_database_url() -> str:
    configured = os.environ.get("CARDS_DATABASE_URL")
    if configured:
        return configured
    return sqlite_url(Path.cwd() / "data" / "cards.db")


def desktop_database_url() -> str:
    configured = os.environ.get("CARDS_DATABASE_URL")
    if configured:
        return configured
    return sqlite_url(user_data_dir() / "cards.db")


def migrate(database_url: str) -> None:
    destination = sqlite_file(database_url)
    if destination is not None:
        destination.parent.mkdir(parents=True, exist_ok=True)
    os.environ["CARDS_DATABASE_URL"] = database_url
    configuration = Config(str(alembic_ini_path()))
    configuration.set_main_option("script_location", str(alembic_script_location()))
    command.upgrade(configuration, "head")
