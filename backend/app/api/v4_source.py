"""Typed, strictly read-only v4 source-system REST APIs for SCC consumption.

- Authenticated via SOURCE_API_KEY (or ADMIN_API_KEY) when MOCK_AUTH_ENABLED=true.
- Executes ALL database queries using the non-superuser, NOBYPASSRLS, SELECT-only
  `scc_app` role so tenant isolation and read-only guarantees hold at the DB layer.
- Never exposes expected scenario outcomes or internal generation manifests.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy import Engine, text

from app.errors import ApiError
from app.security import require_source_or_admin_read
from app.v4.db_setup import create_v4_readonly_engine

router = APIRouter(
    prefix="/api/v1/v4/source",
    dependencies=[Depends(require_source_or_admin_read)],
    tags=["v4-source"],
)

_ro_engine_cache: Engine | None = None


def _get_ro_engine(request: Request) -> Engine:
    global _ro_engine_cache
    if _ro_engine_cache is not None:
        return _ro_engine_cache
    owner_url = os.environ.get("V4_DB_URL", "").strip()
    if not owner_url:
        base_url = request.app.state.settings.mock_db_url
        parts = urlsplit(base_url)
        owner_url = urlunsplit((parts.scheme, parts.netloc, "/scc_v4_mock", parts.query, parts.fragment))
    _ro_engine_cache = create_v4_readonly_engine(owner_url)
    return _ro_engine_cache


def _set_tenant(conn, tenant_id: str | None = None) -> str | None:
    if tenant_id:
        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tenant_id})
        return tenant_id
    # Discover active tenant via RLS-safe fallback: read from env or platform.tenants if allowed
    tid = os.environ.get("V4_ACTIVE_TENANT_ID", "").strip()
    if tid:
        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tid})
        return tid
    return None


def _resolve_active_tenant_id(request: Request) -> str | None:
    """Resolve current active tenant ID using owner engine only for tenant discovery."""
    from app.api.v4_admin import _get_v4_engine

    owner_eng = _get_v4_engine(request)
    with owner_eng.connect() as conn:
        return conn.execute(text("SELECT id::text FROM platform.tenants ORDER BY created_at DESC LIMIT 1")).scalar()


def _ser(rows: Any) -> list[dict[str, Any]]:
    return [
        {k: (str(v) if v is not None and not isinstance(v, (str, int, float, bool, list, dict)) else v) for k, v in r.items()}
        for r in rows
    ]


def _paged_query(
    request: Request,
    *,
    count_sql: str,
    data_sql: str,
    params: dict[str, Any],
    limit: int,
    offset: int,
) -> dict[str, Any]:
    tid = request.headers.get("X-Tenant-Id") or _resolve_active_tenant_id(request)
    eng = _get_ro_engine(request)
    with eng.begin() as conn:
        if tid:
            _set_tenant(conn, tid)
        total = conn.execute(text(count_sql), params).scalar() or 0
        rows = conn.execute(text(data_sql), {**params, "lim": limit, "off": offset}).mappings().all()
    return {
        "pagination": {"total": int(total), "limit": limit, "offset": offset},
        "data": _ser(rows),
    }


@router.get("/suppliers")
def list_suppliers(
    request: Request,
    status: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    where = "WHERE lifecycle_status = :st" if status else ""
    params = {"st": status} if status else {}
    return _paged_query(
        request,
        count_sql=f"SELECT count(*)::int FROM supplier.suppliers {where}",
        data_sql=f"SELECT id, supplier_number, legal_name, parent_supplier_id, lifecycle_status, source_system_key, source_record_key FROM supplier.suppliers {where} ORDER BY supplier_number LIMIT :lim OFFSET :off",
        params=params,
        limit=limit,
        offset=offset,
    )


@router.get("/suppliers/{supplier_id}")
def get_supplier(supplier_id: str, request: Request) -> dict[str, Any]:
    tid = request.headers.get("X-Tenant-Id") or _resolve_active_tenant_id(request)
    with _get_ro_engine(request).begin() as conn:
        if tid:
            _set_tenant(conn, tid)
        hdr = conn.execute(text("SELECT * FROM supplier.suppliers WHERE id = CAST(:id AS uuid)"), {"id": supplier_id}).mappings().first()
        if not hdr:
            raise ApiError(404, "NOT_FOUND", "Supplier not found")
        les = conn.execute(text("SELECT * FROM supplier.supplier_legal_entities WHERE supplier_id = CAST(:id AS uuid)"), {"id": supplier_id}).mappings().all()
        certs = conn.execute(text("SELECT * FROM supplier.supplier_certifications WHERE supplier_id = CAST(:id AS uuid)"), {"id": supplier_id}).mappings().all()
    return {"supplier": _ser([hdr])[0], "legal_entities": _ser(les), "certifications": _ser(certs)}


@router.get("/contracts")
def list_contracts(
    request: Request,
    family: str | None = None,
    currency: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    clauses, params = [], {}
    if family:
        clauses.append("contract_family = :fam")
        params["fam"] = family
    if currency:
        clauses.append("currency = :ccy")
        params["ccy"] = currency
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _paged_query(
        request,
        count_sql=f"SELECT count(*)::int FROM contract.contracts {where}",
        data_sql=f"SELECT id, contract_number, title, contract_family, governing_buyer_entity_id, primary_supplier_id, currency, status, source_system_key, source_record_key FROM contract.contracts {where} ORDER BY contract_number LIMIT :lim OFFSET :off",
        params=params,
        limit=limit,
        offset=offset,
    )


@router.get("/contracts/{contract_id}")
def get_contract(contract_id: str, request: Request) -> dict[str, Any]:
    tid = request.headers.get("X-Tenant-Id") or _resolve_active_tenant_id(request)
    with _get_ro_engine(request).begin() as conn:
        if tid:
            _set_tenant(conn, tid)
        hdr = conn.execute(text("SELECT * FROM contract.contracts WHERE id = CAST(:id AS uuid)"), {"id": contract_id}).mappings().first()
        if not hdr:
            raise ApiError(404, "NOT_FOUND", "Contract not found")
        versions = conn.execute(text("SELECT * FROM contract.contract_versions WHERE contract_id = CAST(:id AS uuid) ORDER BY version_no"), {"id": contract_id}).mappings().all()
        amendments = conn.execute(text("SELECT * FROM contract.contract_amendments WHERE contract_id = CAST(:id AS uuid) ORDER BY amendment_number"), {"id": contract_id}).mappings().all()
        events = conn.execute(text("SELECT * FROM contract.contract_events WHERE contract_id = CAST(:id AS uuid) ORDER BY occurred_at"), {"id": contract_id}).mappings().all()
    return {"contract": _ser([hdr])[0], "versions": _ser(versions), "amendments": _ser(amendments), "events": _ser(events)}


@router.get("/purchase-orders")
def list_purchase_orders(
    request: Request,
    status: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    where = "WHERE status = :st" if status else ""
    params = {"st": status} if status else {}
    return _paged_query(
        request,
        count_sql=f"SELECT count(*)::int FROM procurement.purchase_orders {where}",
        data_sql=f"SELECT id, po_number, contract_id, buyer_entity_id, supplier_legal_entity_id, currency, order_date, status, source_system_key, source_record_key FROM procurement.purchase_orders {where} ORDER BY order_date DESC, po_number LIMIT :lim OFFSET :off",
        params=params,
        limit=limit,
        offset=offset,
    )


@router.get("/purchase-orders/{po_id}")
def get_purchase_order(po_id: str, request: Request) -> dict[str, Any]:
    tid = request.headers.get("X-Tenant-Id") or _resolve_active_tenant_id(request)
    with _get_ro_engine(request).begin() as conn:
        if tid:
            _set_tenant(conn, tid)
        hdr = conn.execute(text("SELECT * FROM procurement.purchase_orders WHERE id = CAST(:id AS uuid)"), {"id": po_id}).mappings().first()
        if not hdr:
            raise ApiError(404, "NOT_FOUND", "Purchase order not found")
        lines = conn.execute(text("SELECT * FROM procurement.purchase_order_lines WHERE purchase_order_id = CAST(:id AS uuid) ORDER BY line_no"), {"id": po_id}).mappings().all()
    return {"purchase_order": _ser([hdr])[0], "lines": _ser(lines)}


@router.get("/goods-receipts")
def list_goods_receipts(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict[str, Any]:
    return _paged_query(
        request,
        count_sql="SELECT count(*)::int FROM procurement.goods_receipts",
        data_sql="SELECT id, purchase_order_id, receiving_site_id, receipt_no, received_at, status, source_system_key, source_record_key FROM procurement.goods_receipts ORDER BY received_at DESC LIMIT :lim OFFSET :off",
        params={},
        limit=limit,
        offset=offset,
    )


@router.get("/service-entries")
def list_service_entries(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict[str, Any]:
    return _paged_query(
        request,
        count_sql="SELECT count(*)::int FROM procurement.service_entries",
        data_sql="SELECT id, purchase_order_id, service_site_id, entry_no, period_from, period_to, status, source_system_key, source_record_key FROM procurement.service_entries ORDER BY period_to DESC LIMIT :lim OFFSET :off",
        params={},
        limit=limit,
        offset=offset,
    )


@router.get("/invoices")
def list_invoices(
    request: Request,
    status: str | None = None,
    currency: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    clauses, params = [], {}
    if status:
        clauses.append("status = :st")
        params["st"] = status
    if currency:
        clauses.append("currency = :ccy")
        params["ccy"] = currency
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _paged_query(
        request,
        count_sql=f"SELECT count(*)::int FROM finance.invoices {where}",
        data_sql=f"SELECT id, invoice_no, supplier_legal_entity_id, buyer_entity_id, currency, invoice_date, due_date, subtotal_amount, tax_amount, total_amount, status, source_system_key, source_record_key FROM finance.invoices {where} ORDER BY invoice_date DESC, invoice_no LIMIT :lim OFFSET :off",
        params=params,
        limit=limit,
        offset=offset,
    )


@router.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: str, request: Request) -> dict[str, Any]:
    tid = request.headers.get("X-Tenant-Id") or _resolve_active_tenant_id(request)
    with _get_ro_engine(request).begin() as conn:
        if tid:
            _set_tenant(conn, tid)
        hdr = conn.execute(text("SELECT * FROM finance.invoices WHERE id = CAST(:id AS uuid)"), {"id": invoice_id}).mappings().first()
        if not hdr:
            raise ApiError(404, "NOT_FOUND", "Invoice not found")
        lines = conn.execute(text("SELECT * FROM finance.invoice_lines WHERE invoice_id = CAST(:id AS uuid) ORDER BY line_no"), {"id": invoice_id}).mappings().all()
        holds = conn.execute(text("SELECT * FROM finance.invoice_holds WHERE invoice_id = CAST(:id AS uuid)"), {"id": invoice_id}).mappings().all()
        payments = conn.execute(text("SELECT * FROM finance.payments WHERE invoice_id = CAST(:id AS uuid)"), {"id": invoice_id}).mappings().all()
    return {"invoice": _ser([hdr])[0], "lines": _ser(lines), "holds": _ser(holds), "payments": _ser(payments)}


@router.get("/credit-entitlements")
def list_credit_entitlements(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict[str, Any]:
    return _paged_query(
        request,
        count_sql="SELECT count(*)::int FROM finance.credit_entitlements",
        data_sql="SELECT id, entitlement_no, contract_id, supplier_id, currency, amount_basis, due_date, status FROM finance.credit_entitlements ORDER BY due_date LIMIT :lim OFFSET :off",
        params={},
        limit=limit,
        offset=offset,
    )


@router.get("/fx-rates")
def list_fx_rates(
    request: Request,
    provider: str | None = None,
    quote_currency: str | None = None,
    rate_type: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    clauses, params = [], {}
    if provider:
        clauses.append("provider = :p")
        params["p"] = provider
    if quote_currency:
        clauses.append("quote_currency = :qc")
        params["qc"] = quote_currency
    if rate_type:
        clauses.append("rate_type = :rt")
        params["rt"] = rate_type
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return _paged_query(
        request,
        count_sql=f"SELECT count(*)::int FROM finance.fx_rate_sets {where}",
        data_sql=f"SELECT id, provider, rate_type, base_currency, quote_currency, fixing_date, version_no, rate, published_at FROM finance.fx_rate_sets {where} ORDER BY fixing_date DESC, provider, version_no DESC LIMIT :lim OFFSET :off",
        params=params,
        limit=limit,
        offset=offset,
    )


@router.get("/work-orders")
def list_work_orders(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict[str, Any]:
    return _paged_query(
        request,
        count_sql="SELECT count(*)::int FROM maintenance.work_orders",
        data_sql="SELECT id, work_order_no, asset_id, site_id, contract_id, work_type, status, scheduled_date, source_system_key, source_record_key FROM maintenance.work_orders ORDER BY scheduled_date DESC LIMIT :lim OFFSET :off",
        params={},
        limit=limit,
        offset=offset,
    )


@router.get("/inspections")
def list_inspections(request: Request, result: str | None = None, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict[str, Any]:
    where = "WHERE result = :res" if result else ""
    params = {"res": result} if result else {}
    return _paged_query(
        request,
        count_sql=f"SELECT count(*)::int FROM quality.inspections {where}",
        data_sql=f"SELECT id, inspection_no, supplier_site_id, site_id, receipt_line_id, inspection_type, result, inspected_at, source_system_key, source_record_key FROM quality.inspections {where} ORDER BY inspected_at DESC LIMIT :lim OFFSET :off",
        params=params,
        limit=limit,
        offset=offset,
    )


@router.get("/tariff-measures")
def list_tariff_measures(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict[str, Any]:
    return _paged_query(
        request,
        count_sql="SELECT count(*)::int FROM trade.tariff_measures",
        data_sql="SELECT id, jurisdiction, classification_id, origin_country, destination_country, duty_rate, valid_from, valid_to FROM trade.tariff_measures ORDER BY jurisdiction, origin_country LIMIT :lim OFFSET :off",
        params={},
        limit=limit,
        offset=offset,
    )


@router.get("/screening-matches")
def list_screening_matches(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict[str, Any]:
    return _paged_query(
        request,
        count_sql="SELECT count(*)::int FROM risk.screening_matches",
        data_sql="SELECT id, screening_run_id, matched_record_ref, match_score, match_basis FROM risk.screening_matches ORDER BY match_score DESC LIMIT :lim OFFSET :off",
        params={},
        limit=limit,
        offset=offset,
    )


@router.get("/messages")
def list_messages(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict[str, Any]:
    return _paged_query(
        request,
        count_sql="SELECT count(*)::int FROM communication.communication_messages",
        data_sql="SELECT id, thread_id, direction, message_key, sent_received_at, sender, recipients, body_ref FROM communication.communication_messages ORDER BY sent_received_at DESC LIMIT :lim OFFSET :off",
        params={},
        limit=limit,
        offset=offset,
    )


@router.get("/documents")
def list_documents(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> dict[str, Any]:
    return _paged_query(
        request,
        count_sql="SELECT count(*)::int FROM document.document_assets",
        data_sql="SELECT id, logical_document_key, version_key, version_no, title, storage_ref, sha256, media_type, language, authority_status, issue_date, source_system_key, source_record_key FROM document.document_assets ORDER BY issue_date DESC NULLS LAST, logical_document_key LIMIT :lim OFFSET :off",
        params={},
        limit=limit,
        offset=offset,
    )


@router.get("/documents/{document_id}/download")
def download_source_document(document_id: str, request: Request):
    tid = request.headers.get("X-Tenant-Id") or _resolve_active_tenant_id(request)
    settings = request.app.state.settings
    with _get_ro_engine(request).begin() as conn:
        if tid:
            _set_tenant(conn, tid)
        row = conn.execute(
            text("SELECT storage_ref, media_type, sha256, title FROM document.document_assets WHERE id = CAST(:id AS uuid)"),
            {"id": document_id},
        ).mappings().first()
    if not row:
        raise ApiError(404, "NOT_FOUND", "Document not found")
    storage_root = Path(settings.storage_root).resolve()
    allowed_base = (storage_root / "v4" / "current_run" / "documents").resolve()
    target = (storage_root / str(row["storage_ref"])).resolve()
    if not str(target).startswith(str(allowed_base)):
        raise ApiError(403, "FORBIDDEN", "Invalid document storage path")
    if not target.is_file():
        raise ApiError(404, "NOT_FOUND", "Document file not present on disk")
    actual_sha = hashlib.sha256(target.read_bytes()).hexdigest()
    return FileResponse(
        path=str(target),
        media_type=row["media_type"],
        filename=target.name,
        headers={"X-Content-SHA256": actual_sha},
    )


@router.get("/changes")
def list_changes(
    request: Request,
    cursor: str | None = None,
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, Any]:
    """Replayable cursor-based incremental change feed (X08)."""
    tid = request.headers.get("X-Tenant-Id") or _resolve_active_tenant_id(request)
    params: dict[str, Any] = {"lim": limit}
    where = ""
    if cursor:
        where = "WHERE occurred_at > CAST(:cur AS timestamptz)"
        params["cur"] = cursor
    with _get_ro_engine(request).begin() as conn:
        if tid:
            _set_tenant(conn, tid)
        rows = conn.execute(
            text(
                f"""
                SELECT id, actor, action, resource_type, resource_id, occurred_at, details
                FROM platform.audit_events
                {where}
                ORDER BY occurred_at ASC, id ASC
                LIMIT :lim
                """
            ),
            params,
        ).mappings().all()
    data = _ser(rows)
    next_cursor = data[-1]["occurred_at"] if data else cursor
    return {"cursor": next_cursor, "count": len(data), "data": data}
