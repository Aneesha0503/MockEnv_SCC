# Production component supply and rebate — PK-GOODS

SYNTHETIC CONTRACT KNOWLEDGE FIXTURE — NOT FOR EXECUTION

Buyer MFG-SYN-01 · Supplier SYN-COMP-01 · Scope {"product_ids": ["BRG-A100"], "part_revision": "R2", "currency": "INR", "uom": "EA"}

## Document relationships
- G-MSA (G01): parent none; approved mock, effective 2026-01-01 to 2027-01-01 (exclusive).
- G-QAA (G06): parent G-MSA; approved mock, effective 2026-01-01 to 2027-01-01 (exclusive).
- G-PRICE (C01): parent G-MSA; approved mock, effective 2026-01-01 to 2027-01-01 (exclusive).
- G-AMEND (L01): parent G-PRICE; approved mock, effective 2026-07-01 to 2027-01-01 (exclusive).
- G-REBATE (C03): parent G-MSA; approved mock, effective 2026-01-01 to 2027-01-01 (exclusive).

## Rendered selected clauses

### PK-GOODS-CL01 · G-PRICE · GD01-V01
Scope: BRG-A100/R2/PLANT-A

For each order issued during an approved validity window, the applicable net unit price in schedule PS-BRG shall govern. Prices are expressed in INR per EA; subsequent price revisions do not change previously issued orders unless expressly agreed.

### PK-GOODS-CL02 · G-AMEND · RC07-V01
Scope: BRG-A100/R2/PLANT-A

The identified rows in PS-BRG are revised for transactions whose PO_ISSUE_DATE is on or after 2026-07-01. Unaffected rows and earlier applicable transactions retain their prior provisions.

### PK-GOODS-CL03 · G-QAA · GD05-V01
Scope: BRG-A100/R2/PLANT-A

Only quantities with the disposition ACCEPTED are billable. Receipt, inspection pending status and rejected quantities shall not confer billing entitlement. Approved deviations qualify only if included in the accepted disposition.

### PK-GOODS-CL04 · G-QAA · GD06-V01
Scope: supplier-attributable rejected BRG-A100

The affected quantity shall be replaced and accepted within 15 calendar days of acknowledged rejection notification, where the supplier is responsible for the nonconformity.

### PK-GOODS-CL05 · G-QAA · GD07-V01
Scope: approved replacement remedy

Replacement materials and their freight shall be provided at zero INR when supplied under an approved supplier-responsible replacement remedy.

### PK-GOODS-CL06 · G-QAA · GD08-V01
Scope: all BRG-A100 batches

Each applicable batch must be accompanied by a valid MATERIAL_TEST_REPORT identifying the batch and specification R2 prior to release for acceptance.

### PK-GOODS-CL07 · G-REBATE · RC01-V01
Scope: eligible BRG-A100 purchases paid in period

If eligible net paid purchases during calendar year 2026 reach 20000000.00 INR, a rebate of 2.00% applies to the entire qualifying spend, excluding taxes, freight, returned and credited purchases.

### PK-GOODS-CL08 · G-REBATE · RC02-V01
Scope: 2026 rebate

Within 30 calendar days after the rebate period closes, the supplier shall provide and apply a credit to the covered purchases. An unposted or unapplied credit does not fulfill the agreed settlement obligation.

### PK-GOODS-CL09 · G-REBATE · RC10-V01
Scope: approved financial settlement

An approved compensation amount in INR shall be reduced only by credits actually applied to that identified settlement. Partial applications reduce the remaining balance; reversed applications reinstate it.

## Schedules and explicit precedence (source data)
```json
{
  "price_rows": [
    {
      "price_row_id": "PR-G1",
      "schedule_id": "PS-BRG",
      "scope": "BRG-A100/R2/PLANT-A",
      "from": "2026-01-01",
      "to_exclusive": "2026-07-01",
      "rate": "2500.00",
      "currency": "INR",
      "uom": "EA",
      "basis": "PO_ISSUE_DATE",
      "document": "G-PRICE"
    },
    {
      "price_row_id": "PR-G2",
      "schedule_id": "PS-BRG",
      "scope": "BRG-A100/R2/PLANT-A",
      "from": "2026-07-01",
      "to_exclusive": "2027-01-01",
      "rate": "2400.00",
      "currency": "INR",
      "uom": "EA",
      "basis": "PO_ISSUE_DATE",
      "document": "G-AMEND",
      "supersedes_row_id": "PR-G1"
    }
  ],
  "rebate": {
    "period_from": "2026-01-01",
    "period_to_exclusive": "2027-01-01",
    "threshold": "20000000.00",
    "rate_pct": "2.00",
    "eligibility": "net paid allocated product amount excludes taxes and freight, subtract eligible returned/credited purchase effects once",
    "settlement_due": "2027-01-30",
    "survives_expiry": true
  },
  "precedence": [
    {
      "higher": "G-AMEND",
      "lower": "G-PRICE",
      "scope": "PR-G2 rate only from 2026-07-01 per PO_ISSUE_DATE"
    },
    {
      "higher": "G-PRICE",
      "lower": "G-MSA",
      "scope": "explicit scheduled price row only"
    },
    {
      "higher": "G-QAA",
      "lower": "G-MSA",
      "scope": "inspection/replacement obligations only"
    },
    {
      "higher": "G-REBATE",
      "lower": "G-MSA",
      "scope": "rebate/credit obligations only"
    }
  ]
}
```
