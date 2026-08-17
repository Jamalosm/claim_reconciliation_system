import os
import shutil
import tempfile
import time

from fastapi import UploadFile

from app.core.exceptions import ValidationException
from app.extractors.pdf_reader import PDFReader
from app.parsers.approval_parser import ApprovalParser
from app.parsers.settlement_parser import SettlementParser

from app.services.reconciliation_service import (
    ReconciliationService,
)
from app.services.document_classifier import DocumentClassifier

from app.core.logger import logger


class ComparisonService:

    def __init__(self):

        self.reader = PDFReader()

        self.approval_parser = ApprovalParser()

        self.settlement_parser = SettlementParser()

        self.reconciliation = ReconciliationService()

        self.document_classifier = DocumentClassifier()

    def execute(

        self,

        approval_pdf: UploadFile,

        settlement_pdf: UploadFile,

    ):

        approval_path = None
        settlement_path = None

        try:

            approval_path = self._save_temp_file(
                approval_pdf
            )

            settlement_path = self._save_temp_file(
                settlement_pdf
            )

            response = self.execute_from_paths(
                approval_path=approval_path,
                settlement_path=settlement_path,
                approval_url=approval_pdf.filename,
                payment_url=settlement_pdf.filename,
                cleanup=False,
            )

            logger.info(
                "Claim comparison completed successfully."
            )

            return response

        finally:

            self._cleanup(approval_path)

            self._cleanup(settlement_path)

    def execute_from_paths(
        self,
        approval_path: str,
        settlement_path: str,
        approval_url: str | None = None,
        payment_url: str | None = None,
        cleanup: bool = False,
    ):

        start_time = time.perf_counter()

        try:

            approval_text = self.reader.extract_text(
                approval_path
            )

            settlement_text = self.reader.extract_text(
                settlement_path
            )

            self._validate_document_types(
                approval_text,
                settlement_text,
            )

            approval = self.approval_parser.parse(
                approval_text
            )

            logger.info(
                "Approval Summary : %s",
                approval.model_dump(),
            )

            settlement = self.settlement_parser.parse(
                settlement_text
            )

            logger.info(
                "Settlement Summary : %s",
                settlement.model_dump(),
            )

            response = self.reconciliation.compare(
                approval,
                settlement,
                approval_url=approval_url,
                payment_url=payment_url,
            )

            logger.info(
                "Final Response Summary : %s",
                response.model_dump(mode="json"),
            )
            logger.info(
                "Processing Time : %.2f seconds",
                time.perf_counter() - start_time,
            )

            return response

        finally:

            if cleanup:
                self._cleanup(approval_path)
                self._cleanup(settlement_path)

    def _validate_document_types(
        self,
        approval_text: str,
        settlement_text: str,
    ) -> None:

        approval_classification = self.document_classifier.classify(
            approval_text
        )
        settlement_classification = self.document_classifier.classify(
            settlement_text
        )

        if approval_classification.document_type != DocumentClassifier.APPROVAL:
            raise ValidationException(
                "approval_pdf is not an Approval Letter."
            )

        if (
            settlement_classification.document_type
            != DocumentClassifier.SETTLEMENT
        ):
            raise ValidationException(
                "settlement_pdf is not a Settlement Advice."
            )

    def _save_temp_file(
        self,
        uploaded_file: UploadFile,
    ) -> str:

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=".pdf",
        ) as temp_file:

            shutil.copyfileobj(
                uploaded_file.file,
                temp_file,
            )

            return temp_file.name

    @staticmethod
    def _cleanup(file_path):

        if file_path and os.path.exists(file_path):

            os.remove(file_path)
