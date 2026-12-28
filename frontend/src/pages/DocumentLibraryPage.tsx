import { useCallback, useEffect, useState } from "react";
import { api, HttpApiError } from "../api/client";
import { Modal } from "../components/Modal";
import { StatusBadge } from "../components/StatusBadge";
import type { NavPage } from "../types";

interface DocumentLibraryPageProps {
  adminToken: string;
  onNavigate: (page: NavPage) => void;
}

type SectionTab = "overview" | "knowledge" | "templates" | "generated";
type KnowledgeSubTab = "families" | "variants" | "constraints" | "profiles";

export function DocumentLibraryPage({ adminToken }: DocumentLibraryPageProps) {
  const [section, setSection] = useState<SectionTab>("overview");
  const [kSub, setKSub] = useState<KnowledgeSubTab>("families");
  const [overview, setOverview] = useState<Record<string, any> | null>(null);
  const [knowledge, setKnowledge] = useState<Record<string, any> | null>(null);
  const [tplData, setTplData] = useState<Record<string, any> | null>(null);
  const [genData, setGenData] = useState<Record<string, any> | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [kq, setKq] = useState("");
  const [kDomain, setKDomain] = useState("");
  const [kMaturity, setKMaturity] = useState("");
  const [tq, setTq] = useState("");
  const [tCategory, setTCategory] = useState("");
  const [tProfile, setTProfile] = useState("");
  const [tReadyOnly, setTReadyOnly] = useState(false);
  const [gq, setGq] = useState("");
  const [gSupplier, setGSupplier] = useState("");
  const [gCategory, setGCategory] = useState("");

  // Modals
  const [detailModal, setDetailModal] = useState<{ title: string; body: React.ReactNode } | null>(null);
  const [pdfPreview, setPdfPreview] = useState<{ title: string; url: string; filename: string } | null>(null);
  const [genModalOpen, setGenModalOpen] = useState(false);
  const [presets, setPresets] = useState<Array<{ key: string; pack_id: string; pack_type: string; supplier_name: string; config: Record<string, unknown> }>>([]);
  const [genPresetKey, setGenPresetKey] = useState("");
  const [genSeed, setGenSeed] = useState(42);
  const [genBusy, setGenBusy] = useState(false);
  const [genNotice, setGenNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const openGenerateModal = async () => {
    setGenNotice(null);
    setGenModalOpen(true);
    try {
      const res = await api.docMakerConfigs(adminToken);
      setPresets(res.presets);
      if (res.presets.length > 0 && !genPresetKey) {
        setGenPresetKey(res.presets[0].key);
      }
    } catch (err) {
      setGenNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load configuration presets",
      });
    }
  };

  const handleGeneratePack = async () => {
    const preset = presets.find((p) => p.key === genPresetKey);
    if (!preset) return;
    setGenBusy(true);
    setGenNotice(null);
    try {
      const res = await api.docMakerGeneratePack(adminToken, preset.config, genSeed, true);
      const s = res.validation_summary;
      setGenNotice({
        kind: "success",
        text: `Generated ${res.pack_id} (seed ${res.seed}): ${String(s.documents_generated)} doc(s), ${String(s.pdfs_converted)} PDF(s).`,
      });
      await Promise.all([loadOverview(), loadGenerated()]);
      setSection("generated");
      setGenModalOpen(false);
    } catch (err) {
      setGenNotice({
        kind: "error",
        text: err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Generation failed",
      });
    } finally {
      setGenBusy(false);
    }
  };

  const loadOverview = useCallback(async () => {
    try {
      setOverview(await api.docLibraryOverview(adminToken));
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load library overview");
    }
  }, [adminToken]);

  const loadKnowledge = useCallback(async () => {
    try {
      setKnowledge(
        await api.docLibraryKnowledge(adminToken, {
          q: kq || undefined,
          domain: kDomain || undefined,
          maturity: kMaturity || undefined,
        }),
      );
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load knowledge library");
    }
  }, [adminToken, kq, kDomain, kMaturity]);

  const loadTemplates = useCallback(async () => {
    try {
      setTplData(
        await api.docLibraryTemplates(adminToken, {
          q: tq || undefined,
          category: tCategory || undefined,
          profile_id: tProfile || undefined,
          ready_only: tReadyOnly,
        }),
      );
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load template library");
    }
  }, [adminToken, tq, tCategory, tProfile, tReadyOnly]);

  const loadGenerated = useCallback(async () => {
    try {
      setGenData(
        await api.docLibraryGenerated(adminToken, {
          q: gq || undefined,
          supplier: gSupplier || undefined,
          category: gCategory || undefined,
        }),
      );
    } catch (err) {
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : "Failed to load generated documents");
    }
  }, [adminToken, gq, gSupplier, gCategory]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (section === "knowledge") void loadKnowledge();
    if (section === "templates") void loadTemplates();
    if (section === "generated") void loadGenerated();
  }, [section, loadKnowledge, loadTemplates, loadGenerated]);

  useEffect(() => {
    return () => {
      if (pdfPreview?.url) URL.revokeObjectURL(pdfPreview.url);
    };
  }, [pdfPreview]);

  const openFile = async (url: string, filename: string, preview: boolean) => {
    setError(null);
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
      setError(err instanceof HttpApiError ? `${err.code}: ${err.message}` : "File request failed");
    }
  };

  const tStats = overview?.templates ?? {};
  const kStats = overview?.knowledge ?? {};
  const gStats = overview?.generated ?? {};

  return (
    <div>
      {error && <div className="alert alert-error">{error}</div>}
      {genNotice && (
        <div className={`alert ${genNotice.kind === "success" ? "alert-success" : "alert-error"}`}>
          {genNotice.text}
        </div>
      )}

      <div className="card" style={{ paddingBottom: 12 }}>
        <div className="card-header" style={{ marginBottom: 12 }}>
          <div>
            <h2 className="card-title">Document Library</h2>
            <p className="card-sub">
              Centralized workspace for contractual knowledge, native DOCX templates, and generated documents.
            </p>
          </div>
          <button type="button" className="btn btn-primary btn-sm" onClick={openGenerateModal}>
            + Generate Documents
          </button>
        </div>

        <div className="tabs" role="tablist" aria-label="Document Library sections" style={{ marginBottom: 0 }}>
          {(
            [
              ["overview", "Overview"],
              ["knowledge", "Knowledge Library"],
              ["templates", "Template Library"],
              ["generated", "Generated Documents"],
            ] as Array<[SectionTab, string]>
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={section === id}
              className={`tab-btn ${section === id ? "active" : ""}`}
              onClick={() => setSection(id)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* 1. OVERVIEW */}
      {section === "overview" && overview && (
        <div>
          <div className="grid-4">
            <div className="stat-card">
              <div className="stat-label">Templates Indexed</div>
              <div className="stat-value mono">{tStats.total}</div>
              <div className="stat-hint">
                {tStats.contract_layouts} contract · {tStats.evidence_layouts} evidence ({tStats.unique_profiles} profiles)
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Knowledge Library</div>
              <div className="stat-value mono">{kStats.obligation_families}</div>
              <div className="stat-hint">
                {kStats.semantic_variants} variants · {kStats.wording_alternatives} wordings · {kStats.selection_constraints} rules
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Document Maker Coverage</div>
              <div className="stat-value mono">
                {tStats.doc_maker_ready_contract_profiles}/{tStats.contract_profiles}
              </div>
              <div className="stat-hint">
                Contract profiles business-ready · {tStats.doc_maker_mapped_evidence_profiles}/{tStats.evidence_profiles} evidence mapped
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Generated Documents</div>
              <div className="stat-value mono">{gStats.total}</div>
              <div className="stat-hint">
                {gStats.pdfs_available} with native PDF · LibreOffice {overview.libreoffice_available ? "active" : "offline"}
              </div>
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h3 className="card-title" style={{ marginBottom: 10 }}>Generated Documents by Supplier</h3>
              {Object.keys(gStats.by_supplier ?? {}).length === 0 ? (
                <div className="empty-state">No generated documents yet.</div>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Supplier</th>
                        <th>Documents</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(gStats.by_supplier).map(([sup, cnt]) => (
                        <tr key={sup}>
                          <td>{sup}</td>
                          <td className="mono">{String(cnt)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="card">
              <h3 className="card-title" style={{ marginBottom: 10 }}>Semantic Variant Maturity &amp; Categories</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Metric</th>
                      <th>Count</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(kStats.maturity_breakdown ?? {}).map(([m, cnt]) => (
                      <tr key={m}>
                        <td>Variant maturity: <span className="mono">{m}</span></td>
                        <td className="mono">{String(cnt)}</td>
                      </tr>
                    ))}
                    {Object.entries(gStats.by_category ?? {}).map(([c, cnt]) => (
                      <tr key={c}>
                        <td>Generated category: <span className="mono">{c}</span></td>
                        <td className="mono">{String(cnt)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 2. KNOWLEDGE LIBRARY */}
      {section === "knowledge" && knowledge && (
        <div className="card">
          <div className="tabs" style={{ marginBottom: 12 }}>
            {(
              [
                ["families", `Obligation Families (${knowledge.families.length})`],
                ["variants", `Semantic Variants (${knowledge.variants.length})`],
                ["constraints", `Selection Rules (${knowledge.constraints.length})`],
                ["profiles", `Document Profiles (${knowledge.profiles.length})`],
              ] as Array<[KnowledgeSubTab, string]>
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                className={`btn btn-sm ${kSub === id ? "btn-primary" : ""}`}
                onClick={() => setKSub(id)}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="grid-3" style={{ marginBottom: 14 }}>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="kl-q">Search</label>
              <input id="kl-q" value={kq} onChange={(e) => setKq(e.target.value)} placeholder="ID, title, applicability..." />
            </div>
            {kSub === "families" && (
              <div className="field" style={{ marginBottom: 0 }}>
                <label htmlFor="kl-dom">Domain</label>
                <select id="kl-dom" value={kDomain} onChange={(e) => setKDomain(e.target.value)}>
                  <option value="">All Domains</option>
                  {knowledge.domains.map((d: string) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>
            )}
            {kSub === "variants" && (
              <div className="field" style={{ marginBottom: 0 }}>
                <label htmlFor="kl-mat">Maturity</label>
                <select id="kl-mat" value={kMaturity} onChange={(e) => setKMaturity(e.target.value)}>
                  <option value="">All</option>
                  <option value="pilot">pilot</option>
                  <option value="candidate_variant_unverified">candidate_variant_unverified</option>
                  <option value="deferred">deferred</option>
                </select>
              </div>
            )}
          </div>

          {kSub === "families" && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Title</th>
                    <th>Domain</th>
                    <th>Priority</th>
                    <th>Coverage</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {knowledge.families.map((f: any) => (
                    <tr key={f.rule_id}>
                      <td className="mono">{f.rule_id}</td>
                      <td>{f.title}</td>
                      <td>{f.domain}</td>
                      <td className="mono">{f.priority}</td>
                      <td><StatusBadge status={f.coverage_status === "refined" ? "PASS" : "ACTIVE"} /> {f.coverage_status}</td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() =>
                            setDetailModal({
                              title: `${f.rule_id} — ${f.title}`,
                              body: (
                                <div>
                                  <p style={{ marginBottom: 12 }}>{f.clause_summary || "No base clause summary."}</p>
                                  <div className="kv-grid">
                                    <div className="kv-key">Domain</div><div>{f.domain}</div>
                                    <div className="kv-key">Parameters</div><div className="mono">{(f.parameters || []).join(", ") || "—"}</div>
                                    <div className="kv-key">Evidence</div><div className="mono">{(f.evidence || []).join(", ") || "—"}</div>
                                    <div className="kv-key">Semantic Variants</div><div className="mono">{(f.variants || []).join(", ") || "—"}</div>
                                  </div>
                                </div>
                              ),
                            })
                          }
                        >
                          View
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {kSub === "variants" && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Variant</th>
                    <th>Family</th>
                    <th>Name</th>
                    <th>Maturity</th>
                    <th>Model</th>
                    <th>Checks</th>
                    <th>Details</th>
                  </tr>
                </thead>
                <tbody>
                  {knowledge.variants.map((v: any) => (
                    <tr key={v.variant_id}>
                      <td className="mono">{v.variant_id}</td>
                      <td className="mono">{v.family_id}</td>
                      <td>{v.name}</td>
                      <td><StatusBadge status={v.maturity === "pilot" ? "READY" : v.maturity === "deferred" ? "PAUSED" : "ACTIVE"} /></td>
                      <td className="mono">{v.verification_model}</td>
                      <td className="mono">{(v.checks || []).join(", ")}</td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() =>
                            setDetailModal({
                              title: `${v.variant_id} — ${v.name}`,
                              body: (
                                <div>
                                  <div className="kv-grid" style={{ marginBottom: 14 }}>
                                    <div className="kv-key">Applicability</div><div>{v.applicability}</div>
                                    <div className="kv-key">Evidence Forms</div><div className="mono">{(v.evidence_forms || []).join(", ")}</div>
                                    <div className="kv-key">Verification Gates</div><div>{v.verification_gates}</div>
                                    <div className="kv-key">Typed Parameters</div>
                                    <div className="mono">
                                      {Object.entries(v.parameters || {})
                                        .map(([k, spec]: [string, any]) => `${k} (${spec.type}${spec.required ? ", req" : ""})`)
                                        .join("; ") || "None"}
                                    </div>
                                  </div>
                                  <strong>Alternative Wordings</strong>
                                  <div style={{ marginTop: 8, display: "grid", gap: 8 }}>
                                    {(v.wording_variants || []).map((w: any) => (
                                      <div key={w.id} style={{ padding: 10, border: "1px solid var(--border)", borderRadius: 6, background: "#f8fafc" }}>
                                        <div className="mono" style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>{w.id}</div>
                                        <div style={{ fontSize: 13 }}>{w.text}</div>
                                      </div>
                                    ))}
                                  </div>
                                </div>
                              ),
                            })
                          }
                        >
                          View
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {kSub === "constraints" && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Requirement</th>
                    <th>Guard / Incompatibility</th>
                  </tr>
                </thead>
                <tbody>
                  {knowledge.constraints.map((c: any) => (
                    <tr key={c.id}>
                      <td className="mono">{c.id}</td>
                      <td>{c.requirement}</td>
                      <td>{c.incompatibility_or_guard}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {kSub === "profiles" && (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Profile</th>
                    <th>Title</th>
                    <th>Status</th>
                    <th>Candidate Families</th>
                    <th>Refined Variants</th>
                  </tr>
                </thead>
                <tbody>
                  {knowledge.profiles.map((p: any) => (
                    <tr key={p.template_id}>
                      <td className="mono">{p.template_id}</td>
                      <td>{p.title}</td>
                      <td>{p.status}</td>
                      <td className="mono">{(p.candidate_family_ids || []).join(", ") || "—"}</td>
                      <td className="mono">{(p.refined_variant_ids || []).join(", ") || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* 3. TEMPLATE LIBRARY */}
      {section === "templates" && tplData && (
        <div className="card">
          <div className="grid-4" style={{ marginBottom: 14, alignItems: "end" }}>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="tl-q">Search Templates</label>
              <input id="tl-q" value={tq} onChange={(e) => setTq(e.target.value)} placeholder="G01, Invoice, SOW..." />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="tl-cat">Category</label>
              <select id="tl-cat" value={tCategory} onChange={(e) => setTCategory(e.target.value)}>
                <option value="">All Categories</option>
                <option value="contract">Contract</option>
                <option value="enterprise_evidence">Enterprise Evidence</option>
              </select>
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="tl-prof">Profile</label>
              <select id="tl-prof" value={tProfile} onChange={(e) => setTProfile(e.target.value)}>
                <option value="">All Profiles</option>
                {tplData.profiles.map((p: string) => (
                  <option key={p} value={p}>{p}</option>
                ))}
              </select>
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label style={{ display: "flex", alignItems: "center", gap: 8, cursor: "pointer" }}>
                <input type="checkbox" checked={tReadyOnly} onChange={(e) => setTReadyOnly(e.target.checked)} style={{ width: "auto" }} />
                Document Maker ready only
              </label>
            </div>
          </div>

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Template ID</th>
                  <th>Profile</th>
                  <th>Title</th>
                  <th>Category</th>
                  <th>Sections / Tables</th>
                  <th>Support Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {tplData.templates.map((t: any) => (
                  <tr key={t.template_id}>
                    <td className="mono">{t.template_id}</td>
                    <td className="mono">{t.profile_id}</td>
                    <td>{t.title}</td>
                    <td className="mono">{t.category === "contract" ? "Contract" : "Evidence"}</td>
                    <td className="mono">{t.sections.length} sec · {t.tables.length} tbl</td>
                    <td><StatusBadge status={t.doc_maker_ready ? "READY" : "NEUTRAL"} /> {t.support_status}</td>
                    <td>
                      <div className="btn-row" style={{ flexWrap: "nowrap" }}>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() =>
                            setDetailModal({
                              title: `${t.template_id} — ${t.title}`,
                              body: (
                                <div>
                                  <div className="kv-grid" style={{ marginBottom: 14 }}>
                                    <div className="kv-key">Purpose</div><div>{t.intended_context || t.title}</div>
                                    <div className="kv-key">Required Fields</div><div className="mono">{t.required_fields.join(", ") || "—"}</div>
                                    <div className="kv-key">Linked Families</div><div className="mono">{t.candidate_family_ids.join(", ") || "—"}</div>
                                    <div className="kv-key">Refined Variants</div><div className="mono">{t.refined_variant_ids.join(", ") || "—"}</div>
                                  </div>
                                  <strong>Sections</strong>
                                  <ul style={{ margin: "6px 0 12px 18px", fontSize: 13 }}>
                                    {t.sections.map((s: any) => (
                                      <li key={s.data_key}><span className="mono">{s.heading}</span> ({s.optional ? "optional" : "required"})</li>
                                    ))}
                                  </ul>
                                  <strong>Tables / Schedules</strong>
                                  <ul style={{ margin: "6px 0 0 18px", fontSize: 13 }}>
                                    {t.tables.map((tb: any) => (
                                      <li key={tb.data_key}>
                                        <span className="mono">{tb.heading}</span> ({tb.optional ? "optional" : "required"}): <span className="mono">{tb.columns.join(", ")}</span>
                                      </li>
                                    ))}
                                  </ul>
                                </div>
                              ),
                            })
                          }
                        >
                          Inspect
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm btn-primary"
                          onClick={() => openFile(t.download_url, `${t.template_id}.docx`, false)}
                        >
                          DOCX
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 4. GENERATED DOCUMENTS */}
      {section === "generated" && genData && (
        <div className="card">
          <div className="grid-3" style={{ marginBottom: 14, alignItems: "end" }}>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="gd-q">Search Generated</label>
              <input id="gd-q" value={gq} onChange={(e) => setGq(e.target.value)} placeholder="Doc ID, contract, pack..." />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="gd-sup">Supplier</label>
              <select id="gd-sup" value={gSupplier} onChange={(e) => setGSupplier(e.target.value)}>
                <option value="">All Suppliers</option>
                {genData.suppliers.map((s: string) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="gd-cat">Category</label>
              <select id="gd-cat" value={gCategory} onChange={(e) => setGCategory(e.target.value)}>
                <option value="">All Categories</option>
                <option value="contract">Contracts &amp; Agreements</option>
                <option value="enterprise_evidence">Supporting Evidence</option>
              </select>
            </div>
          </div>

          {genData.documents.length === 0 ? (
            <div className="empty-state">No generated documents match your filter.</div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Document</th>
                    <th>Pack / Contract</th>
                    <th>Supplier</th>
                    <th>Template</th>
                    <th>Rev</th>
                    <th>Issued</th>
                    <th>Pages</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {genData.documents.map((d: any) => (
                    <tr key={`${d.pack_key}-${d.doc_id}`}>
                      <td className="mono">{d.doc_id}</td>
                      <td className="mono">{d.pack_id}</td>
                      <td>{d.supplier_name}</td>
                      <td className="mono">{d.template_id}</td>
                      <td className="mono">{d.revision}</td>
                      <td className="mono">{d.issued_on}</td>
                      <td className="mono">{d.page_count ?? "—"}</td>
                      <td>
                        <div className="btn-row" style={{ flexWrap: "nowrap" }}>
                          {d.pdf_url && (
                            <button
                              type="button"
                              className="btn btn-sm btn-primary"
                              onClick={() => openFile(d.pdf_url, `${d.doc_id}.pdf`, true)}
                            >
                              Preview PDF
                            </button>
                          )}
                          {d.pdf_url && (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => openFile(d.pdf_url, `${d.doc_id}.pdf`, false)}
                            >
                              PDF
                            </button>
                          )}
                          {d.docx_url && (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => openFile(d.docx_url, `${d.doc_id}.docx`, false)}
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
          )}
        </div>
      )}

      {detailModal && (
        <Modal title={detailModal.title} wide onClose={() => setDetailModal(null)}>
          {detailModal.body}
        </Modal>
      )}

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

      {genModalOpen && (
        <Modal
          title="Generate Contract Pack (DOCX + Native PDF)"
          onClose={() => setGenModalOpen(false)}
        >
          <div className="field">
            <label htmlFor="dl-gen-preset">Configuration Preset</label>
            <select
              id="dl-gen-preset"
              value={genPresetKey}
              onChange={(e) => setGenPresetKey(e.target.value)}
            >
              {presets.map((p) => (
                <option key={p.key} value={p.key}>
                  {p.pack_id} · {p.pack_type} ({p.supplier_name})
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="dl-gen-seed">Deterministic Seed</label>
            <input
              id="dl-gen-seed"
              type="number"
              min={0}
              value={genSeed}
              onChange={(e) => setGenSeed(Number(e.target.value))}
            />
          </div>
          <div className="btn-row">
            <button
              type="button"
              className="btn btn-primary"
              disabled={genBusy || !genPresetKey}
              onClick={handleGeneratePack}
            >
              {genBusy ? "Generating..." : "Generate Pack"}
            </button>
            <button type="button" className="btn" onClick={() => setGenModalOpen(false)}>
              Cancel
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
