"""Save the address book to a SQLite file, and restore it from one."""

from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

from christmas_cards.book import AddressBook
from christmas_cards.database import sqlite_file

SQLITE_HEADER = b"SQLite format 3\x00"
REQUIRED_TABLES = {"contacts", "return_address", "alembic_version"}
BACKUP_FILENAME = "christmas-cards.db"


def export_database(book: AddressBook, destination: Path) -> None:
    source = _database_path(book)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    _copy_sqlite(source, destination)


def snapshot_bytes(book: AddressBook) -> bytes:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / BACKUP_FILENAME
        export_database(book, path)
        return path.read_bytes()


def import_database(book: AddressBook, source: Path) -> None:
    source = Path(source)
    if not source.is_file():
        raise ValueError(f"No database file at {source}.")
    _validate_backup(source)
    destination = _database_path(book)
    book.close()
    try:
        _copy_sqlite(source, destination)
    finally:
        book.reopen()


def _database_path(book: AddressBook) -> Path:
    path = sqlite_file(book.DatabaseUrl)
    if path is None:
        raise ValueError("This address book cannot be saved to a file.")
    return path


def _copy_sqlite(source: Path, destination: Path) -> None:
    source_connection = sqlite3.connect(source)
    destination_connection = sqlite3.connect(destination)
    try:
        source_connection.backup(destination_connection)
        destination_connection.commit()
    finally:
        destination_connection.close()
        source_connection.close()


def _validate_backup(path: Path) -> None:
    with path.open("rb") as handle:
        header = handle.read(len(SQLITE_HEADER))
    if header != SQLITE_HEADER:
        raise ValueError("That file is not a Christmas Cards database.")
    try:
        connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            tables = {
                row[0]
                for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            }
        finally:
            connection.close()
    except sqlite3.Error as error:
        raise ValueError("That file is not a Christmas Cards database.") from error
    if not REQUIRED_TABLES <= tables:
        raise ValueError("That file is not a Christmas Cards database.")
