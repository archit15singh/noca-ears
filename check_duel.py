"""Exercise a local or published Pages build in clean Chromium contexts."""
import sys
from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/") + "/"
DOCS = Path(__file__).resolve().parent / "docs"
errors = []


def load(browser, zone, url=BASE, width=375, date=None):
    page = browser.new_page(timezone_id=zone, has_touch=True,
                            viewport={"width": width, "height": 844})
    page.set_default_timeout(10000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    if date:
        page.clock.set_fixed_time(date)
    assert page.goto(url).ok
    page.wait_for_function("document.getElementById('dayLabel').textContent")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    return page


def start(page):
    page.tap("#start")
    page.wait_for_function("active && !locked")
    return page.evaluate("JSON.stringify(gates)")


def answer(page, n):
    for i in range(n):
        page.wait_for_function("!locked")
        page.keyboard.press(["ArrowLeft", "ArrowDown", "ArrowRight"][i % 3])
    page.wait_for_selector("#end")
    assert page.evaluate("bs === 12 && marks.length === 12 && marks.filter(Boolean).length === score")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    return page.locator("#link").get_attribute("href")


def check(browser):
    p = load(browser, "Asia/Kolkata")
    for filename in ("index.html", "duel.js", "1000Hz.ogg", "440_Hz.ogg", "preview.png"):
        response = p.request.get(BASE + ("" if filename == "index.html" else filename))
        assert response.ok and response.body() == (DOCS / filename).read_bytes(), filename
    print("Matched release files", BASE, flush=True)
    p.click("#calL")
    p.wait_for_function("!!bank")
    p.click("#calR")
    today = datetime.now(timezone.utc).date().isoformat()
    assert p.input_value("#course") == today
    course = start(p)
    p.tap("#listen")
    p.tap('[data-step="0"]')
    link = answer(p, 11)
    assert link == BASE + "?day=" + today + "&mode=sprint"
    assert p.evaluate("events.every(e => e[2] === e[3]) && replays === 1")
    with p.expect_download() as download:
        p.click("#card")
    data = download.value.path().read_bytes()
    assert data.startswith(b"\x89PNG") and len(data) > 10000
    p.context.grant_permissions(["clipboard-read", "clipboard-write"])
    p.click("#copy")
    assert p.evaluate("navigator.clipboard.readText()").endswith(link)
    print("12 calls, PNG, clipboard, pinned link", link, flush=True)
    p.click("#retry")
    p.wait_for_function("active && !locked")
    p.click("#exit")
    p.click("#race")
    assert start(p) == course
    race_link = answer(p, 48)
    assert race_link.endswith("&mode=race")
    p.close()
    q = load(browser, "America/Los_Angeles", race_link, 1280)
    assert q.get_attribute("#race", "aria-pressed") == "true" and start(q) == course
    q.close()
    print("Full race, retry, quit and shared course in another timezone passed", flush=True)
    # Simulate a midnight crossing, including an active game.
    old = "2026-01-01T23:59:55Z"
    new = "2026-01-02T00:00:05Z"
    r = load(browser, "Pacific/Auckland", width=320, date=old)
    before = start(r)
    r.clock.set_fixed_time(new)
    old_link = answer(r, 12)
    assert "day=2026-01-01" in old_link
    r.close()
    r = load(browser, "America/New_York", old_link, 320, new)
    assert start(r) == before
    r.click("#exit")
    r.click("#today")
    assert start(r) != before
    r.close()
    r = load(browser, "Asia/Kolkata", BASE + "?day=2026-02-30", date=old)
    assert r.input_value("#course") == "2026-01-01"
    r.clock.set_fixed_time(new)
    assert start(r) != before and r.input_value("#course") == "2026-01-02"
    r.close()
    assert not errors, errors
    print("Midnight, old link, new day and invalid date passed")


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch() as browser:
        check(browser)
