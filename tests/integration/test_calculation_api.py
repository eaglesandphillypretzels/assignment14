"""
BREAD endpoint tests, run in-process with FastAPI's TestClient.

test_fastapi_calculator.py runs against a separate server process, which the
coverage tool cannot see. These tests call the app directly, so they also count
towards coverage.
"""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app

PASSWORD = "SecurePass123!"


def new_user() -> dict:
    name = f"user_{uuid4().hex[:12]}"
    return {
        "first_name": "Test",
        "last_name": "User",
        "email": f"{name}@example.com",
        "username": name,
        "password": PASSWORD,
        "confirm_password": PASSWORD,
    }


def logged_in_headers(client: TestClient) -> dict:
    """Register a new user and return their Authorization header."""
    user = new_user()
    assert client.post("/auth/register", json=user).status_code == 201
    response = client.post(
        "/auth/login", json={"username": user["username"], "password": PASSWORD}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def headers(client):
    return logged_in_headers(client)


@pytest.fixture
def other_headers(client):
    """A second user, for checking that users cannot reach each other's data."""
    return logged_in_headers(client)


def add(client, headers, type_="addition", inputs=(1, 2)) -> dict:
    response = client.post(
        "/calculations", json={"type": type_, "inputs": list(inputs)}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Add
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "type_, inputs, expected",
    [
        ("addition", [10.5, 3, 2], 15.5),
        ("subtraction", [10, 3, 2], 5),
        ("multiplication", [2, 3, 4], 24),
        ("division", [100, 2, 5], 10),
        ("ADDITION", [-1, 1], 0),
        ("division", [0, 5], 0),
    ],
)
def test_add_computes_result(client, headers, type_, inputs, expected):
    calc = add(client, headers, type_, inputs)
    assert calc["result"] == expected
    assert calc["type"] == type_.lower()
    assert calc["inputs"] == inputs


@pytest.mark.parametrize(
    "payload",
    [
        {"type": "square_root", "inputs": [4, 2]},
        {"type": 5, "inputs": [4, 2]},
        {"type": "addition", "inputs": [1]},
        {"type": "addition", "inputs": "1, 2"},
        {"type": "addition", "inputs": [1, "abc"]},
        {"type": "division", "inputs": [10, 0]},
        {"type": "addition"},
        {"inputs": [1, 2]},
    ],
)
def test_add_rejects_invalid_data(client, headers, payload):
    response = client.post("/calculations", json=payload, headers=headers)
    assert response.status_code == 422
    assert client.get("/calculations", headers=headers).json() == []


def test_add_rejects_result_too_large(client, headers):
    response = client.post(
        "/calculations",
        json={"type": "multiplication", "inputs": [1e308, 1e308]},
        headers=headers,
    )
    assert response.status_code == 400
    assert "too large" in response.json()["detail"]
    assert client.get("/calculations", headers=headers).json() == []


@pytest.mark.parametrize("value", ["NaN", "Infinity", "1e999"])
def test_add_rejects_non_finite_inputs(client, headers, value):
    response = client.post(
        "/calculations",
        content=f'{{"type": "division", "inputs": [1, {value}]}}',
        headers={**headers, "Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Inputs must be finite numbers."


# ---------------------------------------------------------------------------
# Browse
# ---------------------------------------------------------------------------
def test_browse_is_empty_for_new_user(client, headers):
    response = client.get("/calculations", headers=headers)
    assert response.status_code == 200
    assert response.json() == []


def test_browse_returns_only_own_calculations_newest_first(client, headers, other_headers):
    first = add(client, headers)
    second = add(client, headers)
    add(client, other_headers)

    # Editing the older one must not move it in the list
    client.put(f"/calculations/{first['id']}", json={"inputs": [8, 9]}, headers=headers)

    ids = [calc["id"] for calc in client.get("/calculations", headers=headers).json()]
    assert ids == [second["id"], first["id"]]


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------
def test_read_returns_calculation(client, headers):
    calc = add(client, headers, "subtraction", [9, 4])
    response = client.get(f"/calculations/{calc['id']}", headers=headers)
    assert response.status_code == 200
    assert response.json() == calc


# ---------------------------------------------------------------------------
# Edit
# ---------------------------------------------------------------------------
def test_edit_updates_inputs_and_result(client, headers):
    calc = add(client, headers, "multiplication", [3, 4])
    response = client.put(
        f"/calculations/{calc['id']}", json={"inputs": [5, 6]}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["result"] == 30
    assert response.json()["updated_at"] > calc["updated_at"]

    # Read it back to check that the change was saved
    saved = client.get(f"/calculations/{calc['id']}", headers=headers).json()
    assert saved["inputs"] == [5, 6]
    assert saved["result"] == 30


def test_edit_without_inputs_keeps_values(client, headers):
    calc = add(client, headers)
    response = client.put(f"/calculations/{calc['id']}", json={}, headers=headers)
    assert response.status_code == 200
    assert response.json()["inputs"] == calc["inputs"]
    assert response.json()["result"] == calc["result"]


@pytest.mark.parametrize(
    "inputs, status_code",
    [([10, 0], 400), ([1e308, 1e-308], 400), ([10], 422), ([10, "abc"], 422)],
)
def test_edit_rejects_invalid_inputs(client, headers, inputs, status_code):
    calc = add(client, headers, "division", [10, 2])
    response = client.put(
        f"/calculations/{calc['id']}", json={"inputs": inputs}, headers=headers
    )
    assert response.status_code == status_code

    # The saved calculation is unchanged
    assert client.get(f"/calculations/{calc['id']}", headers=headers).json() == calc


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------
def test_delete_removes_only_that_calculation(client, headers):
    keep = add(client, headers)
    remove = add(client, headers)

    response = client.delete(f"/calculations/{remove['id']}", headers=headers)
    assert response.status_code == 204

    assert client.get(f"/calculations/{remove['id']}", headers=headers).status_code == 404
    assert client.get("/calculations", headers=headers).json() == [keep]


# ---------------------------------------------------------------------------
# Unauthorized access, unknown ids and invalid ids
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("bad_headers", [{}, {"Authorization": "Bearer not-a-token"}])
@pytest.mark.parametrize(
    "method, path, body",
    [
        ("GET", "/calculations", None),
        ("POST", "/calculations", {"type": "addition", "inputs": [1, 2]}),
        ("GET", f"/calculations/{uuid4()}", None),
        ("PUT", f"/calculations/{uuid4()}", {"inputs": [1, 2]}),
        ("DELETE", f"/calculations/{uuid4()}", None),
    ],
)
def test_login_is_required(client, method, path, body, bad_headers):
    response = client.request(method, path, json=body, headers=bad_headers)
    assert response.status_code == 401


ITEM_REQUESTS = [("GET", None), ("PUT", {"inputs": [1, 1]}), ("DELETE", None)]


@pytest.mark.parametrize("method, body", ITEM_REQUESTS)
def test_other_users_calculation_is_not_found(client, headers, other_headers, method, body):
    calc = add(client, headers)
    response = client.request(
        method, f"/calculations/{calc['id']}", json=body, headers=other_headers
    )
    assert response.status_code == 404
    assert client.get(f"/calculations/{calc['id']}", headers=headers).json() == calc


@pytest.mark.parametrize("method, body", ITEM_REQUESTS)
def test_unknown_id_is_not_found(client, headers, method, body):
    response = client.request(method, f"/calculations/{uuid4()}", json=body, headers=headers)
    assert response.status_code == 404


@pytest.mark.parametrize("method, body", ITEM_REQUESTS)
def test_malformed_id_is_rejected(client, headers, method, body):
    response = client.request(method, "/calculations/not-a-uuid", json=body, headers=headers)
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------
def test_register_rejects_duplicate_user(client):
    user = new_user()
    assert client.post("/auth/register", json=user).status_code == 201
    response = client.post("/auth/register", json=user)
    assert response.status_code == 400
    assert response.json()["detail"] == "Username or email already exists"


@pytest.mark.parametrize(
    "password, message",
    [
        ("alllowercase1!", "uppercase"),
        ("ALLUPPERCASE1!", "lowercase"),
        ("NoDigitsHere!", "digit"),
        ("NoSpecialChar1", "special"),
    ],
)
def test_register_rejects_weak_password(client, password, message):
    user = {**new_user(), "password": password, "confirm_password": password}
    response = client.post("/auth/register", json=user)
    assert response.status_code == 422
    assert message in response.json()["detail"][0]["msg"]


def test_register_rejects_password_mismatch(client):
    user = {**new_user(), "confirm_password": "Different123!"}
    response = client.post("/auth/register", json=user)
    assert response.status_code == 422
    assert "do not match" in response.json()["detail"][0]["msg"]


def test_login_rejects_wrong_password(client):
    user = new_user()
    client.post("/auth/register", json=user)
    credentials = {"username": user["username"], "password": "WrongPass123!"}
    assert client.post("/auth/login", json=credentials).status_code == 401
    assert client.post("/auth/token", data=credentials).status_code == 401


def test_form_login_token_works(client):
    """The /auth/token endpoint is what the Swagger 'Authorize' button uses."""
    user = new_user()
    client.post("/auth/register", json=user)
    response = client.post(
        "/auth/token", data={"username": user["username"], "password": PASSWORD}
    )
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/calculations", headers=headers).status_code == 200


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "path, text",
    [
        ("/", "Calculations App"),
        ("/login", 'id="loginForm"'),
        ("/register", 'id="registrationForm"'),
        ("/dashboard", 'id="calculationForm"'),
        ("/dashboard/view/some-id", 'const calcId = "some-id"'),
        ("/dashboard/edit/some-id", 'const calcId = "some-id"'),
    ],
)
def test_page_renders(client, path, text):
    response = client.get(path)
    assert response.status_code == 200
    assert text in response.text


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}