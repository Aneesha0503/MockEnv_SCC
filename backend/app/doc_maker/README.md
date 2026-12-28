# SCC Document Maker

Reusable, deterministic contract and evidence document generation engine built on the unchanged supplied libraries:

- `SCC_Contractual_Knowledge_Library_v0.2/` (36 obligation families, 37 semantic variants — 15 pilot active by default, 12 selection constraints)
- `SCC_Document_Template_Library_v0.1/` (82 native DOCX layouts across 51 profiles: 47 contract / 26 profiles, 35 evidence / 25 profiles)

> **Scope:** Document generation only. Does not run supplier journeys, synthetic transaction generation, triggers, emails, or SCC compliance evaluation.

## Public Python API

```python
from app.doc_maker import generate_contract_pack, generate_document, render_evidence, load_libraries

# Full contract pack (returns PackResult with metadata, blocked docs, and private provenance path)
pack = generate_contract_pack(config_dict, seed=42, out_dir="./tmp/doc_maker_samples")

# Single document from config
doc = generate_document("G01", config_dict, seed=42, out_dir="./tmp/single")

# Supporting evidence record (preserves observed values AS-IS; never alters billed rates/quantities)
ev = render_evidence("E11", event_record, contract_context=ctx, out_dir="./tmp/evidence")
```

## CLI Usage (from repository root)

```powershell
$env:PYTHONPATH = "backend"
$py = "backend\.venv\Scripts\python.exe"

# 1. Verify and cross-index both supplied libraries (including SHA-256)
& $py -m app.doc_maker.cli check-libs --sha256

# 2. Generate contract packs
& $py -m app.doc_maker.cli pack backend\app\doc_maker\configs\pk_goods.json --seed 42 --out tmp\doc_maker_samples
& $py -m app.doc_maker.cli pack backend\app\doc_maker\configs\pk_service.json --seed 42 --out tmp\doc_maker_samples
& $py -m app.doc_maker.cli pack backend\app\doc_maker\configs\pk_equipment.json --seed 42 --out tmp\doc_maker_samples
& $py -m app.doc_maker.cli pack backend\app\doc_maker\configs\pk_goods_alt.json --seed 7 --out tmp\doc_maker_samples

# 3. Render representative evidence records
& $py -m app.doc_maker.cli evidence backend\app\doc_maker\configs\evidence_samples.json --out tmp\doc_maker_samples\evidence
```

## Native PDF Conversion

`renderer.py` converts each exact generated `.docx` file to `.pdf` using **LibreOffice headless** (`soffice --headless --convert-to pdf`). Set `SOFFICE_PATH` if LibreOffice is installed in a non-standard location. If LibreOffice is not installed on the host, the engine **does not fabricate a generic PDF substitute**; it returns `pdf_path=None` with an explicit warning.

## Extending Rules, Layouts, and Content Blocks

- **New supplier / contract / product / schedule:** Create a new JSON config under `configs/` (see `pk_goods_alt.json` for a 60-row multi-site example). No engine code changes required.
- **New content block or wording alternative:** Add an entry to `CONTENT_BLOCKS` in `content_blocks.py` and attach its `block_id` in `SECTION_CONTENT_BLOCKS` inside `rules.py`. Keep wording meaning-preserving and avoid internal labels (`mock`, `synthetic`, `dummy`, `fake`, `simulated`).
- **New profile or template layout:** Add compatibility rules (`requires_keys`) in `PROFILE_LAYOUT_RULES`, clause section mappings in `CLAUSE_SECTION_ROUTES`, and schedule row projection in `binding.py`.
- **Adding new semantic variants:** Only pilot variants (`maturity == "pilot"`) run by default; deferred variants are always blocked.

## Verification

```powershell
# Run Document Maker test suite
backend\.venv\Scripts\pytest.exe backend\tests\test_doc_maker.py -c backend\pytest.ini -v

# Run supplied library verifiers (PYTHONUTF8=1 required on Windows for em-dash in G01-B)
backend\.venv\Scripts\python.exe SCC_Contractual_Knowledge_Library_v0.2\05_validation\verify_fixtures.py
$env:PYTHONUTF8 = "1"
backend\.venv\Scripts\python.exe SCC_Document_Template_Library_v0.1\tools\verify_templates.py
```

## Current Business-Ready Coverage

- **Contract profiles with full rules, content blocks & schedule bindings (12 of 26):**
  `G01` (`G01-C`/`G01-A`), `G06` (`G06-B`), `C01` (`C01-B`/`C01-A`), `L01` (`L01-B`), `C03` (`C03-B`), `S01` (`S01-B`), `S02` (`S02-B`), `S05` (`S05-B`), `C02` (`C02-B`), `S03` (`S03-B`), `G05` (`G05-B` with milestones / `G05-A` fallback without milestones), `C05` (`C05-B`/`C05-A`).
- **Remaining 14 contract profiles:** Structurally bindable in the template library; business-ready rules/content blocks deferred until their required semantics and configuration facts are defined.
- **Evidence profiles (25 of 25 mapped):** `render_evidence()` supports all `E01`–`E25` profiles dynamically via template catalog projection; tested samples generated for `E01`, `E04`, `E05`, `E11`, `E13`, and `E18`.
