import type {
  AdminConfig,
  AdminStatus,
  ApiErrorEnvelope,
  ClockAdvanceResponse,
  ConfigValidationResult,
  EventExecutionResult,
  EventsListResponse,
  IntegrityValidationResult,
  RunHistoryItem,
  SourceDetailResponse,
  SourceListResponse,
  TemplateInfo,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export class HttpApiError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details: ApiErrorEnvelope["error"]["details"];

  constructor(
    status: number,
    code: string,
    message: string,
    details: ApiErrorEnvelope["error"]["details"] = [],
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function parseError(res: Response): Promise<HttpApiError> {
  try {
    const json = (await res.json()) as ApiErrorEnvelope;
    if (json?.error?.message) {
      return new HttpApiError(
        res.status,
        json.error.code || `HTTP_${res.status}`,
        json.error.message,
        json.error.details || [],
      );
    }
  } catch {
    // Fallback below
  }
  return new HttpApiError(res.status, `HTTP_${res.status}`, res.statusText || "Request failed");
}

function buildHeaders(token: string, hasBody: boolean): HeadersInit {
  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (hasBody) {
    headers["Content-Type"] = "application/json";
  }
  return headers;
}

async function requestJson<T>(
  path: string,
  token: string,
  options: RequestInit = {},
): Promise<T> {
  const hasBody = options.body !== undefined;
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...buildHeaders(token, hasBody),
      ...(options.headers ?? {}),
    },
  });
  if (!res.ok) {
    throw await parseError(res);
  }
  return (await res.json()) as T;
}

async function requestBlob(
  path: string,
  token: string,
  options: RequestInit = {},
): Promise<{ blob: Blob; filename: string; sha256: string | null }> {
  const hasBody = options.body !== undefined;
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...buildHeaders(token, hasBody),
      ...(options.headers ?? {}),
    },
  });
  if (!res.ok) {
    throw await parseError(res);
  }
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match ? match[1] : "document.pdf";
  const sha256 = res.headers.get("X-Content-SHA256");
  return { blob, filename, sha256 };
}

export const api = {
  getHealth: async (): Promise<{ status: string; version: string }> => {
    const res = await fetch(`${API_BASE}/healthz`);
    if (!res.ok) throw await parseError(res);
    return (await res.json()) as { status: string; version: string };
  },

  getStatus: (adminToken: string) =>
    requestJson<AdminStatus>("/api/v1/admin/status", adminToken),

  getConfig: (adminToken: string) =>
    requestJson<AdminConfig>("/api/v1/admin/config", adminToken),

  getConfigs: (adminToken: string) =>
    requestJson<{ configs: AdminConfig[] }>("/api/v1/admin/configs", adminToken),

  saveConfig: (adminToken: string, body: Record<string, unknown>, expectedRevision: number) =>
    requestJson<AdminConfig>("/api/v1/admin/configs", adminToken, {
      method: "POST",
      body: JSON.stringify({ body, expected_revision: expectedRevision }),
    }),

  validateConfig: (adminToken: string, body: unknown) =>
    requestJson<ConfigValidationResult>("/api/v1/admin/config/validate", adminToken, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  initialize: (
    adminToken: string,
    expectedEpoch: number,
    throughStage = 5,
    configId: string | null = null,
  ) =>
    requestJson<{ run_id: string; status: string; epoch: number; counts: Record<string, number> }>(
      "/api/v1/admin/initialize",
      adminToken,
      {
        method: "POST",
        body: JSON.stringify({
          expected_epoch: expectedEpoch,
          config_id: configId,
          through_stage: throughStage,
          confirm_reset: false,
        }),
      },
    ),

  saveTemplate: (
    adminToken: string,
    key: string,
    baseVersion: number,
    content: string,
    expectedRevision: number,
  ) =>
    requestJson<{ id: string; template_key: string; version: number; created_at: string }>(
      "/api/v1/admin/templates",
      adminToken,
      {
        method: "POST",
        body: JSON.stringify({
          key,
          base_version: baseVersion,
          content,
          expected_revision: expectedRevision,
        }),
      },
    ),

  reset: (adminToken: string, expectedEpoch: number, confirmation: string) =>
    requestJson<{ status: string; epoch: number; archived_run_id: string | null; storage_removed: boolean }>(
      "/api/v1/admin/reset",
      adminToken,
      {
        method: "POST",
        body: JSON.stringify({
          expected_epoch: expectedEpoch,
          confirmation,
        }),
      },
    ),

  getRuns: (adminToken: string) =>
    requestJson<{ runs: RunHistoryItem[] }>("/api/v1/admin/runs", adminToken),

  getValidation: (adminToken: string) =>
    requestJson<IntegrityValidationResult>("/api/v1/admin/validation", adminToken),

  getTemplates: (adminToken: string) =>
    requestJson<{ templates: TemplateInfo[] }>("/api/v1/admin/templates", adminToken),

  previewTemplatePdf: (
    adminToken: string,
    templateKey: string,
    version: number,
    params: Record<string, unknown>,
  ) =>
    requestBlob("/api/v1/admin/templates/preview", adminToken, {
      method: "POST",
      body: JSON.stringify({ template_key: templateKey, version, params }),
    }),

  listSource: (
    token: string,
    prefix: string,
    resource: string,
    params: {
      limit?: number;
      offset?: number;
      supplier_id?: string;
      updated_since?: string;
    } = {},
  ) => {
    const qs = new URLSearchParams();
    if (params.limit !== undefined) qs.set("limit", String(params.limit));
    if (params.offset !== undefined) qs.set("offset", String(params.offset));
    if (params.supplier_id) qs.set("supplier_id", params.supplier_id);
    if (params.updated_since) qs.set("updated_since", params.updated_since);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<SourceListResponse>(`/api/v1/${prefix}/${resource}${suffix}`, token);
  },

  getSourceRecord: (token: string, prefix: string, resource: string, id: string) =>
    requestJson<SourceDetailResponse>(
      `/api/v1/${prefix}/${resource}/${encodeURIComponent(id)}`,
      token,
    ),

  downloadDocument: (token: string, documentId: string) =>
    requestBlob(`/api/v1/dms/documents/${encodeURIComponent(documentId)}/download`, token),

  getEvents: (adminToken: string, status?: string) => {
    const suffix = status ? `?status=${encodeURIComponent(status)}` : "";
    return requestJson<EventsListResponse>(`/api/v1/admin/events${suffix}`, adminToken);
  },

  executeEvent: (adminToken: string, expectedEpoch: number, eventKey: string) =>
    requestJson<{ epoch: number; business_time: string; execution: EventExecutionResult }>(
      `/api/v1/admin/events/${encodeURIComponent(eventKey)}/execute`,
      adminToken,
      {
        method: "POST",
        body: JSON.stringify({ expected_epoch: expectedEpoch }),
      },
    ),

  advanceClock: (adminToken: string, expectedEpoch: number, to: string) =>
    requestJson<ClockAdvanceResponse>("/api/v1/admin/clock/advance", adminToken, {
      method: "POST",
      body: JSON.stringify({ expected_epoch: expectedEpoch, to }),
    }),

  pauseRun: (adminToken: string, expectedEpoch: number) =>
    requestJson<{ epoch: number; status: string; business_time: string }>(
      "/api/v1/admin/pause",
      adminToken,
      {
        method: "POST",
        body: JSON.stringify({ expected_epoch: expectedEpoch }),
      },
    ),

  resumeRun: (adminToken: string, expectedEpoch: number) =>
    requestJson<{ epoch: number; status: string; business_time: string }>(
      "/api/v1/admin/resume",
      adminToken,
      {
        method: "POST",
        body: JSON.stringify({ expected_epoch: expectedEpoch }),
      },
    ),

  docMakerLibraries: (adminToken: string) =>
    requestJson<Record<string, unknown>>("/api/v1/admin/doc-maker/libraries", adminToken),

  docMakerConfigs: (adminToken: string) =>
    requestJson<{
      presets: Array<{
        key: string;
        pack_id: string;
        pack_type: string;
        supplier_name: string;
        document_count: number;
        config: Record<string, unknown>;
      }>;
      evidence_samples: Array<Record<string, unknown>>;
    }>("/api/v1/admin/doc-maker/configs", adminToken),

  docMakerValidate: (adminToken: string, config: Record<string, unknown>) =>
    requestJson<{
      valid: boolean;
      errors: Array<{ code: string; message: string; details?: unknown[] }>;
      warnings: string[];
    }>("/api/v1/admin/doc-maker/validate", adminToken, {
      method: "POST",
      body: JSON.stringify(config),
    }),

  docMakerGeneratePack: (
    adminToken: string,
    config: Record<string, unknown>,
    seed: number,
    convertPdf = true,
  ) =>
    requestJson<{
      pack_key: string;
      pack_id: string;
      pack_type: string;
      seed: number;
      validation_summary: Record<string, unknown>;
      documents: Array<Record<string, unknown>>;
      blocked_documents: Array<Record<string, unknown>>;
      facts_url: string;
    }>("/api/v1/admin/doc-maker/packs/generate", adminToken, {
      method: "POST",
      body: JSON.stringify({ config, seed, convert_pdf: convertPdf }),
    }),

  docMakerListPacks: (adminToken: string) =>
    requestJson<{ packs: Array<Record<string, unknown>> }>(
      "/api/v1/admin/doc-maker/packs",
      adminToken,
    ),

  docMakerGetFacts: (adminToken: string, factsUrl: string) =>
    requestJson<Record<string, unknown>>(factsUrl, adminToken),

  docMakerDownload: (adminToken: string, url: string) => requestBlob(url, adminToken),

  lifecycleStories: (adminToken: string) =>
    requestJson<{
      stories: Array<{
        story_id: string;
        story_type: string;
        title: string;
        pack_id: string;
        contract_id: string;
        supplier_name: string;
        scope: string;
        lifecycle_count: number;
        triggerable_count: number;
      }>;
    }>("/api/v1/admin/lifecycles/stories", adminToken),

  lifecycleList: (
    adminToken: string,
    params: { story_id?: string; triggerable_only?: boolean } = {},
  ) => {
    const qs = new URLSearchParams();
    if (params.story_id) qs.set("story_id", params.story_id);
    if (params.triggerable_only) qs.set("triggerable_only", "true");
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<{
      lifecycles: Array<{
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
        eligible_triggers: Array<{
          trigger: string;
          from: string[];
          to: string;
          evidence: string | null;
          desc: string;
        }>;
        history: Array<{
          seq: number;
          trigger: string;
          from_state: string | null;
          to_state: string;
          evidence_profile: string | null;
          note: string;
          executed_at: string;
        }>;
      }>;
    }>(`/api/v1/admin/lifecycles${suffix}`, adminToken);
  },

  lifecycleCreate: (adminToken: string, storyId: string, scope: string) =>
    requestJson<Record<string, unknown>>("/api/v1/admin/lifecycles", adminToken, {
      method: "POST",
      body: JSON.stringify({ story_id: storyId, scope }),
    }),

  lifecycleFireTrigger: (
    adminToken: string,
    lifecycleId: string,
    triggerCode: string,
    note = "",
  ) =>
    requestJson<Record<string, unknown>>(
      `/api/v1/admin/lifecycles/${encodeURIComponent(lifecycleId)}/triggers/${encodeURIComponent(triggerCode)}`,
      adminToken,
      {
        method: "POST",
        body: JSON.stringify({ note }),
      },
    ),

  lifecycleSyncPacks: (adminToken: string) =>
    requestJson<{ added_stories: number; added_lifecycles: number }>(
      "/api/v1/admin/lifecycles/sync",
      adminToken,
      { method: "POST" },
    ),

  docLibraryOverview: (adminToken: string) =>
    requestJson<Record<string, unknown>>("/api/v1/admin/doc-library/overview", adminToken),

  docLibraryKnowledge: (
    adminToken: string,
    params: { q?: string; domain?: string; maturity?: string } = {},
  ) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.domain) qs.set("domain", params.domain);
    if (params.maturity) qs.set("maturity", params.maturity);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<Record<string, unknown>>(`/api/v1/admin/doc-library/knowledge${suffix}`, adminToken);
  },

  docLibraryTemplates: (
    adminToken: string,
    params: { q?: string; category?: string; profile_id?: string; ready_only?: boolean } = {},
  ) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.category) qs.set("category", params.category);
    if (params.profile_id) qs.set("profile_id", params.profile_id);
    if (params.ready_only) qs.set("ready_only", "true");
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<Record<string, unknown>>(`/api/v1/admin/doc-library/templates${suffix}`, adminToken);
  },

  docLibraryGenerated: (
    adminToken: string,
    params: { q?: string; category?: string; supplier?: string; pack_id?: string } = {},
  ) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.category) qs.set("category", params.category);
    if (params.supplier) qs.set("supplier", params.supplier);
    if (params.pack_id) qs.set("pack_id", params.pack_id);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<Record<string, unknown>>(`/api/v1/admin/doc-library/generated${suffix}`, adminToken);
  },

  getV4Schema: () =>
    requestJson<Record<string, unknown>>("/api/v1/v4/config/schema", ""),

  getV4Presets: () =>
    requestJson<{ default: string; presets: string[] }>("/api/v1/v4/config/presets", ""),

  getV4Preset: (presetName: string) =>
    requestJson<{ preset: string; config_hash: string; config: Record<string, unknown> }>(
      `/api/v1/v4/config/presets/${encodeURIComponent(presetName)}`,
      "",
    ),

  validateV4Config: (config: Record<string, unknown>) =>
    requestJson<{ valid: boolean; config_hash: string }>("/api/v1/v4/config/validate", "", {
      method: "POST",
      body: JSON.stringify(config),
    }),

  getV4SchemaStatus: () =>
    requestJson<{ schemas: Record<string, number>; total_tables: number }>(
      "/api/v1/v4/schema/status",
      "",
    ),

  browseV4Domains: () =>
    requestJson<{ domains: Array<{ schema: string; table_count: number }>; total_tables: number }>(
      "/api/v1/v4/browse/domains",
      "",
    ),

  browseV4Schema: (schema: string) =>
    requestJson<{ schema: string; tables: Array<{ table: string; row_count: number }> }>(
      `/api/v1/v4/browse/${encodeURIComponent(schema)}`,
      "",
    ),

  browseV4Table: (schema: string, table: string, limit = 50, offset = 0) =>
    requestJson<{
      schema: string;
      table: string;
      tenant_id: string | null;
      pagination: { total: number; limit: number; offset: number };
      data: Array<Record<string, unknown>>;
    }>(
      `/api/v1/v4/browse/${encodeURIComponent(schema)}/${encodeURIComponent(table)}?limit=${limit}&offset=${offset}`,
      "",
    ),

  generateV4Dataset: (preset: string, config?: Record<string, unknown>) =>
    requestJson<{
      tenant_id: string;
      tenant_key: string;
      profile: string;
      seed: number;
      config_hash: string;
      storage_mb: number;
      max_storage_mb: number;
      counts: Record<string, number>;
    }>("/api/v1/v4/generate", "", {
      method: "POST",
      body: JSON.stringify({ preset, config: config ?? null }),
    }),

  getV4Events: () =>
    requestJson<{
      events: Array<{ key: string; title: string; domain: string; scenario: string; description: string; status: string }>;
      business_time: string;
    }>("/api/v1/v4/events", ""),

  executeV4Event: (eventKey: string) =>
    requestJson<{ event_key: string; already_executed: boolean; outcome: string; details?: Record<string, unknown> }>(
      `/api/v1/v4/events/${encodeURIComponent(eventKey)}/execute`,
      "",
      { method: "POST" },
    ),

  advanceV4Clock: (to: string) =>
    requestJson<{ business_time: string; status: string }>("/api/v1/v4/clock/advance", "", {
      method: "POST",
      body: JSON.stringify({ to }),
    }),
};
