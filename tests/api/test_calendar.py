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


def test_response_deadline_skips_christmas_and_new_year(client):
    # Issue 03: served Fri 18 Dec 2026, 10 court days (US-FED) -> Tue 5 Jan 2027.
    r = client.get("/deadlines/response?served_on=2026-12-18&days=10&jurisdiction=US-FED", headers=H)
    assert r.status_code == 200, r.text
    assert r.json()["due_on"] == "2027-01-05"


def test_response_deadline_unknown_jurisdiction_is_rejected(client):
    # The calculator must refuse a jurisdiction it has no court calendar for, not return a date.
    r = client.get("/deadlines/response?served_on=2026-12-18&days=10&jurisdiction=XX", headers=H)
    assert r.status_code == 400, r.text
    assert "XX" in r.json()["error"]["message"]
