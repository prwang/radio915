"""Open a product page in Chromium and keep a screenshot and the page text, for the stock rule of 00_system/parts_live_check.md:
a part is in the design only if a live page shows it active and in stock. Procedure: src/CLAUDE.md, rule 11.

Usage: PLAYWRIGHT_BROWSERS_PATH=~/opt/playwright-browsers ~/opt/playwright-venv/bin/python3 live_page.py <name> <url> [<out dir>]
Writes <out dir>/<name>.png (full page) and <name>.txt (visible text), and prints the UTC time, the mode and the page title.

The page is opened headless first. If the site answers with a bot check or a denial, it is opened again in a headed Chromium on the
owner's xrdp desktop (the X display of that session), where the owner sees the window and answers a check by hand if one appears;
the program waits up to WAIT_OWNER seconds for the product page. Nothing hides the automation and no check is answered by the program.
With no xrdp desktop logged in, the program stops and says so.
"""
import datetime
import glob
import os
import sys
from playwright.sync_api import sync_playwright

BLOCKED = ("just a moment", "access denied", "access to this page has been denied", "attention required")
WAIT_OWNER = 120          # s for the owner to answer a check in the headed window


def blocked(pg):
    return any(b in pg.title().lower() for b in BLOCKED)


def visit(p, url, headless, display=None):
    env = dict(os.environ, DISPLAY=display) if display else None
    b = p.chromium.launch(headless=headless, env=env)
    pg = b.new_context(viewport={"width": 1400, "height": 1000}, locale="en-US").new_page()
    pg.goto(url, wait_until="domcontentloaded", timeout=40000)
    pg.wait_for_timeout(5000)
    if not headless:
        for _ in range(WAIT_OWNER // 2):
            if not blocked(pg):
                break
            pg.wait_for_timeout(2000)
        pg.wait_for_timeout(3000)
    return b, pg


def xrdp_display():
    socks = sorted(glob.glob("/tmp/.X11-unix/X*"), key=lambda s: int(s.rsplit("X", 1)[1]))
    return ":" + socks[-1].rsplit("X", 1)[1] if socks else None


if __name__ == "__main__":
    name, url = sys.argv[1], sys.argv[2]
    out = sys.argv[3] if len(sys.argv) > 3 else "."
    os.makedirs(out, exist_ok=True)
    with sync_playwright() as p:
        mode = "headless"
        b, pg = visit(p, url, True)
        if blocked(pg):
            title = pg.title()
            b.close()
            disp = xrdp_display()
            if disp is None:
                sys.exit(f"{url}: blocked headless ('{title}'), and no xrdp desktop is logged in: log in over RDP and run again")
            mode = f"headed on {disp}"
            b, pg = visit(p, url, False, disp)
        t = datetime.datetime.now(datetime.timezone.utc).strftime("%d %b %Y %H:%M UTC")
        pg.screenshot(path=os.path.join(out, name + ".png"), full_page=True)
        open(os.path.join(out, name + ".txt"), "w").write(pg.inner_text("body"))
        print(t, "|", mode, "|", pg.title(), "|", pg.url, "| STILL BLOCKED" if blocked(pg) else "")
        b.close()
