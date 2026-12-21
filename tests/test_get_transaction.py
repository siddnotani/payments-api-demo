import pytest
from fastapi.testclient import TestClient

from app.main import app, reset_store

client = TestClient(app)

SYNTHETIC_TX = {
    "from_account": "ACCT-0001",
    "to_account": "ACCT-0002",
    "amount": "125.50",
    "currency": "EUR",
    "reference": "Invoice 42",
}


@pytest.fixture(autouse=True)
def clean_store():
    reset_store()
    yield
    reset_store()


def test_get_transaction_returns_stored_record():
    created = client.post("/transactions", json=SYNTHETIC_TX)
    assert created.status_code == 201
    tx = created.json()

    response = client.get(f"/transactions/{tx['id']}")
    assert response.status_code == 200
    assert response.json() == tx


def test_get_transaction_missing_returns_404():
    response = client.get("/transactions/missing-id")
    assert response.status_code == 404
    assert response.json() == {"detail": "Transaction missing-id not found"}
