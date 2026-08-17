from datetime import date
from pydantic import BaseModel


class SettlementModel(BaseModel):

    claim_no: str | None = None

    bill_no: str | None = None

    net_amount_received: float = 0

    tds: float = 0

    copay: float = 0

    discount: float = 0

    addl_non_medical: float = 0

    rrr_proportionate_charges: float = 0

    doctor_fee: float = 0

    tariff_difference: float = 0

    monitoring_charges: float = 0

    general_credit: float = 0

    short_reports: float = 0

    sum_insured_exhausted: float = 0

    utr_no: str | None = None

    utr_date: date | None = None
