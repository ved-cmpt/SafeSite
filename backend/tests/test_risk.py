"""Illustrative 5x5 matrix: boundaries, invalid input, history and HSE review gate."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models import Notification
from app.services.risk import band_for, score_of
from tests.fixtures import FixtureClient, build_fixture_workspace, hazard_payload


@pytest.mark.parametrize(
    ("score", "band"),
    [
        (1, "low"),
        (4, "low"),
        (5, "moderate"),
        (9, "moderate"),
        (10, "high"),
        (16, "high"),
        (17, "critical"),
        (25, "critical"),
    ],
)
def test_band_boundaries(score, band):
    assert band_for(score) == band


@pytest.mark.parametrize(("likelihood", "severity"), [(0, 3), (6, 1), (3, 0), (1, 6)])
def test_out_of_range_values_are_rejected(likelihood, severity):
    from app.core.errors import ApiError

    with pytest.raises(ApiError):
        score_of(likelihood, severity)


def test_score_band_cannot_be_out_of_range():
    with pytest.raises(ValueError, match="out of range"):
        band_for(26)


@pytest.fixture
def fx(app, db):
    fx = build_fixture_workspace(db)
    fx.clients = {k: FixtureClient(app, db, fx, k) for k in ("sup_a", "hse_a", "worker_a")}
    return fx


def _review(c, h):
    return c.ok(
        "post",
        f"/hazards/{h['id']}/transitions",
        {"action": "start_review", "expected_version": h["version"]},
    )


def test_api_rejects_invalid_scores(fx):
    sup = fx.clients["sup_a"]
    h = sup.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    for lik, sev in ((0, 2), (2, 6)):
        r = sup.post(
            f"/hazards/{h['id']}/assessments",
            {
                "likelihood": lik,
                "severity": sev,
                "rationale": "Boundary check here",
                "control_type": "engineering",
            },
        )
        assert r.status_code == 422


def test_score_is_derived_on_server_and_history_is_kept(fx):
    sup, hse = fx.clients["sup_a"], fx.clients["hse_a"]
    h = sup.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    first = sup.ok(
        "post",
        f"/hazards/{h['id']}/assessments",
        {
            "likelihood": 2,
            "severity": 3,
            "rationale": "Initial view on site",
            "control_type": "engineering",
            "score": 25,
            "band": "critical",
        },
        status=201,
    )
    assert (first["score"], first["band"]) == (6, "moderate")
    assert first["matrix_version"] == "illustrative-5x5-v1"
    assert first["likelihood_label"] == "Unlikely" and first["severity_label"] == "Moderate"
    hse.ok(
        "post",
        f"/hazards/{h['id']}/assessments",
        {
            "kind": "residual",
            "likelihood": 1,
            "severity": 3,
            "rationale": "Barrier installed and checked",
            "control_type": "engineering",
        },
        status=201,
    )
    history = sup.ok("get", f"/hazards/{h['id']}/assessments")
    assert [a["kind"] for a in history] == ["initial", "residual"]
    assert history[0]["score"] == 6
    latest = sup.ok("get", f"/hazards/{h['id']}")["risk"]
    assert latest["kind"] == "residual" and latest["score"] == 3


def test_residual_requires_initial(fx):
    sup = fx.clients["sup_a"]
    h = sup.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    r = sup.post(
        f"/hazards/{h['id']}/assessments",
        {
            "kind": "residual",
            "likelihood": 1,
            "severity": 1,
            "rationale": "No initial rating yet",
            "control_type": "ppe",
        },
    )
    assert r.status_code == 409
    assert r.json()["code"] == "initial_assessment_required"


def test_triage_requires_a_rating(fx):
    sup = fx.clients["sup_a"]
    h = _review(sup, sup.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201))
    r = sup.post(
        f"/hazards/{h['id']}/transitions",
        {"action": "require_action", "expected_version": h["version"]},
    )
    assert r.status_code == 409
    assert r.json()["code"] == "assessment_required"


def test_high_rating_requires_hse_review_and_notifies(fx, db):
    sup, hse = fx.clients["sup_a"], fx.clients["hse_a"]
    h = _review(sup, sup.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201))
    a = sup.ok(
        "post",
        f"/hazards/{h['id']}/assessments",
        {
            "likelihood": 4,
            "severity": 5,
            "rationale": "Open edge on a busy route",
            "control_type": "engineering",
        },
        status=201,
    )
    assert a["band"] == "critical" and a["review_status"] == "proposed"
    note = db.scalar(
        select(Notification).where(
            Notification.recipient_id == fx.users["hse_a"].id, Notification.type == "high_risk"
        )
    )
    assert note is not None and note.priority == "high"

    h = sup.ok("get", f"/hazards/{h['id']}")
    r = sup.post(
        f"/hazards/{h['id']}/transitions",
        {"action": "require_action", "expected_version": h["version"]},
    )
    assert r.status_code == 409
    assert r.json()["code"] == "hse_review_required"

    assert sup.post(f"/hazards/{h['id']}/assessments/{a['id']}/review").status_code == 403
    reviewed = hse.ok("post", f"/hazards/{h['id']}/assessments/{a['id']}/review")
    assert reviewed["review_status"] == "reviewed"
    h = sup.ok("get", f"/hazards/{h['id']}")
    moved = sup.ok(
        "post",
        f"/hazards/{h['id']}/transitions",
        {"action": "require_action", "expected_version": h["version"]},
    )
    assert moved["status"] == "action_required"


def test_hse_rating_is_reviewed_immediately(fx):
    hse = fx.clients["hse_a"]
    h = hse.ok("post", "/hazards", hazard_payload(fx.sites["A"]), status=201)
    a = hse.ok(
        "post",
        f"/hazards/{h['id']}/assessments",
        {
            "likelihood": 5,
            "severity": 5,
            "rationale": "Worst case for this demo",
            "control_type": "elimination",
        },
        status=201,
    )
    assert a["review_status"] == "reviewed"
