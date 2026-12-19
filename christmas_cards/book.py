"""Save and retrieve Christmas card addresses."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import selectinload, sessionmaker
from sqlalchemy.pool import NullPool

from christmas_cards.database import migrate
from christmas_cards.domain import Contact, MailingAddress
from christmas_cards.models import ContactRow, ReceivedYearRow, ReturnAddressRow


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _contact_from_row(row: ContactRow) -> Contact:
    return Contact(
        name=row.name,
        line1=row.line1,
        city=row.city,
        postal_code=row.postal_code,
        line2=row.line2,
        region=row.region,
        country=row.country,
        received_years=tuple(item.year for item in row.received_years),
        archived=bool(row.archived),
        notes=row.notes,
        id=row.id,
    )


def _replace_years(row: ContactRow, years: tuple[int, ...]) -> None:
    wanted = set(years)
    current = {item.year: item for item in list(row.received_years)}
    for year, item in current.items():
        if year not in wanted:
            row.received_years.remove(item)
    for year in years:
        if year not in current:
            row.received_years.append(ReceivedYearRow(year=year))


def _address_from_row(row: ReturnAddressRow) -> MailingAddress:
    return MailingAddress(
        name=row.name,
        line1=row.line1,
        city=row.city,
        postal_code=row.postal_code,
        line2=row.line2,
        region=row.region,
        country=row.country,
    )


def _haystack(contact: Contact) -> str:
    return " ".join(
        [
            contact.Name,
            contact.Line1,
            contact.Line2,
            contact.City,
            contact.Region,
            contact.PostalCode,
            contact.Country,
            contact.Notes,
        ]
    ).casefold()


class AddressBook:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        migrate(database_url)
        self._connect()

    def _connect(self) -> None:
        self._engine = create_engine(
            self._database_url,
            connect_args={"check_same_thread": False},
            poolclass=NullPool,
        )
        self._sessions = sessionmaker(bind=self._engine, expire_on_commit=False)

    def close(self) -> None:
        self._engine.dispose()

    def reopen(self) -> None:
        self.close()
        migrate(self._database_url)
        self._connect()

    @property
    def DatabaseUrl(self) -> str:
        return self._database_url

    def add_contact(self, contact: Contact) -> Contact:
        now = _utcnow()
        with self._sessions() as session:
            row = ContactRow(
                name=contact.Name,
                line1=contact.Line1,
                line2=contact.Line2,
                city=contact.City,
                region=contact.Region,
                postal_code=contact.PostalCode,
                country=contact.Country,
                archived=contact.Archived,
                notes=contact.Notes,
                created_at=now,
                updated_at=now,
            )
            _replace_years(row, contact.ReceivedYears)
            session.add(row)
            session.commit()
            return _contact_from_row(row)

    def update_contact(self, contact: Contact) -> Contact:
        if contact.Id is None:
            raise ValueError("A saved address is required.")
        with self._sessions() as session:
            row = session.get(ContactRow, contact.Id)
            if row is None:
                raise LookupError(f"No address with id {contact.Id}.")
            row.name = contact.Name
            row.line1 = contact.Line1
            row.line2 = contact.Line2
            row.city = contact.City
            row.region = contact.Region
            row.postal_code = contact.PostalCode
            row.country = contact.Country
            row.archived = contact.Archived
            row.notes = contact.Notes
            row.updated_at = _utcnow()
            _replace_years(row, contact.ReceivedYears)
            session.commit()
            return _contact_from_row(row)

    def set_archived(self, contact_id: int, archived: bool) -> Contact:
        if not isinstance(archived, bool):
            raise TypeError("Archived must be true or false.")
        contact = self.get_contact(contact_id)
        return self.update_contact(contact.with_changes(archived=archived))

    def get_contact(self, contact_id: int) -> Contact:
        with self._sessions() as session:
            row = session.get(ContactRow, contact_id)
            if row is None:
                raise LookupError(f"No address with id {contact_id}.")
            return _contact_from_row(row)

    def list_contacts(
        self,
        *,
        query: str | None = None,
        year: int | None = None,
        received: bool | None = None,
        archived: bool = False,
    ) -> list[Contact]:
        with self._sessions() as session:
            rows = session.scalars(
                select(ContactRow)
                .options(selectinload(ContactRow.received_years))
                .where(ContactRow.archived.is_(archived))
            ).all()
            contacts = [_contact_from_row(row) for row in rows]
        if query and query.strip():
            needle = query.strip().casefold()
            contacts = [contact for contact in contacts if needle in _haystack(contact)]
        if year is not None:
            contacts = [contact for contact in contacts if year in contact.ReceivedYears]
        elif received is not None:
            contacts = [contact for contact in contacts if bool(contact.ReceivedYears) is received]
        contacts.sort(key=lambda contact: (contact.LastName.casefold(), contact.Name.casefold(), contact.Id or 0))
        return contacts

    def get_return_address(self) -> MailingAddress | None:
        with self._sessions() as session:
            row = session.get(ReturnAddressRow, 1)
            if row is None:
                return None
            return _address_from_row(row)

    def set_return_address(self, address: MailingAddress) -> MailingAddress:
        with self._sessions() as session:
            row = session.get(ReturnAddressRow, 1)
            if row is None:
                row = ReturnAddressRow(id=1, updated_at=_utcnow(), name="", line1="", city="", postal_code="")
                session.add(row)
            row.name = address.Name
            row.line1 = address.Line1
            row.line2 = address.Line2
            row.city = address.City
            row.region = address.Region
            row.postal_code = address.PostalCode
            row.country = address.Country
            row.updated_at = _utcnow()
            session.commit()
            return _address_from_row(row)
