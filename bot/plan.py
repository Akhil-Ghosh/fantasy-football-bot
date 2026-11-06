"""Build the draft plan: calibrated dollar values, tiers, targets, budget shape. Writes data/draft_plan.json and DRAFT_PLAN.md."""
import json, collections
from pathlib import Path
from bot.values import compute_values, load_players, TEAMS, BUDGET, ROSTER

ROOT = Path(__file__).resolve().parent.parent
PRO = {int(k): v for k, v in json.load(open(ROOT / "data" / "pro_teams.json")).items()}
BYES = {int(k): v for k, v in json.load(open(ROOT / "data" / "bye_weeks.json")).items()}

# Room calibration from 2024 (10-team) + 2025 history: multiplier by value rank band.
# The room pays a premium for the elite tier and is fair from ~rank 8 down.
ROOM_PREMIUM = [(6, 1.12), (12, 1.05), (30, 1.00), (60, 1.00), (10_000, 0.95)]


def room_price(rank, fair):
    for upto, mult in ROOM_PREMIUM:
        if rank < upto:
            return max(1, round(fair * mult))
    return fair


def build():
    rows = compute_values(load_players())
    # normalise fair values to exactly the league's money
    # only ROSTER*TEAMS players get bought: normalise the money over the top-160 by value
    top = sorted((r["value"] for r in rows), reverse=True)[:TEAMS * ROSTER]
    scale = (TEAMS * BUDGET) / sum(top)
    for r in rows:
        r["fair"] = max(1, round(r["value"] * scale))
    rows.sort(key=lambda r: (-r["fair"], -r["proj_2026"]))
    for i, r in enumerate(rows):
        r["rank"] = i + 1
        r["expect"] = room_price(i, r["fair"])          # what this room will likely pay
        r["max_bid"] = max(1, round(r["fair"] * 1.08)) if r["pos"] not in ("K", "DST") else min(r["fair"], 2)  # our ceiling before inflation adj
        r["team_abbrev"] = PRO.get(r["team"], "?")
        r["bye"] = BYES.get(r["team"])
    # tiers per position by projection gaps
    tiers = {}
    for pos in ("QB", "RB", "WR", "TE"):
        lst = [r for r in rows if r["pos"] == pos][:40]
        tier, out = 1, []
        for i, r in enumerate(lst):
            if i and (lst[i-1]["proj_2026"] - r["proj_2026"] > (14 if pos != "QB" else 18) or (i in (3, 8, 15, 24))):
                tier += 1
            r["tier"] = tier
            out.append(r["name"])
        tiers[pos] = collections.OrderedDict()
        for r in lst:
            tiers[pos].setdefault(r["tier"], []).append(f'{r["name"]} ${r["fair"]}')
    plan = {
        "league": {"teams": TEAMS, "budget": BUDGET, "roster": ROSTER, "starters": "QB,RB,RB,WR,WR,TE,FLEX,DST,K + 7 bench + 1 IR", "scoring": "full PPR, 4pt pass TD, -2 INT/FUM"},
        "budget_shape": {
            "core_3": {"target": 130, "note": "three players from fair-value ranks 5-25; each $35-55. Prefer RB/WR studs; one may be an elite TE (McBride/Bowers) if under $32."},
            "mid_4": {"target": 48, "note": "four players in the $8-16 band: high-floor WR3/RB3, QB (Maye/Hurts/Daniels tier at <=$14), second TE only if <=$3."},
            "fill_9": {"target": 22, "note": "nine roster spots at $1-4: upside RBs (handcuffs to studs the room bought), rookie WRs, K and DST at $1-2 in the final 15 nominations."},
        },
        "rails": {"max_single_bid": 80, "reserve_per_open_slot": 1, "k_dst_cap": 2, "qb_cap": 22, "te_cap_non_elite": 8},
        "values": [{k: r.get(k) for k in ("rank", "id", "name", "pos", "team_abbrev", "bye", "proj_2026", "pts_2025", "aav", "espn_auction", "adp", "fair", "expect", "max_bid", "injury", "tier")} for r in rows],
        "tiers": tiers,
    }
    json.dump(plan, open(ROOT / "data" / "draft_plan.json", "w"), indent=1)
    return plan, rows


def write_md(plan, rows):
    mp = json.load(open(ROOT / "data" / "manager_profiles.json"))
    L = []
    L.append("# AUTOBOTS Draft Plan - KMI League 2026 Auction (Fri Sep 4, 10:00 CDT)\n")
    L.append("**Format**: 10 teams, $200, 16 roster spots (QB RB RB WR WR TE FLEX DST K + 7 bench) + IR. Full PPR, 4-pt pass TD. 8 of 10 make playoffs, so ceiling beats floor: the regular season is a formality, the roster must win three weeks in December.\n")
    L.append("## Room read (from 2024 and 2025 auctions)\n")
    L.append("- Top-6 players go for 15-25% over fair value ($80-82 for the #1 RB, $60-70 for #3-6). From rank 8 down the room pays roughly fair value; $1 players are 33% of the pool.")
    L.append("- WR spend runs 42-48% of all dollars, RB 37-38%. Elite TE gets paid (Bowers $46, McBride $41, LaPorta $32). QB was cheap in 2024 ($130 total) but 2025 saw Lamar $70, Allen $56, Hurts $52.")
    L.append("- Stars-and-scrubs is common (Doug: three $56-59 players then $7 max; Luai: $71+$69). It won in 2024 (Doug) and cratered in 2025 (Doug 2-10, Luai 8-5).")
    L.append("- The champions: 2024 Doug ($65 Hill, $35 MHJ, $29 Henry), 2025 Vince ($52 Hurts, $44 London, $28 JSN, $24 Kittle). Balanced 4-stud builds finished top 3 both years (Akhil, Vincent).\n")
    L.append("## Strategy\n")
    L.append("1. **Do not chase the top 6.** Let the room pay $75+ for Gibbs, Bijan, CMC, Chase, Nacua, JSN. Bid to fair value plus 8% and stop. If one falls to fair value (a cold room early), take him: that is the only time elite money is good money.")
    L.append("2. **Buy the rank 7-25 band hard.** Taylor, St. Brown, Achane, Cook, Jefferson, Lamb, Henry, Barkley, Jeanty, Chase Brown, Love, Walker, Hampton, Hall, London. Target three of these at $35-55 for about $130 total. This is where the room's prices match value.")
    L.append("3. **Nominate the room's money away.** Early nominations: elite players I don't want (Bijan, CMC, Chase) and the players Doug and Joe overpaid last year (Doug: Nacua/Lamb/Jeanty; Joe: A.J. Brown/Chase Brown/Hampton). Nominate top QBs (Allen, Lamar) and Bowers early so QB/TE money leaves the room.")
    L.append("4. **QB late and cheap.** Cap $22 on Allen-tier, target Maye/Hurts/Daniels/Mayfield at $8-14, or a $3-5 QB2 platoon. Never two QBs over $5.")
    L.append("5. **TE**: McBride or Bowers only at $32 or less (value $30). Otherwise Loveland/Warren at $10-16, or punt to a $2 tier.")
    L.append("6. **Endgame**: reserve exactly $1 per open slot. With 9 spots left and $22, that is $13 of real bullets for two upside RBs. K and DST at $1 in the last 15 nominations; never above $2.")
    L.append("7. **Inflation tracking**: after every sale recompute remaining money vs remaining fair value. If the room is 10% hot, my max bids drop; if cold, raise them. The engine does this automatically.\n")
    L.append("## Budget shape\n")
    for k, v in plan["budget_shape"].items():
        L.append(f"- **{k}** (${v['target']}): {v['note']}")
    L.append("\n## Rails (hard-coded in the engine)\n")
    for k, v in plan["rails"].items():
        L.append(f"- {k}: {v}")
    L.append("\n## Manager profiles\n")
    for owner, seasons in mp.items():
        s = "; ".join(f"{yr}: #{d['final_rank']} ({d['record'].get('wins')}-{d['record'].get('losses')}), top buys {[(b,n) for b,n,_ in d['top_buys'][:3]]}" for yr, d in seasons.items())
        L.append(f"- **{owner}**: {s}")
    L.append("\n## Value board (fair = our value, expect = what this room pays, max = our ceiling before inflation)\n")
    L.append("| # | Player | Pos | Tm | Bye | Proj | AAV | Fair | Expect | Max | Inj |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows[:220]:
        L.append(f"| {r['rank']} | {r['name']} | {r['pos']} | {r['team_abbrev']} | {r['bye']} | {r['proj_2026']:.0f} | {r.get('aav') or ''} | ${r['fair']} | ${r['expect']} | ${r['max_bid']} | {'' if r['injury']=='ACTIVE' else r['injury']} |")
    L.append("\n## Tiers\n")
    for pos, tiers in plan["tiers"].items():
        L.append(f"**{pos}**")
        for t, names in tiers.items():
            L.append(f"- T{t}: {', '.join(names)}")
        L.append("")
    (ROOT / "DRAFT_PLAN.md").write_text("\n".join(L))


if __name__ == "__main__":
    plan, rows = build()
    write_md(plan, rows)
    print("fair total:", sum(r["fair"] for r in rows), "| expect total:", sum(r["expect"] for r in rows))
    for r in rows[:40]:
        print(f'{r["rank"]:3} {r["name"]:24} {r["pos"]:3} {r["team_abbrev"]:4} bye{r["bye"]:>3} proj={r["proj_2026"]:6.1f} fair=${r["fair"]:<3} expect=${r["expect"]:<3} max=${r["max_bid"]}')
