"""Command-line interface for Contact Book."""

import argparse
import csv
from pathlib import Path

from . import __version__
from .service import ContactService
from .storage import ContactStorage


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="contact", description="Manage contacts stored in a JSON file.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--file", default=None, help="Path to the contacts data file")
    subparsers = parser.add_subparsers(dest="command", required=True)

    add = subparsers.add_parser("add", help="Add a contact")
    add.add_argument("name")
    add.add_argument("--phone", default="")
    add.add_argument("--email", default="")

    list_parser = subparsers.add_parser("list", help="List all contacts")
    list_parser.add_argument(
        "--sort", choices=("name", "id"), default="name",
        help="Order contacts by name (default) or by id",
    )
    list_parser.add_argument(
        "--limit", type=int, default=None,
        help="Show at most this many contacts",
    )

    subparsers.add_parser("stats", help="Show contact counts by field")

    subparsers.add_parser("count", help="Show how many contacts are stored")

    search = subparsers.add_parser("search", help="Search contacts")
    search.add_argument("query")

    show = subparsers.add_parser("show", help="Show one contact")
    show.add_argument("id", type=int)

    update = subparsers.add_parser("update", help="Update a contact")
    update.add_argument("id", type=int)
    update.add_argument("--name")
    update.add_argument("--phone")
    update.add_argument("--email")

    subparsers.add_parser("duplicates", help="Show contacts that share a phone number")

    delete = subparsers.add_parser("delete", help="Delete a contact")
    delete.add_argument("id", type=int)

    export = subparsers.add_parser("export", help="Export contacts to a CSV file")
    export.add_argument("path")

    export_vcard = subparsers.add_parser(
        "export-vcard", help="Export contacts to a vCard file"
    )
    export_vcard.add_argument("path")

    import_csv = subparsers.add_parser("import", help="Import contacts from a CSV file")
    import_csv.add_argument("path")
    import_csv.add_argument(
        "--dry-run", action="store_true",
        help="Report what would be imported without saving anything",
    )
    return parser


def export_contacts_csv(contacts, path: Path) -> int:
    """Write contacts to a CSV file, returning how many were written."""
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "name", "phone", "email"])
        for contact in contacts:
            writer.writerow([contact.id, contact.name, contact.phone, contact.email])
    return len(contacts)


def _escape_vcard_value(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(",", "\\,")
        .replace(";", "\\;")
        .replace("\n", "\\n")
    )


def export_contacts_vcard(contacts, path: Path) -> int:
    """Write contacts as vCard 3.0 cards, returning how many were written."""
    lines = []
    for contact in contacts:
        lines.append("BEGIN:VCARD")
        lines.append("VERSION:3.0")
        lines.append(f"FN:{_escape_vcard_value(contact.name)}")
        if contact.phone:
            lines.append(f"TEL;TYPE=CELL:{_escape_vcard_value(contact.phone)}")
        if contact.email:
            lines.append(f"EMAIL:{_escape_vcard_value(contact.email)}")
        lines.append("END:VCARD")
    text = "\r\n".join(lines)
    path.write_text(text + "\r\n" if text else "", encoding="utf-8", newline="")
    return len(contacts)


def import_contacts_csv(service, path: Path, dry_run: bool = False) -> tuple[int, int]:
    """Import contacts from a CSV file, returning (imported, rejected) counts.

    Each row is added through ContactService.add_contact, so imported rows
    follow the same validation and duplicate email rules as the add command.
    A row that add_contact rejects is skipped and counted as rejected, and
    the remaining rows are still imported. The id column written by export
    is ignored: imported contacts get fresh ids from the add path.
    """
    if dry_run:
        # Replay the import against a throwaway copy of the stored
        # contacts, so duplicate checks see the same state a real
        # import would, without touching the real data file.
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            copy = ContactService(
                ContactStorage(Path(directory) / "contacts.json")
            )
            copy.storage.save(service.list_contacts())
            return import_contacts_csv(copy, path)

    imported = 0
    rejected = 0
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            try:
                service.add_contact(
                    row.get("name") or "",
                    row.get("phone") or "",
                    row.get("email") or "",
                )
            except ValueError:
                rejected += 1
            else:
                imported += 1
    return imported, rejected


def format_contact(contact) -> str:
    return f"{contact.id}: {contact.name} | Phone: {contact.phone or '-'} | Email: {contact.email or '-'}"


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    storage = ContactStorage(Path(args.file)) if args.file else ContactStorage()
    service = ContactService(storage)

    try:
        if args.command == "add":
            contact = service.add_contact(args.name, args.phone, args.email)
            print(f"Added contact {contact.id}: {contact.name}")
        elif args.command == "list":
            contacts = service.list_contacts(sort=args.sort)
            total = len(contacts)
            if args.limit is not None:
                if args.limit < 1:
                    raise ValueError("Limit must be at least 1.")
                contacts = contacts[: args.limit]
            if not contacts:
                print("No contacts found.")
            else:
                for contact in contacts:
                    print(format_contact(contact))
                noun = "contact" if total == 1 else "contacts"
                print(f"{total} {noun} stored.")
        elif args.command == "stats":
            counts = service.stats()
            noun = "contact" if counts["total"] == 1 else "contacts"
            print(f"{counts['total']} {noun} stored.")
            print(f"{counts['with_phone']} with a phone number.")
            print(f"{counts['with_email']} with an email address.")
            print(f"{counts['with_neither']} with neither.")
        elif args.command == "count":
            total = len(service.list_contacts())
            noun = "contact" if total == 1 else "contacts"
            print(f"{total} {noun} stored.")
        elif args.command == "search":
            contacts = service.search_contacts(args.query)
            if not contacts:
                print("No contacts found.")
            else:
                for contact in contacts:
                    print(format_contact(contact))
                noun = "contact" if len(contacts) == 1 else "contacts"
                print(f"{len(contacts)} {noun} found.")
        elif args.command == "show":
            print(format_contact(service.get_contact(args.id)))
        elif args.command == "update":
            if args.name is None and args.phone is None and args.email is None:
                raise ValueError("Provide at least one field to update.")
            contact = service.update_contact(args.id, args.name, args.phone, args.email)
            print(f"Updated contact {contact.id}: {contact.name}")
        elif args.command == "duplicates":
            groups = service.find_duplicate_phones()
            if not groups:
                print("No duplicate contacts found.")
            else:
                for group in groups:
                    for contact in group:
                        print(format_contact(contact))
        elif args.command == "delete":
            service.delete_contact(args.id)
            print(f"Deleted contact {args.id}.")
        elif args.command == "export":
            total = export_contacts_csv(service.list_contacts(), Path(args.path))
            noun = "contact" if total == 1 else "contacts"
            print(f"Exported {total} {noun} to {args.path}.")
        elif args.command == "export-vcard":
            total = export_contacts_vcard(service.list_contacts(), Path(args.path))
            noun = "contact" if total == 1 else "contacts"
            print(f"Exported {total} {noun} to {args.path}.")
        elif args.command == "import":
            imported, rejected = import_contacts_csv(
                service, Path(args.path), dry_run=args.dry_run
            )
            noun = "contact" if imported == 1 else "contacts"
            verb = "Would import" if args.dry_run else "Imported"
            print(f"{verb} {imported} {noun} from {args.path}.")
            if rejected:
                row_noun = "row" if rejected == 1 else "rows"
                print(f"Rejected {rejected} {row_noun}.")
    except ValueError as exc:
        parser.error(str(exc))
    except OSError as exc:
        parser.error(str(exc))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
