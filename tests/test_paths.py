import shutil
import sys
from pathlib import Path

from christmas_cards.book import AddressBook
from christmas_cards.database import (
    alembic_ini_path,
    alembic_script_location,
    desktop_database_url,
    migrate,
    resolve_database_url,
    resource_root,
    sqlite_file,
    sqlite_url,
    user_data_dir,
)


def test_user_data_dir_on_macos(tmp_path):
    directory = user_data_dir(platform="darwin", home=tmp_path, environ={})

    assert directory == tmp_path / "Library" / "Application Support" / "Christmas Cards"
    assert not directory.exists()


def test_user_data_dir_on_windows_uses_appdata(tmp_path):
    appdata = tmp_path / "Roaming"
    directory = user_data_dir(
        platform="win32",
        home=tmp_path,
        environ={"APPDATA": str(appdata)},
    )

    assert directory == appdata / "Christmas Cards"
    assert not directory.exists()


def test_user_data_dir_on_windows_falls_back_to_home(tmp_path):
    directory = user_data_dir(platform="win32", home=tmp_path, environ={})

    assert directory == tmp_path / "AppData" / "Roaming" / "Christmas Cards"
    assert not directory.exists()


def test_user_data_dir_on_linux_uses_xdg_data_home(tmp_path):
    xdg = tmp_path / "xdg-data"
    directory = user_data_dir(
        platform="linux",
        home=tmp_path,
        environ={"XDG_DATA_HOME": str(xdg)},
    )

    assert directory == xdg / "christmas-cards"
    assert not directory.exists()


def test_user_data_dir_on_linux_falls_back_to_local_share(tmp_path):
    directory = user_data_dir(platform="linux", home=tmp_path, environ={})

    assert directory == tmp_path / ".local" / "share" / "christmas-cards"
    assert not directory.exists()


def test_resource_root_is_the_project_directory_when_not_frozen():
    root = resource_root()

    assert (root / "alembic.ini").is_file()
    assert (root / "alembic" / "env.py").is_file()
    assert alembic_ini_path() == root / "alembic.ini"
    assert alembic_script_location() == root / "alembic"


def test_resource_root_uses_meipass_when_frozen(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    (tmp_path / "alembic.ini").write_text("[alembic]\n", encoding="utf-8")
    (tmp_path / "alembic").mkdir()

    assert resource_root() == tmp_path
    assert alembic_ini_path() == tmp_path / "alembic.ini"
    assert alembic_script_location() == tmp_path / "alembic"


def test_cli_database_url_uses_the_current_directory(monkeypatch, tmp_path):
    monkeypatch.delenv("CARDS_DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)

    assert sqlite_file(resolve_database_url()) == (tmp_path / "data" / "cards.db").resolve()


def test_desktop_database_url_uses_the_user_data_directory(monkeypatch, tmp_path):
    data_dir = tmp_path / "Christmas Cards"
    monkeypatch.delenv("CARDS_DATABASE_URL", raising=False)
    monkeypatch.setattr("christmas_cards.database.user_data_dir", lambda: data_dir)

    url = desktop_database_url()

    assert sqlite_file(url) == (data_dir / "cards.db").resolve()
    assert not data_dir.exists()


def test_migrate_uses_bundled_alembic_files_when_frozen(monkeypatch, tmp_path):
    bundle = tmp_path / "bundle"
    shutil.copytree(resource_root() / "alembic", bundle / "alembic")
    shutil.copy(resource_root() / "alembic.ini", bundle / "alembic.ini")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    database = tmp_path / "frozen" / "cards.db"

    migrate(sqlite_url(database))
    book = AddressBook(sqlite_url(database))

    assert database.is_file()
    assert book.list_contacts() == []


def test_desktop_database_url_honors_the_environment_override(monkeypatch, tmp_path):
    override = sqlite_url(tmp_path / "custom.db")
    monkeypatch.setenv("CARDS_DATABASE_URL", override)
    monkeypatch.setattr(
        "christmas_cards.database.user_data_dir",
        lambda: Path("/should-not-be-used"),
    )

    assert desktop_database_url() == override
