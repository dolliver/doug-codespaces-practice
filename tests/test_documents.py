from tests.conftest import headers


def test_get_document_for_same_firm(client):
    created = client.post(
        "/matters/1/documents",
        json={"filename": "acme-contract.pdf", "content_type": "application/pdf", "size_bytes": 123},
        headers=headers(1),
    )
    assert created.status_code == 201

    response = client.get(f"/documents/{created.json()['id']}", headers=headers(1))

    assert response.status_code == 200
    assert response.json()["filename"] == "acme-contract.pdf"


def test_cannot_get_document_for_other_firm(client):
    created = client.post(
        "/matters/3/documents",
        json={"filename": "murphy-contract.pdf", "content_type": "application/pdf", "size_bytes": 456},
        headers=headers(2),
    )
    assert created.status_code == 201

    response = client.get(f"/documents/{created.json()['id']}", headers=headers(1))

    assert response.status_code == 404
