import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";
import { Modal } from "../components/Modal";

interface ExplorerPageProps {
  adminToken: string;
}

interface SystemTab {
  id: string;
  label: string;
  disabled?: boolean;
  note?: string;
  resources: Array<{
    prefix: string;
    resource: string;
    label: string;
    supportsSupplierFilter?: boolean;
  }>;
}

const SYSTEM_TABS: SystemTab[] = [
  {
    id: "reference",
    label: "Reference",
    resources: [
      { prefix: "reference", resource: "plants", label: "plants" },
      { prefix: "reference", resource: "items", label: "items" },
    ],
  },
  {
    id: "clm",
    label: "CLM",
    resources: [
      { prefix: "clm", resource: "contracts", label: "contracts", supportsSupplierFilter: true },
      { prefix: "clm", resource: "contract-versions", label: "contract-versions", supportsSupplierFilter: true },
    ],
  },
  {
    id: "erp",
    label: "ERP",
    resources: [
      { prefix: "erp", resource: "suppliers", label: "suppliers", supportsSupplierFilter: true },
      { prefix: "erp", resource: "purchase-orders", label: "purchase-orders", supportsSupplierFilter: true },
      { prefix: "erp", resource: "po-lines", label: "po-lines", supportsSupplierFilter: true },
      { prefix: "erp", resource: "receipts", label: "receipts", supportsSupplierFilter: true },
      { prefix: "erp", resource: "invoices", label: "invoices", supportsSupplierFilter: true },
      { prefix: "erp", resource: "invoice-lines", label: "invoice-lines", supportsSupplierFilter: true },
      { prefix: "erp", resource: "invoice-holds", label: "invoice-holds", supportsSupplierFilter: true },
      { prefix: "erp", resource: "payments", label: "payments", supportsSupplierFilter: true },
      { prefix: "erp", resource: "payment-applications", label: "payment-applications", supportsSupplierFilter: true },
      { prefix: "erp", resource: "service-entries", label: "service-entries", supportsSupplierFilter: true },
      { prefix: "erp", resource: "claims", label: "claims", supportsSupplierFilter: true },
      { prefix: "erp", resource: "settlement-agreements", label: "settlement-agreements", supportsSupplierFilter: true },
      { prefix: "erp", resource: "credit-notes", label: "credit-notes", supportsSupplierFilter: true },
      { prefix: "erp", resource: "credit-applications", label: "credit-applications", supportsSupplierFilter: true },
    ],
  },
  {
    id: "qms",
    label: "QMS",
    resources: [
      { prefix: "qms", resource: "inspections", label: "inspections", supportsSupplierFilter: true },
      { prefix: "qms", resource: "replacement-requests", label: "replacement-requests", supportsSupplierFilter: true },
      { prefix: "qms", resource: "replacement-receipts", label: "replacement-receipts" },
    ],
  },
  {
    id: "eam",
    label: "EAM",
    resources: [
      { prefix: "eam", resource: "assets", label: "assets" },
      { prefix: "eam", resource: "work-orders", label: "work-orders", supportsSupplierFilter: true },
      { prefix: "eam", resource: "completions", label: "completions" },
    ],
  },
  {
    id: "wfm",
    label: "WFM",
    resources: [
      { prefix: "wfm", resource: "resources", label: "resources", supportsSupplierFilter: true },
      { prefix: "wfm", resource: "assignments", label: "assignments", supportsSupplierFilter: true },
      { prefix: "wfm", resource: "time-entries", label: "time-entries", supportsSupplierFilter: true },
      { prefix: "wfm", resource: "time-approvals", label: "time-approvals", supportsSupplierFilter: true },
    ],
  },
  {
    id: "dms",
    label: "DMS",
    resources: [
      { prefix: "dms", resource: "documents", label: "documents" },
      { prefix: "dms", resource: "document-links", label: "document-links" },
      { prefix: "dms", resource: "emails", label: "emails" },
      { prefix: "dms", resource: "email-attachments", label: "email-attachments" },
    ],
  },
];

const FK_TARGET_MAP: Record<string, { prefix: string; resource: string }> = {
  supplier_id: { prefix: "erp", resource: "suppliers" },
  plant_id: { prefix: "reference", resource: "plants" },
  item_id: { prefix: "reference", resource: "items" },
  contract_id: { prefix: "clm", resource: "contracts" },
  contract_version_id: { prefix: "clm", resource: "contract-versions" },
  cited_version_id: { prefix: "clm", resource: "contract-versions" },
  predecessor_id: { prefix: "clm", resource: "contract-versions" },
  po_id: { prefix: "erp", resource: "purchase-orders" },
  po_line_id: { prefix: "erp", resource: "po-lines" },
  receipt_id: { prefix: "erp", resource: "receipts" },
  inspection_id: { prefix: "qms", resource: "inspections" },
  request_id: { prefix: "qms", resource: "replacement-requests" },
  invoice_id: { prefix: "erp", resource: "invoices" },
  payment_id: { prefix: "erp", resource: "payments" },
  document_id: { prefix: "dms", resource: "documents" },
  asset_id: { prefix: "eam", resource: "assets" },
  work_order_id: { prefix: "eam", resource: "work-orders" },
  completion_id: { prefix: "eam", resource: "completions" },
  resource_id: { prefix: "wfm", resource: "resources" },
  assignment_id: { prefix: "wfm", resource: "assignments" },
  time_entry_id: { prefix: "wfm", resource: "time-entries" },
  service_entry_id: { prefix: "erp", resource: "service-entries" },
  claim_id: { prefix: "erp", resource: "claims" },
  settlement_id: { prefix: "erp", resource: "settlement-agreements" },
  credit_id: { prefix: "erp", resource: "credit-notes" },
};

const TARGET_KIND_MAP: Record<string, { prefix: string; resource: string }> = {
  CONTRACT_VERSION: { prefix: "clm", resource: "contract-versions" },
  PO: { prefix: "erp", resource: "purchase-orders" },
  RECEIPT: { prefix: "erp", resource: "receipts" },
  INSPECTION: { prefix: "qms", resource: "inspections" },
  REPLACEMENT: { prefix: "qms", resource: "replacement-requests" },
  INVOICE: { prefix: "erp", resource: "invoices" },
  EMAIL: { prefix: "dms", resource: "emails" },
  WORK_ORDER: { prefix: "eam", resource: "work-orders" },
  TIME_ENTRY: { prefix: "wfm", resource: "time-entries" },
  SERVICE_ENTRY: { prefix: "erp", resource: "service-entries" },
  CLAIM: { prefix: "erp", resource: "claims" },
  CREDIT: { prefix: "erp", resource: "credit-notes" },
  SETTLEMENT: { prefix: "erp", resource: "settlement-agreements" },
};

const RESOURCE_TO_TARGET_KIND: Record<string, string> = {
  "clm/contract-versions": "CONTRACT_VERSION",
  "erp/purchase-orders": "PO",
  "erp/receipts": "RECEIPT",
  "qms/inspections": "INSPECTION",
  "qms/replacement-requests": "REPLACEMENT",
  "erp/invoices": "INVOICE",
  "eam/work-orders": "WORK_ORDER",
  "wfm/time-entries": "TIME_ENTRY",
  "erp/service-entries": "SERVICE_ENTRY",
  "erp/claims": "CLAIM",
  "erp/credit-notes": "CREDIT",
  "erp/settlement-agreements": "SETTLEMENT",
};

interface DetailState {
  prefix: string;
  resource: string;
  record: Record<string, unknown>;
  linkedDocs: Array<{ document_id: string; target_kind: string; target_id: string }>;
}

export function ExplorerPage({ adminToken }: ExplorerPageProps) {
  const [systemId, setSystemId] = useState("clm");
  const [resource, setResource] = useState("contract-versions");
  const [supplierFilter, setSupplierFilter] = useState("");
  const [updatedSince, setUpdatedSince] = useState("");
  const [rows, setRows] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [epoch, setEpoch] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<DetailState | null>(null);
  const [pdfPreview, setPdfPreview] = useState<{
    id: string;
    url: string;
    filename: string;
    sha256: string | null;
  } | null>(null);

  const currentTab = SYSTEM_TABS.find((t) => t.id === systemId) ?? SYSTEM_TABS[0];
  const currentResMeta = currentTab.resources.find((r) => r.resource === resource) ?? currentTab.resources[0];

  const loadList = useCallback(async () => {
    if (!currentResMeta) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.listSource(adminToken, currentResMeta.prefix, currentResMeta.resource, {
        limit: 50,
        offset: 0,
        supplier_id: currentResMeta.supportsSupplierFilter && supplierFilter.trim()
          ? supplierFilter.trim()
          : undefined,
        updated_since: updatedSince.trim() || undefined,
      });
      setRows(res.data);
      setTotal(res.pagination.total);
      setEpoch(res.epoch);
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to fetch source records");
      setRows([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [adminToken, currentResMeta, supplierFilter, updatedSince]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    return () => {
      if (pdfPreview?.url) URL.revokeObjectURL(pdfPreview.url);
    };
  }, [pdfPreview]);

  const openDetail = async (prefix: string, resName: string, id: string) => {
    setError(null);
    try {
      const fetched = await api.getSourceRecord(adminToken, prefix, resName, id);
      let linkedDocs: Array<{ document_id: string; target_kind: string; target_id: string }> = [];
      const targetKind = RESOURCE_TO_TARGET_KIND[`${prefix}/${resName}`];
      if (targetKind) {
        const allLinks = await api.listSource(adminToken, "dms", "document-links", { limit: 100 });
        linkedDocs = allLinks.data
          .filter(
            (l) =>
              String(l.target_kind) === targetKind &&
              String(l.target_id) === String(fetched.data.id),
          )
          .map((l) => ({
            document_id: String(l.document_id),
            target_kind: String(l.target_kind),
            target_id: String(l.target_id),
          }));
      }
      setDetail({
        prefix,
        resource: resName,
        record: fetched.data,
        linkedDocs,
      });
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : `Failed to load ${prefix}/${resName}/${id}`);
    }
  };

  const openPdf = async (docId: string, downloadOnly = false) => {
    setError(null);
    try {
      const { blob, filename, sha256 } = await api.downloadDocument(adminToken, docId);
      const url = URL.createObjectURL(blob);
      if (downloadOnly) {
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        return;
      }
      if (pdfPreview?.url) URL.revokeObjectURL(pdfPreview.url);
      setPdfPreview({ id: docId, url, filename, sha256 });
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : `Failed to load document ${docId}`);
    }
  };

  const handleSelectSystem = (tab: SystemTab) => {
    if (tab.disabled || tab.resources.length === 0) return;
    setSystemId(tab.id);
    setResource(tab.resources[0].resource);
    setSupplierFilter("");
  };

  const columns = rows.length > 0 ? Object.keys(rows[0]) : [];

  const renderCell = (col: string, val: unknown, row: Record<string, unknown>) => {
    if (val === null || val === undefined) return <span style={{ color: "#94a3b8" }}>null</span>;
    const strVal = String(val);

    if (col === "id" && currentResMeta) {
      return (
        <button
          type="button"
          className="link-btn mono"
          onClick={() => openDetail(currentResMeta.prefix, currentResMeta.resource, strVal)}
        >
          {strVal}
        </button>
      );
    }

    const fkTarget = FK_TARGET_MAP[col];
    if (fkTarget) {
      return (
        <button
          type="button"
          className="link-btn mono"
          onClick={() => openDetail(fkTarget.prefix, fkTarget.resource, strVal)}
        >
          {strVal}
        </button>
      );
    }

    if (col === "target_id" && typeof row.target_kind === "string") {
      const target = TARGET_KIND_MAP[row.target_kind];
      if (target) {
        return (
          <button
            type="button"
            className="link-btn mono"
            onClick={() => openDetail(target.prefix, target.resource, strVal)}
          >
            {strVal}
          </button>
        );
      }
    }

    return <span className="mono">{strVal}</span>;
  };

  return (
    <div>
      {error && <div className="alert alert-error">{error}</div>}

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Read-Only Source System Explorer</h2>
            <p className="card-sub">
              Reads live source DTOs from <span className="mono">/api/v1/</span> (epoch{" "}
              <span className="mono">{epoch}</span>). No private control facts, oracle values, or SCC findings are exposed here.
            </p>
          </div>
          <button type="button" className="btn btn-sm" onClick={loadList} disabled={loading}>
            Refresh
          </button>
        </div>

        <div className="tabs" role="tablist" aria-label="Source systems">
          {SYSTEM_TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={systemId === tab.id}
              disabled={tab.disabled}
              className={`tab-btn ${systemId === tab.id ? "active" : ""}`}
              onClick={() => handleSelectSystem(tab)}
            >
              {tab.label}
              {tab.note ? ` (${tab.note})` : ""}
            </button>
          ))}
        </div>

        <div className="tabs" aria-label="Resources">
          {currentTab.resources.map((r) => (
            <button
              key={r.resource}
              type="button"
              className={`btn btn-sm ${currentResMeta?.resource === r.resource ? "btn-primary" : ""}`}
              onClick={() => setResource(r.resource)}
            >
              {r.prefix}/{r.resource}
            </button>
          ))}
        </div>

        <div className="grid-3" style={{ marginTop: 12, alignItems: "end" }}>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="exp-supplier">Filter: supplier_id</label>
            <input
              id="exp-supplier"
              placeholder={currentResMeta?.supportsSupplierFilter ? "e.g. SUP-001" : "Not supported on this resource"}
              disabled={!currentResMeta?.supportsSupplierFilter}
              value={supplierFilter}
              onChange={(e) => setSupplierFilter(e.target.value)}
            />
          </div>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="exp-updated">Filter: updated_since (UTC ISO-8601)</label>
            <input
              id="exp-updated"
              placeholder="e.g. 2026-12-20T09:00:00Z"
              value={updatedSince}
              onChange={(e) => setUpdatedSince(e.target.value)}
            />
          </div>
          <div className="btn-row">
            <button type="button" className="btn btn-primary" onClick={loadList} disabled={loading}>
              Apply Filters
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => {
                setSupplierFilter("");
                setUpdatedSince("");
              }}
            >
              Clear
            </button>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title mono">
              GET /api/v1/{currentResMeta?.prefix}/{currentResMeta?.resource}
            </h3>
            <p className="card-sub">Showing {rows.length} of {total} record(s).</p>
          </div>
        </div>

        {loading ? (
          <div className="empty-state">Loading records...</div>
        ) : rows.length === 0 ? (
          <div className="empty-state">No records returned for this resource.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {columns.map((c) => (
                    <th key={c}>{c}</th>
                  ))}
                  {currentResMeta?.prefix === "dms" &&
                    (currentResMeta.resource === "documents" || currentResMeta.resource === "emails") && (
                      <th>Actions</th>
                    )}
                </tr>
              </thead>
              <tbody>
                {rows.map((row, idx) => (
                  <tr key={String(row.id ?? idx)}>
                    {columns.map((col) => (
                      <td key={col}>{renderCell(col, row[col], row)}</td>
                    ))}
                    {currentResMeta?.prefix === "dms" && currentResMeta.resource === "documents" && (
                      <td>
                        <div className="btn-row" style={{ flexWrap: "nowrap" }}>
                          {String(row.media_type) === "application/pdf" && (
                            <button
                              type="button"
                              className="btn btn-sm btn-primary"
                              onClick={() => openPdf(String(row.id), false)}
                            >
                              View PDF
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={() => openPdf(String(row.id), true)}
                          >
                            Download
                          </button>
                        </div>
                      </td>
                    )}
                    {currentResMeta?.prefix === "dms" && currentResMeta.resource === "emails" && (
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={() => openPdf(String(row.document_id), true)}
                        >
                          Download EML
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {detail && (
        <Modal
          title={`${detail.prefix}/${detail.resource} / ${String(detail.record.id ?? "")}`}
          onClose={() => setDetail(null)}
        >
          <div className="kv-grid" style={{ marginBottom: 16 }}>
            {Object.entries(detail.record).map(([k, v]) => (
              <div key={k} style={{ display: "contents" }}>
                <div className="kv-key mono">{k}</div>
                <div>{renderCell(k, v, detail.record)}</div>
              </div>
            ))}
          </div>

          {detail.prefix === "dms" && detail.resource === "documents" && (
            <div className="btn-row" style={{ marginBottom: 14 }}>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => openPdf(String(detail.record.id), false)}
              >
                Open PDF Viewer
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => openPdf(String(detail.record.id), true)}
              >
                Download Verified PDF
              </button>
            </div>
          )}

          {detail.linkedDocs.length > 0 && (
            <div>
              <div className="stat-label" style={{ marginBottom: 8 }}>Linked DMS Documents</div>
              <div className="btn-row">
                {detail.linkedDocs.map((ld) => (
                  <div className="btn-row" key={`${ld.document_id}:${ld.target_kind}:${ld.target_id}`}>
                    <button
                      type="button"
                      className="btn btn-sm btn-primary"
                      onClick={() => openPdf(ld.document_id, false)}
                    >
                      View {ld.document_id}
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => openPdf(ld.document_id, true)}
                    >
                      Download
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Modal>
      )}

      {pdfPreview && (
        <Modal
          title={`Document Viewer — ${pdfPreview.id}`}
          wide
          onClose={() => {
            URL.revokeObjectURL(pdfPreview.url);
            setPdfPreview(null);
          }}
        >
          <div className="btn-row" style={{ marginBottom: 12, justifyContent: "space-between" }}>
            <div className="field-help mono">
              SHA-256 verified: {pdfPreview.sha256 ?? "verified"}
            </div>
            <a className="btn btn-primary btn-sm" href={pdfPreview.url} download={pdfPreview.filename}>
              Download {pdfPreview.filename}
            </a>
          </div>
          <iframe className="pdf-frame" src={pdfPreview.url} title={pdfPreview.id} />
        </Modal>
      )}
    </div>
  );
}
