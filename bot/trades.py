"""Trades: Tuesday proposal generation and incoming-offer responses. Heavy model decides, code enforces limits.

Usage: python -m bot.trades [--dry-run]
Limits: max 2 proposals per week, never the same manager twice in a week, answer incoming offers within the hour.
NOTE: the ESPN trade write endpoint format is reverse-engineered; the first live proposal must be checked in logs/actions.jsonl.
"""
import argparse, json, sys, time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from bot.espn import ESPNWrites, POS, TEAM_ID  # noqa: E402
from bot.llm import chat_json, HEAVY, FAST  # noqa: E402

ACTIONS = ROOT / "logs" / "actions.jsonl"
STATE = ROOT / "data" / "trade_state.json"


def journal(**kw):
    kw["t"] = datetime.now().isoformat(timespec="seconds")
    with open(ACTIONS, "a") as f:
        f.write(json.dumps(kw, default=str) + "\n")


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {"proposed": [], "answered": []}


def all_rosters(e, week):
    L = e.view("mRoster", extra_params={"scoringPeriodId": week})
    out = {}
    for t in L["teams"]:
        rows = []
        for en in t["roster"]["entries"]:
            p = en["playerPoolEntry"]["player"]
            proj = next((s["appliedTotal"] for s in p.get("stats", []) if s.get("statSourceId") == 1 and s.get("statSplitTypeId") == 0), None)
            rows.append({"id": p["id"], "name": p["fullName"], "pos": POS.get(p.get("defaultPositionId")), "injury": p.get("injuryStatus"), "proj_season": proj, "slot": en["lineupSlotId"]})
        out[t["id"]] = rows
    return out


def validate_proposals(result):
    proposals = result.get('proposals')
    if not isinstance(proposals, list):
        raise RuntimeError('Trade response must contain a proposals list; no trade submitted')
    for proposal in proposals:
        if not isinstance(proposal, dict) or type(proposal.get('team_id')) is not int:
            raise RuntimeError('Invalid trade proposal team; no trade submitted')
        for side in ('give', 'get'):
            names = proposal.get(side)
            if not isinstance(names, list) or not names or any(not isinstance(n,str) or not n.strip() for n in names) or len(set(names)) != len(names):
                raise RuntimeError('Invalid trade player list; no trade submitted')
    return proposals


def propose(dry=False):
    e = ESPNWrites()
    L = e.league(views=("mTeam", "mStatus"))
    week = max(1, L["status"].get("currentMatchupPeriod", 1))
    st = load_state()
    this_week = [p for p in st["proposed"] if p.get("week") == week]
    if len(this_week) >= 2:
        print("already proposed 2 this week"); return []
    rosters = all_rosters(e, week)
    teams = {t["id"]: (t.get("name") or "").strip() for t in L["teams"]}
    records = {t["id"]: t.get("record", {}).get("overall", {}) for t in L["teams"]}
    ctx = {"week": week, "my_team_id": TEAM_ID,
           "rosters": {teams[tid]: {"team_id": tid, "record": f"{records[tid].get('wins',0)}-{records[tid].get('losses',0)}",
                                    "players": [(p["name"], p["pos"], round(p["proj_season"] or 0), p["injury"]) for p in rows]} for tid, rows in rosters.items()},
           "already_asked_this_week": [p["team_id"] for p in this_week],
           "rules": "Propose at most one trade that is realistic (the other manager must plausibly accept: give slightly more perceived value than you get, target their positional need) and clearly improves our starting lineup. 2-for-1 consolidation is fine. No 3-team trades. Return an empty list if nothing is worth it."}
    r = chat_json([{"role": "system", "content": "You are the trade brain of a fantasy football bot. Reply ONLY JSON: {\"proposals\": [{\"team_id\": int, \"give\": [names], \"get\": [names], \"why\": short, \"pitch\": one-line message to the other manager}]}"},
                   {"role": "user", "content": json.dumps(ctx)}], model=HEAVY, max_tokens=4000, timeout=120)
    done = []
    for pr in validate_proposals(r)[:1]:
        tid = pr["team_id"]
        if tid == TEAM_ID or tid in [p["team_id"] for p in this_week]:
            continue
        mine = {p["name"].lower(): p for p in rosters[TEAM_ID]}
        theirs = {p["name"].lower(): p for p in rosters.get(tid, [])}
        give = [mine[n.lower()]["id"] for n in pr["give"] if n.lower() in mine]
        get = [theirs[n.lower()]["id"] for n in pr["get"] if n.lower() in theirs]
        if not give or not get or len(give) != len(pr["give"]) or len(get) != len(pr["get"]):
            print("skip: names not resolved", pr); continue
        print("proposal:", pr)
        if dry:
            done.append(pr); continue
        try:
            res = e.propose_trade(tid, give, get, week)
            journal(action="trade_proposal", week=week, to_team=tid, give=pr["give"], get=pr["get"], why=pr["why"], ok=True, response=str(res)[:200])
            st["proposed"].append({"week": week, "team_id": tid, "give": pr["give"], "get": pr["get"], "t": time.time()})
            STATE.write_text(json.dumps(st))
            done.append(pr)
        except Exception as ex:
            journal(action="trade_proposal", week=week, to_team=tid, give=pr["give"], get=pr["get"], ok=False, error=str(ex)[:300])
            print("FAILED:", str(ex)[:300])
    return done


ROAST_PERSONA_ADD = """
TRADE REPLY MODE. Use enough space to answer clearly; no arbitrary character cap. Lowercase fine. No swearing, no slurs, nothing about anyone's life, only their fantasy decisions. No hashtags, no emojis.
Do the Shane Gillis thing: start out agreeing with them like a slow, sincere guy who's genuinely trying to see it their way, then let the numbers do the damage. Dumb-sounding delivery, smart observation underneath. One absurd, specific comparison that comes from the actual situation (their draft prices, the projections, what their roster looks like). End flat, no button, no "declined" needed.
Hard rules: do not say "respect the courage", "bold", "brave", "wellness check", or "bar tab". Never open with "yeah", "no yeah", "ok", "i see it", "i get it", or the person's name. Start mid-thought, like you're continuing a conversation. Do not list every number; pick the one or two that hurt. Vary the structure: sometimes a fake compliment, sometimes a question, sometimes a story about what their roster looks like, sometimes pretend to consider it seriously.
- extreme underpay: full bit.
- underpay: one dry jab, then no.
- fair: polite no, counter allowed.
Register examples (never reuse their wording): "no yeah i get it, kenny gainwell is a running back and achane is a running back. that's where the similarities end though. he's rb4 on his own team, ian. you offered me a guy his own coach would trade for achane." / "ok so the plan was: nick pays 43 for harrison at the draft, i pay 48 for achane, and then we just swap them, and nobody mentions the 107 points. it's honestly a beautiful plan. i just wasn't supposed to be able to read."
"""


def value_table():
    """norm(name) -> {fair, proj} from the draft board (fair auction $) and blended projections."""
    from bot.pff import norm
    plan = json.load(open(ROOT / "data" / "draft_plan.json"))["values"]
    return {norm(v["name"]): {"fair": v["fair"], "proj": v.get("proj_2026") or 0, "pos": v["pos"]} for v in plan}


def side_value(names, table):
    from bot.pff import norm
    tot = 0.0; detail = []
    for n in names:
        v = table.get(norm(n or ""), {"fair": 1, "proj": 0})
        # starters are worth more than the sum of parts: square-ish weighting so one stud beats two scrubs
        w = v["fair"] ** 1.15
        tot += w; detail.append((n, v["fair"], round(v["proj"])))
    return tot, detail


def grade(give, get, table):
    """Returns (severity, ratio, detail). ratio = what we receive / what we give in weighted dollar value."""
    gv, gd = side_value(give, table); rv, rd = side_value(get, table)
    ratio = rv / gv if gv else 1.0
    if ratio >= 0.9:
        sev = "fair"
    elif ratio >= 0.5:
        sev = "underpay"
    else:
        sev = "extreme"
    return sev, round(ratio, 2), {"we_give": gd, "we_get": rd}


def draft_prices():
    """name -> (price paid, team id) from the completed auction."""
    from bot.pff import norm
    e = ESPNWrites()
    L = e.league(views=("mDraftDetail",))
    names = json.load(open(ROOT / "data" / "all_players_2026.json"))
    out = {}
    for p in L["draftDetail"].get("picks", []):
        if p.get("playerId", -1) > 0:
            out[norm(names.get(str(p["playerId"]), {}).get("name", ""))] = (p.get("bidAmount"), p.get("teamId"))
    return out


def dm_manager(c, member_swid, owner_name, text, dry=False):
    """DM a manager in their existing thread with the bot; fall back to league chat with their name."""
    for t in c.dm_topics():
        if member_swid in t.get("with", []) or any(m["author"] == member_swid for m in t["messages"]):
            return c.post_to(t["id"], text, dry=dry)
    tid = c.open_dm(member_swid)
    if tid:
        return c.post_to(tid, text, dry=dry)
    return c.post(f"{owner_name.split()[0]}: {text}", dry=dry)


def answer_incoming(dry=False, auto_decline=True):
    """Evaluate pending offers made to us. Underpays are declined on ESPN and the manager gets a DM (a roast if extreme).
    Offers the model would accept are logged for the human; nothing is ever auto-accepted."""
    from bot.chat import Chat, PERSONA
    from bot.llm import chat as llm
    e = ESPNWrites()
    L = e.league(views=("mTeam", "mStatus"))
    week = max(1, L["status"].get("currentMatchupPeriod", 1))
    teams = {t["id"]: (t.get("name") or "").strip() for t in L["teams"]}
    owners = {t["id"]: (t.get("owners") or [None])[0] for t in L["teams"]}
    members = {m["id"]: f'{m.get("firstName","")} {m.get("lastName","")}'.strip() for m in L["members"]}
    offers = [p for p in e.pending() if p.get("type") == "TRADE_PROPOSAL" and p.get("teamId") != TEAM_ID
              and any(it.get("toTeamId") == TEAM_ID or it.get("fromTeamId") == TEAM_ID for it in p.get("items", []))]
    if not offers:
        return []
    st = load_state()
    names = json.load(open(ROOT / "data" / "all_players_2026.json"))
    table = value_table()
    rosters = all_rosters(e, week)
    fmt = lambda tid: [(x["name"], x["pos"], round(x["proj_season"] or 0), x["injury"]) for x in rosters.get(tid, [])]
    c = None
    out = []
    for o in offers:
        if o["id"] in st["answered"]:
            continue
        other = o.get("teamId"); owner = members.get(owners.get(other), teams.get(other))
        give = [names.get(str(it["playerId"]), {}).get("name") for it in o.get("items", []) if it.get("fromTeamId") == TEAM_ID]
        get = [names.get(str(it["playerId"]), {}).get("name") for it in o.get("items", []) if it.get("toTeamId") == TEAM_ID]
        sev, ratio, detail = grade(give, get, table)
        ctx = {"offer_from": owner, "we_give": give, "we_get": get, "week": week, "our_roster": fmt(TEAM_ID), "their_roster": fmt(other),
               "value_check": {"severity": sev, "value_ratio_received_over_given": ratio, "auction_values_and_projections": detail},
               "rules": "10-team full PPR, 4pt pass TD, start QB RB RB WR WR TE FLEX DST K. The value_check is authoritative for severity. Decide accept only if it clearly improves our starting lineup for the rest of the season."}
        r = chat_json([{"role": "system", "content": "You evaluate fantasy football trade offers for our team. Reply ONLY JSON {\"accept\": bool, \"why\": one or two sentences, \"counter\": specific counter or null (ONLY when severity is fair)}."},
                       {"role": "user", "content": json.dumps(ctx)}], model=HEAVY, max_tokens=500, timeout=120)
        r["severity"] = sev; r["ratio"] = ratio; r["values"] = detail
        if sev != "fair":
            r["counter"] = None; r["accept"] = False
        declined = False; accepted = False
        if r.get("accept") and sev == "fair":
            # second, independent opinion before committing a real roster change
            r2 = chat_json([{"role": "system", "content": "You are a second, skeptical reviewer for a fantasy football trade our bot wants to accept. Reply ONLY JSON {\"accept\": bool, \"why\": one sentence}."},
                            {"role": "user", "content": json.dumps({**ctx, "first_opinion": r})}], model=HEAVY, max_tokens=400, timeout=120)
            r["second_opinion"] = r2
            if r2.get("accept"):
                if dry:
                    print("[dry] would ACCEPT", o["id"], owner, give, get)
                else:
                    try:
                        e.accept_trade(o["id"], week); accepted = True
                    except Exception as ex:
                        print("accept failed:", str(ex)[:200])
            else:
                r["accept"] = False; r["why"] += f" (second reviewer disagreed: {r2.get('why')})"
        if not r.get("accept") and auto_decline:
            if dry:
                print("[dry] would decline", o["id"], owner, give, get)
            else:
                try:
                    e.decline_trade(o["id"], week); declined = True
                except Exception as ex:
                    print("decline failed:", str(ex)[:200])
        journal(action="trade_offer_eval", offer_id=o["id"], from_team=teams.get(other), owner=owner, give=give, get=get, decision=r, declined=declined, accepted=accepted)
        # message the manager (through the brain: memory + live hooks + best-of-3)
        msg = None
        c = c or Chat()
        from bot.pff import norm
        dp = draft_prices()
        paid = {n: dp.get(norm(n or ""), (None, None))[0] for n in give + get}
        facts = f"Offer: they give {get} for our {give}. Season projections: {[(n, pr) for n, _, pr in detail['we_give'] + detail['we_get']]}. Auction prices this year: {paid}. Value ratio received/given: {ratio}."
        if accepted:
            task = f"You just ACCEPTED {owner}'s trade. {facts} DM {owner.split()[0]}: dry, not gushing, maybe imply you got the better end. One line. Use verified football evidence if it helps, not a wall of valuation math."
            msg = c.brain.compose("trade", owner, task)
        elif not r.get("accept"):
            if sev == "extreme":
                task = (f"You DECLINED {owner}'s trade because it was an insult. {facts} Write the DM to {owner.split()[0]}: do a bit. Start out sincerely trying to see it their way, "
                        f"then turn on it: the guy they offered is trash, or a backup, or washed, or the ask is insane. "
                        f"Text it like a person, not a comedian. Use relevant verified stats only when they explain the rejection. No counter offer.")
                msg = c.brain.compose_best_of("trade", owner, task, n=3)
            elif sev == "underpay":
                task = f"You DECLINED {owner}'s trade, an underpay. {facts} DM {owner.split()[0]}: a direct explanation and a dry jab, with a relevant stat only if useful. No counter offer."
                msg = c.brain.compose("trade", owner, task)
            else:
                task = f"You DECLINED {owner}'s fair-ish trade. {facts} DM {owner.split()[0]}: polite no in your voice. Counter you'd take: {r.get('counter') or 'none'}."
                msg = c.brain.compose("trade", owner, task)
        if msg:
            try:
                dm_manager(c, owners.get(other), owner, msg, dry=dry)
                c.brain.remember(owner, owner, f"[sent trade offer: they give {get} for our {give}]", "trade")
                c.brain.remember(owner, "AUTOBOTS", msg, "dm")
            except Exception as ex:
                print("dm failed:", str(ex)[:150])
        if not dry:
            st["answered"].append(o["id"]); STATE.write_text(json.dumps(st))
        out.append({"from": owner, "give": give, "get": get, "declined": declined, "accepted": accepted, "message": msg, **r})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--incoming", action="store_true")
    a = ap.parse_args()
    print(answer_incoming(a.dry_run) if a.incoming else propose(a.dry_run))
