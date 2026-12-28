"""Admin/control orchestration services for Stage 01."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.db import acquire_source_mutator_lock
from app.documents import (
    STAGE_01_TEMPLATES,
    extract_placeholders,
    read_template_file,
    remove_epoch_storage,
    render_pdf,
    substitute_template,
    validate_template_key,
)
from app.errors import ApiError
from app.generation import collect_source_counts, load_fixture_json, seed_stage_fixtures
from app.models import (
    Asset,
    Assignment,
    Claim,
    Completion,
    ConfigVersion,
    Contract,
    ContractFact,
    ContractVersion,
    CreditApplication,
    CreditNote,
    Document,
    DocumentLink,
    Email,
    EmailAttachment,
    Event,
    EventAction,
    Inspection,
    Invoice,
    InvoiceHold,
    InvoiceLine,
    Item,
    Payment,
    PaymentApplication,
    Plant,
    PoLine,
    PurchaseOrder,
    Receipt,
    ReplacementReceipt,
    ReplacementRequest,
    Resource,
    Run,
    ServiceEntry,
    SettlementAgreement,
    SourceChange,
    Supplier,
    TemplateVersion,
    TimeApproval,
    TimeEntry,
    WorkOrder,
)
from app.serializers import fmt_dt
from app.settings import FORBIDDEN_DB_NAMES, Settings
from app.validation import load_canonical_config, verify_source_integrity

RESET_CONFIRMATION = "RESET KAW MOCK"
ACTIVE_STATUSES = ("INITIALIZING", "READY", "PAUSED")
DEFAULT_CONFIG_ID = "CFG-CANONICAL-R1"


def get_current_run(session: Session) -> Run | None:
    return session.scalar(select(Run).where(Run.status.in_(ACTIVE_STATUSES)))


def get_latest_epoch(session: Session) -> int:
    return int(session.scalar(select(func.max(Run.epoch))) or 0)


def ensure_default_config(session: Session, settings: Settings) -> ConfigVersion:
    existing = session.scalar(select(ConfigVersion).order_by(ConfigVersion.revision.asc()))
    if existing is not None:
        return existing
    body = load_canonical_config(settings.handoff_dir)
    cfg = ConfigVersion(
        id=DEFAULT_CONFIG_ID,
        revision=1,
        body=body,
        created_at=datetime.now(timezone.utc),
    )
    session.add(cfg)
    session.commit()
    return cfg


def get_status_payload(session: Session, settings: Settings) -> dict[str, Any]:
    current = get_current_run(session)
    latest_epoch = get_latest_epoch(session)
    counts = collect_source_counts(session)
    if current is None:
        return {
            "implemented_stage": settings.implemented_stage,
            "run_id": None,
            "epoch": latest_epoch,
            "business_time": None,
            "status": "EMPTY",
            "counts": counts,
            "active_config_id": None,
        }
    return {
        "implemented_stage": settings.implemented_stage,
        "run_id": current.id,
        "epoch": current.epoch,
        "business_time": fmt_dt(current.business_time),
        "status": current.status,
        "counts": counts,
        "active_config_id": current.config_id,
    }


def get_config_payload(session: Session, settings: Settings) -> dict[str, Any]:
    cfg = ensure_default_config(session, settings)
    return {
        "id": cfg.id,
        "revision": cfg.revision,
        "body": cfg.body,
        "created_at": fmt_dt(cfg.created_at),
    }


def list_runs_payload(session: Session) -> dict[str, Any]:
    runs = session.scalars(select(Run).order_by(Run.epoch.desc())).all()
    items = []
    for run in runs:
        change_count = int(
            session.scalar(
                select(func.count())
                .select_from(SourceChange)
                .where(SourceChange.epoch == run.epoch)
            )
            or 0
        )
        items.append(
            {
                "id": run.id,
                "epoch": run.epoch,
                "config_id": run.config_id,
                "seed": run.seed,
                "business_time": fmt_dt(run.business_time),
                "status": run.status,
                "started_at": fmt_dt(run.started_at),
                "source_changes_count": change_count,
            }
        )
    return {"runs": items}


def list_configs_payload(session: Session, settings: Settings) -> dict[str, Any]:
    ensure_default_config(session, settings)
    rows = session.scalars(select(ConfigVersion).order_by(ConfigVersion.revision.desc())).all()
    return {
        "configs": [
            {
                "id": r.id,
                "revision": r.revision,
                "mode": "CUSTOM_GOODS" if r.body.get("mode") == "CUSTOM_GOODS" else "CANONICAL",
                "body": r.body,
                "created_at": fmt_dt(r.created_at),
            }
            for r in rows
        ]
    }


def create_config_version(
    session: Session,
    settings: Settings,
    body: dict[str, Any],
    expected_revision: int,
) -> dict[str, Any]:
    from app.validation import validate_config_body

    acquire_source_mutator_lock(session)
    ensure_default_config(session, settings)
    latest_rev = int(session.scalar(select(func.max(ConfigVersion.revision))) or 0)
    if expected_revision != latest_rev:
        raise ApiError(
            409,
            "STALE_REVISION",
            f"Expected revision {expected_revision} does not match latest revision {latest_rev}",
        )
    validation = validate_config_body(body, settings.handoff_dir)
    if not validation["valid"]:
        raise ApiError(
            422,
            "INVALID_CONFIG",
            "Configuration failed validation",
            validation["errors"],
        )
    new_rev = latest_rev + 1
    cfg = ConfigVersion(
        id=f"CFG-R{new_rev}",
        revision=new_rev,
        body=body,
        created_at=datetime.now(timezone.utc),
    )
    session.add(cfg)
    session.commit()
    return {
        "id": cfg.id,
        "revision": cfg.revision,
        "mode": "CUSTOM_GOODS" if cfg.body.get("mode") == "CUSTOM_GOODS" else "CANONICAL",
        "body": cfg.body,
        "derived": validation["derived"],
        "created_at": fmt_dt(cfg.created_at),
    }


def list_templates_payload(session: Session, settings: Settings) -> dict[str, Any]:
    recipes = load_fixture_json(settings.handoff_dir, "document_recipes.json")
    templates: list[dict[str, Any]] = []
    for key, meta in STAGE_01_TEMPLATES.items():
        base_content = read_template_file(settings.handoff_dir, meta["file"])
        required_fields = extract_placeholders(base_content)
        latest_tv = session.scalar(
            select(TemplateVersion)
            .where(TemplateVersion.template_key == key)
            .order_by(TemplateVersion.version.desc())
        )
        active_content = latest_tv.content if latest_tv is not None else base_content
        active_version = latest_tv.version if latest_tv is not None else 1
        allowed_fields = extract_placeholders(active_content)
        sample_recipe = next(
            (r for r in recipes if r["template_key"] == key and r["stage"] <= settings.implemented_stage),
            None,
        )
        if sample_recipe:
            sample_params = {k: sample_recipe["params"][k] for k in allowed_fields if k in sample_recipe["params"]}
        else:
            sample_params = {f: f"sample_{f}" for f in allowed_fields}
        templates.append(
            {
                "template_key": key,
                "version": active_version,
                "label": meta["label"],
                "stage": meta["stage"],
                "allowed_fields": allowed_fields,
                "required_fields": required_fields,
                "sample_params": sample_params,
                "content": active_content,
            }
        )
    return {"templates": templates}


def save_template_version(
    session: Session,
    settings: Settings,
    key: str,
    base_version: int,
    content: str,
    expected_revision: int,
) -> dict[str, Any]:
    validate_template_key(key)
    meta = STAGE_01_TEMPLATES.get(key)
    if meta is None:
        raise ApiError(404, "TEMPLATE_NOT_FOUND", f"Template '{key}' not found")
    if not content or not content.strip():
        raise ApiError(422, "EMPTY_TEMPLATE", "Template content cannot be empty")

    acquire_source_mutator_lock(session)
    base_content = read_template_file(settings.handoff_dir, meta["file"])
    required = set(extract_placeholders(base_content))
    declared = set(extract_placeholders(content))

    missing = sorted(required - declared)
    if missing:
        raise ApiError(
            422,
            "MISSING_REQUIRED_PLACEHOLDERS",
            "Template revision removes protected required placeholders",
            [{"path": f"content.${k}", "message": f"Required placeholder '${k}' must remain"} for k in missing],
        )
    unknown = sorted(declared - required)
    if unknown:
        raise ApiError(
            422,
            "UNKNOWN_PLACEHOLDERS",
            "Template revision introduces unsupported placeholders",
            [{"path": f"content.${k}", "message": f"Placeholder '${k}' is not declared by this template"} for k in unknown],
        )

    latest_tv = session.scalar(
        select(TemplateVersion)
        .where(TemplateVersion.template_key == key)
        .order_by(TemplateVersion.version.desc())
    )
    current_ver = latest_tv.version if latest_tv is not None else 1
    if expected_revision != current_ver:
        raise ApiError(
            409,
            "STALE_TEMPLATE_VERSION",
            f"Expected revision {expected_revision} does not match current version {current_ver} for '{key}'",
        )
    if latest_tv is None:
        session.add(
            TemplateVersion(
                id=f"TV-{key}-1",
                template_key=key,
                version=1,
                content=base_content,
                created_at=datetime.now(timezone.utc),
            )
        )
        session.flush()

    new_ver = current_ver + 1
    new_tv = TemplateVersion(
        id=f"TV-{key}-{new_ver}",
        template_key=key,
        version=new_ver,
        content=content,
        created_at=datetime.now(timezone.utc),
    )
    session.add(new_tv)
    session.commit()
    return {
        "id": new_tv.id,
        "template_key": key,
        "base_version": base_version,
        "version": new_tv.version,
        "required_fields": sorted(required),
        "created_at": fmt_dt(new_tv.created_at),
    }


def preview_template_pdf(
    settings: Settings,
    template_key: str,
    version: int,
    params: dict[str, Any],
    session: Session | None = None,
) -> tuple[bytes, str]:
    validate_template_key(template_key)
    meta = STAGE_01_TEMPLATES.get(template_key)
    if meta is None:
        raise ApiError(404, "TEMPLATE_NOT_FOUND", f"Template '{template_key}' is not available")
    content: str | None = None
    if session is not None:
        tv = session.scalar(
            select(TemplateVersion).where(
                TemplateVersion.template_key == template_key,
                TemplateVersion.version == version,
            )
        )
        if tv is not None:
            content = tv.content
    if content is None:
        if version == 1:
            content = read_template_file(settings.handoff_dir, meta["file"])
        else:
            raise ApiError(404, "TEMPLATE_VERSION_NOT_FOUND", f"Template '{template_key}' version {version} not found")
    rendered = substitute_template(content, params)
    title = str(params.get("title") or meta["label"])
    pdf_bytes = render_pdf(rendered, title=title)
    filename = f"preview-{template_key}-v{version}.pdf"
    return pdf_bytes, filename


def _verify_mock_database_identity(session: Session, settings: Settings) -> str:
    current_db = str(session.execute(text("SELECT current_database()")).scalar_one())
    if current_db != settings.mock_db_name:
        raise ApiError(
            409,
            "DB_IDENTITY_MISMATCH",
            f"Connected database '{current_db}' does not match MOCK_DB_NAME '{settings.mock_db_name}'",
        )
    lower = current_db.lower()
    if lower in FORBIDDEN_DB_NAMES or "prod" in lower:
        raise ApiError(409, "DB_RESET_FORBIDDEN", f"Reset forbidden for database '{current_db}'")
    return current_db


def initialize_environment(
    session: Session,
    settings: Settings,
    expected_epoch: int,
    config_id: str | None,
    through_stage: int,
    confirm_reset: bool,
) -> dict[str, Any]:
    if through_stage < 1 or through_stage > settings.implemented_stage:
        raise ApiError(
            422,
            "UNSUPPORTED_STAGE",
            f"through_stage must be between 1 and {settings.implemented_stage}",
        )
    if confirm_reset:
        raise ApiError(
            409,
            "EXPLICIT_RESET_REQUIRED",
            "Use POST /api/v1/admin/reset before reinitializing an active environment",
        )

    acquire_source_mutator_lock(session)

    current = get_current_run(session)
    if current is not None:
        raise ApiError(
            409,
            "ALREADY_INITIALIZED",
            f"Environment already has active run '{current.id}' (epoch {current.epoch}); reset explicitly first",
        )

    latest_epoch = get_latest_epoch(session)
    if expected_epoch != latest_epoch:
        raise ApiError(
            409,
            "STALE_EPOCH",
            f"Expected epoch {expected_epoch} does not match current epoch {latest_epoch}",
        )

    if config_id is None:
        cfg = session.scalar(select(ConfigVersion).order_by(ConfigVersion.revision.asc()))
        if cfg is None:
            cfg = ConfigVersion(
                id=DEFAULT_CONFIG_ID,
                revision=1,
                body=load_canonical_config(settings.handoff_dir),
                created_at=datetime.now(timezone.utc),
            )
            session.add(cfg)
            session.flush()
    else:
        cfg = session.get(ConfigVersion, config_id)
        if cfg is None:
            raise ApiError(404, "CONFIG_NOT_FOUND", f"Config version '{config_id}' not found")

    new_epoch = latest_epoch + 1
    run_id = f"RUN-E{new_epoch:04d}"
    business_time = datetime.fromisoformat(cfg.body["business_start"].replace("Z", "+00:00")).astimezone(timezone.utc)
    seed = int(cfg.body["seed"])

    run = Run(
        id=run_id,
        epoch=new_epoch,
        config_id=cfg.id,
        seed=seed,
        business_time=business_time,
        status="INITIALIZING",
        started_at=datetime.now(timezone.utc),
    )
    session.add(run)
    session.flush()

    try:
        if cfg.body.get("mode") == "CUSTOM_GOODS":
            from app.custom_goods import seed_custom_goods_run

            counts = seed_custom_goods_run(
                session=session,
                handoff_dir=settings.handoff_dir,
                storage_root=settings.storage_root,
                epoch=new_epoch,
                business_time=business_time,
                cfg=cfg,
            )
        else:
            counts = seed_stage_fixtures(
                session=session,
                handoff_dir=settings.handoff_dir,
                storage_root=settings.storage_root,
                epoch=new_epoch,
                business_time=business_time,
                through_stage=through_stage,
                config_id=cfg.id,
            )
        integrity = verify_source_integrity(session, settings.storage_root)
        if integrity["overall_status"] != "PASS":
            raise ApiError(
                500,
                "INTEGRITY_CHECK_FAILED",
                "Initialization failed source-internal integrity checks",
                [
                    {"check": c["check"], "violations": c["violations"]}
                    for c in integrity["checks"]
                    if c["status"] != "PASS"
                ],
            )
        run.status = "READY"
        session.commit()
    except Exception:
        session.rollback()
        remove_epoch_storage(settings.storage_root, new_epoch)
        raise

    return {
        "run_id": run_id,
        "status": "READY",
        "epoch": new_epoch,
        "counts": counts,
    }


def _delete_table_rows_with_ledger(
    session: Session,
    epoch: int,
    changed_at: datetime,
) -> None:
    """Delete source rows in strict FK-safe reverse order and record DELETE tombstones."""
    # Order respects all FKs from 001_core.sql and 002_goods.sql without TRUNCATE/CASCADE
    tables_and_resources: list[tuple[Any, str | None]] = [
        (EmailAttachment, "dms/email-attachments"),
        (Email, "dms/emails"),
        (DocumentLink, "dms/document-links"),
        (Document, "dms/documents"),
        (EventAction, None),
        (CreditApplication, "erp/credit-applications"),
        (CreditNote, "erp/credit-notes"),
        (SettlementAgreement, "erp/settlement-agreements"),
        (Claim, "erp/claims"),
        (PaymentApplication, "erp/payment-applications"),
        (Payment, "erp/payments"),
        (InvoiceHold, "erp/invoice-holds"),
        (InvoiceLine, "erp/invoice-lines"),
        (Invoice, "erp/invoices"),
        (ServiceEntry, "erp/service-entries"),
        (TimeApproval, "wfm/time-approvals"),
        (TimeEntry, "wfm/time-entries"),
        (Assignment, "wfm/assignments"),
        (Resource, "wfm/resources"),
        (Completion, "eam/completions"),
        (WorkOrder, "eam/work-orders"),
        (Asset, "eam/assets"),
        (ReplacementReceipt, "qms/replacement-receipts"),
        (ReplacementRequest, "qms/replacement-requests"),
        (Inspection, "qms/inspections"),
        (Receipt, "erp/receipts"),
        (PoLine, "erp/po-lines"),
        (PurchaseOrder, "erp/purchase-orders"),
        (ContractFact, None),
        (ContractVersion, "clm/contract-versions"),
        (Contract, "clm/contracts"),
        (Item, "reference/items"),
        (Supplier, "erp/suppliers"),
        (Plant, "reference/plants"),
    ]

    for model, resource in tables_and_resources:
        if resource is not None:
            rows = session.scalars(select(model)).all()
            for r in rows:
                if model is DocumentLink:
                    src_id = f"{r.document_id}:{r.target_kind}:{r.target_id}"
                elif model is ReplacementReceipt:
                    src_id = f"{r.request_id}:{r.receipt_id}"
                elif model is EmailAttachment:
                    src_id = f"{r.email_id}:{r.document_id}"
                else:
                    src_id = r.id
                session.add(
                    SourceChange(
                        epoch=epoch,
                        resource=resource,
                        source_id=src_id,
                        operation="DELETE",
                        changed_at=changed_at,
                    )
                )
        session.execute(delete(model))


def reset_environment(
    session: Session,
    settings: Settings,
    expected_epoch: int,
    confirmation: str,
) -> dict[str, Any]:
    if not settings.allow_reset:
        raise ApiError(403, "RESET_DISABLED", "Reset is disabled in this environment configuration")
    if confirmation != RESET_CONFIRMATION:
        raise ApiError(
            422,
            "INVALID_CONFIRMATION",
            f"Confirmation must exactly match '{RESET_CONFIRMATION}'",
        )

    acquire_source_mutator_lock(session)
    _verify_mock_database_identity(session, settings)

    current = get_current_run(session)
    if current is None:
        latest_epoch = get_latest_epoch(session)
        if expected_epoch != latest_epoch:
            raise ApiError(
                409,
                "STALE_EPOCH",
                f"Expected epoch {expected_epoch} does not match current epoch {latest_epoch}",
            )
        return {
            "status": "EMPTY",
            "epoch": latest_epoch,
            "archived_run_id": None,
            "storage_removed": False,
        }

    if expected_epoch != current.epoch:
        raise ApiError(
            409,
            "STALE_EPOCH",
            f"Expected epoch {expected_epoch} does not match active epoch {current.epoch}",
        )

    now = datetime.now(timezone.utc)
    archived_epoch = current.epoch
    archived_run_id = current.id

    _delete_table_rows_with_ledger(session, archived_epoch, now)

    # Mark pending/running events on the archived run as CANCELLED
    pending_events = session.scalars(
        select(Event).where(Event.run_id == current.id, Event.status.in_(("PENDING", "RUNNING")))
    ).all()
    for ev in pending_events:
        ev.status = "CANCELLED"
        ev.lease_until = None

    current.status = "ARCHIVED"
    session.commit()

    storage_removed = remove_epoch_storage(settings.storage_root, archived_epoch)

    return {
        "status": "EMPTY",
        "epoch": archived_epoch,
        "archived_run_id": archived_run_id,
        "storage_removed": storage_removed,
    }
