import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";
import { Modal } from "../components/Modal";
import { StatusBadge } from "../components/StatusBadge";
import { StoryLifecyclesPanel } from "../components/StoryLifecyclesPanel";
import type { EventItem, EventsListResponse } from "../types";

interface EventsPageProps {
  adminToken: string;
  onRefresh: () => Promise<void>;
}

const CHECKPOINTS = [
  { label: "Dec 20 09:00 (INV-1002)", value: "2026-12-20T09:00:00Z" },
  { label: "Dec 20 09:10 (Email +10m)", value: "2026-12-20T09:10:00Z" },
  { label: "Dec 20 12:00 (Repl 20)", value: "2026-12-20T12:00:00Z" },
  { label: "Dec 20 13:00 (Svc Evid +24h)", value: "2026-12-20T13:00:00Z" },
  { label: "Dec 24 09:00 (Rebate Apply)", value: "2026-12-24T09:00:00Z" },
  { label: "Dec 27 09:00 (Past Due)", value: "2026-12-27T09:00:00Z" },
  { label: "Dec 29 09:00 (Late Repl 30)", value: "2026-12-29T09:00:00Z" },
];

export function EventsPage({ adminToken, onRefresh }: EventsPageProps) {
  const [activeTab, setActiveTab] = useState<"lifecycles" | "scheduled">("lifecycles");
  const [data, setData] = useState<EventsListResponse | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [targetTime, setTargetTime] = useState<string>("2026-12-20T09:10:00Z");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<EventItem | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await api.getEvents(adminToken, statusFilter || undefined);
      setData(res);
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load events";
      setNotice({ kind: "error", text: msg });
    }
  }, [adminToken, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleExecute = async (eventKey: string) => {
    if (!data) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.executeEvent(adminToken, data.epoch, eventKey);
      const ex = res.execution;
      setNotice({
        kind: "success",
        text: `${ex.event_key} -> ${ex.status}${ex.idempotent_replay ? " (idempotent replay)" : ""}${ex.enqueued.length ? `; enqueued: ${ex.enqueued.join(", ")}` : ""}`,
      });
      await Promise.all([load(), onRefresh()]);
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Execution failed";
      setNotice({ kind: "error", text: msg });
      await load();
    } finally {
      setBusy(false);
    }
  };

  const handleAdvance = async (toValue: string) => {
    if (!data) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.advanceClock(adminToken, data.epoch, toValue.trim());
      const names = res.executions.map((e) => `${e.event_key}(${e.result_id ?? "ok"})`);
      setNotice({
        kind: "success",
        text: `Clock advanced to ${res.business_time}. Executed ${res.executions.length} event(s)${names.length ? `: ${names.join(", ")}` : ""}.`,
      });
      setTargetTime(res.business_time);
      await Promise.all([load(), onRefresh()]);
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Clock advance failed";
      setNotice({ kind: "error", text: msg });
      await load();
    } finally {
      setBusy(false);
    }
  };

  const handleTogglePause = async () => {
    if (!data) return;
    setBusy(true);
    setNotice(null);
    try {
      const res =
        data.run_status === "PAUSED"
          ? await api.resumeRun(adminToken, data.epoch)
          : await api.pauseRun(adminToken, data.epoch);
      setNotice({
        kind: "success",
        text: `Run status is now ${res.status} (clock ${res.business_time}).`,
      });
      await Promise.all([load(), onRefresh()]);
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Pause/resume failed";
      setNotice({ kind: "error", text: msg });
    } finally {
      setBusy(false);
    }
  };

  const events = data?.events ?? [];
  const rules = data?.event_rules ?? [];
  const isEmpty = !data || data.run_status === "EMPTY";

  return (
    <div>
      <div className="tabs" role="tablist" aria-label="Events and triggers views" style={{ marginBottom: 16 }}>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "lifecycles"}
          className={`tab-btn ${activeTab === "lifecycles" ? "active" : ""}`}
          onClick={() => setActiveTab("lifecycles")}
        >
          Story Lifecycles &amp; Manual Triggers
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "scheduled"}
          className={`tab-btn ${activeTab === "scheduled" ? "active" : ""}`}
          onClick={() => setActiveTab("scheduled")}
        >
          Scheduled Events &amp; Synthetic Clock
        </button>
      </div>

      {activeTab === "lifecycles" ? (
        <StoryLifecyclesPanel adminToken={adminToken} />
      ) : (
        <>
          {notice && (
            <div className={`alert ${notice.kind === "success" ? "alert-success" : "alert-error"}`}>
              {notice.text}
            </div>
          )}

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Synthetic Clock &amp; Simulation Control</h2>
            <p className="card-sub">
              Advance the business clock monotonically to execute due events in chronological order (no host-time triggers, no real SMTP).
            </p>
          </div>
          {data && <StatusBadge status={data.run_status} />}
        </div>

        <div className="grid-3" style={{ alignItems: "end", marginBottom: 14 }}>
          <div className="field" style={{ marginBottom: 0 }}>
            <label>Current Business Clock (UTC)</label>
            <input className="mono" value={data?.business_time ?? "Not initialized"} readOnly />
          </div>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="clock-target">Advance Clock To (UTC ISO-8601)</label>
            <input
              id="clock-target"
              className="mono"
              value={targetTime}
              onChange={(e) => setTargetTime(e.target.value)}
              placeholder="2026-12-20T09:10:00Z"
            />
          </div>
          <div className="btn-row">
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy || isEmpty || data?.run_status === "PAUSED"}
              onClick={() => handleAdvance(targetTime)}
            >
              Advance Clock
            </button>
            <button
              type="button"
              className="btn"
              disabled={busy || isEmpty}
              onClick={handleTogglePause}
            >
              {data?.run_status === "PAUSED" ? "Resume" : "Pause"}
            </button>
            <button type="button" className="btn btn-sm" onClick={load} disabled={busy}>
              Refresh
            </button>
          </div>
        </div>

        <div className="btn-row">
          <span className="field-help" style={{ fontWeight: 600 }}>Quick Checkpoints:</span>
          {CHECKPOINTS.map((cp) => (
            <button
              key={cp.value}
              type="button"
              className="btn btn-sm"
              disabled={busy || isEmpty || data?.run_status === "PAUSED"}
              onClick={() => handleAdvance(cp.value)}
            >
              {cp.label}
            </button>
          ))}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Scheduled &amp; Executed Events</h2>
            <p className="card-sub">
              Showing {events.length} event(s) for epoch <span className="mono">{data?.epoch ?? 0}</span>.
            </p>
          </div>
          <div className="tabs" style={{ marginBottom: 0 }}>
            {["", "PENDING", "SUCCEEDED", "FAILED", "CANCELLED"].map((st) => (
              <button
                key={st || "ALL"}
                type="button"
                className={`btn btn-sm ${statusFilter === st ? "btn-primary" : ""}`}
                onClick={() => setStatusFilter(st)}
              >
                {st || "ALL"}
              </button>
            ))}
          </div>
        </div>

        {isEmpty ? (
          <div className="empty-state">Initialize the environment from Overview to schedule events.</div>
        ) : events.length === 0 ? (
          <div className="empty-state">No events match the selected filter.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Event Key</th>
                  <th>Type</th>
                  <th>Due At (UTC)</th>
                  <th>Status</th>
                  <th>Attempts</th>
                  <th>Executed At</th>
                  <th>Error</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {events.map((ev) => {
                  const isDue =
                    data?.business_time !== null &&
                    data?.business_time !== undefined &&
                    ev.due_at <= data.business_time;
                  return (
                    <tr key={ev.id}>
                      <td className="mono">{ev.event_key}</td>
                      <td className="mono">{ev.event_type}</td>
                      <td className="mono">{ev.due_at}</td>
                      <td>
                        <StatusBadge status={ev.status} />
                      </td>
                      <td>{ev.attempts}</td>
                      <td className="mono">{ev.executed_at ?? "—"}</td>
                      <td style={{ color: ev.last_error ? "#b91c1c" : undefined }}>
                        {ev.last_error ?? "—"}
                      </td>
                      <td>
                        <div className="btn-row" style={{ flexWrap: "nowrap" }}>
                          <button
                            type="button"
                            className="btn btn-sm btn-primary"
                            disabled={busy || (ev.status !== "SUCCEEDED" && !isDue)}
                            onClick={() => handleExecute(ev.event_key)}
                          >
                            {ev.status === "SUCCEEDED" ? "Replay" : "Execute"}
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={() => setSelectedEvent(ev)}
                          >
                            Payload
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Active Trigger Rules (Run Snapshot)</h2>
            <p className="card-sub">Edit rule delay/enable settings for future runs under Enterprise Configuration.</p>
          </div>
          <span className="badge badge-neutral">LOCKED</span>
        </div>
        {rules.length === 0 ? (
          <div className="empty-state">No active config rules loaded.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Key</th>
                  <th>Trigger Event</th>
                  <th>Condition</th>
                  <th>Action</th>
                  <th>Template</th>
                  <th>Delay (min)</th>
                  <th>Enabled</th>
                </tr>
              </thead>
              <tbody>
                {rules.map((r) => (
                  <tr key={r.key}>
                    <td className="mono">{r.key}</td>
                    <td className="mono">{r.event_type}</td>
                    <td className="mono">{JSON.stringify(r.condition)}</td>
                    <td className="mono">{r.action}</td>
                    <td className="mono">{r.template_key}</td>
                    <td className="mono">{r.delay_minutes}</td>
                    <td>
                      <StatusBadge status={r.enabled ? "ACTIVE" : "PAUSED"} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedEvent && (
        <Modal
          title={`Event Payload — ${selectedEvent.event_key}`}
          onClose={() => setSelectedEvent(null)}
        >
          <div className="kv-grid" style={{ marginBottom: 12 }}>
            <div className="kv-key">Event ID</div>
            <div className="mono">{selectedEvent.id}</div>
            <div className="kv-key">Type</div>
            <div className="mono">{selectedEvent.event_type}</div>
            <div className="kv-key">Due At</div>
            <div className="mono">{selectedEvent.due_at}</div>
            <div className="kv-key">Config Revision</div>
            <div className="mono">{selectedEvent.config_id}</div>
          </div>
          <div className="code-box">{JSON.stringify(selectedEvent.payload, null, 2)}</div>
        </Modal>
      )}
        </>
      )}
    </div>
  );
}
