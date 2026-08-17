import re

from app.core.logger import logger
from app.extractors.value_parsers import is_valid_identifier


class SettlementTableExtractor:
    """
    Extracts settlement-only table fields that are not label-value pairs.
    """

    HEADER_PATTERN = re.compile(
        r"\bBill\s+No\.?\s+"
        r"Service\s+Type\s+"
        r"Claimed\s+Amount\s+"
        r"Deduction\s+Amount\s+"
        r"Discount\s+"
        r"Settled\s+Amount\s+"
        r"Remarks\b",
        re.IGNORECASE,
    )

    HEADER_WORDS = {
        "bill no",
        "bill no.",
        "service type",
        "claimed amount",
        "deduction amount",
        "discount",
        "settled amount",
        "remarks",
    }

    @classmethod
    def extract_bill_no(cls, text: str) -> str | None:
        bill_no = cls._extract_from_multiline_table(text)

        if not bill_no:
            bill_no = cls._extract_from_single_line_table(text)

        if bill_no:
            logger.info(
                "Settlement table Bill No extracted: %s",
                bill_no,
            )

        return bill_no

    @classmethod
    def _extract_from_multiline_table(cls, text: str) -> str | None:
        lines = [
            line.strip()
            for line in text.splitlines()
            if line.strip()
        ]

        for index, line in enumerate(lines):
            if not re.search(r"\bBill\s+No\.?\b", line, re.IGNORECASE):
                continue

            remarks_index = cls._find_remarks_index(lines, index)

            if remarks_index is None:
                continue

            for candidate in lines[remarks_index + 1 : remarks_index + 8]:
                bill_no = cls._clean_candidate(candidate)

                if bill_no:
                    return bill_no

        return None

    @classmethod
    def _extract_from_single_line_table(cls, text: str) -> str | None:
        match = cls.HEADER_PATTERN.search(text)

        if not match:
            return None

        remaining_text = text[match.end() :]

        for candidate in re.split(r"\s+", remaining_text.strip()):
            bill_no = cls._clean_candidate(candidate)

            if bill_no:
                return bill_no

        return None

    @classmethod
    def _find_remarks_index(
        cls,
        lines: list[str],
        start_index: int,
    ) -> int | None:
        for index in range(start_index, min(start_index + 12, len(lines))):
            if re.search(r"\bRemarks\b", lines[index], re.IGNORECASE):
                return index

        return None

    @classmethod
    def _clean_candidate(cls, candidate: str) -> str | None:
        value = candidate.strip().strip(":;-.,")
        normalized = re.sub(r"\s+", " ", value).lower()

        if normalized in cls.HEADER_WORDS:
            return None

        if not re.fullmatch(r"[A-Za-z0-9/-]+", value):
            return None

        if not is_valid_identifier(value):
            return None

        return value
