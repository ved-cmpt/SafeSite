"""Saved analysis findings. Scoped to a visitor workspace like every other record."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, created_at_col, updated_at_col, uuid_pk
from app.models.org import ws_fk
from app.models.records import _in, uid, user_fk

FINDING_SOURCES = ("research", "operational")
FINDING_STATUSES = ("proposed", "superseded")


class Finding(Base):
    """One version of a finding. Refreshing a finding adds a new version and keeps the old one.

    `snapshot` freezes the evidence (rows, counts, quality notes) that the finding was based on,
    so changing filters or a newer source version never rewrites what was saved.
    """

    __tablename__ = "findings"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_findings_workspace_id_id"),
        UniqueConstraint("workspace_id", "reference", "version", name="uq_findings_ref_version"),
        CheckConstraint(_in("source_type", FINDING_SOURCES), name="source_type_valid"),
        CheckConstraint(_in("status", FINDING_STATUSES), name="status_valid"),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint("numerator IS NULL OR numerator >= 0", name="numerator_nonnegative"),
        CheckConstraint("denominator IS NULL OR denominator >= 0", name="denominator_nonnegative"),
        ForeignKeyConstraint(
            ["workspace_id", "supersedes_id"],
            ["findings.workspace_id", "findings.id"],
            name="fk_findings_supersedes_same_workspace",
        ),
        user_fk("findings", "created_by_id"),
        Index("ix_findings_ws_reference", "workspace_id", "reference"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    workspace_id: Mapped[uuid.UUID] = ws_fk()
    reference: Mapped[str] = mapped_column(String(16), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Optimistic-concurrency counter for note edits within one version.
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    supersedes_id: Mapped[uuid.UUID | None] = uid()
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="proposed")
    source_type: Mapped[str] = mapped_column(String(16), nullable=False)
    source_key: Mapped[str] = mapped_column(String(64), nullable=False)
    source_version: Mapped[str] = mapped_column(String(64), nullable=False)
    source_label: Mapped[str] = mapped_column(String(240), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    filters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    measure: Mapped[str] = mapped_column(String(160), nullable=False)
    numerator: Mapped[int | None] = mapped_column(Integer)
    denominator: Mapped[int | None] = mapped_column(Integer)
    period_label: Mapped[str] = mapped_column(String(80), nullable=False)
    interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    uncertainty: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_follow_up: Mapped[str] = mapped_column(Text, nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(60), nullable=False)
    verification_method: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = created_at_col()
    updated_at: Mapped[datetime] = updated_at_col()
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
