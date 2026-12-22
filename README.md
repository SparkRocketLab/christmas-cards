# Christmas Cards

A local address book for the people you send Christmas cards to. It stores names and mailing addresses, records which years a card arrived, and prints recipient and return labels on Avery 5160 or 8160 sheets.

The app stays on your computer. Nothing is sent to a server.

## Desktop app

Download the package for your computer from the project releases. GitHub Actions builds the macOS, Windows, and Linux packages. The Mac builds are ad-hoc signed on GitHub’s runners and do not use an Apple developer account.

- macOS: open the `.dmg` and drag **Christmas Cards** to Applications. This build is ad-hoc signed, so the first launch on a downloaded copy is blocked. Try to open the app, then go to **System Settings > Privacy & Security**, scroll to Security, and click **Open Anyway**. Confirm with your password. After that, the app opens normally.
- Windows: run the installer. If Setup says WebView2 is missing, install the Microsoft Edge WebView2 Runtime, then open Christmas Cards from the Start menu.
- Linux: make the AppImage executable and run it. The window needs GTK 3 and WebKit2GTK. On Debian or Ubuntu: `sudo apt install gir1.2-gtk-3.0 gir1.2-webkit2-4.1`.

The desktop app keeps the address book in your user folder:

- macOS: `~/Library/Application Support/Christmas Cards/cards.db`
- Windows: `%APPDATA%\Christmas Cards\cards.db`
- Linux: `~/.local/share/christmas-cards/cards.db`

Print labels and export a backup from the window; the app asks where to save the file. Import a backup from the Backup page the same way as in the browser.

To build a package on the current computer:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[desktop,packaging]"
python packaging/build.py
```

On Windows, activate with `.venv\Scripts\activate`. A Windows installer also needs [Inno Setup 6](https://jrsoftware.org/isinfo.php). A Linux AppImage needs `appimagetool` on `PATH`.

## Install from source

Python 3.11 or newer is required.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

On Windows, activate the virtualenv with `.venv\Scripts\activate`.

`pip install -e .` is enough if you do not need the tests. The `cards` command is installed either way. `pip install -e ".[desktop]"` also installs the native window, which you can open with `cards-desktop`.

## Run

To open the native window from a source install:

```bash
cards-desktop
```

From the project directory, the browser version is:

```bash
cards serve
```

Open http://127.0.0.1:8765. The server listens only on your machine. Pass `--port` to use a different port.

The first run creates `data/cards.db` in the current directory and applies the database migrations. That file holds your names and addresses, and it is not part of the git repository. Set `CARDS_DATABASE_URL` to store the SQLite file somewhere else:

```bash
export CARDS_DATABASE_URL=sqlite:////Users/you/cards.db
```

## Use the address book

The home page lists everyone who is not archived, sorted by last name. The last name is the last word of the name, so "Ada & Lee Quinn" sorts under Quinn. Search matches the name, any part of the address, or the notes.

Add someone with **Add someone**. A name is required. The street, city, and ZIP can wait. A person without an address is shown as "No address yet" and can still be printed: the label contains only the name, which is useful for a card you hand to someone. If you start an address, the street, city, and ZIP are all required. A United States country line is left off the label.

**Received** is the years a card arrived from that person.

- **Add 2026** (or whichever year it is) records this year on that row and does not move the page.
- Other years are tags in the edit box. The box lists this year and the ten years before it, in order, and leaves out years already selected. Click a year to add it, or click the × on a tag to remove it.
- The pencil opens that box on the list. **Save Changes** or Cancel closes it and leaves the list where you had scrolled. If you close it with the × and something changed, it asks whether to save.
- Click a year chip on the list to remove that year.

The archive button takes someone off the mailing list. Open **Archived** to review those entries and restore one. There is no delete.

**Return address** is the address printed on return labels. Unlike a recipient, it needs a street, city, and ZIP.

**Backup** is a menu of two actions. **Export database** saves the whole address book as a SQLite file named `christmas-cards.db`. That file includes names, addresses, card years, notes, archived people, and the return address. **Import database** replaces the current address book with a file you exported earlier. Confirm the replacement before importing. Export first if you want to keep what is already saved.

Check the people you want, then **Print address labels**. People are checked by default. **Print return labels** repeats your return address. Both downloads are PDFs.

### Print settings

Sheets are Avery 5160 or 8160: US Letter, 30 labels, 3 columns by 10 rows. Each label is 1 inch by 2⅝ inches. Print at **Actual size** (100 percent), with **Fit to page** turned off.

**Skip** is how many labels are already used on the first sheet, from 0 through 29. The name is bold and slightly larger than the street and city. A long address shrinks so it still fits on the label. Notes are stored with the person and are never printed.

## Use the command line

`cards` changes the same database the browser uses.

```bash
cards add --name "The Chen Family" --line1 "48 Birch Ave" --city "Ann Arbor" --region MI --postal 48104 --year 2026
cards add --name "Ada Quinn"
cards list
cards list --year 2026
cards list --no-card
cards list --query Oak
cards edit --id 1 --line1 "50 Birch Ave" --year 2024 --year 2026
cards edit --id 1 --clear-years
cards archive --id 2
cards restore --id 2
cards list --archived
cards labels --output labels.pdf
cards labels --output labels.pdf --id 1 --id 4 --skip 3
cards return-address --name "Your Name" --line1 "1 Main St" --city Troy --region MI --postal 48083
cards return-labels --output return-labels.pdf --count 30 --skip 0
cards export --output christmas-cards.db
cards import --input christmas-cards.db --replace
```

`--year` on `add` can be repeated. On `edit`, the years you pass replace the ones already stored. `labels` prints every active person unless you pass `--id` or `--year`. `export` writes the SQLite database. `import` replaces the current database and needs `--replace`. `cards --help` and `cards <command> --help` list the rest of the options.

## Architecture

Two interfaces share one address book and one label renderer.

```mermaid
flowchart TD
  CLI["cards command"] --> Book["AddressBook"]
  Web["Flask pages"] --> Book
  Book --> Domain["Contact and MailingAddress"]
  Book --> DB[("SQLite")]
  Book --> Migrate["Alembic migrations"]
  CLI --> Labels["Avery 5160 PDF"]
  Web --> Labels
  CLI --> Backup["Database file"]
  Web --> Backup
  Backup --> DB
```

| Piece | Role |
| --- | --- |
| `christmas_cards/domain.py` | `MailingAddress` and `Contact`. Names, address lines, received years, archive flag, and the lines that go on a label. |
| `christmas_cards/book.py` | Loads and saves contacts and the return address. Lists are filtered in Python and sorted by last name. |
| `christmas_cards/models.py` | SQLAlchemy tables: `contacts`, `received_years`, and `return_address`. |
| `christmas_cards/database.py` | Resolves the SQLite URL and runs migrations up to head when the book opens. |
| `alembic/` | Schema migrations. The first creates the tables. The second adds the archive flag and the received-year table. |
| `christmas_cards/labels.py` | Places text on Avery 5160 cells with ReportLab. |
| `christmas_cards/backup.py` | Copies the SQLite database to a file, and restores a file after checking that it is a Christmas Cards database. An older export is migrated after import. |
| `christmas_cards/cli.py` | The `cards` command. |
| `christmas_cards/web.py` | The Flask app, bound to `127.0.0.1`. Templates and CSS live in `christmas_cards/templates` and `christmas_cards/static`. |
| `christmas_cards/desktop.py` | Opens the same pages in a native window and stores the packaged address book in the user data folder. |

A contact's received years are rows in `received_years`, not a single yes/no flag. Archiving sets a flag and leaves the row in the database. The mailing list and label printing skip archived people.

## Tests

```bash
pytest
```
