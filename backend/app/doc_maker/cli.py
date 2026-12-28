"""Command-line entry point for the SCC Document Maker."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.doc_maker.engine import generate_contract_pack, render_evidence
from app.doc_maker.library_loader import load_libraries


def main() -> int:
    parser = argparse.ArgumentParser(description="SCC Document Maker CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pack = sub.add_parser("pack", help="Generate a contract pack from a JSON configuration")
    p_pack.add_argument("config", type=Path, help="Path to pack JSON config")
    p_pack.add_argument("--seed", type=int, default=42)
    p_pack.add_argument("--out", type=Path, default=Path("./tmp/doc_maker_samples"))
    p_pack.add_argument("--no-pdf", action="store_true")

    p_ev = sub.add_parser("evidence", help="Render representative supporting evidence records from JSON")
    p_ev.add_argument("records", type=Path, help="Path to JSON array of evidence requests")
    p_ev.add_argument("--out", type=Path, default=Path("./tmp/doc_maker_samples/evidence"))
    p_ev.add_argument("--no-pdf", action="store_true")

    p_check = sub.add_parser("check-libs", help="Load and cross-index both supplied libraries")
    p_check.add_argument("--sha256", action="store_true")

    args = parser.parse_args()
    libs = load_libraries(verify_sha256=getattr(args, "sha256", False))

    if args.cmd == "check-libs":
        print(
            json.dumps(
                {
                    "templates": len(libs.templates_by_id),
                    "profiles": len(libs.templates_by_profile),
                    "variants": len(libs.variants_by_id),
                    "pilot_variants": sum(1 for v in libs.variants_by_id.values() if v["maturity"] == "pilot"),
                    "constraints": len(libs.constraints_by_id),
                    "issues": libs.validation_issues,
                },
                indent=2,
            )
        )
        return 0 if not libs.validation_issues else 1

    if args.cmd == "pack":
        cfg = json.loads(args.config.read_text(encoding="utf-8"))
        res = generate_contract_pack(cfg, seed=args.seed, out_dir=args.out, convert_pdf=not args.no_pdf, libs=libs)
        print(json.dumps(res.validation_summary, indent=2))
        for d in res.documents:
            print(f"  OK  {d.doc_id:<12} {d.profile_id} -> {d.template_id} | words={d.word_count:<5} pages={d.page_count} | {d.docx_path}")
        for b in res.blocked_documents:
            print(f"  BLK {b['doc_id']:<12} {b['profile_id']} -> {b['code']}: {b['reason']}")
        return 0

    if args.cmd == "evidence":
        items = json.loads(args.records.read_text(encoding="utf-8"))
        for item in items:
            res = render_evidence(
                document_profile=item["profile_id"],
                event_record=item["event_record"],
                contract_context=item.get("contract_context"),
                out_dir=args.out,
                template_id=item.get("template_id"),
                convert_pdf=not args.no_pdf,
                libs=libs,
            )
            print(f"  OK  {res.doc_id:<16} {res.profile_id} -> {res.template_id} | pages={res.page_count} | {res.docx_path}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
