"""Safety records: hazards, incidents, risk assessments, inspections and actions."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, created_at_col, updated_at_col, uuid_pk
from app.models.org import ws_fk

HAZARD_CATEGORIES = (
    "fall",
    "struck_by",
    "electrical",
    "equipment",
    "ergonomics",
    "environmental",
    "other",
)
HAZARD_STATUSES = (
    "draft",
    "submitted",
    "under_review",
    "action_required",
    "monitored",
    "ready_for_review",
    "closed",
    "voided",
)
INCIDENT_KINDS = ("near_miss", "injury_illness", "property_damage", "environmental", "other")
INCIDENT_STATUSES = (
    "draft",
    "submitted",
    "under_review",
    "investigation",
    "action_required",
    "verification",
    "closed",
    "voided",
)
CONTROL_TYPES = ("elimination", "substitution", "engineering", "administrative", "ppe", "other")
RISK_BANDS = ("low", "moderate", "high", "critical")
ASSESSMENT_KINDS = ("initial", "residual")
REVIEW_STATUSES = ("proposed", "reviewed")
INSPECTION_STATUSES = ("scheduled", "in_progress", "submitted", "reviewed", "closed")
ANSWER_RESULTS = ("pass", "fail", "na")
ACTION_STATUSES = ("open", "in_progress", "submitted", "verified", "canceled")
ACTION_PRIORITIES = ("low", "medium", "high", "urgent")
CANCEL_DISPOSITIONS = ("replaced", "hse_disposition")


def _in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({quoted})"


def site_fk(table: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["workspace_id", "site_id"],
        ["sites.workspace_id", "sites.id"],
        name=f"fk_{table}_site_same_workspace",
    )


def user_fk(table: str, column: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["workspace_id", column],
        ["users.workspace_id", "users.id"],
        name=f"fk_{table}_{column}_same_workspace",
    )


def uid(nullable: bool = True, index: bool = False) -> Mapped[uuid.UUID | None]:
    return mapped_column(UUID(as_uuid=True), nullable=nullable, index=index)


class Hazard(Base):
    __tablename__ = "hazards"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_hazards_workspace_id_id"),
        UniqueConstraint("workspace_id", "reference", name="uq_hazards_workspace_reference"),
        CheckConstraint(_in("category", HAZARD_CATEGORIES), name="category_valid"),
        CheckConstraint(_in("status", HAZARD_STATUSES), name="status_valid"),
        site_fk("hazards"),
        user_fk("hazards", "reporter_id"),
        user_fk("hazards", "reviewed_by_id"),
        user_fk("hazards", "closed_by_id"),
        Index("ix_hazards_ws_site_status", "workspace_id", "site_id", "status"),
        Index("ix_hazards_ws_observed", "workspace_id", "observed_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    reference: Mapped[str] = mapped_column(String(16), nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    reporter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    location: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    immediate_controls: Mapped[str] = mapped_column(Text, nullable=False, default="")
    suggested_follow_up: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    status_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reviewed_by_id: Mapped[uuid.UUID | None] = uid()
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closure_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    closed_by_id: Mapped[uuid.UUID | None] = uid()
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_incidents_workspace_id_id"),
        UniqueConstraint("workspace_id", "reference", name="uq_incidents_workspace_reference"),
        CheckConstraint(_in("kind", INCIDENT_KINDS), name="kind_valid"),
        CheckConstraint(_in("status", INCIDENT_STATUSES), name="status_valid"),
        CheckConstraint("reported_at >= occurred_at", name="reported_after_occurred"),
        site_fk("incidents"),
        user_fk("incidents", "reporter_id"),
        user_fk("incidents", "closed_by_id"),
        Index("ix_incidents_ws_site_status", "workspace_id", "site_id", "status"),
        Index("ix_incidents_ws_occurred", "workspace_id", "occurred_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    reference: Mapped[str] = mapped_column(String(16), nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    reporter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    location: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    immediate_response: Mapped[str] = mapped_column(Text, nullable=False, default="")
    potential_consequence: Mapped[str] = mapped_column(Text, nullable=False, default="")
    contributing_factors: Mapped[str] = mapped_column(Text, nullable=False, default="")
    investigation_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    no_action_rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    status_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by_id: Mapped[uuid.UUID | None] = uid()
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (
        CheckConstraint("num_nonnulls(hazard_id, incident_id) = 1", name="exactly_one_parent"),
        CheckConstraint("likelihood BETWEEN 1 AND 5", name="likelihood_range"),
        CheckConstraint("severity BETWEEN 1 AND 5", name="severity_range"),
        CheckConstraint(_in("band", RISK_BANDS), name="band_valid"),
        CheckConstraint(_in("kind", ASSESSMENT_KINDS), name="kind_valid"),
        CheckConstraint(_in("control_type", CONTROL_TYPES), name="control_type_valid"),
        CheckConstraint(_in("review_status", REVIEW_STATUSES), name="review_status_valid"),
        ForeignKeyConstraint(
            ["workspace_id", "hazard_id"],
            ["hazards.workspace_id", "hazards.id"],
            name="fk_risk_assessments_hazard_same_workspace",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "incident_id"],
            ["incidents.workspace_id", "incidents.id"],
            name="fk_risk_assessments_incident_same_workspace",
        ),
        user_fk("risk_assessments", "assessor_id"),
        user_fk("risk_assessments", "reviewed_by_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    hazard_id: Mapped[uuid.UUID | None] = uid(index=True)
    incident_id: Mapped[uuid.UUID | None] = uid(index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    likelihood: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    severity: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    score: Mapped[int] = mapped_column(
        SmallInteger, Computed("likelihood * severity", persisted=True)
    )
    band: Mapped[str] = mapped_column(String(16), nullable=False)
    matrix_version: Mapped[str] = mapped_column(String(32), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    control_type: Mapped[str] = mapped_column(String(16), nullable=False)
    control_description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    assessor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="proposed")
    reviewed_by_id: Mapped[uuid.UUID | None] = uid()
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_col()


class InspectionTemplate(Base):
    __tablename__ = "inspection_templates"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_inspection_templates_workspace_id_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    published_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class TemplateVersion(Base):
    """An immutable published version of a template. Updates are blocked by a trigger."""

    __tablename__ = "template_versions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_template_versions_workspace_id_id"),
        UniqueConstraint("template_id", "version", name="uq_template_versions_template_version"),
        ForeignKeyConstraint(
            ["workspace_id", "template_id"],
            ["inspection_templates.workspace_id", "inspection_templates.id"],
            ondelete="CASCADE",
            name="fk_template_versions_template_same_workspace",
        ),
        user_fk("template_versions", "created_by_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    template_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    change_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by_id: Mapped[uuid.UUID | None] = uid()
    created_at: Mapped[datetime] = created_at_col()


class TemplateItem(Base):
    __tablename__ = "template_items"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_template_items_workspace_id_id"),
        UniqueConstraint("version_id", "position", name="uq_template_items_version_position"),
        ForeignKeyConstraint(
            ["workspace_id", "version_id"],
            ["template_versions.workspace_id", "template_versions.id"],
            ondelete="CASCADE",
            name="fk_template_items_version_same_workspace",
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    version_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    question: Mapped[str] = mapped_column(String(240), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class Inspection(Base):
    __tablename__ = "inspections"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_inspections_workspace_id_id"),
        UniqueConstraint("workspace_id", "reference", name="uq_inspections_workspace_reference"),
        CheckConstraint(_in("status", INSPECTION_STATUSES), name="status_valid"),
        site_fk("inspections"),
        user_fk("inspections", "inspector_id"),
        user_fk("inspections", "reviewed_by_id"),
        user_fk("inspections", "closed_by_id"),
        ForeignKeyConstraint(
            ["workspace_id", "template_version_id"],
            ["template_versions.workspace_id", "template_versions.id"],
            name="fk_inspections_version_same_workspace",
        ),
        Index("ix_inspections_ws_site_status", "workspace_id", "site_id", "status"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    reference: Mapped[str] = mapped_column(String(16), nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    template_version_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    inspector_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    area: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    scheduled_for: Mapped[date] = mapped_column(Date, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    reviewed_by_id: Mapped[uuid.UUID | None] = uid()
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by_id: Mapped[uuid.UUID | None] = uid()
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="scheduled")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by_id: Mapped[uuid.UUID | None] = uid()
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class InspectionAnswer(Base):
    __tablename__ = "inspection_answers"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_inspection_answers_workspace_id_id"),
        UniqueConstraint("inspection_id", "item_id", name="uq_inspection_answers_inspection_item"),
        CheckConstraint(_in("result", ANSWER_RESULTS), name="result_valid"),
        CheckConstraint("result = 'pass' OR length(trim(notes)) > 0", name="fail_na_require_notes"),
        ForeignKeyConstraint(
            ["workspace_id", "inspection_id"],
            ["inspections.workspace_id", "inspections.id"],
            ondelete="CASCADE",
            name="fk_inspection_answers_inspection_same_workspace",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "item_id"],
            ["template_items.workspace_id", "template_items.id"],
            name="fk_inspection_answers_item_same_workspace",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "linked_hazard_id"],
            ["hazards.workspace_id", "hazards.id"],
            name="fk_inspection_answers_hazard_same_workspace",
        ),
        user_fk("inspection_answers", "answered_by_id"),
        user_fk("inspection_answers", "disposition_by_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    inspection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    result: Mapped[str] = mapped_column(String(8), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    answered_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    answered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    linked_hazard_id: Mapped[uuid.UUID | None] = uid()
    disposition_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    disposition_by_id: Mapped[uuid.UUID | None] = uid()
    disposition_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CorrectiveAction(Base):
    __tablename__ = "corrective_actions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_corrective_actions_workspace_id_id"),
        UniqueConstraint(
            "workspace_id", "reference", name="uq_corrective_actions_workspace_reference"
        ),
        CheckConstraint(
            "num_nonnulls(hazard_id, incident_id, inspection_answer_id) = 1",
            name="exactly_one_source",
        ),
        CheckConstraint(_in("status", ACTION_STATUSES), name="status_valid"),
        CheckConstraint(_in("priority", ACTION_PRIORITIES), name="priority_valid"),
        CheckConstraint(_in("control_type", CONTROL_TYPES), name="control_type_valid"),
        CheckConstraint(
            "cancel_disposition IS NULL OR " + _in("cancel_disposition", CANCEL_DISPOSITIONS),
            name="cancel_disposition_valid",
        ),
        CheckConstraint(
            "status <> 'canceled' OR (cancel_disposition IS NOT NULL "
            "AND length(trim(cancel_reason)) > 0)",
            name="canceled_requires_disposition",
        ),
        CheckConstraint(
            "status <> 'verified' OR (verifier_id IS NOT NULL AND verified_at IS NOT NULL "
            "AND verifier_id <> owner_id AND verifier_id <> completed_by_id)",
            name="verified_independently",
        ),
        site_fk("corrective_actions"),
        user_fk("corrective_actions", "owner_id"),
        user_fk("corrective_actions", "verifier_id"),
        user_fk("corrective_actions", "completed_by_id"),
        user_fk("corrective_actions", "created_by_id"),
        ForeignKeyConstraint(
            ["workspace_id", "hazard_id"],
            ["hazards.workspace_id", "hazards.id"],
            name="fk_corrective_actions_hazard_same_workspace",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "incident_id"],
            ["incidents.workspace_id", "incidents.id"],
            name="fk_corrective_actions_incident_same_workspace",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "inspection_answer_id"],
            ["inspection_answers.workspace_id", "inspection_answers.id"],
            name="fk_corrective_actions_answer_same_workspace",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "replacement_action_id"],
            ["corrective_actions.workspace_id", "corrective_actions.id"],
            name="fk_corrective_actions_replacement_same_workspace",
        ),
        Index("ix_actions_ws_site_status", "workspace_id", "site_id", "status"),
        Index("ix_actions_ws_due", "workspace_id", "due_date"),
        Index("ix_actions_owner", "owner_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    reference: Mapped[str] = mapped_column(String(16), nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    hazard_id: Mapped[uuid.UUID | None] = uid(index=True)
    incident_id: Mapped[uuid.UUID | None] = uid(index=True)
    inspection_answer_id: Mapped[uuid.UUID | None] = uid(index=True)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    control_type: Mapped[str] = mapped_column(String(16), nullable=False)
    priority: Mapped[str] = mapped_column(String(8), nullable=False, default="medium")
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    completion_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_reference: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    completed_by_id: Mapped[uuid.UUID | None] = uid()
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verifier_id: Mapped[uuid.UUID | None] = uid()
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cancel_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    cancel_disposition: Mapped[str | None] = mapped_column(String(16))
    replacement_action_id: Mapped[uuid.UUID | None] = uid()
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()


class Evidence(Base):
    """Metadata for fictional, pre-seeded evidence. No uploaded file content is stored."""

    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(hazard_id, incident_id, action_id, inspection_answer_id) = 1",
            name="exactly_one_parent",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "hazard_id"],
            ["hazards.workspace_id", "hazards.id"],
            name="fk_evidence_hazard_same_workspace",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "incident_id"],
            ["incidents.workspace_id", "incidents.id"],
            name="fk_evidence_incident_same_workspace",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "action_id"],
            ["corrective_actions.workspace_id", "corrective_actions.id"],
            name="fk_evidence_action_same_workspace",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "inspection_answer_id"],
            ["inspection_answers.workspace_id", "inspection_answers.id"],
            name="fk_evidence_answer_same_workspace",
        ),
        user_fk("evidence", "uploaded_by_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    hazard_id: Mapped[uuid.UUID | None] = uid(index=True)
    incident_id: Mapped[uuid.UUID | None] = uid(index=True)
    action_id: Mapped[uuid.UUID | None] = uid(index=True)
    inspection_answer_id: Mapped[uuid.UUID | None] = uid()
    object_key: Mapped[str] = mapped_column(String(200), nullable=False)
    media_type: Mapped[str] = mapped_column(String(60), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    caption: Mapped[str] = mapped_column(String(200), nullable=False)
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = created_at_col()


NOTIFICATION_TYPES = (
    "new_report",
    "high_risk",
    "assignment",
    "reassignment",
    "due_soon",
    "overdue",
    "verification_requested",
    "rejection",
    "closure",
    "reopening",
)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(_in("type", NOTIFICATION_TYPES), name="type_valid"),
        CheckConstraint(_in("priority", ("normal", "high")), name="priority_valid"),
        CheckConstraint(
            _in("delivery_status", ("pending", "delivered", "failed")),
            name="delivery_status_valid",
        ),
        user_fk("notifications", "recipient_id"),
        Index(
            "uq_notifications_recipient_dedupe",
            "recipient_id",
            "dedupe_key",
            unique=True,
            postgresql_where="dedupe_key IS NOT NULL",
        ),
        Index("ix_notifications_recipient_created", "recipient_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    recipient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    priority: Mapped[str] = mapped_column(String(8), nullable=False, default="normal")
    resource_type: Mapped[str] = mapped_column(String(24), nullable=False)
    resource_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    dedupe_key: Mapped[str | None] = mapped_column(String(120))
    delivery_status: Mapped[str] = mapped_column(String(16), nullable=False, default="delivered")
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_col()


class AuditEvent(Base):
    """Append-only audit trail. A trigger rejects UPDATE statements."""

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_resource", "workspace_id", "resource_type", "resource_id"),
        user_fk("audit_events", "actor_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    actor_id: Mapped[uuid.UUID | None] = uid()
    resource_type: Mapped[str] = mapped_column(String(24), nullable=False)
    resource_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    before: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    after: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = created_at_col()
