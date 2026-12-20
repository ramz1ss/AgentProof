from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    for width in (360, 390, 768, 1280):
        page = browser.new_page(viewport=dict(width=width, height=960))
        page.goto(Path("proof/report.html").resolve().as_uri())
        assert page.locator("article").count() == 4
        assert page.locator("h1").inner_text() == "Completion disputed"
        assert page.locator(".FAIL").count() == 1
        assert page.locator(".PASS").count() == 3
        assert page.get_by_text("Missing file", exact=True).is_visible()
        page.locator("article summary").first.click()
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        page.screenshot(path=f"proof/demo-{width}.png", full_page=True)
        page.close()
    browser.close()
