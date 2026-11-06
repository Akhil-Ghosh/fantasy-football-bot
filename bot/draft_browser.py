"""Dedicated Brave profile for the draft, seeded with ESPN cookies from the OpenClaw profile.

Nothing else touches this profile, so an OpenClaw agent cannot navigate away mid-auction.
"""
import json, os, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "data" / "draft-profile"
BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"
COOKIE_DUMP = ROOT / "data" / "espn_cookies_full.json"


def dump_cookies_from_openclaw():
    """Copy every espn.com / disney cookie out of the running OpenClaw Brave (CDP 18800)."""
    from bot.browser import Browser
    with Browser() as b:
        cks = [c for c in b.context.cookies() if any(d in c["domain"] for d in ("espn.com", "disney", "go.com"))]
    COOKIE_DUMP.write_text(json.dumps(cks))
    os.chmod(COOKIE_DUMP, 0o600)
    return cks


class DraftBrowser:
    """Persistent context on the bot's own profile. Use as a context manager; .page is the draft tab."""

    def __init__(self, headless=False):
        self.headless = headless

    def __enter__(self):
        PROFILE.mkdir(parents=True, exist_ok=True)
        self._pw = sync_playwright().start()
        self.context = self._pw.chromium.launch_persistent_context(
            str(PROFILE), executable_path=BRAVE, headless=self.headless,
            viewport={"width": 1500, "height": 1000}, args=["--no-first-run", "--no-default-browser-check"],
        )
        cks = json.loads(COOKIE_DUMP.read_text()) if COOKIE_DUMP.exists() else dump_cookies_from_openclaw()
        clean = []
        for c in cks:
            d = {k: c[k] for k in ("name", "value", "domain", "path") if k in c}
            for k in ("expires", "httpOnly", "secure", "sameSite"):
                if k in c and c[k] not in (None, -1):
                    d[k] = c[k]
            clean.append(d)
        self.context.add_cookies(clean)
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        return self

    def __exit__(self, *exc):
        try:
            self.context.close()
        finally:
            self._pw.stop()

    def logged_in(self):
        self.page.goto("https://fantasy.espn.com/football/league?leagueId=" + os.environ.get("LEAGUE_ID", ""), wait_until="domcontentloaded")
        time.sleep(4)
        t = self.page.locator("body").inner_text()
        return "AUTOBOTS" in t


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    dump_cookies_from_openclaw()
    with DraftBrowser() as db:
        print("logged in as AUTOBOTS:", db.logged_in())
        db.page.screenshot(path=str(ROOT / "logs" / "draft_profile_check.png"))
