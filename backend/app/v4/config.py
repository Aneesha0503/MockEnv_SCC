"""Loader and validator for the SCC v4 multinational configuration catalog."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

V4_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = V4_DIR / "config_schema.json"
PRESETS_DIR = V4_DIR / "presets"
DEFAULT_PRESET = "dev_balanced"


class V4ConfigError(ValueError):
    """Raised when a v4 configuration fails schema or cross-field validation."""


def load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def list_presets() -> list[str]:
    if not PRESETS_DIR.is_dir():
        return []
    return sorted(p.stem for p in PRESETS_DIR.glob("*.json"))


def load_preset(name: str = DEFAULT_PRESET) -> dict[str, Any]:
    path = PRESETS_DIR / f"{name}.json"
    if not path.is_file():
        raise V4ConfigError(f"Unknown v4 preset '{name}'. Available: {list_presets()}")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    validate_v4_config(cfg)
    return cfg


def config_hash(cfg: dict[str, Any]) -> str:
    canonical = json.dumps(cfg, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _check_range(pair: list[int], label: str, errors: list[str]) -> None:
    if len(pair) != 2 or pair[0] > pair[1]:
        errors.append(f"{label}: min ({pair[0]}) must be <= max ({pair[1]})")


def _check_ratio_map(mapping: dict[str, float], label: str, errors: list[str]) -> None:
    total = sum(float(v) for v in mapping.values())
    if abs(total - 1.0) > 0.005:
        errors.append(f"{label}: ratios must sum to 1.0 (got {total:.4f})")


def validate_v4_config(cfg: dict[str, Any]) -> None:
    schema = load_schema()
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors: list[str] = []
    for err in sorted(validator.iter_errors(cfg), key=lambda e: list(e.absolute_path)):
        path = ".".join(str(p) for p in err.absolute_path) or "<root>"
        errors.append(f"{path}: {err.message}")

    if errors:
        raise V4ConfigError("; ".join(errors))

    # Cross-field date & ordering invariants
    horizon = cfg["clock_and_horizon"]
    h_start = date.fromisoformat(horizon["history_start"])
    h_end = date.fromisoformat(horizon["history_end"])
    if h_start >= h_end:
        errors.append("clock_and_horizon: history_start must be before history_end")
    snap = datetime.fromisoformat(horizon["snapshot_as_of"].replace("Z", "+00:00"))
    if not (h_start <= snap.date() <= h_end):
        errors.append("clock_and_horizon: snapshot_as_of must fall within [history_start, history_end]")

    # Cardinality invariants
    contracts = cfg["contracts_and_amendments"]
    if contracts["min_contracts_per_supplier"] > contracts["max_contracts_per_supplier"]:
        errors.append("contracts_and_amendments: min_contracts_per_supplier must be <= max_contracts_per_supplier")

    # Range checks
    _check_range(cfg["enterprise_scale"]["cost_centres_per_entity"], "enterprise_scale.cost_centres_per_entity", errors)
    _check_range(cfg["suppliers"]["legal_entities_per_group"], "suppliers.legal_entities_per_group", errors)
    _check_range(cfg["suppliers"]["sites_per_legal_entity"], "suppliers.sites_per_legal_entity", errors)
    _check_range(cfg["suppliers"]["categories_per_supplier"], "suppliers.categories_per_supplier", errors)
    _check_range(cfg["suppliers"]["contacts_per_supplier"], "suppliers.contacts_per_supplier", errors)
    _check_range(contracts["lines_per_contract"], "contracts_and_amendments.lines_per_contract", errors)
    _check_range(contracts["amendments_per_contract"], "contracts_and_amendments.amendments_per_contract", errors)
    _check_range(cfg["procurement_and_fulfillment"]["pos_per_contract_per_year"], "procurement_and_fulfillment.pos_per_contract_per_year", errors)
    _check_range(cfg["procurement_and_fulfillment"]["po_lines_per_po"], "procurement_and_fulfillment.po_lines_per_po", errors)
    _check_range(cfg["procurement_and_fulfillment"]["late_delivery_days_range"], "procurement_and_fulfillment.late_delivery_days_range", errors)
    _check_range(cfg["quality_and_warranty"]["replacement_due_days_range"], "quality_and_warranty.replacement_due_days_range", errors)
    _check_range(cfg["maintenance_and_eam"]["assets_per_plant"], "maintenance_and_eam.assets_per_plant", errors)
    _check_range(cfg["maintenance_and_eam"]["pm_plans_per_asset"], "maintenance_and_eam.pm_plans_per_asset", errors)
    _check_range(cfg["maintenance_and_eam"]["work_orders_per_contract_per_month"], "maintenance_and_eam.work_orders_per_contract_per_month", errors)

    # Ratio-map sum checks
    _check_ratio_map(cfg["enterprise_scale"]["site_type_mix"], "enterprise_scale.site_type_mix", errors)
    _check_ratio_map(cfg["suppliers"]["lifecycle_status_mix"], "suppliers.lifecycle_status_mix", errors)
    _check_ratio_map(contracts["contract_family_mix"], "contracts_and_amendments.contract_family_mix", errors)
    _check_ratio_map(contracts["line_type_mix"], "contracts_and_amendments.line_type_mix", errors)
    _check_ratio_map(contracts["amendment_status_mix"], "contracts_and_amendments.amendment_status_mix", errors)
    _check_ratio_map(contracts["pricing_method_mix"], "contracts_and_amendments.pricing_method_mix", errors)

    if errors:
        raise V4ConfigError("; ".join(errors))
