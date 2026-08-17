from app.core.logger import logger


class RemarksService:

    FIELD_LABELS = {
        "discount": "Discount",
        "copay": "Copayment",
        "addl_non_medical": "Additional Non Medical",
        "rrr_proportionate_charges": "RRR Proportionate Charges",
        "doctor_fee": "Doctors/Surgeons Fees",
        "tariff_difference": "Tariff Difference",
        "general_credit": "General Credit",
        "monitoring_charges": "Monitoring Charges",
        "short_reports": "Short Reports",
        "sum_insured_exhausted": "Sum Insured Exhausted",
        "others": "Other Deductions",
    }

    @staticmethod
    def generate(
        differences: dict,
        fully_settled: bool = True,
        variance: float = 0,
    ) -> str:

        if fully_settled:
            remark = "Claim fully settled."
            logger.info("Paid Remark Generated : %s", remark)
            return remark

        deduction_reasons = []

        for field, label in RemarksService.FIELD_LABELS.items():

            if field == "others":
                continue

            value = differences.get(field, 0)

            if round(value, 2) != 0:
                deduction_reasons.append(label)

        unidentified_difference = round(differences.get("others", 0), 2)

        if len(deduction_reasons) == 1 and unidentified_difference == 0:
            remark = (
                "Settlement variance is due to "
                f"{deduction_reasons[0]}."
            )
            logger.info("Paid Remark Generated : %s", remark)
            return remark

        if len(deduction_reasons) > 1 and unidentified_difference == 0:
            remark = (
                "Settlement variance is due to "
                f"{RemarksService._join_reasons(deduction_reasons)}."
            )
            logger.info("Paid Remark Generated : %s", remark)
            return remark

        if deduction_reasons and unidentified_difference != 0:
            remark = (
                "Settlement variance is partially explained by "
                f"{RemarksService._join_reasons(deduction_reasons)}; "
                "balance difference of Rs "
                f"{RemarksService._format_amount(unidentified_difference)} "
                "could not be attributed to any identified deduction category."
            )
            logger.info("Paid Remark Generated : %s", remark)
            return remark

        remark = (
            "Settlement variance of Rs "
            f"{RemarksService._format_amount(variance)} remains "
            "after comparing all supported deduction fields."
        )
        logger.info("Paid Remark Generated : %s", remark)
        return remark

    @staticmethod
    def _join_reasons(reasons: list[str]) -> str:
        if len(reasons) == 1:
            return reasons[0]

        return ", ".join(reasons[:-1]) + " and " + reasons[-1]

    @staticmethod
    def _format_amount(value: float) -> str:
        amount = float(abs(round(value, 2)))

        if amount.is_integer():
            return str(int(amount))

        return str(amount)
