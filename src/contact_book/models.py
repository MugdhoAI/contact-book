"""Domain models for the contact book."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Contact:
    """A stored contact."""

    id: int
    name: str
    phone: str = ""
    email: str = ""

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Contact":
        contact_id = data["id"]
        name = data["name"]
        phone = data.get("phone", "")
        email = data.get("email", "")
        if isinstance(contact_id, bool) or not isinstance(contact_id, int):
            raise ValueError("Contact id must be an integer.")
        if contact_id < 1:
            raise ValueError("Contact id must be positive.")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Contact name must be a non-empty string.")
        if not isinstance(phone, str) or not isinstance(email, str):
            raise ValueError("Contact phone and email must be strings.")
        return cls(id=contact_id, name=name, phone=phone, email=email)
