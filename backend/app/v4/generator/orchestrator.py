"""Deterministic, connected multinational synthetic data generator for SCC v4.

Populates ONLY the 13 source-side / enterprise schemas (never SCC-owned assurance tables)
plus public.v4_simulation_state (authoritative synthetic clock).
Wires every preset config knob to realistic automotive manufacturing flows with strict
goods vs. service separation, FX-scaled amounts, real multi-format documents, and zero
leaked scenario IDs in enterprise records.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import shutil
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, text

from app.v4.config import config_hash, validate_v4_config
from app.v4.db_setup import SOURCE_SIDE_SCHEMAS
from app.v4.generator.contracts import generate_contracts_and_documents
from app.v4.generator.doc_renderer import MEDIA_TYPES, render_invoice_pdf
from app.v4.generator.master_data import (
    ASSET_TEMPLATES,
    BUYER_ENTITY_NAMES,
    COUNTRY_HOLIDAYS,
    FIRST_NAMES,
    GOODS_CATALOG,
    LAST_NAMES,
    LOCAL_SUFFIXES,
    SERVICE_CATALOG,
    SUPPLIER_PROFILES,
    SUPPLIER_TAX_ID_PREFIX,
    UOM_QUANTITIES,
    tax_rule_for_invoice,
)
from app.v4.generator.scenarios import enrich_phase2_lifecycles

D = Decimal

COUNTRY_CATALOG: list[tuple[str, str, str, str, str, str]] = [
    ("US", "United States", "NA", "America/Detroit", "USD", "en"),
    ("MX", "Mexico", "NA", "America/Mexico_City", "MXN", "es"),
    ("DE", "Germany", "EMEA", "Europe/Berlin", "EUR", "de"),
    ("JP", "Japan", "APAC", "Asia/Tokyo", "JPY", "ja"),
    ("IN", "India", "APAC", "Asia/Kolkata", "INR", "hi"),
    ("CA", "Canada", "NA", "America/Toronto", "CAD", "en"),
    ("GB", "United Kingdom", "EMEA", "Europe/London", "GBP", "en"),
    ("FR", "France", "EMEA", "Europe/Paris", "EUR", "fr"),
    ("ES", "Spain", "EMEA", "Europe/Madrid", "EUR", "es"),
    ("IT", "Italy", "EMEA", "Europe/Rome", "EUR", "it"),
    ("PL", "Poland", "EMEA", "Europe/Warsaw", "PLN", "pl"),
    ("CZ", "Czechia", "EMEA", "Europe/Prague", "CZK", "cs"),
    ("CN", "China", "APAC", "Asia/Shanghai", "CNY", "zh"),
    ("KR", "South Korea", "APAC", "Asia/Seoul", "KRW", "ko"),
    ("TH", "Thailand", "APAC", "Asia/Bangkok", "THB", "th"),
    ("VN", "Vietnam", "APAC", "Asia/Ho_Chi_Minh", "VND", "vi"),
    ("BR", "Brazil", "LATAM", "America/Sao_Paulo", "BRL", "pt"),
    ("AR", "Argentina", "LATAM", "America/Argentina/Buenos_Aires", "ARS", "es"),
    ("NL", "Netherlands", "EMEA", "Europe/Amsterdam", "EUR", "nl"),
    ("BE", "Belgium", "EMEA", "Europe/Brussels", "EUR", "fr"),
    ("HU", "Hungary", "EMEA", "Europe/Budapest", "HUF", "hu"),
    ("RO", "Romania", "EMEA", "Europe/Bucharest", "RON", "ro"),
    ("SE", "Sweden", "EMEA", "Europe/Stockholm", "SEK", "sv"),
    ("AT", "Austria", "EMEA", "Europe/Vienna", "EUR", "de"),
    ("CH", "Switzerland", "EMEA", "Europe/Zurich", "CHF", "de"),
    ("TR", "Turkey", "EMEA", "Europe/Istanbul", "TRY", "tr"),
    ("MY", "Malaysia", "APAC", "Asia/Kuala_Lumpur", "MYR", "en"),
    ("ID", "Indonesia", "APAC", "Asia/Jakarta", "IDR", "id"),
    ("AU", "Australia", "APAC", "Australia/Sydney", "AUD", "en"),
    ("ZA", "South Africa", "EMEA", "Africa/Johannesburg", "ZAR", "en"),
    ("MA", "Morocco", "EMEA", "Africa/Casablanca", "MAD", "fr"),
    ("SG", "Singapore", "APAC", "Asia/Singapore", "SGD", "en"),
]

FX_VS_USD: dict[str, D] = {
    "USD": D("1.000000"),
    "EUR": D("0.920000"),
    "MXN": D("17.450000"),
    "JPY": D("151.250000"),
    "INR": D("83.400000"),
    "CAD": D("1.360000"),
    "GBP": D("0.790000"),
    "CNY": D("7.220000"),
    "KRW": D("1360.000000"),
    "BRL": D("5.150000"),
    "PLN": D("3.980000"),
    "CZK": D("23.200000"),
    "CHF": D("0.880000"),
    "THB": D("36.100000"),
    "VND": D("25100.000000"),
}

UOM_LIST = [
    ("EA", "count", 0),
    ("G", "mass", 2),
    ("KG", "mass", 3),
    ("MT", "mass", 3),
    ("HR", "time", 2),
    ("MON", "time", 0),
    ("LOT", "count", 0),
    ("SET", "count", 0),
    ("BOX", "count", 0),
    ("ML", "volume", 1),
    ("LTR", "volume", 2),
]

UOM_CONVERSIONS = [
    ("MT", "KG", "1000.000000"),
    ("KG", "G", "1000.000000"),
    ("BOX", "EA", "50.000000"),
    ("SET", "EA", "4.000000"),
    ("LTR", "ML", "1000.000000"),
]


def _sub_rng(master_seed: int, label: str) -> random.Random:
    digest = hashlib.sha256(f"{master_seed}:{label}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _det_uuid(seed: int, namespace: str) -> uuid.UUID:
    h = hashlib.sha256(f"{seed}:{namespace}".encode("utf-8")).digest()
    return uuid.UUID(bytes=h[:16], version=4)


def _money(value: D, places: int = 2) -> D:
    q = D("1." + "0" * places) if places > 0 else D("1")
    return value.quantize(q, rounding=ROUND_HALF_UP)


def _weighted_choice(rng: random.Random, weights: dict[str, float]) -> str:
    keys = list(weights.keys())
    probs = [float(weights[k]) for k in keys]
    return rng.choices(keys, weights=probs, k=1)[0]


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def clear_previous_v4_run(engine: Engine, storage_root: Path) -> None:
    """Delete all previous v4 run data from PostgreSQL and storage/v4/current_run/."""
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                """
                SELECT table_schema, table_name
                FROM information_schema.tables
                WHERE table_type = 'BASE TABLE'
                  AND table_schema = ANY(:schemas)
                ORDER BY table_schema, table_name
                """
            ),
            {"schemas": list(SOURCE_SIDE_SCHEMAS)},
        ).all()
        tables = [f'"{r[0]}"."{r[1]}"' for r in rows]
        has_sim = conn.execute(
            text("SELECT to_regclass('public.v4_simulation_state') IS NOT NULL")
        ).scalar()
        if has_sim:
            tables.append('"public"."v4_simulation_state"')
        if tables:
            conn.exec_driver_sql(f"TRUNCATE TABLE {', '.join(tables)} CASCADE")

    run_dir = Path(storage_root) / "v4" / "current_run"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)


def generate_v4_dataset(
    engine: Engine,
    cfg: dict[str, Any],
    storage_root: Path,
) -> dict[str, Any]:
    """Generate a complete, connected, deterministic v4 source-side dataset."""
    validate_v4_config(cfg)
    meta = cfg["meta"]
    seed = int(meta["seed"])
    cfg_digest = config_hash(cfg)
    max_bytes = int(meta["max_storage_mb"]) * 1024 * 1024

    if meta.get("replace_previous_run", True):
        clear_previous_v4_run(engine, storage_root)

    run_dir = Path(storage_root) / "v4" / "current_run"
    docs_dir = run_dir / "documents"
    messages_dir = run_dir / "messages"
    docs_dir.mkdir(parents=True, exist_ok=True)
    messages_dir.mkdir(parents=True, exist_ok=True)
    isolated_dir = Path(storage_root) / "v4" / "isolated_fixtures"
    isolated_dir.mkdir(parents=True, exist_ok=True)

    h_start = date.fromisoformat(cfg["clock_and_horizon"]["history_start"])
    h_end = date.fromisoformat(cfg["clock_and_horizon"]["history_end"])
    snap_dt = datetime.fromisoformat(cfg["clock_and_horizon"]["snapshot_as_of"].replace("Z", "+00:00"))
    tenant_id = _det_uuid(seed, f"tenant:{meta['tenant_key']}")

    counts: dict[str, int] = {}

    def _inc(table: str, n: int = 1) -> None:
        counts[table] = counts.get(table, 0) + n

    with engine.begin() as conn:
        # 1. PLATFORM + authoritative synthetic clock
        conn.execute(
            text(
                """
                INSERT INTO platform.tenants (id, tenant_key, name, status, default_currency, default_language, hq_timezone)
                VALUES (:id, :key, :name, 'active', :ccy, :lang, :tz)
                """
            ),
            {
                "id": tenant_id,
                "key": meta["tenant_key"],
                "name": meta["enterprise_name"],
                "ccy": meta["reporting_currency"],
                "lang": meta["default_language"],
                "tz": meta["headquarters_timezone"],
            },
        )
        _inc("platform.tenants")

        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": str(tenant_id)})

        conn.execute(
            text(
                """
                INSERT INTO public.v4_simulation_state (tenant_id, current_business_time, updated_at)
                VALUES (:tid, :bt, :bt)
                ON CONFLICT (tenant_id) DO UPDATE SET current_business_time = EXCLUDED.current_business_time, updated_at = EXCLUDED.updated_at
                """
            ),
            {"tid": tenant_id, "bt": snap_dt},
        )

        for reg in cfg["enterprise_scale"]["regions"]:
            conn.execute(
                text(
                    "INSERT INTO platform.tenant_regions (id, tenant_id, region_code, purpose) VALUES (:id, :tid, :reg, 'data_processing')"
                ),
                {"id": _det_uuid(seed, f"region:{reg}"), "tid": tenant_id, "reg": reg},
            )
            _inc("platform.tenant_regions")

        for conn_key in cfg["source_systems_and_events"]["connectors"]:
            conn.execute(
                text(
                    "INSERT INTO platform.service_accounts (id, tenant_id, account_key, credential_ref, status) VALUES (:id, :tid, :ak, :cref, 'active')"
                ),
                {"id": _det_uuid(seed, f"svcacc:{conn_key}"), "tid": tenant_id, "ak": f"svc-{conn_key.lower()}", "cref": f"vault://mock/{conn_key.lower()}"},
            )
            _inc("platform.service_accounts")

        retention_policy_ids: dict[str, uuid.UUID] = {}
        for rclass, rdays, lhr in [
            ("contracts", 3650, "suspend_purge_on_dispute"),
            ("invoices", 2555, "statutory_tax_retention"),
            ("quality_records", 5475, "iatf_product_liability"),
            ("communications", 1825, "suspend_purge_on_legal_hold"),
        ]:
            rpid = _det_uuid(seed, f"retpol:{rclass}")
            retention_policy_ids[rclass] = rpid
            conn.execute(
                text(
                    "INSERT INTO platform.retention_policies (id, tenant_id, record_class, retention_days, legal_hold_rule) VALUES (:id, :tid, :rc, :rd, :lhr)"
                ),
                {"id": rpid, "tid": tenant_id, "rc": rclass, "rd": rdays, "lhr": lhr},
            )
            _inc("platform.retention_policies")

        conn.execute(
            text(
                """
                INSERT INTO platform.audit_events (id, tenant_id, actor, action, resource_type, resource_id, occurred_at, details)
                VALUES (:id, :tid, 'v4_generator', 'DATASET_INITIALIZED', 'tenant', :rid, :ts, CAST(:details AS jsonb))
                """
            ),
            {
                "id": _det_uuid(seed, "audit:init"),
                "tid": tenant_id,
                "rid": str(tenant_id),
                "ts": snap_dt,
                "details": json.dumps({"profile": meta["profile"], "seed": seed, "config_hash": cfg_digest}),
            },
        )
        _inc("platform.audit_events")

        # 2. ORGANISATION (with real 2025-2026 country holidays!)
        org_rng = _sub_rng(seed, "organisation")
        hq_org_id = _det_uuid(seed, "org:HQ")
        conn.execute(
            text(
                "INSERT INTO organisation.organisations (id, tenant_id, org_code, organisation_type, name) VALUES (:id, :tid, 'ORG-HQ', 'corporate_group', :name)"
            ),
            {"id": hq_org_id, "tid": tenant_id, "name": meta["enterprise_name"]},
        )
        _inc("organisation.organisations")

        selected_countries = COUNTRY_CATALOG[: max(1, int(cfg["enterprise_scale"]["countries_count"]))]
        geo_global_id = _det_uuid(seed, "geo:GLOBAL")
        conn.execute(
            text(
                "INSERT INTO organisation.geographies (id, tenant_id, geography_type, iso_code, name, timezone, default_currency) VALUES (:id, :tid, 'global', 'GLOBAL', 'Global', 'UTC', :ccy)"
            ),
            {"id": geo_global_id, "tid": tenant_id, "ccy": meta["reporting_currency"]},
        )
        _inc("organisation.geographies")

        country_geos: list[dict[str, Any]] = []
        region_ids: dict[str, uuid.UUID] = {}
        for code, cname, reg, tz, ccy, lang in selected_countries:
            if reg not in region_ids:
                rid = _det_uuid(seed, f"geo:region:{reg}")
                region_ids[reg] = rid
                conn.execute(
                    text(
                        "INSERT INTO organisation.geographies (id, tenant_id, parent_id, geography_type, iso_code, name, timezone) VALUES (:id, :tid, :pid, 'region', :iso, :name, 'UTC')"
                    ),
                    {"id": rid, "tid": tenant_id, "pid": geo_global_id, "iso": reg, "name": reg},
                )
                _inc("organisation.geographies")
            cid = _det_uuid(seed, f"geo:country:{code}")
            conn.execute(
                text(
                    "INSERT INTO organisation.geographies (id, tenant_id, parent_id, geography_type, iso_code, name, timezone, default_currency) VALUES (:id, :tid, :pid, 'country', :iso, :name, :tz, :ccy)"
                ),
                {"id": cid, "tid": tenant_id, "pid": region_ids[reg], "iso": code, "name": cname, "tz": tz, "ccy": ccy},
            )
            country_geos.append({"id": cid, "code": code, "name": cname, "region": reg, "tz": tz, "ccy": ccy, "lang": lang})
            _inc("organisation.geographies")

        buyer_entities: list[dict[str, Any]] = []
        bu_ids: list[uuid.UUID] = []
        cost_centres: list[uuid.UUID] = []
        n_buyer = int(cfg["enterprise_scale"]["buyer_legal_entities_count"])
        cc_min, cc_max = cfg["enterprise_scale"]["cost_centres_per_entity"]
        enabled_ccys = cfg["enterprise_scale"]["currencies_enabled"]

        for i in range(n_buyer):
            geo = country_geos[i % len(country_geos)]
            eid = _det_uuid(seed, f"buyer_le:{i}")
            ecode = f"BLE-{geo['code']}-{i+1:03d}"
            ccy = geo["ccy"] if geo["ccy"] in enabled_ccys else meta["reporting_currency"]
            conn.execute(
                text(
                    """
                    INSERT INTO organisation.legal_entities
                    (id, tenant_id, organisation_id, entity_code, legal_name, registration_country, registration_no, functional_currency, is_buyer)
                    VALUES (:id, :tid, :oid, :code, :name, :cc, :regno, :ccy, true)
                    """
                ),
                {
                    "id": eid,
                    "tid": tenant_id,
                    "oid": hq_org_id,
                    "code": ecode,
                    "name": BUYER_ENTITY_NAMES.get(geo["code"], f"Apex Automotive {geo['name']} {LOCAL_SUFFIXES.get(geo['code'], 'Corp.')}"),
                    "cc": geo["code"],
                    "regno": f"REG-{geo['code']}-{10000+i}",
                    "ccy": ccy,
                },
            )
            buyer_entities.append({"id": eid, "code": ecode, "geo": geo, "ccy": ccy})
            _inc("organisation.legal_entities")

            for j in range(org_rng.randint(cc_min, cc_max)):
                ccid = _det_uuid(seed, f"cc:{i}:{j}")
                cc_names = ["Powertrain Ops", "Stamping & Body", "Plant Maintenance", "Supply Chain & Logistics"]
                conn.execute(
                    text(
                        "INSERT INTO organisation.cost_centres (id, tenant_id, legal_entity_id, code, name, valid_from) VALUES (:id, :tid, :eid, :code, :name, :vf)"
                    ),
                    {"id": ccid, "tid": tenant_id, "eid": eid, "code": f"CC-{ecode}-{j+1:02d}", "name": f"{geo['code']} {cc_names[j % len(cc_names)]}", "vf": h_start},
                )
                cost_centres.append(ccid)
                _inc("organisation.cost_centres")

        bu_names = ["EV Powertrain Division", "Chassis & Safety", "Body-in-White", "Global Operations & IT"]
        for i in range(int(cfg["enterprise_scale"]["business_units_count"])):
            buid = _det_uuid(seed, f"bu:{i}")
            be = buyer_entities[i % len(buyer_entities)]
            conn.execute(
                text(
                    "INSERT INTO organisation.business_units (id, tenant_id, legal_entity_id, code, name) VALUES (:id, :tid, :eid, :code, :name)"
                ),
                {"id": buid, "tid": tenant_id, "eid": be["id"], "code": f"BU-{i+1:02d}", "name": bu_names[i % len(bu_names)]},
            )
            bu_ids.append(buid)
            _inc("organisation.business_units")

        sites: list[dict[str, Any]] = []
        n_sites = int(cfg["enterprise_scale"]["sites_count"])
        site_mix = cfg["enterprise_scale"]["site_type_mix"]
        for i in range(n_sites):
            be = buyer_entities[i % len(buyer_entities)]
            stype = "plant" if i < min(5, n_sites) else _weighted_choice(org_rng, site_mix)
            sid = _det_uuid(seed, f"site:{i}")
            scode = f"SITE-{be['geo']['code']}-{i+1:03d}"
            holidays = COUNTRY_HOLIDAYS.get(be["geo"]["code"], COUNTRY_HOLIDAYS["US"])
            conn.execute(
                text(
                    "INSERT INTO organisation.sites (id, tenant_id, legal_entity_id, geography_id, site_code, name, site_type, timezone) VALUES (:id, :tid, :eid, :gid, :code, :name, :stype, :tz)"
                ),
                {"id": sid, "tid": tenant_id, "eid": be["id"], "gid": be["geo"]["id"], "code": scode, "name": f"{be['geo']['name']} {stype.replace('_', ' ').title()} {i+1}", "stype": stype, "tz": be["geo"]["tz"]},
            )
            conn.execute(
                text(
                    "INSERT INTO organisation.site_calendars (id, tenant_id, site_id, calendar_code, timezone, holidays, valid_from) VALUES (:id, :tid, :sid, :ccode, :tz, CAST(:hol AS jsonb), :vf)"
                ),
                {"id": _det_uuid(seed, f"site_cal:{i}"), "tid": tenant_id, "sid": sid, "ccode": f"CAL-{be['geo']['code']}", "tz": be["geo"]["tz"], "hol": json.dumps(holidays), "vf": h_start},
            )
            sites.append({"id": sid, "code": scode, "type": stype, "be": be, "geo": be["geo"]})
            _inc("organisation.sites")
            _inc("organisation.site_calendars")

        pcat_names = [
            "Powertrain Castings", "Brake & Chassis Systems", "EV Battery Thermal", "Raw Steel & Aluminum",
            "Fasteners & Hardware", "Paint & Coatings", "Wire Harnesses & HV", "Electronics & Sensors",
            "Inbound Logistics", "Plant Maintenance & MRO", "Robotic Automation", "Tooling & Dies",
            "Enterprise IT & SaaS", "Capital Facilities", "Quality & Metrology",
        ]
        for i in range(int(cfg["enterprise_scale"]["procurement_categories_count"])):
            conn.execute(
                text(
                    "INSERT INTO organisation.procurement_categories (id, tenant_id, category_code, category_type, name) VALUES (:id, :tid, :code, :ctype, :name)"
                ),
                {"id": _det_uuid(seed, f"pcat:{i}"), "tid": tenant_id, "code": f"PCAT-{i+1:03d}", "ctype": "direct" if i < 8 else "indirect", "name": pcat_names[i % len(pcat_names)]},
            )
            _inc("organisation.procurement_categories")

        # 3. COMMERCIAL (multiple UOM conversions + 32 distinct HS codes!)
        for ucode, dim, prec in UOM_LIST:
            conn.execute(
                text(
                    "INSERT INTO commercial.units_of_measure (id, tenant_id, uom_code, dimension, precision) VALUES (:id, :tid, :u, :d, :p)"
                ),
                {"id": _det_uuid(seed, f"uom:{ucode}"), "tid": tenant_id, "u": ucode, "d": dim, "p": prec},
            )
            _inc("commercial.units_of_measure")

        if cfg["commercial_catalog"]["uom_conversions_enabled"]:
            for fu, tu, fac in UOM_CONVERSIONS:
                conn.execute(
                    text(
                        "INSERT INTO commercial.uom_conversions (id, tenant_id, from_uom, to_uom, factor, valid_from) VALUES (:id, :tid, :fu, :tu, :fac, :vf)"
                    ),
                    {"id": _det_uuid(seed, f"uom_conv:{fu}_{tu}"), "tid": tenant_id, "fu": fu, "tu": tu, "fac": D(fac), "vf": h_start},
                )
                _inc("commercial.uom_conversions")

        commodities: list[uuid.UUID] = []
        cmd_names = [
            "Cold-Rolled Steel", "Automotive Aluminum", "Copper Busbar", "Lithium Cell Hardware",
            "Hydraulic Assemblies", "Brake Friction", "Engineering Resins", "Elastomer Seals",
            "Precision Bearings", "High-Tensile Fasteners", "HV Cable Harnesses", "Optical Sensors",
            "Coatings & Primers", "Forged Axles", "Die-Cast Housings",
        ]
        for i in range(int(cfg["commercial_catalog"]["commodities_count"])):
            cid = _det_uuid(seed, f"cmd:{i}")
            conn.execute(
                text(
                    "INSERT INTO commercial.commodities (id, tenant_id, commodity_code, name, risk_class) VALUES (:id, :tid, :code, :name, :rc)"
                ),
                {"id": cid, "tid": tenant_id, "code": f"CMD-{i+1:03d}", "name": cmd_names[i % len(cmd_names)], "rc": "high" if i % 4 == 0 else "standard"},
            )
            commodities.append(cid)
            _inc("commercial.commodities")

        goods_items: list[dict[str, Any]] = []
        for i in range(int(cfg["commercial_catalog"]["goods_items_count"])):
            iid = _det_uuid(seed, f"goods:{i}")
            gdesc, guom, gmin, gmax, hs = GOODS_CATALOG[i % len(GOODS_CATALOG)]
            variant = f"Rev-{chr(65 + ((i // len(GOODS_CATALOG)) % 26))}" if i >= len(GOODS_CATALOG) else "Std"
            full_desc = f"{gdesc} ({variant})" if i >= len(GOODS_CATALOG) else gdesc
            conn.execute(
                text(
                    "INSERT INTO commercial.goods_catalog_items (id, tenant_id, item_code, description, commodity_id, base_uom, hs_code_default) VALUES (:id, :tid, :code, :desc, :cid, :uom, :hs)"
                ),
                {"id": iid, "tid": tenant_id, "code": f"PART-{i+1:05d}", "desc": full_desc, "cid": commodities[i % len(commodities)], "uom": guom, "hs": hs},
            )
            goods_items.append({"id": iid, "code": f"PART-{i+1:05d}", "desc": full_desc, "uom": guom, "min_usd": gmin, "max_usd": gmax, "hs": hs})
            _inc("commercial.goods_catalog_items")

        service_items: list[dict[str, Any]] = []
        for i in range(int(cfg["commercial_catalog"]["service_items_count"])):
            iid = _det_uuid(seed, f"svc:{i}")
            sdesc, sfam, suom, smin, smax = SERVICE_CATALOG[i % len(SERVICE_CATALOG)]
            full_sdesc = f"{sdesc} (Tier {1 + (i // len(SERVICE_CATALOG))})" if i >= len(SERVICE_CATALOG) else sdesc
            conn.execute(
                text(
                    "INSERT INTO commercial.service_catalog_items (id, tenant_id, service_code, description, service_family, unit_of_measure) VALUES (:id, :tid, :code, :desc, :fam, :uom)"
                ),
                {"id": iid, "tid": tenant_id, "code": f"SVC-{i+1:04d}", "desc": full_sdesc, "fam": sfam, "uom": suom},
            )
            service_items.append({"id": iid, "code": f"SVC-{i+1:04d}", "desc": full_sdesc, "uom": suom, "min_usd": smin, "max_usd": smax, "family": sfam})
            _inc("commercial.service_catalog_items")

        programs: list[uuid.UUID] = []
        prog_names = ["EV Sedan Platform (E1)", "Compact SUV Hybrid (H2)", "Light Commercial EV (LCV)", "Autonomous Shuttle (A4)"]
        for i in range(int(cfg["enterprise_scale"]["product_programs_count"])):
            pid = _det_uuid(seed, f"prog:{i}")
            conn.execute(
                text(
                    "INSERT INTO commercial.product_programs (id, tenant_id, program_code, name, vehicle_platform, lifecycle_stage) VALUES (:id, :tid, :code, :name, :plat, :stage)"
                ),
                {"id": pid, "tid": tenant_id, "code": f"PRG-{i+1:03d}", "name": prog_names[i % len(prog_names)], "plat": f"PLAT-{chr(65 + (i % 26))}", "stage": "production"},
            )
            programs.append(pid)
            _inc("commercial.product_programs")

        # 4. SUPPLIER NETWORK (parent_supplier_id hierarchy, revoked certs, duplicate ERP IDs!)
        sup_rng = _sub_rng(seed, "suppliers")
        sup_cats: list[uuid.UUID] = []
        for cname in ["Powertrain", "Body & Chassis", "Electronics", "Raw Materials", "Logistics", "Maintenance", "IT & SaaS", "Tooling"]:
            cid = _det_uuid(seed, f"scat:{cname}")
            conn.execute(
                text("INSERT INTO supplier.supplier_categories (id, tenant_id, category_code, category_family, name) VALUES (:id, :tid, :code, :fam, :name)"),
                {"id": cid, "tid": tenant_id, "code": f"SCAT-{cname[:4].upper()}", "fam": "direct" if cname in {"Powertrain", "Body & Chassis", "Electronics", "Raw Materials"} else "indirect", "name": cname},
            )
            sup_cats.append(cid)
            _inc("supplier.supplier_categories")

        suppliers: list[dict[str, Any]] = []
        n_sup = int(cfg["suppliers"]["supplier_groups_count"])
        le_min, le_max = cfg["suppliers"]["legal_entities_per_group"]
        ss_min, ss_max = cfg["suppliers"]["sites_per_legal_entity"]
        expired_cert_ratio = float(cfg["suppliers"]["expired_cert_ratio"])
        revoked_cert_ratio = float(cfg["suppliers"]["revoked_cert_ratio"])
        dup_erp_ratio = float(cfg["suppliers"].get("duplicate_erp_id_ratio", 0.10))
        cert_types = cfg["quality_and_warranty"]["certificate_types"]

        for i in range(n_sup):
            sid = _det_uuid(seed, f"sup:{i}")
            snum = f"SUP-{i+1:05d}"
            base_name, specialty = SUPPLIER_PROFILES[i % len(SUPPLIER_PROFILES)]
            geo0 = country_geos[i % len(country_geos)]
            suffix = LOCAL_SUFFIXES.get(geo0["code"], "Corp.")
            sname = f"{base_name} {suffix}" if i < len(SUPPLIER_PROFILES) else f"{base_name} {geo0['code']} {suffix}"
            # Guarantee realistic lifecycle mix including suspended/probation/onboarding/inactive
            if i < 8:
                status = "active"
            elif i == 45:
                status = "suspended"
            elif i == 46:
                status = "suspended"
            elif i == 47:
                status = "probation"
            elif i == 48:
                status = "onboarding"
            elif i == 49:
                status = "inactive"
            else:
                status = _weighted_choice(sup_rng, cfg["suppliers"]["lifecycle_status_mix"])

            # Real parent_supplier_id links (~10 subsidiary suppliers)
            parent_sid = suppliers[i % 5]["id"] if (10 <= i < 20 and len(suppliers) >= 5) else None
            regional_erp_prefix = {"US": "SAP-NA", "MX": "SAP-MX", "DE": "SAP-EU", "JP": "SAP-JP", "IN": "SAP-IN"}.get(geo0["code"], "SAP-GL")
            srk = f"{regional_erp_prefix}-{40100 + i}"
            conn.execute(
                text(
                    "INSERT INTO supplier.suppliers (id, tenant_id, supplier_number, legal_name, parent_supplier_id, lifecycle_status, source_system_key, source_record_key) VALUES (:id, :tid, :snum, :name, :psid, :st, 'ApexERP', :srk)"
                ),
                {"id": sid, "tid": tenant_id, "snum": snum, "name": sname, "psid": parent_sid, "st": status, "srk": srk},
            )
            _inc("supplier.suppliers")

            conn.execute(
                text(
                    "INSERT INTO supplier.supplier_status_history (id, tenant_id, supplier_id, from_status, to_status, reason, effective_at) VALUES (:id, :tid, :sid, NULL, 'active', 'Initial onboarding approved', :eff)"
                ),
                {"id": _det_uuid(seed, f"sup_hist:init:{i}"), "tid": tenant_id, "sid": sid, "eff": datetime.combine(h_start, datetime.min.time(), timezone.utc)},
            )
            _inc("supplier.supplier_status_history")
            if status != "active":
                conn.execute(
                    text(
                        "INSERT INTO supplier.supplier_status_history (id, tenant_id, supplier_id, from_status, to_status, reason, effective_at) VALUES (:id, :tid, :sid, 'active', :to, :rsn, :eff)"
                    ),
                    {
                        "id": _det_uuid(seed, f"sup_hist:chg:{i}"),
                        "tid": tenant_id,
                        "sid": sid,
                        "to": status,
                        "rsn": "Quality containment / cert suspension" if status in {"suspended", "probation"} else "Supplier lifecycle review",
                        "eff": snap_dt - timedelta(days=sup_rng.randint(15, 90)),
                    },
                )
                _inc("supplier.supplier_status_history")

            cat_id = sup_cats[i % len(sup_cats)]
            conn.execute(
                text(
                    "INSERT INTO supplier.supplier_category_assignments (id, tenant_id, supplier_id, category_id, valid_from, valid_to) VALUES (:id, :tid, :sid, :cid, :vf, NULL)"
                ),
                {"id": _det_uuid(seed, f"sup_cat:{i}"), "tid": tenant_id, "sid": sid, "cid": cat_id, "vf": h_start},
            )
            _inc("supplier.supplier_category_assignments")

            s_les: list[dict[str, Any]] = []
            s_sites: list[dict[str, Any]] = []
            for j in range(sup_rng.randint(le_min, le_max)):
                geo = country_geos[(i + j) % len(country_geos)]
                sle_id = _det_uuid(seed, f"sup_le:{i}:{j}")
                ccy = geo["ccy"] if geo["ccy"] in enabled_ccys else meta["reporting_currency"]
                tax_prefix = SUPPLIER_TAX_ID_PREFIX.get(geo["code"], "TAX")
                dup_suffix = "-DUP" if (j > 0 and sup_rng.random() < dup_erp_ratio) else ""
                conn.execute(
                    text(
                        "INSERT INTO supplier.supplier_legal_entities (id, tenant_id, supplier_id, entity_code, legal_name, country_code, registration_id, tax_id_token, source_system_key, source_record_key) VALUES (:id, :tid, :sid, :code, :name, :cc, :reg, :tax, 'ApexERP', :srk)"
                    ),
                    {
                        "id": sle_id,
                        "tid": tenant_id,
                        "sid": sid,
                        "code": f"SLE-{i+1:05d}-{j+1}",
                        "name": f"{sname} ({geo['code']})",
                        "cc": geo["code"],
                        "reg": f"CRN-{geo['code']}-{20000 + i*10 + j}",
                        "tax": f"{tax_prefix}-{geo['code']}-{55000 + i*10 + j}",
                        "srk": f"VLE-{geo['code']}-{i:03d}{j}{dup_suffix}",
                    },
                )
                conn.execute(
                    text(
                        "INSERT INTO supplier.supplier_financial_profiles (id, tenant_id, supplier_legal_entity_id, currency, payment_terms_ref) VALUES (:id, :tid, :sle, :ccy, :pt)"
                    ),
                    {"id": _det_uuid(seed, f"sup_fin:{i}:{j}"), "tid": tenant_id, "sle": sle_id, "ccy": ccy, "pt": sup_rng.choice(["NET30", "NET45", "NET60"])},
                )
                s_les.append({"id": sle_id, "geo": geo, "ccy": ccy, "tax_id": f"{tax_prefix}-{geo['code']}-{55000 + i*10 + j}"})
                _inc("supplier.supplier_legal_entities")
                _inc("supplier.supplier_financial_profiles")

                for k in range(sup_rng.randint(ss_min, ss_max)):
                    ss_id = _det_uuid(seed, f"sup_site:{i}:{j}:{k}")
                    conn.execute(
                        text(
                            "INSERT INTO supplier.supplier_sites (id, tenant_id, supplier_legal_entity_id, site_code, name, site_type, geography_id, timezone) VALUES (:id, :tid, :sle, :code, :name, 'manufacturing', :gid, :tz)"
                        ),
                        {"id": ss_id, "tid": tenant_id, "sle": sle_id, "code": f"SS-{i+1:05d}-{j+1}-{k+1}", "name": f"{sname} Plant {j+1}-{k+1}", "gid": geo["id"], "tz": geo["tz"]},
                    )
                    s_sites.append({"id": ss_id, "geo": geo})
                    _inc("supplier.supplier_sites")

                    r_cert = sup_rng.random()
                    if (i == 18 and j == 0 and k == 0) or (i == 45 and j == 0 and k == 0) or r_cert < revoked_cert_ratio:
                        c_st, c_vt = "revoked", date(2026, 4, 15)
                    elif (i == 1 and j == 0 and k == 0) or r_cert < (revoked_cert_ratio + expired_cert_ratio):
                        c_st, c_vt = "expired", date(2025, 11, 30)
                    else:
                        c_st, c_vt = "active", h_end + timedelta(days=365)
                    conn.execute(
                        text(
                            "INSERT INTO supplier.supplier_certifications (id, tenant_id, supplier_id, supplier_site_id, certification_type, certificate_no, issuer, status, valid_from, valid_to) VALUES (:id, :tid, :sid, :ssid, :ctype, :cno, :iss, :st, :vf, :vt)"
                        ),
                        {
                            "id": _det_uuid(seed, f"cert:{i}:{j}:{k}"),
                            "tid": tenant_id,
                            "sid": sid,
                            "ssid": ss_id,
                            "ctype": cert_types[(i + j + k) % len(cert_types)],
                            "cno": f"CERT-{geo['code']}-{i+1:04d}-{j}{k}",
                            "iss": sup_rng.choice(["TUV Rheinland", "SGS Automotive", "DNV", "Bureau Veritas"]),
                            "st": c_st,
                            "vf": h_start - timedelta(days=365),
                            "vt": c_vt,
                        },
                    )
                    _inc("supplier.supplier_certifications")

            fn = f"{FIRST_NAMES[i % len(FIRST_NAMES)]} {LAST_NAMES[(i * 3) % len(LAST_NAMES)]}"
            conn.execute(
                text(
                    "INSERT INTO supplier.supplier_contacts (id, tenant_id, supplier_id, contact_role, full_name, email) VALUES (:id, :tid, :sid, 'account_manager', :fn, :em)"
                ),
                {"id": _det_uuid(seed, f"scontact:{i}"), "tid": tenant_id, "sid": sid, "fn": fn, "em": f"account.{snum.lower()}@vendor.example"},
            )
            _inc("supplier.supplier_contacts")

            be0 = buyer_entities[i % len(buyer_entities)]
            conn.execute(
                text(
                    "INSERT INTO supplier.supplier_buyer_relationships (id, tenant_id, supplier_id, buyer_legal_entity_id, business_unit_id, valid_from) VALUES (:id, :tid, :sid, :bid, :buid, :vf)"
                ),
                {"id": _det_uuid(seed, f"sbr:{i}"), "tid": tenant_id, "sid": sid, "bid": be0["id"], "buid": bu_ids[i % len(bu_ids)], "vf": h_start},
            )
            _inc("supplier.supplier_buyer_relationships")

            suppliers.append({"id": sid, "num": snum, "name": sname, "specialty": specialty, "status": status, "les": s_les, "sites": s_sites, "buyer": be0})

        # Populate explicit supplier_relationships matching parent_supplier_id + subcontractor tiers
        for i in range(10, min(20, len(suppliers))):
            conn.execute(
                text(
                    "INSERT INTO supplier.supplier_relationships (id, tenant_id, from_supplier_id, to_supplier_id, relationship_type, valid_from) VALUES (:id, :tid, :p, :c, 'parent_subsidiary', :vf)"
                ),
                {"id": _det_uuid(seed, f"rel:ps:{i}"), "tid": tenant_id, "p": suppliers[i % 5]["id"], "c": suppliers[i]["id"], "vf": h_start},
            )
            _inc("supplier.supplier_relationships")
        for i in range(20, min(26, len(suppliers))):
            conn.execute(
                text(
                    "INSERT INTO supplier.supplier_relationships (id, tenant_id, from_supplier_id, to_supplier_id, relationship_type, valid_from) VALUES (:id, :tid, :p, :c, 'subcontractor', :vf)"
                ),
                {"id": _det_uuid(seed, f"rel:sub:{i}"), "tid": tenant_id, "p": suppliers[i % 6]["id"], "c": suppliers[i]["id"], "vf": h_start},
            )
            _inc("supplier.supplier_relationships")

        # 5. EXTERNAL FEEDS
        # 5a. FX (2-year horizon, distinct ECB_REF vs FED_H10 spreads, SPOT + AVG_MONTHLY, republished v2!)
        fx_rng = _sub_rng(seed, "fx_rates")
        fx_ids: dict[tuple[str, str, str], uuid.UUID] = {}
        providers = cfg["finance_fx_and_recovery"]["fx_providers"]
        rate_types = cfg["finance_fx_and_recovery"]["fx_rate_types"]
        repub_ratio = float(cfg["finance_fx_and_recovery"].get("fx_republished_correction_ratio", 0.05))
        fx_provider_spread = {"ECB_REF": D("1.0000"), "FED_H10": D("1.0028")}

        # Monthly AVG_MONTHLY across 2025-01..2026-12 (24 months) + biweekly SPOT
        cur_m = date(h_start.year, h_start.month, 1)
        m_idx = 0
        while cur_m <= h_end:
            for prov in providers:
                spread = fx_provider_spread.get(prov, D("1.0015"))
                for ccy in enabled_ccys:
                    if ccy == "USD":
                        continue
                    base_r = FX_VS_USD.get(ccy, D("1.000000"))
                    wave = D(str(round(1.0 + 0.025 * math.sin(m_idx * 0.55 + hash(ccy) % 7), 6)))
                    if "AVG_MONTHLY" in rate_types:
                        avg_rate = (base_r * wave * spread).quantize(D("0.000001"), rounding=ROUND_HALF_UP)
                        fx_id = _det_uuid(seed, f"fx:{prov}:AVG:{ccy}:{cur_m.isoformat()}")
                        pub_ts = datetime.combine(cur_m, datetime.min.time(), timezone.utc) + timedelta(hours=17)
                        conn.execute(
                            text(
                                "INSERT INTO finance.fx_rate_sets (id, tenant_id, provider, rate_type, base_currency, quote_currency, fixing_date, version_no, rate, published_at) VALUES (:id, :tid, :prov, 'AVG_MONTHLY', 'USD', :qc, :fd, 1, :rate, :pub)"
                            ),
                            {"id": fx_id, "tid": tenant_id, "prov": prov, "qc": ccy, "fd": cur_m, "rate": avg_rate, "pub": pub_ts},
                        )
                        fx_ids[(prov, "AVG_MONTHLY", ccy)] = fx_id
                        _inc("finance.fx_rate_sets")
                    if "SPOT" in rate_types:
                        for day_off in (1, 15):
                            s_dt = date(cur_m.year, cur_m.month, day_off)
                            if s_dt > h_end:
                                continue
                            jitter = D(str(round(fx_rng.uniform(0.992, 1.008), 6)))
                            spot_rate = (base_r * wave * spread * jitter).quantize(D("0.000001"), rounding=ROUND_HALF_UP)
                            s_id = _det_uuid(seed, f"fx:{prov}:SPOT:{ccy}:{s_dt.isoformat()}")
                            pub_ts = datetime.combine(s_dt, datetime.min.time(), timezone.utc) + timedelta(hours=16)
                            conn.execute(
                                text(
                                    "INSERT INTO finance.fx_rate_sets (id, tenant_id, provider, rate_type, base_currency, quote_currency, fixing_date, version_no, rate, published_at) VALUES (:id, :tid, :prov, 'SPOT', 'USD', :qc, :fd, 1, :rate, :pub)"
                                ),
                                {"id": s_id, "tid": tenant_id, "prov": prov, "qc": ccy, "fd": s_dt, "rate": spot_rate, "pub": pub_ts},
                            )
                            fx_ids[(prov, "SPOT", ccy)] = s_id
                            _inc("finance.fx_rate_sets")
                            if (prov == providers[0] and ccy == "EUR" and s_dt == date(2026, 3, 15)) or fx_rng.random() < repub_ratio * 0.4:
                                corr_rate = (spot_rate * D("1.0045")).quantize(D("0.000001"), rounding=ROUND_HALF_UP)
                                conn.execute(
                                    text(
                                        "INSERT INTO finance.fx_rate_sets (id, tenant_id, provider, rate_type, base_currency, quote_currency, fixing_date, version_no, rate, published_at) VALUES (:id, :tid, :prov, 'SPOT', 'USD', :qc, :fd, 2, :rate, :pub)"
                                    ),
                                    {"id": _det_uuid(seed, f"fx:{prov}:SPOT:{ccy}:{s_dt.isoformat()}:v2"), "tid": tenant_id, "prov": prov, "qc": ccy, "fd": s_dt, "rate": corr_rate, "pub": pub_ts + timedelta(hours=17)},
                                )
                                _inc("finance.fx_rate_sets")
            next_m = cur_m.month + 1
            cur_m = date(cur_m.year + (1 if next_m > 12 else 0), 1 if next_m > 12 else next_m, 1)
            m_idx += 1

        # 5b. Trade rule sources, 32 HS classifications, and 24+ tariff measures (USMCA, MFN, SECTION_301)
        trade_sources: dict[str, uuid.UUID] = {}
        for src_name, jur, ver in [
            ("USITC HTS", "US", "2026.1"),
            ("EU TARIC", "DE", "2026.1"),
            ("SAT LIGIE", "MX", "2026.1"),
            ("JP Customs Tariff", "JP", "2026.1"),
            ("CBIC India Tariff", "IN", "2026.1"),
        ]:
            tsid = _det_uuid(seed, f"trade:src:{jur}")
            trade_sources[jur] = tsid
            conn.execute(
                text(
                    "INSERT INTO trade.trade_rule_sources (id, tenant_id, source_name, jurisdiction, version, published_at, valid_from) VALUES (:id, :tid, :sn, :jur, :ver, '2026-01-01T00:00:00Z', '2026-01-01')"
                ),
                {"id": tsid, "tid": tenant_id, "sn": src_name, "jur": jur, "ver": ver},
            )
            _inc("trade.trade_rule_sources")

        hs_cls_ids: list[uuid.UUID] = []
        seen_hs: set[str] = set()
        for gdesc, _guom, _gmin, _gmax, hs in GOODS_CATALOG:
            if hs in seen_hs:
                continue
            seen_hs.add(hs)
            tcid = _det_uuid(seed, f"trade:cls:{hs}")
            hs_cls_ids.append(tcid)
            conn.execute(
                text(
                    "INSERT INTO trade.trade_classifications (id, tenant_id, code_system, code, jurisdiction, description, valid_from) VALUES (:id, :tid, 'HTS_US', :hs, 'US', :desc, '2025-01-01')"
                ),
                {"id": tcid, "tid": tenant_id, "hs": hs, "desc": gdesc},
            )
            _inc("trade.trade_classifications")

        target_tm_count = max(24, int(cfg["trade_and_tariffs"].get("tariff_measure_count", 20)))
        tariff_routes = [
            ("US", "MX", "US", D("0.000000"), date(2025, 1, 1), None),       # USMCA preferential 0%
            ("US", "CA", "US", D("0.000000"), date(2025, 1, 1), None),       # USMCA preferential 0%
            ("US", "DE", "US", D("0.025000"), date(2025, 1, 1), None),       # MFN 2.5%
            ("US", "JP", "US", D("0.025000"), date(2025, 1, 1), None),       # MFN 2.5%
            ("US", "CN", "US", D("0.250000"), date(2025, 1, 1), None),       # Section 301 additional 25%
            ("DE", "US", "DE", D("0.035000"), date(2025, 1, 1), None),       # EU MFN
            ("DE", "JP", "DE", D("0.000000"), date(2025, 1, 1), None),       # EU-Japan EPA
            ("MX", "US", "MX", D("0.000000"), date(2025, 1, 1), None),       # USMCA
            ("JP", "DE", "JP", D("0.000000"), date(2025, 1, 1), None),       # EU-Japan EPA
            ("IN", "DE", "IN", D("0.065000"), date(2025, 1, 1), None),       # India BCD
            ("IN", "JP", "IN", D("0.050000"), date(2025, 1, 1), None),       # India-JP CEPA
            ("US", "IN", "US", D("0.045000"), date(2025, 1, 1), None),       # MFN
        ]
        tariff_measure_ids: list[dict[str, Any]] = []
        for tm_i in range(target_tm_count):
            jur, orig, dest, drate, vf, vt = tariff_routes[tm_i % len(tariff_routes)]
            cls_id = hs_cls_ids[tm_i % len(hs_cls_ids)]
            tmid = _det_uuid(seed, f"trade:tm:{tm_i}")
            conn.execute(
                text(
                    "INSERT INTO trade.tariff_measures (id, tenant_id, jurisdiction, classification_id, rule_source_id, origin_country, destination_country, duty_rate, valid_from, valid_to) VALUES (:id, :tid, :jur, :tc, :trs, :orig, :dest, :rate, :vf, :vt)"
                ),
                {"id": tmid, "tid": tenant_id, "jur": jur, "tc": cls_id, "trs": trade_sources.get(jur, trade_sources["US"]), "orig": orig, "dest": dest, "rate": drate, "vf": vf, "vt": vt},
            )
            tariff_measure_ids.append({"id": tmid, "jurisdiction": jur, "origin": orig, "dest": dest, "duty_rate": drate})
            _inc("trade.tariff_measures")

        # 5c. Sanctions screening sources (OFAC_SDN + EU_CONSOL)
        screening_source_ids: list[uuid.UUID] = []
        for prov, jur in [("OFAC_SDN", "US"), ("EU_CONSOL", "EU")]:
            sc_id = _det_uuid(seed, f"risk:src:{prov}")
            screening_source_ids.append(sc_id)
            conn.execute(
                text(
                    "INSERT INTO risk.screening_sources (id, tenant_id, provider, list_type, jurisdiction, version, published_at) VALUES (:id, :tid, :p, 'sanctions', :j, '2026-06-25', '2026-06-25T12:00:00Z')"
                ),
                {"id": sc_id, "tid": tenant_id, "p": prov, "j": jur},
            )
            _inc("risk.screening_sources")

        # 6. MAINTENANCE ASSETS, FUNCTIONAL LOCATIONS & PM PLANS (4-10 assets per plant!)
        eam_rng = _sub_rng(seed, "maintenance_assets")
        a_min, a_max = cfg["maintenance_and_eam"].get("assets_per_plant", [4, 10])
        p_min, p_max = cfg["maintenance_and_eam"].get("pm_plans_per_asset", [1, 2])
        plant_sites = [s for s in sites if s["type"] == "plant"] or sites[:3]
        assets: list[dict[str, Any]] = []
        asset_seq = 0
        for ps_idx, ps in enumerate(plant_sites):
            fl_id = _det_uuid(seed, f"fl:{ps_idx}")
            conn.execute(
                text(
                    "INSERT INTO maintenance.functional_locations (id, tenant_id, site_id, location_code, name) VALUES (:id, :tid, :sid, :lc, :nm)"
                ),
                {"id": fl_id, "tid": tenant_id, "sid": ps["id"], "lc": f"FL-{ps['code']}-L1", "nm": f"{ps['geo']['name']} Main Production Line"},
            )
            _inc("maintenance.functional_locations")
            n_assets = eam_rng.randint(int(a_min), int(a_max))
            for ai in range(n_assets):
                asset_seq += 1
                acls, _aname, acrit, atasks = ASSET_TEMPLATES[(asset_seq - 1) % len(ASSET_TEMPLATES)]
                aid = _det_uuid(seed, f"asset:{asset_seq}")
                conn.execute(
                    text(
                        "INSERT INTO maintenance.assets (id, tenant_id, asset_tag, site_id, functional_location_id, asset_class, criticality) VALUES (:id, :tid, :tag, :sid, :fl, :cls, :crit)"
                    ),
                    {"id": aid, "tid": tenant_id, "tag": f"AST-{ps['code']}-{ai+1:02d}", "sid": ps["id"], "fl": fl_id, "cls": acls, "crit": acrit},
                )
                _inc("maintenance.assets")
                task_ids: list[uuid.UUID] = []
                n_plans = eam_rng.randint(int(p_min), int(p_max))
                for pi in range(n_plans):
                    mp_id = _det_uuid(seed, f"mp:{asset_seq}:{pi}")
                    freq = "monthly" if pi == 0 else "quarterly"
                    conn.execute(
                        text(
                            "INSERT INTO maintenance.maintenance_plans (id, tenant_id, asset_id, plan_code, plan_type, frequency, valid_from) VALUES (:id, :tid, :aid, :code, 'preventive', :freq, :vf)"
                        ),
                        {"id": mp_id, "tid": tenant_id, "aid": aid, "code": f"PM-{ps['code']}-{ai+1:02d}-{pi+1}", "freq": freq, "vf": h_start},
                    )
                    _inc("maintenance.maintenance_plans")
                    for ti, tdesc in enumerate(atasks):
                        t_id = _det_uuid(seed, f"mptask:{asset_seq}:{pi}:{ti}")
                        conn.execute(
                            text(
                                "INSERT INTO maintenance.maintenance_plan_tasks (id, tenant_id, maintenance_plan_id, task_code, task_description, mandatory) VALUES (:id, :tid, :mp, :tc, :td, true)"
                            ),
                            {"id": t_id, "tid": tenant_id, "mp": mp_id, "tc": f"T-{ti+1:02d}", "td": tdesc},
                        )
                        if pi == 0:
                            task_ids.append(t_id)
                        _inc("maintenance.maintenance_plan_tasks")
                assets.append({"id": aid, "site_id": ps["id"], "country_code": ps["geo"]["code"], "task_ids": task_ids})

        # 7. CONTRACTS, AMENDMENTS, DoA, MULTI-FORMAT DOCS
        expected_outcomes: dict[str, Any] = {
            "notice": "ISOLATED_TEST_FIXTURE_ONLY_NEVER_EXPOSE_VIA_SOURCE_API",
            "profile": meta["profile"],
            "seed": seed,
            "config_hash": cfg_digest,
            "scenarios": {},
        }

        primary_bundles, all_bundles = generate_contracts_and_documents(
            conn,
            seed=seed,
            tenant_id=tenant_id,
            cfg=cfg,
            h_start=h_start,
            h_end=h_end,
            docs_dir=docs_dir,
            run_dir=run_dir,
            max_bytes=max_bytes,
            fx_vs_usd=FX_VS_USD,
            suppliers=suppliers,
            buyer_entities=buyer_entities,
            bu_ids=bu_ids,
            sites=sites,
            goods_items=goods_items,
            service_items=service_items,
            programs=programs,
            retention_policy_ids=retention_policy_ids,
            inc=_inc,
            expected_outcomes=expected_outcomes,
        )

        # 2 active legal holds linked to first disputed/primary contracts
        for lh_i in range(min(2, len(primary_bundles))):
            conn.execute(
                text(
                    "INSERT INTO platform.legal_holds (id, tenant_id, scope_type, scope_id, reason, valid_from) VALUES (:id, :tid, 'contract', :sid, :rsn, :vf)"
                ),
                {
                    "id": _det_uuid(seed, f"lhold:{lh_i}"),
                    "tid": tenant_id,
                    "sid": primary_bundles[lh_i]["con_id"],
                    "rsn": "Active commercial pricing dispute — preserve all invoices & correspondence" if lh_i == 0 else "Ongoing supplier quality claim preservation",
                    "vf": snap_dt - timedelta(days=30),
                },
            )
            _inc("platform.legal_holds")

        # 8. PROCUREMENT, STRICT GOODS vs SERVICE SPLIT, INVOICES, TAX, FX, PAYMENTS
        tx_rng = _sub_rng(seed, "transactions_v4_flow")
        p_cfg = cfg["procurement_and_fulfillment"]
        f_cfg = cfg["finance_fx_and_recovery"]

        po_lines_min, po_lines_max = p_cfg.get("po_lines_per_po", [1, 3])
        split_ratio = float(p_cfg.get("split_delivery_ratio", 0.25))
        short_ratio = float(p_cfg.get("short_delivery_ratio", 0.10))
        late_ratio = float(p_cfg.get("late_delivery_ratio", 0.12))
        late_min, late_max = p_cfg.get("late_delivery_days_range", [3, 21])
        rej_ratio = float(p_cfg.get("rejection_return_ratio", 0.06))
        chg_ratio = float(p_cfg.get("po_change_order_ratio", 0.15))
        sla_breach_ratio = float(p_cfg.get("service_entry_sla_breach_ratio", 0.10))
        stale_ratio = float(f_cfg.get("stale_price_invoice_ratio", 0.12))
        overbill_ratio = float(f_cfg.get("overbilled_qty_invoice_ratio", 0.10))
        dup_inv_ratio = float(f_cfg.get("duplicate_invoice_ratio", 0.02))
        hold_ratio = float(f_cfg.get("invoice_hold_ratio", 0.06))
        fx_mismatch_ratio = float(f_cfg.get("fx_mismatch_ratio", 0.15))

        inv_status_choices = ["paid", "paid", "paid", "paid", "approved", "posted", "partially_paid", "on_hold", "disputed"]
        po_seq = 0
        gr_seq = 0
        se_seq = 0
        inv_seq = 0
        pay_seq = 0
        pr_seq = 0
        inv_pdfs_created = 0
        max_inv_pdfs = 12
        late_sites_logged: list[str] = []

        # Activate ~85% of contracts across ALL 7 families (only active suppliers receive routine POs!)
        pos_min, pos_max = p_cfg.get("pos_per_contract_per_year", [1, 3])
        eligible_bundles = [b for b in all_bundles if b["sup"].get("status") == "active"]
        for b_idx, b in enumerate(eligible_bundles):
            if b["c_idx"] > 0 and tx_rng.random() > 0.82:
                continue
            n_pos = tx_rng.randint(int(pos_min), int(pos_max))
            for po_local in range(n_pos):
                if b["c_idx"] == 0 and po_local == 0 and b["s_idx"] in {0, 1, 2}:
                    n_pos_override = True
                else:
                    n_pos_override = False
                po_seq += 1
                be = b["be"]
                sle = b["sle"]
                sup = b["sup"]
                ccy = b["ccy"]
                net_days = int(b["net_days"])
                lead_days = int(b["lead_days"])
                is_service = bool(b["is_service_family"])
                target_site = b["covered_sites"][po_local % len(b["covered_sites"])]
                order_date = date(2025, 4, 15) + timedelta(days=tx_rng.randint(0, 385))
                if b["s_idx"] == 0 and b["c_idx"] == 0 and po_local == 0:
                    order_date = date(2026, 2, 20)  # After AMD-001 effective 2026-02-15!
                if order_date > snap_dt.date() - timedelta(days=25):
                    order_date = snap_dt.date() - timedelta(days=tx_rng.randint(25, 90))

                pr_seq += 1
                conn.execute(
                    text(
                        "INSERT INTO procurement.purchase_requisitions (id, tenant_id, pr_number, buyer_entity_id, requester_scope, currency, status, source_system_key, source_record_key) VALUES (:id, :tid, :pno, :be, 'plant_ops', :ccy, 'approved', 'ApexERP', :srk)"
                    ),
                    {"id": _det_uuid(seed, f"pr:{pr_seq}"), "tid": tenant_id, "pno": f"PR-{be['geo']['code']}-{pr_seq:05d}", "be": be["id"], "ccy": ccy, "srk": f"ERP-PR-{pr_seq:06d}"},
                )
                _inc("procurement.purchase_requisitions")

                po_id = _det_uuid(seed, f"po:{po_seq}")
                po_no = f"PO-{be['geo']['code']}-{po_seq:06d}"
                po_srk = f"ERP-PO-{po_seq:06d}"
                is_late = (po_seq in {4, 5, 6}) or (tx_rng.random() < late_ratio)
                po_status = "partially_received" if (not is_service and tx_rng.random() < 0.14) else tx_rng.choice(["received", "closed", "received"])

                conn.execute(
                    text(
                        "INSERT INTO procurement.purchase_orders (id, tenant_id, po_number, contract_id, buyer_entity_id, supplier_legal_entity_id, currency, order_date, status, source_system_key, source_record_key) VALUES (:id, :tid, :pno, :cid, :be, :sle, :ccy, :odt, :st, 'ApexERP', :srk)"
                    ),
                    {"id": po_id, "tid": tenant_id, "pno": po_no, "cid": b["con_id"], "be": be["id"], "sle": sle["id"], "ccy": ccy, "odt": order_date, "st": po_status, "srk": po_srk},
                )
                _inc("procurement.purchase_orders")

                if tx_rng.random() < chg_ratio:
                    conn.execute(
                        text(
                            "INSERT INTO procurement.purchase_order_change_orders (id, tenant_id, purchase_order_id, revision, change_type, approval_status, effective_at) VALUES (:id, :tid, :po, 1, :ct, 'approved', :at)"
                        ),
                        {"id": _det_uuid(seed, f"poco:{po_seq}"), "tid": tenant_id, "po": po_id, "ct": tx_rng.choice(["qty_adjustment", "schedule_update"]), "at": datetime.combine(order_date + timedelta(days=3), datetime.min.time(), timezone.utc)},
                    )
                    _inc("procurement.purchase_order_change_orders")

                # Multi-line POs (1-3 lines from contract)
                n_pols = min(len(b["lines"]), tx_rng.randint(int(po_lines_min), int(po_lines_max)))
                if n_pos_override:
                    n_pols = min(len(b["lines"]), 2)
                po_line_infos: list[dict[str, Any]] = []
                last_receipt_ref = ""
                latest_recv_dt = order_date + timedelta(days=lead_days)

                for pli in range(n_pols):
                    cline = b["lines"][pli]
                    pol_id = _det_uuid(seed, f"pol:{po_seq}:{pli}")
                    uom = cline["uom"]
                    qty = D(tx_rng.choice(UOM_QUANTITIES.get(uom, ["120", "240"]))).quantize(D("0.0001"))
                    if b["s_idx"] == 2 and b["c_idx"] == 0 and po_local == 0 and pli == 0:
                        qty = D("120.0000")
                    up = b["first_unit_price"] if (pli == 0) else cline["unit_price"]
                    ltot = _money(qty * up, 2)
                    conn.execute(
                        text(
                            "INSERT INTO procurement.purchase_order_lines (id, tenant_id, purchase_order_id, contract_line_id, line_no, line_type, goods_item_id, service_item_id, description, quantity, uom_code, unit_price, line_total) VALUES (:id, :tid, :po, :cl, :lno, :lt, :gid, :svid, :desc, :qty, :uom, :up, :tot)"
                        ),
                        {"id": pol_id, "tid": tenant_id, "po": po_id, "cl": cline["id"], "lno": pli + 1, "lt": cline["line_type"], "gid": cline["goods_item_id"], "svid": cline["service_item_id"], "desc": cline["description"], "qty": qty, "uom": uom, "up": up, "tot": ltot},
                    )
                    _inc("procurement.purchase_order_lines")

                    due_dt = order_date + timedelta(days=lead_days)
                    sched_id = _det_uuid(seed, f"posch:{po_seq}:{pli}")
                    conn.execute(
                        text(
                            "INSERT INTO procurement.purchase_order_schedules (id, tenant_id, po_line_id, schedule_no, site_id, due_date, quantity) VALUES (:id, :tid, :pol, 1, :sid, :ddt, :qty)"
                        ),
                        {"id": sched_id, "tid": tenant_id, "pol": pol_id, "sid": target_site["id"], "ddt": due_dt, "qty": qty},
                    )
                    _inc("procurement.purchase_order_schedules")

                    late_days = tx_rng.randint(int(late_min), int(late_max)) if is_late else tx_rng.randint(-1, 2)
                    actual_dt = due_dt + timedelta(days=late_days)
                    if actual_dt > snap_dt.date():
                        actual_dt = snap_dt.date() - timedelta(days=1)
                    if actual_dt > latest_recv_dt:
                        latest_recv_dt = actual_dt

                    accepted_total = qty
                    received_total = qty
                    rejected_total = D("0.0000")

                    if not is_service:
                        # PHYSICAL GOODS ONLY -> goods_receipts (split delivery support!)
                        is_split = (tx_rng.random() < split_ratio) and qty >= D("40")
                        if is_split:
                            part1 = _money(qty * D("0.55"), 0).quantize(D("0.0001"))
                            part2 = qty - part1
                            chunks = [(part1, actual_dt), (part2, min(snap_dt.date() - timedelta(days=1), actual_dt + timedelta(days=4)))]
                        else:
                            chunks = [(qty, actual_dt)]
                        if b["s_idx"] == 2 and b["c_idx"] == 0 and po_local == 0 and pli == 0:
                            chunks = [(qty, actual_dt)]

                        received_total = D("0.0000")
                        accepted_total = D("0.0000")
                        rejected_total = D("0.0000")
                        for ch_i, (ch_qty, ch_dt) in enumerate(chunks):
                            is_short = (ch_i == len(chunks) - 1) and (tx_rng.random() < short_ratio) and ch_qty > D("10")
                            rec_q = (ch_qty - D("4.0000")) if is_short else ch_qty
                            if b["s_idx"] == 2 and b["c_idx"] == 0 and po_local == 0 and pli == 0:
                                rej_q = D("8.0000")
                            elif tx_rng.random() < rej_ratio and rec_q >= D("20"):
                                rej_q = _money(rec_q * D("0.06"), 0).quantize(D("0.0001"))
                            else:
                                rej_q = D("0.0000")
                            acc_q = rec_q - rej_q
                            gr_seq += 1
                            gr_id = _det_uuid(seed, f"gr:{gr_seq}")
                            gr_no = f"GRN-{be['geo']['code']}-{gr_seq:06d}"
                            last_receipt_ref = gr_no
                            grl_id = _det_uuid(seed, f"grl:{gr_seq}")
                            conn.execute(
                                text(
                                    "INSERT INTO procurement.goods_receipts (id, tenant_id, purchase_order_id, receiving_site_id, receipt_no, received_at, status, source_system_key, source_record_key) VALUES (:id, :tid, :po, :sid, :rno, :rat, 'posted', 'ApexERP', :srk)"
                                ),
                                {"id": gr_id, "tid": tenant_id, "po": po_id, "sid": target_site["id"], "rno": gr_no, "rat": datetime.combine(ch_dt, datetime.min.time(), timezone.utc) + timedelta(hours=10), "srk": f"WMS-GRN-{gr_seq:06d}"},
                            )
                            conn.execute(
                                text(
                                    "INSERT INTO procurement.goods_receipt_lines (id, tenant_id, goods_receipt_id, po_line_id, quantity_received, quantity_accepted, quantity_rejected) VALUES (:id, :tid, :gr, :pol, :qr, :qa, :qj)"
                                ),
                                {"id": grl_id, "tid": tenant_id, "gr": gr_id, "pol": pol_id, "qr": rec_q, "qa": acc_q, "qj": rej_q},
                            )
                            _inc("procurement.goods_receipts")
                            _inc("procurement.goods_receipt_lines")
                            received_total += rec_q
                            accepted_total += acc_q
                            rejected_total += rej_q

                            if rej_q > 0:
                                conn.execute(
                                    text(
                                        "INSERT INTO procurement.returns_and_rejections (id, tenant_id, receipt_line_id, quantity, reason, disposition, source_ref) VALUES (:id, :tid, :grl, :q, 'Dimensional / surface defect', 'return_to_vendor', :sr)"
                                    ),
                                    {"id": _det_uuid(seed, f"rtv:{gr_seq}"), "tid": tenant_id, "grl": grl_id, "q": rej_q, "sr": f"RTV-{gr_seq:05d}"},
                                )
                                _inc("procurement.returns_and_rejections")

                        # Delivery tracking events (ASN -> delayed / delivered)
                        conn.execute(
                            text(
                                "INSERT INTO procurement.delivery_events (id, tenant_id, po_schedule_id, event_type, occurred_at, quantity, location) VALUES (:id, :tid, :sch, 'asn_created', :ts, :qty, :loc)"
                            ),
                            {"id": _det_uuid(seed, f"delev:asn:{po_seq}:{pli}"), "tid": tenant_id, "sch": sched_id, "ts": datetime.combine(max(order_date, due_dt - timedelta(days=2)), datetime.min.time(), timezone.utc), "qty": qty, "loc": sle["geo"]["code"]},
                        )
                        conn.execute(
                            text(
                                "INSERT INTO procurement.delivery_events (id, tenant_id, po_schedule_id, event_type, occurred_at, quantity, location) VALUES (:id, :tid, :sch, :et, :ts, :qty, :loc)"
                            ),
                            {"id": _det_uuid(seed, f"delev:end:{po_seq}:{pli}"), "tid": tenant_id, "sch": sched_id, "et": "delayed" if is_late else "delivered", "ts": datetime.combine(actual_dt, datetime.min.time(), timezone.utc) + timedelta(hours=14), "qty": received_total, "loc": target_site["code"]},
                        )
                        _inc("procurement.delivery_events", 2)
                        if is_late and target_site["code"] not in late_sites_logged and len(late_sites_logged) < 5:
                            late_sites_logged.append(target_site["code"])
                    else:
                        # SERVICES / MAINTENANCE / LOGISTICS / IT_SAAS / CAPEX -> service_entries ONLY (ZERO GRNs!)
                        se_seq += 1
                        se_id = _det_uuid(seed, f"se:{se_seq}")
                        se_no = f"SES-{be['geo']['code']}-{se_seq:06d}"
                        last_receipt_ref = se_no
                        is_disputed = (se_seq == 1) or (tx_rng.random() < sla_breach_ratio)
                        se_st = "disputed" if is_disputed else "accepted"
                        conn.execute(
                            text(
                                "INSERT INTO procurement.service_entries (id, tenant_id, purchase_order_id, service_site_id, entry_no, period_from, period_to, submitted_by, status, source_system_key, source_record_key) VALUES (:id, :tid, :po, :sid, :eno, :pf, :pt, 'vendor_portal', :st, 'ApexERP', :srk)"
                            ),
                            {"id": se_id, "tid": tenant_id, "po": po_id, "sid": target_site["id"], "eno": se_no, "pf": order_date, "pt": actual_dt, "st": se_st, "srk": f"ERP-SES-{se_seq:06d}"},
                        )
                        conn.execute(
                            text(
                                "INSERT INTO procurement.service_entry_lines (id, tenant_id, service_entry_id, po_line_id, quantity, milestone_ref, acceptance_status) VALUES (:id, :tid, :se, :pol, :qty, :mref, :ast)"
                            ),
                            {"id": _det_uuid(seed, f"sel:{se_seq}"), "tid": tenant_id, "se": se_id, "pol": pol_id, "qty": qty, "mref": f"MS-{b['fam'][:4].upper()}-{se_seq:03d}", "ast": se_st},
                        )
                        _inc("procurement.service_entries")
                        _inc("procurement.service_entry_lines")
                        if se_seq == 1:
                            expected_outcomes["scenarios"]["S03"] = {"entry_no": se_no, "po_number": po_no, "acceptance_status": "disputed", "reason": "SLA response window breached"}

                    if b["s_idx"] == 2 and b["c_idx"] == 0 and po_local == 0 and pli == 0:
                        expected_outcomes["scenarios"]["G03"] = {
                            "po_number": po_no,
                            "quantity_received": str(received_total),
                            "quantity_accepted": str(accepted_total),
                            "quantity_rejected": str(rejected_total),
                            "quantity_billed": str(received_total),
                        }

                    po_line_infos.append({
                        "pol_id": pol_id,
                        "line_type": cline["line_type"],
                        "desc": cline["description"],
                        "hs_code": cline.get("goods_hs_code") or "SVC",
                        "ordered_qty": qty,
                        "received_qty": received_total,
                        "accepted_qty": accepted_total,
                        "contract_price": up,
                        "pre_amend_price": b["pre_amendment_price"] if pli == 0 else up,
                    })

                # Create invoice for PO (honoring stale_price, overbilled_qty, US tax exemption, FX calc!)
                inv_seq += 1
                inv_id = _det_uuid(seed, f"inv:{inv_seq}")
                inv_no = f"INV-{be['geo']['code']}-{inv_seq:06d}"
                inv_date = latest_recv_dt + timedelta(days=tx_rng.randint(3, 12))
                if inv_date > snap_dt.date():
                    inv_date = snap_dt.date()
                inv_due = inv_date + timedelta(days=net_days)

                is_stale_case = (b["s_idx"] == 0 and b["c_idx"] == 0 and po_local == 0) or (tx_rng.random() < stale_ratio)
                is_overbill_case = (b["s_idx"] == 2 and b["c_idx"] == 0 and po_local == 0) or (not is_service and tx_rng.random() < overbill_ratio)
                is_hold_case = is_stale_case or is_overbill_case or (tx_rng.random() < hold_ratio)

                inv_sub = D("0.00")
                inv_tax = D("0.00")
                inv_lines_prepared: list[dict[str, Any]] = []
                last_tax_code = "ZERO_EXPORT"
                last_tax_rate = D("0.000000")
                last_ex_note = ""

                for pli, pl in enumerate(po_line_infos):
                    if is_stale_case and pli == 0:
                        bill_unit = _money(pl["pre_amend_price"] * D("1.04"), 4) if (b["s_idx"] == 0 and b["c_idx"] == 0) else pl["pre_amend_price"]
                    else:
                        bill_unit = pl["contract_price"]
                    if is_overbill_case and pli == 0:
                        bill_qty = pl["received_qty"] if pl["received_qty"] > pl["accepted_qty"] else (pl["accepted_qty"] + D("5.0000"))
                    else:
                        bill_qty = pl["accepted_qty"]
                    net_amt = _money(bill_qty * bill_unit, 2)
                    tax_code, tax_rate, ex_note = tax_rule_for_invoice(be["geo"]["code"], sle["geo"]["code"], pl["line_type"])
                    line_tax = _money(net_amt * tax_rate, 2)
                    inv_sub += net_amt
                    inv_tax += line_tax
                    last_tax_code, last_tax_rate, last_ex_note = tax_code, tax_rate, ex_note
                    inv_lines_prepared.append({
                        "line_no": pli + 1,
                        "pol_id": pl["pol_id"],
                        "line_type": pl["line_type"],
                        "description": pl["desc"],
                        "hs_code": pl["hs_code"],
                        "quantity": bill_qty,
                        "unit_price": bill_unit,
                        "net_amount": net_amt,
                        "tax_code": tax_code,
                        "tax_rate": tax_rate,
                        "tax_amount": line_tax,
                    })

                inv_total = inv_sub + inv_tax
                inv_status = "on_hold" if is_stale_case else ("disputed" if is_overbill_case else tx_rng.choice(inv_status_choices))
                conn.execute(
                    text(
                        "INSERT INTO finance.invoices (id, tenant_id, invoice_no, supplier_legal_entity_id, buyer_entity_id, currency, invoice_date, due_date, subtotal_amount, tax_amount, total_amount, status, source_system_key, source_record_key) VALUES (:id, :tid, :ino, :sle, :be, :ccy, :idt, :ddt, :sub, :tax, :tot, :st, 'ApexERP', :srk)"
                    ),
                    {"id": inv_id, "tid": tenant_id, "ino": inv_no, "sle": sle["id"], "be": be["id"], "ccy": ccy, "idt": inv_date, "ddt": inv_due, "sub": inv_sub, "tax": inv_tax, "tot": inv_total, "st": inv_status, "srk": f"AP-INV-{inv_seq:06d}"},
                )
                _inc("finance.invoices")

                if is_hold_case or inv_status in {"on_hold", "disputed"}:
                    hcode = "PRICE_VAR" if is_stale_case else ("QTY_VAR" if is_overbill_case else "DOC_PENDING")
                    hrsn = "Unit rate exceeds executed amendment price" if is_stale_case else ("Billed quantity exceeds accepted receipt quantity" if is_overbill_case else "Pending 3-way match verification")
                    conn.execute(
                        text(
                            "INSERT INTO finance.invoice_holds (id, tenant_id, invoice_id, hold_code, reason, status) VALUES (:id, :tid, :inv, :hc, :hr, 'active')"
                        ),
                        {"id": _det_uuid(seed, f"ihold:{inv_seq}"), "tid": tenant_id, "inv": inv_id, "hc": hcode, "hr": hrsn},
                    )
                    _inc("finance.invoice_holds")

                first_invl_id = None
                for lp in inv_lines_prepared:
                    invl_id = _det_uuid(seed, f"invl:{inv_seq}:{lp['line_no']}")
                    if first_invl_id is None:
                        first_invl_id = invl_id
                    conn.execute(
                        text(
                            "INSERT INTO finance.invoice_lines (id, tenant_id, invoice_id, po_line_id, line_no, line_type, description, quantity, unit_price, net_amount) VALUES (:id, :tid, :inv, :pol, :lno, :lt, :desc, :qty, :up, :net)"
                        ),
                        {"id": invl_id, "tid": tenant_id, "inv": inv_id, "pol": lp["pol_id"], "lno": lp["line_no"], "lt": lp["line_type"], "desc": lp["description"], "qty": lp["quantity"], "up": lp["unit_price"], "net": lp["net_amount"]},
                    )
                    conn.execute(
                        text(
                            "INSERT INTO finance.invoice_tax_lines (id, tenant_id, invoice_line_id, jurisdiction, tax_code, rate, amount) VALUES (:id, :tid, :il, :jur, :tc, :rate, :amt)"
                        ),
                        {"id": _det_uuid(seed, f"itax:{inv_seq}:{lp['line_no']}"), "tid": tenant_id, "il": invl_id, "jur": be["geo"]["code"], "tc": lp["tax_code"], "rate": lp["tax_rate"], "amt": lp["tax_amount"]},
                    )
                    _inc("finance.invoice_lines")
                    _inc("finance.invoice_tax_lines")

                # FX conversion calculation for non-USD invoices
                if ccy != "USD" and first_invl_id is not None:
                    use_prov = providers[1] if (tx_rng.random() < fx_mismatch_ratio and len(providers) > 1) else providers[0]
                    use_rt = "SPOT" if (tx_rng.random() < 0.5) else "AVG_MONTHLY"
                    fx_id = fx_ids.get((use_prov, use_rt, ccy)) or fx_ids.get((providers[0], "SPOT", ccy))
                    if fx_id:
                        rate = FX_VS_USD.get(ccy, D("1.000000"))
                        conv = _money(inv_sub / rate, 4)
                        conn.execute(
                            text(
                                "INSERT INTO finance.fx_calculations (id, tenant_id, fx_rate_id, source_amount, converted_amount, rounding_policy, formula, invoice_line_id) VALUES (:id, :tid, :fx, :src, :conv, 'ROUND_HALF_UP', 'source_amount / rate', :il)"
                            ),
                            {"id": _det_uuid(seed, f"fxcalc:{inv_seq}"), "tid": tenant_id, "fx": fx_id, "src": inv_sub, "conv": conv, "il": first_invl_id},
                        )
                        _inc("finance.fx_calculations")

                # Payments ONLY on paid / partially_paid invoices!
                if inv_status == "paid":
                    pay_seq += 1
                    paid_ts = datetime.combine(min(snap_dt.date(), inv_due), datetime.min.time(), timezone.utc)
                    conn.execute(
                        text(
                            "INSERT INTO finance.payments (id, tenant_id, invoice_id, payment_ref, paid_amount, currency, paid_at) VALUES (:id, :tid, :inv, :pref, :amt, :ccy, :pat)"
                        ),
                        {"id": _det_uuid(seed, f"pay:{pay_seq}"), "tid": tenant_id, "inv": inv_id, "pref": f"PAY-{be['geo']['code']}-{pay_seq:06d}", "amt": inv_total, "ccy": ccy, "pat": paid_ts},
                    )
                    _inc("finance.payments")
                elif inv_status == "partially_paid":
                    pay_seq += 1
                    paid_ts = datetime.combine(min(snap_dt.date(), inv_due), datetime.min.time(), timezone.utc)
                    conn.execute(
                        text(
                            "INSERT INTO finance.payments (id, tenant_id, invoice_id, payment_ref, paid_amount, currency, paid_at) VALUES (:id, :tid, :inv, :pref, :amt, :ccy, :pat)"
                        ),
                        {"id": _det_uuid(seed, f"pay:{pay_seq}"), "tid": tenant_id, "inv": inv_id, "pref": f"PAY-{be['geo']['code']}-{pay_seq:06d}", "amt": _money(inv_total * D("0.60"), 2), "ccy": ccy, "pat": paid_ts},
                    )
                    _inc("finance.payments")

                # Sample clean Tax Invoice PDFs (zero blank fields, zero raw enums!)
                if inv_pdfs_created < max_inv_pdfs and bool(cfg["source_systems_and_events"]["generate_documents"]):
                    rel_ipdf = f"{inv_no}.pdf"
                    _, isha = render_invoice_pdf(
                        docs_dir / rel_ipdf,
                        invoice_no=inv_no,
                        invoice_date=inv_date,
                        due_date=inv_due,
                        po_number=po_no,
                        receipt_or_se_ref=last_receipt_ref or po_no,
                        supplier_name=sup["name"],
                        supplier_country=sle["geo"]["code"],
                        supplier_tax_id=sle["tax_id"],
                        buyer_name=BUYER_ENTITY_NAMES.get(be["geo"]["code"], f"Apex Automotive {be['geo']['name']}"),
                        buyer_country=be["geo"]["code"],
                        ship_to_site=target_site["code"],
                        currency=ccy,
                        net_days=net_days,
                        status=inv_status,
                        lines=inv_lines_prepared,
                        subtotal=inv_sub,
                        tax_code=last_tax_code,
                        tax_rate=last_tax_rate,
                        tax_amount=inv_tax,
                        exemption_note=last_ex_note,
                        total=inv_total,
                    )
                    conn.execute(
                        text(
                            """
                            INSERT INTO document.document_assets
                            (id, tenant_id, logical_document_key, version_key, version_no, title, storage_ref, sha256, media_type, language, authority_status, issue_date, source_record_key)
                            VALUES (:id, :tid, :lkey, 'v1', 1, :title, :sref, :sha, :mt, 'en', 'authoritative', :idt, :srk)
                            """
                        ),
                        {"id": _det_uuid(seed, f"doc:inv:{inv_no}"), "tid": tenant_id, "lkey": f"INV-{inv_no}", "title": f"Tax Invoice {inv_no}", "sref": f"v4/current_run/documents/{rel_ipdf}", "sha": isha, "mt": MEDIA_TYPES[".pdf"], "idt": inv_date, "srk": f"DMS-INV-{inv_seq:06d}"},
                    )
                    inv_pdfs_created += 1
                    _inc("document.document_assets")

                # Duplicate invoice injection (~2%, held as DUPLICATE_INVOICE)
                if tx_rng.random() < dup_inv_ratio:
                    inv_seq += 1
                    dup_id = _det_uuid(seed, f"inv:dup:{inv_seq}")
                    dup_no = f"{inv_no}-R"
                    conn.execute(
                        text(
                            "INSERT INTO finance.invoices (id, tenant_id, invoice_no, supplier_legal_entity_id, buyer_entity_id, currency, invoice_date, due_date, subtotal_amount, tax_amount, total_amount, status, source_system_key, source_record_key) VALUES (:id, :tid, :ino, :sle, :be, :ccy, :idt, :ddt, :sub, :tax, :tot, 'on_hold', 'ApexERP', :srk)"
                        ),
                        {"id": dup_id, "tid": tenant_id, "ino": dup_no, "sle": sle["id"], "be": be["id"], "ccy": ccy, "idt": inv_date + timedelta(days=2), "ddt": inv_due + timedelta(days=2), "sub": inv_sub, "tax": inv_tax, "tot": inv_total, "srk": f"AP-INV-{inv_seq:06d}"},
                    )
                    conn.execute(
                        text(
                            "INSERT INTO finance.invoice_holds (id, tenant_id, invoice_id, hold_code, reason, status) VALUES (:id, :tid, :inv, 'DUPLICATE_INVOICE', :rsn, 'active')"
                        ),
                        {"id": _det_uuid(seed, f"ihold:dup:{inv_seq}"), "tid": tenant_id, "inv": dup_id, "rsn": f"Possible duplicate of {inv_no} (matching supplier, PO, amount)"},
                    )
                    _inc("finance.invoices")
                    _inc("finance.invoice_holds")

        expected_outcomes["scenarios"]["L02"] = {"affected_sites": late_sites_logged, "status": "delayed"}
        expected_outcomes["scenarios"]["E04"] = {"fx_providers": providers, "rate_types": rate_types, "rounding_policy": "ROUND_HALF_UP"}

        # 9. Operational enrichment (quality, EAM, trade, risk, comm .eml, PPAP, platform RBAC)
        enrich_phase2_lifecycles(
            conn,
            seed=seed,
            tenant_id=tenant_id,
            hq_org_id=hq_org_id,
            cfg=cfg,
            h_start=h_start,
            h_end=h_end,
            snap_dt=snap_dt,
            messages_dir=messages_dir,
            fx_vs_usd=FX_VS_USD,
            suppliers=suppliers,
            buyer_entities=buyer_entities,
            sites=sites,
            cost_centres=cost_centres,
            goods_items=goods_items,
            programs=programs,
            primary_bundles=primary_bundles,
            all_bundles=all_bundles,
            assets=assets,
            tariff_measure_ids=tariff_measure_ids,
            screening_source_ids=screening_source_ids,
            inc=_inc,
            expected_outcomes=expected_outcomes,
        )

    # Save isolated golden scenario manifest (NEVER exposed via source APIs)
    (isolated_dir / "expected_outcomes.json").write_text(
        json.dumps(expected_outcomes, indent=2),
        encoding="utf-8",
    )

    storage_bytes = _dir_size_bytes(run_dir)
    return {
        "tenant_id": str(tenant_id),
        "tenant_key": meta["tenant_key"],
        "profile": meta["profile"],
        "seed": seed,
        "config_hash": cfg_digest,
        "snapshot_as_of": snap_dt.isoformat(),
        "storage_bytes": storage_bytes,
        "storage_mb": round(storage_bytes / (1024 * 1024), 4),
        "max_storage_mb": meta["max_storage_mb"],
        "counts": counts,
    }
