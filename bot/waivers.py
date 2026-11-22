"""Evidence-based injury cleanup and bounded add/drop decisions."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from bot.espn import ESPNWrites, TEAM_ID
from bot.injuries import capacities, enrich, redraft
from bot.llm import chat_json, HEAVY

ACTIONS = ROOT / "logs" / "actions.jsonl"
UNDROPPABLE_RANK = 40


def journal(**kw):
    kw["t"] = datetime.now().isoformat(timespec="seconds")
    with ACTIONS.open("a") as f:
        f.write(json.dumps(kw, default=str) + "\n")


def cleanup_candidates(roster, settings):
    if not redraft(settings):
        return []
    return [p for p in roster if p.get("season_ending") and p.get("injury") in {"OUT", "INJURY_RESERVE"}
            and not p.get("locked") and p.get("droppable") is True]


def refresh_lineup(reason):
    # A replacement kicker/QB must actually be started after the add resolves.
    from bot import lineup
    return lineup.run(reason=f"after roster maintenance: {reason}")


def decide(week, roster, fas, reason, active_cap=16, ir_cap=1, ranks=None):
    ranks = ranks or {}
    ctx = {
        "week": week, "reason": reason,
        "roster": [{k: p.get(k) for k in ("name", "pos", "slot_name", "injury", "proj", "proj_season", "season_ending", "injury_report", "injury_source", "locked", "droppable")}
                   | {"protected_top40": ranks.get(p["id"], 1) <= UNDROPPABLE_RANK} for p in roster],
        "capacity": {"active_limit": active_cap, "active_used": sum(p["slot"] != 21 for p in roster),
                     "ir_limit": ir_cap, "ir_used": sum(p["slot"] == 21 for p in roster)},
        "free_agents": [{k: f.get(k) for k in ("name", "pos", "status", "injury", "pct_owned", "proj_season", "proj_week", "season_ending", "injury_report")}
                        for f in fas[:45] if not f.get("season_ending")],
        "rules": "10-team full PPR. Traditional waivers, no FAAB. Use actual capacity counts. An injury tag does NOT mean a fantasy IR slot is occupied. "
                 "Confirmed season-ending players have zero current-season value; do not add them. Temporary injuries may be stashes. "
                 "Only add a clear rest-of-season upgrade or address a starting hole. Never drop protected_top40 players, locked players, or droppable=false players. "
                 "At most 2 additions. Null drop is allowed only when an actual active slot is free. Empty moves is fine.",
    }
    return chat_json([
        {"role": "system", "content": 'Manage an ESPN roster. Reply ONLY JSON: {"moves": [{"add": name, "drop": name or null, "why": short}], "note": short}.'},
        {"role": "user", "content": json.dumps(ctx)}], model=HEAVY, max_tokens=1000, timeout=90)


def run(dry=False, reason="scheduled"):
    e = ESPNWrites()
    league = e.league(views=("mStatus", "mSettings"))
    week = max(1, league["status"].get("currentMatchupPeriod", 1))
    settings = league["settings"]
    active_cap, ir_cap = capacities(settings)
    roster = enrich(e.my_roster(scoring_period=week), e.season)
    if not roster:
        return []
    # ESPN refuses ANY acquisition while a healthy player remains on IR.
    if any(p['slot'] == 21 and p.get('injury') not in ('OUT', 'INJURY_RESERVE') for p in roster):
        from bot import lineup
        if dry:
            lineup.run(week=week, dry=True, reason='IR legality before waiver review')
            print('[dry] IR maintenance required first; deferring acquisitions until roster is re-read')
            return []
        lineup.run(week=week, reason='IR legality before waiver review')
        roster = enrich(e.my_roster(scoring_period=week), e.season)
        if any(p['slot'] == 21 and p.get('injury') not in ('OUT', 'INJURY_RESERVE') for p in roster):
            raise RuntimeError('Waiver review blocked: ineligible player still occupies IR')
    pending = [tx for tx in e.pending() if tx.get("teamId") == TEAM_ID]
    pending_ids = {item.get("playerId") for tx in pending for item in tx.get("items", [])}
    done, failures = [], []
    for p in cleanup_candidates(roster, settings):
        if p["id"] in pending_ids:
            print("defer injury cleanup: player involved in pending transaction", p["name"])
            continue
        move = {"drop": p["name"], "add": None, "why": "ESPN athlete report confirms season-ending injury in a redraft league"}
        if dry:
            print("[dry] would", move)
        else:
            try:
                e.drop(p["id"], week)
                journal(action="injury_drop", player_id=p["id"], week=week, drop=p["name"], source=p.get("injury_source"),
                        injury_report=p.get("injury_report"), ok=True, reason=reason)
            except Exception as ex:
                journal(action="injury_drop", week=week, drop=p["name"], ok=False, error=str(ex)[:400], reason=reason)
                failures.append(str(ex))
                continue
        done.append(move)
        roster = [other for other in roster if other["id"] != p["id"]]
    if failures:
        raise RuntimeError("Injury cleanup failed: " + "; ".join(failures))

    # Do not double-spend an open roster slot or a player committed to a pending claim.
    if any(item.get("type") == "ADD" for tx in pending for item in tx.get("items", [])):
        print("defer new claims until existing pending claims resolve")
        if done and not dry:
            refresh_lineup(reason)
        return done

    fas = enrich(e.free_agents(limit=60, scoring_period=week), e.season)
    fas = [f for f in fas if not f.get("season_ending")]
    ranks = e.season_ranks()
    decision = decide(week, roster, fas, reason, active_cap, ir_cap, ranks)
    print("decision:", json.dumps(decision)[:1000])
    reserved_drops = set()
    for move in (decision.get("moves") or [])[:2]:
        add = next((p for p in fas if p["name"].lower() == str(move.get("add") or "").lower()), None)
        drop = next((p for p in roster if p["name"].lower() == str(move.get("drop") or "").lower()), None) if move.get("drop") else None
        if not add or (move.get("drop") and not drop):
            raise RuntimeError("Waiver model returned an unresolved player name")
        if drop and (drop.get("locked") or drop.get("droppable") is not True or drop["id"] in reserved_drops):
            raise RuntimeError(f"Illegal or duplicate drop proposed: {drop['name']}")
        if drop and ranks.get(drop["id"], 1) <= UNDROPPABLE_RANK:
            raise RuntimeError(f"Protected top-40 drop proposed: {drop['name']}")
        active_used = sum(p["slot"] != 21 for p in roster)
        if active_used + 1 - int(drop is not None and drop["slot"] != 21) > active_cap:
            raise RuntimeError("Proposed add exceeds actual active roster capacity")
        if dry:
            print("[dry] would", move)
        else:
            try:
                waiver = add["status"] == "WAIVERS"
                response = e.add_drop(add["id"], drop["id"] if drop else None, scoring_period=week, waiver=waiver)
                journal(action="waiver_claim" if waiver else "add_drop", week=week, add=add["name"],
                        drop=drop["name"] if drop else None, why=move.get("why"), ok=True,
                        pending=response.get("isPending", waiver), reason=reason)
            except Exception as ex:
                journal(action="add_drop", week=week, add=add["name"], drop=drop["name"] if drop else None,
                        ok=False, error=str(ex)[:400], reason=reason)
                failures.append(str(ex))
                continue
        done.append(move)
        if drop:
            reserved_drops.add(drop["id"])
        roster = [p for p in roster if not drop or p["id"] != drop["id"]]
        roster.append({**add, "slot": 20})
        fas = [p for p in fas if p["id"] != add["id"]]
    if done and not dry:
        refresh_lineup(reason)
    if failures:
        raise RuntimeError(f"{len(failures)} roster transaction(s) failed; {len(done)} completed: " + "; ".join(failures))
    return done


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--reason", default="manual")
    args = parser.parse_args()
    run(args.dry_run, args.reason)
