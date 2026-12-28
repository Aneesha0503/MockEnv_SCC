"""Phase 3: Configurable, deterministic synthetic enterprise transaction generator.

Driven strictly by Phase 1 contract_facts.json packs. Generates interconnected,
contract-consistent lifecycles (PO -> ASN -> GRN -> QI -> Invoice -> Payment;
WO -> Roster -> Timesheets -> SES -> Invoice; Rebate accumulation; Equipment -> Warranty).
Never writes SCC compliance findings or discrepancy verdicts into source records.
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

D = Decimal


def _money(val: Decimal) -> str:
    return f"{val.quantize(D('0.01')):.2f}"


def _parse_date(val: str) -> date:
    return date.fromisoformat(str(val)[:10])


def _effective_price_row(price_rows: list[dict[str, Any]], product_id: str, site_id: str, po_date: date) -> dict[str, Any] | None:
    """Resolve the active price row honoring superseding amendments on PO_ISSUE_DATE."""
    matching = [
        r for r in price_rows
        if r.get("product_id") == product_id
        and r.get("site_id") == site_id
        and _parse_date(r["from"]) <= po_date < _parse_date(r["to_exclusive"])
    ]
    if not matching:
        return None
    # Prefer superseding amendment row if present
    superseding = [r for r in matching if r.get("supersedes_row_id")]
    return superseding[0] if superseding else matching[0]


def _prior_price_row(price_rows: list[dict[str, Any]], current: dict[str, Any]) -> dict[str, Any] | None:
    sup_id = current.get("supersedes_row_id")
    if not sup_id:
        return None
    return next((r for r in price_rows if r.get("price_row_id") == sup_id), None)


def generate_synthetic_dataset(
    storage_root: Path,
    seed: int = 42,
    orders_per_month: int = 2,
    work_orders_per_month: int = 2,
    history_months: int = 6,
    partial_delivery_ratio: float = 0.25,
    exception_rate: float = 0.2,
    reference_date: str = "2026-08-15",
) -> dict[str, Any]:
    """Generate an interconnected enterprise dataset strictly from Phase 1 contract_facts.json files."""
    rng = random.Random(seed)
    ref = _parse_date(reference_date)
    dm_root = Path(storage_root) / "doc_maker"

    packs_used: list[str] = []
    purchase_orders: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    inspections: list[dict[str, Any]] = []
    replacements: list[dict[str, Any]] = []
    invoices: list[dict[str, Any]] = []
    payments: list[dict[str, Any]] = []
    work_orders: list[dict[str, Any]] = []
    timesheets: list[dict[str, Any]] = []
    service_entries: list[dict[str, Any]] = []
    rebate_ledgers: list[dict[str, Any]] = []
    equipment_events: list[dict[str, Any]] = []

    po_seq = 1
    gr_seq = 1
    qi_seq = 1
    inv_seq = 1
    pay_seq = 1
    wo_seq = 1
    ts_seq = 1
    ses_seq = 1

    if dm_root.is_dir():
        for child in sorted(dm_root.iterdir()):
            facts_path = child / "contract_facts.json"
            if not child.is_dir() or not facts_path.is_file():
                continue
            facts = json.loads(facts_path.read_text(encoding="utf-8"))
            pack_id = facts["pack_id"]
            packs_used.append(pack_id)
            supplier = facts["supplier"]
            currency = facts["currency"]
            term_start = _parse_date(facts["term"]["effective_from"])
            schedules = facts.get("schedules", {})
            docs_by_profile = {d["profile_id"]: d["doc_id"] for d in facts.get("documents", [])}

            # --- GOODS P2P CHAINS ---
            products = facts.get("products", [])
            price_rows = schedules.get("price_rows", [])
            paid_net_total = D("0.00")
            if products and price_rows:
                # Sample up to 3 products so large 60-row catalogs remain fast & readable
                active_prods = products[: min(3, len(products))]
                for m_offset in range(history_months):
                    month_start = ref - timedelta(days=30 * (history_months - m_offset))
                    if month_start < term_start:
                        month_start = term_start + timedelta(days=m_offset * 15)
                    for _ in range(orders_per_month):
                        prod = rng.choice(active_prods)
                        po_date = month_start + timedelta(days=rng.randint(0, 20))
                        row = _effective_price_row(price_rows, prod["product_id"], prod["site_id"], po_date)
                        if row is None:
                            continue
                        qty = D(rng.choice([100, 200, 500, 1000]))
                        contract_rate = D(str(row["rate"]))
                        po_id = f"SYN-PO-{po_seq:04d}"
                        po_seq += 1
                        purchase_orders.append(
                            {
                                "po_id": po_id,
                                "pack_id": pack_id,
                                "contract_id": docs_by_profile.get("G01", ""),
                                "supplier_id": supplier["party_id"],
                                "product_id": prod["product_id"],
                                "site_id": prod["site_id"],
                                "po_date": po_date.isoformat(),
                                "quantity": str(qty),
                                "uom": prod["uom"],
                                "unit_price": _money(contract_rate),
                                "currency": currency,
                                "net_amount": _money(qty * contract_rate),
                            }
                        )

                        # Delivery (single or partial)
                        gr_date = po_date + timedelta(days=rng.randint(5, 14))
                        is_partial = rng.random() < partial_delivery_ratio
                        recv_qty = (qty * D("0.6")).quantize(D("1")) if is_partial else qty
                        gr_id = f"SYN-GRN-{gr_seq:04d}"
                        gr_seq += 1
                        receipts.append(
                            {
                                "grn_id": gr_id,
                                "po_id": po_id,
                                "received_date": gr_date.isoformat(),
                                "received_qty": str(recv_qty),
                                "uom": prod["uom"],
                                "partial": is_partial,
                            }
                        )

                        # Quality inspection (accepted + rejected + held == received)
                        is_exc = rng.random() < exception_rate
                        rejected = (recv_qty * D("0.05")).quantize(D("1")) if is_exc else D("0")
                        held = D("0")
                        accepted = recv_qty - rejected - held
                        qi_id = f"SYN-QI-{qi_seq:04d}"
                        qi_seq += 1
                        inspections.append(
                            {
                                "inspection_id": qi_id,
                                "grn_id": gr_id,
                                "inspection_date": (gr_date + timedelta(days=1)).isoformat(),
                                "inspected_qty": str(recv_qty),
                                "accepted_qty": str(accepted),
                                "rejected_qty": str(rejected),
                                "held_qty": str(held),
                                "disposition": "ACCEPTED" if rejected == 0 else "PARTIAL_ACCEPT",
                            }
                        )

                        if rejected > 0:
                            replacements.append(
                                {
                                    "ncr_id": f"SYN-NCR-{qi_seq:04d}",
                                    "inspection_id": qi_id,
                                    "po_id": po_id,
                                    "rejected_qty": str(rejected),
                                    "due_date": (gr_date + timedelta(days=16)).isoformat(),
                                    "status": "OPEN" if rng.random() < 0.5 else "REPLACED",
                                }
                            )

                        # Invoice — occasionally bill superseded rate or full received qty (no label injected!)
                        prior = _prior_price_row(price_rows, row)
                        billed_rate = D(str(prior["rate"])) if (is_exc and prior is not None) else contract_rate
                        billed_qty = recv_qty if is_exc else accepted
                        inv_date = gr_date + timedelta(days=rng.randint(2, 6))
                        inv_net = (billed_qty * billed_rate).quantize(D("0.01"))
                        inv_id = f"SYN-INV-{inv_seq:04d}"
                        inv_seq += 1
                        invoices.append(
                            {
                                "invoice_id": inv_id,
                                "pack_id": pack_id,
                                "po_id": po_id,
                                "grn_id": gr_id,
                                "supplier_id": supplier["party_id"],
                                "invoice_date": inv_date.isoformat(),
                                "billed_qty": str(billed_qty),
                                "unit_rate": _money(billed_rate),
                                "net_total": _money(inv_net),
                                "currency": currency,
                                "status": "PAID" if inv_date < ref - timedelta(days=15) else "OPEN",
                            }
                        )
                        if inv_date < ref - timedelta(days=15):
                            pay_id = f"SYN-PAY-{pay_seq:04d}"
                            pay_seq += 1
                            payments.append(
                                {
                                    "payment_id": pay_id,
                                    "invoice_id": inv_id,
                                    "paid_date": (inv_date + timedelta(days=20)).isoformat(),
                                    "amount": _money(inv_net),
                                    "currency": currency,
                                }
                            )
                            paid_net_total += inv_net

                # Rebate accumulation snapshot (strictly factual, no compliance verdict)
                reb = schedules.get("rebate")
                if reb:
                    rebate_ledgers.append(
                        {
                            "pack_id": pack_id,
                            "supplier_id": supplier["party_id"],
                            "period_from": reb["period_from"],
                            "period_to_exclusive": reb["period_to_exclusive"],
                            "threshold": reb["threshold"],
                            "rate_pct": reb["rate_pct"],
                            "method": reb.get("method", "RETROSPECTIVE"),
                            "observed_paid_net_spend": _money(paid_net_total),
                            "currency": currency,
                        }
                    )

            # --- MAINTENANCE SERVICE CHAINS ---
            srv_rates = schedules.get("service_rates", [])
            assets = facts.get("equipment_assets", [])
            if srv_rates and "S05" in docs_by_profile:
                asset_id = assets[0]["asset_id"] if assets else "PLANT-ASSET-01"
                for m_offset in range(history_months):
                    month_start = ref - timedelta(days=30 * (history_months - m_offset))
                    for _ in range(work_orders_per_month):
                        wo_date = month_start + timedelta(days=rng.randint(0, 22))
                        rate_row = rng.choice(srv_rates)
                        rate = D(str(rate_row["rate"]))
                        wo_id = f"SYN-WO-{wo_seq:04d}"
                        wo_seq += 1
                        work_orders.append(
                            {
                                "work_order_id": wo_id,
                                "pack_id": pack_id,
                                "contract_id": docs_by_profile["S05"],
                                "supplier_id": supplier["party_id"],
                                "asset_id": asset_id,
                                "work_date": wo_date.isoformat(),
                                "role_code": rate_row["role_code"],
                                "status": "COMPLETED",
                            }
                        )
                        approved_mins = rng.choice([240, 480, 960, 1440])
                        approved_hours = (D(approved_mins) / D(60)).quantize(D("0.01"))
                        ts_id = f"SYN-TS-{ts_seq:04d}"
                        ts_seq += 1
                        timesheets.append(
                            {
                                "timesheet_id": ts_id,
                                "work_order_id": wo_id,
                                "role_code": rate_row["role_code"],
                                "approved_minutes": approved_mins,
                                "approved_hours": str(approved_hours),
                                "status": "APPROVED",
                            }
                        )
                        is_exc = rng.random() < exception_rate
                        ses_hours = (approved_hours + D("4.00")) if is_exc else approved_hours
                        ses_net = (ses_hours * rate).quantize(D("0.01"))
                        ses_id = f"SYN-SES-{ses_seq:04d}"
                        ses_seq += 1
                        service_entries.append(
                            {
                                "ses_id": ses_id,
                                "work_order_id": wo_id,
                                "timesheet_id": ts_id,
                                "claimed_hours": str(ses_hours),
                                "rate": _money(rate),
                                "net_amount": _money(ses_net),
                                "currency": currency,
                            }
                        )
                        inv_id = f"SYN-INV-{inv_seq:04d}"
                        inv_seq += 1
                        invoices.append(
                            {
                                "invoice_id": inv_id,
                                "pack_id": pack_id,
                                "po_id": wo_id,
                                "grn_id": ses_id,
                                "supplier_id": supplier["party_id"],
                                "invoice_date": (wo_date + timedelta(days=5)).isoformat(),
                                "billed_qty": str(ses_hours),
                                "unit_rate": _money(rate),
                                "net_total": _money(ses_net),
                                "currency": currency,
                                "status": "OPEN",
                            }
                        )

            # --- EQUIPMENT & WARRANTY ---
            warranty = schedules.get("warranty")
            if warranty and assets:
                for a in assets:
                    equipment_events.append(
                        {
                            "asset_id": a["asset_id"],
                            "pack_id": pack_id,
                            "contract_id": docs_by_profile.get("G05", ""),
                            "warranty_contract_id": docs_by_profile.get("C05", ""),
                            "commissioning_date": warranty.get("commissioned_on", ""),
                            "warranty_months": warranty.get("warranty_months"),
                            "notice_days": warranty.get("notice_days"),
                            "remedy_days": warranty.get("remedy_days"),
                            "status": "IN_WARRANTY" if warranty.get("commissioned_on") else "PENDING_COMMISSIONING",
                        }
                    )

    payload = {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "config": {
            "seed": seed,
            "orders_per_month": orders_per_month,
            "work_orders_per_month": work_orders_per_month,
            "history_months": history_months,
            "partial_delivery_ratio": partial_delivery_ratio,
            "exception_rate": exception_rate,
            "reference_date": reference_date,
        },
        "packs_used": packs_used,
        "counts": {
            "purchase_orders": len(purchase_orders),
            "receipts": len(receipts),
            "inspections": len(inspections),
            "replacements": len(replacements),
            "invoices": len(invoices),
            "payments": len(payments),
            "work_orders": len(work_orders),
            "timesheets": len(timesheets),
            "service_entries": len(service_entries),
            "rebate_ledgers": len(rebate_ledgers),
            "equipment_events": len(equipment_events),
        },
        "records": {
            "purchase_orders": purchase_orders,
            "receipts": receipts,
            "inspections": inspections,
            "replacements": replacements,
            "invoices": invoices,
            "payments": payments,
            "work_orders": work_orders,
            "timesheets": timesheets,
            "service_entries": service_entries,
            "rebate_ledgers": rebate_ledgers,
            "equipment_events": equipment_events,
        },
    }
    digest = hashlib.sha256(json.dumps(payload["counts"], sort_keys=True).encode("utf-8")).hexdigest()[:12]
    payload["run_fingerprint"] = digest

    out_dir = Path(storage_root) / "synth_data"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "latest_run.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def load_latest_synthetic_dataset(storage_root: Path) -> dict[str, Any] | None:
    p = Path(storage_root) / "synth_data" / "latest_run.json"
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))
