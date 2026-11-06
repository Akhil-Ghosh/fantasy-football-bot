"""Injury / news monitor for our roster. Detects status changes and returns them; the scheduler decides what to do.

Usage: python -m bot.news  -> prints changes since last check, updates data/injury_state.json
"""
import json, sys, time
from datetime import datetime
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from bot.espn import ESPNWrites  # noqa: E402
from bot.injuries import enrich

STATE = ROOT / "data" / "injury_state.json"
NEWS = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/athletes/{pid}/news"
SCORE = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"


def player_news(pid, limit=3):
    try:
        r = httpx.get(NEWS.format(pid=pid), params={"limit": limit}, timeout=20)
        r.raise_for_status()
        return [{"headline": a.get("headline"), "desc": a.get("description"), "date": a.get("published")} for a in r.json().get("articles", [])]
    except Exception:
        return []


def week_schedule(week):
    """Kickoff times by pro team abbreviation for the NFL week (regular season)."""
    r = httpx.get(SCORE, params={"seasontype": 2, "week": week}, timeout=20)
    r.raise_for_status()
    out = {}
    for ev in r.json().get("events", []):
        kick = ev.get("date")
        for c in ev.get("competitions", []):
            for team in c.get("competitors", []):
                out[team["team"]["abbreviation"]] = {"kickoff": kick, "state": c.get("status", {}).get("type", {}).get("state")}
    return out


def check(week=None):
    e = ESPNWrites()
    if week is None:
        week = max(1, e.league(views=("mStatus",))["status"].get("currentMatchupPeriod", 1))
    roster = enrich(e.my_roster(scoring_period=week), e.season)
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    changes = []
    now = {}
    for p in roster:
        key = str(p["id"])
        now[key] = {"name": p["name"], "injury": p.get("injury"), "slot": p["slot"], "proj": p.get("proj"), "season_ending": p.get("season_ending", False)}
        prev = old.get(key)
        if prev and (prev.get("injury") != p.get("injury") or prev.get("season_ending", False) != p.get("season_ending", False)):
            changes.append({"name": p["name"], "pos": p["pos"], "from": prev.get("injury"), "to": p.get("injury"), "slot": p["slot"], "starter": p["slot"] not in (20, 21), "season_ending": p.get("season_ending", False)})
    STATE.write_text(json.dumps(now))
    return {"week": week, "changes": changes, "roster": roster}


if __name__ == "__main__":
    r = check()
    print("week", r["week"], "| changes:", r["changes"])
    for p in r["roster"]:
        print(f"  {p['slot_name']:5} {p['name']:24} {p['pos']:3} inj={p.get('injury')} proj={p.get('proj')}")
