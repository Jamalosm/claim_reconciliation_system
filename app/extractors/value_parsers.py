from datetime import date, datetime
import re


INVALID_IDENTIFIER_VALUES = {
    "patient",
    "patientname",
    "name",
    "age",
    "gender",
    "hospital",
    "doctor",
    "date",
    "billdate",
    "amount",
    "billamount",
    "discount",
    "copay",
    "co-payment",
    "tds",
    "total",
    "claim",
    "invoice",
    "number",
    "no",
    "authorization",
    "authorisation",
}


def clean_identifier(value: str) -> str:
    return value.strip().strip(":;-.,")


def clean_utr(value: str | None) -> str | None:
    if not value:
        return None

    cleaned = clean_identifier(value)
    match = re.match(
        r"([A-Z]{3,8}\d{5,16}|\d{10,16})",
        cleaned,
        flags=re.IGNORECASE,
    )

    if not match:
        return None

    return match.group(1).upper()


def is_valid_identifier(value: str | None) -> bool:
    if not value:
        return False

    cleaned = clean_identifier(str(value))
    normalized = re.sub(r"[^A-Za-z0-9]", "", cleaned).lower()

    if normalized in INVALID_IDENTIFIER_VALUES:
        return False

    if len(cleaned) < 3:
        return False

    return any(char.isdigit() for char in cleaned)


def is_valid_amount(value: float | int | None) -> bool:
    if value is None:
        return False

    return float(value) >= 0


def is_positive_amount(value: float | int | None) -> bool:
    if value is None:
        return False

    return float(value) > 0


def parse_amount(value: str | None, default: float = 0.0) -> float:
    if value is None:
        return default

    cleaned = value.strip()
    cleaned = cleaned.replace("₹", "")
    cleaned = cleaned.replace("â‚¹", "")
    cleaned = re.sub(r"\bINR\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bRs\.?\b", "", cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.replace("/-", "")
    cleaned = re.sub(r"[^\d.\-]", "", cleaned)

    if cleaned in {"", ".", "-", "-."}:
        return default

    return float(cleaned)


def parse_date(value: str | None) -> date | None:
    if not value:
        return None

    normalized = value.strip().replace("/", "-")

    for date_format in ("%d-%m-%Y", "%d-%m-%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(normalized, date_format).date()
        except ValueError:
            continue

    return None
