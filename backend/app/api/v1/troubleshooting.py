from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.dependencies import require_operator_actor
from app.services.troubleshooting_service import analyze_issue, list_categories

router = APIRouter(prefix="/troubleshooting", tags=["Troubleshooting Assistant"])


class TroubleshootRequest(BaseModel):
    error_text: str = Field(default="", max_length=4000)
    category: str | None = Field(default=None, max_length=64)


@router.get("/categories", summary="List supported troubleshooting categories")
def get_categories(
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return {"categories": list_categories()}


@router.post("/analyze", summary="Analyze an error message and return safe diagnostic guidance")
def run_analysis(
    payload: TroubleshootRequest,
    _actor: str = Depends(require_operator_actor),
) -> dict[str, object]:
    return analyze_issue(payload.error_text, category=payload.category)
