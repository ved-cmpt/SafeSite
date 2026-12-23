"""Acceptance fixtures for the KPI definitions, built through the API on a fresh site.

* 6 pass, 2 fail and 2 N/A answers give a 75% pass rate (N/A is excluded).
* 3 verified, 1 open and 1 cancelled action give 75% verified closure (cancelled excluded).
* A genuine zero (0 of 4) is distinguishable from missing data (no denominator).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.services.dashboard import availability, percentage

TODAY = datetime.now(ZoneInfo("America/Edmonton")).date().isoformat()


def test_percentage_helpers_separate_zero_from_unavailable():
    assert percentage(6, 6 + 2) == 75.0
    assert percentage(3, 4) == 75.0
    assert percentage(0, 4) == 0.0
    assert percentage(0, 0) is None
    assert availability(0) == "unavailable"
    assert availability(4) == "ok"


def _fixture_site(visitor: Any) -> str:
    visitor.act_as("admin")
    site = visitor.ok("post", "/sites", {"code": "FXT", "name": "Fixture site"}, status=201)
    users = visitor.ok("get", "/users")
    for key in ("hse1", "hse2", "sup1"):
        uid = visitor.persona_id(key)
        current = next(u for u in users if u["id"] == uid)["site_ids"]
        visitor.ok("patch", f"/users/{uid}", {"site_ids": [*current, site["id"]]})
    return str(site["id"])


def _dashboard(visitor: Any, site_id: str) -> dict[str, Any]:
    return visitor.ok("get", f"/dashboard?site_id={site_id}")


def _act(visitor: Any, action_id: str, command: str, **extra: Any) -> None:
    current = visitor.ok("get", f"/actions/{action_id}")
    visitor.ok(
        "post",
        f"/actions/{action_id}/transitions",
        {"action": command, "expected_version": current["version"], **extra},
    )


def test_kpi_fixture_75_percent_pass_and_75_percent_verified_closure(visitor):
    site_id = _fixture_site(visitor)
    visitor.act_as("hse1")

    empty = _dashboard(visitor, site_id)["period"]
    assert empty["verified_closure_rate"] == {
        "verified": 0,
        "denominator": 0,
        "rate": None,
        "status": "unavailable",
    }
    assert empty["inspection_pass"]["percentage"] is None
    assert empty["inspection_pass"]["status"] == "unavailable"

    items = [
        {"question": f"Fixture check number {n}", "category": "Fixture", "required": True}
        for n in range(1, 11)
    ]
    template = visitor.ok(
        "post", "/inspection-templates", {"title": "Ten-item fixture", "items": items}, status=201
    )
    ins = visitor.ok(
        "post",
        "/inspections",
        {
            "site_id": site_id,
            "template_id": template["id"],
            "inspector_id": visitor.persona_id("sup1"),
            "area": "Fixture area",
            "scheduled_for": TODAY,
        },
        status=201,
    )
    visitor.act_as("sup1")
    ins = visitor.ok(
        "post",
        f"/inspections/{ins['id']}/transitions",
        {"action": "start", "expected_version": ins["version"]},
    )
    results = ["pass"] * 6 + ["fail"] * 2 + ["na"] * 2
    for item, result in zip(ins["answers"], results, strict=True):
        notes = "" if result == "pass" else f"Fixture note for a {result} answer"
        visitor.ok(
            "put",
            f"/inspections/{ins['id']}/answers/{item['item']['id']}",
            {"result": result, "notes": notes},
        )
    ins = visitor.ok("get", f"/inspections/{ins['id']}")
    failed = [a for a in ins["answers"] if a["result"] == "fail"]
    assert len(failed) == 2

    action_ids = []
    for n in range(5):
        answer = failed[n % 2]
        action = visitor.ok(
            "post",
            "/actions",
            {
                "inspection_answer_id": answer["id"],
                "title": f"Fixture action {n + 1}",
                "control_type": "engineering",
                "owner_id": visitor.persona_id("sup1"),
                "due_date": TODAY,
            },
            status=201,
        )
        action_ids.append(action["id"])
    visitor.ok(
        "post",
        f"/inspections/{ins['id']}/transitions",
        {"action": "submit", "expected_version": ins["version"]},
    )

    # A genuine zero: four live actions, none verified yet.
    visitor.act_as("hse1")
    _act(visitor, action_ids[4], "cancel", reason="Duplicate of fixture action one")
    zero = _dashboard(visitor, site_id)["period"]["verified_closure_rate"]
    assert zero == {"verified": 0, "denominator": 4, "rate": 0.0, "status": "ok"}

    for action_id in action_ids[:3]:
        visitor.act_as("sup1")
        _act(visitor, action_id, "start")
        _act(visitor, action_id, "submit", completion_note="Fixture work completed and checked.")
        visitor.act_as("hse1")
        _act(visitor, action_id, "verify")

    period = _dashboard(visitor, site_id)["period"]
    assert period["inspection_pass"] == {
        "pass": 6,
        "fail": 2,
        "not_applicable": 2,
        "percentage": 75.0,
        "status": "ok",
        "inspections": 1,
    }
    assert period["verified_closure_rate"] == {
        "verified": 3,
        "denominator": 4,
        "rate": 75.0,
        "status": "ok",
    }
