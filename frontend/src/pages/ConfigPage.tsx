import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { AdminConfig, ConfigValidationResult } from "../types";

interface ConfigPageProps {
  adminToken: string;
}

const DEFAULT_CUSTOM_GOODS = {
  mode: "CUSTOM_GOODS",
  plant_id: "PL-01",
  supplier_id: "SUP-001",
  quantity: 500,
  accepted_quantity: 450,
  contract_price: "2200.00",
  po_price: "2300.00",
  invoice_price: "2300.00",
  replacement_days: 10,
  business_start: "2026-12-20T09:00:00Z",
  seed: 12345,
  email_enabled: true,
  email_delay_minutes: 10,
};

export function ConfigPage({ adminToken }: ConfigPageProps) {
  const [configs, setConfigs] = useState<AdminConfig[]>([]);
  const [mode, setMode] = useState<"CANONICAL" | "CUSTOM_GOODS">("CANONICAL");
  const [jsonText, setJsonText] = useState("");
  const [customForm, setCustomForm] = useState<typeof DEFAULT_CUSTOM_GOODS>(DEFAULT_CUSTOM_GOODS);
  const [validation, setValidation] = useState<ConfigValidationResult | null>(null);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const loadConfigs = useCallback(async () => {
    try {
      const res = await api.getConfigs(adminToken);
      setConfigs(res.configs);
      const canonical = res.configs.find((c) => c.mode === "CANONICAL") ?? res.configs[0];
      if (canonical) {
        setJsonText((prev) => prev || JSON.stringify(canonical.body, null, 2));
      }
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load configs",
      });
    }
  }, [adminToken]);

  useEffect(() => {
    void loadConfigs();
  }, [loadConfigs]);

  const latestRevision = configs.length > 0 ? Math.max(...configs.map((c) => c.revision)) : 1;

  const getDraftBody = (): Record<string, unknown> | null => {
    if (mode === "CUSTOM_GOODS") {
      return { ...customForm };
    }
    try {
      return JSON.parse(jsonText) as Record<string, unknown>;
    } catch {
      setNotice({ kind: "error", text: "Canonical JSON syntax is invalid." });
      return null;
    }
  };

  const handleValidate = async () => {
    const draft = getDraftBody();
    if (!draft) return;
    setBusy(true);
    setNotice(null);
    setValidation(null);
    try {
      const res = await api.validateConfig(adminToken, draft);
      setValidation(res);
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Validation request failed",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleSave = async () => {
    const draft = getDraftBody();
    if (!draft) return;
    setBusy(true);
    setNotice(null);
    setValidation(null);
    try {
      const saved = await api.saveConfig(adminToken, draft, latestRevision);
      setNotice({
        kind: "success",
        text: `Saved immutable configuration ${saved.id} (revision ${saved.revision}, mode ${saved.mode}). Future runs can select it from Overview.`,
      });
      await loadConfigs();
    } catch (err) {
      if (err instanceof HttpApiError) {
        setNotice({ kind: "error", text: `${err.code}: ${err.message}` });
        if (err.details.length > 0) {
          setValidation({
            valid: false,
            errors: err.details.map((d) => ({ path: d.path ?? "$", message: d.message ?? "" })),
            warnings: [],
            derived: {},
          });
        }
      } else {
        setNotice({ kind: "error", text: "Failed to save configuration revision." });
      }
    } finally {
      setBusy(false);
    }
  };

  const derivedRejected = customForm.quantity - customForm.accepted_quantity;

  return (
    <div>
      {notice && (
        <div className={`alert ${notice.kind === "success" ? "alert-success" : "alert-error"}`}>
          {notice.text}
        </div>
      )}

      <div className="alert alert-info">
        Stage 05 enables versioned configuration saves. Edits affect <strong>future</strong> initializations only — persisted contracts, source records, and documents are never rewritten.
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Create or Validate Configuration Revision</h2>
            <p className="card-sub">
              Latest saved revision: <span className="mono">{latestRevision}</span>
            </p>
          </div>
          <div className="tabs" style={{ marginBottom: 0 }}>
            <button
              type="button"
              className={`tab-btn ${mode === "CANONICAL" ? "active" : ""}`}
              onClick={() => {
                setMode("CANONICAL");
                setValidation(null);
              }}
            >
              Canonical Preset
            </button>
            <button
              type="button"
              className={`tab-btn ${mode === "CUSTOM_GOODS" ? "active" : ""}`}
              onClick={() => {
                setMode("CUSTOM_GOODS");
                setValidation(null);
              }}
            >
              Custom Goods
            </button>
          </div>
        </div>

        {mode === "CUSTOM_GOODS" ? (
          <div className="grid-3">
            <div className="field">
              <label htmlFor="cg-plant">Plant</label>
              <select
                id="cg-plant"
                value={customForm.plant_id}
                onChange={(e) => setCustomForm((f) => ({ ...f, plant_id: e.target.value }))}
              >
                <option value="PL-01">PL-01 (Central Assembly)</option>
                <option value="PL-02">PL-02 (Powertrain)</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="cg-qty">Ordered / Received Quantity</label>
              <input
                id="cg-qty"
                type="number"
                min={1}
                max={100000}
                value={customForm.quantity}
                onChange={(e) => setCustomForm((f) => ({ ...f, quantity: Number(e.target.value) }))}
              />
            </div>
            <div className="field">
              <label htmlFor="cg-acc">Accepted Quantity</label>
              <input
                id="cg-acc"
                type="number"
                min={0}
                max={100000}
                value={customForm.accepted_quantity}
                onChange={(e) => setCustomForm((f) => ({ ...f, accepted_quantity: Number(e.target.value) }))}
              />
              <span className="field-help">Derived rejected: {derivedRejected}</span>
            </div>
            <div className="field">
              <label htmlFor="cg-cprice">Contract Unit Price (INR)</label>
              <input
                id="cg-cprice"
                className="mono"
                value={customForm.contract_price}
                onChange={(e) => setCustomForm((f) => ({ ...f, contract_price: e.target.value }))}
              />
            </div>
            <div className="field">
              <label htmlFor="cg-pprice">PO Unit Price (INR)</label>
              <input
                id="cg-pprice"
                className="mono"
                value={customForm.po_price}
                onChange={(e) => setCustomForm((f) => ({ ...f, po_price: e.target.value }))}
              />
            </div>
            <div className="field">
              <label htmlFor="cg-iprice">Invoice Unit Price (INR)</label>
              <input
                id="cg-iprice"
                className="mono"
                value={customForm.invoice_price}
                onChange={(e) => setCustomForm((f) => ({ ...f, invoice_price: e.target.value }))}
              />
            </div>
            <div className="field">
              <label htmlFor="cg-days">Replacement Days</label>
              <input
                id="cg-days"
                type="number"
                min={1}
                max={90}
                value={customForm.replacement_days}
                onChange={(e) => setCustomForm((f) => ({ ...f, replacement_days: Number(e.target.value) }))}
              />
            </div>
            <div className="field">
              <label htmlFor="cg-email-delay">Email Delay (minutes)</label>
              <input
                id="cg-email-delay"
                type="number"
                min={0}
                max={1440}
                value={customForm.email_delay_minutes}
                onChange={(e) => setCustomForm((f) => ({ ...f, email_delay_minutes: Number(e.target.value) }))}
              />
            </div>
            <div className="field">
              <label htmlFor="cg-email-en">Automatic Invoice Email Rule</label>
              <select
                id="cg-email-en"
                value={customForm.email_enabled ? "true" : "false"}
                onChange={(e) => setCustomForm((f) => ({ ...f, email_enabled: e.target.value === "true" }))}
              >
                <option value="true">Enabled</option>
                <option value="false">Disabled</option>
              </select>
            </div>
          </div>
        ) : (
          <div className="field">
            <label htmlFor="canon-json">Canonical JSON (only event_rules enabled/delay_minutes may change)</label>
            <textarea
              id="canon-json"
              className="mono"
              rows={12}
              value={jsonText}
              onChange={(e) => setJsonText(e.target.value)}
              spellCheck={false}
            />
          </div>
        )}

        <div className="btn-row" style={{ marginTop: 12 }}>
          <button type="button" className="btn" disabled={busy} onClick={handleValidate}>
            Validate with Server
          </button>
          <button type="button" className="btn btn-primary" disabled={busy} onClick={handleSave}>
            Save New Revision
          </button>
        </div>

        {validation && (
          <div style={{ marginTop: 14 }}>
            <div className={`alert ${validation.valid ? "alert-success" : "alert-error"}`}>
              {validation.valid
                ? "Configuration is valid against JSON Schema and cross-field rules."
                : `Validation failed with ${validation.errors.length} error(s).`}
            </div>
            {validation.errors.length > 0 && (
              <div className="table-wrap" style={{ marginBottom: 12 }}>
                <table>
                  <thead>
                    <tr>
                      <th>Path</th>
                      <th>Message</th>
                    </tr>
                  </thead>
                  <tbody>
                    {validation.errors.map((e, idx) => (
                      <tr key={`${e.path}-${idx}`}>
                        <td className="mono">{e.path}</td>
                        <td>{e.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {Object.keys(validation.derived).length > 0 && (
              <div className="counts-grid">
                {Object.entries(validation.derived).map(([k, v]) => (
                  <div className="count-item" key={k}>
                    <span className="count-name">{k}</span>
                    <span className="count-val mono">{String(v)}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Saved Configuration Revisions</h2>
            <p className="card-sub">Immutable history persisted in control.config_versions.</p>
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Revision</th>
                <th>Mode</th>
                <th>Created At</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {configs.map((c) => (
                <tr key={c.id}>
                  <td className="mono">{c.id}</td>
                  <td className="mono">{c.revision}</td>
                  <td>{c.mode ?? "CANONICAL"}</td>
                  <td className="mono">{c.created_at}</td>
                  <td>
                    <StatusBadge status={c.revision === latestRevision ? "ACTIVE" : "SUPERSEDED"} />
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
