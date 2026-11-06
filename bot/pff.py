"""PFF fantasy data via the logged-in OpenClaw Brave profile (CDP). Cached under data/.

Usage: python -m bot.pff [--week N]   -> refreshes season (weeks=0) and optional weekly projections.
"""
import argparse, json, re, sys, time, os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data"
SEASON_FILE = DATA / "pff_projections_season.json"
PROJ_URL = "https://www.pff.com/api/fantasy/projections?scoring=preset_ppr&weeks={w}"
POSMAP = {"qb": "QB", "rb": "RB", "wr": "WR", "te": "TE", "k": "K", "dst": "DST", "d/st": "DST", "def": "DST"}


def norm(name):
    n = name.lower().replace(".", "").replace("'", "").replace("-", " ")
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n)
    return re.sub(r"\s+", " ", n).strip()


def fetch(week=0, max_age_s=6 * 3600):
    """Return PFF projection rows for the week (0 = season). Uses cache unless stale."""
    f = SEASON_FILE if week == 0 else DATA / f"pff_projections_week{week}.json"
    if f.exists() and time.time() - f.stat().st_mtime < max_age_s:
        return json.loads(f.read_text()).get("player_projections", [])
    from bot.browser import Browser
    with Browser() as b:
        p = b.context.new_page()
        p.goto(PROJ_URL.format(w=week), wait_until="domcontentloaded")
        time.sleep(2)
        d = json.loads(p.locator("body").inner_text())
        p.close()
    rows = d.get("player_projections", [])
    if len(rows) < 50:
        raise RuntimeError(f"PFF returned only {len(rows)} rows: probably logged out on www.pff.com")
    f.write_text(json.dumps(d))
    return rows


def by_name(week=0):
    """norm(name) -> {points, auction, rank, pos, bye, team}"""
    out = {}
    for r in fetch(week):
        out[norm(r["player_name"])] = {"points": r.get("fantasy_points"), "auction": r.get("auction_value"), "rank": r.get("fantasy_points_rank"),
                                       "pos": POSMAP.get((r.get("position") or "").lower(), (r.get("position") or "").upper()),
                                       "bye": r.get("bye_week"), "team": r.get("team_name"), "games": r.get("games")}
    return out


def _stats_client():
    """Use the installed PFF skill's authenticated API adapter; no credentials in prompts."""
    directory = Path(os.environ.get("PFF_CLIENT_DIR", str(Path.home() / ".openclaw/workspace/skills/pff-scraping/scripts")))
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
    from pff_client import PFFClient
    return PFFClient(timeout=15)


def recent_stats(season, week, now=None):
    """Current-season actual stats through completed weeks only, with explicit provenance."""
    now = time.time() if now is None else now
    completed = min(18, max(0, week - 1))
    if completed == 0:
        return {"available": False, "reason": "No completed current-season weeks", "season": season}
    file = DATA / f"pff_actual_{season}_through_week{completed}.json"
    try:
        cached = json.loads(file.read_text()) if file.exists() else {}
    except (OSError, ValueError):
        cached = {}
    ttl = 6 * 3600 if cached.get("available") else 10 * 60
    if cached.get("season") == season and cached.get("through_week") == completed and 0 <= now - cached.get("fetched_at", 0) < ttl:
        return cached
    result = {"source": "PFF Premium Stats", "season": season, "weeks": list(range(1, completed + 1)),
              "through_week": completed, "fetched_at": now,
              "as_of": datetime.fromtimestamp(now, timezone.utc).isoformat(), "data_type": "actual grades and usage, not projections"}
    try:
        client = _stats_client()
        weeks = ",".join(str(w) for w in result["weeks"])
        facets = {}
        for facet in ("passing", "rushing", "receiving"):
            data = getattr(client, f"facet_{facet}")(season, weeks=weeks)
            rows = data.get(f"{facet}_summary", [])
            if not rows:
                raise RuntimeError(f"No current-season {facet} rows")
            facets[facet] = rows
        result.update(available=True, facets=facets)
    except Exception as ex:
        result.update(available=False, reason=str(ex)[:240],
                      instruction="PFF unavailable. Do not invent PFF grades or substitute older-season data.")
    DATA.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(result))
    return result


def response_context(messages, week, season, roster, explicit_player=None):
    """Only pull and expose PFF evidence when the latest question makes it relevant."""
    text = " ".join(str(m.get("content", "")) for m in messages)
    relevant = re.search(r"\bpff\b|\b(stats?|grades?|snaps?|routes?|targets?|usage|efficien\w*|rank\w*|projections?|compare|better|start|sit|bench|trade|offer|worth|evaluate|think|drop|pickup|pick up|add)\b", text, re.I)
    if not relevant:
        return None
    data = recent_stats(season, week)
    projections = reply_projections(season, week)
    meta = {"source": "PFF", "actual_stats": {k: v for k, v in data.items() if k != "facets"},
            "current_week_projections": {k: v for k, v in projections.items() if k != "rows"}}
    rows = [(facet, row) for facet, values in data.get("facets", {}).items() for row in values]
    rows += [("weekly_projection", {**r, "player": r["player_name"]}) for r in projections.get("rows", [])]
    names = {norm(row["player"]): row["player"] for _, row in rows if row.get("player")}
    # Prefer full names. A surname alone must be unambiguous (within the relevant rosters or PFF pool).
    mentioned = {n for n in names if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", norm(text))}
    if explicit_player:
        mentioned.add(norm(explicit_player))
    surnames = {}
    for n in names:
        surnames.setdefault(n.split()[-1], []).append(n)
    roster_names = {norm(p["name"]) for p in roster}
    for surname, candidates in surnames.items():
        if len(surname) < 4 or surname in {"love", "young", "brown", "white", "cook", "price"}:
            continue
        if re.search(rf"\b{re.escape(surname)}\b", norm(text)):
            local = [n for n in candidates if n in roster_names]
            choices = local if len(local) == 1 else candidates
            if len(choices) == 1:
                mentioned.add(choices[0])
    fields = {"player", "position", "team_name", "player_game_count", "attempts", "completions", "completion_percent",
              "qb_rating", "interceptions", "sacks", "yards", "ypa", "touchdowns", "targets", "receptions", "caught_percent",
              "total_touches", "rec_yards", "routes", "routes_run", "yards_per_route_run", "yards_per_reception",
              "yards_after_contact", "yards_after_contact_per_attempt", "missed_tackles_forced", "elusive_rating", "snap_counts_offense"}
    fields |= {"fantasy_points", "fantasy_points_rank", "rush_att", "rush_yds", "rush_td", "recv_targets", "recv_receptions", "recv_yds", "recv_td"}
    evidence = []
    for facet, row in rows:
        if norm(row.get("player", "")) in mentioned:
            evidence.append({"facet": facet, **{k: v for k, v in row.items() if k in fields or k.startswith("grades_")}})
    meta["players"] = evidence[:12]
    meta["available"] = bool(data.get("available") or projections.get("available"))
    meta["instruction"] = "Use a few facts only if they support this answer. Actual stats and weekly projections have separate coverage/date labels. Missing grades are unavailable, not zero. Projection access is limited coverage. Do not invent missing player data or older-season substitutes. Mention access issues only if specifically asked for unavailable PFF data; otherwise answer from the current facts you have."
    return meta


def reply_projections(season, week, now=None):
    """Read currently accessible weekly projections; partial coverage is explicit, never a full pool."""
    now = time.time() if now is None else now
    file = DATA / f"pff_reply_projections_{season}_week{week}.json"
    try:
        old = json.loads(file.read_text()) if file.exists() else {}
    except (OSError, ValueError):
        old = {}
    ttl = 3 * 3600 if old.get("available") else 10 * 60
    if old.get("season") == season and old.get("week") == week and 0 <= now-old.get("fetched_at", 0) < ttl:
        return old
    result = {"source": "PFF fantasy projections", "season": season, "week": week, "fetched_at": now,
              "data_type": "weekly full-PPR projection, not actual grades", "coverage": "Only returned players are available; do not infer coverage of the entire league."}
    try:
        from bot.browser import Browser
        with Browser() as b:
            response = b.context.request.get(PROJ_URL.format(w=week), timeout=20000)
            if response.status != 200:
                raise RuntimeError(f"PFF projections HTTP {response.status}")
            body = response.json()
        updated = datetime.fromisoformat(str(body.get("last_updated_at", "")).replace("Z", "+00:00"))
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        if not 0 <= now-updated.timestamp() < 48*3600:
            raise RuntimeError("PFF projection source timestamp is stale or invalid")
        rows = body.get("player_projections", [])
        if not rows:
            raise RuntimeError("No PFF projection rows")
        result.update(available=True, last_updated_at=updated.isoformat(), rows=rows, returned_player_count=len(rows))
    except Exception as ex:
        result.update(available=False, reason=str(ex)[:180])
    file.write_text(json.dumps(result))
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", type=int, default=0)
    a = ap.parse_args()
    rows = fetch(a.week, max_age_s=0)
    print(f"week {a.week}: {len(rows)} rows")
    for r in rows[:5]:
        print("  ", r["player_name"], r["position"], r.get("fantasy_points"), r.get("auction_value"))
