import os
import subprocess
import sys
from pathlib import Path

from christmas_cards.database import sqlite_file, sqlite_url
from christmas_cards.desktop import (
    InstanceLock,
    free_port,
    main,
    prepare_desktop_environment,
    start_local_server,
    wait_for_server,
)


def test_prepare_desktop_environment_uses_the_user_database(monkeypatch, tmp_path):
    data_dir = tmp_path / "Christmas Cards"
    monkeypatch.delenv("CARDS_DATABASE_URL", raising=False)
    monkeypatch.setattr("christmas_cards.desktop.user_data_dir", lambda: data_dir)
    monkeypatch.setattr("christmas_cards.database.user_data_dir", lambda: data_dir)

    url = prepare_desktop_environment()

    assert sqlite_file(url) == (data_dir / "cards.db").resolve()
    assert os.environ["CARDS_DATABASE_URL"] == url
    assert data_dir.is_dir()


def test_prepare_desktop_environment_honors_the_environment_override(monkeypatch, tmp_path):
    override = sqlite_url(tmp_path / "custom.db")
    monkeypatch.setenv("CARDS_DATABASE_URL", override)
    monkeypatch.setattr("christmas_cards.desktop.user_data_dir", lambda: tmp_path / "unused")

    assert prepare_desktop_environment() == override


def test_instance_lock_allows_only_one_holder(tmp_path):
    path = tmp_path / "christmas-cards.lock"
    first = InstanceLock(path)
    assert first.acquire() is True

    blocked = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from pathlib import Path\n"
                "from christmas_cards.desktop import InstanceLock\n"
                f"print(InstanceLock(Path({str(path)!r})).acquire())\n"
            ),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert blocked.stdout.strip() == "False"

    first.release()
    second = InstanceLock(path)
    assert second.acquire() is True
    second.release()


def test_smoke_check_creates_the_user_database(monkeypatch, tmp_path):
    data_dir = tmp_path / "Christmas Cards"
    monkeypatch.delenv("CARDS_DATABASE_URL", raising=False)
    monkeypatch.setattr("christmas_cards.desktop.user_data_dir", lambda: data_dir)
    monkeypatch.setattr("christmas_cards.database.user_data_dir", lambda: data_dir)

    assert main(["--smoke"]) == 0
    assert (data_dir / "cards.db").is_file()


def test_local_server_serves_the_address_book(tmp_path):
    url = sqlite_url(tmp_path / "cards.db")
    port = free_port()
    server = start_local_server(url, port)
    try:
        wait_for_server(f"http://127.0.0.1:{port}/")
        assert (tmp_path / "cards.db").is_file()
    finally:
        server.stop()
