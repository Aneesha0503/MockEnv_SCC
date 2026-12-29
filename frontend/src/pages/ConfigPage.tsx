import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";

interface ConfigPageProps {
  adminToken: string;
}

type JsonSchema = {
  type?: string;
  enum?: unknown[];
  const?: unknown;
  minimum?: number;
  maximum?: number;
  format?: string;
  pattern?: string;
  minLength?: number;
  maxLength?: number;
  $ref?: string;
  items?: JsonSchema;
  prefixItems?: JsonSchema[];
  properties?: Record<string, JsonSchema>;
  $defs?: Record<string, JsonSchema>;
};

type GenerateResult = {
  tenant_id: string;
  tenant_key: string;
  profile: string;
  seed: number;
  config_hash: string;
  storage_mb: number;
  max_storage_mb: number;
  counts: Record<string, number>;
};

const SECTION_LABELS: Record<string, string> = {
  meta: "1. Identity & Execution",
  clock_and_horizon: "2. Clock & Effective Dating",
  enterprise_scale: "3. Multinational Scale & Currencies",
  suppliers: "4. Global Supplier Network",
  contracts_and_amendments: "5. Contracts, Lines & Amendments",
  commercial_catalog: "6. Commercial Catalog & UOM",
  procurement_and_fulfillment: "7. Procurement & Fulfillment",
  quality_and_warranty: "8. Quality & Warranty",
  maintenance_and_eam: "9. Maintenance & EAM",
  finance_fx_and_recovery: "10. Finance, FX & Recovery",
  trade_and_tariffs: "11. Trade & Tariffs",
  risk_and_sanctions: "12. Risk & Sanctions",
  source_systems_and_events: "13. Connectors, Docs & Events",
  scenarios_and_injection: "14. Scenarios & Exception Mix",
};

function humanize(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase())
    .replace(/\bFx\b/g, "FX")
    .replace(/\bUom\b/g, "UOM")
    .replace(/\bPo\b/g, "PO")
    .replace(/\bPos\b/g, "POs")
    .replace(/\bPm\b/g, "PM")
    .replace(/\bNcr\b/g, "NCR")
    .replace(/\bCapa\b/g, "CAPA")
    .replace(/\bSla\b/g, "SLA")
    .replace(/\bHs\b/g, "HS")
    .replace(/\bErp\b/g, "ERP")
    .replace(/\bDms\b/g, "DMS")
    .replace(/\bEam\b/g, "EAM")
    .replace(/\bMb\b/g, "MB");
}

function resolveRef(schema: JsonSchema, rootSchema: JsonSchema | null): { defName?: string; def: JsonSchema } {
  if (schema.$ref && rootSchema?.$defs) {
    const defName = schema.$ref.replace("#/$defs/", "");
    const resolved = rootSchema.$defs[defName];
    if (resolved) return { defName, def: resolved };
  }
  return { def: schema };
}

export function ConfigPage({ adminToken: _adminToken }: ConfigPageProps) {
  const [presets, setPresets] = useState<string[]>(["dev_balanced", "smoke_mini", "v4_full_scale"]);
  const [selectedPreset, setSelectedPreset] = useState("dev_balanced");
  const [rootSchema, setRootSchema] = useState<JsonSchema | null>(null);
  const [configObj, setConfigObj] = useState<Record<string, unknown> | null>(null);
  const [activeSection, setActiveSection] = useState("meta");
  const [viewMode, setViewMode] = useState<"form" | "json">("form");
  const [rawJson, setRawJson] = useState("");
  const [configHash, setConfigHash] = useState("");
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [schemaTables, setSchemaTables] = useState<number | null>(null);
  const [genResult, setGenResult] = useState<GenerateResult | null>(null);
  const [busy, setBusy] = useState(false);

  const loadPreset = useCallback(async (name: string) => {
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.getV4Preset(name);
      setSelectedPreset(name);
      setConfigObj(res.config);
      setConfigHash(res.config_hash);
      const sec = res.config[activeSection] ?? res.config.meta;
      setRawJson(JSON.stringify(sec, null, 2));
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load v4 preset",
      });
    } finally {
      setBusy(false);
    }
  }, [activeSection]);

  useEffect(() => {
    void (async () => {
      try {
        const [schemaRes, list] = await Promise.all([
          api.getV4Schema(),
          api.getV4Presets(),
        ]);
        setRootSchema(schemaRes as JsonSchema);
        setPresets(list.presets);
        await loadPreset(list.default || "dev_balanced");
      } catch (err) {
        setNotice({
          kind: "error",
          text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to connect to v4 API",
        });
      }
      try {
        const st = await api.getV4SchemaStatus();
        setSchemaTables(st.total_tables);
      } catch {
        setSchemaTables(null);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const syncRawToObj = (): Record<string, unknown> | null => {
    if (!configObj) return null;
    if (viewMode !== "json") return configObj;
    try {
      const parsed = JSON.parse(rawJson);
      return { ...configObj, [activeSection]: parsed };
    } catch {
      setNotice({ kind: "error", text: `Fix JSON syntax in '${activeSection}' first.` });
      return null;
    }
  };

  const handleSelectSection = (key: string) => {
    const synced = syncRawToObj();
    if (!synced) return;
    setConfigObj(synced);
    setActiveSection(key);
    setRawJson(JSON.stringify(synced[key] ?? {}, null, 2));
    setNotice(null);
  };

  const handleToggleView = (next: "form" | "json") => {
    if (next === viewMode) return;
    if (next === "json" && configObj) {
      setRawJson(JSON.stringify(configObj[activeSection] ?? {}, null, 2));
      setViewMode("json");
      return;
    }
    const synced = syncRawToObj();
    if (!synced) return;
    setConfigObj(synced);
    setViewMode("form");
  };

  const updateField = (fieldKey: string, value: unknown) => {
    setConfigObj((prev) => {
      if (!prev) return prev;
      const section = { ...((prev[activeSection] as Record<string, unknown>) ?? {}) };
      section[fieldKey] = value;
      return { ...prev, [activeSection]: section };
    });
  };

  const handleValidate = async () => {
    const draft = syncRawToObj();
    if (!draft) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.validateV4Config(draft);
      setConfigObj(draft);
      setConfigHash(res.config_hash);
      setNotice({ kind: "success", text: `Valid v4 configuration (hash: ${res.config_hash.slice(0, 12)}).` });
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Validation failed",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleGenerate = async () => {
    const draft = syncRawToObj();
    if (!draft) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.generateV4Dataset(selectedPreset, draft);
      setGenResult(res);
      setConfigObj(draft);
      setConfigHash(res.config_hash);
      setNotice({
        kind: "success",
        text: `Generated ${res.profile} dataset (seed ${res.seed}, storage ${res.storage_mb} MB / ${res.max_storage_mb} MB cap). Previous run replaced.`,
      });
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Generation failed",
      });
    } finally {
      setBusy(false);
    }
  };

  const renderField = (fieldKey: string, rawSchema: JsonSchema, value: unknown) => {
    const { defName, def } = resolveRef(rawSchema, rootSchema);
    const label = humanize(fieldKey);

    // Constant value (read-only badge)
    if (def.const !== undefined) {
      return (
        <div key={fieldKey} style={fieldCardStyle}>
          <div style={fieldLabelStyle}>{label}</div>
          <div className="mono" style={{ fontSize: "0.85rem", color: "#475569", padding: "0.3rem 0" }}>
            {String(def.const)} <span style={hintStyle}>(fixed)</span>
          </div>
        </div>
      );
    }

    // Boolean toggle
    if (def.type === "boolean") {
      return (
        <div key={fieldKey} style={{ ...fieldCardStyle, display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.75rem" }}>
          <label htmlFor={`fld-${activeSection}-${fieldKey}`} style={{ ...fieldLabelStyle, marginBottom: 0, cursor: "pointer" }}>
            {label}
          </label>
          <input
            id={`fld-${activeSection}-${fieldKey}`}
            type="checkbox"
            checked={Boolean(value)}
            onChange={(e) => updateField(fieldKey, e.target.checked)}
            style={{ width: "18px", height: "18px", cursor: "pointer" }}
          />
        </div>
      );
    }

    // Enum dropdown
    if (Array.isArray(def.enum)) {
      return (
        <div key={fieldKey} style={fieldCardStyle}>
          <label htmlFor={`fld-${activeSection}-${fieldKey}`} style={fieldLabelStyle}>{label}</label>
          <select
            id={`fld-${activeSection}-${fieldKey}`}
            value={String(value ?? "")}
            onChange={(e) => updateField(fieldKey, e.target.value)}
            style={inputStyle}
          >
            {def.enum.map((opt) => (
              <option key={String(opt)} value={String(opt)}>
                {String(opt)}
              </option>
            ))}
          </select>
        </div>
      );
    }

    // Ratio map (e.g. site_type_mix, line_type_mix) with live Sum = 1.00 indicator
    if (defName === "ratio_map" && value && typeof value === "object" && !Array.isArray(value)) {
      const mapVal = value as Record<string, number>;
      const total = Object.values(mapVal).reduce((acc, n) => acc + Number(n || 0), 0);
      const validSum = Math.abs(total - 1.0) <= 0.005;
      return (
        <div key={fieldKey} style={{ ...fieldCardStyle, gridColumn: "1 / -1" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem" }}>
            <span style={fieldLabelStyle}>{label}</span>
            <span
              className="mono"
              style={{
                fontSize: "0.78rem",
                padding: "0.15rem 0.5rem",
                borderRadius: "999px",
                background: validSum ? "#dcfce7" : "#fee2e2",
                color: validSum ? "#166534" : "#991b1b",
                fontWeight: 600,
              }}
            >
              Sum: {total.toFixed(2)} {validSum ? "✓" : "(must equal 1.00)"}
            </span>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))", gap: "0.5rem" }}>
            {Object.entries(mapVal).map(([k, v]) => (
              <div key={k} style={{ display: "flex", flexDirection: "column", gap: "0.2rem" }}>
                <label style={{ fontSize: "0.78rem", color: "#475569" }}>{humanize(k)}</label>
                <input
                  type="number"
                  min={0}
                  max={1}
                  step={0.01}
                  value={v}
                  onChange={(e) => {
                    const num = e.target.value === "" ? 0 : Number(e.target.value);
                    updateField(fieldKey, { ...mapVal, [k]: num });
                  }}
                  style={inputStyle}
                />
              </div>
            ))}
          </div>
        </div>
      );
    }

    // Integer range [min, max]
    if (defName === "int_range" && Array.isArray(value)) {
      const pair = [Number(value[0] ?? 0), Number(value[1] ?? 0)];
      const bad = pair[0] > pair[1];
      return (
        <div key={fieldKey} style={fieldCardStyle}>
          <div style={fieldLabelStyle}>
            {label} <span style={hintStyle}>[min, max]</span>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.4rem" }}>
            <input
              type="number"
              min={0}
              value={pair[0]}
              onChange={(e) => updateField(fieldKey, [Number(e.target.value || 0), pair[1]])}
              style={{ ...inputStyle, borderColor: bad ? "#dc2626" : "#cbd5e1" }}
              aria-label={`${label} min`}
            />
            <input
              type="number"
              min={0}
              value={pair[1]}
              onChange={(e) => updateField(fieldKey, [pair[0], Number(e.target.value || 0)])}
              style={{ ...inputStyle, borderColor: bad ? "#dc2626" : "#cbd5e1" }}
              aria-label={`${label} max`}
            />
          </div>
          {bad && <div style={{ fontSize: "0.75rem", color: "#dc2626", marginTop: "0.2rem" }}>Min must be ≤ Max</div>}
        </div>
      );
    }

    // Number / integer / ratio
    if (def.type === "integer" || def.type === "number" || defName === "ratio") {
      const isRatio = defName === "ratio";
      const min = isRatio ? 0 : def.minimum;
      const max = isRatio ? 1 : def.maximum;
      const step = isRatio ? 0.01 : def.type === "integer" ? 1 : 0.01;
      return (
        <div key={fieldKey} style={fieldCardStyle}>
          <label htmlFor={`fld-${activeSection}-${fieldKey}`} style={fieldLabelStyle}>
            {label}{" "}
            {(min !== undefined || max !== undefined) && (
              <span style={hintStyle}>({min ?? ""}..{max ?? ""})</span>
            )}
          </label>
          <input
            id={`fld-${activeSection}-${fieldKey}`}
            type="number"
            min={min}
            max={max}
            step={step}
            value={value === undefined || value === null ? "" : Number(value)}
            onChange={(e) => {
              const raw = e.target.value;
              updateField(fieldKey, def.type === "integer" ? Math.round(Number(raw || 0)) : Number(raw || 0));
            }}
            style={inputStyle}
          />
        </div>
      );
    }

    // Array of enum options -> clickable pill toggles!
    if (def.type === "array" && def.items && Array.isArray(def.items.enum)) {
      const selected = Array.isArray(value) ? value.map(String) : [];
      const opts = def.items.enum.map(String);
      return (
        <div key={fieldKey} style={{ ...fieldCardStyle, gridColumn: "1 / -1" }}>
          <div style={fieldLabelStyle}>
            {label} <span style={hintStyle}>({selected.length}/{opts.length} selected)</span>
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem", marginTop: "0.25rem" }}>
            {opts.map((opt) => {
              const active = selected.includes(opt);
              return (
                <button
                  key={opt}
                  type="button"
                  className={`btn btn-sm ${active ? "btn-primary" : ""}`}
                  style={{ padding: "0.2rem 0.55rem", fontSize: "0.78rem" }}
                  onClick={() => {
                    const next = active ? selected.filter((x) => x !== opt) : [...selected, opt];
                    updateField(fieldKey, next);
                  }}
                >
                  {opt}
                </button>
              );
            })}
          </div>
        </div>
      );
    }

    // Array of integers / strings -> comma-separated input
    if (def.type === "array") {
      const isIntArr = def.items?.type === "integer";
      const arrText = Array.isArray(value) ? value.join(", ") : "";
      return (
        <div key={fieldKey} style={{ ...fieldCardStyle, gridColumn: "1 / -1" }}>
          <label htmlFor={`fld-${activeSection}-${fieldKey}`} style={fieldLabelStyle}>
            {label} <span style={hintStyle}>(comma-separated)</span>
          </label>
          <input
            id={`fld-${activeSection}-${fieldKey}`}
            type="text"
            className="mono"
            value={arrText}
            onChange={(e) => {
              const parts = e.target.value
                .split(",")
                .map((s) => s.trim())
                .filter(Boolean);
              updateField(fieldKey, isIntArr ? parts.map((p) => Number(p)).filter((n) => !Number.isNaN(n)) : parts);
            }}
            style={inputStyle}
          />
        </div>
      );
    }

    // Date input
    if (def.format === "date") {
      return (
        <div key={fieldKey} style={fieldCardStyle}>
          <label htmlFor={`fld-${activeSection}-${fieldKey}`} style={fieldLabelStyle}>{label}</label>
          <input
            id={`fld-${activeSection}-${fieldKey}`}
            type="date"
            value={String(value ?? "")}
            onChange={(e) => updateField(fieldKey, e.target.value)}
            style={inputStyle}
          />
        </div>
      );
    }

    // Default string input
    return (
      <div key={fieldKey} style={fieldCardStyle}>
        <label htmlFor={`fld-${activeSection}-${fieldKey}`} style={fieldLabelStyle}>
          {label}
          {defName === "iso_country" && <span style={hintStyle}> (ISO-3166)</span>}
          {defName === "iso_currency" && <span style={hintStyle}> (ISO-4217)</span>}
          {defName === "decimal_str" && <span style={hintStyle}> (decimal %)</span>}
        </label>
        <input
          id={`fld-${activeSection}-${fieldKey}`}
          type="text"
          value={String(value ?? "")}
          onChange={(e) => updateField(fieldKey, e.target.value)}
          style={inputStyle}
        />
      </div>
    );
  };

  const sectionKeys = configObj
    ? Object.keys(SECTION_LABELS).filter((k) => k in configObj)
    : Object.keys(SECTION_LABELS);
  const activeSectionData = (configObj?.[activeSection] as Record<string, unknown> | undefined) ?? {};
  const activeSectionSchema = rootSchema?.properties?.[activeSection]?.properties ?? {};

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
            <h2 className="card-title">SCC v4 Multinational Configuration Catalog</h2>
            <p className="card-sub">
              Editable form controls for all 14 configuration sections. Previous run data is automatically replaced on new generation.
              {schemaTables !== null && (
                <> · Active DB tables: <strong className="mono">{schemaTables}</strong></>
              )}
              {configHash && (
                <> · Hash: <strong className="mono">{configHash.slice(0, 12)}</strong></>
              )}
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" }}>
            <select
              value={selectedPreset}
              onChange={(e) => void loadPreset(e.target.value)}
              disabled={busy}
              aria-label="Configuration preset"
            >
              {presets.map((p) => (
                <option key={p} value={p}>
                  Preset: {p}
                </option>
              ))}
            </select>
            <button type="button" className="btn btn-sm" onClick={() => void handleValidate()} disabled={busy || !configObj}>
              Validate Config
            </button>
            <button type="button" className="btn btn-sm btn-primary" onClick={() => void handleGenerate()} disabled={busy || !configObj}>
              {busy ? "Working..." : "Generate v4 Dataset"}
            </button>
          </div>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "260px 1fr", gap: "1rem", marginTop: "0.75rem" }}>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.3rem" }}>
            {sectionKeys.map((key) => (
              <button
                key={key}
                type="button"
                className={`btn btn-sm ${activeSection === key ? "btn-primary" : ""}`}
                style={{ justifyContent: "flex-start", textAlign: "left" }}
                onClick={() => handleSelectSection(key)}
              >
                {SECTION_LABELS[key] ?? key}
              </button>
            ))}
          </div>

          <div>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" }}>
              <div style={{ fontWeight: 700, fontSize: "1rem" }}>
                {SECTION_LABELS[activeSection] ?? activeSection}
              </div>
              <div style={{ display: "flex", gap: "0.25rem" }}>
                <button
                  type="button"
                  className={`btn btn-sm ${viewMode === "form" ? "btn-primary" : ""}`}
                  onClick={() => handleToggleView("form")}
                >
                  Form View
                </button>
                <button
                  type="button"
                  className={`btn btn-sm ${viewMode === "json" ? "btn-primary" : ""}`}
                  onClick={() => handleToggleView("json")}
                >
                  Raw JSON
                </button>
              </div>
            </div>

            {viewMode === "form" ? (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(240px, 1fr))", gap: "0.75rem" }}>
                {Object.entries(activeSectionData).map(([k, v]) =>
                  renderField(k, activeSectionSchema[k] ?? {}, v),
                )}
              </div>
            ) : (
              <textarea
                className="mono"
                value={rawJson}
                onChange={(e) => setRawJson(e.target.value)}
                rows={20}
                style={{
                  width: "100%",
                  fontSize: "0.85rem",
                  padding: "0.75rem",
                  borderRadius: "6px",
                  border: "1px solid #cbd5e1",
                  boxSizing: "border-box",
                }}
              />
            )}
          </div>
        </div>
      </div>

      {genResult && (
        <div className="card" style={{ marginTop: "1rem" }}>
          <div className="card-header">
            <h3 className="card-title">Last Generation Summary ({genResult.profile})</h3>
          </div>
          <p className="card-sub">
            Tenant: <span className="mono">{genResult.tenant_key}</span> · Seed:{" "}
            <span className="mono">{genResult.seed}</span> · Files:{" "}
            <span className="mono">{genResult.storage_mb} MB / {genResult.max_storage_mb} MB</span>
          </p>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: "0.5rem", marginTop: "0.5rem" }}>
            {Object.entries(genResult.counts).map(([table, count]) => (
              <div key={table} style={{ padding: "0.5rem", border: "1px solid #e2e8f0", borderRadius: "6px" }}>
                <div className="mono" style={{ fontSize: "0.78rem", color: "#475569" }}>{table}</div>
                <div style={{ fontSize: "1.1rem", fontWeight: 700 }}>{count}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

const fieldCardStyle = {
  padding: "0.6rem 0.7rem",
  border: "1px solid #e2e8f0",
  borderRadius: "6px",
  background: "#f8fafc",
};

const fieldLabelStyle = {
  display: "block",
  fontSize: "0.82rem",
  fontWeight: 600,
  color: "#1e293b",
  marginBottom: "0.3rem",
};

const hintStyle = {
  fontWeight: 400,
  fontSize: "0.74rem",
  color: "#64748b",
};

const inputStyle = {
  width: "100%",
  padding: "0.35rem 0.5rem",
  fontSize: "0.85rem",
  borderRadius: "5px",
  border: "1px solid #cbd5e1",
  background: "#ffffff",
  boxSizing: "border-box" as const,
};
