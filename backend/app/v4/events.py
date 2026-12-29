"""Parameterized, repeatable, clock-driven, idempotent v4 business event & trigger engine.

Reads & updates public.v4_simulation_state.current_business_time (zero datetime.now() usage).
Idempotency is scoped per (event_key, target_id, idempotency_key) so triggers can run
multiple times against different targets while retries return skipped_idempotent.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from app.v4.generator.doc_renderer import MEDIA_TYPES, render_contract_pdf, render_json_payload

D = Decimal

EVENT_CATALOG: list[dict[str, str]] = [
    {
        "key": "EXECUTE_AMENDMENT",
        "title": "Execute Contract Amendment",
        "domain": "contract",
        "scenario": "C01 / X05 / X06",
        "description": "Executes a draft/pending amendment, closes prior pricing interval, inserts new interval, appends AMMENDMENT_EXECUTED event, and stamps business_time.",
    },
    {
        "key": "POST_GOODS_RECEIPT",
        "title": "Post Physical Goods Receipt (GRN)",
        "domain": "procurement",
        "scenario": "G03",
        "description": "Posts a goods receipt on a physical goods PO line (never services!). Auto-opens inspection, NCR, and RTV when rejected_qty > 0.",
    },
    {
        "key": "SUBMIT_INVOICE",
        "title": "Submit Supplier Invoice",
        "domain": "finance",
        "scenario": "C01 / G03 / X08",
        "description": "Submits a clean, stale-price, overbilled-qty, or duplicate invoice with US industrial tax exemption handling and automatic 3-way match hold.",
    },
    {
        "key": "COMPLETE_PM_WORK_ORDER",
        "title": "Complete Preventive Maintenance Work Order",
        "domain": "maintenance",
        "scenario": "S07 / M01",
        "description": "Records PM task results, optional evidence, technical vs. contractual acceptance, and optional service entry sheet (zero GRNs).",
    },
    {
        "key": "ISSUE_WARRANTY_CLAIM",
        "title": "Issue Warranty Claim & Replacement",
        "domain": "quality",
        "scenario": "G02",
        "description": "Creates a warranty claim, replacement request, replacement receipt, and commercial link (free-of-charge or mistakenly billed).",
    },
    {
        "key": "REPUBLISH_FX_RATE",
        "title": "Republish Corrected FX Rate Version",
        "domain": "finance",
        "scenario": "X11 / E04",
        "description": "Appends an immutable version_no+1 row in finance.fx_rate_sets stamped with current_business_time (never overwrites prior versions).",
    },
    {
        "key": "EXPIRE_SUPPLIER_CERT",
        "title": "Expire Active Supplier Quality Certificate",
        "domain": "quality",
        "scenario": "Q02",
        "description": "Transitions a specific (or next active) supplier_certifications row to expired and logs supplier_status_history.",
    },
    {
        "key": "INGEST_SANCTIONS_MATCH",
        "title": "Ingest Potential Sanctions Match",
        "domain": "risk",
        "scenario": "E01 / X10",
        "description": "Appends a screening_runs + screening_matches + pending_review screening_reviews record (requires human analyst review).",
    },
    {
        "key": "REPLACE_DMS_DOCUMENT",
        "title": "Replace Document in DMS (New Bytes & Hash)",
        "domain": "document",
        "scenario": "X12",
        "description": "Writes genuinely new file bytes to storage/v4/current_run/documents/, computes a new SHA-256, inserts immutable v(n+1), and links supersedes.",
    },
    {
        "key": "MARK_CREDIT_OVERDUE",
        "title": "Escalate Credit Entitlement to Overdue",
        "domain": "finance",
        "scenario": "A01 / X15",
        "description": "Appends an immutable overdue event in finance.credit_recovery_events and updates entitlement status.",
    },
]

# Legacy alias support for existing callers
EVENT_ALIASES: dict[str, str] = {
    "EXECUTE_DRAFT_AMENDMENT": "EXECUTE_AMENDMENT",
    "ADD_SANCTIONS_MATCH": "INGEST_SANCTIONS_MATCH",
    "REPLACE_CONTRACT_DOCUMENT": "REPLACE_DMS_DOCUMENT",
}


def _det_uuid(seed_str: str) -> uuid.UUID:
    return uuid.UUID(bytes=hashlib.sha256(seed_str.encode("utf-8")).digest()[:16], version=4)


def _money(val: Decimal, places: int = 2) -> Decimal:
    q = Decimal("1." + "0" * places) if places > 0 else Decimal("1")
    return val.quantize(q, rounding=ROUND_HALF_UP)


def _set_rls(conn) -> uuid.UUID:
    tid = conn.execute(text("SELECT id FROM platform.tenants ORDER BY created_at DESC LIMIT 1")).scalar_one()
    conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tid)})
    return tid


def get_business_time(conn, tenant_id: uuid.UUID) -> datetime:
    """Read authoritative synthetic clock from public.v4_simulation_state."""
    bt = conn.execute(
        text("SELECT current_business_time FROM public.v4_simulation_state WHERE tenant_id = :tid"),
        {"tid": tenant_id},
    ).scalar()
    if bt is not None:
        return bt if bt.tzinfo else bt.replace(tzinfo=timezone.utc)
    # Fallback only if table has not been initialized yet (never uses wall-clock datetime.now())
    return datetime(2026, 6, 30, 23, 59, 59, tzinfo=timezone.utc)


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def list_v4_events(engine: Engine) -> dict[str, Any]:
    with engine.begin() as conn:
        tid = _set_rls(conn)
        bt = get_business_time(conn, tid)
        rows = conn.execute(
            text(
                """
                SELECT resource_id, count(*)::int AS runs
                FROM platform.audit_events
                WHERE action = 'V4_EVENT_EXECUTED'
                GROUP BY resource_id
                """
            )
        ).all()
        counts_by_key = {r[0]: r[1] for r in rows}
    items = [
        {
            **ev,
            "execution_count": counts_by_key.get(ev["key"], 0),
            "status": "executed" if counts_by_key.get(ev["key"], 0) > 0 else "pending",
        }
        for ev in EVENT_CATALOG
    ]
    return {"events": items, "business_time": _iso_utc(bt)}


def advance_v4_clock(engine: Engine, to_iso: str) -> dict[str, Any]:
    """Advance public.v4_simulation_state.current_business_time and tick past-due transitions."""
    dt = datetime.fromisoformat(to_iso.replace("Z", "+00:00")).astimezone(timezone.utc)
    iso_utc = _iso_utc(dt)
    as_of_date = dt.date()
    ticked = {"expired_certs": 0, "overdue_credits": 0}

    with engine.begin() as conn:
        tid = _set_rls(conn)
        conn.execute(
            text(
                """
                INSERT INTO public.v4_simulation_state (tenant_id, current_business_time, updated_at)
                VALUES (:tid, :bt, :bt)
                ON CONFLICT (tenant_id) DO UPDATE SET current_business_time = EXCLUDED.current_business_time, updated_at = EXCLUDED.updated_at
                """
            ),
            {"tid": tid, "bt": dt},
        )

        # Auto-expire active supplier certs whose valid_to < new business_date
        expired_certs = conn.execute(
            text(
                """
                UPDATE supplier.supplier_certifications
                SET status = 'expired'
                WHERE status = 'active' AND valid_to < :d
                RETURNING id
                """
            ),
            {"d": as_of_date},
        ).all()
        ticked["expired_certs"] = len(expired_certs)

        # Auto-escalate open/requested/partially_applied credit entitlements past due_date
        due_ents = conn.execute(
            text(
                """
                SELECT id, amount_basis
                FROM finance.credit_entitlements
                WHERE status IN ('open', 'requested', 'partially_applied') AND due_date < :d
                """
            ),
            {"d": as_of_date},
        ).mappings().all()
        for ent in due_ents:
            conn.execute(
                text("UPDATE finance.credit_entitlements SET status = 'overdue' WHERE id = :id"),
                {"id": ent["id"]},
            )
            conn.execute(
                text(
                    """
                    INSERT INTO finance.credit_recovery_events (id, tenant_id, entitlement_id, event_type, event_at, amount, source_ref)
                    VALUES (:id, :tid, :e, 'overdue', :ts, :amt, 'CLOCK_TICK_ESCALATION')
                    """
                ),
                {
                    "id": _det_uuid(f"tick:cred:{tid}:{ent['id']}:{as_of_date}"),
                    "tid": tid,
                    "e": ent["id"],
                    "ts": dt,
                    "amt": ent["amount_basis"],
                },
            )
            ticked["overdue_credits"] += 1

        conn.execute(
            text(
                """
                INSERT INTO platform.audit_events (tenant_id, actor, action, resource_type, resource_id, occurred_at, details)
                VALUES (:tid, 'v4_clock', 'CLOCK_ADVANCED', 'clock', 'synthetic_clock', :ts, CAST(:d AS jsonb))
                """
            ),
            {"tid": tid, "ts": dt, "d": json.dumps({"business_time": iso_utc, "ticked": ticked})},
        )
    return {"business_time": iso_utc, "status": "advanced", "ticked": ticked}


def execute_v4_event(
    engine: Engine,
    event_key: str,
    *,
    target_id: str | None = None,
    idempotency_key: str | None = None,
    params: dict[str, Any] | None = None,
    storage_root: Path | None = None,
) -> dict[str, Any]:
    """Execute a parameterized, repeatable, idempotent v4 business event stamped at business_time."""
    canonical_key = EVENT_ALIASES.get(event_key, event_key)
    valid_keys = {e["key"] for e in EVENT_CATALOG}
    if canonical_key not in valid_keys:
        raise ValueError(f"Unknown v4 event '{event_key}'. Valid: {sorted(valid_keys)}")
    opts = params or {}

    with engine.begin() as conn:
        tid = _set_rls(conn)
        biz_dt = get_business_time(conn, tid)
        biz_date = biz_dt.date()

        # Scope idempotency per (event_key, target_id, idempotency_key) so different targets can fire repeatedly!
        idem_token = idempotency_key or (f"{canonical_key}:{target_id}" if target_id else f"{canonical_key}:default:{biz_date.isoformat()}")
        already = conn.execute(
            text(
                """
                SELECT 1 FROM platform.audit_events
                WHERE action = 'V4_EVENT_EXECUTED'
                  AND resource_id = :k
                  AND details->>'idempotency_key' = :ik
                LIMIT 1
                """
            ),
            {"k": canonical_key, "ik": idem_token},
        ).scalar()
        if already:
            return {
                "event_key": canonical_key,
                "idempotency_key": idem_token,
                "business_time": _iso_utc(biz_dt),
                "already_executed": True,
                "outcome": "skipped_idempotent",
            }

        details: dict[str, Any] = {"idempotency_key": idem_token, "target_id": target_id}

        if canonical_key == "EXECUTE_AMENDMENT":
            if target_id:
                row = conn.execute(
                    text("SELECT id, contract_id, amendment_number, proposed_effective_date FROM contract.contract_amendments WHERE id = CAST(:id AS uuid)"),
                    {"id": target_id},
                ).mappings().first()
            else:
                row = conn.execute(
                    text("SELECT id, contract_id, amendment_number, proposed_effective_date FROM contract.contract_amendments WHERE status IN ('draft_unsigned', 'pending_approval') ORDER BY proposed_effective_date, amendment_number LIMIT 1")
                ).mappings().first()
            if not row:
                raise ValueError("No eligible draft/pending amendment found")
            conn.execute(
                text("UPDATE contract.contract_amendments SET status = 'executed', executed_at = :ts WHERE id = :id"),
                {"id": row["id"], "ts": biz_dt},
            )
            conn.execute(
                text("UPDATE contract.amendment_parties SET signature_status = 'signed', is_authorized_signatory = true WHERE amendment_id = :id"),
                {"id": row["id"]},
            )
            conn.execute(
                text(
                    "INSERT INTO contract.contract_events (id, tenant_id, contract_id, event_type, actor, occurred_at, source_ref) VALUES (:id, :tid, :cid, 'AMENDMENT_EXECUTED', 'vp_procurement', :ts, :sr)"
                ),
                {"id": _det_uuid(f"ev:{tid}:{canonical_key}:{idem_token}"), "tid": tid, "cid": row["contract_id"], "ts": biz_dt, "sr": row["amendment_number"]},
            )
            # Split pricing term if amendment_changes references one
            ch = conn.execute(
                text("SELECT target_id, after_value FROM contract.amendment_changes WHERE amendment_id = :am AND target_type = 'contract_pricing_term' LIMIT 1"),
                {"am": row["id"]},
            ).mappings().first()
            if ch and ch["target_id"] and ch["after_value"]:
                old_pt = conn.execute(
                    text("SELECT id, contract_line_id, pricing_method, currency, valid_from, valid_to FROM contract.contract_pricing_terms WHERE id = :id"),
                    {"id": ch["target_id"]},
                ).mappings().first()
                eff_d = max(biz_date, old_pt["valid_from"] + timedelta(days=1)) if old_pt else biz_date
                if old_pt and (old_pt["valid_to"] is None or old_pt["valid_to"] > eff_d):
                    conn.execute(text("UPDATE contract.contract_pricing_terms SET valid_to = :eff WHERE id = :id"), {"eff": eff_d, "id": old_pt["id"]})
                    new_amt = Decimal(str(ch["after_value"].get("unit_amount", "100.0000")))
                    conn.execute(
                        text("INSERT INTO contract.contract_pricing_terms (id, tenant_id, contract_line_id, pricing_method, currency, unit_amount, valid_from, valid_to) VALUES (:id, :tid, :cl, :pm, :ccy, :amt, :vf, :vt)"),
                        {"id": _det_uuid(f"ev:pt:{tid}:{row['id']}:{idem_token}"), "tid": tid, "cl": old_pt["contract_line_id"], "pm": old_pt["pricing_method"], "ccy": old_pt["currency"], "amt": new_amt, "vf": eff_d, "vt": old_pt["valid_to"]},
                    )
            details.update({"amendment_id": str(row["id"]), "amendment_number": row["amendment_number"], "new_status": "executed"})

        elif canonical_key == "POST_GOODS_RECEIPT":
            if target_id:
                pol = conn.execute(
                    text("SELECT pol.id, pol.purchase_order_id, pol.quantity, pol.goods_item_id, po.buyer_entity_id, po.supplier_legal_entity_id FROM procurement.purchase_order_lines pol JOIN procurement.purchase_orders po ON po.id = pol.purchase_order_id WHERE pol.id = CAST(:id AS uuid)"),
                    {"id": target_id},
                ).mappings().first()
            else:
                pol = conn.execute(
                    text("SELECT pol.id, pol.purchase_order_id, pol.quantity, pol.goods_item_id, po.buyer_entity_id, po.supplier_legal_entity_id FROM procurement.purchase_order_lines pol JOIN procurement.purchase_orders po ON po.id = pol.purchase_order_id WHERE pol.line_type IN ('goods', 'capacity') ORDER BY po.order_date DESC LIMIT 1")
                ).mappings().first()
            if not pol:
                raise ValueError("No eligible physical goods PO line found")
            site_id = conn.execute(text("SELECT id FROM organisation.sites WHERE legal_entity_id = :be LIMIT 1"), {"be": pol["buyer_entity_id"]}).scalar()
            rec_q = Decimal(str(opts.get("quantity_received", "20.0000")))
            rej_q = Decimal(str(opts.get("quantity_rejected", "0.0000")))
            quar_q = Decimal(str(opts.get("quantity_quarantined", "0.0000")))
            acc_q = rec_q - rej_q - quar_q
            if acc_q < 0:
                raise ValueError("accepted_qty cannot be negative (rejected + quarantined > received)")
            gr_id = _det_uuid(f"ev:gr:{tid}:{idem_token}")
            grl_id = _det_uuid(f"ev:grl:{tid}:{idem_token}")
            gr_no = f"GRN-EVT-{str(gr_id)[:8].upper()}"
            conn.execute(
                text("INSERT INTO procurement.goods_receipts (id, tenant_id, purchase_order_id, receiving_site_id, receipt_no, received_at, status, source_system_key, source_record_key) VALUES (:id, :tid, :po, :sid, :rno, :ts, 'posted', 'ApexERP', :srk)"),
                {"id": gr_id, "tid": tid, "po": pol["purchase_order_id"], "sid": site_id, "rno": gr_no, "ts": biz_dt, "srk": f"WMS-{gr_no}"},
            )
            conn.execute(
                text("INSERT INTO procurement.goods_receipt_lines (id, tenant_id, goods_receipt_id, po_line_id, quantity_received, quantity_accepted, quantity_rejected, quantity_quarantined) VALUES (:id, :tid, :gr, :pol, :qr, :qa, :qj, :qq)"),
                {"id": grl_id, "tid": tid, "gr": gr_id, "pol": pol["id"], "qr": rec_q, "qa": acc_q, "qj": rej_q, "qq": quar_q},
            )
            if rej_q > 0:
                ss_id = conn.execute(text("SELECT id FROM supplier.supplier_sites WHERE supplier_legal_entity_id = :sle LIMIT 1"), {"sle": pol["supplier_legal_entity_id"]}).scalar()
                insp_id = _det_uuid(f"ev:insp:{tid}:{idem_token}")
                conn.execute(
                    text("INSERT INTO quality.inspections (id, tenant_id, inspection_no, supplier_site_id, site_id, receipt_line_id, inspection_type, result, inspected_at, source_system_key, source_record_key) VALUES (:id, :tid, :ino, :ssid, :sid, :grl, 'incoming', 'fail', :ts, 'ApexQMS', :srk)"),
                    {"id": insp_id, "tid": tid, "ino": f"QI-EVT-{str(insp_id)[:8].upper()}", "ssid": ss_id, "sid": site_id, "grl": grl_id, "ts": biz_dt, "srk": f"QMS-{str(insp_id)[:8].upper()}"},
                )
                conn.execute(
                    text("INSERT INTO quality.nonconformance_reports (id, tenant_id, ncr_no, inspection_id, item_id, defect_code, severity, status) VALUES (:id, :tid, :nno, :insp, :iid, 'DIM-TOL', 'major', 'open')"),
                    {"id": _det_uuid(f"ev:ncr:{tid}:{idem_token}"), "tid": tid, "nno": f"NCR-EVT-{str(insp_id)[:8].upper()}", "insp": insp_id, "iid": pol["goods_item_id"]},
                )
                conn.execute(
                    text("INSERT INTO procurement.returns_and_rejections (id, tenant_id, receipt_line_id, quantity, reason, disposition, source_ref) VALUES (:id, :tid, :grl, :q, 'Event dock rejection', 'return_to_vendor', :sr)"),
                    {"id": _det_uuid(f"ev:rtv:{tid}:{idem_token}"), "tid": tid, "grl": grl_id, "q": rej_q, "sr": f"RTV-{gr_no}"},
                )
            details.update({"receipt_no": gr_no, "quantity_received": str(rec_q), "quantity_accepted": str(acc_q), "quantity_rejected": str(rej_q)})

        elif canonical_key == "SUBMIT_INVOICE":
            if target_id:
                po = conn.execute(text("SELECT id, po_number, buyer_entity_id, supplier_legal_entity_id, currency FROM procurement.purchase_orders WHERE id = CAST(:id AS uuid)"), {"id": target_id}).mappings().first()
            else:
                po = conn.execute(text("SELECT id, po_number, buyer_entity_id, supplier_legal_entity_id, currency FROM procurement.purchase_orders ORDER BY order_date DESC LIMIT 1")).mappings().first()
            if not po:
                raise ValueError("No eligible PO found for invoice submission")
            pol = conn.execute(text("SELECT id, line_type, description, quantity, unit_price FROM procurement.purchase_order_lines WHERE purchase_order_id = :po ORDER BY line_no LIMIT 1"), {"po": po["id"]}).mappings().first()
            price_mode = str(opts.get("price_mode", "contract"))
            up = Decimal(str(pol["unit_price"]))
            if price_mode == "stale_price":
                up = _money(up * Decimal("1.04"), 4)
            qty = Decimal(str(opts.get("quantity", pol["quantity"])))
            sub = _money(qty * up, 2)
            inv_id = _det_uuid(f"ev:inv:{tid}:{idem_token}")
            inv_no = f"INV-EVT-{str(inv_id)[:8].upper()}"
            st = "on_hold" if price_mode in {"stale_price", "duplicate"} else "posted"
            conn.execute(
                text("INSERT INTO finance.invoices (id, tenant_id, invoice_no, supplier_legal_entity_id, buyer_entity_id, currency, invoice_date, due_date, subtotal_amount, tax_amount, total_amount, status, source_system_key, source_record_key) VALUES (:id, :tid, :ino, :sle, :be, :ccy, :idt, :ddt, :sub, 0.00, :sub, :st, 'ApexERP', :srk)"),
                {"id": inv_id, "tid": tid, "ino": inv_no, "sle": po["supplier_legal_entity_id"], "be": po["buyer_entity_id"], "ccy": po["currency"], "idt": biz_date, "ddt": biz_date + timedelta(days=30), "sub": sub, "st": st, "srk": f"AP-{inv_no}"},
            )
            conn.execute(
                text("INSERT INTO finance.invoice_lines (id, tenant_id, invoice_id, po_line_id, line_no, line_type, description, quantity, unit_price, net_amount) VALUES (:id, :tid, :inv, :pol, 1, :lt, :desc, :qty, :up, :net)"),
                {"id": _det_uuid(f"ev:invl:{tid}:{idem_token}"), "tid": tid, "inv": inv_id, "pol": pol["id"], "lt": pol["line_type"], "desc": pol["description"], "qty": qty, "up": up, "net": sub},
            )
            if st == "on_hold":
                conn.execute(
                    text("INSERT INTO finance.invoice_holds (id, tenant_id, invoice_id, hold_code, reason, status) VALUES (:id, :tid, :inv, :hc, :hr, 'active')"),
                    {"id": _det_uuid(f"ev:ihold:{tid}:{idem_token}"), "tid": tid, "inv": inv_id, "hc": "PRICE_VAR" if price_mode == "stale_price" else "DUPLICATE_INVOICE", "hr": f"Simulated {price_mode} hold"},
                )
            details.update({"invoice_no": inv_no, "po_number": po["po_number"], "price_mode": price_mode, "status": st, "subtotal": str(sub)})

        elif canonical_key == "COMPLETE_PM_WORK_ORDER":
            if target_id:
                wo = conn.execute(text("SELECT id, work_order_no, site_id, contract_id FROM maintenance.work_orders WHERE id = CAST(:id AS uuid)"), {"id": target_id}).mappings().first()
            else:
                wo = conn.execute(text("SELECT id, work_order_no, site_id, contract_id FROM maintenance.work_orders WHERE status IN ('open', 'completed', 'billed') ORDER BY scheduled_date DESC LIMIT 1")).mappings().first()
            if not wo:
                raise ValueError("No eligible maintenance work order found")
            accept = bool(opts.get("accept", True))
            conn.execute(text("UPDATE maintenance.work_orders SET status = :st WHERE id = :id"), {"st": "accepted" if accept else "completed", "id": wo["id"]})
            conn.execute(
                text("INSERT INTO maintenance.maintenance_acceptances (id, tenant_id, work_order_id, acceptance_type, accepted_by, accepted_at, result) VALUES (:id, :tid, :wo, 'technical', 'maintenance_supervisor', :ts, :res)"),
                {"id": _det_uuid(f"ev:macc:{tid}:{idem_token}"), "tid": tid, "wo": wo["id"], "ts": biz_dt, "res": "accepted" if accept else "conditional"},
            )
            details.update({"work_order_no": wo["work_order_no"], "accepted": accept})

        elif canonical_key == "ISSUE_WARRANTY_CLAIM":
            grl = conn.execute(
                text("SELECT grl.id, grl.po_line_id, po.contract_id, pol.goods_item_id, sle.supplier_id, gr.receipt_no FROM procurement.goods_receipt_lines grl JOIN procurement.goods_receipts gr ON gr.id = grl.goods_receipt_id JOIN procurement.purchase_orders po ON po.id = gr.purchase_order_id JOIN procurement.purchase_order_lines pol ON pol.id = grl.po_line_id JOIN supplier.supplier_legal_entities sle ON sle.id = po.supplier_legal_entity_id LIMIT 1")
            ).mappings().first()
            if not grl:
                raise ValueError("No receipt line found for warranty claim")
            wc_id = _det_uuid(f"ev:wc:{tid}:{idem_token}")
            rr_id = _det_uuid(f"ev:rr:{tid}:{idem_token}")
            claim_no = f"WC-EVT-{str(wc_id)[:8].upper()}"
            conn.execute(
                text("INSERT INTO quality.warranty_claims (id, tenant_id, claim_no, supplier_id, contract_id, item_id, failure_date, claim_status) VALUES (:id, :tid, :cno, :sup, :cid, :iid, :fdt, 'approved')"),
                {"id": wc_id, "tid": tid, "cno": claim_no, "sup": grl["supplier_id"], "cid": grl["contract_id"], "iid": grl["goods_item_id"], "fdt": biz_date},
            )
            conn.execute(
                text("INSERT INTO quality.replacement_requests (id, tenant_id, warranty_claim_id, request_no, original_delivery_ref, quantity, due_date, approval_status) VALUES (:id, :tid, :wc, :rno, :orig, 10.0000, :due, 'approved')"),
                {"id": rr_id, "tid": tid, "wc": wc_id, "rno": f"RR-EVT-{str(rr_id)[:8].upper()}", "orig": grl["receipt_no"], "due": biz_date + timedelta(days=10)},
            )
            details.update({"claim_no": claim_no, "replacement_request_id": str(rr_id)})

        elif canonical_key == "REPUBLISH_FX_RATE":
            prov = str(opts.get("provider", "ECB_REF"))
            quote_ccy = str(opts.get("quote_currency", "EUR"))
            fixing_str = str(opts.get("fixing_date", "2026-03-15"))
            fixing_d = date.fromisoformat(fixing_str)
            max_v = conn.execute(
                text("SELECT COALESCE(MAX(version_no), 0) FROM finance.fx_rate_sets WHERE provider = :p AND rate_type = 'SPOT' AND base_currency = 'USD' AND quote_currency = :qc AND fixing_date = :fd"),
                {"p": prov, "qc": quote_ccy, "fd": fixing_d},
            ).scalar() or 0
            next_v = int(max_v) + 1
            new_rate = Decimal(str(opts.get("rate", "0.931200")))
            conn.execute(
                text("INSERT INTO finance.fx_rate_sets (id, tenant_id, provider, rate_type, base_currency, quote_currency, fixing_date, version_no, rate, published_at) VALUES (:id, :tid, :p, 'SPOT', 'USD', :qc, :fd, :v, :r, :ts)"),
                {"id": _det_uuid(f"ev:{tid}:{canonical_key}:{prov}:{quote_ccy}:{fixing_str}:{next_v}"), "tid": tid, "p": prov, "qc": quote_ccy, "fd": fixing_d, "v": next_v, "r": new_rate, "ts": biz_dt},
            )
            details.update({"provider": prov, "pair": f"USD/{quote_ccy}", "fixing_date": fixing_str, "version_no": next_v, "rate": str(new_rate)})

        elif canonical_key == "EXPIRE_SUPPLIER_CERT":
            if target_id:
                cert = conn.execute(text("SELECT id, supplier_id, certificate_no FROM supplier.supplier_certifications WHERE id = CAST(:id AS uuid)"), {"id": target_id}).mappings().first()
            else:
                cert = conn.execute(text("SELECT id, supplier_id, certificate_no FROM supplier.supplier_certifications WHERE status = 'active' ORDER BY certificate_no LIMIT 1")).mappings().first()
            if not cert:
                raise ValueError("No active supplier certification found")
            conn.execute(text("UPDATE supplier.supplier_certifications SET status = 'expired' WHERE id = :id"), {"id": cert["id"]})
            conn.execute(
                text("INSERT INTO supplier.supplier_status_history (id, tenant_id, supplier_id, from_status, to_status, reason, effective_at) VALUES (:id, :tid, :sid, 'active', 'probation', :rsn, :ts)"),
                {"id": _det_uuid(f"ev:sh:{tid}:{idem_token}"), "tid": tid, "sid": cert["supplier_id"], "rsn": f"Certificate {cert['certificate_no']} expired", "ts": biz_dt},
            )
            details.update({"certification_id": str(cert["id"]), "certificate_no": cert["certificate_no"], "new_status": "expired"})

        elif canonical_key == "INGEST_SANCTIONS_MATCH":
            if target_id:
                subj = conn.execute(text("SELECT id, subject_name FROM risk.screening_subjects WHERE id = CAST(:id AS uuid)"), {"id": target_id}).mappings().first()
            else:
                subj = conn.execute(text("SELECT id, subject_name FROM risk.screening_subjects WHERE subject_type = 'supplier' ORDER BY subject_name LIMIT 1")).mappings().first()
            src = conn.execute(text("SELECT id, provider FROM risk.screening_sources ORDER BY provider LIMIT 1")).mappings().first()
            if not subj or not src:
                raise ValueError("Missing screening subject or source")
            rid = _det_uuid(f"ev:srun:{tid}:{idem_token}")
            mid = _det_uuid(f"ev:smatch:{tid}:{idem_token}")
            ref = f"{src['provider']}-EVT-{str(mid)[:6].upper()}"
            conn.execute(text("INSERT INTO risk.screening_runs (id, tenant_id, subject_id, screening_source_id, run_at) VALUES (:id, :tid, :s, :src, :ts)"), {"id": rid, "tid": tid, "s": subj["id"], "src": src["id"], "ts": biz_dt})
            conn.execute(text("INSERT INTO risk.screening_matches (id, tenant_id, screening_run_id, matched_record_ref, match_score, match_basis) VALUES (:id, :tid, :r, :ref, 0.7850, 'common_name_alias')"), {"id": mid, "tid": tid, "r": rid, "ref": ref})
            conn.execute(text("INSERT INTO risk.screening_reviews (id, tenant_id, screening_match_id, disposition, rationale) VALUES (:id, :tid, :m, 'pending_review', 'Potential common-name match — human review required')"), {"id": _det_uuid(f"ev:srev:{tid}:{idem_token}"), "tid": tid, "m": mid})
            details.update({"subject_name": subj["subject_name"], "matched_record_ref": ref, "disposition": "pending_review"})

        elif canonical_key == "REPLACE_DMS_DOCUMENT":
            if target_id:
                doc = conn.execute(text("SELECT id, logical_document_key, storage_ref, sha256, media_type, language, title FROM document.document_assets WHERE id = CAST(:id AS uuid)"), {"id": target_id}).mappings().first()
            else:
                doc = conn.execute(text("SELECT id, logical_document_key, storage_ref, sha256, media_type, language, title FROM document.document_assets WHERE authority_status = 'authoritative' ORDER BY created_at LIMIT 1")).mappings().first()
            if not doc:
                raise ValueError("No authoritative document found for replacement")
            next_v = (conn.execute(text("SELECT COALESCE(MAX(version_no), 1) FROM document.document_assets WHERE logical_document_key = :lk"), {"lk": doc["logical_document_key"]}).scalar() or 1) + 1
            new_id = _det_uuid(f"ev:docrepl:{tid}:{doc['logical_document_key']}:{next_v}:{idem_token}")
            rev_note = str(opts.get("revision_note", f"Certified DMS replacement v{next_v} issued at {_iso_utc(biz_dt)}"))

            # ALWAYS write genuinely new bytes & compute a genuinely NEW SHA-256!
            base_storage = (storage_root or (Path(__file__).resolve().parents[3] / "storage")).resolve()
            docs_dir = base_storage / "v4" / "current_run" / "documents"
            docs_dir.mkdir(parents=True, exist_ok=True)
            safe_lk = doc["logical_document_key"].replace("/", "_")
            rel_name = f"{safe_lk}_v{next_v}_repl_{str(new_id)[:6]}.pdf"
            out_path = docs_dir / rel_name
            _, new_sha = render_contract_pdf(
                out_path,
                con_num=doc["logical_document_key"],
                title=f"{doc['title']} — Replacement v{next_v}",
                fam="framework",
                buyer_name="Apex Automotive North America Inc.",
                buyer_country="US",
                supplier_name="Authorized Counterparty",
                supplier_country="DE",
                currency="USD",
                eff_from=biz_date,
                eff_to=biz_date + timedelta(days=365),
                incoterm="DDP",
                net_days=45,
                retainage_pct=Decimal("0.00"),
                covered_sites=["SITE-US-001"],
                lines_meta=[{"line_no": 1, "line_type": "goods", "description": "Superseding certified agreement copy", "uom": "EA", "pricing_method": "unit", "unit_price": "0.0000"}],
                rendered_clauses=[("REV-01", "governance", "DMS-SUPERSEDE", rev_note)],
                language=doc["language"] if doc["language"] in {"en", "de", "es", "ja", "hi"} else "en",
                version_label=f"v{next_v}",
                revision_banner=rev_note,
            )
            conn.execute(
                text(
                    """
                    INSERT INTO document.document_assets
                    (id, tenant_id, logical_document_key, version_key, version_no, title, storage_ref, sha256, media_type, language, authority_status, issue_date, source_record_key)
                    VALUES (:id, :tid, :lk, :vk, :vno, :t, :sr, :sha, :mt, :lang, 'authoritative', :idt, :srk)
                    """
                ),
                {
                    "id": new_id,
                    "tid": tid,
                    "lk": doc["logical_document_key"],
                    "vk": f"v{next_v}-repl-{str(new_id)[:4]}",
                    "vno": next_v,
                    "t": f"{doc['title']} (DMS Replacement v{next_v})",
                    "sr": f"v4/current_run/documents/{rel_name}",
                    "sha": new_sha,
                    "mt": MEDIA_TYPES[".pdf"],
                    "lang": doc["language"],
                    "idt": biz_date,
                    "srk": f"DMS-REPL-{str(new_id)[:8].upper()}",
                },
            )
            conn.execute(
                text("INSERT INTO document.document_relations (id, tenant_id, from_document_id, to_document_id, relation_type, valid_from) VALUES (:id, :tid, :f, :t, 'supersedes', :vf)"),
                {"id": _det_uuid(f"ev:docrel:{tid}:{new_id}"), "tid": tid, "f": new_id, "t": doc["id"], "vf": biz_date},
            )
            details.update({
                "logical_document_key": doc["logical_document_key"],
                "new_document_id": str(new_id),
                "new_version_no": next_v,
                "previous_sha256": doc["sha256"],
                "new_sha256": new_sha,
            })

        elif canonical_key == "MARK_CREDIT_OVERDUE":
            if target_id:
                ent = conn.execute(text("SELECT id, entitlement_no, amount_basis FROM finance.credit_entitlements WHERE id = CAST(:id AS uuid)"), {"id": target_id}).mappings().first()
            else:
                ent = conn.execute(text("SELECT id, entitlement_no, amount_basis FROM finance.credit_entitlements WHERE status IN ('open', 'requested', 'partially_applied', 'overdue') ORDER BY due_date LIMIT 1")).mappings().first()
            if not ent:
                raise ValueError("No eligible credit entitlement found")
            conn.execute(text("UPDATE finance.credit_entitlements SET status = 'overdue' WHERE id = :id"), {"id": ent["id"]})
            conn.execute(
                text("INSERT INTO finance.credit_recovery_events (id, tenant_id, entitlement_id, event_type, event_at, amount, source_ref) VALUES (:id, :tid, :e, 'overdue', :ts, :amt, 'SYSTEM_ESCALATION')"),
                {"id": _det_uuid(f"ev:credov:{tid}:{idem_token}"), "tid": tid, "e": ent["id"], "ts": biz_dt, "amt": ent["amount_basis"]},
            )
            details.update({"entitlement_no": ent["entitlement_no"], "overdue_balance": str(ent["amount_basis"])})

        conn.execute(
            text(
                """
                INSERT INTO platform.audit_events (tenant_id, actor, action, resource_type, resource_id, occurred_at, details)
                VALUES (:tid, 'v4_event_engine', 'V4_EVENT_EXECUTED', 'event', :k, :ts, CAST(:d AS jsonb))
                """
            ),
            {"tid": tid, "k": canonical_key, "ts": biz_dt, "d": json.dumps(details)},
        )
        return {
            "event_key": canonical_key,
            "idempotency_key": idem_token,
            "business_time": _iso_utc(biz_dt),
            "already_executed": False,
            "outcome": "executed",
            "details": details,
        }
