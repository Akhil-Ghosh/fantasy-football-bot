"""Auction dollar values for the KMI League from projections (VOR-based), with room calibration.

League: 10 teams, $200, starters QB1 RB2 WR2 TE1 FLEX1(RB/WR/TE) K1 DST1, bench 7, IR 1.
"""
import json, math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEAMS = 10
BUDGET = 200
ROSTER = 16  # non-IR spots
STARTERS = {"QB": 1, "RB": 2, "WR": 2, "TE": 1, "K": 1, "DST": 1}
FLEX = 1
# how many bench-ish players at each position are "worth" money in this room
REPLACEMENT_DEPTH = {"QB": 12, "RB": 34, "WR": 36, "TE": 12, "K": 10, "DST": 10}


def load_players():
    """ESPN pool with PFF projections/auction values blended in (data/pff_projections_season.json)."""
    players = json.load(open(ROOT / "data" / "espn_players.json"))
    try:
        import sys
        sys.path.insert(0, str(ROOT))
        from bot.pff import by_name, norm
        pff = by_name(0)
    except Exception as ex:  # PFF optional
        print("PFF unavailable:", ex)
        pff = {}
    hit = 0
    for p in players:
        r = pff.get(norm(p["name"]))
        p["pff_points"] = r["points"] if r else None
        p["pff_auction"] = r["auction"] if r else None
        if r and r.get("points") and p.get("proj_2026"):
            hit += 1
            p["espn_proj"] = p["proj_2026"]
            p["proj_2026"] = 0.5 * p["proj_2026"] + 0.5 * r["points"]
    if pff:
        print(f"PFF blended for {hit} players")
    return players


def compute_values(players, blend_aav=0.35, inflation=1.0):
    """Return list of dicts with dollar values. Uses ESPN projections for VOR, blends with ESPN AAV."""
    by_pos = {}
    for p in players:
        if p.get("proj_2026") is None or p["pos"] not in REPLACEMENT_DEPTH:
            continue
        by_pos.setdefault(p["pos"], []).append(p)
    for pos in by_pos:
        by_pos[pos].sort(key=lambda x: -x["proj_2026"])
    # replacement level = projection of the Nth player at position
    repl = {}
    for pos, lst in by_pos.items():
        n = REPLACEMENT_DEPTH[pos]
        repl[pos] = lst[min(n, len(lst)) - 1]["proj_2026"]
    # flex: top RB/WR/TE beyond starters compete for the flex; handled implicitly by depth
    rows = []
    for pos, lst in by_pos.items():
        for p in lst:
            vor = max(0.0, p["proj_2026"] - repl[pos])
            rows.append({**p, "vor": vor})
    # dollars available above $1 floor
    total_vor = sum(r["vor"] for r in rows)
    dollars = TEAMS * BUDGET - TEAMS * ROSTER  # each roster spot costs at least $1
    for r in rows:
        r["vor_value"] = 1 + dollars * r["vor"] / total_vor if total_vor else 1
        # K/DST: cap at $2 per our rails
        if r["pos"] in ("K", "DST"):
            r["vor_value"] = min(r["vor_value"], 2)
        aav = r.get("aav") or 0
        pa = r.get("pff_auction") or 0
        market = (aav + pa) / 2 if (aav and pa) else (aav or pa)
        r["value"] = round(((1 - blend_aav) * r["vor_value"] + blend_aav * market) * inflation) if market else round(r["vor_value"] * inflation)
        r["value"] = max(1, r["value"])
    rows.sort(key=lambda r: -r["value"])
    return rows


if __name__ == "__main__":
    rows = compute_values(load_players())
    from collections import Counter
    print("total value:", sum(r["value"] for r in rows), "| target:", TEAMS * BUDGET)
    for r in rows[:60]:
        print(f'{r["name"]:24} {r["pos"]:3} proj={r["proj_2026"]:6.1f} vor={r["vor"]:6.1f} vorval={r["vor_value"]:5.1f} aav={r.get("aav")} espn={r.get("espn_auction")} -> ${r["value"]}')
    print("by pos $:", Counter({pos: sum(r["value"] for r in rows if r["pos"]==pos) for pos in REPLACEMENT_DEPTH}))
