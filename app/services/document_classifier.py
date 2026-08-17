from dataclasses import dataclass

from app.core.logger import logger


@dataclass(frozen=True)
class DocumentClassification:
    document_type: str
    approval_score: int
    settlement_score: int


class DocumentClassifier:
    APPROVAL = "Approval"
    SETTLEMENT = "Settlement"
    UNKNOWN = "Unknown"

    APPROVAL_KEYWORDS = [
        "Approval Letter",
        "Pre Authorization",
        "Authorized Amount",
        "Approval",
        "Approved",
        "Sanctioned Amount",
        "Claim Approved",
    ]

    SETTLEMENT_KEYWORDS = [
        "Settlement Advice",
        "Cheque Amount",
        "NEFT",
        "UTR",
        "Transaction Date",
        "TDS",
        "Settlement",
        "Amount Paid",
    ]

    @classmethod
    def classify(cls, text: str) -> DocumentClassification:
        approval_score = cls._score(text, cls.APPROVAL_KEYWORDS)
        settlement_score = cls._score(text, cls.SETTLEMENT_KEYWORDS)

        document_type = cls.UNKNOWN

        if approval_score > settlement_score and approval_score > 0:
            document_type = cls.APPROVAL
        elif settlement_score > approval_score and settlement_score > 0:
            document_type = cls.SETTLEMENT

        logger.info("Detected Document Type : %s", document_type)
        logger.info("Approval Score : %s", approval_score)
        logger.info("Settlement Score : %s", settlement_score)

        return DocumentClassification(
            document_type=document_type,
            approval_score=approval_score,
            settlement_score=settlement_score,
        )

    @staticmethod
    def _score(text: str, keywords: list[str]) -> int:
        normalized_text = (text or "").lower()

        return sum(
            1
            for keyword in keywords
            if keyword.lower() in normalized_text
        )
