"""Multi-story, multi-lifecycle registry & manual trigger execution service.

Persists state in STORAGE_ROOT/lifecycles/registry.json so Phase 2 UI/API flows work
cleanly with generated Phase 1 contract packs without altering existing Stage 01-05 DB tables.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.errors import ApiError
from app.lifecycles.catalog import STORY_CATALOG, eligible_triggers_for_state

_LOCK = threading.Lock()


def _registry_path(storage_root: Path) -> Path:
    d = Path(storage_root) / "lifecycles"
    d.mkdir(parents=True, exist_ok=True)
    return d / "registry.json"


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _seed_from_generated_packs(storage_root: Path) -> dict[str, Any]:
    """Bootstrap unique stories & multiple independent lifecycles from Phase 1 contract_facts.json."""
    stories: list[dict[str, Any]] = []
    lifecycles: list[dict[str, Any]] = []
    dm_root = Path(storage_root) / "doc_maker"

    def _add_story(
        story_id: str,
        story_type: str,
        title: str,
        pack_id: str,
        contract_id: str,
        supplier_name: str,
        scope_label: str,
    ) -> None:
        stories.append(
            {
                "story_id": story_id,
                "story_type": story_type,
                "title": title,
                "pack_id": pack_id,
                "contract_id": contract_id,
                "supplier_name": supplier_name,
                "scope": scope_label,
                "created_at": _now_iso(),
            }
        )

    def _add_lc(story_id: str, seq: int, story_type: str, pack_id: str, contract_id: str, supplier_name: str, scope: str) -> None:
        spec = STORY_CATALOG[story_type]
        init_state = spec["initial_state"]
        lifecycles.append(
            {
                "lifecycle_id": f"LC-{story_id}-{seq:02d}",
                "story_id": story_id,
                "story_type": story_type,
                "pack_id": pack_id,
                "contract_id": contract_id,
                "supplier_name": supplier_name,
                "scope": scope,
                "current_state": init_state,
                "is_terminal": init_state in spec["terminal_states"],
                "created_at": _now_iso(),
                "updated_at": _now_iso(),
                "history": [
                    {
                        "seq": 1,
                        "trigger": "INITIALIZED",
                        "from_state": None,
                        "to_state": init_state,
                        "evidence_profile": None,
                        "note": "Created from generated contract pack",
                        "executed_at": _now_iso(),
                    }
                ],
            }
        )

    if dm_root.is_dir():
        for child in sorted(dm_root.iterdir()):
            facts_file = child / "contract_facts.json"
            if not child.is_dir() or not facts_file.is_file():
                continue
            facts = json.loads(facts_file.read_text(encoding="utf-8"))
            pid = facts["pack_id"]
            sup = facts.get("supplier", {}).get("legal_name", "")
            docs_by_profile = {d["profile_id"]: d["doc_id"] for d in facts.get("documents", [])}
            short = pid.replace("PK-", "")

            if "G01" in docs_by_profile and "C01" in docs_by_profile:
                sid = f"ST-{short}-GOODS"
                cid = docs_by_profile["G01"]
                _add_story(sid, "BS-01", f"Goods Procurement ({pid})", pid, cid, sup, f"{len(facts.get('products', []))} product(s)")
                _add_lc(sid, 1, "BS-01", pid, cid, sup, "Order Cycle 1 (Pre-amendment)")
                _add_lc(sid, 2, "BS-01", pid, cid, sup, "Order Cycle 2 (Post-amendment)")
            if "G06" in docs_by_profile:
                sid = f"ST-{short}-QAA"
                cid = docs_by_profile["G06"]
                _add_story(sid, "BS-02", f"Quality & Certificates ({pid})", pid, cid, sup, "Incoming inspection & MTC")
                _add_lc(sid, 1, "BS-02", pid, cid, sup, "Batch Lot A")
                sid_rep = f"ST-{short}-REPL"
                _add_story(sid_rep, "BS-03", f"Replacement Remedies ({pid})", pid, cid, sup, "NCR replacement tracking")
                _add_lc(sid_rep, 1, "BS-03", pid, cid, sup, "Rejected Lot Replacement")
            if "C03" in docs_by_profile:
                sid = f"ST-{short}-REB"
                cid = docs_by_profile["C03"]
                _add_story(sid, "BS-06", f"Annual Volume Rebate ({pid})", pid, cid, sup, "Annual eligible spend")
                _add_lc(sid, 1, "BS-06", pid, cid, sup, "Measurement Year 2026")
            if "S01" in docs_by_profile and "S05" in docs_by_profile:
                sid = f"ST-{short}-MNT"
                cid = docs_by_profile["S05"]
                _add_story(sid, "BS-04", f"Maintenance Services ({pid})", pid, cid, sup, "T&M Work Orders")
                _add_lc(sid, 1, "BS-04", pid, cid, sup, "Work Order Cycle 1 (PM)")
                _add_lc(sid, 2, "BS-04", pid, cid, sup, "Work Order Cycle 2 (Breakdown)")
            if "S03" in docs_by_profile:
                sid = f"ST-{short}-SLA"
                cid = docs_by_profile["S03"]
                _add_story(sid, "BS-05", f"Availability SLA ({pid})", pid, cid, sup, "Monthly asset uptime")
                _add_lc(sid, 1, "BS-05", pid, cid, sup, "SLA Month — July 2026")
                _add_lc(sid, 2, "BS-05", pid, cid, sup, "SLA Month — August 2026")
            if "G05" in docs_by_profile:
                sid = f"ST-{short}-EQP"
                cid = docs_by_profile["G05"]
                _add_story(sid, "BS-07", f"Equipment Commissioning ({pid})", pid, cid, sup, "Capital asset onboarding")
                _add_lc(sid, 1, "BS-07", pid, cid, sup, "Asset MOTOR-HD-0045")
            if "C05" in docs_by_profile:
                sid = f"ST-{short}-WRN"
                cid = docs_by_profile["C05"]
                _add_story(sid, "BS-08", f"Equipment Warranty ({pid})", pid, cid, sup, "Post-commissioning warranty")
                _add_lc(sid, 1, "BS-08", pid, cid, sup, "Warranty Claim Window 1")

    return {"version": "1.0", "stories": stories, "lifecycles": lifecycles}


def _load_registry(storage_root: Path) -> dict[str, Any]:
    path = _registry_path(storage_root)
    if not path.is_file():
        data = _seed_from_generated_packs(storage_root)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return data
    return json.loads(path.read_text(encoding="utf-8"))


def _save_registry(storage_root: Path, data: dict[str, Any]) -> None:
    _registry_path(storage_root).write_text(json.dumps(data, indent=2), encoding="utf-8")


def _enrich_lifecycle(lc: dict[str, Any]) -> dict[str, Any]:
    eligible = eligible_triggers_for_state(lc["story_type"], lc["current_state"])
    return {
        **lc,
        "eligible_triggers": eligible,
        "triggerable": len(eligible) > 0,
    }


def list_stories(storage_root: Path) -> list[dict[str, Any]]:
    with _LOCK:
        reg = _load_registry(storage_root)
    counts: dict[str, int] = {}
    trig_counts: dict[str, int] = {}
    for lc in reg["lifecycles"]:
        sid = lc["story_id"]
        counts[sid] = counts.get(sid, 0) + 1
        if eligible_triggers_for_state(lc["story_type"], lc["current_state"]):
            trig_counts[sid] = trig_counts.get(sid, 0) + 1
    return [
        {
            **st,
            "lifecycle_count": counts.get(st["story_id"], 0),
            "triggerable_count": trig_counts.get(st["story_id"], 0),
        }
        for st in reg["stories"]
    ]


def list_lifecycles(
    storage_root: Path,
    story_id: str | None = None,
    story_type: str | None = None,
    triggerable_only: bool = False,
) -> list[dict[str, Any]]:
    with _LOCK:
        reg = _load_registry(storage_root)
    out = []
    for lc in reg["lifecycles"]:
        if story_id and lc["story_id"] != story_id:
            continue
        if story_type and lc["story_type"] != story_type:
            continue
        enriched = _enrich_lifecycle(lc)
        if triggerable_only and not enriched["triggerable"]:
            continue
        out.append(enriched)
    return out


def create_lifecycle(storage_root: Path, story_id: str, scope: str) -> dict[str, Any]:
    with _LOCK:
        reg = _load_registry(storage_root)
        story = next((s for s in reg["stories"] if s["story_id"] == story_id), None)
        if story is None:
            raise ApiError(404, "STORY_NOT_FOUND", f"Business story '{story_id}' not found")
        existing = [lc for lc in reg["lifecycles"] if lc["story_id"] == story_id]
        next_seq = len(existing) + 1
        spec = STORY_CATALOG[story["story_type"]]
        init_state = spec["initial_state"]
        lc = {
            "lifecycle_id": f"LC-{story_id}-{next_seq:02d}",
            "story_id": story_id,
            "story_type": story["story_type"],
            "pack_id": story["pack_id"],
            "contract_id": story["contract_id"],
            "supplier_name": story["supplier_name"],
            "scope": scope.strip() or f"Cycle {next_seq}",
            "current_state": init_state,
            "is_terminal": init_state in spec["terminal_states"],
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
            "history": [
                {
                    "seq": 1,
                    "trigger": "INITIALIZED",
                    "from_state": None,
                    "to_state": init_state,
                    "evidence_profile": None,
                    "note": "Created manually from Events & Triggers UI",
                    "executed_at": _now_iso(),
                }
            ],
        }
        reg["lifecycles"].append(lc)
        _save_registry(storage_root, reg)
        return _enrich_lifecycle(lc)


def fire_manual_trigger(
    storage_root: Path,
    lifecycle_id: str,
    trigger_code: str,
    note: str = "",
) -> dict[str, Any]:
    with _LOCK:
        reg = _load_registry(storage_root)
        lc = next((x for x in reg["lifecycles"] if x["lifecycle_id"] == lifecycle_id), None)
        if lc is None:
            raise ApiError(404, "LIFECYCLE_NOT_FOUND", f"Lifecycle '{lifecycle_id}' not found")
        eligible = eligible_triggers_for_state(lc["story_type"], lc["current_state"])
        match = next((t for t in eligible if t["trigger"] == trigger_code), None)
        if match is None:
            raise ApiError(
                409,
                "TRIGGER_NOT_ELIGIBLE",
                f"Trigger '{trigger_code}' is not eligible from state '{lc['current_state']}' on '{lifecycle_id}'",
            )
        prev_state = lc["current_state"]
        next_state = match["to"]
        spec = STORY_CATALOG[lc["story_type"]]
        next_seq = len(lc["history"]) + 1
        gen_doc = None
        try:
            from app.lifecycles.evidence_bridge import maybe_generate_trigger_evidence

            gen_doc = maybe_generate_trigger_evidence(
                storage_root=storage_root,
                lifecycle=lc,
                trigger_code=trigger_code,
                evidence_profile=match.get("evidence"),
                seq=next_seq,
            )
        except Exception:
            gen_doc = None
        lc["current_state"] = next_state
        lc["is_terminal"] = next_state in spec["terminal_states"]
        lc["updated_at"] = _now_iso()
        lc["history"].append(
            {
                "seq": next_seq,
                "trigger": trigger_code,
                "from_state": prev_state,
                "to_state": next_state,
                "evidence_profile": match.get("evidence"),
                "generated_doc_id": gen_doc["doc_id"] if gen_doc else None,
                "generated_pdf_url": gen_doc["pdf_url"] if gen_doc else None,
                "generated_docx_url": gen_doc["docx_url"] if gen_doc else None,
                "note": note.strip() or match.get("desc", ""),
                "executed_at": _now_iso(),
            }
        )
        _save_registry(storage_root, reg)
        return _enrich_lifecycle(lc)


def resync_stories_from_packs(storage_root: Path) -> dict[str, Any]:
    """Rebuild stories & preserve existing lifecycles? For clean demo sync, append any newly generated pack stories."""
    with _LOCK:
        fresh = _seed_from_generated_packs(storage_root)
        reg = _load_registry(storage_root)
        existing_sids = {s["story_id"] for s in reg["stories"]}
        added_s = 0
        added_l = 0
        for st in fresh["stories"]:
            if st["story_id"] not in existing_sids:
                reg["stories"].append(st)
                added_s += 1
        existing_lids = {l["lifecycle_id"] for l in reg["lifecycles"]}
        for lc in fresh["lifecycles"]:
            if lc["lifecycle_id"] not in existing_lids and lc["story_id"] not in existing_sids:
                reg["lifecycles"].append(lc)
                added_l += 1
        _save_registry(storage_root, reg)
        return {"added_stories": added_s, "added_lifecycles": added_l}
