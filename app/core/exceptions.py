from fastapi import Request
from fastapi.responses import JSONResponse


class PDFReadException(Exception):
    def __init__(self, message: str):
        self.message = message


class ValidationException(Exception):
    def __init__(self, message: str):
        self.message = message


async def pdf_exception_handler(
    request: Request,
    exc: PDFReadException,
):
    return JSONResponse(
        status_code=400,
        content={
            "status": "error",
            "message": exc.message,
        },
    )


async def validation_exception_handler(
    request: Request,
    exc: ValidationException,
):
    return JSONResponse(
        status_code=400,
        content={
            "status": "error",
            "message": exc.message,
        },
    )


class ExtractionException(Exception):

    def __init__(self, message):

        self.message = message
