"""Admin-only endpoints for the Phase 3 Synthetic Data Generator."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from app.security import require_admin
from app.synth_generator import generate_synthetic_dataset, load_latest_synthetic_dataset

router = APIRouter(
    prefix="/api/v1/admin/synth",
    dependencies=[Depends(require_admin)],
    tags=["synthetic-generator"],
)


class GenerateSynthRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    orders_per_month: int = Field(default=2, ge=1, le=20)
    work_orders_per_month: int = Field(default=2, ge=1, le=20)
    history_months: int = Field(default=6, ge=1, le=24)
    partial_delivery_ratio: float = Field(default=0.25, ge=0.0, le=1.0)
    exception_rate: float = Field(default=0.2, ge=0.0, le=1.0)
    reference_date: str = "2026-08-15"


@router.get("/latest")
def get_latest_synth(request: Request) -> dict[str, Any]:
    data = load_latest_synthetic_dataset(request.app.state.settings.storage_root)
    if data is None:
        return {"generated": False, "counts": {}, "packs_used": []}
    return {"generated": True, **data}


@router.post("/generate")
def run_synth_generator(payload: GenerateSynthRequest, request: Request) -> dict[str, Any]:
    return generate_synthetic_dataset(
        storage_root=request.app.state.settings.storage_root,
        seed=payload.seed,
        orders_per_month=payload.orders_per_month,
        work_orders_per_month=payload.work_orders_per_month,
        history_months=payload.history_months,
        partial_delivery_ratio=payload.partial_delivery_ratio,
        exception_rate=payload.exception_rate,
        reference_date=payload.reference_date,
    )
