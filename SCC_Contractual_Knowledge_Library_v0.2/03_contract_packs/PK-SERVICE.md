# Hourly maintenance and availability SLA — PK-SERVICE

SYNTHETIC CONTRACT KNOWLEDGE FIXTURE — NOT FOR EXECUTION

Buyer MFG-SYN-01 · Supplier SYN-MNT-01 · Scope {"assets": ["CNC-SYN01"], "model": "TIME_AND_MATERIALS", "currency": "INR"}

## Document relationships
- S-MSA (S01): parent none; approved mock, effective 2026-01-01 to 2027-01-01 (exclusive).
- S-SOW (S02): parent S-MSA; approved mock, effective 2026-01-01 to 2027-01-01 (exclusive).
- S-NCAMC (S05): parent S-MSA; approved mock, effective 2026-01-01 to 2027-01-01 (exclusive).
- S-RATE (C02): parent S-NCAMC; approved mock, effective 2026-01-01 to 2027-01-01 (exclusive).
- S-SLA (S03): parent S-NCAMC; approved mock, effective 2026-01-01 to 2027-01-01 (exclusive).

## Rendered selected clauses

### PK-SERVICE-CL01 · S-RATE · SV01-V01
Scope: CNC-SYN01 hourly TECH and ENG roles

Billable work is charged hourly in INR at the authorized role and activity rate in RATE-MNT effective on the date the work occurred.

### PK-SERVICE-CL02 · S-NCAMC · SV02-V01
Scope: CNC-SYN01 authorized maintenance work

Actual minutes on authorized work activities are billable when work acceptance and time approval are documented. Approved substitute workers and expressly authorized off-site activities qualify. Time is converted to hours using exact net approved minutes divided by 60; monetary totals rounded once to INR paise.

### PK-SERVICE-CL03 · S-SOW · SV07-V01
Scope: PLANT-A SHIFT-A covered dates

For each covered SHIFT-A, at least 2 distinct qualified individuals in role TECH shall remain present for the full scheduled shift. An approved qualified substitute who fulfills the full shift may occupy a position.

### PK-SERVICE-CL04 · S-SLA · SV06-V01
Scope: CNC-SYN01 monthly

Monthly availability of each covered asset shall be at least 98.00%. Measure scheduled operating minutes under CAL-CNC-A, excluding approved planned shutdown minutes from that window; count the union of unplanned attributable downtime within the remaining minutes.

## Schedules and explicit precedence (source data)
```json
{
  "service_rates": [
    {
      "rate_id": "RT-TECH",
      "rate_card_id": "RATE-MNT",
      "role_code": "TECH",
      "activity_scope": "authorized maintenance",
      "effective_from": "2026-01-01",
      "effective_to_exclusive": "2027-01-01",
      "rate": "500.00",
      "currency": "INR",
      "uom": "HOUR"
    },
    {
      "rate_id": "RT-ENG",
      "rate_card_id": "RATE-MNT",
      "role_code": "ENG",
      "activity_scope": "authorized maintenance",
      "effective_from": "2026-01-01",
      "effective_to_exclusive": "2027-01-01",
      "rate": "850.00",
      "currency": "INR",
      "uom": "HOUR"
    }
  ],
  "calendar": {
    "timezone": "Asia/Kolkata",
    "calendar_id": "CAL-CNC-A",
    "operating_windows": "Monday–Friday 08:00–18:00 local; exact exception dates to be explicitly seeded",
    "exclusion": "approved planned shutdown intervals removed, eligible unplanned attributable downtime clipped to remaining operating windows",
    "target_pct": "98.00"
  },
  "billing": {
    "model": "TIME_AND_MATERIALS",
    "overtime": "not allowed at premium unless approved amendment",
    "spares": "separately authorized, exclude from hourly labor checks",
    "substitutes": "approved only",
    "offsite": "explicitly authorized only",
    "staffing": "2 qualified full scheduled shift personnel; no double occupancy"
  },
  "precedence": [
    {
      "higher": "S-RATE",
      "lower": "S-NCAMC",
      "scope": "role & activity rate only"
    },
    {
      "higher": "S-SOW",
      "lower": "S-MSA",
      "scope": "identified service scope & staffing only"
    },
    {
      "higher": "S-SLA",
      "lower": "S-NCAMC",
      "scope": "availability measurement only"
    }
  ]
}
```
