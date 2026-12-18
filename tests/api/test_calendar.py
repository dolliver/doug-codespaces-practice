from datetime import date

import pytest
from sqlalchemy import select

from app.models import AuditEvent
from app.rules.deadline_rules import RULES, compute_due_date
from tests.conftest import US_FIRM, headers

H = headers(US_FIRM)


def test_hearing_creates_pretrial_brief_deadline(client):
    ev = client.post("/matters/1/events", json={"title": "Motion hearing", "starts_on": "2026-06-15"},
                     headers=H).json()
    deadlines = client.get(f"/events/{ev['id']}/deadlines", headers=H).json()
    assert [d["rule_code"] for d in deadlines] == ["PRETRIAL-BRIEF"]
    # 14 court days before Mon 15 Jun 2026 (no holidays in between)
    assert deadlines[0]["due_on"] == "2026-05-26"


def test_unsupported_jurisdiction(client):
    r = client.post("/matters/1/events", json={"title": "x", "starts_on": "2026-06-15", "jurisdiction": "FR"},
                    headers=H)
    assert r.status_code == 400


def test_manual_deadline_calendar_days(client):
    r = client.post("/matters/1/deadlines", json={"rule_code": "ANSWER", "trigger_date": "2026-03-02"}, headers=H)
    assert r.status_code == 201
    assert r.json()["due_on"] == "2026-03-23"


def test_unknown_rule(client):
    r = client.post("/matters/1/deadlines", json={"rule_code": "NOPE", "trigger_date": "2026-03-02"}, headers=H)
    assert r.status_code == 400


def test_rules_listed(client):
    codes = {r["code"] for r in client.get("/deadlines/rules").json()}
    assert {"RESPONSE", "PRETRIAL-BRIEF"} <= codes


# Issue 10: deadlines derived from an event follow the event when its date changes.
# Expected dates come from the repo's own rule function, so they do not depend on
# the business-day arithmetic itself.


def _hearing_with_deadline(client, starts_on="2027-06-15"):
    ev = client.post("/matters/1/events", json={"title": "Motion hearing", "starts_on": starts_on}, headers=H).json()
    (deadline,) = client.get(f"/events/{ev['id']}/deadlines", headers=H).json()
    return ev, deadline


def _expected_due(new_date: str) -> str:
    return compute_due_date(RULES["PRETRIAL-BRIEF"], date.fromisoformat(new_date), "US-FED").isoformat()


@pytest.mark.parametrize("new_date", ["2027-07-20", "2027-05-01"], ids=["moved_later", "moved_earlier"])
def test_deadline_follows_moved_hearing(client, new_date):
    ev, before = _hearing_with_deadline(client)

    r = client.patch(f"/events/{ev['id']}", json={"starts_on": new_date}, headers=H)

    assert r.status_code == 200
    (after,) = client.get(f"/events/{ev['id']}/deadlines", headers=H).json()
    assert after["id"] == before["id"]
    assert after["due_on"] == _expected_due(new_date)
    assert after["due_on"] != before["due_on"]
    assert after["due_on"] < new_date  # a "before" deadline never lands on or after the hearing
    assert after["trigger_date"] == new_date


def test_moved_hearing_writes_audit_event_for_deadline(client, session):
    ev, before = _hearing_with_deadline(client)

    client.patch(f"/events/{ev['id']}", json={"starts_on": "2027-07-20"}, headers=H)

    audits = session.scalars(
        select(AuditEvent).where(AuditEvent.action == "deadline.recalculated", AuditEvent.entity_id == before["id"])
    ).all()
    assert len(audits) == 1
    assert audits[0].firm_id == US_FIRM
    assert audits[0].details["old_due_on"] == before["due_on"]
    assert audits[0].details["new_due_on"] == _expected_due("2027-07-20")


@pytest.mark.parametrize(
    "body", [{"title": "Renamed hearing"}, {"starts_on": "2027-06-15"}], ids=["title_only", "same_date"]
)
def test_edit_without_date_change_leaves_deadline_alone(client, session, body):
    ev, before = _hearing_with_deadline(client)

    r = client.patch(f"/events/{ev['id']}", json=body, headers=H)

    assert r.status_code == 200
    (after,) = client.get(f"/events/{ev['id']}/deadlines", headers=H).json()
    assert after == before
    assert session.scalars(select(AuditEvent).where(AuditEvent.action == "deadline.recalculated")).all() == []


def test_completed_deadline_does_not_move_with_hearing(client):
    ev, before = _hearing_with_deadline(client)
    assert client.post(f"/deadlines/{before['id']}/complete", headers=H).status_code == 200

    client.patch(f"/events/{ev['id']}", json={"starts_on": "2027-07-20"}, headers=H)

    (after,) = client.get(f"/events/{ev['id']}/deadlines", headers=H).json()
    assert after["status"] == "done"
    assert after["due_on"] == before["due_on"]
    assert after["trigger_date"] == before["trigger_date"]
