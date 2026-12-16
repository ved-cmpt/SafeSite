"""Closure gates shared by hazards, incidents and inspections."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import conflict
from app.models import CorrectiveAction

RESOLVED_ACTION_STATES = ("verified", "canceled")


@dataclass(frozen=True)
class ActionGate:
    total: int
    required: int
    unresolved: list[str]

    @property
    def satisfied(self) -> bool:
        return not self.unresolved


def action_gate(
    db: Session,
    workspace_id: uuid.UUID,
    *,
    hazard_id: uuid.UUID | None = None,
    incident_id: uuid.UUID | None = None,
    answer_ids: Sequence[uuid.UUID] | None = None,
) -> ActionGate:
    q = select(CorrectiveAction).where(CorrectiveAction.workspace_id == workspace_id)
    if hazard_id is not None:
        q = q.where(CorrectiveAction.hazard_id == hazard_id)
    elif incident_id is not None:
        q = q.where(CorrectiveAction.incident_id == incident_id)
    else:
        if not answer_ids:
            return ActionGate(0, 0, [])
        q = q.where(CorrectiveAction.inspection_answer_id.in_(list(answer_ids)))
    actions = list(db.scalars(q.order_by(CorrectiveAction.reference)))
    required = [a for a in actions if a.required]
    unresolved = [a.reference for a in required if a.status not in RESOLVED_ACTION_STATES]
    return ActionGate(len(actions), len(required), unresolved)


def require_actions_resolved(gate: ActionGate, *, need_at_least_one: bool) -> None:
    if need_at_least_one and gate.total == 0:
        raise conflict(
            "actions_required",
            "Add at least one corrective action before moving on",
        )
    if gate.unresolved:
        raise conflict(
            "actions_unresolved",
            "These required actions are not verified yet: " + ", ".join(gate.unresolved),
        )
