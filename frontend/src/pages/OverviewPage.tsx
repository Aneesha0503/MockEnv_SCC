import { useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";
import { Modal } from "../components/Modal";
import { StatusBadge } from "../components/StatusBadge";
import type {
  AdminConfig,
  AdminStatus,
  IntegrityValidationResult,
  NavPage,
  RunHistoryItem,
} from "../types";

interface OverviewPageProps {
  adminToken: string;
  status: AdminStatus | null;
  runs: RunHistoryItem[];
  onRefresh: () => Promise<void>;
  onNavigate: (page: NavPage) => void;
}

export function OverviewPage({
  adminToken,
  status,
  runs,
  onRefresh,
  onNavigate,
}: OverviewPageProps) {
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [validation, setValidation] = useState<IntegrityValidationResult | null>(null);
  const [resetOpen, setResetOpen] = useState(false);
  const [confirmText, setConfirmText] = useState("");
  const [configs, setConfigs] = useState<AdminConfig[]>([]);
  const [selectedConfigId, setSelectedConfigId] = useState<string>("");

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const res = await api.getConfigs(adminToken);
        if (active) setConfigs(res.configs);
      } catch {
        // Ignore non-fatal config list load
      }
    })();
    return () => {
      active = false;
    };
  }, [adminToken, status?.epoch]);

  const handleInitialize = async (throughStage = 5) => {
    if (!status) return;
    setBusy(true);
    setNotice(null);
    try {
      const cfgId = selectedConfigId || null;
      const result = await api.initialize(adminToken, status.epoch, throughStage, cfgId);
      setNotice({
        kind: "success",
        text: `Initialized ${result.run_id} (epoch ${result.epoch}, config ${cfgId ?? "default"}) with status ${result.status}.`,
      });
      await onRefresh();
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Initialization failed";
      setNotice({ kind: "error", text: msg });
    } finally {
      setBusy(false);
    }
  };

  const handleTogglePause = async () => {
    if (!status) return;
    setBusy(true);
    setNotice(null);
    try {
      const res =
        status.status === "PAUSED"
          ? await api.resumeRun(adminToken, status.epoch)
          : await api.pauseRun(adminToken, status.epoch);
      setNotice({
        kind: "success",
        text: `Run status updated to ${res.status} at ${res.business_time}.`,
      });
      await onRefresh();
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Pause/resume failed";
      setNotice({ kind: "error", text: msg });
    } finally {
      setBusy(false);
    }
  };

  const handleValidate = async () => {
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.getValidation(adminToken);
      setValidation(res);
      setNotice({
        kind: res.overall_status === "PASS" ? "success" : "error",
        text: `Integrity validation completed: ${res.checks_passed} passed, ${res.checks_failed} failed.`,
      });
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Validation failed";
      setNotice({ kind: "error", text: msg });
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async () => {
    if (!status) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.reset(adminToken, status.epoch, confirmText.trim());
      setResetOpen(false);
      setConfirmText("");
      setValidation(null);
      setNotice({
        kind: "success",
        text: `Environment reset to EMPTY (archived ${res.archived_run_id ?? "none"}, epoch ${res.epoch}).`,
      });
      await onRefresh();
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Reset failed";
      setNotice({ kind: "error", text: msg });
    } finally {
      setBusy(false);
    }
  };

  const counts = status?.counts ?? {};
  const totalRecords = Object.values(counts).reduce((acc, n) => acc + n, 0);

  return (
    <div>
      {notice && (
        <div className={`alert ${notice.kind === "success" ? "alert-success" : "alert-error"}`}>
          {notice.text}
        </div>
      )}

      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Environment Status</div>
          <div className="stat-value">
            {status ? <StatusBadge status={status.status} /> : "Loading..."}
          </div>
          <div className="stat-hint">Active run: {status?.run_id ?? "None"}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Epoch / Stage</div>
          <div className="stat-value mono">
            E{status?.epoch ?? 0} / S0{status?.implemented_stage ?? 5}
          </div>
          <div className="stat-hint">Config: {status?.active_config_id ?? "Default preset"}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Synthetic Clock (UTC)</div>
          <div className="stat-value mono" style={{ fontSize: "15px" }}>
            {status?.business_time ?? "—"}
          </div>
          <div className="stat-hint">Independent of host wall time</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Source Records</div>
          <div className="stat-value">{totalRecords}</div>
          <div className="stat-hint">Across Stage 01–05 source schemas</div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Environment Controls</h2>
            <p className="card-sub">
              Select a configuration revision (Canonical or Custom Goods) and initialize, verify source integrity, or reset explicitly.
            </p>
          </div>
          <div className="btn-row">
            <select
              aria-label="Configuration revision"
              value={selectedConfigId}
              onChange={(e) => setSelectedConfigId(e.target.value)}
              disabled={busy || !status || status.status !== "EMPTY"}
              style={{
                border: "1px solid var(--border-strong)",
                borderRadius: "6px",
                padding: "7px 10px",
                fontSize: "13px",
                background: "#fff",
              }}
            >
              <option value="">Default Canonical (CFG-CANONICAL-R1)</option>
              {configs.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.id} (rev {c.revision} · {c.mode ?? "CANONICAL"})
                </option>
              ))}
            </select>
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy || !status || status.status !== "EMPTY"}
              onClick={() => handleInitialize(5)}
            >
              {busy ? "Working..." : "Initialize"}
            </button>
            <button
              type="button"
              className="btn"
              disabled={busy || !status || status.status === "EMPTY"}
              onClick={handleTogglePause}
            >
              {status?.status === "PAUSED" ? "Resume Clock" : "Pause Clock"}
            </button>
            <button
              type="button"
              className="btn"
              disabled={busy || !status}
              onClick={handleValidate}
            >
              Run Integrity Check
            </button>
            <button
              type="button"
              className="btn btn-danger"
              disabled={busy || !status || status.status === "EMPTY"}
              onClick={() => setResetOpen(true)}
            >
              Reset Environment
            </button>
            <button
              type="button"
              className="btn"
              disabled={busy}
              onClick={() => onNavigate("events")}
            >
              Open Events
            </button>
            <button
              type="button"
              className="btn"
              disabled={busy}
              onClick={() => onNavigate("explorer")}
            >
              Open Explorer
            </button>
          </div>
        </div>

        <div className="alert alert-info" style={{ marginBottom: 0 }}>
          Active Stage 05 baseline covers Goods &amp; Quality/Replacements (<span className="mono">RR-1002</span>), Services (EAM/WFM), Rebate &amp; Recovery (<span className="mono">CLM-3001</span>), simulated EML attachments (no external SMTP), versioned configs/templates, and Custom Goods runs. No SCC compliance findings are computed here.
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Source Resource Counts</h2>
            <p className="card-sub">Live row counts queried directly from PostgreSQL.</p>
          </div>
          <button type="button" className="btn btn-sm" onClick={onRefresh} disabled={busy}>
            Refresh
          </button>
        </div>
        <div className="counts-grid">
          {Object.entries(counts).map(([table, value]) => (
            <div className="count-item" key={table}>
              <span className="count-name">{table}</span>
              <span className="count-val">{value}</span>
            </div>
          ))}
        </div>
      </div>

      {validation && (
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Source Integrity Validation</h2>
              <p className="card-sub">
                Cross-table invariants, contract facts hashes, document link resolution, and SHA-256 file verification.
              </p>
            </div>
            <StatusBadge status={validation.overall_status} />
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Check</th>
                  <th>Status</th>
                  <th>Description</th>
                  <th>Violations</th>
                </tr>
              </thead>
              <tbody>
                {validation.checks.map((c) => (
                  <tr key={c.check}>
                    <td className="mono">{c.check}</td>
                    <td>
                      <StatusBadge status={c.status} />
                    </td>
                    <td>{c.message}</td>
                    <td className="mono">{c.violations.length ? c.violations.join(", ") : "None"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Run History</h2>
            <p className="card-sub">Immutable run epochs persisted in PostgreSQL.</p>
          </div>
        </div>
        {runs.length === 0 ? (
          <div className="empty-state">No runs initialized yet. Click "Initialize" to load a configuration baseline.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Run ID</th>
                  <th>Epoch</th>
                  <th>Status</th>
                  <th>Config</th>
                  <th>Seed</th>
                  <th>Business Time</th>
                  <th>Ledger Changes</th>
                  <th>Started At</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.id}>
                    <td className="mono">{r.id}</td>
                    <td className="mono">{r.epoch}</td>
                    <td>
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="mono">{r.config_id}</td>
                    <td className="mono">{r.seed}</td>
                    <td className="mono">{r.business_time}</td>
                    <td>{r.source_changes_count}</td>
                    <td className="mono">{r.started_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {resetOpen && status && (
        <Modal
          title="Confirm Guarded Mock Reset"
          onClose={() => {
            setResetOpen(false);
            setConfirmText("");
          }}
        >
          <div className="alert alert-warn">
            Reset deletes all mock source records for epoch <strong>{status.epoch}</strong>, removes only{" "}
            <span className="mono">epoch_{status.epoch}/</span> rendered files inside <span className="mono">STORAGE_ROOT</span>, and archives the run. The next initialization increments the epoch.
          </div>
          <div className="field">
            <label htmlFor="reset-confirm-input">
              Type <span className="mono">RESET KAW MOCK</span> to confirm:
            </label>
            <input
              id="reset-confirm-input"
              value={confirmText}
              onChange={(e) => setConfirmText(e.target.value)}
              placeholder="RESET KAW MOCK"
              autoComplete="off"
            />
          </div>
          <div className="btn-row">
            <button
              type="button"
              className="btn btn-danger"
              disabled={busy || confirmText.trim() !== "RESET KAW MOCK"}
              onClick={handleReset}
            >
              {busy ? "Resetting..." : "Confirm Reset"}
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => {
                setResetOpen(false);
                setConfirmText("");
              }}
            >
              Cancel
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
