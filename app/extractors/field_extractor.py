import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.core.logger import logger
from app.extractors.confidence_engine import ConfidenceEngine
from app.extractors.extraction_result import ExtractionResult


ValueCleaner = Callable[[str], Any]
ValueValidator = Callable[[Any], bool]


@dataclass(frozen=True)
class FieldPattern:
    """
    One extraction attempt for a field.
    """

    name: str
    regex: str
    confidence: float = 90.0
    cleaner: ValueCleaner | None = None
    validator: ValueValidator | None = None
    alias: str | None = None


class FieldExtractor:
    """
    Tries every pattern and every match until the best valid value is found.
    """

    def __init__(
        self,
        confidence_engine: ConfidenceEngine | None = None,
    ):
        self.confidence_engine = (
            confidence_engine or ConfidenceEngine()
        )

    def extract(
        self,
        text: str,
        field_name: str,
        patterns: list[FieldPattern],
        default: Any = None,
        warn_missing: bool = False,
    ) -> ExtractionResult:

        best_result: ExtractionResult | None = None
        best_rejected_result: ExtractionResult | None = None

        # Try every pattern
        for pattern in patterns:

            # Try every occurrence of that pattern
            for match in re.finditer(
                pattern.regex,
                text,
                flags=re.IGNORECASE | re.MULTILINE,
            ):

                raw_value = match.group(1).strip()

                value = self._clean_value(
                    pattern,
                    raw_value,
                )

                confidence = self.confidence_engine.score_pattern(
                    base_confidence=pattern.confidence,
                    value=(
                        str(value)
                        if value is not None
                        else None
                    ),
                )

                result = ExtractionResult(
                    field_name=field_name,
                    value=value,
                    confidence=confidence,
                    matched_alias=(
                        pattern.alias or pattern.name
                    ),
                    matched_pattern=pattern.regex,
                )

                # -----------------------------------------
                # 1. Validate extracted value
                # -----------------------------------------

                if not self._is_valid(pattern, value):

                    logger.warning(
                        "Rejected invalid extraction "
                        "field=%s value=%s alias=%s "
                        "regex=%s confidence=%s",
                        field_name,
                        value,
                        result.matched_alias,
                        pattern.name,
                        confidence,
                    )

                    best_rejected_result = self._best_result(
                        best_rejected_result,
                        result,
                    )

                    continue

                # -----------------------------------------
                # 2. Check confidence
                # -----------------------------------------

                if (
                    confidence
                    < self.confidence_engine.field_threshold
                ):

                    logger.warning(
                        "Rejected low-confidence extraction "
                        "field=%s value=%s alias=%s "
                        "regex=%s confidence=%s",
                        field_name,
                        value,
                        result.matched_alias,
                        pattern.name,
                        confidence,
                    )

                    best_rejected_result = self._best_result(
                        best_rejected_result,
                        result,
                    )

                    continue

                # -----------------------------------------
                # 3. Keep the best valid candidate
                # -----------------------------------------

                if (
                    best_result is None
                    or result.confidence
                    > best_result.confidence
                ):
                    best_result = result

        # ---------------------------------------------
        # 4. Return best valid candidate
        # ---------------------------------------------

        if best_result is not None:

            self._log_success(
                field_name,
                best_result,
                best_result.matched_alias
                or field_name,
            )

            return best_result

        # ---------------------------------------------
        # 5. No valid result found
        # ---------------------------------------------

        if warn_missing:

            logger.warning(
                "Field extraction failed after all patterns: %s",
                field_name,
            )

        else:

            logger.debug(
                "Optional field extraction skipped "
                "after all patterns: %s",
                field_name,
            )

        # ---------------------------------------------
        # 6. Return default / rejected result
        # ---------------------------------------------

        return ExtractionResult(
            field_name=field_name,
            value=default,
            confidence=(
                best_rejected_result.confidence
                if best_rejected_result
                else 0.0
            ),
            matched_alias=(
                best_rejected_result.matched_alias
                if best_rejected_result
                else None
            ),
            matched_pattern=(
                best_rejected_result.matched_pattern
                if best_rejected_result
                else None
            ),
        )

    def extract_many(
        self,
        text: str,
        pattern_map: dict[str, list[FieldPattern]],
        required_fields: list[str] | None = None,
    ) -> dict[str, ExtractionResult]:

        required_fields = required_fields or []

        return {
            field_name: self.extract(
                text=text,
                field_name=field_name,
                patterns=patterns,
                warn_missing=(
                    field_name in required_fields
                ),
            )
            for field_name, patterns in pattern_map.items()
        }

    def _clean_value(
        self,
        pattern: FieldPattern,
        raw_value: str,
    ) -> Any:

        if pattern.cleaner is None:
            return raw_value

        try:
            return pattern.cleaner(raw_value)

        except (TypeError, ValueError) as exc:

            logger.warning(
                "Cleaner failed for alias=%s "
                "raw_value=%s error=%s",
                pattern.alias or pattern.name,
                raw_value,
                exc,
            )

            return None

    def _is_valid(
        self,
        pattern: FieldPattern,
        value: Any,
    ) -> bool:

        if value is None:
            return False

        if pattern.validator is None:
            return True

        return pattern.validator(value)

    def _best_result(
        self,
        current: ExtractionResult | None,
        candidate: ExtractionResult,
    ) -> ExtractionResult:

        if current is None:
            return candidate

        if candidate.confidence > current.confidence:
            return candidate

        return current

    def _log_success(
        self,
        field_name: str,
        result: ExtractionResult,
        pattern_name: str,
    ) -> None:

        logger.info(
            "Field=%s Value=%s Alias=%s "
            "Regex=%s Confidence=%s%%",
            field_name,
            result.value,
            result.matched_alias,
            pattern_name,
            result.confidence,
        )