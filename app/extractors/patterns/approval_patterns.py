from app.extractors.patterns.common_patterns import (
    BILL_NUMBER_PATTERNS,
    CLAIM_NUMBER_PATTERNS,
    amount_patterns,
)


APPROVAL_FIELD_PATTERNS = {
    "claim_no": CLAIM_NUMBER_PATTERNS,
    "bill_no": BILL_NUMBER_PATTERNS,
    "total_amount_authorised": amount_patterns(
        "Total Authorized Amount",
        "Total Authorised Amount",
        "Pre Authorized Amount",
        "Pre Authorised Amount",
        "Authorized Amount",
        "Authorised Amount",
        "Approved Amount",
        "Sanctioned Amount",
        confidence=95.0,
        positive=True,
    ),
    "discount": amount_patterns(
        "Discount",
        "Hospital Discount",
        confidence=88.0,
    ),
    "copay": amount_patterns(
        "Copay",
        "Co Payment",
        "Co-Payment",
        confidence=88.0,
    ),
    "doctor_fee": amount_patterns(
        "Doctor Fee",
        "Doctor Fees",
        "Doctors Fees",
        "Surgeon Fees",
        "Doctors Surgeons Fees",
        confidence=84.0,
    ),
    "tariff_difference": amount_patterns(
        "Tariff Difference",
        "Tariff Diff",
        confidence=84.0,
    ),
    "addl_non_medical": amount_patterns(
        "Non Medical",
        "Additional Non Medical",
        "Addl Non Medical",
        confidence=82.0,
    ),
    "rrr_proportionate_charges": amount_patterns(
        "RRR Proportionate Charges",
        "Proportionate Charges",
        "Proportionate Deduction",
        confidence=82.0,
    ),
    "monitoring_charges": amount_patterns(
        "Monitoring Charges",
        confidence=82.0,
    ),
    "general_credit": amount_patterns(
        "General Credit",
        confidence=82.0,
    ),
    "short_reports": amount_patterns(
        "Short Reports",
        "Short Report",
        "Reports Shortfall",
        confidence=82.0,
    ),
    "sum_insured_exhausted": amount_patterns(
        "Sum Insured Exhausted",
        "SI Exhausted",
        "Sum Insured Balance Exhausted",
        confidence=82.0,
    ),
}

# Backward-compatible alias for older parser code/tests.
APPROVAL_REGEX = APPROVAL_FIELD_PATTERNS
