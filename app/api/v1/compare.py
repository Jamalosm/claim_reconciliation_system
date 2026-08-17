import os
import shutil
import tempfile
from fastapi import APIRouter
from fastapi import UploadFile
from fastapi import File
from celery.result import AsyncResult
from app.celery_app import celery_app
from app.core.config import settings
from app.tasks import compare_claim_task

router = APIRouter(
    prefix="/compare",
    tags=["Claim Comparison"],
)


@router.post("/")
async def compare_claim(

    approval_pdf: UploadFile = File(...),

    settlement_pdf: UploadFile = File(...),

):

    approval_path = _save_upload_file(approval_pdf)
    settlement_path = _save_upload_file(settlement_pdf)

    task = compare_claim_task.delay(
        approval_path,
        settlement_path,
        approval_pdf.filename,
        settlement_pdf.filename,
    )

    return {
        "status": "submitted",
        "message": "Files uploaded successfully. Claim reconciliation has started.",
        "task_id": task.id,
        "approval_file": approval_pdf.filename,
        "settlement_file": settlement_pdf.filename,
    }


@router.get("/{task_id}")
async def get_compare_result(task_id: str):

    result = AsyncResult(task_id, app=celery_app)

    if result.state == "PENDING":
        return {
            "task_id": task_id,
            "status": "Pending",
        }

    if result.state == "STARTED":
        return {
            "task_id": task_id,
            "status": "Processing",
        }

    if result.state == "SUCCESS":
        return {
            "task_id": task_id,
            "status": "Completed",
            "result": result.result,
        }

    if result.state == "FAILURE":
        return {
            "task_id": task_id,
            "status": "Failed",
            "error": str(result.result),
        }

    return {
        "task_id": task_id,
        "status": result.state,
    }


def _save_upload_file(uploaded_file: UploadFile) -> str:

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".pdf",
        dir=settings.UPLOAD_DIR,
    ) as temp_file:

        shutil.copyfileobj(
            uploaded_file.file,
            temp_file,
        )

        return temp_file.name
