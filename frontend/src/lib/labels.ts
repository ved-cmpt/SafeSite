/** Human-readable labels for API enums. */

export const HAZARD_CATEGORIES: Record<string, string> = {
  fall: "Fall",
  struck_by: "Struck-by",
  electrical: "Electrical",
  equipment: "Equipment",
  ergonomics: "Ergonomics",
  environmental: "Environmental",
  other: "Other",
};

export const INCIDENT_KINDS: Record<string, string> = {
  near_miss: "Near miss",
  injury_illness: "Injury / illness",
  property_damage: "Property damage",
  environmental: "Environmental",
  other: "Other",
};

export const CONTROL_TYPES: Record<string, string> = {
  elimination: "Elimination",
  substitution: "Substitution",
  engineering: "Engineering",
  administrative: "Administrative",
  ppe: "PPE",
  other: "Other",
};

export const PRIORITIES: Record<string, string> = { low: "Low", medium: "Medium", high: "High", urgent: "Urgent" };

export const STATUS_LABELS: Record<string, string> = {
  draft: "Draft",
  submitted: "Submitted",
  under_review: "Under review",
  action_required: "Action required",
  monitored: "Monitored",
  ready_for_review: "Ready for closure",
  closed: "Closed",
  voided: "Voided",
  investigation: "Investigation",
  verification: "Verification",
  scheduled: "Scheduled",
  in_progress: "In progress",
  reviewed: "Reviewed",
  open: "Open",
  verified: "Verified",
  canceled: "Cancelled",
};

export const LIKELIHOOD = ["Rare", "Unlikely", "Possible", "Likely", "Almost certain"];
export const SEVERITY = ["Minor", "Low", "Moderate", "Major", "Severe"];

export const BAND_LABELS: Record<string, string> = { low: "Low", moderate: "Moderate", high: "High", critical: "Critical" };

export function bandFor(score: number): "low" | "moderate" | "high" | "critical" {
  if (score <= 4) return "low";
  if (score <= 9) return "moderate";
  if (score <= 16) return "high";
  return "critical";
}

export const TRANSITION_LABELS: Record<string, string> = {
  submit: "Submit",
  start_review: "Start review",
  require_action: "Require action",
  monitor: "Monitor",
  request_closure: "Ready for closure",
  close: "Close",
  void: "Void",
  reopen: "Reopen",
  start_investigation: "Start investigation",
  mark_no_action_required: "No action required",
  request_verification: "Send to verification",
  start: "Start",
  review: "Mark reviewed",
  verify: "Verify",
  reject: "Reject",
  cancel: "Cancel action",
};

export const NOTIFICATION_TYPES: Record<string, string> = {
  new_report: "New report",
  high_risk: "High risk",
  assignment: "Assigned",
  reassignment: "Reassigned",
  due_soon: "Due soon",
  overdue: "Overdue",
  verification_requested: "Review requested",
  rejection: "Rejected",
  closure: "Closed",
  reopening: "Reopened",
};

export const AUDIT_ACTIONS: Record<string, string> = {
  created: "Reported",
  draft_edited: "Draft edited",
  amended: "Amended",
  risk_assessed: "Risk rated",
  risk_reviewed: "Rating reviewed by HSE",
  action_added: "Action added",
  investigation_updated: "Investigation updated",
  answer_recorded: "Answer recorded",
  finding_disposed: "Finding disposition",
  finding_linked_hazard: "Finding linked to hazard",
  scheduled: "Scheduled",
  reassigned: "Reassigned",
  due_date_changed: "Due date changed",
  updated: "Updated",
  version_published: "Version published",
  persona_switched: "Persona switched",
  archived: "Site archived",
  reactivated: "Site reactivated",
  exported: "Exported",
  ...TRANSITION_LABELS,
  review: "Reviewed",
  close: "Closed",
  verify: "Verified",
  reject: "Verification rejected",
  submit: "Submitted",
};

export function label(map: Record<string, string>, key: string | null | undefined): string {
  if (!key) return "";
  return map[key] ?? key.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
}
