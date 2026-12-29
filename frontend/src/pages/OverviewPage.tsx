import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";
import type { AdminStatus, NavPage, RunHistoryItem } from "../types";

interface OverviewPageProps {
  adminToken: string;
  status: AdminStatus | null;
  runs: RunHistoryItem[];
  onRefresh: () => void;
  onNavigate: (page: NavPage) => void;
}

export function OverviewPage({ onNavigate }: OverviewPageProps) {
  const [totalTables, setTotalTables] = useState<number>(149);
  const [schemaCount, setSchemaCount] = useState<number>(13);
  const [businessTime, setBusinessTime] = useState<string>("—");
  const [domainCounts, setDomainCounts] = useState<Array<{ schema: string; table_count: number }>>([]);
  const [eventSummary, setEventSummary] = useState<{ executed: number; total: number }>({ executed: 0, total: 6 });
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const loadOverview = useCallback(async () => {
    try {
      const [st, dom, ev] = await Promise.all([
        api.getV4SchemaStatus(),
        api.browseV4Domains(),
        api.getV4Events(),
      ]);
      setTotalTables(st.total_tables);
      setSchemaCount(Object.keys(st.schemas).length);
      setDomainCounts(dom.domains);
      setBusinessTime(ev.business_time);
      setEventSummary({
        executed: ev.events.filter((e) => e.status === "executed").length,
        total: ev.events.length,
      });
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Could not reach v4 backend APIs",
      });
    }
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const handleQuickGenerate = async () => {
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.generateV4Dataset("dev_balanced");
      setNotice({
        kind: "success",
        text: `Generated dev_balanced dataset (seed ${res.seed}, ${res.counts["supplier.suppliers"] ?? 0} suppliers, ${res.counts["contract.contracts"] ?? 0} contracts, ${res.storage_mb} MB files). Previous run replaced.`,
      });
      await loadOverview();
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Generation failed",
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      {notice && (
        <div className={`alert ${notice.kind === "success" ? "alert-success" : "alert-error"}`}>
          {notice.text}
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">SCC v4 Multinational Mock Enterprise Environment</h2>
            <p className="card-sub">
              US-HQ global automotive source-system simulator · Database: <strong className="mono">scc_v4_mock</strong> · RLS ENABLE + FORCE · Reporting currency: <strong>USD</strong> (multi-currency ISO 4217).
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
            <button type="button" className="btn btn-sm btn-primary" onClick={() => void handleQuickGenerate()} disabled={busy}>
              {busy ? "Generating..." : "Quick Generate (dev_balanced)"}
            </button>
            <button type="button" className="btn btn-sm" onClick={() => void loadOverview()} disabled={busy}>
              Refresh
            </button>
          </div>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))", gap: "0.75rem", marginTop: "0.75rem" }}>
          <div style={kpiCard}>
            <div style={kpiLabel}>Source-Side Domains</div>
            <div style={kpiVal}>{schemaCount}</div>
          </div>
          <div style={kpiCard}>
            <div style={kpiLabel}>Active Tables</div>
            <div style={kpiVal}>{totalTables}</div>
          </div>
          <div style={kpiCard}>
            <div style={kpiLabel}>Events Executed</div>
            <div style={kpiVal}>{eventSummary.executed} / {eventSummary.total}</div>
          </div>
          <div style={kpiCard}>
            <div style={kpiLabel}>Synthetic Clock</div>
            <div className="mono" style={{ fontSize: "0.95rem", fontWeight: 700, marginTop: "0.25rem" }}>{businessTime}</div>
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: "1rem" }}>
        <div className="card-header">
          <h3 className="card-title">Quick Navigation</h3>
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
          <button type="button" className="btn btn-sm btn-primary" onClick={() => onNavigate("config")}>
            Enterprise Configuration (14 Sections)
          </button>
          <button type="button" className="btn btn-sm" onClick={() => onNavigate("explorer")}>
            Enterprise Explorer (13 Domains)
          </button>
          <button type="button" className="btn btn-sm" onClick={() => onNavigate("events")}>
            Events &amp; Triggers (Clock + 6 Triggers)
          </button>
          <button type="button" className="btn btn-sm" onClick={() => onNavigate("templates")}>
            Document Library (82 Templates)
          </button>
          <a href="/v4-erd.html" target="_blank" rel="noreferrer" className="btn btn-sm" style={{ textDecoration: "none" }}>
            Open v4 Schema ERD ↗
          </a>
        </div>
      </div>

      {domainCounts.length > 0 && (
        <div className="card" style={{ marginTop: "1rem" }}>
          <div className="card-header">
            <h3 className="card-title">v4 Source-Side Schema Footprint</h3>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(170px, 1fr))", gap: "0.5rem" }}>
            {domainCounts.map((d) => (
              <button
                key={d.schema}
                type="button"
                className="btn btn-sm"
                style={{ justifyContent: "space-between", display: "flex", padding: "0.5rem 0.7rem" }}
                onClick={() => onNavigate("explorer")}
              >
                <span className="mono">{d.schema}</span>
                <strong>{d.table_count}</strong>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

const kpiCard = {
  padding: "0.75rem 0.9rem",
  border: "1px solid #e2e8f0",
  borderRadius: "8px",
  background: "#f8fafc",
};

const kpiLabel = {
  fontSize: "0.78rem",
  color: "#64748b",
  fontWeight: 600,
};

const kpiVal = {
  fontSize: "1.45rem",
  fontWeight: 800,
  color: "#0f2744",
  marginTop: "0.15rem",
};
