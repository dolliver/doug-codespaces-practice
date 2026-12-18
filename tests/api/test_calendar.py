from datetime import date, timedelta

from tests.conftest import AOIFE_OWNER_IE, DANA_OWNER, IE_FIRM, PRIYA_STAFF, SAM_LAWYER, US_FIRM, headers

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


# Creates the demo seed's hearing on matter 1 (45 days out), which adds a "Pre-trial brief" deadline.
# The plain test seed has no deadlines, so the per-matter list tests start from this one.
def _add_hearing(client):
    starts_on = (date.today() + timedelta(days=45)).isoformat()
    r = client.post("/matters/1/events", json={"title": "Motion hearing", "starts_on": starts_on},
                    headers=headers(US_FIRM, DANA_OWNER))
    assert r.status_code == 201


# Adds a deadline due sooner than the hearing's, but created after it, and lists matter 1 as a lawyer.
# The list must be sorted by due date (not id) and still show a deadline after it is marked done.
def test_matter_deadlines_lists_in_due_order(client):
    _add_hearing(client)
    lawyer = headers(US_FIRM, SAM_LAWYER)
    trigger = (date.today() - timedelta(days=19)).isoformat()
    created = client.post("/matters/1/deadlines", json={"rule_code": "ANSWER", "trigger_date": trigger,
                                                        "title": "File answer"}, headers=lawyer)
    assert created.status_code == 201
    r = client.get("/matters/1/deadlines", headers=lawyer)
    assert r.status_code == 200
    assert [d["title"] for d in r.json()] == ["File answer", "Pre-trial brief (Motion hearing)"]
    assert client.post(f"/deadlines/{created.json()['id']}/complete", headers=lawyer).status_code == 200
    after = client.get("/matters/1/deadlines", headers=lawyer).json()
    assert [(d["title"], d["status"]) for d in after] == [("File answer", "done"),
                                                          ("Pre-trial brief (Motion hearing)", "open")]


# Asks for firm 1's matter as firm 2's owner: another firm must get 404 and no deadlines.
def test_matter_deadlines_other_firm_404(client):
    _add_hearing(client)
    r = client.get("/matters/1/deadlines", headers=headers(IE_FIRM, AOIFE_OWNER_IE))
    assert r.status_code == 404
    assert "Pre-trial brief" not in r.text


# Puts an ethical wall between staff user 4 and matter 1: user 4 gets 404, the lawyer still gets the list.
def test_matter_deadlines_ethical_wall_404(client):
    _add_hearing(client)
    owner = headers(US_FIRM, DANA_OWNER)
    assert client.put("/matters/1/access", json={"user_id": PRIYA_STAFF, "mode": "block"},
                      headers=owner).status_code == 204
    blocked = client.get("/matters/1/deadlines", headers=headers(US_FIRM, PRIYA_STAFF))
    assert blocked.status_code == 404
    assert "Pre-trial brief" not in blocked.text
    assert client.get("/matters/1/deadlines", headers=headers(US_FIRM, SAM_LAWYER)).status_code == 200


# Matter 2 (Reyes estate) has no deadlines: the answer is 200 with an empty list, not 404.
# Matter 1 gets a deadline first, so a list that ignored the matter would not be empty.
def test_matter_deadlines_empty_list(client):
    _add_hearing(client)
    r = client.get("/matters/2/deadlines", headers=headers(US_FIRM, DANA_OWNER))
    assert r.status_code == 200
    assert r.json() == []
