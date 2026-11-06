"""Shared browser helpers: connect to the Brave instance over CDP."""
import os
from playwright.sync_api import sync_playwright

CDP_URL = os.environ.get("CDP_URL", "http://127.0.0.1:18800")


class Browser:
    """Context manager yielding (browser, context) attached to the running Brave."""

    def __enter__(self):
        self._pw = sync_playwright().start()
        try:
            self._connect()
        except Exception as ex:
            # a Brave auto-update leaves a stale process that CDP can't talk to: restart the launchd-managed Brave once
            import subprocess, time
            print(f"[browser] CDP connect failed ({str(ex)[:80]}); restarting com.autobots.brave")
            subprocess.run(["launchctl", "kickstart", "-k", f"gui/{os.getuid()}/com.autobots.brave"], check=False)
            time.sleep(10)
            self._connect()
        return self

    def _connect(self):
        self.browser = self._pw.chromium.connect_over_cdp(CDP_URL)
        self.context = self.browser.contexts[0]
        # smoke-test the session; a half-dead browser fails here rather than deep inside a job
        p = self.context.new_page(); p.close()

    def __exit__(self, *exc):
        self._pw.stop()

    def page(self, url=None):
        p = self.context.new_page()
        if url:
            p.goto(url, wait_until="domcontentloaded")
        return p

    def cookies(self, domain_substr):
        return {c["name"]: c["value"] for c in self.context.cookies() if domain_substr in c["domain"]}
