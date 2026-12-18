from datetime import date, timedelta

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


@pytest.mark.parametrize("new_date", ["2027-09-14", "2027-04-06"], ids=["moved_later", "moved_earlier"])
def test_all_deadlines_of_a_trial_follow_the_trial(client, session, new_date):
    # A trial has two derived deadlines: one counted in court days, one in calendar days.
    ev = client.post(
        "/matters/1/events", json={"title": "Jury trial", "kind": "trial", "starts_on": "2027-06-15"}, headers=H
    ).json()
    before = {d["rule_code"]: d for d in client.get(f"/events/{ev['id']}/deadlines", headers=H).json()}
    assert set(before) == {"PRETRIAL-BRIEF", "WITNESS-LIST"}

    r = client.patch(f"/events/{ev['id']}", json={"starts_on": new_date}, headers=H)

    assert r.status_code == 200
    after = {d["rule_code"]: d for d in client.get(f"/events/{ev['id']}/deadlines", headers=H).json()}
    assert set(after) == set(before)
    for code, d in after.items():
        assert d["id"] == before[code]["id"]
        assert d["due_on"] == compute_due_date(RULES[code], date.fromisoformat(new_date), "US-FED").isoformat()
        assert d["due_on"] != before[code]["due_on"]
        assert d["trigger_date"] == new_date
    audits = session.scalars(select(AuditEvent).where(AuditEvent.action == "deadline.recalculated")).all()
    assert sorted(a.entity_id for a in audits) == sorted(d["id"] for d in after.values())
    for a in audits:
        (d,) = [d for d in after.values() if d["id"] == a.entity_id]
        assert a.details["old_due_on"] == before[d["rule_code"]]["due_on"]
        assert a.details["new_due_on"] == d["due_on"]


def test_trigger_date_change_is_audited_even_when_due_date_stays(client, session):
    # Two consecutive trial dates whose witness-list due date is the same (the calendar-day
    # rule rolls back over a weekend). Found with the rule function, not hard-coded.
    rule = RULES["WITNESS-LIST"]
    day, next_day = date(2027, 6, 14), date(2027, 6, 15)
    while compute_due_date(rule, day, "US-FED") != compute_due_date(rule, next_day, "US-FED"):
        day, next_day = next_day, next_day + timedelta(days=1)
    old_date, new_date = day.isoformat(), next_day.isoformat()
    ev = client.post(
        "/matters/1/events", json={"title": "Jury trial", "kind": "trial", "starts_on": old_date}, headers=H
    ).json()
    deadlines = client.get(f"/events/{ev['id']}/deadlines", headers=H).json()
    (before,) = [d for d in deadlines if d["rule_code"] == rule.code]

    client.patch(f"/events/{ev['id']}", json={"starts_on": new_date}, headers=H)

    deadlines = client.get(f"/events/{ev['id']}/deadlines", headers=H).json()
    (after,) = [d for d in deadlines if d["rule_code"] == rule.code]
    assert after["due_on"] == before["due_on"]
    assert after["trigger_date"] == new_date
    (audit,) = session.scalars(
        select(AuditEvent).where(AuditEvent.action == "deadline.recalculated", AuditEvent.entity_id == before["id"])
    ).all()
    assert audit.details["old_trigger_date"] == old_date
    assert audit.details["new_trigger_date"] == new_date
    assert audit.details["old_due_on"] == audit.details["new_due_on"] == before["due_on"]


def test_completed_deadline_does_not_move_with_hearing(client):
    ev, before = _hearing_with_deadline(client)
    assert client.post(f"/deadlines/{before['id']}/complete", headers=H).status_code == 200

    client.patch(f"/events/{ev['id']}", json={"starts_on": "2027-07-20"}, headers=H)

    (after,) = client.get(f"/events/{ev['id']}/deadlines", headers=H).json()
    assert after["status"] == "done"
    assert after["due_on"] == before["due_on"]
    assert after["trigger_date"] == before["trigger_date"]
