from tests.conftest import US_FIRM, headers

H = headers(US_FIRM)


# Creates a hearing and checks one PRETRIAL-BRIEF deadline is generated with the right date.
# Deadlines are derived from events automatically so lawyers do not compute court days by hand.
def test_hearing_creates_pretrial_brief_deadline(client):
    ev = client.post("/matters/1/events", json={"title": "Motion hearing", "starts_on": "2026-06-15"},
                     headers=H).json()
    deadlines = client.get(f"/events/{ev['id']}/deadlines", headers=H).json()
    assert [d["rule_code"] for d in deadlines] == ["PRETRIAL-BRIEF"]
    # 14 court days before Mon 15 Jun 2026 (no holidays in between)
    assert deadlines[0]["due_on"] == "2026-05-26"


# Creates an event with jurisdiction FR and expects 400.
# There is no holiday calendar or rule set for it, so a deadline could not be computed safely.
def test_unsupported_jurisdiction(client):
    r = client.post("/matters/1/events", json={"title": "x", "starts_on": "2026-06-15", "jurisdiction": "FR"},
                    headers=H)
    assert r.status_code == 400


# Adds an ANSWER deadline by hand and checks it is due 21 calendar days after the trigger.
# Covers rules counted in calendar days and not triggered by a calendar event.
def test_manual_deadline_calendar_days(client):
    r = client.post("/matters/1/deadlines", json={"rule_code": "ANSWER", "trigger_date": "2026-03-02"}, headers=H)
    assert r.status_code == 201
    assert r.json()["due_on"] == "2026-03-23"


# Requests a deadline for a rule code that does not exist and expects 400.
# A typo in the code should give a clear client error, not a server error.
def test_unknown_rule(client):
    r = client.post("/matters/1/deadlines", json={"rule_code": "NOPE", "trigger_date": "2026-03-02"}, headers=H)
    assert r.status_code == 400


# Checks the rules listing includes known rule codes.
# The UI uses this list to offer valid choices, and it needs no auth headers.
def test_rules_listed(client):
    codes = {r["code"] for r in client.get("/deadlines/rules").json()}
    assert {"RESPONSE", "PRETRIAL-BRIEF"} <= codes
