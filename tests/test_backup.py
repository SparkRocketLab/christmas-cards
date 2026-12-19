import sqlite3

import pytest

from christmas_cards.backup import export_database, import_database
from christmas_cards.book import AddressBook
from christmas_cards.database import sqlite_url
from christmas_cards.domain import Contact, MailingAddress


def sample() -> Contact:
    return Contact(
        name="The Chen Family",
        line1="48 Birch Ave",
        line2="Apt 2",
        city="Ann Arbor",
        region="MI",
        postal_code="48104",
        received_years=(2024, 2026),
        notes="page 3",
    )


def test_export_writes_a_sqlite_file_with_the_address_book(book, tmp_path):
    book.add_contact(sample())
    book.set_return_address(
        MailingAddress(
            name="The Quinn Household",
            line1="1 Main St",
            city="Troy",
            region="MI",
            postal_code="48083",
        )
    )
    destination = tmp_path / "christmas-cards.db"

    export_database(book, destination)

    assert destination.read_bytes().startswith(b"SQLite format 3\x00")
    restored = AddressBook(sqlite_url(destination))
    contact = restored.list_contacts()[0]
    assert contact.Name == "The Chen Family"
    assert contact.ReceivedYears == (2024, 2026)
    assert contact.Notes == "page 3"
    assert restored.get_return_address().Name == "The Quinn Household"


def test_import_replaces_the_current_address_book(book, tmp_path):
    book.add_contact(sample())
    backup = tmp_path / "backup.db"
    export_database(book, backup)

    book.add_contact(
        Contact(
            name="Zoe Abbot",
            line1="9 Oak St",
            city="Troy",
            postal_code="48083",
        )
    )
    book.set_archived(1, True)

    import_database(book, backup)

    names = [contact.Name for contact in book.list_contacts()]
    assert names == ["The Chen Family"]
    assert book.list_contacts(archived=True) == []
    assert book.get_contact(1).ReceivedYears == (2024, 2026)


def test_import_keeps_archived_people_and_the_return_address(book, tmp_path):
    saved = book.add_contact(sample())
    book.set_archived(saved.Id, True)
    book.set_return_address(
        MailingAddress(
            name="The Quinn Household",
            line1="1 Main St",
            city="Troy",
            region="MI",
            postal_code="48083",
        )
    )
    backup = tmp_path / "backup.db"
    export_database(book, backup)

    other = AddressBook(sqlite_url(tmp_path / "other.db"))
    other.add_contact(
        Contact(name="Pat Example", line1="1 Oak St", city="Troy", postal_code="48083")
    )
    import_database(other, backup)

    assert other.list_contacts() == []
    archived = other.list_contacts(archived=True)
    assert [contact.Name for contact in archived] == ["The Chen Family"]
    assert other.get_return_address().Line1 == "1 Main St"


def test_import_rejects_a_file_that_is_not_a_database(book, tmp_path):
    book.add_contact(sample())
    junk = tmp_path / "notes.txt"
    junk.write_text("not a database", encoding="utf-8")

    with pytest.raises(ValueError, match="Christmas Cards database"):
        import_database(book, junk)

    assert book.list_contacts()[0].Name == "The Chen Family"


def test_import_rejects_a_sqlite_file_from_another_app(book, tmp_path):
    book.add_contact(sample())
    other = tmp_path / "other.db"
    connection = sqlite3.connect(other)
    connection.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
    connection.commit()
    connection.close()

    with pytest.raises(ValueError, match="Christmas Cards database"):
        import_database(book, other)

    assert book.list_contacts()[0].Name == "The Chen Family"


def test_import_upgrades_an_older_database(book, tmp_path):
    older = tmp_path / "older.db"
    connection = sqlite3.connect(older)
    connection.executescript(
        """
        CREATE TABLE contacts (
            id INTEGER PRIMARY KEY,
            name VARCHAR NOT NULL,
            line1 VARCHAR NOT NULL,
            line2 VARCHAR NOT NULL,
            city VARCHAR NOT NULL,
            region VARCHAR NOT NULL,
            postal_code VARCHAR NOT NULL,
            country VARCHAR NOT NULL,
            received_card BOOLEAN NOT NULL,
            notes VARCHAR NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        );
        CREATE TABLE return_address (
            id INTEGER PRIMARY KEY,
            name VARCHAR NOT NULL,
            line1 VARCHAR NOT NULL,
            line2 VARCHAR NOT NULL,
            city VARCHAR NOT NULL,
            region VARCHAR NOT NULL,
            postal_code VARCHAR NOT NULL,
            country VARCHAR NOT NULL,
            updated_at DATETIME NOT NULL
        );
        CREATE TABLE alembic_version (
            version_num VARCHAR(32) NOT NULL
        );
        INSERT INTO alembic_version (version_num) VALUES ('0001_initial');
        INSERT INTO contacts (
            id, name, line1, line2, city, region, postal_code, country,
            received_card, notes, created_at, updated_at
        ) VALUES (
            1, 'The Chen Family', '48 Birch Ave', '', 'Ann Arbor', 'MI', '48104', '',
            1, '', '2026-12-01 00:00:00', '2026-12-01 00:00:00'
        );
        """
    )
    connection.commit()
    connection.close()

    import_database(book, older)

    contact = book.get_contact(1)
    assert contact.Name == "The Chen Family"
    assert contact.Archived is False
    assert contact.ReceivedYears == ()
