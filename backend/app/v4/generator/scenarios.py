"""Phase B Operational Lifecycle Enrichment for SCC v4.

Scales quality, maintenance/EAM, trade, risk (depth-2 BO + false positives),
credit recovery (FX-scaled), communication (real .eml files at body_ref),
platform governance, and supplier extras to realistic automotive volumes.
ZERO leaked scenario codes in database business keys or filenames.
"""

from __future__ import annotations

import hashlib
import random
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from sqlalchemy import Connection, text

from app.v4.generator.doc_renderer import render_eml_file
from app.v4.generator.master_data import (
    DEFECT_CODES,
    FIRST_NAMES,
    LAST_NAMES,
    REALISTIC_CITY_BY_COUNTRY,
)

D = Decimal


def _det_uuid(seed: int, namespace: str) -> uuid.UUID:
    h = hashlib.sha256(f"{seed}:p2:{namespace}".encode("utf-8")).digest()
    return uuid.UUID(bytes=h[:16], version=4)


def _money(val: D, places: int = 2) -> D:
    q = D("1." + "0" * places) if places > 0 else D("1")
    return val.quantize(q, rounding=ROUND_HALF_UP)


def enrich_phase2_lifecycles(
    conn: Connection,
    *,
    seed: int,
    tenant_id: uuid.UUID,
    hq_org_id: uuid.UUID,
    cfg: dict[str, Any],
    h_start: date,
    h_end: date,
    snap_dt: datetime,
    messages_dir: Path,
    fx_vs_usd: dict[str, D],
    suppliers: list[dict[str, Any]],
    buyer_entities: list[dict[str, Any]],
    sites: list[dict[str, Any]],
    cost_centres: list[uuid.UUID],
    goods_items: list[dict[str, Any]],
    programs: list[uuid.UUID],
    primary_bundles: list[dict[str, Any]],
    all_bundles: list[dict[str, Any]],
    assets: list[dict[str, Any]],
    tariff_measure_ids: list[dict[str, Any]],
    screening_source_ids: list[uuid.UUID],
    inc: Any,
    expected_outcomes: dict[str, Any],
) -> None:
    """Populate realistic operational volumes across all source-side domains."""
    if not suppliers or not buyer_entities or not sites or not primary_bundles:
        return

    rng = random.Random(int(hashlib.sha256(f"{seed}:scenarios_v4_rich".encode()).hexdigest()[:16], 16))
    q_cfg = cfg["quality_and_warranty"]
    m_cfg = cfg["maintenance_and_eam"]
    f_cfg = cfg["finance_fx_and_recovery"]
    t_cfg = cfg["trade_and_tariffs"]
    r_cfg = cfg["risk_and_sanctions"]

    b0 = primary_bundles[0]
    b1 = primary_bundles[min(1, len(primary_bundles) - 1)]
    b2 = primary_bundles[min(2, len(primary_bundles) - 1)]
    b3 = primary_bundles[min(3, len(primary_bundles) - 1)]

    # Pull real created transactional records
    grl_rows = conn.execute(
        text(
            """
            SELECT grl.id, grl.goods_receipt_id, grl.po_line_id, grl.quantity_received,
                   grl.quantity_accepted, grl.quantity_rejected, grl.quantity_quarantined,
                   gr.receiving_site_id, gr.received_at, gr.receipt_no,
                   po.id AS po_id, po.po_number, po.contract_id, po.supplier_legal_entity_id,
                   po.buyer_entity_id, po.currency, pol.goods_item_id, pol.unit_price,
                   sle.supplier_id, sle.country_code AS sup_cc,
                   ble.registration_country AS buy_cc
            FROM procurement.goods_receipt_lines grl
            JOIN procurement.goods_receipts gr ON gr.id = grl.goods_receipt_id
            JOIN procurement.purchase_orders po ON po.id = gr.purchase_order_id
            JOIN procurement.purchase_order_lines pol ON pol.id = grl.po_line_id
            JOIN supplier.supplier_legal_entities sle ON sle.id = po.supplier_legal_entity_id
            JOIN organisation.legal_entities ble ON ble.id = po.buyer_entity_id
            ORDER BY gr.received_at, gr.receipt_no
            """
        )
    ).mappings().all()

    inv_rows = conn.execute(
        text(
            """
            SELECT id, invoice_no, currency, subtotal_amount, total_amount,
                   supplier_legal_entity_id, buyer_entity_id, invoice_date, status
            FROM finance.invoices
            ORDER BY invoice_date, invoice_no
            """
        )
    ).mappings().all()
    invl_rows = conn.execute(
        text(
            """
            SELECT il.id, il.invoice_id, il.po_line_id, il.net_amount, il.line_type,
                   i.invoice_no, i.currency, i.invoice_date, i.supplier_legal_entity_id,
                   sle.country_code AS sup_cc, ble.registration_country AS buy_cc
            FROM finance.invoice_lines il
            JOIN finance.invoices i ON i.id = il.invoice_id
            JOIN supplier.supplier_legal_entities sle ON sle.id = i.supplier_legal_entity_id
            JOIN organisation.legal_entities ble ON ble.id = i.buyer_entity_id
            ORDER BY i.invoice_date, i.invoice_no, il.line_no
            """
        )
    ).mappings().all()
    doc_ids = [r[0] for r in conn.execute(text("SELECT id FROM document.document_assets ORDER BY created_at LIMIT 20")).all()]
    doc_row = doc_ids[0] if doc_ids else None
    scat_rows = [r[0] for r in conn.execute(text("SELECT id FROM supplier.supplier_categories ORDER BY category_code")).all()]
    scat_id = scat_rows[0] if scat_rows else None
    scat_alt_id = scat_rows[1] if len(scat_rows) > 1 else scat_id
    contact_rows = conn.execute(text("SELECT id, supplier_id, email, full_name FROM supplier.supplier_contacts ORDER BY email")).mappings().all()

    # 1. ORGANISATION extras (all sites get physical addresses & org assignments)
    for idx, st in enumerate(sites):
        cities = REALISTIC_CITY_BY_COUNTRY.get(st["geo"]["code"], ["Industrial Hub"])
        city = cities[idx % len(cities)]
        conn.execute(
            text(
                "INSERT INTO organisation.site_addresses (id, tenant_id, site_id, address_type, address_fields, valid_from) VALUES (:id, :tid, :sid, 'physical', CAST(:af AS jsonb), :vf)"
            ),
            {"id": _det_uuid(seed, f"saddr:{idx}"), "tid": tenant_id, "sid": st["id"], "af": f'{{"city": "{city}", "country": "{st["geo"]["code"]}", "industrial_park": "Apex Park {idx+1}"}}', "vf": h_start},
        )
        conn.execute(
            text(
                "INSERT INTO organisation.organisation_site_assignments (id, tenant_id, organisation_id, site_id, assignment_type, valid_from) VALUES (:id, :tid, :oid, :sid, 'operating', :vf)"
            ),
            {"id": _det_uuid(seed, f"osa:{idx}"), "tid": tenant_id, "oid": hq_org_id, "sid": st["id"], "vf": h_start},
        )
        inc("organisation.site_addresses")
        inc("organisation.organisation_site_assignments")
    for idx in range(min(5, max(0, len(sites) - 1))):
        conn.execute(
            text(
                "INSERT INTO organisation.site_relationships (id, tenant_id, from_site_id, to_site_id, relationship_type, valid_from) VALUES (:id, :tid, :f, :t, 'supplying', :vf)"
            ),
            {"id": _det_uuid(seed, f"srel:{idx}"), "tid": tenant_id, "f": sites[idx]["id"], "t": sites[(idx + 1) % len(sites)]["id"], "vf": h_start},
        )
        inc("organisation.site_relationships")

    # 2. SUPPLIER extras (all 50 get addresses, capabilities, approvals, risk profiles)
    for idx, sup in enumerate(suppliers):
        ss = sup["sites"][0]
        cities = REALISTIC_CITY_BY_COUNTRY.get(ss["geo"]["code"], ["Manufacturing Zone"])
        conn.execute(
            text(
                "INSERT INTO supplier.supplier_addresses (id, tenant_id, supplier_site_id, address_type, address_fields, valid_from) VALUES (:id, :tid, :ssid, 'manufacturing', CAST(:af AS jsonb), :vf)"
            ),
            {"id": _det_uuid(seed, f"supaddr:{idx}"), "tid": tenant_id, "ssid": ss["id"], "af": f'{{"city": "{cities[idx % len(cities)]}", "country": "{ss["geo"]["code"]}"}}', "vf": h_start},
        )
        cap_code = {"logistics": "COLD_CHAIN_FREIGHT", "maintenance": "ISO_EAM_SERVICE"}.get(sup.get("specialty", "direct"), "CNC_PRECISION")
        conn.execute(
            text(
                "INSERT INTO supplier.supplier_capabilities (id, tenant_id, supplier_id, capability_type, capability_code, evidence_document_id) VALUES (:id, :tid, :sid, 'process', :cc, :doc)"
            ),
            {"id": _det_uuid(seed, f"supcap:{idx}"), "tid": tenant_id, "sid": sup["id"], "cc": cap_code, "doc": doc_ids[idx % len(doc_ids)] if doc_ids else None},
        )
        appr_st = "expired" if idx == 1 else ("conditional" if sup["status"] == "probation" else ("suspended" if sup["status"] == "suspended" else "approved"))
        conn.execute(
            text(
                "INSERT INTO supplier.supplier_site_approvals (id, tenant_id, supplier_site_id, buyer_legal_entity_id, category_id, approval_status, valid_from) VALUES (:id, :tid, :ssid, :be, :cat, :st, :vf)"
            ),
            {"id": _det_uuid(seed, f"ssa:{idx}"), "tid": tenant_id, "ssid": ss["id"], "be": buyer_entities[idx % len(buyer_entities)]["id"], "cat": scat_rows[idx % len(scat_rows)], "st": appr_st, "vf": h_start},
        )
        tier = "high" if idx in {0, 4} else ("medium" if idx % 6 == 0 else "low")
        conn.execute(
            text(
                "INSERT INTO supplier.supplier_risk_profiles (id, tenant_id, supplier_id, risk_domain, assessment_status, risk_tier, assessed_at, source_system_key) VALUES (:id, :tid, :sid, 'compliance', 'assessed', :tier, :at, 'MockSanctionsFeed')"
            ),
            {"id": _det_uuid(seed, f"srp:{idx}"), "tid": tenant_id, "sid": sup["id"], "tier": tier, "at": snap_dt - timedelta(days=rng.randint(5, 60))},
        )
        inc("supplier.supplier_addresses")
        inc("supplier.supplier_capabilities")
        inc("supplier.supplier_site_approvals")
        inc("supplier.supplier_risk_profiles")

    # Historical supplier category changes (X14)
    cat_change_n = max(2, int(len(suppliers) * float(cfg["suppliers"].get("category_change_over_time_ratio", 0.10))))
    if scat_alt_id:
        for ci in range(min(cat_change_n, len(suppliers))):
            conn.execute(
                text(
                    "INSERT INTO supplier.supplier_category_assignments (id, tenant_id, supplier_id, category_id, valid_from, valid_to, source) VALUES (:id, :tid, :sid, :cid, '2024-01-01', '2024-12-31', 'mdm_history')"
                ),
                {"id": _det_uuid(seed, f"supcat:hist:{ci}"), "tid": tenant_id, "sid": suppliers[ci]["id"], "cid": scat_alt_id},
            )
            inc("supplier.supplier_category_assignments")

    # 3. QUALITY & WARRANTY (150+ inspections, 15-25 NCRs, 12-18 CAPAs, 10-15 warranty claims!)
    for idx in range(min(12, len(suppliers))):
        conn.execute(
            text(
                "INSERT INTO quality.quality_profiles (id, tenant_id, supplier_site_id, item_id, program_id, status, valid_from) VALUES (:id, :tid, :ssid, :iid, :pid, :st, :vf)"
            ),
            {"id": _det_uuid(seed, f"qp:{idx}"), "tid": tenant_id, "ssid": suppliers[idx]["sites"][0]["id"], "iid": goods_items[idx % len(goods_items)]["id"], "pid": programs[idx % len(programs)], "st": "conditional" if idx == 1 else "approved", "vf": h_start},
        )
        inc("quality.quality_profiles")
    for p_idx, (pcode, pscope) in enumerate([
        ("IP-INCOMING-PT", "powertrain_assemblies"),
        ("IP-INCOMING-CH", "chassis_stampings"),
        ("IP-INCOMING-EV", "ev_battery_thermal"),
        ("IP-INCOMING-EL", "electronics_harnesses"),
    ]):
        conn.execute(
            text(
                "INSERT INTO quality.inspection_plans (id, tenant_id, plan_code, plan_type, scope, revision) VALUES (:id, :tid, :pc, 'incoming', :sc, 1)"
            ),
            {"id": _det_uuid(seed, f"ip:{p_idx}"), "tid": tenant_id, "pc": pcode, "sc": pscope},
        )
        inc("quality.inspection_plans")

    insp_rate = float(q_cfg.get("inspection_rate", 0.70))
    ncr_rate = float(q_cfg.get("ncr_rate_on_inspected", 0.08))
    capa_ratio = float(q_cfg.get("capa_required_on_ncr_ratio", 0.75))
    sup_site_by_sle: dict[uuid.UUID, uuid.UUID] = {}
    for sup in suppliers:
        for sle in sup["les"]:
            if sup["sites"]:
                sup_site_by_sle[sle["id"]] = sup["sites"][0]["id"]

    insp_seq = 0
    ncr_seq = 0
    ncr_events_for_comm: list[dict[str, Any]] = []
    for grl in grl_rows:
        has_rej = D(str(grl["quantity_rejected"])) > 0 or D(str(grl["quantity_quarantined"])) > 0
        if not has_rej and rng.random() > insp_rate:
            continue
        insp_seq += 1
        insp_id = _det_uuid(seed, f"insp:{insp_seq}")
        insp_no = f"QI-{grl['buy_cc']}-2026-{insp_seq:05d}"
        if has_rej:
            result = "fail"
        elif rng.random() < 0.06:
            result = "conditional"
        else:
            result = "pass"
        insp_ts = grl["received_at"] + timedelta(days=1, hours=rng.randint(0, 6))
        if insp_ts > snap_dt:
            insp_ts = snap_dt - timedelta(hours=2)
        ss_id = sup_site_by_sle.get(grl["supplier_legal_entity_id"], suppliers[0]["sites"][0]["id"])
        conn.execute(
            text(
                "INSERT INTO quality.inspections (id, tenant_id, inspection_no, supplier_site_id, site_id, receipt_line_id, inspection_type, result, inspected_at, source_system_key, source_record_key) VALUES (:id, :tid, :ino, :ssid, :sid, :grl, 'incoming', :res, :ts, 'ApexQMS', :srk)"
            ),
            {"id": insp_id, "tid": tenant_id, "ino": insp_no, "ssid": ss_id, "sid": grl["receiving_site_id"], "grl": grl["id"], "res": result, "ts": insp_ts, "srk": f"QMS-INSP-{insp_seq:06d}"},
        )
        inc("quality.inspections")

        nominal = D("12.000000")
        meas = nominal + (D(str(round(rng.uniform(0.08, 0.22), 4))) if result == "fail" else D(str(round(rng.uniform(-0.03, 0.03), 4))))
        conn.execute(
            text(
                "INSERT INTO quality.inspection_measurements (id, tenant_id, inspection_id, characteristic, measured_value, lower_limit, upper_limit, uom_code, passed) VALUES (:id, :tid, :insp, 'Critical Datum Bore', :mv, 11.950000, 12.050000, 'MM', :ok)"
            ),
            {"id": _det_uuid(seed, f"imeas:{insp_seq}"), "tid": tenant_id, "insp": insp_id, "mv": meas, "ok": result != "fail"},
        )
        inc("quality.inspection_measurements")

        if result == "fail" or (result == "conditional" and rng.random() < ncr_rate):
            ncr_seq += 1
            ncr_id = _det_uuid(seed, f"ncr:{ncr_seq}")
            dcode, ddesc, dsev = rng.choice(DEFECT_CODES)
            ncr_no = f"NCR-{grl['buy_cc']}-2026-{ncr_seq:05d}"
            item_id = grl["goods_item_id"] or goods_items[ncr_seq % len(goods_items)]["id"]
            conn.execute(
                text(
                    "INSERT INTO quality.nonconformance_reports (id, tenant_id, ncr_no, inspection_id, item_id, defect_code, severity, status) VALUES (:id, :tid, :no, :insp, :iid, :dc, :sev, :st)"
                ),
                {"id": ncr_id, "tid": tenant_id, "no": ncr_no, "insp": insp_id, "iid": item_id, "dc": dcode, "sev": dsev, "st": rng.choice(["open", "open", "under_review", "closed"])},
            )
            inc("quality.nonconformance_reports")
            ncr_events_for_comm.append({"ncr_no": ncr_no, "supplier_id": grl["supplier_id"], "defect": ddesc, "dt": insp_ts})
            if rng.random() < capa_ratio or dsev == "critical":
                conn.execute(
                    text(
                        "INSERT INTO quality.corrective_actions (id, tenant_id, ncr_id, action_type, owner_scope, due_at, status) VALUES (:id, :tid, :ncr, '8D_CAPA', 'supplier_quality', :due, :st)"
                    ),
                    {"id": _det_uuid(seed, f"capa:{ncr_seq}"), "tid": tenant_id, "ncr": ncr_id, "due": insp_ts + timedelta(days=21), "st": rng.choice(["open", "in_progress", "closed"])},
                )
                inc("quality.corrective_actions")

    # Quality certificates mirrored from supplier certs (realistic mix, including expired Q02 target!)
    qcert_count = 0
    for s_idx, sup in enumerate(suppliers[:20]):
        cert_st = "expired" if s_idx == 1 else ("revoked" if s_idx == 18 else "active")
        vt = date(2025, 11, 30) if s_idx == 1 else (date(2026, 4, 15) if s_idx == 18 else h_end + timedelta(days=365))
        cno = f"QMS-IATF-{sup['sites'][0]['geo']['code']}-{88400 + s_idx}"
        conn.execute(
            text(
                "INSERT INTO quality.quality_certificates (id, tenant_id, supplier_site_id, certificate_type, certificate_no, issuer, status, valid_from, valid_to, document_id) VALUES (:id, :tid, :ssid, :ct, :cno, :iss, :st, '2023-01-01', :vt, :doc)"
            ),
            {
                "id": _det_uuid(seed, f"qcert:{s_idx}"),
                "tid": tenant_id,
                "ssid": sup["sites"][0]["id"],
                "ct": rng.choice(q_cfg["certificate_types"]),
                "cno": cno,
                "iss": rng.choice(["TUV Rheinland", "SGS Automotive", "DNV Business Assurance", "Bureau Veritas"]),
                "st": cert_st,
                "vt": vt,
                "doc": doc_ids[s_idx % len(doc_ids)] if doc_ids else None,
            },
        )
        qcert_count += 1
        inc("quality.quality_certificates")
        if s_idx == 1:
            expected_outcomes["scenarios"]["Q02"] = {"certificate_no": cno, "supplier_number": sup["num"], "status": "expired", "valid_to": "2025-11-30"}

    # Warranty claims & replacement commercial links (12 realistic claims; clean business keys — NO G02!)
    n_claims = max(10, min(16, len(grl_rows) // 18))
    billed_ratio = float(q_cfg.get("warranty_replacement_billed_ratio", 0.25))
    for wi in range(n_claims):
        grl = grl_rows[wi % len(grl_rows)]
        wc_id = _det_uuid(seed, f"wc:{wi}")
        rr_id = _det_uuid(seed, f"rr:{wi}")
        claim_no = f"WC-{grl['buy_cc']}-2026-{wi+1:04d}"
        rr_no = f"RR-{grl['buy_cc']}-2026-{wi+1:04d}"
        fail_dt = (grl["received_at"].date() + timedelta(days=rng.randint(14, 60)))
        if fail_dt > snap_dt.date():
            fail_dt = snap_dt.date() - timedelta(days=10)
        is_mistakenly_billed = (wi == 0) or (rng.random() < billed_ratio)
        conn.execute(
            text(
                "INSERT INTO quality.warranty_claims (id, tenant_id, claim_no, supplier_id, contract_id, item_id, failure_date, claim_status) VALUES (:id, :tid, :cno, :sup, :cid, :iid, :fdt, :st)"
            ),
            {"id": wc_id, "tid": tenant_id, "cno": claim_no, "sup": grl["supplier_id"], "cid": grl["contract_id"], "iid": grl["goods_item_id"] or goods_items[0]["id"], "fdt": fail_dt, "st": "approved"},
        )
        rep_qty = D(str(rng.choice([8, 12, 20, 35, 50])))
        conn.execute(
            text(
                "INSERT INTO quality.replacement_requests (id, tenant_id, warranty_claim_id, request_no, original_delivery_ref, quantity, due_date, approval_status) VALUES (:id, :tid, :wc, :rno, :orig, :qty, :due, 'approved')"
            ),
            {"id": rr_id, "tid": tenant_id, "wc": wc_id, "rno": rr_no, "orig": grl["receipt_no"], "qty": rep_qty, "due": fail_dt + timedelta(days=rng.randint(7, 14))},
        )
        conn.execute(
            text(
                "INSERT INTO quality.replacement_receipts (id, tenant_id, replacement_request_id, receipt_line_id, accepted_quantity, received_at) VALUES (:id, :tid, :rr, :grl, :qty, :rat)"
            ),
            {"id": _det_uuid(seed, f"rrec:{wi}"), "tid": tenant_id, "rr": rr_id, "grl": grl["id"], "qty": rep_qty, "rat": datetime.combine(fail_dt + timedelta(days=10), datetime.min.time(), timezone.utc) + timedelta(hours=11)},
        )
        linked_invl = invl_rows[wi % len(invl_rows)]["id"] if (is_mistakenly_billed and invl_rows) else None
        conn.execute(
            text(
                "INSERT INTO quality.replacement_commercial_links (id, tenant_id, replacement_request_id, po_line_id, invoice_line_id) VALUES (:id, :tid, :rr, :pol, :il)"
            ),
            {"id": _det_uuid(seed, f"rcl:{wi}"), "tid": tenant_id, "rr": rr_id, "pol": grl["po_line_id"], "il": linked_invl},
        )
        inc("quality.warranty_claims")
        inc("quality.replacement_requests")
        inc("quality.replacement_receipts")
        inc("quality.replacement_commercial_links")
        if wi == 0:
            expected_outcomes["scenarios"]["G02"] = {
                "claim_no": claim_no,
                "replacement_request_no": rr_no,
                "charged_on_invoice": invl_rows[0]["invoice_no"] if invl_rows else None,
            }

    # 4. MAINTENANCE & EAM (120-180+ work orders, operations, task results, acceptances, downtime!)
    maint_contracts = [b for b in all_bundles if b["fam"] == "maintenance"] or primary_bundles[:2]
    wo_min, wo_max = m_cfg.get("work_orders_per_contract_per_month", [1, 2])
    uncomp_ratio = float(m_cfg.get("uncompleted_pm_billed_ratio", 0.15))
    miss_ev_ratio = float(m_cfg.get("missing_task_evidence_ratio", 0.12))
    tech_only_ratio = float(m_cfg.get("tech_done_without_contract_accept_ratio", 0.15))
    downtime_rate = float(m_cfg.get("downtime_event_rate", 0.10))

    wo_seq = 0
    for idx_mc, mc in enumerate(maint_contracts):
        for month_offset in range(6):  # Jan..Jun 2026
            n_wo = rng.randint(int(wo_min), int(wo_max))
            for _ in range(n_wo):
                if not assets:
                    break
                asset = assets[(wo_seq + idx_mc) % len(assets)]
                wo_seq += 1
                wo_id = _det_uuid(seed, f"wo:{wo_seq}")
                sched_dt = date(2026, 1 + month_offset, rng.randint(2, 24))
                cc = asset["country_code"]
                wo_no = f"EAM-WO-{cc}-2026-{wo_seq:04d}"
                is_uncomp = (wo_seq == 1) or (rng.random() < uncomp_ratio)
                is_miss_ev = (not is_uncomp) and (rng.random() < miss_ev_ratio)
                is_tech_only = (not is_uncomp) and (rng.random() < tech_only_ratio)
                wo_status = "billed" if is_uncomp else rng.choice(["completed", "accepted", "billed", "closed"])
                conn.execute(
                    text(
                        "INSERT INTO maintenance.work_orders (id, tenant_id, work_order_no, asset_id, site_id, contract_id, work_type, status, scheduled_date, source_system_key, source_record_key) VALUES (:id, :tid, :wno, :aid, :sid, :cid, 'preventive', :st, :sdt, 'ApexEAM', :srk)"
                    ),
                    {"id": wo_id, "tid": tenant_id, "wno": wo_no, "aid": asset["id"], "sid": asset["site_id"], "cid": mc["con_id"], "st": wo_status, "sdt": sched_dt, "srk": f"CMMS-{cc}-{wo_seq:06d}"},
                )
                inc("maintenance.work_orders")

                planned_h = D(str(rng.choice(["4.0000", "6.0000", "8.0000", "12.0000"])))
                actual_h = D("0.0000") if is_uncomp else planned_h + D(str(rng.choice(["-0.5000", "0.0000", "0.5000", "1.0000"])))
                conn.execute(
                    text(
                        "INSERT INTO maintenance.work_order_operations (id, tenant_id, work_order_id, operation_no, operation_type, planned_quantity, actual_quantity) VALUES (:id, :tid, :wo, 10, 'labor', :pq, :aq)"
                    ),
                    {"id": _det_uuid(seed, f"woop:{wo_seq}"), "tid": tenant_id, "wo": wo_id, "pq": planned_h, "aq": max(D("0"), actual_h)},
                )
                inc("maintenance.work_order_operations")

                tech_name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
                perf_ts = datetime.combine(sched_dt + timedelta(days=2), datetime.min.time(), timezone.utc) + timedelta(hours=14)
                for ti, t_id in enumerate(asset["task_ids"]):
                    if is_uncomp and ti % 2 == 1:
                        t_res, ev_ref = "not_performed", None
                    elif is_miss_ev:
                        t_res, ev_ref = "completed", None
                    else:
                        t_res, ev_ref = "completed", f"CHK-{cc}-{wo_seq:04d}-T{ti+1}"
                    conn.execute(
                        text(
                            "INSERT INTO maintenance.work_order_task_results (id, tenant_id, work_order_id, task_id, result, evidence_ref, technician, performed_at) VALUES (:id, :tid, :wo, :tid_t, :res, :ev, :tech, :ts)"
                        ),
                        {"id": _det_uuid(seed, f"wotr:{wo_seq}:{ti}"), "tid": tenant_id, "wo": wo_id, "tid_t": t_id, "res": t_res, "ev": ev_ref, "tech": tech_name, "ts": perf_ts if t_res == "completed" else None},
                    )
                    inc("maintenance.work_order_task_results")

                tech_res = "rejected" if is_uncomp else "accepted"
                conn.execute(
                    text(
                        "INSERT INTO maintenance.maintenance_acceptances (id, tenant_id, work_order_id, acceptance_type, accepted_by, accepted_at, result) VALUES (:id, :tid, :wo, 'technical', 'maintenance_supervisor', :ts, :res)"
                    ),
                    {"id": _det_uuid(seed, f"macct:{wo_seq}"), "tid": tenant_id, "wo": wo_id, "ts": perf_ts + timedelta(hours=4), "res": tech_res},
                )
                inc("maintenance.maintenance_acceptances")
                if not is_tech_only and not is_uncomp:
                    conn.execute(
                        text(
                            "INSERT INTO maintenance.maintenance_acceptances (id, tenant_id, work_order_id, acceptance_type, accepted_by, accepted_at, result) VALUES (:id, :tid, :wo, 'contractual', 'plant_contract_owner', :ts, 'accepted')"
                        ),
                        {"id": _det_uuid(seed, f"maccc:{wo_seq}"), "tid": tenant_id, "wo": wo_id, "ts": perf_ts + timedelta(days=2), "res": "accepted"},
                    )
                    inc("maintenance.maintenance_acceptances")

                if rng.random() < downtime_rate:
                    dt_start = datetime.combine(sched_dt, datetime.min.time(), timezone.utc) + timedelta(hours=7)
                    conn.execute(
                        text(
                            "INSERT INTO maintenance.downtime_events (id, tenant_id, asset_id, started_at, ended_at, downtime_reason, impact) VALUES (:id, :tid, :aid, :st, :en, :rsn, :imp)"
                        ),
                        {
                            "id": _det_uuid(seed, f"dt:{wo_seq}"),
                            "tid": tenant_id,
                            "aid": asset["id"],
                            "st": dt_start,
                            "en": dt_start + timedelta(minutes=rng.choice([90, 150, 270, 420])),
                            "rsn": rng.choice(["Spindle bearing overheating", "Hydraulic seal leak", "Robot weld torch fault", "PLC communication dropout"]),
                            "imp": rng.choice(["line_stop", "reduced_speed", "partial_outage"]),
                        },
                    )
                    inc("maintenance.downtime_events")

                if wo_seq == 1:
                    expected_outcomes["scenarios"]["S07"] = {"work_order_no": wo_no, "task_result": "not_performed", "status": "billed"}
                    expected_outcomes["scenarios"]["M01"] = {"work_order_no": wo_no, "planned_hours": str(planned_h), "actual_hours": "0.0000", "technical_acceptance": "rejected"}
                if wo_seq >= 155:
                    break
            if wo_seq >= 155:
                break
        if wo_seq >= 155:
            break

    # 5. FINANCE extras: FX-scaled credit entitlements (18+), credit/debit notes, partial apps (X15), holds, adjustments, cost allocations
    ov_ratio = float(f_cfg.get("credit_entitlement_overdue_ratio", 0.25))
    pa_ratio = float(f_cfg.get("credit_partial_application_ratio", 0.30))
    credit_events_for_comm: list[dict[str, Any]] = []
    n_ents = 18
    for ei in range(n_ents):
        b = primary_bundles[ei % len(primary_bundles)]
        ccy = b["ccy"]
        fx_m = fx_vs_usd.get(ccy, D("1.000000"))
        usd_amt = D(str(rng.choice([8500, 12500, 18000, 25000, 38000, 52000, 75000, 110000, 145000])))
        local_amt = _money(usd_amt * fx_m, 2)
        ent_no = f"ENT-{b['be']['geo']['code']}-2026-{ei+1:04d}"
        ent_id = _det_uuid(seed, f"cred:ent:{ei}")
        is_overdue = (ei == 0) or (rng.random() < ov_ratio)
        is_partial = (ei == 0) or (not is_overdue and rng.random() < pa_ratio)
        due_dt = date(2026, 2, 28) if ei == 0 else (date(2026, 3, 15) + timedelta(days=rng.randint(-45, 90)))
        ent_status = "overdue" if is_overdue else ("partially_applied" if is_partial else rng.choice(["open", "requested", "applied"]))

        conn.execute(
            text(
                "INSERT INTO finance.credit_entitlements (id, tenant_id, entitlement_no, contract_id, supplier_id, currency, amount_basis, due_date, status) VALUES (:id, :tid, :eno, :cid, :sup, :ccy, :amt, :due, :st)"
            ),
            {"id": ent_id, "tid": tenant_id, "eno": ent_no, "cid": b["con_id"], "sup": b["sup"]["id"], "ccy": ccy, "amt": local_amt, "due": due_dt, "st": ent_status},
        )
        inc("finance.credit_entitlements")
        req_ts = datetime.combine(due_dt - timedelta(days=27), datetime.min.time(), timezone.utc) + timedelta(hours=9)
        conn.execute(
            text(
                "INSERT INTO finance.credit_recovery_events (id, tenant_id, entitlement_id, event_type, event_at, amount, source_ref) VALUES (:id, :tid, :ent, 'requested', :ts, :amt, :sr)"
            ),
            {"id": _det_uuid(seed, f"cred:ev:req:{ei}"), "tid": tenant_id, "ent": ent_id, "ts": req_ts, "amt": local_amt, "sr": f"MSG-CR-{ei+1:04d}"},
        )
        inc("finance.credit_recovery_events")

        if is_partial or ent_status == "applied":
            app_amt = _money(local_amt * D("0.32"), 2) if is_partial else local_amt
            cn_no = f"CN-{b['be']['geo']['code']}-2026-{ei+1:04d}"
            cn_id = _det_uuid(seed, f"cn:{ei}")
            cnl_id = _det_uuid(seed, f"cnl:{ei}")
            target_inv = inv_rows[ei % len(inv_rows)]
            target_invl = invl_rows[ei % len(invl_rows)]
            conn.execute(
                text(
                    "INSERT INTO finance.credit_debit_notes (id, tenant_id, supplier_id, note_type, note_no, currency, total_amount, issue_date, status) VALUES (:id, :tid, :sup, 'credit_note', :nno, :ccy, :amt, :idt, :st)"
                ),
                {"id": cn_id, "tid": tenant_id, "sup": b["sup"]["id"], "nno": cn_no, "ccy": ccy, "amt": app_amt, "idt": due_dt - timedelta(days=5), "st": "partially_applied" if is_partial else "applied"},
            )
            conn.execute(
                text(
                    "INSERT INTO finance.credit_debit_note_lines (id, tenant_id, note_id, invoice_line_id, po_line_id, amount, reason) VALUES (:id, :tid, :cn, :il, :pol, :amt, :rsn)"
                ),
                {"id": cnl_id, "tid": tenant_id, "cn": cn_id, "il": target_invl["id"], "pol": target_invl["po_line_id"], "amt": app_amt, "rsn": rng.choice(["Annual volume rebate credit", "RTV quality recovery", "Contractual price variance refund"])},
            )
            conn.execute(
                text(
                    "INSERT INTO finance.credit_note_applications (id, tenant_id, note_line_id, invoice_id, applied_amount, applied_at) VALUES (:id, :tid, :cnl, :inv, :amt, :ts)"
                ),
                {"id": _det_uuid(seed, f"cna:{ei}"), "tid": tenant_id, "cnl": cnl_id, "inv": target_inv["id"], "amt": app_amt, "ts": req_ts + timedelta(days=18)},
            )
            conn.execute(
                text(
                    "INSERT INTO finance.credit_recovery_events (id, tenant_id, entitlement_id, event_type, event_at, amount, source_ref) VALUES (:id, :tid, :ent, 'applied', :ts, :amt, :sr)"
                ),
                {"id": _det_uuid(seed, f"cred:ev:app:{ei}"), "tid": tenant_id, "ent": ent_id, "ts": req_ts + timedelta(days=18), "amt": app_amt, "sr": cn_no},
            )
            inc("finance.credit_debit_notes")
            inc("finance.credit_debit_note_lines")
            inc("finance.credit_note_applications")
            inc("finance.credit_recovery_events")

        if is_overdue:
            ov_amt = _money(local_amt * D("0.68"), 2) if is_partial else local_amt
            conn.execute(
                text(
                    "INSERT INTO finance.credit_recovery_events (id, tenant_id, entitlement_id, event_type, event_at, amount, source_ref) VALUES (:id, :tid, :ent, 'overdue', :ts, :amt, 'AP_AGING_CHECK')"
                ),
                {"id": _det_uuid(seed, f"cred:ev:ov:{ei}"), "tid": tenant_id, "ent": ent_id, "ts": datetime.combine(due_dt + timedelta(days=1), datetime.min.time(), timezone.utc), "amt": ov_amt},
            )
            inc("finance.credit_recovery_events")
            credit_events_for_comm.append({"ent_no": ent_no, "supplier_id": b["sup"]["id"], "ccy": ccy, "amt": local_amt, "due": due_dt})

        if ei == 0:
            expected_outcomes["scenarios"]["A01"] = {"entitlement_no": ent_no, "currency": ccy, "amount_basis": str(local_amt), "status": ent_status}
            expected_outcomes["scenarios"]["X15"] = {"entitlement_no": ent_no, "partial_applied": True}

    # Adjustments & cost allocations across real invoice lines
    for ai, inv in enumerate(inv_rows[:18]):
        conn.execute(
            text(
                "INSERT INTO finance.financial_adjustments (id, tenant_id, adjustment_no, invoice_id, adjustment_type, amount, currency, approval_status) VALUES (:id, :tid, :ano, :inv, :at, :amt, :ccy, :st)"
            ),
            {
                "id": _det_uuid(seed, f"fadj:{ai}"),
                "tid": tenant_id,
                "ano": f"ADJ-{inv['invoice_no'][-6:]}-{ai+1:02d}",
                "inv": inv["id"],
                "at": rng.choice(["disputed_surcharge", "fx_rounding_adj", "freight_true_up", "retainage_release"]),
                "amt": _money(D(str(inv["subtotal_amount"])) * D("0.015"), 2),
                "ccy": inv["currency"],
                "st": rng.choice(["pending", "approved", "rejected"]),
            },
        )
        inc("finance.financial_adjustments")

    for ci, il in enumerate(invl_rows[:120]):
        if not cost_centres:
            break
        conn.execute(
            text(
                "INSERT INTO finance.cost_allocations (id, tenant_id, invoice_line_id, cost_centre_id, site_id, amount, currency) VALUES (:id, :tid, :il, :cc, :sid, :amt, :ccy)"
            ),
            {"id": _det_uuid(seed, f"calloc:{ci}"), "tid": tenant_id, "il": il["id"], "cc": cost_centres[ci % len(cost_centres)], "sid": sites[ci % len(sites)]["id"], "amt": il["net_amount"], "ccy": il["currency"]},
        )
        inc("finance.cost_allocations")

    # 6. TRADE entries, origin determinations, customs valuations, cost components & tariff assessments (E03)
    xb_invls = [r for r in invl_rows if r["sup_cc"] != r["buy_cc"]]
    unsupported_ratio = float(t_cfg.get("unsupported_tariff_surcharge_ratio", 0.15))
    for oi in range(min(28, len(goods_items))):
        sup = suppliers[oi % len(suppliers)]
        origin_cc = sup["sites"][0]["geo"]["code"]
        method = "USMCA_RVC" if origin_cc in {"MX", "CA", "US"} else "NON_PREFERENTIAL_CO"
        conn.execute(
            text(
                "INSERT INTO trade.origin_determinations (id, tenant_id, item_id, supplier_site_id, origin_country, determination_method, valid_from) VALUES (:id, :tid, :iid, :ssid, :oc, :meth, :vf)"
            ),
            {"id": _det_uuid(seed, f"orig:{oi}"), "tid": tenant_id, "iid": goods_items[oi]["id"], "ssid": sup["sites"][0]["id"], "oc": origin_cc, "meth": method, "vf": h_start},
        )
        inc("trade.origin_determinations")

    for ti, il in enumerate(xb_invls[:25]):
        te_id = _det_uuid(seed, f"te:{ti}")
        ent_no = f"IMP-{il['buy_cc']}-2026-{ti+1:04d}"
        conn.execute(
            text(
                "INSERT INTO trade.trade_entries (id, tenant_id, entry_no, importer_entity_id, jurisdiction, entry_date, status) VALUES (:id, :tid, :eno, :be, :jur, :edt, 'cleared')"
            ),
            {"id": te_id, "tid": tenant_id, "eno": ent_no, "be": buyer_entities[ti % len(buyer_entities)]["id"], "jur": il["buy_cc"], "edt": il["invoice_date"] - timedelta(days=3)},
        )
        dec_val = D(str(il["net_amount"]))
        conn.execute(
            text(
                "INSERT INTO trade.customs_valuations (id, tenant_id, trade_entry_id, shipment_ref, valuation_basis, declared_value, currency) VALUES (:id, :tid, :te, :sref, 'transaction_value', :dv, :ccy)"
            ),
            {"id": _det_uuid(seed, f"cval:{ti}"), "tid": tenant_id, "te": te_id, "sref": f"SHP-{il['sup_cc']}-{il['buy_cc']}-{ti+1:04d}", "dv": dec_val, "ccy": il["currency"]},
        )
        tm = tariff_measure_ids[ti % len(tariff_measure_ids)] if tariff_measure_ids else None
        exp_rate = tm["duty_rate"] if tm else D("0.025000")
        is_unsupported = (ti == 0) or (rng.random() < unsupported_ratio)
        chg_rate = (exp_rate + D("0.250000")) if is_unsupported else exp_rate
        conn.execute(
            text(
                "INSERT INTO trade.trade_cost_components (id, tenant_id, trade_entry_id, component_type, basis, rate, amount) VALUES (:id, :tid, :te, 'tariff_duty', 'ad_valorem', :rate, :amt)"
            ),
            {"id": _det_uuid(seed, f"tcc:{ti}"), "tid": tenant_id, "te": te_id, "rate": exp_rate, "amt": _money(dec_val * exp_rate, 2)},
        )
        if tm:
            conn.execute(
                text(
                    "INSERT INTO trade.trade_assessments (id, tenant_id, invoice_line_id, tariff_measure_id, expected_amount, charged_amount, currency) VALUES (:id, :tid, :il, :tm, :exp, :chg, :ccy)"
                ),
                {"id": _det_uuid(seed, f"tass:{ti}"), "tid": tenant_id, "il": il["id"], "tm": tm["id"], "exp": _money(dec_val * exp_rate, 2), "chg": _money(dec_val * chg_rate, 2), "ccy": il["currency"]},
            )
            inc("trade.trade_assessments")
            if ti == 0:
                expected_outcomes["scenarios"]["E03"] = {
                    "invoice_no": il["invoice_no"],
                    "expected_duty_rate": str(exp_rate),
                    "charged_duty_rate": str(chg_rate),
                    "entry_no": ent_no,
                }
        inc("trade.trade_entries")
        inc("trade.customs_valuations")
        inc("trade.trade_cost_components")

    # 7. RISK: Depth-2 beneficial ownership graph, minority stake (R02), true + false positive matches (E01/X10), exposures!
    if screening_source_ids and suppliers:
        src_ofac = screening_source_ids[0]
        src_eu = screening_source_ids[1] if len(screening_source_ids) > 1 else src_ofac
        # Screen 20 suppliers with a realistic mix of clean, false positives (X10), and 1-2 escalated matches (E01)
        fp_ratio = float(r_cfg.get("false_positive_common_name_ratio", 0.04))
        for si, sup in enumerate(suppliers[:20]):
            subj_id = _det_uuid(seed, f"risk:subj:{si}")
            conn.execute(
                text(
                    "INSERT INTO risk.screening_subjects (id, tenant_id, subject_type, subject_id, subject_name, jurisdiction) VALUES (:id, :tid, 'supplier', :sid, :name, :cc)"
                ),
                {"id": subj_id, "tid": tenant_id, "sid": sup["id"], "name": sup["name"], "cc": sup["les"][0]["geo"]["code"]},
            )
            inc("risk.screening_subjects")

            # Depth-2 ownership: Supplier -> Holding Parent (62.5% - 100%) -> Ultimate Beneficial Owner (100%)
            if si < 8:
                hold_id = _det_uuid(seed, f"risk:hold:{si}")
                ubo_id = _det_uuid(seed, f"risk:ubo:{si}")
                hold_pct = D("62.50") if si == 0 else (D("18.50") if si == 2 else D(str(rng.choice(["55.00", "75.00", "100.00"]))))
                conn.execute(
                    text(
                        "INSERT INTO risk.screening_subjects (id, tenant_id, subject_type, subject_id, subject_name, jurisdiction) VALUES (:id, :tid, 'beneficial_owner', :sid, :name, :cc)"
                    ),
                    {"id": hold_id, "tid": tenant_id, "sid": sup["id"], "name": f"{sup['name'].split()[0]} Holdings S.à r.l.", "cc": rng.choice(["LU", "NL", "CH", "DE"])},
                )
                conn.execute(
                    text(
                        "INSERT INTO risk.screening_subjects (id, tenant_id, subject_type, subject_id, subject_name, jurisdiction) VALUES (:id, :tid, 'beneficial_owner', NULL, :name, :cc)"
                    ),
                    {"id": ubo_id, "tid": tenant_id, "name": f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)} Family Trust", "cc": rng.choice(["CH", "US", "DE"])},
                )
                conn.execute(
                    text(
                        "INSERT INTO risk.beneficial_ownership_links (id, tenant_id, subject_id, owner_subject_id, ownership_pct, source_ref, valid_from) VALUES (:id, :tid, :sub, :own, :pct, :sr, :vf)"
                    ),
                    {"id": _det_uuid(seed, f"bol:1:{si}"), "tid": tenant_id, "sub": subj_id, "own": hold_id, "pct": hold_pct, "sr": f"UBO-REG-L1-{si+1:03d}", "vf": h_start},
                )
                conn.execute(
                    text(
                        "INSERT INTO risk.beneficial_ownership_links (id, tenant_id, subject_id, owner_subject_id, ownership_pct, source_ref, valid_from) VALUES (:id, :tid, :sub, :own, 100.00, :sr, :vf)"
                    ),
                    {"id": _det_uuid(seed, f"bol:2:{si}"), "tid": tenant_id, "sub": hold_id, "own": ubo_id, "sr": f"UBO-REG-L2-{si+1:03d}", "vf": h_start},
                )
                inc("risk.screening_subjects", 2)
                inc("risk.beneficial_ownership_links", 2)

            src_used = src_ofac if si % 2 == 0 else src_eu
            run_id = _det_uuid(seed, f"risk:run:{si}")
            conn.execute(
                text(
                    "INSERT INTO risk.screening_runs (id, tenant_id, subject_id, screening_source_id, run_at) VALUES (:id, :tid, :subj, :src, :ts)"
                ),
                {"id": run_id, "tid": tenant_id, "subj": subj_id, "src": src_used, "ts": snap_dt - timedelta(days=rng.randint(3, 45))},
            )
            inc("risk.screening_runs")

            is_true_case = si == 0
            is_fp_case = si in {3, 7, 11} or (si > 0 and rng.random() < fp_ratio)
            if is_true_case or is_fp_case:
                m_id = _det_uuid(seed, f"risk:match:{si}")
                score = D("0.9450") if is_true_case else D(str(round(rng.uniform(0.72, 0.82), 4)))
                ref = f"OFAC-SDN-{99400 + si}" if src_used == src_ofac else f"EU-CONSOL-{44200 + si}"
                disp = "pending_review" if is_true_case else "false_positive"
                conn.execute(
                    text(
                        "INSERT INTO risk.screening_matches (id, tenant_id, screening_run_id, matched_record_ref, match_score, match_basis) VALUES (:id, :tid, :rid, :ref, :sc, :basis)"
                    ),
                    {"id": m_id, "tid": tenant_id, "rid": run_id, "ref": ref, "sc": score, "basis": "name_and_registration_partial" if is_true_case else "common_name_alias"},
                )
                conn.execute(
                    text(
                        "INSERT INTO risk.screening_reviews (id, tenant_id, screening_match_id, disposition, rationale, reviewer_id, decided_at) VALUES (:id, :tid, :mid, :disp, :rat, :rev, :dt)"
                    ),
                    {
                        "id": _det_uuid(seed, f"risk:rev:{si}"),
                        "tid": tenant_id,
                        "mid": m_id,
                        "disp": disp,
                        "rat": "High-confidence alias match — compliance review pending" if is_true_case else "Cleared false positive: different jurisdiction & tax ID",
                        "rev": None if is_true_case else "compliance_analyst",
                        "dt": None if is_true_case else snap_dt - timedelta(days=5),
                    },
                )
                inc("risk.screening_matches")
                inc("risk.screening_reviews")

                ra_id = _det_uuid(seed, f"risk:ra:{si}")
                ri_id = _det_uuid(seed, f"risk:ri:{si}")
                conn.execute(
                    text(
                        "INSERT INTO risk.risk_assessments (id, tenant_id, subject_type, subject_id, risk_domain, assessment_version, result) VALUES (:id, :tid, 'supplier', :sid, 'sanctions', 'v4.0', :res)"
                    ),
                    {"id": ra_id, "tid": tenant_id, "sid": sup["id"], "res": "review_required" if is_true_case else "cleared"},
                )
                conn.execute(
                    text(
                        "INSERT INTO risk.risk_indicators (id, tenant_id, risk_assessment_id, indicator_type, severity, evidence_ref) VALUES (:id, :tid, :ra, 'potential_watchlist_match', :sev, :ev)"
                    ),
                    {"id": ri_id, "tid": tenant_id, "ra": ra_id, "sev": "high" if is_true_case else "low", "ev": ref},
                )
                b_exp = primary_bundles[si % len(primary_bundles)]
                exp_amt = _money(D(str(rng.choice([180000, 250000, 420000, 680000]))) * fx_vs_usd.get(b_exp["ccy"], D("1")), 2)
                conn.execute(
                    text(
                        "INSERT INTO risk.risk_exposures (id, tenant_id, risk_indicator_id, exposure_type, exposure_id, amount, currency) VALUES (:id, :tid, :ri, 'contract', :cid, :amt, :ccy)"
                    ),
                    {"id": _det_uuid(seed, f"risk:rex:{si}"), "tid": tenant_id, "ri": ri_id, "cid": b_exp["con_id"], "amt": exp_amt, "ccy": b_exp["ccy"]},
                )
                inc("risk.risk_assessments")
                inc("risk.risk_indicators")
                inc("risk.risk_exposures")
                if is_true_case:
                    expected_outcomes["scenarios"]["E01"] = {"matched_record_ref": ref, "disposition": "pending_review", "exposed_contract": b_exp["con_num"]}
        expected_outcomes["scenarios"]["R02"] = {"controlling_parent_supplier": b0["sup"]["num"], "minority_link_supplier": b2["sup"]["num"], "ownership_depth": 2}

    # 8. COMMUNICATION: 45 threads, 120+ messages, REAL .eml files on disk (100% populated body_ref!)
    conn.execute(
        text(
            "INSERT INTO communication.communication_channels (id, tenant_id, channel_key, channel_type) VALUES (:id, :tid, 'apexmail-primary', 'email')"
        ),
        {"id": _det_uuid(seed, "comm:ch:1"), "tid": tenant_id},
    )
    inc("communication.communication_channels")
    for t_idx, (tkey, loc) in enumerate([
        ("credit_reminder", "en-US"),
        ("ncr_notification", "en-US"),
        ("delivery_delay_notice", "en-US"),
        ("amendment_negotiation", "en-US"),
    ]):
        conn.execute(
            text(
                "INSERT INTO communication.communication_templates (id, tenant_id, template_key, version, locale, approval_status) VALUES (:id, :tid, :tk, 1, :loc, 'approved')"
            ),
            {"id": _det_uuid(seed, f"ctpl:{t_idx}"), "tid": tenant_id, "tk": tkey, "loc": loc},
        )
        inc("communication.communication_templates")

    messages_dir.mkdir(parents=True, exist_ok=True)
    thread_topics = [
        ("Price Adjustment Discussion", "Regarding proposed +4% material surcharge effective next month. Please confirm — formal amendment required before billing."),
        ("Overdue Credit Recovery Follow-Up", "Following up on open credit entitlement balance. Please issue the credit memo referencing our recovery statement."),
        ("Quality NCR & 8D Containment Request", "Incoming inspection identified nonconforming lots. Please submit root-cause 8D report within 14 business days."),
        ("Delivery Schedule Delay Notice", "Shipment delayed due to port congestion; revised ETA impacts assembly schedules at covered plants."),
        ("Authorized Deviation / Concession Approval", "Engineering approved temporary use-as-is concession for lot under deviation memo; no price change applies."),
    ]
    msg_seq = 0
    for th_idx in range(45):
        sup = suppliers[th_idx % len(suppliers)]
        topic_title, topic_body = thread_topics[th_idx % len(thread_topics)]
        subj = f"{topic_title} — {sup['name']}"
        th_id = _det_uuid(seed, f"comm:thread:{th_idx}")
        conn.execute(
            text(
                "INSERT INTO communication.communication_threads (id, tenant_id, supplier_id, external_thread_key, channel_type, subject) VALUES (:id, :tid, :sid, :tkey, 'email', :subj)"
            ),
            {"id": th_id, "tid": tenant_id, "sid": sup["id"], "tkey": f"THR-{th_idx+1:05d}", "subj": subj},
        )
        inc("communication.communication_threads")
        sup_email = f"account@{sup['num'].lower()}.example"
        n_msgs = rng.randint(2, 3)
        base_ts = snap_dt - timedelta(days=rng.randint(5, 120))
        for mi in range(n_msgs):
            msg_seq += 1
            m_id = _det_uuid(seed, f"comm:msg:{msg_seq}")
            msg_key = f"MSG-2026-{msg_seq:05d}"
            direction = "outbound" if mi % 2 == 0 else "inbound"
            sender = "procurement@apexauto.example" if direction == "outbound" else sup_email
            recips = [sup_email] if direction == "outbound" else ["procurement@apexauto.example"]
            sent_ts = base_ts + timedelta(hours=mi * 18)
            rel_eml = f"v4/current_run/messages/{msg_key}.eml"
            body_text = (
                f"Hello {'Team' if direction == 'outbound' else 'Apex Procurement'},\n\n"
                f"{topic_body}\n"
                f"Supplier Ref: {sup['num']} ({sup['name']})\n"
                f"Thread: THR-{th_idx+1:05d} | Message {mi+1} of {n_msgs}\n\n"
                f"Regards,\n{sender}\n"
            )
            render_eml_file(
                messages_dir / f"{msg_key}.eml",
                message_key=msg_key,
                subject=subj if mi == 0 else f"Re: {subj}",
                sender=sender,
                recipients=recips,
                sent_at=sent_ts,
                body_text=body_text,
            )
            conn.execute(
                text(
                    "INSERT INTO communication.communication_messages (id, tenant_id, thread_id, direction, message_key, sent_received_at, sender, recipients, body_ref) VALUES (:id, :tid, :th, :dir, :mkey, :ts, :snd, :rcp, :bref)"
                ),
                {"id": m_id, "tid": tenant_id, "th": th_id, "dir": direction, "mkey": msg_key, "ts": sent_ts, "snd": sender, "rcp": recips, "bref": rel_eml},
            )
            conn.execute(
                text(
                    "INSERT INTO communication.communication_delivery_events (id, tenant_id, message_id, event_type, occurred_at, provider_ref) VALUES (:id, :tid, :mid, 'delivered', :ts, :pref)"
                ),
                {"id": _det_uuid(seed, f"cdev:{msg_seq}"), "tid": tenant_id, "mid": m_id, "ts": sent_ts + timedelta(minutes=2), "pref": f"SMTP-250-{msg_seq:05d}"},
            )
            inc("communication.communication_messages")
            inc("communication.communication_delivery_events")
            if mi == 0 and doc_ids and th_idx % 3 == 0:
                conn.execute(
                    text(
                        "INSERT INTO communication.message_attachments (id, tenant_id, message_id, document_version_id, attachment_role) VALUES (:id, :tid, :mid, :doc, 'supporting_reference')"
                    ),
                    {"id": _det_uuid(seed, f"matt:{msg_seq}"), "tid": tenant_id, "mid": m_id, "doc": doc_ids[th_idx % len(doc_ids)]},
                )
                inc("communication.message_attachments")

    for ci, ct in enumerate(contact_rows[:25]):
        conn.execute(
            text(
                "INSERT INTO communication.communication_consents (id, tenant_id, supplier_contact_id, channel, purpose, status, valid_from) VALUES (:id, :tid, :cid, 'email', 'contract_notices', 'opted_in', :vf)"
            ),
            {"id": _det_uuid(seed, f"ccons:{ci}"), "tid": tenant_id, "cid": ct["id"], "vf": h_start},
        )
        inc("communication.communication_consents")

    # 9. COMMERCIAL PPAP / part_supplier_qualifications (varied realistic statuses!)
    ppap_choices = ["ppap_approved"] * 15 + ["interim_approved"] * 2 + ["pending_ppap"] * 2 + ["expired"]
    for qi_idx in range(min(30, len(suppliers))):
        sup = suppliers[qi_idx]
        q_st = ppap_choices[qi_idx % len(ppap_choices)]
        vt = (date(2026, 4, 30) if q_st == "expired" else None)
        conn.execute(
            text(
                "INSERT INTO commercial.part_supplier_qualifications (id, tenant_id, supplier_site_id, item_id, program_id, qualification_status, valid_from, valid_to) VALUES (:id, :tid, :ssid, :iid, :pid, :st, :vf, :vt)"
            ),
            {"id": _det_uuid(seed, f"psq:{qi_idx}"), "tid": tenant_id, "ssid": sup["sites"][0]["id"], "iid": goods_items[qi_idx % len(goods_items)]["id"], "pid": programs[qi_idx % len(programs)], "st": q_st, "vf": h_start, "vt": vt},
        )
        inc("commercial.part_supplier_qualifications")

    # 10. PLATFORM users, groups, roles, permissions, bindings
    u_vp = _det_uuid(seed, "plat:user:vp")
    u_sqe = _det_uuid(seed, "plat:user:sqe")
    u_cfo = _det_uuid(seed, "plat:user:cfo")
    g_proc = _det_uuid(seed, "plat:group:proc")
    r_appr = _det_uuid(seed, "plat:role:appr")
    conn.execute(
        text("INSERT INTO platform.users (id, tenant_id, external_subject, email, display_name) VALUES (:id, :tid, 'idp|vp-proc', 'vp.procurement@apexauto.example', 'Sarah Jenkins (VP Global Procurement)')"),
        {"id": u_vp, "tid": tenant_id},
    )
    conn.execute(
        text("INSERT INTO platform.users (id, tenant_id, external_subject, email, display_name) VALUES (:id, :tid, 'idp|lead-sqe', 'lead.sqe@apexauto.example', 'Kenji Takahashi (Lead SQE)')"),
        {"id": u_sqe, "tid": tenant_id},
    )
    conn.execute(
        text("INSERT INTO platform.users (id, tenant_id, external_subject, email, display_name) VALUES (:id, :tid, 'idp|cfo', 'cfo@apexauto.example', 'Elena Morales (CFO)')"),
        {"id": u_cfo, "tid": tenant_id},
    )
    conn.execute(
        text("INSERT INTO platform.groups (id, tenant_id, group_key, name) VALUES (:id, :tid, 'global-procurement', 'Global Procurement Approvers')"),
        {"id": g_proc, "tid": tenant_id},
    )
    conn.execute(
        text("INSERT INTO platform.roles (id, tenant_id, role_key, name, scope_type) VALUES (:id, :tid, 'contract_approver', 'Contract & Amendment Approver', 'legal_entity')"),
        {"id": r_appr, "tid": tenant_id},
    )
    conn.execute(
        text("INSERT INTO platform.permissions (id, permission_key, resource, action) VALUES (:id, 'contract:approve', 'contract', 'approve') ON CONFLICT (permission_key) DO NOTHING"),
        {"id": _det_uuid(seed, "plat:perm:cappr")},
    )
    conn.execute(
        text("INSERT INTO platform.group_memberships (id, tenant_id, user_id, group_id, valid_from) VALUES (:id, :tid, :uid, :gid, :vf)"),
        {"id": _det_uuid(seed, "plat:gm:vp"), "tid": tenant_id, "uid": u_vp, "gid": g_proc, "vf": datetime.combine(h_start, datetime.min.time(), timezone.utc)},
    )
    conn.execute(
        text("INSERT INTO platform.role_bindings (id, tenant_id, principal_type, principal_id, role_id, scope_type, scope_id) VALUES (:id, :tid, 'group', :gid, :rid, 'tenant', :tid)"),
        {"id": _det_uuid(seed, "plat:rb:proc"), "tid": tenant_id, "gid": g_proc, "rid": r_appr},
    )
    inc("platform.users", 3)
    inc("platform.groups")
    inc("platform.roles")
    inc("platform.permissions")
    inc("platform.group_memberships")
    inc("platform.role_bindings")
