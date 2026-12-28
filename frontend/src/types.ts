export type NavPage =
  | "overview"
  | "docmaker"
  | "config"
  | "templates"
  | "events"
  | "explorer";

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: Array<{ path?: string; message?: string; check?: string; violations?: string[] }>;
  };
}

export interface AdminStatus {
  implemented_stage: number;
  run_id: string | null;
  epoch: number;
  business_time: string | null;
  status: "EMPTY" | "INITIALIZING" | "READY" | "PAUSED" | "FAILED";
  counts: Record<string, number>;
  active_config_id: string | null;
}

export interface AdminConfig {
  id: string;
  revision: number;
  mode?: "CANONICAL" | "CUSTOM_GOODS";
  body: Record<string, unknown>;
  created_at: string;
}

export interface ConfigValidationResult {
  valid: boolean;
  errors: Array<{ path: string; message: string }>;
  warnings: string[];
  derived: Record<string, unknown>;
}

export interface RunHistoryItem {
  id: string;
  epoch: number;
  config_id: string;
  seed: number;
  business_time: string;
  status: string;
  started_at: string;
  source_changes_count: number;
}

export interface TemplateInfo {
  template_key: string;
  version: number;
  label: string;
  stage: number;
  allowed_fields: string[];
  required_fields: string[];
  sample_params: Record<string, string | number>;
  content: string;
}

export interface ValidationCheckItem {
  check: string;
  status: "PASS" | "FAIL";
  message: string;
  violations: string[];
}

export interface IntegrityValidationResult {
  overall_status: "PASS" | "FAIL";
  checks_passed: number;
  checks_failed: number;
  checks: ValidationCheckItem[];
}

export interface SourceListResponse {
  source: string;
  resource: string;
  data: Array<Record<string, unknown>>;
  pagination: {
    limit: number;
    offset: number;
    total: number;
  };
  epoch: number;
}

export interface SourceDetailResponse {
  source: string;
  resource: string;
  data: Record<string, unknown>;
  epoch: number;
}

export interface EventItem {
  id: string;
  run_id: string;
  event_key: string;
  event_type: string;
  due_at: string;
  config_id: string;
  payload: Record<string, unknown>;
  status: "PENDING" | "RUNNING" | "SUCCEEDED" | "FAILED" | "CANCELLED";
  attempts: number;
  last_error: string | null;
  created_at: string;
  executed_at: string | null;
}

export interface EventRuleItem {
  key: string;
  event_type: string;
  condition: Record<string, unknown>;
  action: string;
  template_key: string;
  delay_minutes: number;
  enabled: boolean;
}

export interface EventsListResponse {
  epoch: number;
  business_time: string | null;
  run_status: string;
  events: EventItem[];
  event_rules: EventRuleItem[];
}

export interface EventExecutionResult {
  event_key: string;
  event_type: string;
  due_at: string;
  status: string;
  idempotent_replay: boolean;
  result_id: string | null;
  enqueued: string[];
}

export interface ClockAdvanceResponse {
  epoch: number;
  business_time: string;
  executions: EventExecutionResult[];
}
