# API and event contract (v1)

Base http://127.0.0.1:8080. JSON UTF-8. Authorization: Bearer SOURCE_API_KEY for source reads only, ADMIN_API_KEY for controls only; keep admin credential out of SCC. For UI use explicit admin read capability (not source-token admin). CORS configured local origin. /healthz returns only status/version without secret; /docs local OpenAPI.

## Source routes
GET collection and GET /{id} under /api/v1/; fixed route-to-model mapping, never arbitrary SQL. Records include id and updated_at; exact numerics serialized as strings, ISO dates. Optional supplier_id, plant_id, from_date inclusive, to_date exclusive, updated_since inclusive UTC (for appropriate supported resources, join supplier/plant via owning PO/contract); unsupported filter 422. Stage 01 require applicable supplier and updated_since; Stage 05 remaining filters. limit default 50 max 100, offset default 0, stable ID order. Pause writes for full snapshots or consume delta afterward; no cross-request snapshot consistency claim.

| Prefix | Resources | Stage |
|---|---|---|
| reference | plants, items | 01 |
| erp | suppliers, purchase-orders, po-lines, receipts, invoices, invoice-lines, invoice-holds, payments, payment-applications | 01 |
| clm | contracts, contract-versions | 01 |
| qms | inspections, replacement-requests, replacement-receipts | 01/02 |
| dms | documents, document-links, emails, email-attachments | 01/02 |
| eam | assets, work-orders, completions | 03 |
| wfm | resources, assignments, time-entries, time-approvals | 03 |
| erp | service-entries | 03 |
| erp | claims, settlement-agreements, credit-notes, credit-applications | 04 |
| eam | operating-windows, downtime-events | 06 |

Use SQL field names as DTO keys, no private control/facts. Associations without id: stable synthetic id encoded from PK fields, e.g. DOC-CV-001:CONTRACT_VERSION:CV-001, accept URL encoding. Include underlying PK fields. Not implemented resource 404 (not fake empty success).
Example GET /api/v1/erp/invoices:
{"source":"erp","resource":"invoices","data":[{"id":"INV-1001","po_id":"PO-1001","invoice_no":"INV-1001","invoice_on":"2026-12-11","received_on":"2026-12-11","currency":"INR","status":"APPROVED","total":"2500000.00","submission_channel":"PORTAL","updated_at":"2026-12-20T09:00:00Z"}],"pagination":{"limit":50,"offset":0,"total":1},"epoch":1}

GET one: {source,resource,data:{...},epoch}. Errors: 404 missing, 422 invalid, 401 missing auth, 403 wrong role, 409 stale/reset, 500 safe generic. Error body {"error":{"code":"...","message":"...","details":[]}}. Never disclose traceback/private inputs.
GET /api/v1/dms/documents/{id}/download returns real bytes, MIME and attachment filename, checked hash; missing/corrupt explicit error not placeholder. DMS email attachments relates to document IDs; raw EML same download route.

## Incremental changes
Stage 05 complete, log from first public write. GET /api/v1/changes?cursor=<epoch>:<sequence>&limit=100
No cursor starts current epoch at sequence 0; returns {epoch,changes:[{sequence,resource,source_id,operation,changed_at}],next_cursor:"1:15",has_more:false}. Resource path e.g. erp/invoices. Old epoch 409 RESET_REQUIRED; client discards cache and resnapshots. Single source mutator lock held through commit; sequences may skip on rollback, don't require contiguous values. Cursor persisted only once consumed. DELETE tombstone, UPSERT read current row; if deleted before read reconcile later ledger. During initialization sources 409 INITIALIZING, never half-published success.

## Admin routes /api/v1/admin
| Method and route | Semantics | Stage |
|---|---|---|
| GET /status | {implemented_stage,run_id,epoch,business_time,status,counts,active_config_id}; EMPTY if no run | 01 |
| GET /config | {id,revision,body} current default/selected config; private only | 01 |
| POST /config/validate | body config object; {valid,errors:[{path,message}],warnings,derived}, no write | 01/05 |
| POST /configs | {body,expected_revision}; create validated version, stale 409 | 05 |
| POST /initialize | {expected_epoch,config_id:null,through_stage,confirm_reset:false}; reject active 409; default config null; stage <= implemented. Return {run_id,status,epoch,counts} once done or 202 plus run_id; UI polls. First epoch expected 0. | 01 |
| POST /reset | {expected_epoch,confirmation:"RESET KAW MOCK"}; guarded, status EMPTY; next initialize increments epoch | 01 |
| GET /runs | history safe counts, no oracle | 01 |
| GET /events | list keys/type/due/status/attempts/error safe | 02 |
| POST /events/{key}/execute | {expected_epoch}; only if due <= clock, not due 409; succeeded returns same idempotent result | 02 |
| POST /clock/advance | {expected_epoch,to:"2026-12-20T09:10:00Z"}; monotonic, execute due events by date then key, return business_time and execution list | 02 |
| POST /pause, /resume | {expected_epoch}; pause stops auto execution; explicit execute allowed if prerequisites | 02 |
| GET /templates | supported key, version, label, allowed fields | 01 |
| POST /templates/preview | {template_key,version,params}; validate allowed fields, PDF bytes no persistence; sample defaults | 01 |
| POST /templates | {key,base_version,content,expected_revision}; protected required placeholders, save version, no historical rewrite | 05 |
| GET /validation | latest run structured source integrity checks, no expected SCC results | 01 |

## Events and actions
Run fixture event keys/payloads exactly. Schedule at initialization; events at start remain pending until explicit execute/advance. Clock advance executes due events chronological, tie key, handler sees own due time not final advance target. Persist business date based on event time unless earlier work evidence explicit. Fail action transactionally, bounded retries max 3, mark error and do not duplicate; stop advance on required failed event.

| Event | Handler |
|---|---|
| CREATE_INVOICE | validate PO scope, total; store invoice+line+PDF, emit internal INVOICE_CREATED once with committed source |
| INVOICE_CREATED | supported condition submission_channel=EMAIL; enabled rule enqueues GENERATE_INVOICE_EMAIL after 10 simulated minutes |
| GENERATE_INVOICE_EMAIL | requires invoice PDF exists, use persisted invoice/supplier, EML exact PDF attachment, stable message ID, store DMS document/email/attachment; no SMTP |
| ACCEPT_REPLACEMENT | create receipt same original PO line, accepted inspection, replacement mapping, inspection doc; no new invoice |
| ADD_SERVICE_APPROVALS | append time entries + approvals with authorized substitution/offsite reason, service approval PDF, don't rewrite 848 |
| CREATE_APPROVED_CLAIM | explicit source claim/approval; no SCC-derived result |
| AGREE_SETTLEMENT | agreement <= available approved amount |
| ISSUE_CREDIT | issued <= agreed remaining, credit note PDF |
| APPLY_CREDIT | explicit application <= credit and invoice remaining |

Stable action key epoch+event key+rule revision+action. Domain writes under single writer lock, append public changes atomically with outcome. Retried execution returns original stable result. No file publish before bytes exist, no direct external notification. No host-time schedule initially. Test private oracle not exposed. UI read-only sources plus admin actions, no arbitrary edits.

Stage 05 config body is either canonical config.schema.json (only supported event rule enabled/delay editable) or custom_goods.schema.json with mode CUSTOM_GOODS, validated additionally by validate_config.py or equivalent cross-field logic. Use checked-in canonical preset immutable by default. Custom initializations generate separate run IDs and source IDs, no oracle. Use config_id to select saved revision. No reset implicit; if switching modes while active require explicit protected reset.
