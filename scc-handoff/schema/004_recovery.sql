-- Stage 04. Credit issuance and applied credit are separate facts.
CREATE TABLE erp.claims (
 id text PRIMARY KEY, contract_version_id text NOT NULL REFERENCES clm.contract_versions(id),
 supplier_id text NOT NULL REFERENCES erp.suppliers(id), claim_kind text NOT NULL CHECK(claim_kind IN ('REBATE','WARRANTY','QUALITY','SERVICE')),
 period_from date NOT NULL, period_to date NOT NULL, opened_on date NOT NULL,
 claimed_amount numeric(20,2) NOT NULL CHECK(claimed_amount>0),
 approved_amount numeric(20,2) CHECK(approved_amount>=0 AND approved_amount<=claimed_amount),
 status text NOT NULL CHECK(status IN ('OPEN','APPROVED','DISPUTED','CLOSED')),
 updated_at timestamptz NOT NULL DEFAULT now(), CHECK(period_to>period_from)
);
CREATE TABLE erp.settlement_agreements (
 id text PRIMARY KEY, claim_id text NOT NULL REFERENCES erp.claims(id), agreed_on date NOT NULL,
 agreed_amount numeric(20,2) NOT NULL CHECK(agreed_amount>0), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE erp.credit_notes (
 id text PRIMARY KEY, supplier_id text NOT NULL REFERENCES erp.suppliers(id),
 settlement_id text REFERENCES erp.settlement_agreements(id), issued_on date NOT NULL,
 currency text NOT NULL CHECK(currency='INR'), amount numeric(20,2) NOT NULL CHECK(amount>0),
 reason text NOT NULL, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE erp.credit_applications (
 id text PRIMARY KEY, credit_id text NOT NULL REFERENCES erp.credit_notes(id), invoice_id text NOT NULL REFERENCES erp.invoices(id),
 applied_on date NOT NULL, amount numeric(20,2) NOT NULL CHECK(amount>0), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX credit_invoice ON erp.credit_applications(invoice_id);
CREATE INDEX credit_settlement ON erp.credit_notes(settlement_id);
