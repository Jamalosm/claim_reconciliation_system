from pdf2image import convert_from_path
import pytesseract

from app.core.config import settings

pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD


class OCRReader:

    def __init__(self):
        pass

    def extract_text(self, pdf_path: str) -> str:
        """
        Convert scanned PDF pages into text using OCR.
        """

        images = convert_from_path(pdf_path)

        extracted_text = []

        for image in images:

            text = pytesseract.image_to_string(image)

            extracted_text.append(text)

        return "\n".join(extracted_text)
