"""Log into ESPN in the OpenClaw Brave profile. Prints token/cookie status."""
import os, sys, time, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from dotenv import load_dotenv
load_dotenv(os.path.join(ROOT, ".env"))
from bot.browser import Browser

SHOT = "logs"

def find_form(p, sel):
    for f in p.frames:
        try:
            if f.locator(sel).count():
                return f
        except Exception:
            pass
    return None

def wait_form(p, sel, tries=20):
    for _ in range(tries):
        f = find_form(p, sel)
        if f:
            return f
        time.sleep(1)
    return None

def dump_frames(p):
    for f in p.frames:
        try:
            t = f.locator("body").inner_text().strip()
            if t and 'registerdisney' in f.url:
                print("  FRAME:", t[:300].replace("\n", " | "))
        except Exception:
            pass

with Browser() as b:
    p = b.page("https://www.espn.com/fantasy/football/")
    time.sleep(4)
    if p.locator("button.button-alt:has-text('Log In'):visible").count() == 0:
        print("no Log In button; probably logged in already"); sys.exit(0)
    p.locator("button.button-alt:has-text('Log In'):visible").first.click()
    USER = "input[placeholder*='Username'], input[placeholder*='Email'], input[type='email']"
    target = wait_form(p, USER)
    p.screenshot(path=f"{SHOT}/l1.png")
    assert target, "login form not found"
    u = target.locator(USER).first
    u.click(); u.type(os.environ["ESPN_EMAIL"], delay=40)
    time.sleep(0.5)
    # email-first flow: press Continue if there is no password box yet
    if target.locator("input[type='password']").count() == 0:
        target.locator("button:has-text('Continue'), button[type='submit']").first.click()
        time.sleep(3)
        p.screenshot(path=f"{SHOT}/l2a.png")
        dump_frames(p)
    target = wait_form(p, "input[type='password']")
    assert target, "password box not found"
    pw = target.locator("input[type='password']").first
    pw.click(); pw.type(os.environ["ESPN_PASSWORD"], delay=40)
    time.sleep(1)
    p.screenshot(path=f"{SHOT}/l2.png")
    target.locator("button:has-text('Log In'), button:has-text('Continue'), button[type='submit']").first.click()
    for i in range(6):
        time.sleep(3)
        p.screenshot(path=f"{SHOT}/l3_{i}.png")
        dump_frames(p)
        ck = b.cookies("espn.com")
        print(i, "cookies:", [k for k in ck if 'ONESITE' in k or 's2' in k])
    print("url:", p.url)
    tok = p.evaluate("() => localStorage.getItem('accessToken')")
    print("token createdAt:", json.loads(tok).get('createdAt') if tok else None)
