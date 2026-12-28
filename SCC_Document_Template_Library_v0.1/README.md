# SCC Document Template Library — v0.1

A native Word template library for the synthetic Supplier Contract Control mock environment. All layouts are original, editable DOCX files with headings, style definitions, tables, blank insertion slots, page headers/footers and authorization regions. They contain **no pre-filled contractual obligation text or supplier-specific facts**. Examples are segregated in `examples/`.

## Inventory

| Group | Source document profiles | Actual DOCX layouts |
|---|---:|---:|
| Contractual documents | 26 | 47 |
| Operational / supporting evidence | 25 | 35 |
| Total | 51 | 82 |

The A layout follows the existing source profile; B/C/D represent additional structural variations. Not every profile needs identical numbers of variants. The variants are **not** interchangeable if their business scopes or required panels differ. For example, a tiered rebate schedule uses different tables than a single-threshold rebate; a milestone equipment purchase has acceptance/payment schedules; goods and service invoices have different source-reference columns.

This is a project artifact, not a ChatGPT personal template skill, and it is not intended for execution, actual invoicing, tax reporting or legal use. The user-facing layouts and filled documents omit simulation-identifying labels; the internal documentation retains the provenance and use restrictions. Original identifiers, contractual facts, amounts and dates are unchanged.

## Package

- `templates/contracts/<profile>/`: editable DOCX agreements plus a JSON sidecar per layout.
- `templates/enterprise_evidence/<profile>/`: editable DOCX records, invoices, POs, reports, certificates, claim forms and other evidence, each with a JSON sidecar.
- `template_catalog.json`: combined authoritative template registry; includes path, hash, context, field mapping, optional sections, table row prototypes, profile IDs and (where applicable) knowledge-library candidate/focus variant IDs.
- `TEMPLATE_INVENTORY.md`: human-readable complete inventory.
- `pilot_template_routing.json`: explicitly proposed slot routing for 16 selected pilot clause instances across 12 pilot instruments. Slot names and variant IDs verified structurally; no automated business selection yet.
- `examples/`: eight separate filled layout demonstrations (DOCX and payload JSON), including original price schedule, later amendment, quality and rebate agreements, PO, invoice and inspection. Source terms use the v0.2 goods pack. Fictional names, example records and presentation fields are authoring assumptions. The invoice deliberately uses the old price and bills rejected quantity; this is a proposed discrepancy scenario, not a confirmed entitlement or settlement. This is not a full persisted lifecycle.
- `tools/render_template.py`: reference layout-only binder, demonstrating the template/engine interface.
- `tools/verify_templates.py`: marker, row and simple binding verification for all layouts.
- `tools/build_template_library.py`: authoring script used to generate the files. Optional: to rebuild, run from the parent folder containing this directory and extracted v0.1 research corpus and v0.2 knowledge library at their original names. Rebuild overwrites templates and sidecars; it does not update other review artifacts.
- `validation_summary.json`: verified structural tests and render counts.
- PDF preview gallery: separate presentation copy (sample layouts and filled examples) for visual review; PDF is not the template engine's input.

## Binding protocol

Keep actual business content outside the DOCX. Compose a payload with three groups.

1. `fields`: scalar values by manifest field data key, e.g. document ID, issuer, buyer/supplier, dates or transaction references. The short editable marker `{{f01}}` is mapped in the same template's sidecar. Missing required fields are errors; optional scalar fields may be blank.
2. `sections`: a map from a semantic section key to an ordered array of fully bound paragraphs. The DOCX heading immediately preceding its standalone `{{s01}}` marker forms an atomic block. Optional section absent = remove heading and content, then renumber surviving numbered contract headings.
3. `tables`: a map from a table data key to an array of row dictionaries. The repeated prototype row contains short tokens such as `{{t01r01}}`. Each row must supply every declared column (explicit null is allowed by the layout layer). Tables use a stable OOXML table caption ID. The binder clones the styled prototype per row; the header is repeatable on subsequent pages. Optional empty tables and their headings are removed; missing required tables are rejected.

The reference binder rejects unknown keys, unexpected row fields, missing required scalars, residual markers, and invalid source layout anchors. The use of short markers is deliberate: they remain readable in narrow cells and do not split into unwieldy long field names. Do not manually change a marker, heading anchor or table ID without updating metadata and verifying the layout.

Run (from this extracted directory):

    python -m pip install -r requirements.txt
    python tools/verify_templates.py
    python tools/render_template.py C03-B examples/C03-B/payload.json output/rebate.docx

The binder is not a generic Jinja/Docxtpl template; it is an explicit minimal DOCX/XML binding protocol. The Document Maker can adopt it or implement an equivalent renderer. The authoring script requires the two prior extracted packages only if generating new templates, not if rendering these existing DOCX templates.

## Responsibilities and integration limits

The contractual knowledge library supplies approved-for-mock meanings, wordings, parameters, evidence requirements and compatibility constraints; supplier/configuration/simulation supplies facts. The Document Maker must select **explicitly compatible** clause instances, populate applicable sections and schedules, validate approval, scoped precedence, effective dates, economic and unit consistency, and validate across related documents before rendering. Candidate or deferred knowledge variants should not become active clauses solely because a template contains a heading for them. Section optionality here is a presentation feature, not permission to omit a required obligation. Added structure fields and variant-specific source-field omissions require adapter review. Some layouts cover commercial modes that need further knowledge-library authoring.

Generated operational records must reflect the simulated event and its actual state, including errors and pending approvals. Do not infer a contractual term from a PO or invoice field. Preserve historical source versions; never publish the July amendment before its issue or replace the original January price source with a retrospectively edited document. Keep private bound terms, parameter manifest and scenario oracle outside SCC source-document access.

All 82 layouts are starter structures, not completed contract/legal content. No automatic template selection, obligation selection, contradiction checking, financial calculation, actual system adapter or production security controls are claimed. The filled examples are compact proofs of layout binding; longer document quality must be assessed with full content.
