from pydantic import BaseModel


class CompareRequest(BaseModel):

    bill_no: str