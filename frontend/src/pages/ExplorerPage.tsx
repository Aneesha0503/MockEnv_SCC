import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";

interface ExplorerPageProps {
  adminToken: string;
}

const DOMAIN_ORDER = [
  "platform",
  "organisation",
  "commercial",
  "supplier",
  "document",
  "contract",
  "procurement",
  "quality",
  "maintenance",
  "finance",
  "trade",
  "risk",
  "communication",
];

export function ExplorerPage({ adminToken: _adminToken }: ExplorerPageProps) {
  const [domains, setDomains] = useState<Array<{ schema: string; table_count: number }>>([]);
  const [activeSchema, setActiveSchema] = useState("risk");
  const [tables, setTables] = useState<Array<{ table: string; row_count: number }>>([]);
  const [activeTable, setActiveTable] = useState<string>("");
  const [rows, setRows] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [tenantId, setTenantId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDomains = useCallback(async () => {
    try {
      const res = await api.browseV4Domains();
      setDomains(res.domains);
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load v4 domains");
    }
  }, []);

  const loadTables = useCallback(async (schema: string) => {
    setError(null);
    setLoading(true);
    try {
      const res = await api.browseV4Schema(schema);
      setTables(res.tables);
      const withRows = res.tables.find((t) => t.row_count > 0);
      const firstTable = withRows?.table ?? res.tables[0]?.table ?? "";
      setActiveTable(firstTable);
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : `Failed to load tables for ${schema}`);
      setTables([]);
      setActiveTable("");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadRows = useCallback(async (schema: string, table: string) => {
    if (!schema || !table) {
      setRows([]);
      setTotal(0);
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const res = await api.browseV4Table(schema, table, 50, 0);
      setRows(res.data);
      setTotal(res.pagination.total);
      setTenantId(res.tenant_id);
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : `Failed to load ${schema}.${table}`);
      setRows([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDomains();
  }, [loadDomains]);

  useEffect(() => {
    void loadTables(activeSchema);
  }, [activeSchema, loadTables]);

  useEffect(() => {
    if (activeTable) {
      void loadRows(activeSchema, activeTable);
    }
  }, [activeSchema, activeTable, loadRows]);

  const orderedDomains = domains.length > 0
    ? domains
    : DOMAIN_ORDER.map((schema) => ({ schema, table_count: 0 }));

  const columns = rows.length > 0 ? Object.keys(rows[0]) : [];

  return (
    <div>
      {error && <div className="alert alert-error">{error}</div>}

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">SCC v4 Live Enterprise Explorer (13 Domains · 149 Tables)</h2>
            <p className="card-sub">
              Reading directly from <span className="mono">scc_v4_mock</span> under active tenant RLS
              {tenantId && <> (<span className="mono">{tenantId}</span>)</>}. No API key required locally.
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            <a
              href="/v4-erd.html"
              target="_blank"
              rel="noreferrer"
              className="btn btn-sm"
              style={{ textDecoration: "none" }}
            >
              Open v4 ERD ↗
            </a>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => void loadRows(activeSchema, activeTable)}
              disabled={loading}
            >
              Refresh
            </button>
          </div>
        </div>

        <div className="tabs" role="tablist" aria-label="v4 domains" style={{ flexWrap: "wrap" }}>
          {orderedDomains.map((d) => (
            <button
              key={d.schema}
              type="button"
              role="tab"
              aria-selected={activeSchema === d.schema}
              className={`tab-btn ${activeSchema === d.schema ? "active" : ""}`}
              onClick={() => setActiveSchema(d.schema)}
            >
              {d.schema} {d.table_count > 0 ? `(${d.table_count})` : ""}
            </button>
          ))}
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem", marginTop: "0.65rem" }}>
          {tables.map((t) => (
            <button
              key={t.table}
              type="button"
              className={`btn btn-sm ${activeTable === t.table ? "btn-primary" : ""}`}
              style={{ fontSize: "0.78rem", opacity: t.row_count > 0 ? 1 : 0.65 }}
              onClick={() => setActiveTable(t.table)}
            >
              <span className="mono">{t.table}</span>{" "}
              <span style={{ opacity: 0.8 }}>({t.row_count})</span>
            </button>
          ))}
        </div>
      </div>

      <div className="card" style={{ marginTop: "1rem" }}>
        <div className="card-header">
          <h3 className="card-title mono">
            {activeSchema}.{activeTable || "—"} ({total} rows)
          </h3>
        </div>

        {loading ? (
          <p className="card-sub">Loading records...</p>
        ) : rows.length === 0 ? (
          <p className="card-sub">
            No rows in <span className="mono">{activeSchema}.{activeTable}</span> yet (run <strong>Generate v4 Dataset</strong> in Enterprise Configuration to populate).
          </p>
        ) : (
          <div className="table-wrap" style={{ overflowX: "auto" }}>
            <table className="data-table">
              <thead>
                <tr>
                  {activeSchema === "document" && activeTable === "document_assets" && <th>file</th>}
                  {columns.map((c) => (
                    <th key={c} className="mono">{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row, idx) => (
                  <tr key={String(row.id ?? idx)}>
                    {activeSchema === "document" && activeTable === "document_assets" && (
                      <td>
                        <a
                          href={`/api/v1/v4/documents/${encodeURIComponent(String(row.id ?? ""))}/download`}
                          className="btn btn-sm btn-primary"
                          style={{ textDecoration: "none", whiteSpace: "nowrap" }}
                        >
                          Download
                        </a>
                      </td>
                    )}
                    {columns.map((c) => {
                      const val = row[c];
                      const display =
                        val === null || val === undefined
                          ? "null"
                          : typeof val === "object"
                          ? JSON.stringify(val)
                          : String(val);
                      return (
                        <td key={c} className="mono" style={{ maxWidth: "280px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={display}>
                          {display}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
