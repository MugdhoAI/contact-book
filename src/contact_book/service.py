"""Application logic for managing contacts."""

from .models import Contact
from .storage import ContactStorage


def _normalize_name(name: str) -> str:
    """Collapse repeated whitespace in a name to single spaces."""
    return " ".join(name.split())


def _validate_email(email: str) -> None:
    """Reject email addresses that are clearly malformed.

    An empty email is allowed because the field is optional. A non-empty
    email must contain exactly one at sign, a non-empty local part, and a
    domain with at least one dot that is not at either end.
    """
    if not email:
        return
    if any(character.isspace() for character in email) or email.count("@") != 1:
        raise ValueError("Invalid email address.")
    local, domain = email.split("@")
    if not local or not domain:
        raise ValueError("Invalid email address.")
    if local.startswith(".") or local.endswith(".") or ".." in local:
        raise ValueError("Invalid email address.")
    if "." not in domain or domain.startswith(".") or domain.endswith(".") or ".." in domain:
        raise ValueError("Invalid email address.")
    labels = domain.split(".")
    for label in labels:
        if label.startswith("-") or label.endswith("-"):
            raise ValueError("Invalid email address.")
        if not all(character.isalnum() or character == "-" for character in label):
            raise ValueError("Invalid email address.")
    if len(labels[-1]) < 2 or not labels[-1].isalpha():
        raise ValueError("Invalid email address.")


def _validate_phone(phone: str) -> None:
    """Reject phone numbers with stray characters or too few digits.

    An empty phone is allowed because the field is optional. A non-empty
    phone may contain digits, spaces, and the separators + - ( ) and must
    hold between 7 and 15 digits.
    """
    if not phone:
        return
    if any(not (character.isdigit() or character in " +-()") for character in phone):
        raise ValueError("Invalid phone number.")
    if "+" in phone[1:]:
        raise ValueError("Invalid phone number.")
    if phone[0] in "-)" or phone[-1] in "-(":
        raise ValueError("Invalid phone number.")
    depth = 0
    for character in phone:
        if character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("Invalid phone number.")
    if depth != 0:
        raise ValueError("Invalid phone number.")
    digits = sum(1 for character in phone if character.isdigit())
    if digits < 7 or digits > 15:
        raise ValueError("Invalid phone number.")


def _ensure_email_available(contacts: list[Contact], email: str, exclude_id: int | None = None) -> None:
    """Reject an email that another contact already uses, ignoring case."""
    if not email:
        return
    for contact in contacts:
        if contact.id != exclude_id and contact.email.lower() == email.lower():
            raise ValueError("A contact with this email already exists.")


class ContactService:
    """Manage contacts using a persistent storage backend."""

    def __init__(self, storage: ContactStorage) -> None:
        self.storage = storage

    def list_contacts(self, sort: str = "name") -> list[Contact]:
        contacts = self.storage.load()
        if sort == "id":
            return sorted(contacts, key=lambda contact: contact.id)
        if sort != "name":
            raise ValueError("Sort must be 'name' or 'id'.")
        return sorted(contacts, key=lambda contact: (contact.name.lower(), contact.id))

    def stats(self) -> dict[str, int]:
        """Count contacts by which optional fields they carry."""
        contacts = self.storage.load()
        return {
            "total": len(contacts),
            "with_phone": sum(1 for contact in contacts if contact.phone),
            "with_email": sum(1 for contact in contacts if contact.email),
            "with_neither": sum(
                1 for contact in contacts if not contact.phone and not contact.email
            ),
        }

    def add_contact(self, name: str, phone: str = "", email: str = "") -> Contact:
        name = _normalize_name(name)
        phone = phone.strip()
        email = email.strip().lower()
        if not name:
            raise ValueError("Name cannot be empty.")
        _validate_email(email)
        _validate_phone(phone)

        contacts = self.storage.load()
        _ensure_email_available(contacts, email)
        next_id = max((contact.id for contact in contacts), default=0) + 1
        contact = Contact(next_id, name, phone, email)
        self.storage.save([*contacts, contact])
        return contact

    def get_contact(self, contact_id: int) -> Contact:
        for contact in self.storage.load():
            if contact.id == contact_id:
                return contact
        raise ValueError(f"Contact {contact_id} not found.")

    def search_contacts(self, query: str) -> list[Contact]:
        """Match contacts where every word of the query matches somewhere.

        Each word may match the name, phone, or email, and a word holding
        digits also matches against the phone digits alone, so word order
        and phone separators do not matter.
        """
        tokens = _normalize_name(query).lower().split()
        if not tokens:
            return []
        matches = []
        for contact in self.list_contacts():
            phone_digits = "".join(
                character for character in contact.phone if character.isdigit()
            )

            def token_matches(token: str) -> bool:
                token_digits = "".join(
                    character for character in token if character.isdigit()
                )
                return (
                    token in contact.name.lower()
                    or token in contact.phone.lower()
                    or token in contact.email.lower()
                    or bool(token_digits and token_digits in phone_digits)
                )

            if all(token_matches(token) for token in tokens):
                matches.append(contact)
        return matches

    def find_duplicate_phones(self) -> list[list[Contact]]:
        """Group contacts that share the same phone digits, ignoring separators."""
        groups: dict[str, list[Contact]] = {}
        for contact in self.list_contacts():
            digits = "".join(character for character in contact.phone if character.isdigit())
            if digits:
                groups.setdefault(digits, []).append(contact)
        return [group for group in groups.values() if len(group) > 1]

    def update_contact(
        self,
        contact_id: int,
        name: str | None = None,
        phone: str | None = None,
        email: str | None = None,
    ) -> Contact:
        contacts = self.storage.load()
        for index, contact in enumerate(contacts):
            if contact.id != contact_id:
                continue
            updated = Contact(
                id=contact.id,
                name=contact.name if name is None else _normalize_name(name),
                phone=contact.phone if phone is None else phone.strip(),
                email=contact.email if email is None else email.strip().lower(),
            )
            if not updated.name:
                raise ValueError("Name cannot be empty.")
            _validate_email(updated.email)
            _validate_phone(updated.phone)
            _ensure_email_available(contacts, updated.email, exclude_id=contact.id)
            contacts[index] = updated
            self.storage.save(contacts)
            return updated
        raise ValueError(f"Contact {contact_id} not found.")

    def delete_contact(self, contact_id: int) -> None:
        contacts = self.storage.load()
        remaining = [contact for contact in contacts if contact.id != contact_id]
        if len(remaining) == len(contacts):
            raise ValueError(f"Contact {contact_id} not found.")
        self.storage.save(remaining)
