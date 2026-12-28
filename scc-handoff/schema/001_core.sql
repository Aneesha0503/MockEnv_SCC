-- PostgreSQL baseline, apply via Alembic in order. Never point to production.
CREATE SCHEMA reference;
CREATE SCHEMA erp;
CREATE SCHEMA clm;
CREATE SCHEMA qms;
CREATE SCHEMA eam;
CREATE SCHEMA wfm;
CREATE SCHEMA dms;
CREATE SCHEMA control;

CREATE TABLE reference.plants (
 id text PRIMARY KEY, code text NOT NULL UNIQUE, name text NOT NULL,
 city text NOT NULL, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE erp.suppliers (
 id text PRIMARY KEY, name text NOT NULL, category text NOT NULL CHECK(category IN ('GOODS','SERVICES','BOTH')),
 email text NOT NULL, active boolean NOT NULL DEFAULT true, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE reference.items (
 id text PRIMARY KEY, name text NOT NULL, kind text NOT NULL CHECK(kind IN ('GOODS','SERVICE')),
 uom text NOT NULL CHECK(uom IN ('EA','KG','HOUR','JOB')), updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK((kind='GOODS' AND uom IN ('EA','KG')) OR (kind='SERVICE' AND uom IN ('HOUR','JOB')))
);
CREATE TABLE control.config_versions (
 id text PRIMARY KEY, revision integer NOT NULL UNIQUE CHECK(revision>0),
 body jsonb NOT NULL CHECK(jsonb_typeof(body)='object'), created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE control.template_versions (
 id text PRIMARY KEY, template_key text NOT NULL, version integer NOT NULL CHECK(version>0),
 content text NOT NULL CHECK(length(content)>0), created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(template_key,version)
);
CREATE TABLE control.runs (
 id text PRIMARY KEY, epoch integer NOT NULL UNIQUE CHECK(epoch>0),
 config_id text NOT NULL REFERENCES control.config_versions(id), seed bigint NOT NULL,
 business_time timestamptz NOT NULL, status text NOT NULL CHECK(status IN ('INITIALIZING','READY','PAUSED','FAILED','ARCHIVED')),
 started_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_current_run ON control.runs ((1)) WHERE status IN ('INITIALIZING','READY','PAUSED');
CREATE TABLE clm.contracts (
 id text PRIMARY KEY, supplier_id text NOT NULL REFERENCES erp.suppliers(id), plant_id text NOT NULL REFERENCES reference.plants(id),
 title text NOT NULL, kind text NOT NULL CHECK(kind IN ('SUPPLY','SERVICES','REBATE')),
 starts_on date NOT NULL, ends_on date NOT NULL, updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK(ends_on>starts_on)
);
CREATE TABLE clm.contract_versions (
 id text PRIMARY KEY, contract_id text NOT NULL REFERENCES clm.contracts(id),
 version_no integer NOT NULL CHECK(version_no>0), executed_on date NOT NULL,
 effective_from date NOT NULL, effective_to date, predecessor_id text REFERENCES clm.contract_versions(id),
 status text NOT NULL CHECK(status IN ('EXECUTED','SUPERSEDED')), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(contract_id,version_no), CHECK(effective_to IS NULL OR effective_to>effective_from),
 CHECK(predecessor_id IS NULL OR predecessor_id<>id)
);
-- Private generator input; exclude entirely from source APIs.
CREATE TABLE control.contract_facts (
 version_id text PRIMARY KEY REFERENCES clm.contract_versions(id), template_version_id text NOT NULL REFERENCES control.template_versions(id),
 facts jsonb NOT NULL CHECK(jsonb_typeof(facts)='object'), facts_sha256 text NOT NULL CHECK(facts_sha256 ~ '^[0-9a-f]{64}$')
);
CREATE TABLE dms.documents (
 id text PRIMARY KEY, logical_key text NOT NULL, version_no integer NOT NULL CHECK(version_no>0),
 document_type text NOT NULL, title text NOT NULL, media_type text NOT NULL CHECK(media_type IN ('application/pdf','message/rfc822','text/csv')),
 relative_path text NOT NULL UNIQUE, sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'), size_bytes bigint NOT NULL CHECK(size_bytes>0),
 issued_on date NOT NULL, updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(logical_key,version_no)
);
-- Typed allowed source entity registry; target exists and source context must be verified in service/test.
-- Avoid arbitrary SQL derived from user input: map each target_kind to fixed ORM model.
CREATE TABLE dms.document_links (
 document_id text NOT NULL REFERENCES dms.documents(id), target_kind text NOT NULL CHECK(target_kind IN
 ('CONTRACT_VERSION','PO','RECEIPT','INSPECTION','REPLACEMENT','INVOICE','WORK_ORDER','TIME_ENTRY','SERVICE_ENTRY','CLAIM','CREDIT','SETTLEMENT','EMAIL')),
 target_id text NOT NULL, updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(document_id,target_kind,target_id)
);
CREATE INDEX dms_link_target ON dms.document_links(target_kind,target_id);
-- Serialized mutation lock held through commit when writing source_changes.
CREATE TABLE control.source_changes (
 sequence bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, epoch integer NOT NULL,
 resource text NOT NULL, source_id text NOT NULL,
 operation text NOT NULL CHECK(operation IN ('UPSERT','DELETE')), changed_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX source_changes_cursor ON control.source_changes(epoch,sequence);
CREATE TABLE control.events (
 id text PRIMARY KEY, run_id text NOT NULL REFERENCES control.runs(id),
 event_key text NOT NULL, event_type text NOT NULL, due_at timestamptz NOT NULL,
 config_id text NOT NULL REFERENCES control.config_versions(id), payload jsonb NOT NULL,
 status text NOT NULL CHECK(status IN ('PENDING','RUNNING','SUCCEEDED','FAILED','CANCELLED')),
 attempts integer NOT NULL DEFAULT 0 CHECK(attempts>=0), last_error text, lease_until timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(), executed_at timestamptz,
 UNIQUE(run_id,event_key)
);
CREATE INDEX event_due ON control.events(run_id,status,due_at);
CREATE TABLE control.event_actions (
 id text PRIMARY KEY, event_id text NOT NULL REFERENCES control.events(id),
 rule_key text NOT NULL, config_id text NOT NULL REFERENCES control.config_versions(id),
 action_type text NOT NULL, result_id text, status text NOT NULL CHECK(status IN ('PENDING','RUNNING','SUCCEEDED','FAILED')),
 UNIQUE(event_id,rule_key,config_id,action_type)
);
CREATE INDEX contracts_supplier ON clm.contracts(supplier_id);
CREATE INDEX versions_effective ON clm.contract_versions(contract_id,effective_from);
