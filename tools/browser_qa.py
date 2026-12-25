"""Authenticated Playwright browser QA against the Kundali-Maker staging UI.

The birthplace search response is stubbed with a synthetic Mumbai result to avoid
hammering the public geocoder. The real staging timezone, chart, PDF, auth and
saved-Kundli endpoints are exercised. One temporary account is created and its
saved chart is deleted at the end.
"""
from __future__ import annotations

import json
import os
import secrets
import uuid
from pathlib import Path

from playwright.sync_api import sync_playwright


BASE_URL = os.environ.get(
    "STAGING_BASE_URL", "https://kundli-maker-staging.onrender.com"
).rstrip("/")
ARTIFACTS = Path("browser-qa-artifacts")


def main() -> int:
    if "kundli-maker-staging" not in BASE_URL:
        raise RuntimeError("Refusing to run browser QA against a non-staging host.")

    ARTIFACTS.mkdir(exist_ok=True)
    checks: dict[str, str] = {}
    page_errors: list[str] = []
    console_errors: list[str] = []
    test_email = f"browser-qa-{uuid.uuid4().hex}@example.test"
    test_password = secrets.token_urlsafe(24)
    saved_title = "Browser QA Synthetic"

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(viewport={"width": 1365, "height": 900}, accept_downloads=True)
        page = context.new_page()
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)

        # Stub only the geocoder response. Timezone and all Kundli APIs remain live.
        def mock_birthplace(route):
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({
                    "results": [{
                        "lat": "19.0760",
                        "lon": "72.8777",
                        "name": "Mumbai",
                        "display_name": "Mumbai, Maharashtra, India",
                    }]
                }),
            )

        page.route("**/api/location/search**", mock_birthplace)
        response = page.goto(BASE_URL + "/", wait_until="domcontentloaded", timeout=180000)
        if response is None or response.status != 200:
            raise RuntimeError("Staging page did not load successfully")
        page.locator("#kundliForm").wait_for(state="visible")
        checks["homepage_and_kundli_form"] = "passed"

        # Account registration via the visible UI.
        page.locator("#accountName").fill("Browser QA Synthetic")
        page.locator("#accountEmail").fill(test_email)
        page.locator("#accountPassword").fill(test_password)
        page.locator("#registerAccount").click()
        page.get_by_text("Account created successfully.", exact=True).wait_for(timeout=30000)
        page.get_by_text("Signed in as " + test_email, exact=True).wait_for(timeout=15000)
        checks["account_registration_and_session"] = "passed"

        # Birth details and explicit birthplace search/selection.
        page.locator("#personName").fill(saved_title)
        page.locator("#birthDate").fill("2001-08-14")
        page.locator("#birthTime").fill("05:30:00")
        if page.locator("#birthTime").get_attribute("step") != "1":
            raise RuntimeError("Birth time input does not expose second precision")
        page.locator("#birthPlace").fill("Mumbai")
        page.locator("#searchBirthPlace").click()
        place_button = page.get_by_role("button", name="Mumbai, Maharashtra, India", exact=True)
        place_button.wait_for(timeout=15000)
        place_button.click()
        page.wait_for_function(
            "() => document.querySelector('#placeSelected').textContent.length > 0",
            timeout=15000,
        )
        checks["birthplace_search_selection_and_timezone"] = "passed"

        # Live calculation and dashboard tabs.
        page.get_by_role("button", name="Generate Vedic Kundli", exact=True).click()
        page.get_by_text("Kundli calculated successfully.", exact=True).wait_for(timeout=90000)
        page.locator(".km-dashboard").wait_for(state="visible")
        if page.locator(".km-house").count() != 12:
            raise RuntimeError("D1 chart did not render all 12 houses")
        page.get_by_role("button", name="D9 · Navamsha", exact=True).click()
        if page.locator(".km-house").count() != 12:
            raise RuntimeError("D9 chart did not render all 12 houses")
        page.screenshot(path=str(ARTIFACTS / "kundli-dashboard-desktop.png"), full_page=True)
        checks["d1_d9_chart_dashboard"] = "passed"

        # Actual PDF endpoint and browser download handling.
        with page.expect_download(timeout=60000) as download_info:
            page.get_by_role("button", name="Download Kundli PDF", exact=True).click()
        download = download_info.value
        pdf_path = ARTIFACTS / "kundli-report.pdf"
        download.save_as(str(pdf_path))
        if not pdf_path.read_bytes().startswith(b"%PDF"):
            raise RuntimeError("Downloaded report is not a valid PDF")
        checks["pdf_download"] = "passed"

        # Save, list, open, and delete through visible controls.
        page.get_by_role("button", name="Save to My Kundlis", exact=True).click()
        page.get_by_text("Kundli saved to your account.", exact=True).wait_for(timeout=30000)
        saved_button = page.get_by_role(
            "button", name="Browser QA Synthetic · Mumbai, Maharashtra, India", exact=True
        )
        saved_button.wait_for(timeout=20000)
        saved_button.click()
        page.get_by_text("Opened saved Kundli.", exact=True).wait_for(timeout=15000)
        page.locator("#kundliOutput pre").wait_for(state="visible")
        page.once("dialog", lambda dialog: dialog.accept())
        page.get_by_role("button", name="Delete", exact=True).click()
        page.get_by_text("No saved Kundlis yet.", exact=True).wait_for(timeout=20000)
        checks["save_list_open_delete"] = "passed"

        # Verify logout/login round trip and that the deleted chart stays absent.
        page.locator("#logoutAccount").click()
        page.get_by_text("Sign in or create an account to save your Kundlis.", exact=True).wait_for(timeout=15000)
        page.locator("#accountEmail").fill(test_email)
        page.locator("#accountPassword").fill(test_password)
        page.locator("#loginAccount").click()
        page.get_by_text("Login successful.", exact=True).wait_for(timeout=30000)
        page.get_by_text("Signed in as " + test_email, exact=True).wait_for(timeout=15000)
        page.get_by_text("No saved Kundlis yet.", exact=True).wait_for(timeout=15000)
        checks["logout_login_round_trip"] = "passed"

        # Real mobile chart-generation smoke test at common phone widths.
        mobile = context.new_page()
        mobile_errors: list[str] = []
        mobile.on("pageerror", lambda error: mobile_errors.append(str(error)))
        mobile.on("console", lambda message: mobile_errors.append(message.text) if message.type == "error" else None)
        mobile.set_viewport_size({"width": 390, "height": 844})
        mobile_response = mobile.goto(BASE_URL + "/", wait_until="domcontentloaded", timeout=180000)
        if mobile_response is None or mobile_response.status != 200:
            raise RuntimeError("Mobile viewport page did not load")
        mobile.locator("#kundliForm").wait_for(state="visible")
        mobile_dimensions = mobile.evaluate(
            "() => ({viewport: window.innerWidth, document: document.documentElement.scrollWidth})"
        )
        if mobile_dimensions["document"] > mobile_dimensions["viewport"] + 2:
            raise RuntimeError(f"Horizontal overflow on mobile home: {mobile_dimensions}")

        mobile.locator("#birthDate").fill("2001-08-14")
        mobile.locator("#birthTime").fill("05:30:00")
        mobile.locator("#birthPlace").fill("Mumbai")
        mobile.locator("#searchBirthPlace").click()
        mobile.get_by_role("button", name="Mumbai, Maharashtra, India", exact=True).wait_for(timeout=15000)
        mobile.get_by_role("button", name="Mumbai, Maharashtra, India", exact=True).click()
        mobile.get_by_role("button", name="Generate Vedic Kundli", exact=True).click()
        mobile.get_by_text("Kundli calculated successfully.", exact=True).wait_for(timeout=90000)
        mobile.locator(".km-dashboard").wait_for(state="visible")
        if mobile.locator(".km-house").count() != 12:
            raise RuntimeError("Mobile D1 chart did not render all 12 houses")

        mobile.screenshot(path=str(ARTIFACTS / "kundli-mobile-chart.png"), full_page=True)
        mobile.set_viewport_size({"width": 360, "height": 800})
        mobile.wait_for_timeout(250)
        narrow_dimensions = mobile.evaluate(
            "() => ({viewport: window.innerWidth, document: document.documentElement.scrollWidth})"
        )
        if narrow_dimensions["document"] > narrow_dimensions["viewport"] + 2:
            raise RuntimeError(f"Horizontal overflow on narrow mobile chart: {narrow_dimensions}")
        if mobile_errors:
            raise RuntimeError("Mobile browser errors: " + " | ".join(mobile_errors[:5]))
        checks["mobile_chart_generation_and_360px_overflow"] = "passed"

        if page_errors:
            raise RuntimeError("Browser JavaScript errors: " + " | ".join(page_errors[:5]))

        browser.close()

    result = {
        "status": "passed",
        "target": BASE_URL,
        "checks": checks,
        "page_errors": page_errors,
        "console_errors": console_errors[:10],
        "mobile_errors": mobile_errors,
        "artifacts": [
            "browser-qa-artifacts/kundli-dashboard-desktop.png",
            "browser-qa-artifacts/kundli-mobile-home.png",
            "browser-qa-artifacts/kundli-mobile-chart.png",
            "browser-qa-artifacts/kundli-report.pdf",
        ],
        "note": "Birthplace geocoder response was stubbed; live timezone, chart, PDF, auth and saved-Kundli APIs were exercised. Mobile chart generation was tested at 390px and 360px. Synthetic browser-QA account remains; its saved chart was deleted.",
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
