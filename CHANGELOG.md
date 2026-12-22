# Changelog

## Unreleased

## 0.2.0 — 2026-12-22

### Added

- Year buttons in the edit box for this year and the ten years before it, leaving out years already selected.
- A native desktop window, opened with `cards-desktop`.
- Packaged builds for macOS, Windows, and Linux. GitHub Actions builds them on each push to `main`.
- A user-folder database for the packaged app: Application Support on macOS, `%APPDATA%` on Windows, and `~/.local/share/christmas-cards` on Linux.
- Ad-hoc signing for the Mac app. A downloaded copy needs **System Settings > Privacy & Security > Open Anyway** on the first launch.

### Changed

- The edit popup saves with **Save Changes**. Closing it with the × asks whether to save when the address has unsaved changes.
- The app icon is the holly envelope artwork. The window header, favicon, and colors follow that icon: burgundy header, holly-green actions, berry-red archive, and a cream page.

### Fixed

- Linux packaging installs the GObject introspection headers that current PyGObject needs.

## 0.1.0 — 2026-12-19

### Added

- An address book of names and mailing addresses, stored in a local SQLite file.
- Received years for each person, kept as separate rows rather than a single yes or no.
- Archive and restore. Archived people stay in the database and stay off the mailing list and the labels. There is no delete.
- Search across the name, the address, and the notes.
- Sorting by the last word of the name.
- Avery 5160 and 8160 label PDFs, including a skip count for labels already used on the sheet.
- A return address, and sheets of return labels.
- A local browser at `http://127.0.0.1:8765`, and a `cards` command that uses the same database.
- A backup page and matching commands to export the database and replace it from an earlier export.
- A CSV copy of the current list.
- Editing an address in a popup on the list, without losing the scroll position.
