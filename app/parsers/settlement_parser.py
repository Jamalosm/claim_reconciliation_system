from app.core.exceptions import ExtractionException
from app.core.logger import logger
from app.extractors.field_extractor import FieldExtractor
from app.extractors.patterns.settlement_patterns import SETTLEMENT_FIELD_PATTERNS
from app.extractors.settlement_table_extractor import SettlementTableExtractor
from app.schemas.settlement import SettlementModel


class SettlementParser:
    """
    Parses normalized settlement text into SettlementModel.
    """

    def __init__(self):
        self.field_extractor = FieldExtractor()

    def parse(self, text: str) -> SettlementModel:
        """
        Extract settlement fields and validate required values.
        """

        results = self.field_extractor.extract_many(
            text,
            SETTLEMENT_FIELD_PATTERNS,
            required_fields=[
                "net_amount_received",
            ],
        )

        bill_no = results["bill_no"].value

        if not bill_no:
            bill_no = SettlementTableExtractor.extract_bill_no(text)

        settlement = SettlementModel(
            claim_no=results["claim_no"].value,
            bill_no=bill_no,
            net_amount_received=results["net_amount_received"].value or 0,
            tds=results["tds"].value or 0,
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
            utr_no=results["utr_no"].value,
            utr_date=results["utr_date"].value,
        )

        missing_fields = self._missing_required_fields(settlement)

        if missing_fields:
            raise ExtractionException(
                "Settlement extraction failed. Missing required fields: "
                + ", ".join(missing_fields)
            )

        logger.info("Settlement Parsed Successfully")
        logger.info("Claim Number : %s", settlement.claim_no)
        logger.info("Bill Number : %s", settlement.bill_no)
        logger.info("Net Amount : %s", settlement.net_amount_received)
        logger.info("TDS : %s", settlement.tds)
        logger.info("UTR : %s", settlement.utr_no)
        logger.info("UTR Extracted : %s", settlement.utr_no)
        logger.info("Settlement Parser Summary : %s", settlement.model_dump())

        return settlement

    def _missing_required_fields(
        self,
        settlement: SettlementModel,
    ) -> list[str]:
        missing_fields = []

        if not settlement.bill_no and not settlement.claim_no:
            missing_fields.append("bill_no_or_claim_no")

        if settlement.net_amount_received == 0:
            missing_fields.append("net_amount_received")

        return missing_fields
