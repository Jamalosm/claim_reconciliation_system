from fastapi import FastAPI

from app.api.v1.health import router as health_router
from app.api.v1.compare import router as compare_router

from app.core.config import settings

from app.core.exceptions import (
    PDFReadException,
    ValidationException,
    pdf_exception_handler,
    validation_exception_handler,
)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    debug=settings.DEBUG,
)

# Register Exception Handlers
app.add_exception_handler(
    PDFReadException,
    pdf_exception_handler,
)

app.add_exception_handler(
    ValidationException,
    validation_exception_handler,
)

# Register Routers
app.include_router(health_router)
app.include_router(compare_router)
