import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";
import { Modal } from "../components/Modal";
import { StatusBadge } from "../components/StatusBadge";

interface DocMakerPageProps {
  adminToken: string;
}

interface PresetItem {
  key: string;
  pack_id: string;
  pack_type: string;
  supplier_name: string;
  document_count: number;
  config: Record<string, unknown>;
}

interface GeneratedDoc {
  doc_id: string;
  profile_id: string;
  template_id: string;
  title: string;
  revision: string;
  issued_on: string;
  effective_from: string;
  effective_to: string | null;
  route_reason: string;
  word_count: number;
  page_count: number | null;
  has_pdf: boolean;
  docx_url: string | null;
  pdf_url: string | null;
  warnings?: string[];
}

interface GeneratedPack {
  pack_key: string;
  pack_id: string;
  seed: number;
  updated_at?: string;
  validation_summary: Record<string, unknown>;
  documents: GeneratedDoc[];
  blocked_documents: Array<Record<string, unknown>>;
  facts_url: string;
}

export function DocMakerPage({ adminToken }: DocMakerPageProps) {
  const [libs, setLibs] = useState<Record<string, unknown> | null>(null);
  const [presets, setPresets] = useState<PresetItem[]>([]);
  const [selectedPreset, setSelectedPreset] = useState<string>("");
  const [configText, setConfigText] = useState<string>("");
  const [seed, setSeed] = useState<number>(42);
  const [packs, setPacks] = useState<GeneratedPack[]>([]);
  const [activePackKey, setActivePackKey] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [pdfPreview, setPdfPreview] = useState<{
    title: string;
    url: string;
    filename: string;
  } | null>(null);
  const [factsModal, setFactsModal] = useState<{ title: string; json: string } | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [libRes, cfgRes, packRes] = await Promise.all([
        api.docMakerLibraries(adminToken),
        api.docMakerConfigs(adminToken),
        api.docMakerListPacks(adminToken),
      ]);
      setLibs(libRes);
      setPresets(cfgRes.presets);
      if (cfgRes.presets.length > 0 && !selectedPreset) {
        const first = cfgRes.presets[0];
        setSelectedPreset(first.key);
        setConfigText(JSON.stringify(first.config, null, 2));
      }
      const plist = packRes.packs as unknown as GeneratedPack[];
      setPacks(plist);
      if (plist.length > 0 && !activePackKey) {
        setActivePackKey(plist[0].pack_key);
      }
    } catch (err) {
      const msg = err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load Document Maker";
      setNotice({ kind: "error", text: msg });
    }
  }, [adminToken, selectedPreset, activePackKey]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    return () => {
      if (pdfPreview?.url) URL.revokeObjectURL(pdfPreview.url);
    };
  }, [pdfPreview]);

  const handleSelectPreset = (key: string) => {
    setSelectedPreset(key);
    const found = presets.find((p) => p.key === key);
    if (found) {
      setConfigText(JSON.stringify(found.config, null, 2));
      setNotice(null);
    }
  };

  const parseDraft = (): Record<string, unknown> | null => {
    try {
      return JSON.parse(configText) as Record<string, unknown>;
    } catch {
      setNotice({ kind: "error", text: "Configuration JSON syntax is invalid." });
      return null;
    }
  };

  const handleValidate = async () => {
    const draft = parseDraft();
    if (!draft) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.docMakerValidate(adminToken, draft);
      if (res.valid) {
        const warnTxt = res.warnings.length ? ` Warnings: ${res.warnings.join(" | ")}` : "";
        setNotice({ kind: "success", text: `Configuration passed SEL01–SEL12 validation.${warnTxt}` });
      } else {
        const first = res.errors[0];
        setNotice({ kind: "error", text: `${first.code}: ${first.message}` });
      }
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
    const draft = parseDraft();
    if (!draft) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.docMakerGeneratePack(adminToken, draft, seed, true);
      const summary = res.validation_summary;
      setNotice({
        kind: "success",
        text: `Generated ${res.pack_id} (seed ${res.seed}): ${String(summary.documents_generated)} doc(s), ${String(summary.pdfs_converted)} native PDF(s), ${String(summary.documents_blocked)} blocked.`,
      });
      setActivePackKey(res.pack_key);
      const refreshed = await api.docMakerListPacks(adminToken);
      setPacks(refreshed.packs as unknown as GeneratedPack[]);
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Generation failed",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleOpenFile = async (url: string, filename: string, preview: boolean) => {
    setNotice(null);
    try {
      const { blob } = await api.docMakerDownload(adminToken, url);
      const blobUrl = URL.createObjectURL(blob);
      if (preview) {
        if (pdfPreview?.url) URL.revokeObjectURL(pdfPreview.url);
        setPdfPreview({ title: filename, url: blobUrl, filename });
      } else {
        const a = document.createElement("a");
        a.href = blobUrl;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
      }
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Download failed",
      });
    }
  };

  const handleViewFacts = async (pack: GeneratedPack) => {
    try {
      const facts = await api.docMakerGetFacts(adminToken, pack.facts_url);
      setFactsModal({
        title: `Structured Contractual Facts — ${pack.pack_id}`,
        json: JSON.stringify(facts, null, 2),
      });
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load contract facts",
      });
    }
  };

  const activePack = packs.find((p) => p.pack_key === activePackKey) ?? packs[0] ?? null;
  const loReady = Boolean(libs?.libreoffice_available);

  return (
    <div>
      {notice && (
        <div className={`alert ${notice.kind === "success" ? "alert-success" : "alert-error"}`}>
          {notice.text}
        </div>
      )}

      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Templates Indexed</div>
          <div className="stat-value mono">{String(libs?.templates_total ?? "—")}</div>
          <div className="stat-hint">{String(libs?.profiles_total ?? "—")} unique document profiles</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Knowledge Variants</div>
          <div className="stat-value mono">{String(libs?.variants_total ?? "—")}</div>
          <div className="stat-hint">{String(libs?.pilot_variants ?? "—")} pilot active by default</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Native PDF Engine</div>
          <div className="stat-value">
            <StatusBadge status={loReady ? "READY" : "PAUSED"} />
          </div>
          <div className="stat-hint">{loReady ? "LibreOffice headless active" : "LibreOffice not detected"}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Generated Packs</div>
          <div className="stat-value mono">{packs.length}</div>
          <div className="stat-hint">Stored under STORAGE_ROOT/doc_maker/</div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Generate Contract Pack (DOCX + Native PDF)</h2>
            <p className="card-sub">
              Pick a preset configuration (or edit the JSON directly) to run SEL01–SEL12 checks, compose rich clauses &amp; schedules, bind native DOCX templates, and convert to PDF via LibreOffice.
            </p>
          </div>
        </div>

        <div className="grid-3" style={{ alignItems: "end", marginBottom: 12 }}>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="dm-preset">Configuration Preset</label>
            <select
              id="dm-preset"
              value={selectedPreset}
              onChange={(e) => handleSelectPreset(e.target.value)}
            >
              {presets.map((p) => (
                <option key={p.key} value={p.key}>
                  {p.pack_id} · {p.pack_type} ({p.supplier_name})
                </option>
              ))}
            </select>
          </div>
          <div className="field" style={{ marginBottom: 0 }}>
            <label htmlFor="dm-seed">Deterministic Seed</label>
            <input
              id="dm-seed"
              type="number"
              min={0}
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value))}
            />
          </div>
          <div className="btn-row">
            <button type="button" className="btn" disabled={busy} onClick={handleValidate}>
              Validate Config
            </button>
            <button type="button" className="btn btn-primary" disabled={busy} onClick={handleGenerate}>
              {busy ? "Generating..." : "Generate Pack"}
            </button>
          </div>
        </div>

        <div className="field" style={{ marginBottom: 0 }}>
          <label htmlFor="dm-json">Contract Pack Configuration JSON</label>
          <textarea
            id="dm-json"
            className="mono"
            rows={11}
            value={configText}
            onChange={(e) => setConfigText(e.target.value)}
            spellCheck={false}
          />
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">Generated Contract Packs</h2>
            <p className="card-sub">Browse, preview native PDFs, download DOCX/PDF, and inspect structured contractual facts.</p>
          </div>
          <button type="button" className="btn btn-sm" onClick={loadAll} disabled={busy}>
            Refresh
          </button>
        </div>

        {packs.length === 0 ? (
          <div className="empty-state">No packs generated yet. Select a preset above and click Generate Pack.</div>
        ) : (
          <>
            <div className="tabs" style={{ marginBottom: 12 }}>
              {packs.map((p) => (
                <button
                  key={p.pack_key}
                  type="button"
                  className={`tab-btn ${activePack?.pack_key === p.pack_key ? "active" : ""}`}
                  onClick={() => setActivePackKey(p.pack_key)}
                >
                  {p.pack_id} (seed {p.seed})
                </button>
              ))}
            </div>

            {activePack && (
              <>
                <div className="btn-row" style={{ marginBottom: 12, justifyContent: "space-between" }}>
                  <div className="field-help">
                    {activePack.documents.length} generated · {activePack.blocked_documents.length} blocked
                  </div>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => handleViewFacts(activePack)}
                  >
                    View Structured Contract Facts (JSON)
                  </button>
                </div>

                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Document</th>
                        <th>Route</th>
                        <th>Words</th>
                        <th>Pages</th>
                        <th>Route Reason</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activePack.documents.map((d) => (
                        <tr key={d.doc_id}>
                          <td className="mono">{d.doc_id}</td>
                          <td className="mono">
                            {d.profile_id} → {d.template_id}
                          </td>
                          <td className="mono">{d.word_count}</td>
                          <td className="mono">{d.page_count ?? "—"}</td>
                          <td style={{ fontSize: "12px" }}>{d.route_reason}</td>
                          <td>
                            <div className="btn-row" style={{ flexWrap: "nowrap" }}>
                              {d.pdf_url && (
                                <button
                                  type="button"
                                  className="btn btn-sm btn-primary"
                                  onClick={() => handleOpenFile(d.pdf_url!, `${d.doc_id}.pdf`, true)}
                                >
                                  Preview PDF
                                </button>
                              )}
                              {d.pdf_url && (
                                <button
                                  type="button"
                                  className="btn btn-sm"
                                  onClick={() => handleOpenFile(d.pdf_url!, `${d.doc_id}.pdf`, false)}
                                >
                                  PDF
                                </button>
                              )}
                              {d.docx_url && (
                                <button
                                  type="button"
                                  className="btn btn-sm"
                                  onClick={() => handleOpenFile(d.docx_url!, `${d.doc_id}.docx`, false)}
                                >
                                  DOCX
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </>
        )}
      </div>

      {pdfPreview && (
        <Modal
          title={`PDF Preview — ${pdfPreview.title}`}
          wide
          onClose={() => {
            URL.revokeObjectURL(pdfPreview.url);
            setPdfPreview(null);
          }}
        >
          <div className="btn-row" style={{ marginBottom: 12, justifyContent: "flex-end" }}>
            <a className="btn btn-primary btn-sm" href={pdfPreview.url} download={pdfPreview.filename}>
              Download {pdfPreview.filename}
            </a>
          </div>
          <iframe className="pdf-frame" src={pdfPreview.url} title={pdfPreview.title} />
        </Modal>
      )}

      {factsModal && (
        <Modal title={factsModal.title} wide onClose={() => setFactsModal(null)}>
          <div className="code-box" style={{ maxHeight: "65vh", overflow: "auto" }}>
            {factsModal.json}
          </div>
        </Modal>
      )}
    </div>
  );
}
