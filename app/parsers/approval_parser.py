from app.core.exceptions import ExtractionException
from app.core.logger import logger
from app.extractors.field_extractor import FieldExtractor
from app.extractors.patterns.approval_patterns import APPROVAL_FIELD_PATTERNS
from app.schemas.approval import ApprovalModel


class ApprovalParser:
    """
    Parses normalized approval text into ApprovalModel.
    """

    REQUIRED_FIELDS = [
        "claim_no",
        "total_amount_authorised",
    ]

    AMOUNT_FIELDS = [
        "total_amount_authorised",
        "discount",
        "copay",
        "addl_non_medical",
        "rrr_proportionate_charges",
        "doctor_fee",
        "tariff_difference",
        "monitoring_charges",
        "general_credit",
        "short_reports",
        "sum_insured_exhausted",
    ]

    def __init__(self):
        self.field_extractor = FieldExtractor()

    def parse(self, text: str) -> ApprovalModel:
        """
        Extract approval fields and validate required values.
        """

        results = self.field_extractor.extract_many(
            text,
            APPROVAL_FIELD_PATTERNS,
            required_fields=self.REQUIRED_FIELDS,
        )

        approval = ApprovalModel(
            claim_no=results["claim_no"].value,
            bill_no=results["bill_no"].value,
            total_amount_authorised=results["total_amount_authorised"].value or 0,
            discount=results["discount"].value or 0,
            copay=results["copay"].value or 0,
            addl_non_medical=results["addl_non_medical"].value or 0,
            rrr_proportionate_charges=results[
                "rrr_proportionate_charges"
            ].value
            or 0,
            doctor_fee=results["doctor_fee"].value or 0,
            tariff_difference=results["tariff_difference"].value or 0,
            monitoring_charges=results["monitoring_charges"].value or 0,
            general_credit=results["general_credit"].value or 0,
            short_reports=results["short_reports"].value or 0,
            sum_insured_exhausted=results["sum_insured_exhausted"].value or 0,
        )

        missing_fields = self._missing_required_fields(approval)

        if missing_fields:
            raise ExtractionException(
                "Approval extraction failed. Missing required fields: "
                + ", ".join(missing_fields)
            )

        logger.info("Approval Letter Parsed Successfully")
        logger.info("Claim Number : %s", approval.claim_no)
        logger.info("Bill Number : %s", approval.bill_no)
        logger.info(
            "Authorized Amount : %s",
            approval.total_amount_authorised,
        )
        logger.info("Discount : %s", approval.discount)
        logger.info("Copay : %s", approval.copay)
        logger.info("Approval Parser Summary : %s", approval.model_dump())

        return approval

    def _missing_required_fields(self, approval: ApprovalModel) -> list[str]:
        missing_fields = []

        if not approval.claim_no:
            missing_fields.append("claim_no")

        if approval.total_amount_authorised == 0:
            missing_fields.append("total_amount_authorised")

        return missing_fields
