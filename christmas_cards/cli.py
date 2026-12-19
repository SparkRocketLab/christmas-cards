"""Command line for adding people and printing labels."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from christmas_cards.backup import export_database, import_database
from christmas_cards.book import AddressBook
from christmas_cards.database import resolve_database_url
from christmas_cards.domain import Contact, MailingAddress
from christmas_cards.labels import parse_count, render_label_pdf


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except (ValueError, LookupError) as error:
        print(error, file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cards",
        description="Keep Christmas card addresses and print them on Avery 5160 label sheets.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  cards add --name "The Chen Family" --line1 "48 Birch Ave" --city "Ann Arbor" --region MI --postal 48104 --year 2026
  cards list
  cards labels --output labels.pdf
  cards return-address --name "Your Name" --line1 "1 Main St" --city Troy --region MI --postal 48083
  cards return-labels --output return-labels.pdf
  cards export --output christmas-cards.db
  cards import --input christmas-cards.db --replace
  cards serve
""",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="Add a person")
    _address_arguments(add, required=True, address_required=False)
    add.add_argument("--year", dest="years", type=int, action="append", default=None, help="Year a card arrived")
    add.add_argument("--notes", default="", help="Private note, not printed")
    add.set_defaults(handler=add_contact)

    listing = commands.add_parser("list", help="List addresses")
    listing.add_argument("--year", type=int, default=None, help="Only people who sent a card that year")
    listing.add_argument("--no-card", action="store_true", help="Only people with no card years")
    listing.add_argument("--archived", action="store_true", help="List archived addresses")
    listing.add_argument("--query", default=None, help="Match a name, street, or note")
    listing.set_defaults(handler=list_contacts)

    edit = commands.add_parser("edit", help="Change a saved address")
    edit.add_argument("--id", type=int, required=True)
    _address_arguments(edit, required=False)
    edit.add_argument("--year", dest="years", type=int, action="append", default=None, help="Replace card years")
    edit.add_argument("--clear-years", action="store_true", help="Clear every card year")
    edit.add_argument("--notes", default=None)
    edit.set_defaults(handler=edit_contact)

    archive = commands.add_parser("archive", help="Archive a person")
    archive.add_argument("--id", type=int, required=True)
    archive.set_defaults(handler=archive_contact)

    restore = commands.add_parser("restore", help="Return an archived person to the list")
    restore.add_argument("--id", type=int, required=True)
    restore.set_defaults(handler=restore_contact)

    labels = commands.add_parser("labels", help="Write address labels as a PDF")
    labels.add_argument("--output", "-o", required=True)
    labels.add_argument("--id", dest="ids", type=int, action="append")
    labels.add_argument("--year", type=int, default=None, help="Only people who sent a card that year")
    labels.add_argument("--skip", type=int, default=0, help="Labels already used on the first sheet (0-29)")
    labels.set_defaults(handler=print_labels)

    return_address = commands.add_parser("return-address", help="Save your return address")
    _address_arguments(return_address, required=True)
    return_address.set_defaults(handler=save_return_address)

    return_labels = commands.add_parser("return-labels", help="Write return labels as a PDF")
    return_labels.add_argument("--output", "-o", required=True)
    return_labels.add_argument("--count", type=int, default=30)
    return_labels.add_argument("--skip", type=int, default=0)
    return_labels.set_defaults(handler=print_return_labels)

    export = commands.add_parser("export", help="Save the address book to a database file")
    export.add_argument("--output", "-o", required=True)
    export.set_defaults(handler=export_book)

    restore_file = commands.add_parser("import", help="Replace the address book from a database file")
    restore_file.add_argument("--input", "-i", required=True)
    restore_file.add_argument(
        "--replace",
        action="store_true",
        help="Replace the current address book",
    )
    restore_file.set_defaults(handler=import_book)

    serve = commands.add_parser("serve", help="Open the address book in a browser")
    serve.add_argument("--port", type=int, default=8765)
    serve.set_defaults(handler=serve_app)
    return parser


def _address_arguments(
    parser: argparse.ArgumentParser,
    *,
    required: bool,
    address_required: bool | None = None,
) -> None:
    if address_required is None:
        address_required = required
    parser.add_argument("--name", required=required)
    parser.add_argument("--line1", required=address_required)
    parser.add_argument("--line2", default=None)
    parser.add_argument("--city", required=address_required)
    parser.add_argument("--region", default=None)
    parser.add_argument("--postal", "--zip", dest="postal", required=address_required)
    parser.add_argument("--country", default=None)


def add_contact(args: argparse.Namespace) -> int:
    saved = open_book().add_contact(
        Contact(
            name=args.name,
            line1=args.line1,
            city=args.city,
            postal_code=args.postal,
            line2=args.line2 or "",
            region=args.region or "",
            country=args.country or "",
            received_years=tuple(args.years or ()),
            notes=args.notes or "",
        )
    )
    print(f"Added {saved.Name} (#{saved.Id}).")
    return 0


def list_contacts(args: argparse.Namespace) -> int:
    if args.year is not None and args.no_card:
        print("Choose either --year or --no-card.", file=sys.stderr)
        return 1
    received = False if args.no_card else None
    book = open_book()
    contacts = book.list_contacts(
        query=args.query,
        year=args.year,
        received=received,
        archived=bool(args.archived),
    )
    if not contacts:
        if book.list_contacts(archived=bool(args.archived)):
            print("No one matches.")
        elif args.archived:
            print("No archived addresses.")
        else:
            print("No one is in the address book yet.")
        return 0
    print(f"{'ID':>4}  Years         Name")
    for contact in contacts:
        years = ", ".join(str(year) for year in contact.ReceivedYears) or "—"
        print(f"{contact.Id:>4}  {years:<12}  {contact.Name} — {contact.AddressSummary}")
        if contact.Notes:
            print(f"                   {contact.Notes}")
    return 0


def edit_contact(args: argparse.Namespace) -> int:
    book = open_book()
    current = book.get_contact(args.id)
    changes: dict[str, object] = {}
    for field, value in (
        ("name", args.name),
        ("line1", args.line1),
        ("line2", args.line2),
        ("city", args.city),
        ("region", args.region),
        ("postal_code", args.postal),
        ("country", args.country),
        ("notes", args.notes),
    ):
        if value is not None:
            changes[field] = value
    if args.clear_years and args.years:
        print("Choose either --year or --clear-years.", file=sys.stderr)
        return 1
    if args.clear_years:
        changes["received_years"] = ()
    elif args.years:
        changes["received_years"] = tuple(args.years)
    updated = book.update_contact(current.with_changes(**changes))
    print(f"Updated {updated.Name}.")
    return 0


def archive_contact(args: argparse.Namespace) -> int:
    contact = open_book().set_archived(args.id, True)
    print(f"Archived {contact.Name}.")
    return 0


def restore_contact(args: argparse.Namespace) -> int:
    contact = open_book().set_archived(args.id, False)
    print(f"Restored {contact.Name}.")
    return 0


def print_labels(args: argparse.Namespace) -> int:
    book = open_book()
    if args.ids:
        by_id = {contact.Id: contact for contact in book.list_contacts()}
        missing = [contact_id for contact_id in args.ids if contact_id not in by_id]
        if missing:
            raise LookupError(f"No address with id {missing[0]}.")
        contacts = [by_id[contact_id] for contact_id in args.ids]
        if args.year is not None:
            contacts = [contact for contact in contacts if args.year in contact.ReceivedYears]
    else:
        contacts = book.list_contacts(year=args.year)
    if not contacts:
        print("No addresses match.", file=sys.stderr)
        return 1
    pdf = render_label_pdf([contact.LabelLines for contact in contacts], skip=args.skip)
    _write_pdf(args.output, pdf)
    noun = "address label" if len(contacts) == 1 else "address labels"
    print(f"Wrote {len(contacts)} {noun} to {args.output}.")
    return 0


def save_return_address(args: argparse.Namespace) -> int:
    open_book().set_return_address(
        MailingAddress(
            name=args.name,
            line1=args.line1,
            city=args.city,
            postal_code=args.postal,
            line2=args.line2 or "",
            region=args.region or "",
            country=args.country or "",
        )
    )
    print("Saved the return address.")
    return 0


def print_return_labels(args: argparse.Namespace) -> int:
    address = open_book().get_return_address()
    if address is None:
        print("Add a return address before printing return labels.", file=sys.stderr)
        return 1
    count = parse_count(args.count)
    pdf = render_label_pdf([address.LabelLines] * count, skip=args.skip)
    _write_pdf(args.output, pdf)
    print(f"Wrote {count} return labels to {args.output}.")
    return 0


def export_book(args: argparse.Namespace) -> int:
    export_database(open_book(), Path(args.output))
    print(f"Wrote the address book to {args.output}.")
    return 0


def import_book(args: argparse.Namespace) -> int:
    if not args.replace:
        print("Pass --replace to replace the current address book.", file=sys.stderr)
        return 1
    import_database(open_book(), Path(args.input))
    print("Imported the address book.")
    return 0


def serve_app(args: argparse.Namespace) -> int:
    from christmas_cards.web import create_app

    app = create_app(resolve_database_url())
    print(f"Christmas Cards is at http://127.0.0.1:{args.port}")
    app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True)
    return 0


def open_book() -> AddressBook:
    return AddressBook(resolve_database_url())


def _write_pdf(output: str, pdf: bytes) -> None:
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pdf)
