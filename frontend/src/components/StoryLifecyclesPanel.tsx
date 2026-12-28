import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";
import { Modal } from "./Modal";
import { StatusBadge } from "./StatusBadge";

interface StorySummary {
  story_id: string;
  story_type: string;
  title: string;
  pack_id: string;
  contract_id: string;
  supplier_name: string;
  scope: string;
  lifecycle_count: number;
  triggerable_count: number;
}

interface EligibleTrigger {
  trigger: string;
  from: string[];
  to: string;
  evidence: string | null;
  desc: string;
}

interface LifecycleHistoryItem {
  seq: number;
  trigger: string;
  from_state: string | null;
  to_state: string;
  evidence_profile: string | null;
  note: string;
  executed_at: string;
}

interface LifecycleInstance {
  lifecycle_id: string;
  story_id: string;
  story_type: string;
  pack_id: string;
  contract_id: string;
  supplier_name: string;
  scope: string;
  current_state: string;
  is_terminal: boolean;
  updated_at: string;
  triggerable: boolean;
  eligible_triggers: EligibleTrigger[];
  history: LifecycleHistoryItem[];
}

interface StoryLifecyclesPanelProps {
  adminToken: string;
}

export function StoryLifecyclesPanel({ adminToken }: StoryLifecyclesPanelProps) {
  const [stories, setStories] = useState<StorySummary[]>([]);
  const [lifecycles, setLifecycles] = useState<LifecycleInstance[]>([]);
  const [selectedStoryId, setSelectedStoryId] = useState<string>("");
  const [triggerableOnly, setTriggerableOnly] = useState<boolean>(true);
  const [selectedLifecycleId, setSelectedLifecycleId] = useState<string>("");
  const [triggerNote, setTriggerNote] = useState<string>("");
  const [busy, setBusy] = useState<boolean>(false);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [newOpen, setNewOpen] = useState<boolean>(false);
  const [newStoryId, setNewStoryId] = useState<string>("");
  const [newScope, setNewScope] = useState<string>("");

  const loadAll = useCallback(async () => {
    try {
      await api.lifecycleSyncPacks(adminToken).catch(() => {});
      const [sRes, lRes] = await Promise.all([
        api.lifecycleStories(adminToken),
        api.lifecycleList(adminToken, {
          story_id: selectedStoryId || undefined,
          triggerable_only: triggerableOnly,
        }),
      ]);
      setStories(sRes.stories);
      setLifecycles(lRes.lifecycles);
      if (sRes.stories.length > 0 && !newStoryId) {
        setNewStoryId(sRes.stories[0].story_id);
      }
      if (lRes.lifecycles.length > 0) {
        const stillExists = lRes.lifecycles.some((x) => x.lifecycle_id === selectedLifecycleId);
        if (!stillExists) {
          setSelectedLifecycleId(lRes.lifecycles[0].lifecycle_id);
        }
      } else {
        setSelectedLifecycleId("");
      }
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load story lifecycles";
      setNotice({ kind: "error", text: msg });
    }
  }, [adminToken, selectedStoryId, triggerableOnly, selectedLifecycleId, newStoryId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const activeLifecycle =
    lifecycles.find((lc) => lc.lifecycle_id === selectedLifecycleId) ?? lifecycles[0] ?? null;

  const handleFire = async (triggerCode: string) => {
    if (!activeLifecycle) return;
    setBusy(true);
    setNotice(null);
    try {
      const updated = (await api.lifecycleFireTrigger(
        adminToken,
        activeLifecycle.lifecycle_id,
        triggerCode,
        triggerNote,
      )) as unknown as LifecycleInstance;
      setTriggerNote("");
      setNotice({
        kind: "success",
        text: `${activeLifecycle.lifecycle_id}: ${triggerCode} → ${updated.current_state}${updated.is_terminal ? " (complete)" : ""}`,
      });
      await loadAll();
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Trigger execution failed";
      setNotice({ kind: "error", text: msg });
    } finally {
      setBusy(false);
    }
  };

  const handleCreateLifecycle = async () => {
    if (!newStoryId) return;
    setBusy(true);
    setNotice(null);
    try {
      const created = (await api.lifecycleCreate(
        adminToken,
        newStoryId,
        newScope,
      )) as unknown as LifecycleInstance;
      setNewOpen(false);
      setNewScope("");
      setSelectedStoryId(newStoryId);
      setSelectedLifecycleId(created.lifecycle_id);
      setNotice({
        kind: "success",
        text: `Started ${created.lifecycle_id} under ${newStoryId}.`,
      });
      await loadAll();
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to start new cycle";
      setNotice({ kind: "error", text: msg });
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

      <div className="alert alert-info" style={{ marginBottom: 12 }}>
        These contract lifecycles run from the packs generated in <strong>Document Library</strong> and create supporting PDFs when triggered. The second tab (<strong>Scheduled Events &amp; Synthetic Clock</strong>) runs the separate baseline fixture queue in PostgreSQL — they are not yet merged into one unified store.
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Business Stories &amp; Triggerable Lifecycles</h2>
            <p className="card-sub">
              Pick a contract or maintenance story, choose one of its cycles, and run an available step manually.
            </p>
          </div>
          <div className="btn-row">
            <button
              type="button"
              className="btn btn-sm btn-primary"
              disabled={busy || stories.length === 0}
              onClick={() => setNewOpen(true)}
            >
              + Start New Cycle
            </button>
          </div>
        </div>

        <div className="grid-3" style={{ alignItems: "end", marginBottom: 14 }}>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="story-filter">Filter by Business Story / Contract</label>
            <select
              id="story-filter"
              value={selectedStoryId}
              onChange={(e) => setSelectedStoryId(e.target.value)}
            >
              <option value="">All Business Stories ({stories.length})</option>
              {stories.map((s) => (
                <option key={s.story_id} value={s.story_id}>
                  {s.story_id} · {s.contract_id} · {s.story_type} ({s.triggerable_count}/{s.lifecycle_count} triggerable)
                </option>
              ))}
            </select>
          </div>
          <div className="field" style={{ marginBottom: 0 }}>
            <label style={{ display: "flex", alignItems: "center", gap: 8, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={triggerableOnly}
                onChange={(e) => setTriggerableOnly(e.target.checked)}
                style={{ width: "auto" }}
              />
              Show available triggerable lifecycles only
            </label>
          </div>
          <div className="btn-row" style={{ justifyContent: "flex-end" }}>
            <button type="button" className="btn btn-sm" disabled={busy} onClick={loadAll}>
              Refresh
            </button>
          </div>
        </div>

        {lifecycles.length === 0 ? (
          <div className="empty-state">
            No matching lifecycles found. Uncheck &quot;triggerable only&quot; or click <strong>+ New Lifecycle</strong> / <strong>Sync Packs</strong>.
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Lifecycle ID</th>
                  <th>Story ID</th>
                  <th>Type</th>
                  <th>Contract</th>
                  <th>Scope</th>
                  <th>State</th>
                  <th>Eligible Triggers</th>
                  <th>Select</th>
                </tr>
              </thead>
              <tbody>
                {lifecycles.map((lc) => {
                  const isSelected = activeLifecycle?.lifecycle_id === lc.lifecycle_id;
                  return (
                    <tr
                      key={lc.lifecycle_id}
                      style={{ background: isSelected ? "#eff6ff" : undefined }}
                    >
                      <td className="mono">{lc.lifecycle_id}</td>
                      <td className="mono">{lc.story_id}</td>
                      <td className="mono">{lc.story_type}</td>
                      <td className="mono">{lc.contract_id}</td>
                      <td>{lc.scope}</td>
                      <td>
                        <StatusBadge status={lc.is_terminal ? "SUCCEEDED" : "ACTIVE"} />{" "}
                        <span className="mono" style={{ fontSize: "12px" }}>{lc.current_state}</span>
                      </td>
                      <td className="mono">{lc.eligible_triggers.length}</td>
                      <td>
                        <button
                          type="button"
                          className={`btn btn-sm ${isSelected ? "btn-primary" : ""}`}
                          onClick={() => setSelectedLifecycleId(lc.lifecycle_id)}
                        >
                          {isSelected ? "Selected" : "Select"}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {activeLifecycle && (
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">
                Manual Trigger Control — <span className="mono">{activeLifecycle.lifecycle_id}</span>
              </h2>
              <p className="card-sub">
                Story <span className="mono">{activeLifecycle.story_id}</span> · Contract{" "}
                <span className="mono">{activeLifecycle.contract_id}</span> · Supplier:{" "}
                {activeLifecycle.supplier_name} · Current State:{" "}
                <strong className="mono">{activeLifecycle.current_state}</strong>
              </p>
            </div>
            <StatusBadge status={activeLifecycle.triggerable ? "READY" : "SUCCEEDED"} />
          </div>

          <div className="field">
            <label htmlFor="manual-trigger-note">Optional Execution Note</label>
            <input
              id="manual-trigger-note"
              value={triggerNote}
              onChange={(e) => setTriggerNote(e.target.value)}
              placeholder="e.g. Manual step execution for demo verification"
            />
          </div>

          {activeLifecycle.eligible_triggers.length === 0 ? (
            <div className="alert alert-info" style={{ marginBottom: 14 }}>
              This lifecycle is in terminal state <strong className="mono">{activeLifecycle.current_state}</strong>; no further triggers are eligible. Create a new lifecycle under <span className="mono">{activeLifecycle.story_id}</span> to run another cycle.
            </div>
          ) : (
            <div className="table-wrap" style={{ marginBottom: 16 }}>
              <table>
                <thead>
                  <tr>
                    <th>Trigger</th>
                    <th>Next State</th>
                    <th>Evidence Doc</th>
                    <th>Description</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {activeLifecycle.eligible_triggers.map((tr) => (
                    <tr key={tr.trigger}>
                      <td className="mono">{tr.trigger}</td>
                      <td className="mono">{tr.to}</td>
                      <td className="mono">{tr.evidence ?? "—"}</td>
                      <td>{tr.desc}</td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          disabled={busy}
                          onClick={() => handleFire(tr.trigger)}
                        >
                          Trigger Now
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <h3 className="card-title" style={{ fontSize: "14px", marginBottom: 8 }}>
            Transition History ({activeLifecycle.history.length})
          </h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>Trigger</th>
                  <th>Transition</th>
                  <th>Evidence</th>
                  <th>Note</th>
                  <th>Executed At (UTC)</th>
                </tr>
              </thead>
              <tbody>
                {activeLifecycle.history.map((h) => (
                  <tr key={h.seq}>
                    <td className="mono">{h.seq}</td>
                    <td className="mono">{h.trigger}</td>
                    <td className="mono">
                      {h.from_state ?? "—"} → {h.to_state}
                    </td>
                    <td className="mono">{h.evidence_profile ?? "—"}</td>
                    <td>{h.note}</td>
                    <td className="mono">{h.executed_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {newOpen && (
        <Modal
          title="Create New Lifecycle Instance"
          onClose={() => {
            setNewOpen(false);
            setNewScope("");
          }}
        >
          <div className="field">
            <label htmlFor="new-lc-story">Business Story</label>
            <select
              id="new-lc-story"
              value={newStoryId}
              onChange={(e) => setNewStoryId(e.target.value)}
            >
              {stories.map((s) => (
                <option key={s.story_id} value={s.story_id}>
                  {s.story_id} · {s.title}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="new-lc-scope">Lifecycle Scope / Label</label>
            <input
              id="new-lc-scope"
              value={newScope}
              onChange={(e) => setNewScope(e.target.value)}
              placeholder="e.g. Order Cycle 3 / Work Order WO-2026-09"
            />
          </div>
          <div className="btn-row">
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy || !newStoryId}
              onClick={handleCreateLifecycle}
            >
              Create Lifecycle
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => {
                setNewOpen(false);
                setNewScope("");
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
