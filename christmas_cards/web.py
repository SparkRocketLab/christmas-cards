"""Local pages for the address book."""

from __future__ import annotations

import csv
import re
import tempfile
from datetime import datetime
from io import StringIO
from pathlib import Path

from flask import Flask, Response, abort, current_app, flash, redirect, render_template, request, send_from_directory, url_for

from christmas_cards.backup import BACKUP_FILENAME, import_database, snapshot_bytes
from christmas_cards.book import AddressBook
from christmas_cards.database import resolve_database_url, sqlite_file
from christmas_cards.domain import Contact, MailingAddress
from christmas_cards.labels import parse_count, parse_skip, render_label_pdf

PACKAGE_ROOT = Path(__file__).resolve().parent


def create_app(database_url: str | None = None) -> Flask:
    url = database_url or resolve_database_url()
    app = Flask(
        "christmas_cards",
        template_folder=str(PACKAGE_ROOT / "templates"),
        static_folder=str(PACKAGE_ROOT / "static"),
    )
    app.config["SECRET_KEY"] = "christmas-cards-local"
    app.config["ADDRESS_BOOK"] = AddressBook(url)
    app.config["DATABASE_PATH"] = str(sqlite_file(url) or url)
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024

    @app.context_processor
    def inject_database() -> dict[str, str]:
        return {"database_path": current_app.config["DATABASE_PATH"]}

    @app.get("/")
    def index():
        return render_index()

    @app.get("/export.csv")
    def export_csv():
        archived = request.args.get("archived") == "yes"
        payload = contacts_csv(filtered_contacts(archived=archived))
        return Response(payload, mimetype="text/csv; charset=utf-8")

    @app.get("/archive")
    def archive():
        return render_index(archived_view=True)

    @app.get("/backup")
    def backup():
        return render_template("backup.html")

    @app.get("/backup/export")
    def export_backup():
        payload = snapshot_bytes(_book())
        response = Response(payload, mimetype="application/vnd.sqlite3")
        response.headers["Content-Disposition"] = f'attachment; filename="{BACKUP_FILENAME}"'
        return response

    @app.post("/backup/import")
    def import_backup():
        uploaded = request.files.get("database")
        if uploaded is None or not uploaded.filename:
            flash("Choose a database file to import.")
            return redirect(url_for("backup"))
        if request.form.get("replace") != "yes":
            flash("Confirm that import replaces the current address book.")
            return redirect(url_for("backup"))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / BACKUP_FILENAME
            uploaded.save(path)
            try:
                import_database(_book(), path)
            except ValueError as error:
                flash(str(error))
                return redirect(url_for("backup"))
        flash("Imported the address book.")
        return redirect(url_for("index"))

    @app.get("/contacts/new")
    def new_contact():
        return render_contact_form()

    @app.post("/contacts")
    def create_contact():
        contact, errors = contact_from_form(request.form)
        if errors or contact is None:
            return render_contact_form(errors=errors, draft=form_draft(request.form)), 400
        saved = _book().add_contact(contact)
        flash(f"Added {saved.Name}.")
        return redirect(url_for("index"))

    @app.get("/contacts/<int:contact_id>/edit")
    def edit_contact(contact_id: int):
        contact = _find(contact_id)
        if wants_json():
            return contact_edit_payload(contact)
        return render_contact_form(
            heading="Edit address",
            intro="Update the address, or the years a card arrived.",
            action=url_for("update_contact", contact_id=contact_id),
            draft=draft_from_contact(contact),
            preview_lines=contact.LabelLines,
            cancel_url=url_for("archive" if contact.Archived else "index"),
        )

    @app.post("/contacts/<int:contact_id>")
    def update_contact(contact_id: int):
        current = _find(contact_id)
        contact, errors = contact_from_form(request.form, contact_id=contact_id, archived=current.Archived)
        if errors or contact is None:
            if wants_json():
                return {"errors": errors}, 400
            return (
                render_contact_form(
                    heading="Edit address",
                    intro="Update the address, or the years a card arrived.",
                    action=url_for("update_contact", contact_id=contact_id),
                    errors=errors,
                    draft=form_draft(request.form),
                    cancel_url=url_for("archive" if current.Archived else "index"),
                ),
                400,
            )
        saved = _book().update_contact(contact)
        message = f"Updated {saved.Name}."
        if wants_json():
            payload = contact_edit_payload(saved)
            payload["message"] = message
            return payload
        flash(message)
        return redirect(url_for("archive" if saved.Archived else "index"))

    @app.post("/contacts/<int:contact_id>/archive")
    def archive_contact(contact_id: int):
        contact = _find(contact_id)
        _book().set_archived(contact_id, True)
        message = f"Archived {contact.Name}."
        if request.accept_mimetypes.best_match(["text/html", "application/json"]) == "application/json":
            everyone = _book().list_contacts()
            return {
                "message": message,
                "total": len(everyone),
                "received_count": sum(1 for person in everyone if person.ReceivedYears),
            }
        flash(message)
        return redirect(url_for("index"))

    @app.post("/contacts/<int:contact_id>/restore")
    def restore_contact(contact_id: int):
        contact = _find(contact_id)
        _book().set_archived(contact_id, False)
        flash(f"Restored {contact.Name}.")
        return redirect(url_for("archive"))

    @app.post("/contacts/<int:contact_id>/years")
    def change_year(contact_id: int):
        contact = _find(contact_id)
        destination = safe_return_path(request.form.get("return_to"))
        wants_json = request.accept_mimetypes.best_match(["text/html", "application/json"]) == "application/json"
        try:
            year = int(request.form.get("year", ""))
        except ValueError:
            message = "A card year must be a whole number."
            if wants_json:
                return {"message": message}, 400
            flash(message)
            return redirect(destination)
        years = set(contact.ReceivedYears)
        if request.form.get("remove") == "yes":
            years.discard(year)
        else:
            years.add(year)
        try:
            saved = _book().update_contact(contact.with_changes(received_years=tuple(years)))
        except (TypeError, ValueError) as error:
            if wants_json:
                return {"message": str(error)}, 400
            flash(str(error))
            return redirect(destination)
        if wants_json:
            everyone = _book().list_contacts(archived=saved.Archived)
            return {
                "name": saved.Name,
                "years": list(saved.ReceivedYears),
                "current_year": datetime.now().year,
                "total": len(everyone),
                "received_count": sum(1 for person in everyone if person.ReceivedYears),
            }
        return redirect(destination)

    @app.route("/return-address", methods=["GET", "POST"])
    def return_address():
        book = _book()
        if request.method == "POST":
            address, errors = address_from_form(request.form)
            if errors or address is None:
                return (
                    render_return_form(errors=errors, draft=form_draft(request.form), saved=book.get_return_address()),
                    400,
                )
            book.set_return_address(address)
            flash("Saved the return address.")
            return redirect(url_for("return_address"))
        saved = book.get_return_address()
        draft = draft_from_address(saved) if saved is not None else empty_draft()
        preview = saved.LabelLines if saved is not None else []
        return render_return_form(draft=draft, preview_lines=preview, saved=saved)

    @app.post("/labels/addresses")
    def address_labels():
        try:
            chosen = [int(value) for value in request.form.getlist("contact_id")]
        except ValueError:
            return render_index("Choose someone from the list.", 400)
        if not chosen:
            return render_index("Choose at least one person.", 400)
        try:
            skip = parse_skip(request.form.get("skip"))
        except ValueError as error:
            return render_index(str(error), 400)
        contacts = _book().list_contacts()
        by_id = {contact.Id: contact for contact in contacts}
        if any(contact_id not in by_id for contact_id in chosen):
            return render_index("Choose someone from the list.", 400)
        selected = [contact for contact in contacts if contact.Id in set(chosen)]
        pdf = render_label_pdf([contact.LabelLines for contact in selected], skip=skip)
        return _pdf(pdf, "christmas-card-labels.pdf")

    @app.post("/labels/return")
    def return_labels():
        address = _book().get_return_address()
        if address is None:
            flash("Add a return address before printing return labels.")
            return redirect(url_for("return_address"))
        try:
            skip = parse_skip(request.form.get("skip"))
            count = parse_count(request.form.get("count"))
        except ValueError as error:
            flash(str(error))
            return redirect(url_for("return_address"))
        pdf = render_label_pdf([address.LabelLines] * count, skip=skip)
        return _pdf(pdf, "return-labels.pdf")

    @app.get("/favicon.ico")
    def favicon():
        return send_from_directory(app.static_folder, "icon.png", mimetype="image/png")

    @app.errorhandler(404)
    def missing(_error):
        return render_template("not_found.html"), 404

    return app


def render_index(error: str | None = None, status: int = 200, archived_view: bool = False):
    query, received_filter, year, received = list_filters()
    book = _book()
    everyone = book.list_contacts(archived=archived_view)
    contacts = book.list_contacts(query=query, year=year, received=received, archived=archived_view)
    card_years = sorted({card_year for contact in everyone for card_year in contact.ReceivedYears})
    current_year = datetime.now().year
    if current_year not in card_years:
        card_years.append(current_year)
        card_years.sort()
    received_count = sum(1 for contact in everyone if contact.ReceivedYears)
    body = render_template(
        "index.html",
        contacts=contacts,
        query=query,
        received_filter=received_filter,
        selected_year=year,
        card_years=card_years,
        current_year=current_year,
        earliest_year=current_year - 10,
        selected_years=[],
        year_choices=year_choices_for(""),
        total=len(everyone),
        received_count=received_count,
        error=error,
        archived_view=archived_view,
    )
    return body, status


def list_filters() -> tuple[str, str, int | None, bool | None]:
    query = request.args.get("q", "")
    received_filter = request.args.get("received", "any")
    if received_filter not in {"yes", "no"}:
        received_filter = "any"
    year_text = request.args.get("year", "").strip()
    year = int(year_text) if year_text.isdigit() else None
    if year is not None:
        received_filter = "any"
    received = None if year is not None else {"yes": True, "no": False}.get(received_filter)
    return query, received_filter, year, received


def filtered_contacts(*, archived: bool) -> list[Contact]:
    query, _, year, received = list_filters()
    return _book().list_contacts(query=query, year=year, received=received, archived=archived)


def contacts_csv(contacts: list[Contact]) -> str:
    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["Name", "Address"])
    for contact in contacts:
        writer.writerow([contact.Name, contact.AddressSummary if contact.HasAddress else ""])
    return buffer.getvalue()


def render_contact_form(
    *,
    heading: str = "Add someone",
    intro: str = "Enter the name the way it should read on the envelope.",
    action: str | None = None,
    errors: list[str] | None = None,
    draft: dict | None = None,
    preview_lines: list[str] | None = None,
    cancel_url: str | None = None,
):
    return render_template(
        "form.html",
        heading=heading,
        intro=intro,
        action=action or url_for("create_contact"),
        submit_label="Save address",
        show_card_fields=True,
        show_return_print=False,
        own_address=False,
        errors=errors or [],
        draft=draft or empty_draft(),
        preview_lines=preview_lines or [],
        cancel_url=cancel_url or url_for("index"),
        selected_years=selected_years_from_text((draft or empty_draft()).get("years", "")),
        year_choices=year_choices_for((draft or empty_draft()).get("years", "")),
        **card_year_bounds(),
    )


def render_return_form(
    *,
    errors: list[str] | None = None,
    draft: dict | None = None,
    preview_lines: list[str] | None = None,
    saved: MailingAddress | None = None,
):
    return render_template(
        "form.html",
        heading="Return address",
        intro="This address is printed on every return label.",
        action=url_for("return_address"),
        submit_label="Save return address",
        show_card_fields=False,
        show_return_print=saved is not None,
        own_address=True,
        errors=errors or [],
        draft=draft or empty_draft(),
        preview_lines=preview_lines or [],
        empty_return=saved is None and not (draft or {}).get("name"),
        **card_year_bounds(),
    )


def contact_from_form(
    form,
    contact_id: int | None = None,
    archived: bool = False,
) -> tuple[Contact | None, list[str]]:
    errors = contact_field_errors(form)
    if errors:
        return None, errors
    try:
        years = years_from_text(form.get("years", ""))
        contact = Contact(
            name=form.get("name", ""),
            line1=form.get("line1", ""),
            city=form.get("city", ""),
            postal_code=form.get("postal_code", ""),
            line2=form.get("line2", ""),
            region=form.get("region", ""),
            country=form.get("country", ""),
            received_years=years,
            archived=archived,
            notes=form.get("notes", ""),
            id=contact_id,
        )
    except (TypeError, ValueError) as error:
        return None, [str(error)]
    return contact, []


def years_from_text(text: str) -> tuple[int, ...]:
    raw = (text or "").strip()
    if not raw:
        return ()
    years: list[int] = []
    for part in re.split(r"[\s,;]+", raw):
        if not part:
            continue
        if not part.isdigit():
            raise ValueError("A card year must be a whole number.")
        year = int(part)
        bounds = card_year_bounds()
        earliest = bounds["earliest_year"]
        latest = bounds["current_year"]
        if year < earliest or year > latest:
            raise ValueError(f"A card year must be from {earliest} through {latest}.")
        years.append(year)
    return tuple(years)


def card_year_bounds() -> dict[str, int]:
    current_year = datetime.now().year
    return {"current_year": current_year, "earliest_year": current_year - 10}


def selected_years_from_text(text: str) -> list[int]:
    years: list[int] = []
    seen: set[int] = set()
    for part in re.split(r"[\s,;]+", (text or "").strip()):
        if not part.isdigit():
            continue
        year = int(part)
        if year not in seen:
            years.append(year)
            seen.add(year)
    return sorted(years)


def year_choices_for(text: str) -> list[int]:
    bounds = card_year_bounds()
    chosen = set(selected_years_from_text(text))
    return [
        year
        for year in range(bounds["earliest_year"], bounds["current_year"] + 1)
        if year not in chosen
    ]


def address_from_form(form) -> tuple[MailingAddress | None, list[str]]:
    errors = field_errors(form)
    if errors:
        return None, errors
    return (
        MailingAddress(
            name=form.get("name", ""),
            line1=form.get("line1", ""),
            city=form.get("city", ""),
            postal_code=form.get("postal_code", ""),
            line2=form.get("line2", ""),
            region=form.get("region", ""),
            country=form.get("country", ""),
        ),
        [],
    )


def contact_field_errors(form) -> list[str]:
    errors = []
    if not form.get("name", "").strip():
        errors.append("A name is required.")
    started = any(
        form.get(key, "").strip()
        for key in ("line1", "line2", "city", "region", "postal_code", "country")
    )
    if started:
        if not form.get("line1", "").strip():
            errors.append("A street address is required.")
        if not form.get("city", "").strip():
            errors.append("A city is required.")
        if not form.get("postal_code", "").strip():
            errors.append("A postal code is required.")
    return errors


def field_errors(form) -> list[str]:
    errors = []
    if not form.get("name", "").strip():
        errors.append("A name is required.")
    if not form.get("line1", "").strip():
        errors.append("A street address is required.")
    if not form.get("city", "").strip():
        errors.append("A city is required.")
    if not form.get("postal_code", "").strip():
        errors.append("A postal code is required.")
    return errors


def empty_draft() -> dict:
    return {
        "name": "",
        "line1": "",
        "line2": "",
        "city": "",
        "region": "",
        "postal_code": "",
        "country": "",
        "years": "",
        "notes": "",
    }


def form_draft(form) -> dict:
    draft = empty_draft()
    for key in ("name", "line1", "line2", "city", "region", "postal_code", "country", "notes", "years"):
        draft[key] = form.get(key, "")
    return draft


def draft_from_contact(contact: Contact) -> dict:
    draft = draft_from_address(contact)
    draft["years"] = ", ".join(str(year) for year in contact.ReceivedYears)
    draft["notes"] = contact.Notes
    return draft


def contact_edit_payload(contact: Contact) -> dict:
    payload = draft_from_contact(contact)
    payload.update(
        {
            "id": contact.Id,
            "action": url_for("update_contact", contact_id=contact.Id),
            "archived": contact.Archived,
            "has_address": contact.HasAddress,
            "street_line": contact.StreetLine,
            "city_line": contact.CityLine,
            "preview_lines": contact.LabelLines,
            "received_years": list(contact.ReceivedYears),
        }
    )
    return payload


def wants_json() -> bool:
    return request.accept_mimetypes.best_match(["text/html", "application/json"]) == "application/json"


def draft_from_address(address: MailingAddress) -> dict:
    draft = empty_draft()
    draft.update(
        {
            "name": address.Name,
            "line1": address.Line1,
            "line2": address.Line2,
            "city": address.City,
            "region": address.Region,
            "postal_code": address.PostalCode,
            "country": address.Country,
        }
    )
    return draft


def _book() -> AddressBook:
    return current_app.config["ADDRESS_BOOK"]


def _find(contact_id: int) -> Contact:
    try:
        return _book().get_contact(contact_id)
    except LookupError:
        abort(404)


def safe_return_path(raw: str | None) -> str:
    if not raw:
        return url_for("index")
    candidate = raw.split("#", 1)[0]
    if not candidate.startswith("/") or candidate.startswith("//") or "\\" in candidate:
        return url_for("index")
    return candidate


def _pdf(payload: bytes, filename: str):
    from flask import Response

    response = Response(payload, mimetype="application/pdf")
    response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
