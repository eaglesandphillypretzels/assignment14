import pytest
from playwright.sync_api import Page, expect

# Base URL for the app (adjust port if needed)
BASE_URL = "http://localhost:8001"

def test_bread_operations_positive(page: Page):
    """Test successful registration, login, create, edit, and delete."""
    unique_id = "testuser_e2e_123"
    
    # 1. REGISTER
    page.goto(f"{BASE_URL}/register")
    page.fill('input[name="username"]', unique_id)
    page.fill('input[name="email"]', f"{unique_id}@example.com")
    page.fill('input[name="password"]', "TestPassword123!")
    page.fill('input[name="confirm_password"]', "TestPassword123!")
    page.click('button[type="submit"]')
    
    # 2. LOGIN
    page.goto(f"{BASE_URL}/login")
    page.fill('input[name="username"]', unique_id)
    page.fill('input[name="password"]', "TestPassword123!")
    page.click('button[type="submit"]')
    page.wait_for_url("**/dashboard")
    
    # 3. ADD (Create Calculation: 10 / 5 = 2)
    page.fill('#calcInputs', '10, 5')
    page.select_option('#calcType', 'division')
    page.click('#calculationForm button[type="submit"]')
    
    # Verify success and result in table
    expect(page.locator('#successAlert')).to_be_visible()
    expect(page.locator('tbody')).to_contain_text('2')
    
    # 4. READ & EDIT (Click Edit, change to 20 / 4 = 5)
    page.click('text=Edit')
    page.wait_for_url("**/dashboard/edit/*")
    page.fill('#calcInputs', '20, 4')
    page.click('#editCalculationForm button[type="submit"]')
    
    # Verify redirect to view page and new result
    page.wait_for_url("**/dashboard/view/*")
    expect(page.locator('text=5')).to_be_visible()
    
    # 5. DELETE (Go to dashboard and delete)
    page.goto(f"{BASE_URL}/dashboard")
    page.on("dialog", lambda dialog: dialog.accept()) # Auto-accept confirm()
    page.click('button.delete-calc')
    
    # Verify deletion success
    expect(page.locator('#successAlert')).to_be_visible()

def test_negative_scenarios(page: Page):
    """Test invalid inputs and error handling."""
    # Assume user is already logged in from previous test or login manually
    page.goto(f"{BASE_URL}/login")
    page.fill('input[name="username"]', "testuser_e2e_123")
    page.fill('input[name="password"]', "TestPassword123!")
    page.click('button[type="submit"]')
    page.wait_for_url("**/dashboard")
    
    # Test Division by Zero
    page.fill('#calcInputs', '10, 0')
    page.select_option('#calcType', 'division')
    page.click('#calculationForm button[type="submit"]')
    
    # Verify error message is shown
    expect(page.locator('#errorAlert')).to_be_visible()
    expect(page.locator('#errorMessage')).to_contain_text('zero')
    
    # Test Invalid Input (less than 2 numbers)
    page.fill('#calcInputs', '5')
    page.select_option('#calcType', 'addition')
    page.click('#calculationForm button[type="submit"]')
    
    expect(page.locator('#errorAlert')).to_be_visible()
    expect(page.locator('#errorMessage')).to_contain_text('two')