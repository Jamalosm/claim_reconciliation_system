from app.schemas.response import ResponseModel

from app.schemas.approval import ApprovalModel

from app.schemas.settlement import SettlementModel

from app.services.remarks_service import RemarksService
from app.core.logger import logger


class ReconciliationService:

    DEDUCTION_FIELDS = [

        "discount",

        "copay",

        "addl_non_medical",

        "rrr_proportionate_charges",

        "doctor_fee",

        "tariff_difference",

        "general_credit",

        "monitoring_charges",

        "short_reports",

        "sum_insured_exhausted",

    ]

    def compare(

        self,

        approval: ApprovalModel,

        settlement: SettlementModel,

        approval_url: str | None = None,

        payment_url: str | None = None,

    ) -> ResponseModel:

        variance = (

            approval.total_amount_authorised

            -

            (

                settlement.net_amount_received

                +

                settlement.tds

            )

        )

        fully_settled = (

            -10 <= variance <= 10

        )

        field_differences = self._attribute_differences(
            settlement,
            variance,
        )

        differences = {
            "total_amount_disallowed": round(variance, 2),
            "discount": field_differences["discount"],
            "copay": field_differences["copay"],
            "others": field_differences["others"],
            "addl_non_medical": field_differences["addl_non_medical"],
            "rrr_proportionate_charges": field_differences[
                "rrr_proportionate_charges"
            ],
            "doctor_fee": field_differences["doctor_fee"],
            "tariff_difference": field_differences["tariff_difference"],
            "general_credit": field_differences["general_credit"],
            "monitoring_charges": field_differences["monitoring_charges"],
            "short_reports": field_differences["short_reports"],
            "sum_insured_exhausted": field_differences[
                "sum_insured_exhausted"
            ],
        }

        new_comparisons = self._build_new_comparisons(
            approval,
            settlement,
        )

        remarks = RemarksService.generate(

            differences,

            fully_settled,

            variance,

        )

        bill_no = self._select_bill_no(
            approval,
            settlement,
        )

        logger.info(
            "Comparison Summary : bill_no=%s fully_settled=%s variance=%s",
            bill_no,
            fully_settled,
            round(variance, 2),
        )
        logger.info("New Comparisons : %s", new_comparisons)
        logger.info("Differences : %s", differences)
        logger.info("Final Remarks : %s", remarks)

        return ResponseModel(

            status="success",

            bill_no=bill_no,

            approval_url=approval_url,

            payment_url=payment_url,

            fully_settled=fully_settled,

            variance=round(

                variance,

                2,

            ),

            paid_remarks=remarks,

            net_amount=settlement.net_amount_received,

            tds_amount=settlement.tds,

            utr_no=settlement.utr_no,

            utr_date=settlement.utr_date,

            new_comparisons=new_comparisons,

            differences=differences,

        )

    def _build_new_comparisons(
        self,
        approval: ApprovalModel,
        settlement: SettlementModel,
    ) -> dict:

        comparisons = {}

        comparison_fields = {
            "copay": "copay",
            "discount": "discount",
            "addl_non_medical": "addl_non_medical",
            "rrr_proportionate_charges": "rrr_proportionate_charges",
            "doctors_surgeons_fees": "doctor_fee",
            "tariff_difference": "tariff_difference",
            "general_credit": "general_credit",
            "monitoring_charges": "monitoring_charges",
            "short_reports": "short_reports",
            "sum_insured_exhausted": "sum_insured_exhausted",
        }

        for response_name, model_field in comparison_fields.items():
            comparisons[f"approval_{response_name}"] = getattr(
                approval,
                model_field,
                0,
            )
            comparisons[f"advice_{response_name}"] = getattr(
                settlement,
                model_field,
                0,
            )

        return comparisons

    def _attribute_differences(
        self,
        settlement: SettlementModel,
        variance: float,
    ) -> dict:

        differences = {
            field: 0
            for field in self.DEDUCTION_FIELDS
        }

        if variance <= 0:
            differences["others"] = round(variance, 2)
            return differences

        remaining = round(variance, 2)

        for field in self.DEDUCTION_FIELDS:
            extracted_value = round(
                float(getattr(settlement, field, 0) or 0),
                2,
            )

            if extracted_value <= 0:
                continue

            attributed_value = min(remaining, extracted_value)
            differences[field] = round(attributed_value, 2)
            remaining = round(remaining - attributed_value, 2)

            if remaining == 0:
                break

        differences["others"] = remaining

        return differences

    def _select_bill_no(
        self,
        approval: ApprovalModel,
        settlement: SettlementModel,
    ) -> str:

        return (
            settlement.bill_no
            or approval.bill_no
            or ""
        )
