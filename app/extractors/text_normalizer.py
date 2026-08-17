import re
import unicodedata


class TextNormalizer:
    """
    Normalizes native and OCR text into a regex-friendly format.
    """

    _LABEL_REPLACEMENTS = {
        "bill number": "Bill No",
        "bill no.": "Bill No",
        "invoice number": "Invoice No",
        "invoice no.": "Invoice No",
        "claim number": "Claim No",
        "claim no.": "Claim No",
        "authorization number": "Authorization No",
        "authorisation number": "Authorization No",
        "authorization no.": "Authorization No",
        "authorisation no.": "Authorization No",
        "cashless number": "Cashless No",
        "cashless no.": "Cashless No",
        "cheque amount": "Net Amount",
        "net amount paid": "Net Amount",
        "net amount received": "Net Amount",
        "co payment": "Copay",
        "co-payment": "Copay",
    }

    def normalize(self, text: str) -> str:
        text = self._normalize_unicode(text)
        text = self._normalize_line_endings(text)
        text = self._normalize_currency(text)
        text = self._normalize_punctuation(text)
        text = self._remove_ocr_garbage(text)
        text = self._fix_broken_line_breaks(text)
        text = self._normalize_labels(text)
        text = self._collapse_spaces(text)
        text = self._remove_duplicate_empty_lines(text)

        return text.strip()

    def _normalize_unicode(self, text: str) -> str:
        return unicodedata.normalize("NFKC", text or "")

    def _normalize_line_endings(self, text: str) -> str:
        return text.replace("\r\n", "\n").replace("\r", "\n")

    def _normalize_currency(self, text: str) -> str:
        text = text.replace("₹", " Rs ")
        text = text.replace("â‚¹", " Rs ")
        text = re.sub(r"\bINR\b", " Rs ", text, flags=re.IGNORECASE)
        text = re.sub(r"\bRs\.\s*", " Rs ", text, flags=re.IGNORECASE)
        return text.replace("Rs/-", " Rs ")

    def _normalize_punctuation(self, text: str) -> str:
        replacements = {
            "\u2013": "-",
            "\u2014": "-",
            "\u2212": "-",
            "\u2018": "'",
            "\u2019": "'",
            "\u201c": '"',
            "\u201d": '"',
            "\xa0": " ",
            ";": ":",
        }

        for source, target in replacements.items():
            text = text.replace(source, target)

        return text

    def _remove_ocr_garbage(self, text: str) -> str:
        text = re.sub(r"[|]{2,}", " ", text)
        text = re.sub(r"[_]{2,}", " ", text)
        text = re.sub(r"[^\S\r\n]+", " ", text)
        return text

    def _fix_broken_line_breaks(self, text: str) -> str:
        text = re.sub(r"([A-Za-z])-\n([A-Za-z])", r"\1\2", text)
        text = re.sub(r"([:/-])\n", r"\1 ", text)
        return text

    def _normalize_labels(self, text: str) -> str:
        for source, target in self._LABEL_REPLACEMENTS.items():
            text = re.sub(
                rf"\b{re.escape(source)}\b",
                target,
                text,
                flags=re.IGNORECASE,
            )

        return text

    def _collapse_spaces(self, text: str) -> str:
        normalized_lines = []

        for line in text.splitlines():
            normalized_lines.append(re.sub(r"[ \t]+", " ", line).strip())

        return "\n".join(normalized_lines)

    def _remove_duplicate_empty_lines(self, text: str) -> str:
        return re.sub(r"\n{3,}", "\n\n", text)
