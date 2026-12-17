from tests.conftest import headers


def test_invoice_requires_unbilled_time(client):
    r = client.post("/matters/1/invoices", headers=headers(1))
    assert r.status_code == 400


def test_invoice_marks_entries_billed(client, conn):
    client.post("/matters/1/time-entries", json={"user_id": 1, "worked_on": "2026-03-02", "hours": 2}, headers=headers(1))
    r = client.post("/matters/1/invoices", headers=headers(1))
    assert r.status_code == 201
    assert r.json()["number"] == "INV-00001"
    # second invoice has nothing left to bill
    assert client.post("/matters/1/invoices", headers=headers(1)).status_code == 400


def test_invoice_totals(client):
    client.post("/matters/1/time-entries", json={"user_id": 2, "worked_on": "2026-03-02", "hours": 1.1}, headers=headers(1))
    client.post("/matters/1/time-entries", json={"user_id": 2, "worked_on": "2026-03-03", "hours": 0.3}, headers=headers(1))
    inv = client.post("/matters/1/invoices", headers=headers(1)).json()
    assert inv["subtotal"] == 301.70
    assert inv["tax"] == 24.89
    assert inv["total"] == 326.59


def test_invoice_rounds_half_cent_with_half_up(client, conn):
    conn.execute("UPDATE user SET hourly_rate = 0.5 WHERE id = 2 AND firm_id = 1")
    conn.commit()
    client.post(
        "/matters/1/time-entries",
        json={"user_id": 2, "worked_on": "2026-03-02", "hours": 0.01},
        headers=headers(1),
    )
    inv = client.post("/matters/1/invoices", headers=headers(1)).json()
    assert inv["subtotal"] == 0.01
    assert inv["tax"] == 0.00
    assert inv["total"] == 0.01
