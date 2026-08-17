from app.core.logger import logger
from app.extractors.extraction_result import ExtractionResult
from app.utils.constants import (
    FIELD_CONFIDENCE_THRESHOLD,
    PDF_CONFIDENCE_THRESHOLD,
    PDF_REQUIRED_FIELDS,
)


class ConfidenceEngine:
    """
    Scores PDF text quality and extracted field confidence.
    """

    def __init__(self, field_threshold: float = FIELD_CONFIDENCE_THRESHOLD):
        self.field_threshold = field_threshold

    def is_text_quality_good(self, text: str) -> bool:
        if not text.strip():
            logger.warning("No text extracted from PDF.")
            return False

        matched_keywords = []
        normalized_text = text.lower()

        for keyword in PDF_REQUIRED_FIELDS:
            if keyword.lower() in normalized_text:
                matched_keywords.append(keyword)

        confidence_score = len(matched_keywords)

        logger.info(
            "PDF confidence score : %s/%s",
            confidence_score,
            len(PDF_REQUIRED_FIELDS),
        )
        logger.info("Matched fields : %s", matched_keywords)

        return confidence_score >= PDF_CONFIDENCE_THRESHOLD

    def score_pattern(
        self,
        *,
        base_confidence: float,
        value: str | None,
    ) -> float:
        if not value:
            return 0.0

        normalized_value = value.strip()
        confidence = base_confidence

        if len(normalized_value) <= 2:
            confidence -= 25.0

        if any(char.isalnum() for char in normalized_value):
            confidence += 5.0

        if normalized_value.isalpha():
            confidence -= 15.0

        return round(max(0.0, min(confidence, 100.0)), 2)

    def warn_if_low(self, result: ExtractionResult) -> None:
        if result.found and result.confidence < self.field_threshold:
            logger.warning(
                "Low confidence field extraction: %s=%s confidence=%s",
                result.field_name,
                result.value,
                result.confidence,
            )
