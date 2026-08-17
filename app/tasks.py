from app.celery_app import celery_app
from app.services.comparison_service import ComparisonService


@celery_app.task(name="compare_claim_task")
def compare_claim_task(
    approval_path: str,
    settlement_path: str,
    approval_url: str | None = None,
    payment_url: str | None = None,
) -> dict:
    response = ComparisonService().execute_from_paths(
        approval_path=approval_path,
        settlement_path=settlement_path,
        approval_url=approval_url,
        payment_url=payment_url,
        cleanup=True,
    )

    return response.model_dump(mode="json")
