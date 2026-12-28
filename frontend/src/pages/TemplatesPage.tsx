import { useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";
import type { TemplateInfo } from "../types";

interface TemplatesPageProps {
  adminToken: string;
}

export function TemplatesPage({ adminToken }: TemplatesPageProps) {
  const [templates, setTemplates] = useState<TemplateInfo[]>([]);
  const [selectedKey, setSelectedKey] = useState<string>("");
  const [params, setParams] = useState<Record<string, string>>({});
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [pdfFilename, setPdfFilename] = useState<string>("preview.pdf");
  const [contentDraft, setContentDraft] = useState<string>("");
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadTemplates = async (preserveKey?: string) => {
    try {
      const res = await api.getTemplates(adminToken);
      setTemplates(res.templates);
      const target =
        (preserveKey ? res.templates.find((t) => t.template_key === preserveKey) : null) ??
        res.templates[0];
      if (target) {
        setSelectedKey(target.template_key);
        setContentDraft(target.content);
        setParams(
          Object.fromEntries(
            Object.entries(target.sample_params).map(([k, v]) => [k, String(v)]),
          ),
        );
      }
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load templates");
    }
  };

  useEffect(() => {
    void loadTemplates();
  }, [adminToken]);

  useEffect(() => {
    return () => {
      if (pdfUrl) URL.revokeObjectURL(pdfUrl);
    };
  }, [pdfUrl]);

  const selected = templates.find((t) => t.template_key === selectedKey) ?? null;

  const handleSelect = (tpl: TemplateInfo) => {
    setSelectedKey(tpl.template_key);
    setContentDraft(tpl.content);
    setParams(
      Object.fromEntries(Object.entries(tpl.sample_params).map(([k, v]) => [k, String(v)])),
    );
    setError(null);
    setNotice(null);
    if (pdfUrl) {
      URL.revokeObjectURL(pdfUrl);
      setPdfUrl(null);
    }
  };

  const handleSaveVersion = async () => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const saved = await api.saveTemplate(
        adminToken,
        selected.template_key,
        selected.version,
        contentDraft,
        selected.version,
      );
      setNotice({
        kind: "success",
        text: `Saved template ${saved.template_key} version ${saved.version} (${saved.id}). Historical documents remain unchanged.`,
      });
      await loadTemplates(selected.template_key);
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to save template version");
    } finally {
      setBusy(false);
    }
  };

  const handlePreview = async () => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      const { blob, filename } = await api.previewTemplatePdf(
        adminToken,
        selected.template_key,
        selected.version,
        params,
      );
      if (pdfUrl) URL.revokeObjectURL(pdfUrl);
      setPdfUrl(URL.createObjectURL(blob));
      setPdfFilename(filename);
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Preview failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      {error && <div className="alert alert-error">{error}</div>}
      {notice && (
        <div className={`alert ${notice.kind === "success" ? "alert-success" : "alert-error"}`}>
          {notice.text}
        </div>
      )}

      <div className="alert alert-info">
        Previews render real ReportLab PDF bytes on the server with zero database persistence. Stage 05 allows saving new template versions while protecting all required placeholders; historical rendered PDFs are never rewritten.
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Templates</h2>
              <p className="card-sub">Select a template to inspect/edit text, protect placeholders, and preview a rendered PDF.</p>
            </div>
          </div>

          <div className="tabs">
            {templates.map((tpl) => (
              <button
                key={tpl.template_key}
                type="button"
                className={`tab-btn ${selectedKey === tpl.template_key ? "active" : ""}`}
                onClick={() => handleSelect(tpl)}
              >
                {tpl.template_key} (v{tpl.version})
              </button>
            ))}
          </div>

          {selected && (
            <>
              <div style={{ marginBottom: 12 }}>
                <strong>{selected.label}</strong>
                <div className="field-help" style={{ marginTop: 4 }}>
                  Protected required placeholders:
                </div>
                <div className="pill-list" style={{ marginTop: 6 }}>
                  {selected.required_fields.map((f) => (
                    <span className="pill" key={f}>
                      ${f}
                    </span>
                  ))}
                </div>
              </div>

              <div className="btn-row" style={{ marginBottom: 14 }}>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={busy}
                  onClick={handlePreview}
                >
                  {busy ? "Working..." : "Render PDF Preview"}
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={busy}
                  onClick={handleSaveVersion}
                >
                  Save New Version (v{selected.version + 1})
                </button>
                {pdfUrl && (
                  <a className="btn" href={pdfUrl} download={pdfFilename}>
                    Download Preview PDF
                  </a>
                )}
              </div>

              <div className="grid-2">
                {selected.allowed_fields.map((field) => (
                  <div className="field" key={field}>
                    <label htmlFor={`tpl-param-${field}`}>{field}</label>
                    <input
                      id={`tpl-param-${field}`}
                      value={params[field] ?? ""}
                      onChange={(e) =>
                        setParams((prev) => ({ ...prev, [field]: e.target.value }))
                      }
                    />
                  </div>
                ))}
              </div>

              <div className="field" style={{ marginTop: 8, marginBottom: 0 }}>
                <label htmlFor="tpl-editor">Template Content (Current v{selected.version})</label>
                <textarea
                  id="tpl-editor"
                  className="mono"
                  rows={10}
                  value={contentDraft}
                  onChange={(e) => setContentDraft(e.target.value)}
                  spellCheck={false}
                />
              </div>
            </>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Live PDF Preview</h2>
              <p className="card-sub">
                Actual <span className="mono">application/pdf</span> bytes returned by{" "}
                <span className="mono">POST /api/v1/admin/templates/preview</span>.
              </p>
            </div>
          </div>
          {pdfUrl ? (
            <iframe className="pdf-frame" src={pdfUrl} title="Template PDF Preview" />
          ) : (
            <div className="empty-state">
              Click <strong>Render PDF Preview</strong> to generate and inspect the real PDF output.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
