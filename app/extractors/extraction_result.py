from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ExtractionResult:
    """
    Result returned by the generic field extractor.
    """

    field_name: str
    value: Any
    confidence: float
    matched_alias: str | None = None
    matched_pattern: str | None = None

    @property
    def found(self) -> bool:
        return self.value is not None


FieldExtractionResult = ExtractionResult
