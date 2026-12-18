"""Open a product page in a real (headless) Chromium and keep a screenshot and the page text, for the stock rule of
00_system/parts_live_check.md: a part is in the design only if a live page shows it active and in stock.

Usage: PLAYWRIGHT_BROWSERS_PATH=~/opt/playwright-browsers ~/opt/playwright-venv/bin/python3 live_page.py <name> <url> [<out dir>]
Writes <out dir>/<name>.png (full page) and <name>.txt (visible text), and prints the UTC time and the page title.
A plain visit: a site that answers with a bot check ("Just a moment...") is reported as not readable this way; the check is not worked around.
"""
import datetime
import os
import sys
from playwright.sync_api import sync_playwright

name, url = sys.argv[1], sys.argv[2]
out = sys.argv[3] if len(sys.argv) > 3 else "."
os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    c = b.new_context(viewport={"width": 1400, "height": 1000}, locale="en-US")
    pg = c.new_page()
    pg.goto(url, wait_until="domcontentloaded", timeout=40000)
    pg.wait_for_timeout(6000)
    t = datetime.datetime.now(datetime.timezone.utc).strftime("%d %b %Y %H:%M UTC")
    pg.screenshot(path=os.path.join(out, name + ".png"), full_page=True)
    open(os.path.join(out, name + ".txt"), "w").write(pg.inner_text("body"))
    print(t, "|", pg.title(), "|", pg.url)
    b.close()
