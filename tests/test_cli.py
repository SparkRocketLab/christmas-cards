import pytest

from christmas_cards.cli import main


def test_help_does_not_create_a_database(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as caught:
        main(["--help"])

    assert caught.value.code == 0
    assert not (tmp_path / "data" / "cards.db").exists()


def test_add_list_labels_edit_and_remove(database_url, tmp_path, capsys):
    assert main(
        [
            "add",
            "--name",
            "The Chen Family",
            "--line1",
            "48 Birch Ave",
            "--line2",
            "Apt 2",
            "--city",
            "Ann Arbor",
            "--region",
            "MI",
            "--postal",
            "48104",
            "--year",
            "2024",
            "--year",
            "2026",
            "--notes",
            "page 2",
        ]
    ) == 0
    assert main(
        [
            "add",
            "--name",
            "Zoe Abbot",
            "--line1",
            "9 Oak St",
            "--city",
            "Troy",
            "--region",
            "MI",
            "--zip",
            "48083",
        ]
    ) == 0

    assert main(["list"]) == 0
    listed = capsys.readouterr().out
    assert "The Chen Family" in listed
    assert "Zoe Abbot" in listed
    assert "2024, 2026" in listed

    assert main(["list", "--year", "2024"]) == 0
    received_only = capsys.readouterr().out
    assert "The Chen Family" in received_only
    assert "Zoe Abbot" not in received_only

    destination = tmp_path / "labels.pdf"
    assert main(["labels", "--output", str(destination), "--year", "2024"]) == 0
    pdf = destination.read_bytes()
    assert pdf.startswith(b"%PDF")
    assert b"The Chen Family" in pdf
    assert b"Zoe Abbot" not in pdf

    assert main(["edit", "--id", "1", "--clear-years", "--line1", "50 Birch Ave"]) == 0
    assert main(["list", "--no-card"]) == 0
    edited = capsys.readouterr().out
    assert "50 Birch Ave" in edited
    assert "The Chen Family" in edited

    assert main(["archive", "--id", "2"]) == 0
    assert "Archived Zoe Abbot." in capsys.readouterr().out
    assert main(["list"]) == 0
    remaining = capsys.readouterr().out
    assert "Zoe Abbot" not in remaining
    assert "The Chen Family" in remaining

    assert main(["list", "--archived"]) == 0
    archived = capsys.readouterr().out
    assert "Zoe Abbot" in archived
    assert "The Chen Family" not in archived

    assert main(["restore", "--id", "2"]) == 0
    assert main(["list"]) == 0
    restored = capsys.readouterr().out
    assert "Zoe Abbot" in restored


def test_labels_report_an_empty_book(database_url, tmp_path, capsys):
    code = main(["labels", "--output", str(tmp_path / "labels.pdf")])

    assert code == 1
    assert "no addresses match" in capsys.readouterr().err.lower()


def test_return_labels_require_a_saved_return_address(database_url, tmp_path, capsys):
    destination = tmp_path / "return.pdf"
    missing = main(["return-labels", "--output", str(destination)])
    assert missing == 1
    assert "return address" in capsys.readouterr().err.lower()

    assert main(
        [
            "return-address",
            "--name",
            "The Quinn Household",
            "--line1",
            "1 Main St",
            "--city",
            "Troy",
            "--region",
            "MI",
            "--postal",
            "48083",
        ]
    ) == 0
    assert main(["return-labels", "--output", str(destination), "--count", "10", "--skip", "2"]) == 0
    pdf = destination.read_bytes()
    assert pdf.startswith(b"%PDF")
    assert b"The Quinn Household" in pdf


def test_export_and_import_round_trip_the_database(database_url, tmp_path, capsys):
    assert main(
        [
            "add",
            "--name",
            "The Chen Family",
            "--line1",
            "48 Birch Ave",
            "--city",
            "Ann Arbor",
            "--postal",
            "48104",
            "--year",
            "2026",
        ]
    ) == 0
    backup = tmp_path / "christmas-cards.db"
    assert main(["export", "--output", str(backup)]) == 0
    assert "Wrote" in capsys.readouterr().out
    assert backup.read_bytes().startswith(b"SQLite format 3\x00")

    assert main(
        [
            "add",
            "--name",
            "Zoe Abbot",
            "--line1",
            "9 Oak St",
            "--city",
            "Troy",
            "--postal",
            "48083",
        ]
    ) == 0
    assert main(["import", "--input", str(backup)]) == 1
    assert "replace" in capsys.readouterr().err.lower()

    assert main(["import", "--input", str(backup), "--replace"]) == 0
    assert "Imported" in capsys.readouterr().out
    assert main(["list"]) == 0
    listed = capsys.readouterr().out
    assert "The Chen Family" in listed
    assert "Zoe Abbot" not in listed


def test_import_rejects_a_missing_file(database_url, tmp_path, capsys):
    missing = tmp_path / "missing.db"
    code = main(["import", "--input", str(missing), "--replace"])

    assert code == 1
    assert "missing.db" in capsys.readouterr().err
