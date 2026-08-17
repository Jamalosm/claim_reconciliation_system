from datetime import date

from app.parsers.approval_parser import ApprovalParser
from app.parsers.settlement_parser import SettlementParser
from app.schemas.approval import ApprovalModel
from app.schemas.settlement import SettlementModel
from app.services.document_classifier import DocumentClassifier
from app.services.reconciliation_service import ReconciliationService


def test_settlement_extracts_bill_number_with_priority():
    text = """
    Claim No: CLAIM-111
    Hospital Bill Number: HOSP-BILL-999
    Bill Number: BILL-222
    Invoice Number: INV-333
    Net Amount Received: 1000
    """

    settlement = SettlementParser().parse(text)

    assert settlement.bill_no == "HOSP-BILL-999"
    assert settlement.claim_no == "CLAIM-111"


def test_missing_bill_number_does_not_use_claim_number_as_bill_number():
    approval = ApprovalModel(
        claim_no="CLAIM-111",
        total_amount_authorised=1000,
    )
    settlement = SettlementModel(
        claim_no="CLAIM-111",
        net_amount_received=1000,
    )

    response = ReconciliationService().compare(approval, settlement)

    assert response.bill_no == ""


def test_settlement_extracts_utr_and_utr_date():
    text = """
    Claim No: CLAIM-111
    Net Amount Received: 1000
    Bank Reference: BANKREF12345
    UTR Date: 31/07/2026
    """

    settlement = SettlementParser().parse(text)

    assert settlement.utr_no == "BANKREF12345"
    assert settlement.utr_date == date(2026, 7, 31)


def test_settlement_extracts_utr_when_value_is_glued_to_next_label():
    text = """
    Settlement Advice
    Claim No: CLAIM-111
    Bill No: BILL-111
    Cheque Amount: 120393
    TDS: 13377
    UTR No:HDFCH01136589910and Transaction Date 19-07-2026
    """

    settlement = SettlementParser().parse(text)

    assert settlement.utr_no == "HDFCH01136589910"
    assert settlement.utr_date == date(2026, 7, 19)


def test_settlement_extracts_digit_only_utr():
    text = """
    Settlement Advice
    Claim No: CLAIM-111
    Bill No: BILL-111
    Cheque Amount: 120393
    TDS: 13377
    UTR:607198243703
    """

    settlement = SettlementParser().parse(text)

    assert settlement.utr_no == "607198243703"


def test_settlement_extracts_digit_only_utr_no():
    text = """
    Settlement Advice
    Claim No: CLAIM-111
    Bill No: BILL-111
    Cheque Amount: 120393
    TDS: 13377
    UTR No:607198243703
    """

    settlement = SettlementParser().parse(text)

    assert settlement.utr_no == "607198243703"


def test_settlement_extracts_actual_pdf_text_shape():
    text = """
    Settlement Advice
    Claim No: RC-HS26-15810836
    Bill No.
    Service Type
    Claimed Amount
    Deduction Amount
    Discount
    Settled Amount
    Remarks
    4536
    Surgical package
    136500
    0
    0
    136500
    Cheque Amount
    120393
    TDS
    13377
    (Less) Early Payment Discount
    Amount
    2730
    UTR No: HDFCH01136589910
    Transaction Date: 19-07-2026
    """

    settlement = SettlementParser().parse(text)

    assert settlement.claim_no == "RC-HS26-15810836"
    assert settlement.bill_no == "4536"
    assert settlement.net_amount_received == 120393.0
    assert settlement.tds == 13377.0
    assert settlement.discount == 2730.0
    assert settlement.utr_no == "HDFCH01136589910"
    assert settlement.utr_date == date(2026, 7, 19)


def test_remarks_split_up_numbers_are_not_used_as_discount():
    text = """
    Settlement Advice
    Claim No: CLAIM-111
    Bill No: BILL-111
    Cheque Amount: 120393
    TDS: 13377
    Remarks:
    2000 + 730
    Transaction Date: 19-07-2026
    """

    settlement = SettlementParser().parse(text)

    assert settlement.discount == 0


def test_generic_authoritative_discount_label_extracts_amount():
    text = """
    Settlement Advice
    Claim No: CLAIM-111
    Bill No: BILL-111
    Cheque Amount: 120393
    TDS: 13377
    Discount: 500
    """

    settlement = SettlementParser().parse(text)

    assert settlement.discount == 500.0


def test_net_amount_and_tds_extraction_remain_unchanged():
    text = """
    Settlement Advice
    Claim No: CLAIM-111
    Bill No: BILL-111
    Cheque Amount
    120393
    TDS
    13377
    """

    settlement = SettlementParser().parse(text)

    assert settlement.net_amount_received == 120393.0
    assert settlement.tds == 13377.0


def test_document_classifier_detects_approval_and_settlement():
    approval = DocumentClassifier.classify(
        "Approval Letter Claim Approved Authorized Amount 136500"
    )
    settlement = DocumentClassifier.classify(
        "Settlement Advice Cheque Amount UTR TDS Transaction Date"
    )

    assert approval.document_type == DocumentClassifier.APPROVAL
    assert settlement.document_type == DocumentClassifier.SETTLEMENT


def test_reconciliation_returns_new_comparisons_and_differences():
    approval = ApprovalModel(
        bill_no="BILL-1",
        claim_no="CLAIM-1",
        total_amount_authorised=1000,
        copay=50,
        discount=20,
        addl_non_medical=10,
        rrr_proportionate_charges=5,
        doctor_fee=15,
        tariff_difference=25,
        general_credit=30,
        monitoring_charges=35,
        short_reports=40,
        sum_insured_exhausted=45,
    )
    settlement = SettlementModel(
        bill_no="BILL-2",
        claim_no="CLAIM-1",
        net_amount_received=900,
        tds=50,
        copay=60,
        discount=25,
        addl_non_medical=20,
        rrr_proportionate_charges=15,
        doctor_fee=25,
        tariff_difference=35,
        general_credit=40,
        monitoring_charges=45,
        short_reports=50,
        sum_insured_exhausted=55,
        utr_no="UTR123",
        utr_date=date(2026, 7, 31),
    )

    response = ReconciliationService().compare(
        approval,
        settlement,
        approval_url="approval.pdf",
        payment_url="payment.pdf",
    )

    assert response.approval_url == "approval.pdf"
    assert response.payment_url == "payment.pdf"
    assert response.utr_no == "UTR123"
    assert response.utr_date == date(2026, 7, 31)
    assert response.bill_no == "BILL-2"
    assert response.new_comparisons["approval_copay"] == 50
    assert response.new_comparisons["advice_copay"] == 60
    assert response.new_comparisons["approval_doctors_surgeons_fees"] == 15
    assert response.new_comparisons["advice_doctors_surgeons_fees"] == 25
    assert response.differences["total_amount_disallowed"] == 50
    assert response.differences["discount"] == 25
    assert response.differences["copay"] == 25
    assert response.differences["others"] == 0
    assert response.paid_remarks == (
        "Settlement variance is due to Discount and Copayment."
    )


def test_unexplained_variance_is_attributed_to_others():
    approval = ApprovalModel(
        bill_no="BILL-1",
        claim_no="CLAIM-1",
        total_amount_authorised=1000,
    )
    settlement = SettlementModel(
        bill_no="BILL-1",
        claim_no="CLAIM-1",
        net_amount_received=900,
        tds=50,
    )

    response = ReconciliationService().compare(approval, settlement)

    assert response.differences["others"] == 50
    assert response.paid_remarks == (
        "Settlement variance of Rs 50 remains after comparing all supported "
        "deduction fields."
    )


def test_exact_pdf_numbers_attribute_variance_to_discount():
    approval = ApprovalModel(
        bill_no=None,
        claim_no="RC-HS26-15810836",
        total_amount_authorised=136500,
    )
    settlement = SettlementModel(
        bill_no="4536",
        claim_no="RC-HS26-15810836",
        net_amount_received=120393,
        tds=13377,
        discount=2730,
        utr_no="HDFCH01136589910",
        utr_date=date(2026, 7, 19),
    )

    response = ReconciliationService().compare(approval, settlement)

    assert response.bill_no == "4536"
    assert response.variance == 2730
    assert response.differences["discount"] == 2730
    assert response.differences["others"] == 0
    assert response.paid_remarks == "Settlement variance is due to Discount."


def test_fully_settled_uses_ten_rupee_tolerance():
    approval = ApprovalModel(
        bill_no="BILL-1",
        claim_no="CLAIM-1",
        total_amount_authorised=1000,
    )
    settlement = SettlementModel(
        bill_no="BILL-1",
        claim_no="CLAIM-1",
        net_amount_received=994,
    )

    response = ReconciliationService().compare(approval, settlement)

    assert response.fully_settled is True
    assert response.paid_remarks == "Claim fully settled."
