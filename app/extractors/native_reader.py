from pathlib import Path
from pypdf import PdfReader
from app.core.exceptions import PDFReadException
from app.core.logger import logger


class NativePDFReader:
    """
    Extracts text from digital PDFs using pypdf.
    """

    def extract_text(self, pdf_path: str | Path) -> str:
        path = Path(pdf_path)

        if not path.exists():
            raise PDFReadException(f"PDF not found : {path}")

        extracted_pages: list[str] = []

        try:
            reader = PdfReader(str(path))

            for page_number, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ""
                extracted_pages.append(page_text)

                logger.info(
                    "Native extraction page %s produced %s characters",
                    page_number,
                    len(page_text),
                )

            return "\n".join(extracted_pages)

        except Exception as exc:
            logger.exception(exc)
            raise PDFReadException(f"Unable to read PDF : {exc}")

