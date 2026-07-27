"""Tests for the loan intake service.
Run from inside api/ with: pytest -v .
"""

from fastapi.testclient import TestClient
from main import DB, app
# TestClient drives the app IN-PROCESS: no server starts, no port is
# opened, nothing touches the network. That is why this is so fast.
client = TestClient(app)

def setup_function():
    """Runs automatically before EVERY test in this file.
    Clearing shared state is what keeps tests independent. Without it,
    tests pass alone and fail together — the worst kind of test suite,
    because the result depends on the order they happen to run in.
    """
    DB.clear()

def test_create_and_list_application():
    """The happy path: a valid application is created, then listed."""
    payload = {
        "applicant_name": "Asha Traders",
        "monthly_income": 45000,
        "amount_requested": 300000,
        "purpose": "working_capital",
    }
    created = client.post("/applications", json=payload)
    assert created.status_code == 201 # created, not 200
    body = created.json()
    assert body["id"] == 1 # server assigned it
    listed = client.get("/applications")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert body["status"] == "received" # default applied
    assert body["applicant_name"] == "Asha Traders"

    listed = client.get("/applications")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    

def test_negative_income_is_rejected():
    """The contract: invalid input never becomes a stored application."""
    bad = {
        "applicant_name": "X Ltd",
        "monthly_income": -1, # violates gt=0
        "amount_requested": 1000,
        "purpose": "vehicle",
    }
    response = client.post("/applications", json=bad)
    assert response.status_code == 422
    # And nothing was stored as a side effect.
    assert client.get("/applications").json() == []

def test_missing_application_returns_404():
    """A valid request for something that does not exist."""
    assert client.get("/applications/999").status_code == 404
