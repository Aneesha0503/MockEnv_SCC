# Equipment purchase and warranty — PK-EQUIPMENT

SYNTHETIC CONTRACT KNOWLEDGE FIXTURE — NOT FOR EXECUTION

Buyer MFG-SYN-01 · Supplier SYN-EQP-01 · Scope {"assets": ["MOTOR-SYN-0045"], "currency": "INR"}

## Document relationships
- W-PURCHASE (G05): parent none; approved mock, effective 2025-01-01 to 2027-01-01 (exclusive).
- W-WARRANTY (C05): parent W-PURCHASE; approved mock, effective 2025-01-01 to 2027-01-01 (exclusive).

## Rendered selected clauses

### PK-EQUIPMENT-CL01 · W-WARRANTY · RC03-V01
Scope: MOTOR-SYN-0045 commissioning-based

The equipment warranty runs for 24 calendar months from documented commissioning, ending immediately before the corresponding anniversary. Covered defects must be supplier-attributable, without applicable exclusions, and notified within 15 calendar days after discovery.

### PK-EQUIPMENT-CL02 · W-WARRANTY · RC04-V01
Scope: approved repair or accepted replacement

Upon acknowledgment of an approved warranty remedy, the supplier shall complete the agreed repair or accepted replacement within 20 calendar days. Closure requires documented buyer acceptance.

### PK-EQUIPMENT-CL03 · W-WARRANTY · RC10-V01
Scope: only if a separate monetary settlement is approved

An approved compensation amount in INR shall be reduced only by credits actually applied to that identified settlement. Partial applications reduce the remaining balance; reversed applications reinstate it.

## Schedules and explicit precedence (source data)
```json
{
  "warranty": {
    "asset_id": "MOTOR-SYN-0045",
    "commissioned_on": "2025-04-01",
    "coverage_start": "2025-04-01",
    "coverage_end_exclusive": "2027-04-01",
    "coverage_survives_contract_expiry": true,
    "covered_causes": [
      "verified supplier manufacturing defect"
    ],
    "excluded_causes": [
      "unauthorized modification",
      "misuse",
      "prescribed maintenance failure"
    ],
    "notice_days": 15,
    "remedy_days": 20,
    "remedy": "approved repair or replacement; no automatic credit"
  },
  "precedence": [
    {
      "higher": "W-WARRANTY",
      "lower": "W-PURCHASE",
      "scope": "specified asset warranty and remedy only"
    }
  ]
}
```
