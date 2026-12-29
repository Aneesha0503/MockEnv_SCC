import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";

interface EventsPageProps {
  adminToken: string;
  onRefresh: () => void;
}

type V4EventItem = {
  key: string;
  title: string;
  domain: string;
  scenario: string;
  description: string;
  status: string;
};

export function EventsPage({ adminToken: _adminToken }: EventsPageProps) {
  const [events, setEvents] = useState<V4EventItem[]>([]);
  const [businessTime, setBusinessTime] = useState("2026-06-30T23:59:59Z");
  const [clockTarget, setClockTarget] = useState("2026-07-15T09:00:00Z");
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const loadEvents = useCallback(async () => {
    try {
      const res = await api.getV4Events();
      setEvents(res.events);
      setBusinessTime(res.business_time);
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load v4 events",
      });
    }
  }, []);

  useEffect(() => {
    void loadEvents();
  }, [loadEvents]);

  const handleExecute = async (key: string) => {
    setBusy(key);
    setNotice(null);
    try {
      const res = await api.executeV4Event(key);
      setNotice({
        kind: "success",
        text: res.already_executed
          ? `${key} was already executed (idempotent skip — zero duplicate rows).`
          : `Executed ${key}: ${JSON.stringify(res.details ?? {})}`,
      });
      await loadEvents();
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : `Failed to execute ${key}`,
      });
    } finally {
      setBusy(null);
    }
  };

  const handleAdvanceClock = async () => {
    setBusy("CLOCK");
    setNotice(null);
    try {
      const res = await api.advanceV4Clock(clockTarget);
      setBusinessTime(res.business_time);
      setNotice({ kind: "success", text: `Synthetic v4 clock advanced to ${res.business_time}.` });
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to advance clock",
      });
    } finally {
      setBusy(null);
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
            <h2 className="card-title">Synthetic Business Clock (v4)</h2>
            <p className="card-sub">
              Current synthetic time: <strong className="mono">{businessTime}</strong> (independent of host clock)
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
            <input
              type="text"
              className="mono"
              value={clockTarget}
              onChange={(e) => setClockTarget(e.target.value)}
              style={{ minWidth: "220px" }}
              aria-label="Target clock timestamp"
            />
            <button type="button" className="btn btn-sm btn-primary" onClick={() => void handleAdvanceClock()} disabled={busy !== null}>
              Advance Clock
            </button>
          </div>
        </div>
      </div>

      <div className="card" style={{ marginTop: "1rem" }}>
        <div className="card-header">
          <div>
            <h2 className="card-title">SCC v4 Enterprise Events &amp; Triggers</h2>
            <p className="card-sub">
              Idempotent triggers modifying <span className="mono">scc_v4_mock</span> source tables with append-only audit trail in <span className="mono">platform.audit_events</span>.
            </p>
          </div>
          <button type="button" className="btn btn-sm" onClick={() => void loadEvents()} disabled={busy !== null}>
            Refresh
          </button>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Event</th>
                <th>Domain</th>
                <th>Scenario</th>
                <th>Description</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {events.map((ev) => (
                <tr key={ev.key}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{ev.title}</div>
                    <div className="mono" style={{ fontSize: "0.75rem", color: "#64748b" }}>{ev.key}</div>
                  </td>
                  <td className="mono">{ev.domain}</td>
                  <td className="mono">{ev.scenario}</td>
                  <td style={{ fontSize: "0.85rem" }}>{ev.description}</td>
                  <td>
                    <span
                      className="mono"
                      style={{
                        fontSize: "0.75rem",
                        padding: "0.15rem 0.5rem",
                        borderRadius: "999px",
                        background: ev.status === "executed" ? "#dcfce7" : "#f1f5f9",
                        color: ev.status === "executed" ? "#166534" : "#334155",
                        fontWeight: 600,
                      }}
                    >
                      {ev.status}
                    </span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className={`btn btn-sm ${ev.status === "executed" ? "" : "btn-primary"}`}
                      onClick={() => void handleExecute(ev.key)}
                      disabled={busy !== null}
                    >
                      {busy === ev.key ? "Running..." : ev.status === "executed" ? "Re-run (idempotent)" : "Execute"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
