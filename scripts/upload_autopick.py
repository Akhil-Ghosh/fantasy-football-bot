"""Write plan max bids into ESPN's auction draft list (autopick fallback). Run after regenerating the plan."""
import sys, time, json, re, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from dotenv import load_dotenv; load_dotenv(os.path.join(ROOT, ".env"))
from bot.browser import Browser
from bot.pff import norm
plan = json.load(open(os.path.join(ROOT, "data/draft_plan.json")))["values"]
vals = {norm(v["name"]): v for v in plan}
LID = os.environ.get("LEAGUE_ID", "679963242")
with Browser() as b:
    p = b.page(f"https://fantasy.espn.com/football/editdraftstrategy?leagueId={LID}"); time.sleep(7)
    for _ in range(14):
        sm = p.locator("button:has-text('Show More')").first
        if not sm.count() or not sm.is_visible(): break
        sm.click(); time.sleep(1.0)
    names = p.evaluate("() => Array.from(document.querySelectorAll('table tbody tr')).map(r => { const a = r.querySelector('.player-column__athlete a, .playerinfo__playername'); return a ? a.textContent.trim() : ''; })")
    print("rows:", len(names), "named:", sum(1 for n in names if n), "matched:", sum(1 for n in names if vals.get(norm(n))))
    inputs = p.locator("table tbody tr input")
    changed = 0
    for i, nm in enumerate(names):
        v = vals.get(norm(nm))
        if not v: continue
        target = 1 if v["pos"] in ("K", "DST") else v["max_bid"]
        if str(target) != inputs.nth(i).input_value():
            inputs.nth(i).fill(str(target)); changed += 1
    print("changed:", changed)
    if changed:
        p.locator("button:has-text('Save Values'):not([disabled])").first.click(timeout=10000); time.sleep(4)
    p.reload(); time.sleep(6)
    first = p.evaluate("() => Array.from(document.querySelectorAll('table tbody tr')).slice(0,5).map(r => (r.querySelector('.player-column__athlete a, .playerinfo__playername')||{textContent:''}).textContent.trim() + '=' + (r.querySelector('input')||{value:''}).value)")
    print(f"rows={len(names)} changed={changed} | after reload: {first}")
    p.close()
