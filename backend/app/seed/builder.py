"""Builds a complete, internally consistent demo workspace from the fictional seed data."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import (
    AuditEvent,
    CorrectiveAction,
    Evidence,
    Hazard,
    Incident,
    Inspection,
    InspectionAnswer,
    InspectionTemplate,
    Notification,
    ReferenceCounter,
    RiskAssessment,
    Site,
    SiteMembership,
    TemplateItem,
    TemplateVersion,
    User,
    Workspace,
)
from app.seed import data
from app.services.risk import MATRIX_VERSION, band_for

HAZARD_PATHS = {
    "draft": [],
    "submitted": ["submit"],
    "under_review": ["submit", "start_review"],
    "action_required": ["submit", "start_review", "require_action"],
    "monitored": ["submit", "start_review", "monitor"],
    "ready_for_review": ["submit", "start_review", "require_action", "request_closure"],
    "closed": ["submit", "start_review", "require_action", "request_closure", "close"],
    "voided": ["submit", "void"],
}
INCIDENT_PATHS = {
    "submitted": ["submit"],
    "under_review": ["submit", "start_review"],
    "investigation": ["submit", "start_review", "start_investigation"],
    "action_required": ["submit", "start_review", "start_investigation", "require_action"],
    "verification": [
        "submit",
        "start_review",
        "start_investigation",
        "require_action",
        "request_verification",
    ],
    "closed": [
        "submit",
        "start_review",
        "start_investigation",
        "require_action",
        "request_verification",
        "close",
    ],
}
TRANSITION_TARGET = {
    "submit": "submitted",
    "start_review": "under_review",
    "require_action": "action_required",
    "monitor": "monitored",
    "request_closure": "ready_for_review",
    "close": "closed",
    "void": "voided",
    "start_investigation": "investigation",
    "request_verification": "verification",
    "mark_no_action_required": "verification",
}


class Builder:
    def __init__(self, db: Session, workspace: Workspace, now: datetime) -> None:
        self.db = db
        self.ws = workspace
        self.now = now
        self.tz = ZoneInfo(workspace.timezone)
        self.today = now.astimezone(self.tz).date()
        self.users: dict[str, User] = {}
        self.sites: dict[str, Site] = {}
        self.site_users: dict[str, list[str]] = {}
        self.actions: dict[str, CorrectiveAction] = {}
        self.counters = {"HAZ": 0, "INC": 0, "INS": 0, "ACT": 0}
        self.rows: list[Any] = []

    # ------------------------------------------------------------ helpers

    def at(self, days_ago: int, hour: int, minute: int = 0) -> datetime:
        day = self.today - timedelta(days=days_ago)
        local = datetime.combine(day, time(hour, minute), tzinfo=self.tz)
        moment = local.astimezone(UTC)
        latest = self.now - timedelta(minutes=45)
        return min(moment, latest)

    def day(self, offset: int) -> date:
        return self.today + timedelta(days=offset)

    def ref(self, kind: str) -> str:
        self.counters[kind] += 1
        return f"{kind}-{self.counters[kind]:04d}"

    def add(self, row: Any) -> Any:
        self.rows.append(row)
        return row

    def flush(self) -> None:
        """Insert pending rows table by table in foreign-key dependency order."""
        from app.db.base import Base

        order = {t.name: n for n, t in enumerate(Base.metadata.sorted_tables)}
        groups: dict[str, list[Any]] = {}
        for row in self.rows:
            groups.setdefault(row.__table__.name, []).append(row)
        for name in sorted(groups, key=lambda t: order[t]):
            self.db.add_all(groups[name])
            self.db.flush()
        self.rows = []

    def audit(
        self,
        actor: str | None,
        rtype: str,
        rid: uuid.UUID,
        action: str,
        when: datetime,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        reason: str = "",
    ) -> None:
        self.add(
            AuditEvent(
                id=uuid.uuid4(),
                workspace_id=self.ws.id,
                actor_id=self.users[actor].id if actor else None,
                resource_type=rtype,
                resource_id=rid,
                action=action,
                before=before,
                after=after,
                reason=reason,
                request_id="seed",
                created_at=when,
            )
        )

    def notify(
        self,
        recipient: str,
        type_: str,
        rtype: str,
        rid: uuid.UUID,
        title: str,
        when: datetime,
        priority: str = "normal",
        read: bool = False,
    ) -> None:
        self.add(
            Notification(
                id=uuid.uuid4(),
                workspace_id=self.ws.id,
                recipient_id=self.users[recipient].id,
                type=type_,
                priority=priority,
                resource_type=rtype,
                resource_id=rid,
                title=title,
                delivery_status="delivered",
                read_at=when + timedelta(hours=2) if read else None,
                created_at=when,
            )
        )

    def users_with(self, site: str, roles: tuple[str, ...]) -> list[str]:
        return [k for k in self.site_users[site] if self.users[k].role in roles]

    # ------------------------------------------------------------ build steps

    def build(self) -> None:
        self.build_org()
        self.flush()
        templates = self.build_templates()
        self.flush()
        hazards = [self.build_hazard(h) for h in data.HAZARDS]
        incidents = [self.build_incident(i) for i in data.INCIDENTS]
        self.flush()
        for spec in data.INSPECTIONS:
            self.build_inspection(spec, templates)
        self.flush()
        for act in [a for h in data.HAZARDS for a in h.actions]:
            if act.cancel and act.cancel.startswith("replaced:"):
                replacement = self.actions[act.cancel.split(":", 1)[1]]
                self.actions[act.key].replacement_action_id = replacement.id
        self.build_evidence(hazards, incidents)
        for kind, value in self.counters.items():
            self.add(ReferenceCounter(workspace_id=self.ws.id, kind=kind, next_value=value + 1))
        self.flush()

    def build_org(self) -> None:
        for code, name, location, status in data.SITES:
            self.sites[code] = self.add(
                Site(
                    id=uuid.uuid4(),
                    workspace_id=self.ws.id,
                    code=code,
                    name=name,
                    location=location,
                    status=status,
                    version=1,
                    created_at=self.at(120, 8),
                    updated_at=self.at(120, 8),
                )
            )
            self.site_users[code] = []
        for key, name, title, role, site_codes in data.USERS:
            self.users[key] = self.add(
                User(
                    id=uuid.uuid4(),
                    workspace_id=self.ws.id,
                    seed_key=key,
                    display_name=name,
                    job_title=title,
                    role=role,
                    active=True,
                    created_at=self.at(120, 8),
                    updated_at=self.at(120, 8),
                )
            )
            codes = list(self.sites) if role == "admin" else site_codes
            for code in codes:
                self.site_users[code].append(key)
                if role != "admin":
                    self.add(
                        SiteMembership(
                            id=uuid.uuid4(),
                            workspace_id=self.ws.id,
                            user_id=self.users[key].id,
                            site_id=self.sites[code].id,
                            created_at=self.at(120, 8),
                        )
                    )

    def build_templates(self) -> dict[tuple[str, int], tuple[TemplateVersion, list[TemplateItem]]]:
        out: dict[tuple[str, int], tuple[TemplateVersion, list[TemplateItem]]] = {}
        for key, (title, description, items) in data.TEMPLATES.items():
            versions = [(1, "Initial version", items)]
            if key == "general":
                versions.append((2, data.GENERAL_V2_NOTE, [*items, data.GENERAL_V2_EXTRA]))
            t = self.add(
                InspectionTemplate(
                    id=uuid.uuid4(),
                    workspace_id=self.ws.id,
                    title=title,
                    description=description,
                    published_version=len(versions),
                    created_at=self.at(90, 9),
                    updated_at=self.at(90 - 30 * (len(versions) - 1), 9),
                )
            )
            for number, note, version_items in versions:
                created = self.at(90 - 30 * (number - 1), 9)
                v = self.add(
                    TemplateVersion(
                        id=uuid.uuid4(),
                        workspace_id=self.ws.id,
                        template_id=t.id,
                        version=number,
                        title=title,
                        change_note=note,
                        created_by_id=self.users["hse1"].id,
                        created_at=created,
                    )
                )
                rows = [
                    self.add(
                        TemplateItem(
                            id=uuid.uuid4(),
                            workspace_id=self.ws.id,
                            version_id=v.id,
                            position=pos,
                            question=q,
                            category=cat,
                            required=req,
                        )
                    )
                    for pos, (q, cat, req) in enumerate(version_items, start=1)
                ]
                out[(key, number)] = (v, rows)
                self.audit(
                    "hse1",
                    "template",
                    t.id,
                    "created" if number == 1 else "version_published",
                    created,
                    after={"version": number, "items": len(rows)},
                    reason=note,
                )
        return out

    def build_assessments(
        self,
        specs: list[data.Assess],
        *,
        hazard: Hazard | None = None,
        incident: Incident | None = None,
        start: datetime,
    ) -> None:
        rtype = "hazard" if hazard else "incident"
        parent = hazard or incident
        assert parent is not None
        for n, a in enumerate(specs):
            when = start + timedelta(hours=3 + 24 * n)
            score = a.likelihood * a.severity
            band = band_for(score)
            reviewed = a.reviewed_by is not None
            self.add(
                RiskAssessment(
                    id=uuid.uuid4(),
                    workspace_id=self.ws.id,
                    hazard_id=hazard.id if hazard else None,
                    incident_id=incident.id if incident else None,
                    kind=a.kind,
                    likelihood=a.likelihood,
                    severity=a.severity,
                    band=band,
                    matrix_version=MATRIX_VERSION,
                    rationale=a.rationale or "Seeded rating.",
                    control_type=a.control,
                    control_description=a.rationale if a.kind == "residual" else "",
                    assessor_id=self.users[a.assessor].id,
                    review_status="reviewed" if reviewed else "proposed",
                    reviewed_by_id=self.users[a.reviewed_by].id if a.reviewed_by else None,
                    reviewed_at=when + timedelta(hours=2) if reviewed else None,
                    created_at=when,
                )
            )
            self.audit(
                a.assessor,
                rtype,
                parent.id,
                "risk_assessed",
                when,
                after={
                    "kind": a.kind,
                    "likelihood": a.likelihood,
                    "severity": a.severity,
                    "score": score,
                    "band": band,
                },
                reason=a.rationale,
            )
            if band in ("high", "critical"):
                site_code = next(c for c, s in self.sites.items() if s.id == parent.site_id)
                for hse in self.users_with(site_code, ("hse_coordinator",)):
                    self.notify(
                        hse,
                        "high_risk",
                        rtype,
                        parent.id,
                        f"{parent.reference} rated {band} ({score}) — HSE review "
                        + ("recorded" if reviewed else "required"),
                        when,
                        priority="high",
                        read=reviewed,
                    )
            if reviewed and a.reviewed_by != a.assessor:
                self.audit(
                    a.reviewed_by,
                    rtype,
                    parent.id,
                    "risk_reviewed",
                    when + timedelta(hours=2),
                    after={"review_status": "reviewed"},
                )

    def build_action(
        self,
        spec: data.ActionSeed,
        site_code: str,
        source: dict[str, uuid.UUID],
        source_ref: str,
        rtype: str,
        rid: uuid.UUID,
        creator: str,
    ) -> None:
        created = self.at(spec.created_days_ago, 10)
        owner = self.users[spec.owner]
        a = CorrectiveAction(
            id=uuid.uuid4(),
            workspace_id=self.ws.id,
            reference=self.ref("ACT"),
            site_id=self.sites[site_code].id,
            title=spec.title,
            description=spec.note if spec.status in ("open", "in_progress") else "",
            control_type=spec.control,
            priority=spec.priority,
            required=True,
            owner_id=owner.id,
            due_date=self.day(spec.due),
            status=spec.status,
            created_by_id=self.users[creator].id,
            version=1,
            created_at=created,
            updated_at=created,
            **source,
        )
        self.actions[spec.key] = a
        self.add(a)
        self.audit(
            creator,
            "action",
            a.id,
            "created",
            created,
            after={
                "source": source_ref,
                "title": a.title,
                "owner_id": str(owner.id),
                "due_date": a.due_date.isoformat(),
            },
        )
        self.audit(creator, rtype, rid, "action_added", created, after={"action": a.reference})
        self.notify(
            spec.owner,
            "assignment",
            "action",
            a.id,
            f"{a.reference} assigned to you: {a.title}",
            created,
            read=spec.status not in ("open",),
        )
        step = created
        version = 1
        if spec.status in ("in_progress", "submitted", "verified"):
            step = step + timedelta(hours=20)
            self.audit(
                spec.owner,
                "action",
                a.id,
                "start",
                step,
                {"status": "open"},
                {"status": "in_progress"},
            )
            version += 1
        if spec.status in ("submitted", "verified"):
            step = min(step + timedelta(days=1), self.now - timedelta(hours=3))
            completer = spec.completed_by or spec.owner
            if spec.rework:
                rw = spec.rework
                self.audit(
                    completer,
                    "action",
                    a.id,
                    "submit",
                    step,
                    {"status": "in_progress"},
                    _submitted(rw.first_note, rw.first_evidence),
                )
                step = step + timedelta(hours=6)
                a.rejection_reason = rw.reason
                self.audit(
                    rw.rejected_by,
                    "action",
                    a.id,
                    "reject",
                    step,
                    {"status": "submitted"},
                    {"status": "in_progress"},
                    reason=rw.reason,
                )
                self.notify(
                    spec.owner,
                    "rejection",
                    "action",
                    a.id,
                    f"{a.reference} verification rejected: {rw.reason[:80]}",
                    step,
                    read=True,
                )
                version += 2
                step = step + timedelta(days=1)
            a.completion_note = spec.note
            a.evidence_reference = spec.evidence
            a.completed_by_id = self.users[completer].id
            a.submitted_at = step
            self.audit(
                completer,
                "action",
                a.id,
                "submit",
                step,
                {"status": "in_progress"},
                _submitted(spec.note, spec.evidence) if spec.evidence else {"status": "submitted"},
            )
            version += 1
            if spec.status == "submitted":
                for hse in self.users_with(site_code, ("hse_coordinator",)):
                    if hse != completer:
                        self.notify(
                            hse,
                            "verification_requested",
                            "action",
                            a.id,
                            f"{a.reference} is ready for independent verification",
                            step,
                        )
        if spec.status == "verified":
            assert spec.verifier
            step = min(step + timedelta(hours=26), self.now - timedelta(hours=2))
            a.verifier_id = self.users[spec.verifier].id
            a.verified_at = step
            self.audit(
                spec.verifier,
                "action",
                a.id,
                "verify",
                step,
                {"status": "submitted"},
                {"status": "verified"},
            )
            version += 1
        if spec.status == "canceled":
            assert spec.cancel
            step = step + timedelta(days=1)
            a.cancel_reason = spec.note
            if spec.cancel.startswith("replaced:"):
                a.cancel_disposition = "replaced"
                actor = creator
            else:
                a.cancel_disposition = "hse_disposition"
                actor = "hse1"
            self.audit(
                actor,
                "action",
                a.id,
                "cancel",
                step,
                {"status": "open"},
                {"status": "canceled", "cancel_disposition": a.cancel_disposition},
                reason=spec.note,
            )
            version += 1
        a.version = version
        a.updated_at = step

    def _status_chain(
        self,
        rtype: str,
        row: Hazard | Incident,
        path: list[str],
        reporter: str,
        reviewer: str,
        closer: str,
        start: datetime,
        reasons: dict[str, str],
    ) -> datetime:
        when = start
        status = "draft"
        for n, step in enumerate(path):
            actor = reporter if step == "submit" else (closer if step == "close" else reviewer)
            when = (
                start
                if step == "submit"
                else min(start + timedelta(hours=6 + 30 * n), self.now - timedelta(hours=1))
            )
            target = TRANSITION_TARGET[step]
            self.audit(
                actor,
                rtype,
                row.id,
                step if n else "created",
                when,
                {"status": status} if n else None,
                {"status": target},
                reason=reasons.get(step, ""),
            )
            status = target
        return when

    def build_hazard(self, spec: data.HazardSeed) -> Hazard:
        observed = self.at(spec.days_ago, spec.hour)
        site_reviewers = self.users_with(spec.site, ("supervisor",)) or ["hse1"]
        reviewer = site_reviewers[0]
        h = Hazard(
            id=uuid.uuid4(),
            workspace_id=self.ws.id,
            reference=self.ref("HAZ"),
            site_id=self.sites[spec.site].id,
            reporter_id=self.users[spec.reporter].id,
            title=spec.title,
            category=spec.category,
            location=spec.location,
            description=spec.description,
            observed_at=observed,
            immediate_controls=spec.controls,
            suggested_follow_up=spec.follow_up,
            status=spec.status,
            status_reason=spec.reason,
            is_synthetic=True,
            created_at=observed,
            updated_at=observed,
        )
        self.add(h)
        path = HAZARD_PATHS[spec.status]
        if spec.status != "draft":
            h.submitted_at = observed
        if "start_review" in path:
            h.reviewed_by_id = self.users[reviewer].id
            h.reviewed_at = observed + timedelta(hours=6)
        reasons = {
            "monitor": spec.reason,
            "void": spec.reason,
            "close": "Controls verified; residual risk accepted for this demo record.",
        }
        last = (
            self._status_chain(
                "hazard", h, path or ["submit"], spec.reporter, reviewer, "hse1", observed, reasons
            )
            if path
            else observed
        )
        if not path:
            self.audit(
                spec.reporter, "hazard", h.id, "created", observed, after={"status": "draft"}
            )
        if spec.status == "closed":
            h.closed_by_id = self.users["hse1"].id
            h.closed_at = last
            h.closure_reason = reasons["close"]
            self.notify(
                spec.reporter,
                "closure",
                "hazard",
                h.id,
                f"{h.reference} was closed",
                last,
                read=True,
            )
        h.version = 1 + len(path)
        h.updated_at = last
        if spec.status == "submitted":
            for sup in self.users_with(spec.site, ("supervisor",)):
                if sup != spec.reporter:
                    self.notify(
                        sup,
                        "new_report",
                        "hazard",
                        h.id,
                        f"New hazard {h.reference}: {h.title}",
                        observed,
                    )
        if spec.assessments:
            self.build_assessments(spec.assessments, hazard=h, start=observed)
        for a in spec.actions:
            self.build_action(
                a,
                spec.site,
                {"hazard_id": h.id},
                h.reference,
                "hazard",
                h.id,
                reviewer if reviewer != a.owner else "hse1",
            )
        return h

    def build_incident(self, spec: data.IncidentSeed) -> Incident:
        occurred = self.at(spec.days_ago, spec.hour)
        reported = min(occurred + timedelta(minutes=40), self.now - timedelta(minutes=30))
        reviewer = (self.users_with(spec.site, ("supervisor",)) or ["hse1"])[0]
        i = Incident(
            id=uuid.uuid4(),
            workspace_id=self.ws.id,
            reference=self.ref("INC"),
            site_id=self.sites[spec.site].id,
            reporter_id=self.users[spec.reporter].id,
            kind=spec.kind,
            title=spec.title,
            location=spec.location,
            occurred_at=occurred,
            reported_at=reported,
            summary=spec.summary,
            immediate_response=spec.response,
            potential_consequence=spec.consequence,
            contributing_factors=spec.factors,
            investigation_summary=spec.investigation,
            no_action_rationale=spec.no_action,
            status=spec.status,
            submitted_at=reported,
            is_synthetic=True,
            created_at=reported,
            updated_at=reported,
        )
        self.add(i)
        path = list(INCIDENT_PATHS[spec.status])
        if spec.no_action:
            path = [p if p != "require_action" else "mark_no_action_required" for p in path]
            path = [p for p in path if p != "request_verification"]
        reasons = {
            "mark_no_action_required": spec.no_action,
            "close": "Investigation complete and required actions verified.",
        }
        last = self._status_chain(
            "incident", i, path, spec.reporter, reviewer, "hse1", reported, reasons
        )
        if spec.status == "closed":
            i.closed_by_id = self.users["hse1"].id
            i.closed_at = last
            self.notify(
                spec.reporter,
                "closure",
                "incident",
                i.id,
                f"{i.reference} was closed",
                last,
                read=True,
            )
        i.version = 1 + len(path)
        i.updated_at = last
        if spec.status == "submitted":
            label = "Near miss" if spec.kind == "near_miss" else "Incident"
            for user in self.users_with(spec.site, ("supervisor", "hse_coordinator")):
                if user != spec.reporter:
                    self.notify(
                        user,
                        "new_report",
                        "incident",
                        i.id,
                        f"{label} {i.reference}: {i.title}",
                        reported,
                    )
        if spec.assessments:
            self.build_assessments(spec.assessments, incident=i, start=reported)
        for a in spec.actions:
            self.build_action(
                a,
                spec.site,
                {"incident_id": i.id},
                i.reference,
                "incident",
                i.id,
                reviewer if reviewer != a.owner else "hse1",
            )
        return i

    def build_inspection(
        self,
        spec: data.InspectionSeed,
        templates: dict[tuple[str, int], tuple[TemplateVersion, list[TemplateItem]]],
    ) -> None:
        version, items = templates[(spec.template, spec.version)]
        scheduled = self.day(spec.scheduled_days)
        ins = Inspection(
            id=uuid.uuid4(),
            workspace_id=self.ws.id,
            reference=self.ref("INS"),
            site_id=self.sites[spec.site].id,
            template_version_id=version.id,
            inspector_id=self.users[spec.inspector].id,
            area=spec.area,
            scheduled_for=scheduled,
            status=spec.status,
            created_by_id=self.users[spec.inspector].id,
            created_at=self.at(max(-spec.scheduled_days, 0) + 3, 9),
        )
        ins.updated_at = ins.created_at
        self.add(ins)
        self.audit(
            spec.inspector,
            "inspection",
            ins.id,
            "scheduled",
            ins.created_at,
            after={"template": version.title, "version": version.version, "area": spec.area},
        )
        if spec.status == "scheduled":
            self.notify(
                spec.inspector,
                "assignment",
                "inspection",
                ins.id,
                f"{ins.reference} scheduled: {version.title} — {spec.area}",
                ins.created_at,
            )
            return
        start = self.at(max(-spec.scheduled_days, 0), 8)
        ins.started_at = start
        self.audit(
            spec.inspector,
            "inspection",
            ins.id,
            "start",
            start,
            {"status": "scheduled"},
            {"status": "in_progress"},
        )
        listed = {a.position: a for a in spec.answers}
        positions = sorted(listed) if spec.status == "in_progress" else [i.position for i in items]
        answers: list[tuple[data.AnswerSeed, InspectionAnswer]] = []
        for n, pos in enumerate(positions):
            item = items[pos - 1]
            seed = listed.get(pos, data.AnswerSeed(pos, "pass"))
            ans = InspectionAnswer(
                id=uuid.uuid4(),
                workspace_id=self.ws.id,
                inspection_id=ins.id,
                item_id=item.id,
                result=seed.result,
                notes=seed.notes,
                answered_by_id=self.users[spec.inspector].id,
                answered_at=start + timedelta(minutes=5 * (n + 1)),
            )
            if seed.disposition:
                ans.disposition_note = seed.disposition
                ans.disposition_by_id = self.users["hse1"].id
                ans.disposition_at = start + timedelta(hours=4)
            self.add(ans)
            answers.append((seed, ans))
        version_no = 2
        if spec.status in ("submitted", "reviewed", "closed"):
            ins.submitted_at = start + timedelta(hours=1)
            self.audit(
                spec.inspector,
                "inspection",
                ins.id,
                "submit",
                ins.submitted_at,
                {"status": "in_progress"},
                {"status": "submitted"},
            )
            version_no += 1
            fails = sum(1 for s, _ in answers if s.result == "fail")
            for hse in self.users_with(spec.site, ("hse_coordinator",)):
                if hse != spec.inspector:
                    self.notify(
                        hse,
                        "verification_requested",
                        "inspection",
                        ins.id,
                        f"{ins.reference} submitted for review"
                        + (f" with {fails} failed item(s)" if fails else ""),
                        ins.submitted_at,
                        priority="high" if fails else "normal",
                        read=spec.status != "submitted",
                    )
        self.flush()
        for seed, ans in answers:
            if seed.action:
                creator = spec.inspector if spec.inspector != seed.action.owner else "hse1"
                self.build_action(
                    seed.action,
                    spec.site,
                    {"inspection_answer_id": ans.id},
                    ins.reference,
                    "inspection",
                    ins.id,
                    creator,
                )
        if spec.status in ("reviewed", "closed"):
            assert ins.submitted_at is not None
            ins.reviewed_by_id = self.users["hse1"].id
            ins.reviewed_at = ins.submitted_at + timedelta(hours=6)
            self.audit(
                "hse1",
                "inspection",
                ins.id,
                "review",
                ins.reviewed_at,
                {"status": "submitted"},
                {"status": "reviewed"},
            )
            version_no += 1
        if spec.status == "closed":
            ins.closed_by_id = self.users["hse1"].id
            ins.closed_at = self.at(max(-spec.scheduled_days - 8, 1), 15)
            self.audit(
                "hse1",
                "inspection",
                ins.id,
                "close",
                ins.closed_at,
                {"status": "reviewed"},
                {"status": "closed"},
            )
            version_no += 1
        ins.version = version_no if spec.status != "in_progress" else 2
        ins.updated_at = ins.closed_at or ins.reviewed_at or ins.submitted_at or start

    def build_evidence(self, hazards: list[Hazard], incidents: list[Incident]) -> None:
        for parent_type, key, object_key, media, size, caption in data.EVIDENCE:
            row = Evidence(
                id=uuid.uuid4(),
                workspace_id=self.ws.id,
                object_key=object_key,
                media_type=media,
                size_bytes=size,
                caption=caption,
            )
            if parent_type == "hazard":
                h = hazards[int(key)]
                row.hazard_id = h.id
                row.uploaded_by_id = h.reporter_id
                row.created_at = h.observed_at + timedelta(minutes=10)
            elif parent_type == "incident":
                i = incidents[int(key)]
                row.incident_id = i.id
                row.uploaded_by_id = i.reporter_id
                row.created_at = i.reported_at + timedelta(minutes=10)
            else:
                a = self.actions[str(key)]
                row.action_id = a.id
                row.uploaded_by_id = a.completed_by_id or a.owner_id
                row.created_at = a.submitted_at or a.created_at
            self.add(row)


def _submitted(note: str, evidence: str) -> dict[str, Any]:
    """Audit payload of a completion submission, as the live service records it."""
    return {"status": "submitted", "completion_note": note[:500], "evidence_reference": evidence}


def seed_workspace(db: Session, workspace: Workspace, now: datetime) -> None:
    """Populate an empty workspace. Caller owns the transaction."""
    workspace.seed_date = now.astimezone(ZoneInfo(workspace.timezone)).date()
    Builder(db, workspace, now).build()
    from app.services.jobs import run_reminders_for_workspace

    run_reminders_for_workspace(db, workspace, now)


def persona_for(db: Session, workspace_id: uuid.UUID, key: str) -> User:
    from sqlalchemy import select

    user = db.scalar(select(User).where(User.workspace_id == workspace_id, User.seed_key == key))
    assert user is not None
    return user
