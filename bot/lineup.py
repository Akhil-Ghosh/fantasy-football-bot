"""Lineup optimizer: pick the best legal starting lineup from projections and injury status, then apply it via the ESPN API.

Usage: python -m bot.lineup [--week N] [--dry-run] [--reason "pre-kickoff"]
"""
import argparse, itertools, json, os, sys, time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from bot.espn import ESPNWrites, SLOT  # noqa: E402
from bot.injuries import capacities, enrich, redraft

STARTING = [("QB", 0), ("RB", 2), ("RB", 2), ("WR", 4), ("WR", 4), ("TE", 6), ("FLEX", 23), ("DST", 16), ("K", 17)]
FLEX_POS = {"RB", "WR", "TE"}
BENCH, IR = 20, 21
OUT_STATUSES = {"OUT", "INJURY_RESERVE", "SUSPENSION", "DOUBTFUL"}
LOG = ROOT / "logs" / "actions.jsonl"


def journal(**kw):
    kw["t"] = datetime.now().isoformat(timespec="seconds")
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "a") as f:
        f.write(json.dumps(kw, default=str) + "\n")


_PFF_WEEK = {}


def pff_week_points(name, week):
    """PFF weekly projection by player name (cached per process); None if unavailable."""
    global _PFF_WEEK
    if week not in _PFF_WEEK:
        try:
            from bot.pff import by_name
            _PFF_WEEK[week] = by_name(week)
        except Exception:
            _PFF_WEEK[week] = {}
    from bot.pff import norm
    r = _PFF_WEEK[week].get(norm(name))
    return r["points"] if r else None


def score(p, week=None):
    """Expected points this week: average of ESPN and PFF projections when both exist; out players 0, questionable haircut."""
    proj = p.get("proj") or 0.0
    pf = pff_week_points(p["name"], week) if week else None
    if pf is not None and proj:
        proj = 0.5 * proj + 0.5 * pf
    elif pf is not None:
        proj = pf
    inj = (p.get("injury") or "ACTIVE").upper()
    if inj in OUT_STATUSES:
        return 0.0
    if inj == "QUESTIONABLE":
        return proj * 0.85
    return proj


def best_lineup(roster, week=None, ir_slots=0):
    """Preserve locks, use legal IR spaces, then choose healthy starters and bench."""
    sc = lambda p: score(p, week)
    locked_ir = [p for p in roster if p.get("locked") and p["slot"] == IR]
    candidates = [p for p in roster if not p.get("locked") and IR in (p.get("eligible") or [])
                  and p.get("injury") in {"OUT", "INJURY_RESERVE"} and not p.get("season_ending")]
    candidates.sort(key=lambda p: (p["slot"] != IR, -(p.get("proj_season") or 0)))
    ir_ids = {p["id"] for p in locked_ir + candidates[:max(0, ir_slots-len(locked_ir))]}
    pool = [p for p in roster if p["id"] not in ir_ids and not p.get("locked")]
    locked = [p for p in roster if p.get("locked") and p["id"] not in ir_ids]
    assign = {pid: IR for pid in ir_ids}
    used = set()
    # locked players keep their slots and consume them
    taken_slots = {}
    for p in locked:
        assign[p["id"]] = p["slot"]
        taken_slots[p["slot"]] = taken_slots.get(p["slot"], 0) + 1
    def slot_free(slot_id, needed):
        return taken_slots.get(slot_id, 0) < needed
    counts = {}
    for pos, sid in STARTING:
        counts[sid] = counts.get(sid, 0) + 1
    # fixed positions first
    for pos, sid in STARTING:
        if pos == "FLEX":
            continue
        if not slot_free(sid, counts[sid]):
            continue
        cands = sorted([p for p in pool if p["id"] not in used and p["pos"] == pos and p.get("injury") not in OUT_STATUSES], key=sc, reverse=True)
        if cands:
            best = cands[0]
            assign[best["id"]] = sid; used.add(best["id"]); taken_slots[sid] = taken_slots.get(sid, 0) + 1
    # flex
    if slot_free(23, 1):
        cands = sorted([p for p in pool if p["id"] not in used and p["pos"] in FLEX_POS and p.get("injury") not in OUT_STATUSES], key=sc, reverse=True)
        if cands:
            best = cands[0]
            assign[best["id"]] = 23; used.add(best["id"]); taken_slots[23] = 1
    for p in pool:
        if p["id"] not in used and p["id"] not in assign:
            assign[p["id"]] = BENCH
    return assign


def plan_moves(roster, assign):
    """ESPN needs swaps expressed as slot moves. Compute (playerId, from, to) list; swaps happen pairwise."""
    moves = []
    for p in roster:
        if p["id"] in assign and assign[p["id"]] != p["slot"]:
            moves.append((p["id"], p["slot"], assign[p["id"]]))
    return moves


def activation_drops(roster, assign, active_cap, settings, ranks, pending_ids):
    """Free only necessary spots for healthy IR returns, using conservative redraft rails."""
    returning = [p for p in roster if p['slot'] == IR and assign.get(p['id'], IR) != IR]
    needed = sum(assign.get(p['id'], p['slot']) != IR for p in roster) - active_cap
    if needed <= 0:
        return []
    if not returning or not redraft(settings) or any(p['id'] in pending_ids for p in returning):
        raise RuntimeError('IR activation blocked: no safe automatic roster opening')
    # Only clearly lower-value bench depth, never a starter, lock, pending player or top-40 asset.
    floor = min((p.get('proj_season') or 0) for p in returning)
    candidates = sorted([p for p in roster if p['slot'] == BENCH and not p.get('locked')
                         and p.get('droppable') is True and p['id'] not in pending_ids
                         and ranks.get(p['id'], 1) > 40 and p.get('proj_season') is not None
                         and p['proj_season'] < floor and assign.get(p['id']) == BENCH],
                        key=lambda p: (p['proj_season'], p.get('proj') or 0, p['id']))
    if len(candidates) < needed:
        raise RuntimeError('IR activation blocked: insufficient safe bench drops; manual review required')
    return candidates[:needed]


def verified_roster(e, week, predicate, description, attempts=4):
    """Allow bounded ESPN read propagation; never resubmit a write while verifying it."""
    for attempt in range(attempts):
        roster = e.my_roster(scoring_period=week, fresh=True)
        if roster and predicate({p['id']: p for p in roster}):
            return roster
        if attempt + 1 < attempts:
            time.sleep(attempt + 1)
    raise RuntimeError(f'{description} not reflected after {attempts} fresh ESPN roster reads; no write was retried')


def run(week=None, dry=False, reason="scheduled"):
    e = ESPNWrites()
    L = e.league(views=("mStatus", "mSettings"))
    week = week or max(1, L["status"].get("currentMatchupPeriod", 1))
    roster = enrich(e.my_roster(scoring_period=week, fresh=True), e.season)
    if not roster:
        print("empty roster"); return
    active_cap, ir_cap = capacities(L["settings"])
    assign = best_lineup(roster, week, ir_slots=ir_cap)
    if sum(assign.get(p["id"], p["slot"]) != IR for p in roster) > active_cap:
        pending_ids = {item.get('playerId') for tx in e.pending() for item in tx.get('items', [])}
        drops = activation_drops(roster, assign, active_cap, L['settings'], e.season_ranks(), pending_ids)
        for p in drops:
            print(f"{'[dry] would drop' if dry else 'Dropping'} {p['name']} to activate returning IR player")
            if not dry:
                e.drop(p['id'], week)
                journal(action='ir_activation_drop', week=week, drop=p['name'], player_id=p['id'], ok=True, reason=reason)
            roster = [other for other in roster if other['id'] != p['id']]
        if not dry:
            dropped = {d['id'] for d in drops}
            retained = {p['id'] for p in roster}
            roster = enrich(verified_roster(e, week,
                            lambda rows: not dropped.intersection(rows) and retained.issubset(rows),
                            'IR activation drop'), e.season)
        assign = best_lineup(roster, week, ir_slots=ir_cap)
        if sum(assign.get(p['id'], p['slot']) != IR for p in roster) > active_cap:
            raise RuntimeError('IR activation still exceeds active capacity after cleanup')
    moves = plan_moves(roster, assign)
    starters = [p for p in roster if assign.get(p["id"], p["slot"]) not in (BENCH, IR)]
    print(f"week {week} ({reason}): {len(moves)} moves")
    for pid, a, b in moves:
        p = next(x for x in roster if x["id"] == pid)
        print(f"  {p['name']:24} {p['pos']:3} {a:>2} -> {b:<2} proj={p.get('proj')} inj={p.get('injury')}")
    if dry or not moves:
        return moves
    try:
        r = e.set_lineup(moves, week)
        expected = {pid: to for pid, _, to in moves}
        verified_roster(e, week, lambda rows: all(pid in rows and rows[pid]['slot'] == slot
                         for pid, slot in expected.items()), 'Lineup transaction')
        journal(action="lineup", week=week, reason=reason, moves=moves, ok=True)
        print("applied:", str(r)[:200])
    except Exception as ex:
        journal(action="lineup", week=week, reason=reason, moves=moves, ok=False, error=str(ex)[:400])
        print("FAILED:", str(ex)[:400])
        # Never split atomic swaps into illegal or partially applied one-player moves.
        raise
    return moves


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", type=int)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--reason", default="manual")
    a = ap.parse_args()
    run(a.week, a.dry_run, a.reason)
