import re

PHONE_RE = re.compile(r"^\+?[0-9]{10,15}$")


def normalize_phone(raw_phone: str | None) -> str:
    """Normalize phone/WhatsApp number by stripping spaces, hyphens, and parentheses."""
    if not raw_phone:
        return ""
    cleaned = re.sub(r"[\s\-().]", "", raw_phone.strip())
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    return cleaned


def is_valid_phone(raw_phone: str | None) -> bool:
    normalized = normalize_phone(raw_phone)
    return bool(PHONE_RE.match(normalized))


def to_whatsapp_e164_digits(raw_phone: str | None, default_country_code: str = "91") -> str:
    """Convert phone number to Meta WhatsApp Cloud API digits-only international format."""
    normalized = normalize_phone(raw_phone)
    digits = "".join(ch for ch in normalized if ch.isdigit())
    if len(digits) == 10:
        return f"{default_country_code}{digits}"
    return digits
