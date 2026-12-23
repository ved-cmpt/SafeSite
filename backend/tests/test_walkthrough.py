"""The guided inspection walkthrough and its finding trail.

Covers the inspection gate end to end: a failed item cannot close through the inspection,
a returned submission keeps its reason, a resubmission is verified independently, a verified
action can be reopened, and the history keeps every step. Another visitor sees none of it.
"""

from __future__ import annotations

from typing import Any

from app.seed.data import WALKTHROUGH_EXAMPLE_REF, WALKTHROUGH_START_REF


def _inspection(visitor: Any, reference: str) -> dict[str, Any]:
    return visitor.find("inspections", reference=reference)


def _act(visitor: Any, action_id: str, command: str, **extra: Any) -> dict[str, Any]:
    current = visitor.ok("get", f"/actions/{action_id}")
    body = {"action": command, "expected_version": current["version"], **extra}
    return visitor.ok("post", f"/actions/{action_id}/transitions", body)


def test_worked_example_shows_return_and_independent_verification(visitor):
    ins = _inspection(visitor, WALKTHROUGH_EXAMPLE_REF)
    assert ins["status"] == "closed"
    trail = visitor.ok("get", f"/inspections/{ins['id']}/trail")
    [item] = trail["items"]
    assert item["question"] == "Temporary electrical panels are closed and labelled"
    assert item["state"] == "verified"
    [action] = item["actions"]
    assert action["status"] == "verified"
    assert action["returned_count"] == 1
    assert action["owner"]["name"] == "Lee Moreau"
    assert action["completed_by"]["name"] == "Lee Moreau"
    assert action["verifier"]["name"] == "Priya Raman"
    kinds = [e["kind"] for e in action["events"]]
    assert kinds == ["created", "start", "submit", "reject", "submit", "verify"]
    first, returned, corrected = action["events"][2], action["events"][3], action["events"][4]
    assert first["evidence_reference"] == "Photo TP-3-closed (fictional)"
    assert returned["actor"]["name"] == "Marcus Hale"
    assert "latch is broken" in returned["reason"]
    assert corrected["evidence_reference"] == "Photo TP-3-after-relabel (fictional)"
    assert [e["kind"] for e in trail["inspection_events"]] == ["submit", "review", "close"]


def test_starting_record_progresses_through_the_gate(visitor):
    ins = _inspection(visitor, WALKTHROUGH_START_REF)
    assert ins["status"] == "reviewed"
    trail = visitor.ok("get", f"/inspections/{ins['id']}/trail")
    [item] = trail["items"]
    assert item["state"] == "open"
    [action] = item["actions"]
    assert action["status"] == "open"
    assert action["owner"]["name"] == "Jamie Okafor"
    action_id = action["id"]

    # The failed item cannot disappear by closing the inspection.
    r = visitor.post(
        f"/inspections/{ins['id']}/transitions",
        {"action": "close", "expected_version": ins["version"]},
    )
    assert r.status_code == 409

    # Owner completes with evidence; the owner cannot verify their own work.
    visitor.act_as("wrk1")
    _act(visitor, action_id, "start")
    _act(
        visitor,
        action_id,
        "submit",
        completion_note="Cover fixed with two screws.",
        evidence_reference="Photo E4-cover-1",
    )
    current = visitor.ok("get", f"/actions/{action_id}")
    r = visitor.post(
        f"/actions/{action_id}/transitions",
        {"action": "verify", "expected_version": current["version"]},
    )
    assert r.status_code == 403

    # HSE returns it with a reason; the reason is required.
    visitor.act_as("hse1")
    current = visitor.ok("get", f"/actions/{action_id}")
    r = visitor.post(
        f"/actions/{action_id}/transitions",
        {"action": "reject", "expected_version": current["version"], "reason": "no"},
    )
    assert r.status_code == 422
    _act(visitor, action_id, "reject", reason="Cover is fixed but still not marked as a hole.")

    # Owner corrects and resubmits; a different HSE coordinator verifies.
    visitor.act_as("wrk1")
    _act(
        visitor,
        action_id,
        "submit",
        completion_note="Cover fixed and marked 'Hole - do not remove'.",
        evidence_reference="Photo E4-cover-2",
    )
    visitor.act_as("hse2")
    _act(visitor, action_id, "verify")

    # Reopening a verified action puts the gate back in place.
    visitor.act_as("hse1")
    _act(visitor, action_id, "reopen", reason="Marking paint already worn off at shift change.")
    ins = visitor.ok("get", f"/inspections/{ins['id']}")
    r = visitor.post(
        f"/inspections/{ins['id']}/transitions",
        {"action": "close", "expected_version": ins["version"]},
    )
    assert r.status_code == 409

    visitor.act_as("wrk1")
    _act(
        visitor,
        action_id,
        "submit",
        completion_note="Durable tag fixed to the cover.",
        evidence_reference="Photo E4-cover-3",
    )
    visitor.act_as("hse2")
    _act(visitor, action_id, "verify")
    visitor.act_as("hse1")
    ins = visitor.ok("get", f"/inspections/{ins['id']}")
    visitor.ok(
        "post",
        f"/inspections/{ins['id']}/transitions",
        {"action": "close", "expected_version": ins["version"]},
    )

    trail = visitor.ok("get", f"/inspections/{ins['id']}/trail")
    [item] = trail["items"]
    assert item["state"] == "verified"
    [action] = item["actions"]
    kinds = [e["kind"] for e in action["events"]]
    assert kinds == [
        "created",
        "start",
        "submit",
        "reject",
        "submit",
        "verify",
        "reopen",
        "submit",
        "verify",
    ]
    evidence = [e["evidence_reference"] for e in action["events"] if e["kind"] == "submit"]
    assert evidence == ["Photo E4-cover-1", "Photo E4-cover-2", "Photo E4-cover-3"]
    assert action["returned_count"] == 1
    assert action["verifier"]["name"] == "Marcus Hale"
    assert trail["inspection_events"][-1]["kind"] == "close"


def test_trail_is_private_to_the_workspace(visitor, new_visitor):
    ins = _inspection(visitor, WALKTHROUGH_EXAMPLE_REF)
    other = new_visitor()
    assert other.get(f"/inspections/{ins['id']}/trail").status_code == 404


def test_workers_only_see_trails_of_their_own_inspections(visitor):
    ins = _inspection(visitor, WALKTHROUGH_EXAMPLE_REF)
    visitor.act_as("wrk1")
    assert visitor.get(f"/inspections/{ins['id']}/trail").status_code == 404
