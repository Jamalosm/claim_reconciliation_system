from pathlib import Path

from app.core.exceptions import PDFReadException
from app.core.logger import logger
from app.extractors.confidence_engine import ConfidenceEngine
from app.extractors.native_reader import NativePDFReader
from app.extractors.ocr_reader import OCRReader
from app.extractors.text_normalizer import TextNormalizer


class PDFReader:
    """
    Orchestrates native extraction, OCR fallback, and text normalization.
    """

    def __init__(self):
        self.native_reader = NativePDFReader()
        self.ocr_reader = OCRReader()
        self.normalizer = TextNormalizer()
        self.confidence_engine = ConfidenceEngine()

    def extract_text(self, pdf_path: str) -> str:
        """
        Extract normalized text from a PDF.
        """

        path = Path(pdf_path)

        if not path.exists():
            raise PDFReadException(f"PDF not found : {path}")

        native_text = self.native_reader.extract_text(path)
        normalized_native_text = self.normalizer.normalize(native_text)

        if self.confidence_engine.is_text_quality_good(normalized_native_text):
            logger.info("Native text extraction successful. OCR skipped.")
            return normalized_native_text

        logger.info("Low native text quality detected. Falling back to OCR.")

        ocr_text = self.ocr_reader.extract_text(str(path))
        normalized_ocr_text = self.normalizer.normalize(ocr_text)

        if not normalized_ocr_text.strip():
            raise PDFReadException("Unable to extract text from PDF.")

        return normalized_ocr_text

