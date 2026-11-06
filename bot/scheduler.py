"""In-season tick. launchd runs this every 15 minutes; it decides what is due from the clock and its own state.

Schedule (America/Chicago):
- Tue 07:00  weekly lineup pass + waiver/trade review        (Sol)
- Wed 07:00  post-waiver lineup pass
- 75 min before every kickoff slot that has one of our starters: lineup pass for that slot
- Injury poll: every tick on Thu/Sun/Mon game windows, hourly otherwise; status change on a starter -> immediate lineup pass (+ waiver look if OUT)
- Chat poll: hourly (replies + chirps)
- Draft day (Sep 4): stays out of the way until 14:00
"""
import json, os, subprocess, sys, time, traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

TZ = ZoneInfo("America/Chicago")
STATE = ROOT / "data" / "scheduler_state.json"
LOG = ROOT / "logs" / "scheduler.log"


def log(msg):
    line = f"[{datetime.now(TZ).strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def load():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save(s):
    STATE.write_text(json.dumps(s))


def due(state, key, every_s, now):
    return now - state.get(key, 0) >= every_s


def run_step(name, fn, state, key=None):
    if name.startswith("waivers"):
        state["last_waivers_attempt"] = time.time()
    try:
        out = fn()
        log(f"{name}: ok {str(out)[:200]}")
        if key:
            state[key] = time.time()
        state.setdefault("step_errors", {}).pop(name, None)
        return out
    except Exception:
        detail = traceback.format_exc()[-800:]
        log(f"{name}: FAILED\n{detail}")
        alert = {"step": name, "time": datetime.now(TZ).isoformat(), "error": detail}
        state.setdefault("step_errors", {})[name] = alert
        with (ROOT / "logs" / "alerts.jsonl").open("a") as f:
            f.write(json.dumps(alert) + "\n")
        return None


def main():
    now_dt = datetime.now(TZ)
    now = time.time()
    st = load()
    if now_dt.date() == datetime(2026, 9, 4).date() and now_dt.hour < 14:
        log("draft day, standing down"); return
    from bot import lineup, news, chat, waivers, trades

    # 0) once, after the draft: set the lineup and post a recap
    if not st.get("post_draft_done"):
        from bot.espn import ESPNWrites
        if ESPNWrites().my_roster():
            run_step("lineup(post-draft)", lambda: lineup.run(reason="post-draft"), st)
            run_step("chat(draft recap)", lambda: chat.Chat().draft_recap(), st)
            st["post_draft_done"] = True

    # 1) injury / status poll
    game_day = now_dt.weekday() in (3, 6, 0)  # Thu, Sun, Mon
    if game_day or due(st, "news", 3600, now):
        res = run_step("news", lambda: news.check(), st, "news")
        if res and res["changes"]:
            starters_hit = [c for c in res["changes"] if (c["starter"] or c.get("season_ending")) and c["to"] in ("OUT", "DOUBTFUL", "INJURY_RESERVE", "SUSPENSION", "QUESTIONABLE")]
            if starters_hit:
                run_step("lineup(injury)", lambda: lineup.run(reason=f"injury: {starters_hit}"), st)
                if any(c["to"] in ("OUT", "INJURY_RESERVE", "SUSPENSION") for c in starters_hit):
                    run_step("waivers(injury)", lambda: waivers.run(reason=f"injury: {starters_hit}"), st)

        # Persistent bench/IR injuries need reviews even without a fresh status transition.
        injured = res and any(p.get("injury") in ("OUT", "INJURY_RESERVE") for p in res["roster"])
        if injured and due(st, "last_waivers_attempt", 6 * 3600, now):
            run_step("lineup(injury review)", lambda: lineup.run(reason="persistent injury review"), st)
            run_step("waivers(injury review)", lambda: waivers.run(reason="persistent injury review"), st)

    # 2) weekly passes
    day_key = now_dt.strftime("%Y-%m-%d")
    if now_dt.weekday() == 1 and now_dt.hour >= 7 and st.get("tue_pass") != day_key:
        run_step("lineup(tuesday)", lambda: lineup.run(reason="tuesday"), st)
        run_step("waivers(tuesday)", lambda: waivers.run(reason="tuesday"), st)
        run_step("trades(tuesday)", lambda: trades.propose(), st)
        st["tue_pass"] = day_key
    if now_dt.weekday() == 2 and now_dt.hour >= 7 and st.get("wed_pass") != day_key:
        run_step("lineup(wednesday)", lambda: lineup.run(reason="wednesday"), st)
        st["wed_pass"] = day_key

    # 3) pre-kickoff passes: 75 minutes before each distinct kickoff this week
    try:
        from bot.espn import ESPNWrites
        e = ESPNWrites()
        week = max(1, e.league(views=("mStatus",))["status"].get("currentMatchupPeriod", 1))
        sched = news.week_schedule(week)
        kicks = sorted({v["kickoff"] for v in sched.values() if v.get("kickoff")})
        for k in kicks:
            kt = datetime.fromisoformat(k.replace("Z", "+00:00")).astimezone(TZ)
            window_start = kt - timedelta(minutes=75)
            key = f"prekick_{k}"
            if window_start <= now_dt < kt and not st.get(key):
                run_step(f"lineup(prekick {kt.strftime('%a %H:%M')})", lambda: lineup.run(week=week, reason=f"pre-kickoff {k}"), st)
                st[key] = True
    except Exception:
        log("prekick check failed\n" + traceback.format_exc()[-500:])

    # 3a) game days: trash-talk the opponent when clearly ahead (self-limits to once per lead, once per win)
    if game_day or now_dt.weekday() == 2:  # Thu/Sun/Mon plus Wed for week 1's opener
        run_step("chat(matchup)", lambda: chat.Chat().matchup_trash(), st)

    # 3b) Sunday morning: college football losses -> chirps
    if now_dt.weekday() == 6 and now_dt.hour >= 9 and st.get("college_pass") != day_key:
        run_step("chat(college losses)", lambda: chat.Chat().college_chirps(), st)
        st["college_pass"] = day_key

    # 4) chat + incoming trade offers: hourly
    if due(st, "chat", 3600, now):
        run_step("chat", lambda: chat.Chat().poll(), st, "chat")
        run_step("trades(incoming)", lambda: trades.answer_incoming(), st)

    save(st)


if __name__ == "__main__":
    main()
