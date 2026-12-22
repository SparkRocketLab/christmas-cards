import re


def test_empty_home_explains_the_label_stock(client):
    body = client.get("/").get_data(as_text=True)

    assert "No one is in the address book yet." in body
    assert "Add someone" in body
    assert "5160" in body
    assert "Actual size" in body


def test_home_page_shows_the_holly_icon(client):
    body = client.get("/").get_data(as_text=True)

    assert 'rel="icon"' in body
    assert "icon.png" in body
    assert 'class="brand-mark"' in body
    assert "<img" in body
    assert ">C</span>" not in body


def test_favicon_returns_the_icon(client):
    response = client.get("/favicon.ico")

    assert response.status_code == 200
    assert response.mimetype.startswith("image/")
    assert response.data[:8] == b"\x89PNG\r\n\x1a\n" or response.data[:4] == b"\x00\x00\x01\x00"


def test_add_edit_toggle_search_and_delete(client):
    created = client.post(
        "/contacts",
        data={
            "name": "The Chen Family",
            "line1": "48 Birch Ave",
            "line2": "Apt 2",
            "city": "Ann Arbor",
            "region": "MI",
            "postal_code": "48104",
            "country": "",
            "notes": "neighbors",
            "years": "2026, 2024",
        },
        follow_redirects=True,
    )
    assert created.status_code == 200
    created_body = created.get_data(as_text=True)
    assert "The Chen Family" in created_body
    assert "2024" in created_body
    assert "2026" in created_body
    assert 'aria-label="Edit The Chen Family"' in created_body
    assert 'aria-label="Archive The Chen Family"' in created_body
    assert ">Edit<" not in created_body
    assert ">Remove<" not in created_body
    assert "48 Birch Ave, Apt 2<br>Ann Arbor, MI 48104" in created_body

    client.post(
        "/contacts",
        data={
            "name": "Zoe Abbot",
            "line1": "9 Oak St",
            "city": "Troy",
            "region": "MI",
            "postal_code": "48083",
        },
        follow_redirects=True,
    )

    received = client.get("/?received=yes").get_data(as_text=True)
    assert "The Chen Family" in received
    assert "Zoe Abbot" not in received

    one_year = client.get("/?year=2024").get_data(as_text=True)
    assert "The Chen Family" in one_year
    assert "Zoe Abbot" not in one_year

    searched = client.get("/?q=Oak").get_data(as_text=True)
    assert "Zoe Abbot" in searched
    assert "The Chen Family" not in searched

    home = client.get("/").get_data(as_text=True)
    assert 'id="edit-dialog"' in home
    assert "edit-link" in home
    assert 'id="edit-dismiss"' in home
    assert 'aria-label="Cancel editing"' in home
    assert ">Save Changes<" in home
    assert 'id="unsaved-dialog"' in home
    assert "Save changes?" in home

    edit_form = client.get("/contacts/1/edit").get_data(as_text=True)
    assert 'value="The Chen Family"' in edit_form
    assert 'aria-label="Remove 2024"' in edit_form
    assert 'aria-label="Remove 2026"' in edit_form
    assert 'id="year-choices"' in edit_form
    assert 'id="year-entry"' not in edit_form
    assert "<strong>The Chen Family</strong>" in edit_form

    edit_data = client.get("/contacts/1/edit", headers={"Accept": "application/json"})
    assert edit_data.status_code == 200
    assert edit_data.json["name"] == "The Chen Family"
    assert edit_data.json["years"] == "2024, 2026"
    assert edit_data.json["notes"] == "neighbors"

    edited = client.post(
        "/contacts/1",
        data={
            "name": "The Chen Household",
            "line1": "50 Birch Ave",
            "line2": "",
            "city": "Ann Arbor",
            "region": "MI",
            "postal_code": "48104",
            "years": "2024, 2026",
        },
        follow_redirects=True,
    )
    assert "The Chen Household" in edited.get_data(as_text=True)
    assert "50 Birch Ave" in edited.get_data(as_text=True)

    json_edit = client.post(
        "/contacts/1",
        data={
            "name": "The Chen Household",
            "line1": "52 Birch Ave",
            "city": "Ann Arbor",
            "region": "MI",
            "postal_code": "48104",
            "years": "2024, 2026",
            "notes": "neighbors",
        },
        headers={"Accept": "application/json"},
    )
    assert json_edit.status_code == 200
    assert json_edit.json["message"] == "Updated The Chen Household."
    assert json_edit.json["line1"] == "52 Birch Ave"
    assert "52 Birch Ave" in client.get("/").get_data(as_text=True)

    invalid = client.post(
        "/contacts/1",
        data={"name": "  ", "line1": "52 Birch Ave", "city": "Ann Arbor", "postal_code": "48104"},
        headers={"Accept": "application/json"},
    )
    assert invalid.status_code == 400
    assert invalid.json["errors"] == ["A name is required."]

    cleared = client.post(
        "/contacts/1/years",
        data={"year": "2026", "remove": "yes", "return_to": "/"},
        follow_redirects=True,
    )
    assert 'aria-label="Remove 2026 for The Chen Household"' not in cleared.get_data(as_text=True)
    assert 'aria-label="Remove 2024 for The Chen Household"' in cleared.get_data(as_text=True)

    archived = client.post("/contacts/2/archive", follow_redirects=True)
    archived_body = archived.get_data(as_text=True)
    assert "Archived Zoe Abbot." in archived_body
    assert "9 Oak St" not in archived_body
    assert "The Chen Household" in archived_body

    review = client.get("/archive").get_data(as_text=True)
    assert "Zoe Abbot" in review
    assert 'aria-label="Restore Zoe Abbot"' in review
    assert "The Chen Household" not in review

    restored = client.post("/contacts/2/restore", follow_redirects=True)
    restored_body = restored.get_data(as_text=True)
    assert "Restored Zoe Abbot." in restored_body
    assert "9 Oak St" not in restored_body
    assert "Zoe Abbot" in client.get("/").get_data(as_text=True)


def test_a_person_can_be_added_before_the_address_is_known(client):
    created = client.post("/contacts", data={"name": "Ada Quinn"}, follow_redirects=True)
    body = created.get_data(as_text=True)

    assert "Ada Quinn" in body
    assert "No address yet" in body
    assert 'value="1" form="print-form" checked' in body

    partial = client.post(
        "/contacts",
        data={"name": "Pat Example", "line1": "1 Oak St"},
    )
    assert partial.status_code == 400
    assert "A city is required." in partial.get_data(as_text=True)
    assert "A postal code is required." in partial.get_data(as_text=True)

    pdf = client.post("/labels/addresses", data={"contact_id": "1", "skip": "0"})
    assert pdf.status_code == 200
    assert pdf.mimetype == "application/pdf"
    assert b"Ada Quinn" in pdf.data


def test_add_requires_a_name(client):
    response = client.post(
        "/contacts",
        data={
            "name": "  ",
            "line1": "48 Birch Ave",
            "city": "Ann Arbor",
            "postal_code": "48104",
        },
    )

    assert response.status_code == 400
    assert "A name is required." in response.get_data(as_text=True)


def test_address_labels_pdf(client):
    client.post(
        "/contacts",
        data={
            "name": "The Chen Family",
            "line1": "48 Birch Ave",
            "city": "Ann Arbor",
            "region": "MI",
            "postal_code": "48104",
        },
    )

    missing = client.post("/labels/addresses", data={"skip": "0"})
    assert missing.status_code == 400
    assert "Choose at least one person." in missing.get_data(as_text=True)

    unknown = client.post("/labels/addresses", data={"contact_id": "99"})
    assert unknown.status_code == 400

    pdf = client.post("/labels/addresses", data={"contact_id": "1", "skip": "0"})
    assert pdf.status_code == 200
    assert pdf.mimetype == "application/pdf"
    assert pdf.data.startswith(b"%PDF")
    assert b"The Chen Family" in pdf.data


def test_return_labels(client):
    needs_address = client.post("/labels/return", data={"count": "30"}, follow_redirects=True)
    assert "Add a return address before printing return labels." in needs_address.get_data(as_text=True)

    saved = client.post(
        "/return-address",
        data={
            "name": "The Quinn Household",
            "line1": "1 Main St",
            "city": "Troy",
            "region": "MI",
            "postal_code": "48083",
        },
        follow_redirects=True,
    )
    assert "The Quinn Household" in saved.get_data(as_text=True)

    pdf = client.post("/labels/return", data={"count": "10", "skip": "0"})
    assert pdf.status_code == 200
    assert pdf.mimetype == "application/pdf"
    assert b"The Quinn Household" in pdf.data


def test_archive_confirms_without_reloading_the_list(client):
    created = client.post(
        "/contacts",
        data={
            "name": "Pat Example",
            "line1": "1 Oak St",
            "city": "Troy",
            "region": "MI",
            "postal_code": "48083",
        },
        follow_redirects=True,
    )
    page = created.get_data(as_text=True)
    assert 'class="archive-form"' in page
    contact_id = re.search(r"/contacts/(\d+)/archive", page).group(1)

    response = client.post(
        f"/contacts/{contact_id}/archive",
        headers={"Accept": "application/json"},
    )

    assert response.status_code == 200
    assert response.is_json
    assert response.json["message"] == "Archived Pat Example."
    assert response.json["total"] == 0
    home = client.get("/").get_data(as_text=True)
    assert "1 Oak St" not in home
    assert "Archived Pat Example." not in home


def test_adding_a_year_updates_the_row_without_reloading(client):
    from datetime import datetime

    year = datetime.now().year
    created = client.post(
        "/contacts",
        data={
            "name": "Pat Example",
            "line1": "1 Oak St",
            "city": "Troy",
            "region": "MI",
            "postal_code": "48083",
        },
        follow_redirects=True,
    )
    page = created.get_data(as_text=True)
    assert 'class="year-form"' in page
    contact_id = re.search(r"/contacts/(\d+)/years", page).group(1)

    response = client.post(
        f"/contacts/{contact_id}/years",
        data={"year": str(year), "return_to": "/"},
        headers={"Accept": "application/json"},
    )

    assert response.status_code == 200
    assert response.json["years"] == [year]
    assert response.json["name"] == "Pat Example"
    assert response.json["received_count"] == 1
    home = client.get("/").get_data(as_text=True)
    assert f'aria-label="Remove {year} for Pat Example"' in home
    assert f'aria-label="Add {year} for Pat Example"' not in home


def test_missing_contact_is_a_404(client):
    assert client.post("/contacts/5/delete").status_code == 404
    assert client.post("/contacts/5/archive").status_code == 404
    assert client.get("/contacts/5/edit").status_code == 404


def test_a_card_year_must_be_a_whole_number(client):
    response = client.post(
        "/contacts",
        data={
            "name": "The Chen Family",
            "line1": "48 Birch Ave",
            "city": "Ann Arbor",
            "postal_code": "48104",
            "years": "next year",
        },
    )

    assert response.status_code == 400
    assert "A card year must be a whole number." in response.get_data(as_text=True)


def test_the_year_box_only_accepts_the_last_ten_years(client):
    from datetime import datetime

    latest = datetime.now().year
    earliest = latest - 10
    form = client.get("/contacts/new").get_data(as_text=True)
    assert 'id="year-entry"' not in form
    assert 'id="year-choices"' in form
    for year in range(earliest, latest + 1):
        assert f'aria-label="Add {year}"' in form
    assert f'aria-label="Add {earliest - 1}"' not in form
    assert f'aria-label="Add {latest + 1}"' not in form

    home = client.get("/").get_data(as_text=True)
    assert 'id="year-choices"' in home
    assert 'id="year-entry"' not in home

    for year in (latest + 1, earliest - 1):
        response = client.post(
            "/contacts",
            data={
                "name": "The Chen Family",
                "line1": "48 Birch Ave",
                "city": "Ann Arbor",
                "postal_code": "48104",
                "years": str(year),
            },
        )
        assert response.status_code == 400
        assert f"A card year must be from {earliest} through {latest}." in response.get_data(as_text=True)


def test_the_year_box_hides_years_that_are_already_selected(client):
    from datetime import datetime

    latest = datetime.now().year
    earlier = latest - 2
    client.post(
        "/contacts",
        data={
            "name": "The Chen Family",
            "line1": "48 Birch Ave",
            "city": "Ann Arbor",
            "postal_code": "48104",
            "years": f"{earlier}, {latest}",
        },
    )

    form = client.get("/contacts/1/edit").get_data(as_text=True)
    assert f'aria-label="Remove {earlier}"' in form
    assert f'aria-label="Remove {latest}"' in form
    assert f'aria-label="Add {earlier}"' not in form
    assert f'aria-label="Add {latest}"' not in form
    assert f'aria-label="Add {latest - 1}"' in form

    rejected = client.post(
        "/contacts",
        data={
            "name": "  ",
            "years": f"{earlier}, {latest}",
        },
    )
    again = rejected.get_data(as_text=True)
    assert rejected.status_code == 400
    assert f'aria-label="Remove {earlier}"' in again
    assert f'aria-label="Add {earlier}"' not in again
    assert f'aria-label="Add {latest}"' not in again
    assert f'aria-label="Add {latest - 1}"' in again


def test_the_edit_popup_asks_before_discarding_unsaved_changes(client):
    client.post("/contacts", data={"name": "Ada Quinn"})
    page = client.get("/").get_data(as_text=True)

    assert ">Save Changes<" in page
    assert 'id="unsaved-dialog"' in page
    assert "Save changes?" in page
    assert 'id="unsaved-save"' in page
    assert 'id="unsaved-discard"' in page
    assert 'id="unsaved-keep"' in page
    assert "Save address" not in page


def test_csv_export_opens_from_the_list_and_quotes_commas(client):
    page = client.get("/").get_data(as_text=True)
    assert 'id="export-csv"' in page
    assert 'id="csv-dialog"' in page

    client.post(
        "/contacts",
        data={
            "name": "Ada, Quinn",
            "line1": "12 Maple St",
            "line2": "Apt 2",
            "city": "Troy",
            "region": "MI",
            "postal_code": "48083",
            "notes": "front porch",
            "years": "2024, 2026",
        },
    )

    exported = client.get("/export.csv")
    text = exported.get_data(as_text=True)

    assert exported.status_code == 200
    assert exported.mimetype == "text/csv"
    assert text.startswith("Name,Address\n")
    assert '"Ada, Quinn","12 Maple St, Apt 2, Troy, MI 48083"' in text
    assert "front porch" not in text
    assert "2024" not in text


def test_backup_page_exports_the_database_file(client):
    home = client.get("/").get_data(as_text=True)
    assert 'href="/backup"' in home

    page = client.get("/backup").get_data(as_text=True)
    assert 'class="action-menu"' in page
    assert "Export database" in page
    assert "Import database" in page
    assert 'name="database"' in page
    home = client.get("/").get_data(as_text=True)
    assert 'class="site-menu"' in home

    client.post(
        "/contacts",
        data={
            "name": "The Chen Family",
            "line1": "48 Birch Ave",
            "city": "Ann Arbor",
            "region": "MI",
            "postal_code": "48104",
            "years": "2026",
            "notes": "page 3",
        },
    )

    exported = client.get("/backup/export")
    assert exported.status_code == 200
    assert exported.mimetype == "application/vnd.sqlite3"
    assert "attachment" in exported.headers["Content-Disposition"]
    assert "christmas-cards.db" in exported.headers["Content-Disposition"]
    assert exported.data.startswith(b"SQLite format 3\x00")
    assert b"The Chen Family" in exported.data
    assert b"page 3" in exported.data


def test_import_replaces_the_address_book_from_an_exported_file(client, tmp_path):
    from io import BytesIO

    client.post(
        "/contacts",
        data={
            "name": "The Chen Family",
            "line1": "48 Birch Ave",
            "city": "Ann Arbor",
            "postal_code": "48104",
            "years": "2024",
        },
    )
    exported = client.get("/backup/export")
    backup = tmp_path / "christmas-cards.db"
    backup.write_bytes(exported.data)

    client.post(
        "/contacts",
        data={
            "name": "Zoe Abbot",
            "line1": "9 Oak St",
            "city": "Troy",
            "postal_code": "48083",
        },
    )
    client.post("/contacts/1/archive")

    missing_file = client.post("/backup/import", data={"replace": "yes"}, follow_redirects=True)
    assert "Choose a database file to import." in missing_file.get_data(as_text=True)
    assert "Zoe Abbot" in client.get("/").get_data(as_text=True)

    unconfirmed = client.post(
        "/backup/import",
        data={"database": (BytesIO(backup.read_bytes()), "christmas-cards.db")},
        follow_redirects=True,
    )
    assert "Confirm that import replaces the current address book." in unconfirmed.get_data(as_text=True)
    assert "Zoe Abbot" in client.get("/").get_data(as_text=True)

    imported = client.post(
        "/backup/import",
        data={
            "replace": "yes",
            "database": (BytesIO(backup.read_bytes()), "christmas-cards.db"),
        },
        follow_redirects=True,
    )
    body = imported.get_data(as_text=True)
    assert "Imported the address book." in body
    assert "The Chen Family" in body
    assert "Zoe Abbot" not in body
    assert "2024" in body


def test_import_rejects_a_file_that_is_not_a_database(client):
    from io import BytesIO

    client.post("/contacts", data={"name": "Ada Quinn"})
    rejected = client.post(
        "/backup/import",
        data={
            "replace": "yes",
            "database": (BytesIO(b"not a database"), "notes.txt"),
        },
        follow_redirects=True,
    )

    assert "That file is not a Christmas Cards database." in rejected.get_data(as_text=True)
    assert "Ada Quinn" in client.get("/").get_data(as_text=True)
