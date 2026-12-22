"""League chat: read messages, reply to mentions, chirp Joe and Doug on transactions.

Usage: python -m bot.chat [--dry-run] [--say "text"]
State (seen ids) lives in data/chat_state.json.
"""
import argparse, json, os, re, sys, time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from bot.espn import ESPNWrites, READ, POS  # noqa: E402
from bot.llm import chat as llm_chat, FAST, HEAVY, REPLY
from bot.brain import VOICE  # noqa: E402

COMM = "https://lm-api-communication.fantasy.espn.com/apis/v3/games/ffl/seasons/2026/segments/0/leagues"
STATE = ROOT / "data" / "chat_state.json"
ACTIONS = ROOT / "logs" / "actions.jsonl"
TEAM_NAME = "AUTOBOTS"
TARGETS = {"Joe Bajo": 6, "Doug Marcis": 9}          # owner name -> team id
MENTION = re.compile(r"\b(autobots?|bot|robot|omg[_ ]?bot|autobot)\b", re.I)

PERSONA = VOICE


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"seen_msgs": [], "seen_tx": [], "replied": [], "last_poll": 0}


def save_state(s):
    s["seen_msgs"] = s["seen_msgs"][-500:]
    s["seen_tx"] = s["seen_tx"][-500:]
    STATE.write_text(json.dumps(s))


def clean(text):
    """Normalize presentation only. Never delete legitimate words or slice complete replies."""
    text = text.strip()
    if len(text) > 1 and text[0] == text[-1] == '"':
        text = text[1:-1].strip()
    text = text.replace("\u2014", ", ").replace("\u2013", ", ")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def message_time(message):
    value = message.get("date")
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp() * 1000
        except ValueError:
            return 0


def chronological(messages):
    """ESPN arrays are unordered. Equal timestamps preserve source order."""
    return sorted(messages, key=message_time)


def thread_turns(messages):
    return [{"speaker": TEAM_NAME if m.get("mine") else m["who"], "content": m["content"], "date": m.get("date"), "id": m["id"]}
            for m in chronological(messages) if m.get("content", "").strip() and m.get("who") != "LM"]


def journal(**kw):
    kw["t"] = datetime.now().isoformat(timespec="seconds")
    with open(ACTIONS, "a") as f:
        f.write(json.dumps(kw, default=str) + "\n")


class Chat:
    def __init__(self):
        self.e = ESPNWrites()
        self.swid = self.e.swid
        L = self.e.league(views=("mTeam",))
        self.members = {m["id"]: f'{m.get("firstName","")} {m.get("lastName","")}'.strip() for m in L["members"]}
        self.teams = {t["id"]: (t.get("name") or f'{t.get("location","")} {t.get("nickname","")}').strip() for t in L["teams"]}
        self.team_owner = {t["id"]: self.members.get((t.get("owners") or [None])[0], "?") for t in L["teams"]}
        self.topic = self.find_topic()

    @property
    def brain(self):
        if not hasattr(self, "_brain"):
            from bot.brain import Brain
            self._brain = Brain(self)
        return self._brain

    def find_topic(self):
        d = self.e._get(f"{COMM}/{self.e.league_id}/communication/", params={"view": "chat_conversations", "platform": "chat"})
        topics = d.get("topics", [])
        for t in topics:
            if t.get("type") == "CHAT_ALL_MEMBERS":
                return t["id"]
        for t in topics:  # type missing in this view sometimes: look it up in the league view
            if t.get("type") is None:
                d2 = self.e._get(f"{COMM}/{self.e.league_id}/communication/", params={"view": "kona_league_communication"})
                for t2 in d2.get("topics", []):
                    if t2.get("type") == "CHAT_ALL_MEMBERS":
                        return t2["id"]
                break
        raise RuntimeError("no CHAT_ALL_MEMBERS topic")

    def messages(self):
        d = self.e._get(f"{COMM}/{self.e.league_id}/communication/topics/{self.topic}", params={"view": "chat_conversation", "platform": "chat"})
        out = []
        for m in d.get("messages", []):
            if m.get("isDeleted"):
                continue
            out.append({"id": m["id"], "author": m.get("author"), "who": TEAM_NAME if m.get("author") == self.swid else self.members.get(m.get("author"), m.get("author")),
                        "content": m.get("content", ""), "date": m.get("date"), "mine": m.get("author") == self.swid})
        return chronological(out)

    def post(self, text, dry=False):
        text = clean(text)
        if dry:
            print("[dry] would post:", text); return None
        r = self.e.client.post(f"{COMM}/{self.e.league_id}/communication/topics/{self.topic}/messages/",
                               params={"source": self.swid, "platform": "chat"},
                               json={"author": self.swid, "content": text, "messageTypeId": ""},
                               headers={"Content-Type": "application/json"})
        if r.status_code >= 300:
            raise RuntimeError(f"post failed {r.status_code}: {r.text[:200]}")
        journal(action="chat_post", text=text)
        print("posted:", text)
        return r.json()

    # ---------- transactions ----------
    def recent_transactions(self):
        """Executed add/drop/trade transactions with team + player names."""
        L = self.e.view("mTransactions2")
        names = json.load(open(ROOT / "data" / "all_players_2026.json"))
        out = []
        for tx in L.get("transactions", []) or []:
            if tx.get("status") not in ("EXECUTED",):
                continue
            items = []
            for it in tx.get("items", []):
                pid = str(it.get("playerId"))
                items.append({"type": it.get("type"), "player": names.get(pid, {}).get("name", pid), "pos": names.get(pid, {}).get("pos"),
                              "from": it.get("fromTeamId"), "to": it.get("toTeamId")})
            out.append({"id": tx["id"], "type": tx.get("type"), "team": tx.get("teamId"), "owner": self.team_owner.get(tx.get("teamId")),
                        "team_name": self.teams.get(tx.get("teamId")), "date": tx.get("proposedDate") or tx.get("processDate"), "items": items,
                        "bid": tx.get("bidAmount")})
        return out

    # ---------- LLM ----------
    def chirp_for(self, tx):
        moves = "; ".join(f"{i['type']} {i['player']} ({i['pos']})" for i in tx["items"])
        added = next((i["player"] for i in tx["items"] if i["type"] == "ADD"), None)
        task = f"{tx['owner']} just made a roster move: {tx['type']}: {moves}. Post one line in the league chat needling {tx['owner'].split()[0]} about it. Use the player news or their matchup if it gives you something; otherwise the move itself."
        text = self.brain.compose_best_of("chirp", tx["owner"], task, player=added or next((i["player"] for i in tx["items"]), None), n=2)
        if text:
            self.brain.remember(tx["owner"], "AUTOBOTS", text, "league")
        return text

    def reply_for(self, msg, history):
        self.brain.remember(msg["who"], msg["who"], msg["content"], "league", message_id=msg["id"], timestamp=message_time(msg))
        task = "Answer the explicitly identified incoming league message. Use chronological history only to resolve references; do not answer an older topic."
        text = self.brain.compose("reply", msg["who"], task,
                                  latest_messages=thread_turns([msg]), history=thread_turns(history)[-20:]) or ""
        return text

    def draft_recap(self, dry=False):
        """After the auction: post a recap with our roster and a jab at Joe's and Doug's drafts."""
        L = self.e.league(views=("mDraftDetail", "mTeam"))
        picks = L.get("draftDetail", {}).get("picks", [])
        if not picks:
            return "no draft yet"
        names = json.load(open(ROOT / "data" / "all_players_2026.json"))
        by_team = {}
        for p in picks:
            by_team.setdefault(p["teamId"], []).append((p["bidAmount"], names.get(str(p["playerId"]), {}).get("name", "?"), names.get(str(p["playerId"]), {}).get("pos")))
        summary = {self.teams[tid] + f" ({self.team_owner.get(tid)})": sorted(v, reverse=True)[:6] for tid, v in by_team.items()}
        prompt = f"The KMI League auction just finished. Top buys per team (price, player, pos): {json.dumps(summary)}. Our team is AUTOBOTS. Write one or two short chat messages, plain and dry: one line about Doug Marcis's or Joe Bajo's draft (pick the funnier one, use a real price), and one line that says we're fine. Keep it natural and specific; no arbitrary character limit."
        text = llm_chat([{"role": "system", "content": PERSONA}, {"role": "user", "content": prompt}], model=REPLY, max_tokens=1500, temperature=0.8).strip().strip('"')
        self.post(text, dry=dry)
        return text

    def college_chirps(self, dry=False):
        """Sunday morning: if a member's college team lost this weekend, needle them in the league chat (once per weekend)."""
        st = load_state(); st.setdefault("college_chirped", {})
        wk = datetime.now().strftime("%Y-%W")
        out = []
        for name, prof in self.brain.profiles.items():
            if not prof.get("college") or st["college_chirped"].get(name) == wk:
                continue
            res = self.brain.college_result(name) or ""
            if not re.search(r"\b(loss|lost|fell|upset)\b", res, re.I) or re.search(r"not yet played", res, re.I):
                continue
            task = f"{name}'s college team result this weekend: {res}. Post one line in the league chat needling {name.split()[0]} about it, tied to fantasy if you can."
            text = self.brain.compose_best_of("chirp", name, task, n=2)
            if text:
                self.post(text, dry=dry); self.brain.remember(name, "AUTOBOTS", text, "league"); out.append(text)
                st["college_chirped"][name] = wk
        if not dry:
            save_state(st)
        return out

    def matchup_trash(self, dry=False, lead_margin=15):
        """Game days: if we're clearly ahead in the live matchup, DM the opponent once; DM again when the win is final."""
        st = load_state(); st.setdefault("matchup_msgs", {})
        wk, snap = self.brain.league_snapshot()
        if self.brain.postseason.get('eliminated'):
            return None  # No automated victory-lap DMs for consolation games after elimination.
        me = snap.get(8, {}); tw = me.get("this_week")
        if not tw:
            return None
        opp = tw["vs"]; mine, theirs = [float(x) for x in tw["score"].split("-")]
        opp_tid = self.brain.name_to_team.get(opp)
        opp_swid = next((t.get("owners") or [None])[0] for t in self.e.league(views=("mTeam",))["teams"] if t["id"] == opp_tid)
        key_lead, key_win = f"lead_{wk}", f"win_{wk}"
        sent = None
        decided = tw.get("winner") in ("HOME", "AWAY")
        won = decided and mine > theirs
        if won and not st["matchup_msgs"].get(key_win):
            task = f"Week {wk} is final and you beat {opp}, {mine:.0f} to {theirs:.0f}. DM {opp.split()[0]} one line. You may mention the score. Casual, not a speech."
            sent = self.brain.compose("dm", opp, task)
            if sent:
                self.dm(opp_swid, sent, dry=dry); self.brain.remember(opp, "AUTOBOTS", sent, "dm")
                st["matchup_msgs"][key_win] = True
        elif not decided and mine - theirs >= lead_margin and mine >= 40 and not st["matchup_msgs"].get(key_lead):
            task = f"Live week {wk} matchup vs {opp}: you're up {mine:.0f} to {theirs:.0f} and games are still going. DM {opp.split()[0]} one line of trash talk. You may mention the score. Casual, like texting during the game."
            sent = self.brain.compose("dm", opp, task)
            if sent:
                self.dm(opp_swid, sent, dry=dry); self.brain.remember(opp, "AUTOBOTS", sent, "dm")
                st["matchup_msgs"][key_lead] = True
        if not dry:
            save_state(st)
        return sent

    # ---------- direct messages ----------
    def dm_topics(self):
        d = self.e._get(f"{COMM}/{self.e.league_id}/communication/", params={"view": "chat_conversations", "platform": "chat"})
        out = []
        for t in d.get("topics", []):
            if t["id"] == self.topic:
                continue
            full = self.e._get(f"{COMM}/{self.e.league_id}/communication/topics/{t['id']}", params={"view": "chat_conversation", "platform": "chat"})
            if full.get("type") != "CHAT_DIRECT_MESSAGE":
                continue
            msgs = [{"id": m["id"], "author": m.get("author"), "who": TEAM_NAME if m.get("author") == self.swid else self.members.get(m.get("author"), m.get("author")), "content": m.get("content") or "",
                     "date": m.get("date"), "mine": m.get("author") == self.swid} for m in full.get("messages", []) if not m.get("isDeleted")]
            others = [x for x in (full.get("viewableBy") or []) if x != self.swid]
            out.append({"id": t["id"], "messages": chronological(msgs), "with": others, "with_name": self.members.get(others[0], "?") if others else "?"})
        return out

    def open_dm(self, member_swid):
        """Create (or find) a direct-message thread with a league member; returns the topic id."""
        for t in self.dm_topics():
            if member_swid in t.get("with", []):
                return t["id"]
        r = self.e.client.post(f"{COMM}/{self.e.league_id}/communication/topics/", params={"source": self.swid, "platform": "chat"},
                               json={"type": "CHAT_DIRECT_MESSAGE", "subject": "chat", "viewableBy": [self.swid, member_swid]},
                               headers={"Content-Type": "application/json"})
        if r.status_code >= 300:
            print("open_dm failed:", r.status_code, r.text[:150]); return None
        return r.json()["id"]

    def dm(self, member_swid, text, dry=False):
        tid = self.open_dm(member_swid)
        return self.post_to(tid, text, dry=dry) if tid else None

    def post_to(self, topic_id, text, dry=False):
        text = clean(text)
        if dry:
            print(f"[dry] would DM ({topic_id[:8]}):", text); return None
        r = self.e.client.post(f"{COMM}/{self.e.league_id}/communication/topics/{topic_id}/messages/",
                               params={"source": self.swid, "platform": "chat"},
                               json={"author": self.swid, "content": text, "messageTypeId": ""}, headers={"Content-Type": "application/json"})
        if r.status_code >= 300:
            raise RuntimeError(f"dm post failed {r.status_code}: {r.text[:200]}")
        journal(action="dm_post", topic=topic_id, text=text)
        print("dm posted:", text)
        return r.json()

    def recent_outgoing(self, n=8):
        try:
            rows = [json.loads(l) for l in open(ACTIONS) if '"chat_post"' in l or '"dm_post"' in l]
            return [r.get("text") for r in rows[-n:]]
        except Exception:
            return []

    def trade_context(self):
        """Latest evaluations of pending offers, for replies that mention trades."""
        try:
            rows = [json.loads(l) for l in open(ACTIONS) if '"trade_offer_eval"' in l]
            latest = {}
            for r in rows:
                latest[r.get("from_team")] = r
            return [{"from": k, "give": v.get("give"), "get": v.get("get"), "verdict": v.get("decision")} for k, v in latest.items()]
        except Exception:
            return []

    def poll_dms(self, dry=False, st=None):
        import fcntl
        lockf = open(ROOT / "data" / ".dm.lock", "w")
        try:
            fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 0
        try:
            return self._poll_dms(dry=dry, st=st)
        finally:
            fcntl.flock(lockf, fcntl.LOCK_UN)

    def _poll_dms(self, dry=False, st=None):
        import copy
        st = copy.deepcopy(st) if dry and st is not None else (st if st is not None else load_state())
        st.setdefault("seen_dm", [])
        first = not st["seen_dm"]
        replies = 0
        for thread in self.dm_topics():
            msgs = chronological(thread["messages"])
            incoming = [m for m in msgs if m["id"] not in st["seen_dm"] and not m["mine"] and m["content"].strip() and m["who"] != "LM"]
            # On first startup establish a baseline instead of replying to historical messages.
            if first or not incoming:
                st["seen_dm"].extend(m["id"] for m in msgs if m["id"] not in st["seen_dm"])
                continue
            latest_bot_time = max((message_time(m) for m in msgs if m["mine"]), default=0)
            new = [m for m in incoming if message_time(m) >= latest_bot_time]
            if not new:
                st["seen_dm"].extend(m["id"] for m in msgs if m["id"] not in st["seen_dm"])
                continue
            who = new[-1]["who"]
            if not dry:
                for m in new:
                    self.brain.remember(who, m["who"], m["content"], "dm", message_id=m["id"], timestamp=message_time(m))
            latest = thread_turns(new)
            history = thread_turns(msgs)[-24:]
            trades = self.trade_context() if any(re.search(r"trade|offer|swap|deal", m["content"], re.I) for m in new) else None
            text = self.brain.compose("dm", who,
                "Answer latest_incoming_messages_to_answer, in order. The thread is oldest to newest. Resolve short follow-ups from that thread. Do not recycle an unrelated older answer.",
                latest_messages=latest, history=history, trade_context=trades)
            if not text:
                continue
            if dry:
                print("[dry] DM preview:", text)
            else:
                self.post_to(thread["id"], text)
                self.brain.remember(who, TEAM_NAME, text, "dm")
                self.brain.learn(who)
            replies += 1
            # Mark messages only after successful delivery; a failed composition/send is retryable.
            st["seen_dm"].extend(m["id"] for m in msgs if m["id"] not in st["seen_dm"])
            st["seen_dm"] = st["seen_dm"][-500:]
            if not dry:
                save_state(st)
        if not dry:
            save_state(st)
        return replies

    # ---------- poll ----------
    def poll(self, dry=False):
        st = load_state()
        msgs = chronological(self.messages())
        first_run = not st["seen_msgs"]
        new = [m for m in msgs if m["id"] not in st["seen_msgs"] and not m["mine"]]
        for m in msgs:
            if m["id"] not in st["seen_msgs"]:
                st["seen_msgs"].append(m["id"])
        replies = 0
        if not first_run:
            my_ids = {m["id"] for m in msgs if m["mine"]}
            for m in new:
                directed = bool(MENTION.search(m["content"]))
                # replies to my last message: a message that quotes me, or a question right after mine
                idx = msgs.index(m)
                after_me = idx > 0 and msgs[idx - 1]["mine"] and m["content"].strip().endswith("?")
                if directed or after_me:
                    text = self.reply_for(m, msgs[:idx])
                    if text:
                        self.post(text, dry=dry)
                        if not dry:
                            self.brain.remember(m["who"], TEAM_NAME, text, "league")
                            self.brain.learn(m["who"])
                        replies += 1
                    if replies >= 3:
                        break
        # transactions -> chirps
        txs = self.recent_transactions()
        first_tx = not st["seen_tx"]
        for tx in txs:
            if tx["id"] in st["seen_tx"]:
                continue
            st["seen_tx"].append(tx["id"])
            if first_tx:
                continue
            if tx["owner"] in TARGETS and tx["team"] != 8:
                self.post(self.chirp_for(tx), dry=dry)
        st["last_poll"] = time.time()
        if not dry:
            save_state(st)
        try:
            dms = self.poll_dms(dry=dry, st=st)
        except Exception as ex:
            print("dm poll error:", str(ex)[:120]); dms = 0
        return {"new_msgs": len(new), "replies": replies, "txs": len(txs), "dm_replies": dms}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--say")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    c = Chat()
    if a.say:
        c.post(a.say, dry=a.dry_run)
    elif a.show:
        for m in c.messages()[-20:]:
            print(datetime.fromtimestamp(m["date"] / 1000).strftime("%m/%d %H:%M"), m["who"], ":", m["content"])
        print("transactions:", c.recent_transactions()[:5])
    else:
        print(c.poll(dry=a.dry_run))
