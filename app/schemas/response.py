from pydantic import BaseModel
from datetime import date


class ResponseModel(BaseModel):

    status: str

    bill_no: str

    approval_url: str | None = None

    payment_url: str | None = None

    fully_settled: bool

    variance: float

    paid_remarks: str

    net_amount: float

    tds_amount: float

    utr_no: str | None = None

    utr_date: date | None = None

    new_comparisons: dict

    differences: dict
