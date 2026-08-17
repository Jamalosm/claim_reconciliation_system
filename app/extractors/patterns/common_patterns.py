import re

from app.extractors.field_extractor import FieldPattern
from app.extractors.patterns.aliases import BILL_ALIASES, CLAIM_ALIASES
from app.extractors.value_parsers import (
    clean_identifier,
    clean_utr,
    is_positive_amount,
    is_valid_amount,
    is_valid_identifier,
    parse_amount,
    parse_date,
)

LINE_GAP = r"[^\S\r\n]*"
MULTI_LINE_GAP = r"\s{0,40}"
VALUE_GAP = r"\s*"
SEPARATOR = rf"{VALUE_GAP}(?::|#|-)?{VALUE_GAP}"
IDENTIFIER_VALUE = r"([A-Za-z0-9][A-Za-z0-9_/-]{2,})"
UTR_VALUE = r"([A-Za-z0-9]{10,22})"
AMOUNT_VALUE = r"((?:Rs|INR)?\s*[\d,]+(?:\.\d{1,2})?)"
DATE_VALUE = (
    r"(\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|"
    r"\d{4}[-/]\d{1,2}[-/]\d{1,2})"
)


def identifier_pattern(
    *,
    name: str,
    alias: str,
    regex: str,
    confidence: float,
) -> FieldPattern:
    return FieldPattern(
        name=name,
        alias=alias,
        regex=regex,
        confidence=confidence,
        cleaner=clean_identifier,
        validator=is_valid_identifier,
    )


def label_regex(label: str) -> str:
    escaped_label = re.escape(label)
    escaped_label = escaped_label.replace(r"\ ", VALUE_GAP)
    return escaped_label


def alias_identifier_patterns(
    *,
    aliases: list[str],
    base_name: str,
    confidence: float,
) -> list[FieldPattern]:
    patterns = []

    for index, alias in enumerate(aliases):
        name = alias.lower().replace("/", "_").replace(" ", "_")
        name = re.sub(r"[^a-z0-9_]+", "", name)
        patterns.append(
            identifier_pattern(
                name=f"{base_name}_{name}",
                alias=alias,
                regex=rf"(?<![A-Za-z0-9]){label_regex(alias)}\.?"
                rf"{SEPARATOR}{IDENTIFIER_VALUE}(?=$|\s)",
                confidence=max(confidence - index, 82.0),
            )
        )

    return patterns


BILL_NUMBER_PATTERNS = alias_identifier_patterns(
    aliases=BILL_ALIASES,
    base_name="bill_no",
    confidence=98.0,
)

CLAIM_NUMBER_PATTERNS = alias_identifier_patterns(
    aliases=CLAIM_ALIASES,
    base_name="claim_no",
    confidence=98.0,
)

UTR_PATTERNS = [
    identifier_pattern(
        name="utr_no",
        alias="UTR No",
        regex=(
            rf"\bUTR{LINE_GAP}"
            rf"(?:No|Number)\.?"
            rf"[:=\s]*"
            rf"([A-Z]{{3,6}}\d{{8,16}}|\d{{10,16}})"
        ),
        confidence=98.0,
    ),
    identifier_pattern(
        name="utr",
        alias="UTR",
        regex=(
            rf"\bUTR"
            rf"[:=\s]*"
            rf"([A-Z]{{3,6}}\d{{8,16}}|\d{{10,16}})"
        ),
        confidence=95.0,
    ),
     FieldPattern(
        name="utr_no",
        alias="UTR No",
        regex=(
            rf"\bUTR{LINE_GAP}"
            rf"(?:No|Number)\.?"
            rf"[:=\s]*"
            rf"([A-Z]{{3,6}}\d{{8,16}})"    # specific shape, no alternation
            rf"(?=\D|$)"                    # stop before next non-digit
        ),
        confidence=98.0,
        cleaner=clean_utr,                  # NOT clean_identifier
        validator=is_valid_identifier,
    ),

    # ------------------------------------------------------------------
    # 2. "UTR:" or bare "UTR" → same letter-prefix shape
    # ------------------------------------------------------------------
    FieldPattern(
        name="utr",
        alias="UTR",
        regex=(
            rf"\bUTR"
            rf"[:=\s]+"
            rf"([A-Z]{{3,6}}\d{{8,16}})"
            rf"(?=\D|$)"
        ),
        confidence=95.0,
        cleaner=clean_utr,
        validator=is_valid_identifier,
    ),
    FieldPattern(
        name="payment_reference",
        alias="Payment Reference",
        regex=(
            rf"\bPayment{LINE_GAP}"
            rf"(?:Reference|Ref)"
            rf"[:=\s]*"
            rf"{UTR_VALUE}"
        ),
        confidence=86.0,
        cleaner=clean_utr,
        validator=is_valid_identifier,
    ),
    FieldPattern(
        name="neft_reference",
        alias="NEFT Reference",
        regex=(
            rf"\bNEFT{LINE_GAP}"
            rf"(?:Reference|Ref)"
            rf"[:=\s]*"
            rf"{UTR_VALUE}"
        ),
        confidence=86.0,
        cleaner=clean_utr,
        validator=is_valid_identifier,
    ),
    FieldPattern(
        name="bank_reference",
        alias="Bank Reference",
        regex=(
            rf"\bBank{LINE_GAP}"
            rf"(?:Reference|Ref)"
            rf"[:=\s]*"
            rf"{UTR_VALUE}"
        ),
        confidence=85.0,
        cleaner=clean_utr,
        validator=is_valid_identifier,
    ),
    FieldPattern(
        name="reference_number",
        alias="Reference Number",
        regex=(
            rf"\bReference{LINE_GAP}"
            rf"(?:No|Number)"
            rf"[:=\s]*"
            rf"{UTR_VALUE}"
        ),
        confidence=82.0,
        cleaner=clean_utr,
        validator=is_valid_identifier,
    ),
]

UTR_DATE_PATTERNS = [
    FieldPattern(
        name="transaction_date",
        alias="Transaction Date",
        regex=rf"\bTransaction{LINE_GAP}Date{SEPARATOR}{DATE_VALUE}",
        confidence=92.0,
        cleaner=parse_date,
    ),
    FieldPattern(
        name="utr_date",
        alias="UTR Date",
        regex=rf"\bUTR{LINE_GAP}Date{SEPARATOR}{DATE_VALUE}",
        confidence=90.0,
        cleaner=parse_date,
    ),
    FieldPattern(
        name="payment_date",
        alias="Payment Date",
        regex=rf"\bPayment{LINE_GAP}Date{SEPARATOR}{DATE_VALUE}",
        confidence=86.0,
        cleaner=parse_date,
    ),
]


def amount_patterns(
    *labels: str,
    confidence: float = 90.0,
    positive: bool = False,
) -> list[FieldPattern]:

    patterns = []

    validator = (
        is_positive_amount
        if positive
        else is_valid_amount
    )

    for index, label in enumerate(labels):

        normalized_label = MULTI_LINE_GAP.join(
            re.escape(part)
            for part in label.split()
        )

        patterns.append(
            FieldPattern(
                name=(
                    label.lower()
                    .replace(" ", "_")
                    .replace("-", "_")
                ),
                alias=label,
                regex=(
                    rf"(?<![A-Za-z0-9])"
                    rf"{normalized_label}"
                    rf"\b"
                    rf"{SEPARATOR}"
                    rf"{AMOUNT_VALUE}"
                ),
                confidence=max(confidence - index, 80.0),
                cleaner=parse_amount,
                validator=validator,
            )
        )

    return patterns
