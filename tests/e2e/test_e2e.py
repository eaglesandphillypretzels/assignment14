"""
End-to-end tests of the calculation pages, run in a real browser.

The fastapi_server fixture in conftest.py starts the app, so no server has to be
running already. Every test registers its own user and can run on its own.
"""
import re
from uuid import uuid4

import pytest
import requests
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e

PASSWORD = "TestPassword123!"


@pytest.fixture
def app_url(fastapi_server: str) -> str:
    return fastapi_server.rstrip("/")


def register_user(app_url: str) -> str:
    """Create a user through the API and return the username."""
    username = f"e2e_{uuid4().hex[:12]}"
    response = requests.post(
        f"{app_url}/auth/register",
        json={
            "first_name": "Test",
            "last_name": "User",
            "email": f"{username}@example.com",
            "username": username,
            "password": PASSWORD,
            "confirm_password": PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    return username


def log_in(page: Page, app_url: str, username: str, password: str = PASSWORD) -> None:
    page.goto(f"{app_url}/login")
    page.fill("#username", username)
    page.fill("#password", password)
    page.click('#loginForm button[type="submit"]')


@pytest.fixture
def dashboard(page: Page, app_url: str) -> Page:
    """A page showing the dashboard of a newly registered, logged-in user."""
    log_in(page, app_url, register_user(app_url))
    page.wait_for_url("**/dashboard")
    expect(page.locator("#calculationsTable")).to_contain_text("No calculations found")
    return page


def rows(page: Page):
    """Table rows that hold a calculation (each one has a delete button)."""
    return page.locator("#calculationsTable tr", has=page.locator(".delete-calc"))


def add_calculation(page: Page, type_: str, inputs: str) -> None:
    page.select_option("#calcType", type_)
    page.fill("#calcInputs", inputs)
    page.click('#calculationForm button[type="submit"]')


# ---------------------------------------------------------------------------
# Positive scenarios
# ---------------------------------------------------------------------------
def test_register_and_log_in(page: Page, app_url: str):
    username = f"e2e_{uuid4().hex[:12]}"
    page.goto(f"{app_url}/register")
    page.fill("#username", username)
    page.fill("#email", f"{username}@example.com")
    page.fill("#first_name", "Test")
    page.fill("#last_name", "User")
    page.fill("#password", PASSWORD)
    page.fill("#confirm_password", PASSWORD)
    page.click('#registrationForm button[type="submit"]')
    page.wait_for_url("**/login")

    log_in(page, app_url, username)
    page.wait_for_url("**/dashboard")
    expect(page.locator("#layoutUserWelcome")).to_have_text(f"Welcome, {username}!")


@pytest.mark.parametrize(
    "type_, inputs, result",
    [
        ("addition", "10.5, 3, 2", "15.5"),
        ("subtraction", "10, 3, 2", "5"),
        ("multiplication", "2, 3, 4", "24"),
        ("division", "100, 2, 5", "10"),
    ],
)
def test_add(dashboard: Page, type_: str, inputs: str, result: str):
    add_calculation(dashboard, type_, inputs)
    expect(dashboard.locator("#successMessage")).to_have_text(f"Calculation complete: {result}")

    cells = rows(dashboard).locator("td")
    expect(cells.nth(0)).to_have_text(type_)
    expect(cells.nth(1)).to_have_text(inputs)
    expect(cells.nth(2)).to_have_text(result)


def test_browse_lists_newest_first(dashboard: Page):
    add_calculation(dashboard, "addition", "1, 2")
    expect(rows(dashboard)).to_have_count(1)
    add_calculation(dashboard, "multiplication", "3, 4")
    expect(rows(dashboard)).to_have_count(2)

    dashboard.reload()
    expect(rows(dashboard)).to_have_count(2)
    expect(rows(dashboard).nth(0)).to_contain_text("multiplication")
    expect(rows(dashboard).nth(1)).to_contain_text("addition")


def test_read(dashboard: Page):
    add_calculation(dashboard, "division", "10, 4")
    rows(dashboard).get_by_role("link", name="View").click()
    dashboard.wait_for_url("**/dashboard/view/*")

    details = dashboard.locator("#calcDetails")
    expect(details).to_contain_text("division")
    expect(details).to_contain_text("10, 4")
    expect(details).to_contain_text("2.5")


def test_edit(dashboard: Page):
    add_calculation(dashboard, "division", "10, 5")
    rows(dashboard).get_by_role("link", name="Edit").click()
    dashboard.wait_for_url("**/dashboard/edit/*")
    expect(dashboard.locator("#calcInputs")).to_have_value("10, 5")

    dashboard.fill("#calcInputs", "21, 3")
    expect(dashboard.locator("#previewResult")).to_contain_text("7")
    dashboard.click('#editCalculationForm button[type="submit"]')

    dashboard.wait_for_url("**/dashboard/view/*")
    expect(dashboard.locator("#calcDetails")).to_contain_text("21, 3")
    expect(dashboard.locator("#calcDetails")).to_contain_text("7")


def test_delete_from_dashboard(dashboard: Page):
    add_calculation(dashboard, "addition", "1, 2")
    expect(rows(dashboard)).to_have_count(1)
    add_calculation(dashboard, "multiplication", "3, 4")
    expect(rows(dashboard)).to_have_count(2)

    dashboard.on("dialog", lambda dialog: dialog.accept())
    rows(dashboard).filter(has_text="multiplication").locator(".delete-calc").click()

    expect(dashboard.locator("#successMessage")).to_have_text("Calculation deleted successfully")
    expect(rows(dashboard)).to_have_count(1)
    expect(rows(dashboard)).to_contain_text("addition")


def test_delete_from_view_page(dashboard: Page):
    add_calculation(dashboard, "addition", "1, 2")
    rows(dashboard).get_by_role("link", name="View").click()
    dashboard.on("dialog", lambda dialog: dialog.accept())
    dashboard.click("#deleteBtn")

    dashboard.wait_for_url(re.compile(r"/dashboard$"))
    expect(dashboard.locator("#calculationsTable")).to_contain_text("No calculations found")


# ---------------------------------------------------------------------------
# Negative scenarios
# ---------------------------------------------------------------------------
INVALID_INPUTS = [
    ("division", "10, 0", "Cannot divide by zero."),
    ("addition", "5", "Please enter at least two numbers"),
    ("addition", "", "Please enter at least two numbers"),
    ("addition", "5, abc, 3", '"abc" is not a valid number.'),
    ("addition", "5, 3x", '"3x" is not a valid number.'),
    ("addition", "5,, 3", "Please remove the extra comma."),
]


@pytest.mark.parametrize("type_, inputs, message", INVALID_INPUTS)
def test_add_rejects_invalid_inputs(dashboard: Page, type_: str, inputs: str, message: str):
    add_calculation(dashboard, type_, inputs)
    expect(dashboard.locator("#errorAlert")).to_be_visible()
    expect(dashboard.locator("#errorMessage")).to_contain_text(message)
    dashboard.reload()
    expect(dashboard.locator("#calculationsTable")).to_contain_text("No calculations found")


def test_add_rejects_invalid_operation(dashboard: Page):
    dashboard.evaluate("document.querySelector('#calcType').options[0].value = 'modulus'")
    add_calculation(dashboard, "modulus", "5, 3")
    expect(dashboard.locator("#errorMessage")).to_have_text("Please choose a valid operation type.")


def test_server_error_is_shown(dashboard: Page):
    """Passes the client-side checks, but the API rejects it."""
    add_calculation(dashboard, "multiplication", "1e308, 1e308")
    expect(dashboard.locator("#errorMessage")).to_have_text("The result is too large to calculate.")


def test_edit_rejects_division_by_zero(dashboard: Page):
    add_calculation(dashboard, "division", "10, 5")
    rows(dashboard).get_by_role("link", name="Edit").click()
    expect(dashboard.locator("#calcInputs")).to_have_value("10, 5")

    dashboard.fill("#calcInputs", "10, 0")
    dashboard.click('#editCalculationForm button[type="submit"]')
    expect(dashboard.locator("#errorMessage")).to_have_text("Cannot divide by zero.")

    # The saved calculation is unchanged
    dashboard.reload()
    expect(dashboard.locator("#calcInputs")).to_have_value("10, 5")


def test_cancelled_delete_keeps_calculation(dashboard: Page):
    add_calculation(dashboard, "addition", "1, 2")
    dashboard.on("dialog", lambda dialog: dialog.dismiss())
    rows(dashboard).locator(".delete-calc").click()
    dashboard.reload()
    expect(rows(dashboard)).to_have_count(1)


@pytest.mark.parametrize("path", ["/dashboard", "/dashboard/view/1", "/dashboard/edit/1"])
def test_pages_redirect_to_login_when_logged_out(page: Page, app_url: str, path: str):
    page.goto(f"{app_url}{path}")
    page.wait_for_url("**/login")


def test_invalid_token_redirects_to_login(page: Page, app_url: str):
    page.goto(f"{app_url}/login")
    page.evaluate("localStorage.setItem('access_token', 'not-a-token')")
    page.goto(f"{app_url}/dashboard")
    page.wait_for_url("**/login")


def test_login_rejects_wrong_password(page: Page, app_url: str):
    log_in(page, app_url, register_user(app_url), password="WrongPassword123!")
    expect(page.locator("#errorMessage")).to_have_text("Invalid username or password")


@pytest.mark.parametrize("action", ["view", "edit"])
def test_other_users_calculation_is_not_found(
    dashboard: Page, app_url: str, action: str
):
    add_calculation(dashboard, "addition", "1, 2")
    calc_id = rows(dashboard).locator(".delete-calc").get_attribute("data-id")

    log_in(dashboard, app_url, register_user(app_url))
    dashboard.wait_for_url("**/dashboard")
    dashboard.goto(f"{app_url}/dashboard/{action}/{calc_id}")
    expect(dashboard.locator("#errorState")).to_be_visible()
    expect(dashboard.locator("#errorState")).to_contain_text("Calculation Not Found")