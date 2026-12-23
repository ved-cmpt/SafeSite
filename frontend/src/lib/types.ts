/** API response types (mirrors the backend schemas, snake_case preserved). */

export type Ref = { id: string; name: string };
export type Page<T> = { items: T[]; total: number; page: number; page_size: number };
export type Band = "low" | "moderate" | "high" | "critical";
export type Role = "worker" | "supervisor" | "hse_coordinator" | "admin";

export type RiskSummary = {
  id: string;
  kind: string;
  likelihood: number;
  severity: number;
  score: number;
  band: Band;
  review_status: "proposed" | "reviewed";
};

export type Persona = { id: string; display_name: string; job_title: string; role: Role; role_label: string };

export type Me = {
  user: Persona;
  workspace: {
    id: string;
    name: string;
    timezone: string;
    is_demo: boolean;
    expires_at: string | null;
    idle_timeout_seconds: number;
    records_created: number;
    record_quota: number;
  };
  sites: { id: string; code: string; name: string; status: "active" | "archived" }[];
  personas: Persona[];
  unread_notifications: number;
  permissions: Record<
    | "report"
    | "triage"
    | "assess"
    | "assign_actions"
    | "verify_actions"
    | "close_records"
    | "inspections"
    | "schedule_inspections"
    | "manage_templates"
    | "analytics"
    | "manage_sites"
    | "manage_users"
    | "export"
    | "save_findings",
    boolean
  >;
  walkthrough: { start_inspection_id: string | null; start_action_id: string | null; example_inspection_id: string | null } | null;
};

type Common = {
  id: string;
  reference: string;
  site: Ref;
  reporter: Ref;
  title: string;
  location: string;
  status: string;
  status_reason: string;
  closed_at: string | null;
  submitted_at: string | null;
  risk: RiskSummary | null;
  open_actions: number;
  version: number;
  created_at: string;
  updated_at: string;
  allowed_transitions: string[];
  can_edit: boolean;
  can_assess: boolean;
  can_add_action: boolean;
};

export type Hazard = Common & {
  category: string;
  description: string;
  observed_at: string;
  immediate_controls: string;
  suggested_follow_up: string;
  reviewed_by: Ref | null;
  closure_reason: string;
};

export type Incident = Common & {
  kind: string;
  occurred_at: string;
  reported_at: string;
  summary: string;
  immediate_response: string;
  potential_consequence: string;
  contributing_factors: string;
  investigation_summary: string;
  no_action_rationale: string;
  can_edit_investigation: boolean;
};

export type Assessment = {
  id: string;
  kind: "initial" | "residual";
  likelihood: number;
  likelihood_label: string;
  severity: number;
  severity_label: string;
  score: number;
  band: Band;
  matrix_version: string;
  rationale: string;
  control_type: string;
  control_description: string;
  assessor: Ref;
  review_status: "proposed" | "reviewed";
  reviewed_by: Ref | null;
  reviewed_at: string | null;
  created_at: string;
};

export type Action = {
  id: string;
  reference: string;
  site: Ref;
  source: { type: "hazard" | "incident" | "inspection"; id: string; reference: string; title: string; status: string; finding_id: string | null };
  title: string;
  description: string;
  control_type: string;
  priority: "low" | "medium" | "high" | "urgent";
  required: boolean;
  owner: Ref;
  due_date: string;
  status: string;
  is_overdue: boolean;
  days_overdue: number;
  completion_note: string;
  evidence_reference: string;
  completed_by: Ref | null;
  submitted_at: string | null;
  verifier: Ref | null;
  verified_at: string | null;
  rejection_reason: string;
  cancel_reason: string;
  cancel_disposition: string | null;
  replacement_action_id: string | null;
  created_by: Ref;
  version: number;
  created_at: string;
  updated_at: string;
  allowed_transitions: string[];
  can_edit: boolean;
  verification_block_reason: string | null;
};

export type TemplateItem = { id: string; position: number; question: string; category: string; required: boolean };

export type Template = {
  id: string;
  title: string;
  description: string;
  published_version: number;
  published_version_id: string;
  item_count: number;
  versions: { id: string; version: number; title: string; change_note: string; created_at: string; items: TemplateItem[]; inspections_using: number }[];
};

export type Answer = {
  id: string | null;
  item: TemplateItem;
  result: "pass" | "fail" | "na" | null;
  notes: string;
  answered_by: Ref | null;
  answered_at: string | null;
  linked_hazard: Ref | null;
  disposition_note: string;
  disposition_by: Ref | null;
  actions: { id: string; reference: string; title: string; status: string }[];
  disposed: boolean;
};

export type Inspection = {
  id: string;
  reference: string;
  site: Ref;
  template: Ref;
  template_version: number;
  inspector: Ref;
  area: string;
  scheduled_for: string;
  started_at: string | null;
  submitted_at: string | null;
  reviewed_by: Ref | null;
  reviewed_at: string | null;
  closed_at: string | null;
  status: string;
  version: number;
  summary: {
    total_items: number;
    answered: number;
    required_unanswered: number;
    passed: number;
    failed: number;
    not_applicable: number;
    pass_percentage: number | null;
    open_findings: number;
  };
  created_at: string;
  allowed_transitions: string[];
  can_answer: boolean;
  can_dispose: boolean;
  can_add_action: boolean;
  answers: Answer[];
};

export type Notification = {
  id: string;
  type: string;
  priority: "normal" | "high";
  resource_type: string;
  resource_id: string;
  title: string;
  delivery_status: string;
  read_at: string | null;
  created_at: string;
};

export type AuditEvent = {
  id: string;
  actor: string;
  action: string;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  reason: string;
  request_id: string;
  created_at: string;
};

export type Site = {
  id: string;
  code: string;
  name: string;
  location: string;
  status: "active" | "archived";
  version: number;
  open_hazards: number;
  open_actions: number;
  member_count: number;
};

export type User = { id: string; display_name: string; job_title: string; role: Role; role_label: string; active: boolean; site_ids: string[] };

export type SearchHit = { type: "hazard" | "incident" | "action" | "inspection"; id: string; reference: string; title: string; status: string; site: string };

export type Evidence = {
  id: string;
  caption: string;
  media_type: string;
  size_bytes: number;
  object_key: string;
  uploaded_by: string;
  created_at: string;
  parent_type: "hazard" | "incident" | "action";
  parent_id: string;
  parent_reference: string;
};

export type Dashboard = {
  filters: { site_id: string | null; from: string; to: string; category: string | null; timezone: string };
  as_of: string;
  backlog: {
    open_hazards: number;
    open_incidents: number;
    open_actions: number;
    overdue_actions: number;
    awaiting_verification: number;
    awaiting_hse_review: number;
  };
  period: {
    hazards_reported: number;
    incidents_reported: number;
    near_misses: number;
    incidents_by_kind: Record<string, number>;
    verified_closure_rate: { verified: number; denominator: number; rate: number | null; status: "ok" | "unavailable" };
    inspection_pass: { pass: number; fail: number; not_applicable: number; percentage: number | null; status: "ok" | "unavailable"; inspections: number };
  };
  risk_distribution: { bands: { band: Band; count: number }[]; unassessed: number };
  incidents_over_time: ({ week: string } & Record<string, number | string>)[];
  hazard_category_trend: ({ week: string } & Record<string, number | string>)[];
  hazard_category_totals: { category: string; count: number }[];
  inspection_outcomes: { reference: string; id: string; pass: number; fail: number; na: number }[];
  overdue_by_site: { site_id: string; site: string; open: number; overdue: number }[];
  action_aging: { bucket: string; count: number }[];
};

export type Report = {
  key: string;
  title: string;
  date_basis: string;
  columns: string[];
  rows: (string | number | boolean)[][];
  total: number;
  page: number;
  page_size: number;
  generated_at: string;
  synthetic_data: boolean;
};

/* ------------------------------------------------------------------ research */

export type ResearchSeries = { id: string; label: string; periods: string[]; basis: string; comparable_within: boolean };

export type ResearchDataset = {
  key: string;
  title: string;
  classification: "public" | "synthetic";
  dimension: string;
  publisher: string;
  geography: string;
  industry: string;
  unit: string;
  version: string;
  retrieved: string;
  licence: { name: string; url: string; attribution: string; terms_checked: string; redistribution: string };
  inclusion_criteria: string;
  limits: string[];
  exposure_data: string;
  series: ResearchSeries[];
  periods: string[];
  categories: { code: string; label: string }[];
  source_files: { title: string; landing_url: string; file_url: string; tables: string; catalogue_date_modified: string; sha256: string }[];
  quality: {
    raw_rows: number;
    retained_rows: number;
    excluded_rows: number;
    subtotal_rows: number;
    suppressed_cells: number;
    duplicate_keys: number;
    excluded: { line: number; period: string; category_code: string; row_type: string; reason: string }[];
    suppressed: { line: number; period: string; category: string }[];
    reconciliation: { period: string; components_known: number; unknown_components: number; published_total: number | null; difference: number | null; status: string }[];
  };
};

export type ResearchCategory = {
  code: string;
  label: string;
  count: number | null;
  unknown_cells: number;
  complete: boolean;
  share: number | null;
  denominator: number;
  note: string;
};

export type ResearchSummary = {
  dataset: ResearchDataset;
  selection: { periods: string[]; categories: string[] };
  series: ResearchSeries | null;
  observations: number;
  unknown_cells: number;
  categories: ResearchCategory[];
  by_period: { period: string; values: Record<string, number | null>; known_total: number; unknown_cells: number; published_total: number | null; series: string | null }[];
  comparisons: { code: string; label: string; from_period: string; to_period: string; from_value: number | null; to_value: number | null; change_pct: number | null; comparable: boolean; reason: string }[];
  rows: { line: number; period: string; category: string; label: string; original_label: string; value: number | null; flags: string[] }[];
  answer: {
    status: "supported" | "insufficient";
    headline: string;
    finding: { category: string; label: string; numerator: number; denominator: number; share: number; period: string } | null;
    evidence: string[];
    uncertainty: string[];
    next_checks: string[];
    caution?: string;
  };
};

/* ------------------------------------------------------------------ findings */

export type Finding = {
  id: string;
  reference: string;
  version: number;
  revision: number;
  status: "proposed" | "superseded";
  is_latest: boolean;
  source_type: "research" | "operational";
  source_key: string;
  source_label: string;
  source_version: string;
  current_source_version: string | null;
  source_changed: boolean;
  title: string;
  filters: Record<string, unknown>;
  measure: string;
  numerator: number | null;
  denominator: number | null;
  share: number | null;
  period_label: string;
  interpretation: string;
  uncertainty: string;
  proposed_follow_up: string;
  reviewer_role: string;
  verification_method: string;
  kind: "proposed_review";
  created_by: Ref;
  created_at: string;
  updated_at: string;
};

export type FindingDetail = Finding & { snapshot: Record<string, unknown>; versions: Finding[] };

/* ------------------------------------------------------------------ inspection trail */

export type TrailEvent = {
  at: string;
  kind: string;
  label: string;
  actor: Ref | null;
  status: string | null;
  reason: string | null;
  completion_note: string | null;
  evidence_reference: string | null;
};

export type TrailAction = {
  id: string;
  reference: string;
  title: string;
  status: string;
  owner: Ref;
  due_date: string;
  is_overdue: boolean;
  evidence_reference: string | null;
  completed_by: Ref | null;
  verifier: Ref | null;
  verified_at: string | null;
  returned_count: number;
  can_open: boolean;
  events: TrailEvent[];
};

export type Trail = {
  inspection_id: string;
  reference: string;
  status: string;
  site: Ref;
  area: string;
  template: string;
  template_version: number;
  inspector: Ref;
  items: {
    answer_id: string;
    position: number;
    question: string;
    category: string;
    observation: string;
    answered_by: Ref;
    answered_at: string;
    disposition_note: string | null;
    disposition_by: Ref | null;
    linked_hazard_id: string | null;
    actions: TrailAction[];
    state: "open" | "disposed" | "verified";
  }[];
  inspection_events: TrailEvent[];
  generated_at: string;
};
