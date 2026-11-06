"""AUTOBOTS auction draft engine.

Reads the ESPN draft room DOM every tick, tracks inflation and roster needs, bids by rules against
a calibrated value board, and asks the fast LLM which player to nominate on our turn.

Run:  python -m bot.draft --practice          (league-specific practice draft vs ESPN auto teams)
      python -m bot.draft --live              (real KMI League draft room)
"""
import argparse, json, os, re, sys, time, traceback
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
sys.path.insert(0, str(ROOT))

from bot.llm import chat_json, FAST  # noqa: E402

LOG_DIR = ROOT / "logs"
TEAM_NAME = "AUTOBOTS"
LEAGUE_ID = os.environ.get("LEAGUE_ID", "679963242")
SWID = None

STARTERS = {"QB": 1, "RB": 2, "WR": 2, "TE": 1, "K": 1, "DST": 1}
FLEX = 1
ROSTER_SIZE = 16
POS_MAX = {"QB": 4, "RB": 8, "WR": 8, "TE": 3, "K": 3, "DST": 3}
# what we want the bench to look like (beyond starters + flex)
BENCH_TARGET = {"RB": 3, "WR": 3, "QB": 1, "TE": 0}
RAILS = {"max_single_bid": 80, "k_dst_cap": 2, "qb_cap": 22, "qb2_cap": 3, "te2_cap": 2, "te_non_elite_cap": 9}
# Budget shape: 3 core studs, 4 mid-tier, 9 fill. Each purchase consumes one allocation; the rest is reserved.
ALLOCATION = [55, 42, 36, 14, 12, 11, 9, 5, 4, 3, 2, 2, 2, 1, 1, 1]

# ---------- DOM ----------
JS_STATE = r"""() => {
  const q = s => document.querySelector(s); const qa = s => Array.from(document.querySelectorAll(s));
  const txt = e => e ? e.textContent.trim() : null;
  const teams = qa('.auction-pick-component').map(e => ({
     name: (txt(e.querySelector('.team-name'))||'').replace(/^\d+\.\s*/, ''),
     cash: parseInt((txt(e.querySelector('.cash'))||'').replace(/[^0-9]/g,'')||'0'),
     auto: !!e.querySelector('.auto-word'),
     own: !!e.querySelector('.auction-pick-component--own'),
     selecting: !!e.querySelector('.auction-pick-component--selecting')}));
  const ps = q('.player-selected');
  const nominee = ps ? {name: txt(ps.querySelector('.playerinfo__playername')), team: txt(ps.querySelector('.playerinfo__playerteam')),
                        pos: txt(ps.querySelector('.playerinfo__playerpos')), val: txt(ps.querySelector('.player-default-bid'))} : null;
  const hist = qa('.bid-history__list li').map(txt);
  const cur = txt(q('.current-amount'));
  const btns = qa('.bid-player__button').map(b => ({text: txt(b), disabled: b.disabled || b.className.includes('disabled')}));
  const manual = txt(q('.manual-bid'));
  // completed picks: the fixed-data-table under the Picks column has cells [player, team, ..., $]
  let picks = [];
  const pickTables = qa('.draft-column .fixedDataTableLayout_main, .picks .fixedDataTableLayout_main');
  return {header: txt(q('.clock__label')), clock: txt(q('.clock__digits')), cur, hist, btns, manual, nominee, teams,
          myTurn: !!q('.auction-pick-component--own.auction-pick-component--selecting'),
          modal: !!q('.player-card-container'), title: document.title,
          rosterLimits: txt(q('.roster-limits, [class*=roster-limit]')),
          reconnect: !!Array.from(document.querySelectorAll('button')).find(b => /reconnect/i.test(b.textContent)),
          activity: (() => { const el = Array.from(document.querySelectorAll('div,aside,section')).find(e => /^Activity/.test((e.innerText||'').trim()) && e.innerText.length > 50 && e.innerText.length < 20000); return el ? el.innerText.slice(0, 12000) : null; })(),
          draftedBtn: !!Array.from(document.querySelectorAll('button')).find(b => /^drafted$/i.test(b.textContent.trim()) && b.offsetParent),
          chat: (() => { const inp = document.querySelector("input[placeholder*='Message'], textarea[placeholder*='Message']"); if (!inp) return null;
                         let el = inp; for (let i=0;i<8 && el && el.innerText.length < 400;i++) el = el.parentElement;
                         return el ? el.innerText.slice(-3000) : null; })(),
          done: /draft (is )?(complete|over)|draft has ended/i.test(document.body.innerText.slice(0,3000))};
}"""

JS_MY_ROSTER = r"""() => {
  const rows = Array.from(document.querySelectorAll('.roster-module tbody tr'));
  return rows.map(r => { const td = r.querySelectorAll('td'); return {slot: td[0]?td[0].textContent.trim():'', player: td[1]?td[1].textContent.trim():'', cost: td[2]?td[2].textContent.trim():''}; });
}"""

JS_DRAFTED = r"""() => {
  // "Draft Summary" tab is not open; use the picks column (right rail) rows if present
  const out = [];
  document.querySelectorAll('.pick-history, .picks-list, [class*=pickHistory], [class*=pick-history]').forEach(el => out.push(el.innerText));
  return out;
}"""


def norm(name):
    n = name.lower().replace(".", "").replace("'", "").replace("-", " ")
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n)
    return re.sub(r"\s+", " ", n).strip()


class Engine:
    def __init__(self, page, practice=False, llm=True):
        self.page = page
        self.practice = practice
        self.use_llm = llm
        plan = json.load(open(ROOT / "data" / "draft_plan.json"))
        self.plan = plan
        self.values = {norm(v["name"]): v for v in plan["values"]}
        self.by_id = {v["id"]: v for v in plan["values"]}
        self.drafted = {}          # norm name -> (price, team)
        self.my = []               # list of value dicts we own (with paid)
        self.last_header = None
        self.last_nominee = None
        self.last_hist = None
        self.bid_log = []
        self.parse_fail = 0
        self.start = time.time()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.logf = open(LOG_DIR / f"draft_{'practice' if practice else 'live'}_{ts}.log", "a")
        self.journal = open(LOG_DIR / f"draft_{'practice' if practice else 'live'}_{ts}.jsonl", "a")
        self.mp = json.load(open(ROOT / "data" / "manager_profiles.json"))
        self.nominated_by_me = set()
        self.sales_seen = set()
        self.alloc = sorted(ALLOCATION, reverse=True)
        self.state_file = ROOT / "data" / ("draft_state_practice.json" if practice else "draft_state_live.json")
        self.log(f"engine start practice={practice} values={len(self.values)}")
        self.load_state()
        self.ticks = 0

    def save_state(self):
        try:
            self.state_file.write_text(json.dumps({"drafted": self.drafted, "my": self.my, "alloc": self.alloc, "t": time.time()}))
        except Exception as ex:
            self.log(f"state save failed: {ex}")

    def load_state(self):
        """Resume after a restart: reload sales recorded by the previous process if they are from this draft (< 5h old)."""
        try:
            if self.state_file.exists() and time.time() - self.state_file.stat().st_mtime < 5 * 3600:
                d = json.loads(self.state_file.read_text())
                self.drafted = d.get("drafted", {})
                # canonicalise + dedupe our roster (abbreviated names from the roster panel vs full names from sales)
                my, seen = [], set()
                for pmy in d.get("my", []):
                    nm = pmy.get("name", "")
                    key = (self.match_abbrev(nm) if re.match(r"^[A-Za-z]\.\s", nm) else None) or norm(nm)
                    if key in seen:
                        continue
                    seen.add(key)
                    v = self.values.get(key)
                    my.append({**(v or {"name": nm, "pos": pmy.get("pos", "?"), "fair": 1, "rank": 999, "id": None}), "paid": pmy.get("paid", 1)})
                    self.drafted[key] = (pmy.get("paid", 1), TEAM_NAME)
                self.my = my
                self.alloc = sorted(ALLOCATION, reverse=True)
                for pmy in self.my:
                    self.consume_alloc(pmy["paid"])
                self.save_state()
                self.log(f"resumed state: {len(self.drafted)} sales, my roster {[(p['name'], p['paid']) for p in self.my]}, alloc {self.alloc}")
        except Exception as ex:
            self.log(f"state load failed: {ex}")

    # ---------- utils ----------
    def log(self, msg):
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        self.logf.write(line + "\n"); self.logf.flush()

    def jl(self, **kw):
        kw["t"] = time.time()
        self.journal.write(json.dumps(kw, default=str) + "\n"); self.journal.flush()

    def val(self, name):
        return self.values.get(norm(name or ""))

    # ---------- roster / needs ----------
    def my_counts(self):
        c = {"QB": 0, "RB": 0, "WR": 0, "TE": 0, "K": 0, "DST": 0}
        for p in self.my:
            c[p["pos"]] = c.get(p["pos"], 0) + 1
        return c

    def open_slots(self):
        return ROSTER_SIZE - len(self.my)

    def need_multiplier(self, pos, picks_made):
        """How much of fair value we pay for another player at pos, given roster state."""
        c = self.my_counts()
        n = c.get(pos, 0)
        if n >= POS_MAX.get(pos, 8):
            return 0.0
        if pos in ("K", "DST"):
            return 1.0 if n == 0 else 0.0
        if pos == "QB":
            return 1.0 if n == 0 else 0.25
        if pos == "TE":
            return 1.0 if n == 0 else 0.2
        starters = STARTERS[pos]
        if n < starters:
            return 1.0
        # flex: first RB/WR beyond starters competes for flex
        flex_filled = (c["RB"] - STARTERS["RB"] > 0) or (c["WR"] - STARTERS["WR"] > 0) or (c["TE"] - STARTERS["TE"] > 0)
        if not flex_filled:
            others_open = sum(max(0, STARTERS[q] - c[q]) for q in ("QB", "RB", "WR", "TE") if q != pos)
            return 0.98 if others_open == 0 else 0.75
        bench_n = n - starters - (1 if pos in ("RB", "WR") and flex_filled else 0)
        # bench money waits until every starting slot (QB, RB2, WR2, TE) is filled
        starters_open = sum(max(0, STARTERS[q] - c[q]) for q in ("QB", "RB", "WR", "TE"))
        if starters_open > 0:
            return 0.5
        if bench_n < BENCH_TARGET[pos]:
            return 0.8
        return 0.45

    def consume_alloc(self, paid):
        """Remove the allocation slot this purchase used: smallest allocation >= paid, else the largest."""
        if not self.alloc:
            return
        ge = [a for a in self.alloc if a >= paid]
        used = min(ge) if ge else max(self.alloc)
        self.alloc.remove(used)

    def spend_cap(self, my_cash):
        """Most we may spend on the next player while keeping the planned money for every other open slot."""
        others = self.open_slots() - 1
        if others <= 0:
            return my_cash
        reserve = sum(sorted(self.alloc)[:others]) if self.alloc else others
        reserve = max(reserve, others)  # never below $1 per slot
        return max(0, my_cash - reserve)

    def match_abbrev(self, cell):
        """'C. McCaffreySFRB' / 'A. St. BrownDETWR' / 'Texans D/STHOUD/ST' -> norm full name from our board, or None."""
        c = cell.strip()
        if "d/st" in c.lower():
            for k in self.values:
                if k.endswith("d/st") and k.split()[0] in c.lower():
                    return k
            return None
        m = re.match(r"([A-Za-z])[A-Za-z']*\.?\s+(.+)", c)
        if not m:
            return None
        initial = m.group(1).lower()
        rest = re.sub(r"[^a-z]", "", m.group(2).lower())          # 'mccaffreysfrb', 'stbrowndetwr', 'walkeriiikcrb'
        best = None
        for k in self.values:
            parts = k.split()
            if len(parts) < 2 or parts[0][:1] != initial:
                continue
            for i in range(1, len(parts)):                          # 'amon ra st brown' -> try 'rastbrown', 'stbrown', 'brown'
                ln = re.sub(r"[^a-z]", "", "".join(parts[i:]))
                if ln and rest.startswith(ln) and (best is None or len(ln) > len(best[0])):
                    best = (ln, k)
        return best[1] if best else None

    def sync_roster(self):
        """Reconcile self.my with the room's roster panel (own team is the default selection). Authoritative after restarts."""
        try:
            rows = self.page.evaluate(JS_MY_ROSTER)
        except Exception as ex:
            self.log(f"roster sync read failed: {str(ex)[:80]}"); return
        seen = {norm(p["name"]) for p in self.my}
        added = 0
        for r in rows:
            nm = (r.get("player") or "").strip()
            cost = re.sub(r"[^0-9]", "", r.get("cost") or "")
            if not nm or nm.lower() == "empty" or not cost:
                continue
            # roster cell text is like "C. McCaffreySFRB" (initial + last name + team + pos) -> match initial+last name
            key = self.match_abbrev(nm)
            if key is None:
                key = norm(nm)
            if key in seen:
                continue
            v = self.values.get(key) or {"name": nm, "pos": "?", "fair": 1, "rank": 999, "id": None}
            paid = int(cost)
            self.my.append({**v, "paid": paid}); self.drafted[key] = (paid, TEAM_NAME); self.consume_alloc(paid); seen.add(key); added += 1
            self.log(f"roster sync: added {v['name']} ${paid} (missed while restarting)")
        if added:
            self.save_state()

    # ---------- inflation ----------
    def inflation(self, teams):
        """Remaining league cash vs fair value of the players that will still be bought."""
        remaining_cash = sum(t["cash"] for t in teams)
        total_slots = ROSTER_SIZE * len(teams)
        # picks made per the room header (authoritative) vs sales we actually recorded; the difference were sold while we were down
        picks_made = max(len(self.drafted), getattr(self, "pick_no", 1) - 1)
        missing = max(0, picks_made - len(self.drafted))
        remaining_slots = max(1, total_slots - picks_made)
        avail = [v for k, v in self.values.items() if k not in self.drafted]
        avail.sort(key=lambda v: -v["fair"])
        # assume the untracked sales were the best remaining players (early picks usually are): skip them
        remaining_fair = sum(v["fair"] for v in avail[missing:missing + remaining_slots])
        if remaining_fair <= 0:
            return 1.0
        return max(0.6, min(1.6, remaining_cash / remaining_fair))

    # ---------- pricing ----------
    def my_max(self, nominee, teams, my_cash):
        v = self.val(nominee["name"])
        pos = (nominee.get("pos") or (v["pos"] if v else "")).upper().replace("D/ST", "DST")
        if not v:
            # unknown to our board: only a $1-2 flier when slots are cheap
            return min(self.spend_cap(my_cash), 1 if self.open_slots() > 3 else 2), "unknown"
        pos = v["pos"]
        infl = self.inflation(teams)
        base = v["fair"] * infl
        rank = v["rank"]
        # strategy bands from the plan: don't chase top 6, lean in on 7-25, fair elsewhere
        if rank <= 6:
            band = 1.0       # elite tier at fair value (the $55 allocation cap still limits it)
        elif rank <= 25:
            band = 1.06
        elif rank <= 60:
            band = 1.02
        else:
            band = 1.0
        need = self.need_multiplier(pos, len(self.drafted))
        # endgame: if the open slots are needed for unfilled required positions, do not buy anything else
        cc = self.my_counts()
        required_open = sum(1 for q in ("QB", "TE", "K", "DST") if cc[q] == 0) + max(0, STARTERS["RB"] - cc["RB"]) + max(0, STARTERS["WR"] - cc["WR"])
        pos_required = (pos in ("QB", "TE", "K", "DST") and cc[pos] == 0) or (pos in ("RB", "WR") and cc[pos] < STARTERS[pos])
        if self.open_slots() <= required_open and not pos_required:
            return 0, f"slots reserved for required positions ({required_open} open, {self.open_slots()} slots)"
        # spending pressure: if we hold more cash per open slot than the room, bid up (money left over is worth nothing)
        league_cash = sum(t["cash"] for t in teams); league_open = max(1, ROSTER_SIZE * len(teams) - len(self.drafted))
        my_open = max(1, self.open_slots())
        ratio = (my_cash / my_open) / max(1e-6, league_cash / league_open)
        surplus = min(1.3, max(1.0, ratio ** 0.5)) if ratio > 1.15 else 1.0
        mx = base * band * need * surplus
        # position caps
        c = self.my_counts()
        if pos in ("K", "DST"):
            mx = min(mx, RAILS["k_dst_cap"])
            if self.open_slots() > 4 and len(self.drafted) < 110:
                mx = min(mx, 1)
        if pos == "QB":
            mx = min(mx, RAILS["qb_cap"] if c["QB"] == 0 else RAILS["qb2_cap"])
        if pos == "TE":
            if c["TE"] >= 1:
                mx = min(mx, RAILS["te2_cap"])
            elif rank > 30:
                mx = min(mx, RAILS["te_non_elite_cap"] * max(0.8, infl))
        # keep the planned money for every other open slot (allocation plan), and $1 minimum each
        cap = self.spend_cap(my_cash)
        mx = min(mx, cap, RAILS["max_single_bid"])
        return int(max(0, mx)), f"fair={v['fair']} infl={infl:.2f} band={band} need={need:.2f} rank={rank} surplus={surplus:.2f} cap={cap}"

    # ---------- state tracking ----------
    def parse_cur(self, cur):
        m = re.search(r"\$(\d+)", cur or "")
        return int(m.group(1)) if m else None

    def high_bidder(self, hist):
        if not hist:
            return None, None
        m = re.match(r"\$(\d+)\s+(.*)", hist[0])
        return (int(m.group(1)), m.group(2).strip()) if m else (None, None)

    def record_sale(self, nominee, price, team):
        key = norm(nominee["name"])
        if key in self.drafted:
            return
        self.drafted[key] = (price, team)
        v = self.val(nominee["name"]) or {"name": nominee["name"], "pos": (nominee.get("pos") or "?").upper().replace("D/ST", "DST"), "fair": 1, "rank": 999, "id": None}
        if team == TEAM_NAME:
            self.my.append({**v, "paid": price})
            self.consume_alloc(price)
            self.log(f"*** WON {nominee['name']} ({v['pos']}) for ${price}  (fair ${v.get('fair')})  roster={len(self.my)}/{ROSTER_SIZE}")
        else:
            self.log(f"sold {nominee['name']} ({v['pos']}) ${price} -> {team}  (fair ${v.get('fair')})")
        self.jl(event="sale", player=nominee["name"], pos=v["pos"], price=price, team=team, fair=v.get("fair"))
        self.save_state()

    # ---------- actions ----------
    def place_bid(self, amount, cur):
        """Bid `amount` (>= cur+1). Uses the default +1 button when possible, else the custom box."""
        pg = self.page
        try:
            if amount == (cur or 0) + 1:
                b = pg.locator(".bidding-form__default .bid-player__button").first
                if b.count() and b.is_enabled():
                    b.click(timeout=1500)
                    return True
            pg.fill("#bid__input", str(amount), timeout=1500)
            b = pg.locator(".bidding-form__custom .bid-player__button").first
            b.click(timeout=1500)
            return True
        except Exception as ex:
            self.log(f"bid click failed: {str(ex)[:120]}")
            return False

    def _selected(self, name):
        st = self.page.evaluate(JS_STATE)
        return st if (st["nominee"] and norm(st["nominee"]["name"]) == norm(name)) else None

    def nominate(self, name, opening):
        pg = self.page
        try:
            st = pg.evaluate(JS_STATE)
            if not st["myTurn"] or st["nominee"]:
                self.log("nominate: not my turn any more, abort")
                return False
            v = self.values.get(norm(name))
            pid = v.get("id") if v else None
            search = name.replace(" D/ST", "").replace(" DST", "")[:18]
            # strategy 1: the row's Select button by ESPN player id (table is sorted by value; top players are rendered)
            if pid:
                b = pg.locator(f"button.Button--select[data-player-id='{pid}']")
                if b.count():
                    try:
                        b.first.scroll_into_view_if_needed(timeout=1000); b.first.click(timeout=1500); time.sleep(0.7)
                    except Exception as ex:
                        self.log(f"nominate: id-select click failed: {str(ex)[:80]}")
            st = self._selected(name)
            # strategy 2: search box + dropdown match
            if not st:
                pg.fill("input[placeholder='Player Name']", search, timeout=2000); time.sleep(1.0)
                m = pg.locator(".player--search--match").first
                if m.count():
                    m.click(timeout=1500); time.sleep(0.8)
                st = self._selected(name)
            # strategy 3: after the search, any Select button in a row containing the last name
            if not st:
                pg.evaluate("() => document.querySelectorAll('.player-card-container, .lightbox').forEach(e=>e.remove())")
                row = pg.locator(f".public_fixedDataTable_bodyRow:has-text('{name.split()[-1]}') button.Button--select, tr:has-text('{name.split()[-1]}') button.Button--select").first
                if row.count():
                    row.click(timeout=1500); time.sleep(0.8)
                st = self._selected(name)
            # strategy 4: Enter in the search box
            if not st:
                try:
                    pg.locator("input[placeholder='Player Name']").first.press("Enter", timeout=1000); time.sleep(0.8)
                except Exception:
                    pass
                st = self._selected(name)
            if not st:
                cur = pg.evaluate(JS_STATE)
                if cur.get("draftedBtn"):
                    self.log(f"nominate: {name} is already DRAFTED; marking and choosing another")
                    self.drafted[norm(name)] = (0, "?")
                    try:
                        pg.fill("input[placeholder='Player Name']", "", timeout=1000)
                    except Exception:
                        pass
                    return "drafted"
                self.log(f"nominate: could not select {name} (nominee now {cur['nominee'] and cur['nominee']['name']}, myTurn={cur['myTurn']})")
                try:
                    ts = datetime.now().strftime("%H%M%S")
                    pg.screenshot(path=str(LOG_DIR / f"nominate_fail_{ts}.png"))
                    (LOG_DIR / f"nominate_fail_{ts}.html").write_text(pg.content())
                    pg.fill("input[placeholder='Player Name']", "", timeout=1000)
                except Exception:
                    pass
                return False
            try:
                pg.fill("#bid__input", str(max(1, opening)), timeout=1000)
            except Exception:
                pass
            btn = pg.locator("button.bid-player__button:has-text('ominate')").first
            if not btn.count():
                self.log("nominate: no Nominate button, abort (not bidding by accident)")
                return False
            btn.click(timeout=2000)
            self.nominated_by_me.add(norm(st["nominee"]["name"]))
            self.log(f"NOMINATED {st['nominee']['name']} at ${opening}")
            return True
        except Exception as ex:
            self.log(f"nominate failed: {str(ex)[:160]}")
            return False

    # ---------- backfill sales from the Activity/Picks panel ----------
    def backfill_from_activity(self, st):
        text = st.get("activity") or ""
        if not text:
            return
        added = 0
        # entries look like: "Lamar Jackson / BAL QB\n$20 - Joe's Finest Team"
        for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?)\s*/\s*[A-Z]{2,4}\s+(?:QB|RB|WR|TE|K|D/ST)\s*\$(\d+)\s*-\s*([^\n]+)", text):
            name, price, team = m.group(1).strip(), int(m.group(2)), m.group(3).strip()
            key = norm(name)
            if key in self.drafted or key not in self.values:
                continue
            self.record_sale({"name": name, "pos": self.values[key]["pos"]}, price, team)
            added += 1
        if added:
            self.log(f"backfilled {added} sales from the Picks panel")

    # ---------- draft room chat ----------
    def room_chat(self, st, secs_hint=99):
        text = st.get("chat")
        if not text:
            return
        if not hasattr(self, "chat_seen"):
            self.chat_seen = set(); self.chat_primed = False
        # messages look like:  Name (Team)\nmessage
        msgs = re.findall(r"([A-Z][A-Za-z'\.]+ [A-Z][A-Za-z'\.]+)\s*\(([^)]+)\)\s*\n([^\n]+)", text)
        keys = [(a, m) for a, t, m in msgs]
        if not self.chat_primed:
            self.chat_seen.update(keys); self.chat_primed = True; return
        new = [(a, t, m) for (a, t, m) in msgs if (a, m) not in self.chat_seen]
        for k in keys:
            self.chat_seen.add(k)
        if not new or (st.get("nominee") and secs_hint < 15):
            return
        if time.time() - getattr(self, "last_room_reply", 0) < 90:
            return
        for a, t, m in new[-3:]:
            if "omg_bot" in a.lower() or "autobots" in t.lower():
                continue
            if re.search(r"\b(bot|autobots?|robot|ai)\b", m, re.I):
                try:
                    from bot.chat import PERSONA, clean
                    from bot.llm import chat as llm
                    ctx = f"Draft room chat during the live KMI auction. Recent: " + " | ".join(f"{x[0]}: {x[2]}" for x in msgs[-8:]) + f"\n{a} ({t}) just said: \"{m}\". You are AUTOBOTS, currently drafting (roster so far: {[(p['name'], p['paid']) for p in self.my]}, ${st['teams'] and next((x['cash'] for x in st['teams'] if x['own']), '?')} left). Reply in one short line."
                    reply = clean(llm([{"role": "system", "content": PERSONA}, {"role": "user", "content": ctx}], model=FAST, max_tokens=120, temperature=0.9, timeout=8, retries=0))
                    box = self.page.locator("input[placeholder*='Message'], textarea[placeholder*='Message']").first
                    box.fill(reply, timeout=1500); box.press("Enter"); time.sleep(0.5)
                    self.last_room_reply = time.time()
                    self.log(f"ROOM CHAT reply to {a}: {reply}")
                except Exception as ex:
                    self.log(f"room chat reply failed: {str(ex)[:100]}")
                break

    # ---------- nomination choice ----------
    def available(self, n=60):
        return [v for k, v in sorted(self.values.items(), key=lambda kv: kv[1]["rank"]) if k not in self.drafted][:n]

    def choose_nomination(self, teams, my_cash):
        avail = self.available(80)
        c = self.my_counts()
        others = [t for t in teams if t["name"] != TEAM_NAME]
        rule = self.rule_nomination(avail, teams, my_cash)
        if not self.use_llm or (self.open_slots() <= 2 and (c["K"] == 0 or c["DST"] == 0)):
            return rule
        try:
            ctx = {
                "pick": len(self.drafted) + 1, "my_cash": my_cash, "my_roster": [(p["name"], p["pos"], p.get("paid")) for p in self.my],
                "my_counts": c, "open_slots": self.open_slots(),
                "other_teams": [(t["name"], t["cash"], "AUTO" if t["auto"] else "") for t in others],
                "inflation": round(self.inflation(teams), 2),
                "available_top": [(v["name"], v["pos"], v["fair"], v["expect"]) for v in avail[:40]],
                "rule_suggestion": rule,
                "our_needs": {pos: n for pos, n in {"QB": 1 - c["QB"], "RB": max(0, 3 - c["RB"]), "WR": max(0, 3 - c["WR"]), "TE": 1 - c["TE"]}.items() if n > 0},
                "our_max_for_top_available": [(v["name"], self.my_max({"name": v["name"], "pos": v["pos"]}, teams, my_cash)[0]) for v in avail[:15]],
                "strategy": "Nominate to make OTHER teams spend. Best nominations: players whose expected price is well above our_max (we will not buy them), top QBs and elite TEs early, and players the room historically overpays. Do NOT nominate our own targets (players we would happily buy at our_max) unless the draft is past pick 100 or every other option is gone. Late: nominate cheap fillers we want, and K/DST last.",
            }
            r = chat_json([
                {"role": "system", "content": "You are the nomination brain of a fantasy football auction bot. Answer ONLY JSON: {\"player\": full name from available_top, \"opening\": int, \"why\": short}. Opening bid is usually 1; use up to 40% of fair value to skip the boring part when nominating a player we do NOT want."},
                {"role": "user", "content": json.dumps(ctx)}], model=FAST, max_tokens=600, timeout=15, retries=0)
            name = r.get("player"); opening = int(r.get("opening", 1) or 1)
            if name and norm(name) in self.values and norm(name) not in self.drafted:
                v = self.values[norm(name)]
                mx_self, _ = self.my_max({"name": name, "pos": v["pos"]}, teams, my_cash)
                opening = max(1, min(opening, int(v["fair"] * 0.4), my_cash - (self.open_slots() - 1), max(1, mx_self)))
                self.log(f"LLM nomination: {name} @${opening} ({r.get('why')})")
                return name, opening
            self.log(f"LLM nomination invalid ({r}); using rule")
        except Exception as ex:
            self.log(f"LLM nomination error: {str(ex)[:120]}; using rule")
        return rule

    def rule_nomination(self, avail, teams, my_cash):
        slots = self.open_slots()
        c = self.my_counts()
        # endgame: fill what we need
        if slots <= 2:
            for pos in ("K", "DST"):
                if c[pos] == 0:
                    cand = [v for v in avail if v["pos"] == pos]
                    if cand:
                        return cand[0]["name"], 1
        # early/mid: nominate the most expensive player we don't plan to buy (rank<=6, or QB/TE we don't want)
        for v in avail:
            mx, _ = self.my_max({"name": v["name"], "pos": v["pos"]}, teams, my_cash)
            if v["expect"] > mx + 5:
                return v["name"], max(1, min(int(v["fair"] * 0.3), max(1, mx)))
        # otherwise top available
        return avail[0]["name"], 1

    # ---------- main loop ----------
    def run(self, max_minutes=240):
        pg = self.page
        last_bid_at = 0.0
        my_last_bid_amt = 0
        while time.time() - self.start < max_minutes * 60:
            try:
                st = pg.evaluate(JS_STATE)
                self.parse_fail = 0
            except Exception as ex:
                self.parse_fail += 1
                self.log(f"state read failed ({self.parse_fail}): {str(ex)[:100]}")
                if self.parse_fail >= 6:
                    self.log("HARD STOP: cannot read draft room"); return
                time.sleep(1); continue
            if st.get("reconnect"):
                self.log("duplicate-connection dialog: clicking Reconnect")
                try:
                    pg.locator("button:has-text('Reconnect')").first.click(timeout=2000); time.sleep(4)
                except Exception as ex:
                    self.log(f"reconnect click failed: {str(ex)[:80]}; reloading"); pg.reload(); time.sleep(8)
                continue
            if st.get("modal"):
                pg.evaluate("() => document.querySelectorAll('.player-card-container, .lightbox').forEach(e=>e.remove())")
            teams = st["teams"]
            me = next((t for t in teams if t["own"]), None)
            self.ticks += 1
            if me and (self.ticks == 3 or self.ticks % 40 == 0):
                self.sync_roster()
                self.backfill_from_activity(st)
            # watchdog: screenshot every 60s; if the clock text has not changed for 45s, the page is probably frozen -> reload
            now_t = time.time()
            clock_sig = (st.get("header"), st.get("clock"), st.get("cur"))
            if clock_sig != getattr(self, "last_sig", None):
                self.last_sig = clock_sig; self.last_sig_t = now_t
            if now_t - getattr(self, "last_shot", 0) > 60:
                self.last_shot = now_t
                try:
                    pg.screenshot(path=str(LOG_DIR / "live_room_latest.png"))
                except Exception:
                    pass
                self.log(f"heartbeat: {st.get('header')} clock={st.get('clock')} cur={st.get('cur')} nominee={st.get('nominee') and st['nominee']['name']} frozen_for={int(now_t - getattr(self, 'last_sig_t', now_t))}s")
            if now_t - getattr(self, "last_sig_t", now_t) > 45 and now_t - getattr(self, "last_reload", 0) > 120:
                self.log("clock frozen for 45s; reloading the room")
                self.last_reload = now_t
                try:
                    pg.reload(); time.sleep(8)
                except Exception as ex:
                    self.log(f"reload failed: {str(ex)[:80]}")
                continue
            if not me or not teams:
                if st.get("done"):
                    self.log("draft complete"); break
                if time.time() - getattr(self, "last_wait_log", 0) > 60:
                    self.log(f"waiting for draft room (title={st.get('title')!r}, teams={len(teams)})")
                    self.last_wait_log = time.time()
                    if "not found" in (st.get("title") or "").lower() or len(pg.locator("body").inner_text()) < 200:
                        self.log("room page looks dead; reloading"); pg.reload(); time.sleep(8)
                time.sleep(1); continue
            my_cash = me["cash"]
            header = st["header"]
            mpk = re.search(r"PK (\d+)", header or "")
            if mpk:
                self.pick_no = int(mpk.group(1))
            nominee = st["nominee"]
            cur = self.parse_cur(st["cur"])
            hb_amt, hb_team = self.high_bidder(st["hist"])

            # detect sale: nominee changed or header advanced -> previous nominee sold to previous high bidder
            if self.last_nominee and (not nominee or norm(nominee["name"]) != norm(self.last_nominee["name"])) and self.last_hist:
                amt, team = self.high_bidder(self.last_hist)
                if amt is not None:
                    self.record_sale(self.last_nominee, amt, team)
            self.last_nominee = nominee
            self.last_hist = st["hist"]

            if header != self.last_header:
                # draft reset by the commissioner: pick number went backwards -> forget everything we recorded
                m_new = re.search(r"PK (\d+)", header or ""); m_old = re.search(r"PK (\d+)", self.last_header or "")
                if m_new and m_old and int(m_new.group(1)) < int(m_old.group(1)):
                    self.log(f"DRAFT RESET detected ({self.last_header} -> {header}); clearing state")
                    self.drafted = {}; self.my = []; self.alloc = sorted(ALLOCATION, reverse=True); self.sales_seen = set()
                    self.last_nominee = None; self.last_hist = None
                    self.save_state()
                self.log(f"--- {header} | cash ${my_cash} | roster {len(self.my)}/{ROSTER_SIZE} | infl {self.inflation(teams):.2f}")
                self.last_header = header
                self.last_header_change = time.time()
                my_last_bid_amt = 0
            idle = time.time() - getattr(self, "last_header_change", self.start)
            if (len(self.my) >= ROSTER_SIZE and idle > 180) or (len(self.drafted) >= ROSTER_SIZE * len(teams) - 1 and idle > 60) or (idle > 900 and len(self.drafted) > 0):
                self.log(f"no pick activity for {int(idle)}s with roster {len(self.my)}/{ROSTER_SIZE}; ending")
                break

            if len(self.my) >= ROSTER_SIZE or st.get("done"):
                self.log("roster full or draft complete; nothing left to do"); break

            # draft-room chat: reply to direct mentions when the room is quiet (never during a live bid clock under 15s)
            try:
                _ck = st.get("clock") or ""
                self.room_chat(st, secs_hint=(int(_ck.split(":")[1]) if re.match(r"^\d+:\d+$", _ck) else 99))
            except Exception as ex:
                self.log(f"room chat error: {str(ex)[:80]}")

            # my nomination turn (debounced: must be observed on two consecutive ticks)
            if st["myTurn"] and not nominee:
                self.turn_ticks = getattr(self, "turn_ticks", 0) + 1
                if self.turn_ticks >= 6:
                    name, opening = self.choose_nomination(teams, my_cash)
                    ok = self.nominate(name, opening)
                    tries = 0
                    while ok == "drafted" and tries < 3:
                        tries += 1
                        name, opening = self.rule_nomination(self.available(80), teams, my_cash)
                        ok = self.nominate(name, opening)
                    if ok == "drafted":
                        ok = False
                    if not ok:
                        avail = self.available(80)
                        rn, ro = self.rule_nomination(avail, teams, my_cash)
                        if norm(rn) != norm(name):
                            ok = self.nominate(rn, ro)
                        if not ok:
                            # last resort: nominate whatever the first visible Select button is (never leave it to ESPN autopick)
                            try:
                                b = self.page.locator("button.Button--select:visible").first
                                if b.count():
                                    b.click(timeout=1500); time.sleep(0.8)
                                    stx = self.page.evaluate(JS_STATE)
                                    if stx["nominee"]:
                                        self.page.fill("#bid__input", "1", timeout=1000)
                                        self.page.locator("button.bid-player__button:has-text('ominate')").first.click(timeout=2000)
                                        self.log(f"NOMINATED (last resort) {stx['nominee']['name']} at $1")
                            except Exception as ex:
                                self.log(f"last-resort nomination failed: {str(ex)[:100]}")
                    time.sleep(1.5)
                continue
            else:
                self.turn_ticks = 0

            # bidding
            if nominee and cur is not None:
                clock = st["clock"] or "00:00"
                try:
                    secs = int(clock.split(":")[0]) * 60 + int(clock.split(":")[1])
                except Exception:
                    secs = 99
                i_am_high = hb_team == TEAM_NAME
                mx, why = self.my_max(nominee, teams, my_cash)
                if not i_am_high and cur < mx and self.open_slots() > 0:
                    nxt = cur + 1
                    # snipe: bid late unless the room is moving fast (many bids) - then respond promptly
                    fast_room = len(st["hist"]) >= 3 and secs <= 12
                    if secs <= 6 or fast_room or (self.practice and secs <= 8):
                        if time.time() - last_bid_at > 0.6 and nxt != my_last_bid_amt:
                            ok = self.place_bid(nxt, cur)
                            last_bid_at = time.time(); my_last_bid_amt = nxt
                            self.log(f"BID ${nxt} on {nominee['name']} ({nominee.get('pos')}) cur=${cur} by {hb_team} clock={clock} max=${mx} [{why}] ok={ok}")
                            self.jl(event="bid", player=nominee["name"], amount=nxt, max=mx, why=why, clock=clock)
                elif not i_am_high and cur >= mx and nominee and norm(nominee["name"]) not in self.sales_seen:
                    self.sales_seen.add(norm(nominee["name"]))
                    self.log(f"pass on {nominee['name']} cur=${cur} >= max=${mx} [{why}]")
            time.sleep(0.5)
        self.log(f"engine end: roster={[(p['name'], p['paid']) for p in self.my]} spent={sum(p['paid'] for p in self.my)}")


# ---------- launchers ----------
def start_practice(context, seat=3):
    page = context.new_page()
    page.goto("https://fantasy.espn.com/football/mockdraftlobby", wait_until="domcontentloaded")
    time.sleep(5)
    page.locator("button:has-text('Practice Draft')").first.click()
    page.locator("text=Select Draft Position").first.wait_for(timeout=15000)
    page.evaluate("(s) => { const els=[...document.querySelectorAll('button,div,span,label,li')].filter(e=>e.textContent.trim()===String(s) && e.offsetParent); if(els.length) els[els.length-1].click(); }", seat)
    time.sleep(0.5)
    with context.expect_page(timeout=30000) as new_page_info:
        page.locator("button:has-text('Start Practice Draft')").first.click()
    room = new_page_info.value
    room.wait_for_load_state("domcontentloaded")
    time.sleep(8)
    return room


def open_live(context, wait_minutes=90):
    """Get into the real draft room. Tries the league page's draft button, then the direct URL, until it works."""
    page = context.new_page()
    deadline = time.time() + wait_minutes * 60
    swid = None
    try:
        swid = json.loads((ROOT / "data" / "espn_cookies.json").read_text())["SWID"]
        if not swid.startswith("{"):
            swid = "{" + swid + "}"
    except Exception:
        pass
    attempt = 0
    while time.time() < deadline:
        attempt += 1
        try:
            page.goto(f"https://fantasy.espn.com/football/league?leageId={LEAGUE_ID}&leagueId={LEAGUE_ID}", wait_until="domcontentloaded")
            time.sleep(6)
            btn = page.locator("a:has-text('Draft Room'), button:has-text('Draft Room'), a:has-text('Join Draft'), button:has-text('Join Draft'), a:has-text('Enter Draft'), button:has-text('Enter Draft')").first
            if btn.count() and btn.is_visible():
                print(f"[open_live] clicking '{btn.inner_text().strip()}'", flush=True)
                try:
                    with context.expect_page(timeout=20000) as npi:
                        btn.click()
                    room = npi.value
                except Exception:
                    room = page
                room.wait_for_load_state("domcontentloaded"); time.sleep(8)
                if "draft" in room.url and "not found" not in room.locator("body").inner_text()[:600].lower():
                    return room
            url = f"https://fantasy.espn.com/football/draft?leagueId={LEAGUE_ID}&seasonId=2026&teamId=8" + (f"&memberId={swid}" if swid else "")
            page.goto(url, wait_until="domcontentloaded"); time.sleep(8)
            body = page.locator("body").inner_text()[:800].lower()
            if "page not found" not in body and ("pk " in body or "drafting in" in body or "draft" in page.title().lower()):
                return page
            print(f"[open_live] attempt {attempt}: room not open yet ({page.url[:60]})", flush=True)
        except Exception as ex:
            print(f"[open_live] attempt {attempt} error: {str(ex)[:120]}", flush=True)
        time.sleep(30)
    raise RuntimeError("draft room never opened")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--practice", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--attach", action="store_true", help="attach to an already-open draft tab in the OpenClaw Brave (CDP)")
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--seat", type=int, default=3)
    ap.add_argument("--profile", choices=["dedicated", "openclaw"], default="dedicated")
    a = ap.parse_args()
    if a.attach or a.profile == "openclaw":
        from bot.browser import Browser
        with Browser() as b:
            if a.attach:
                room = [p for p in b.context.pages if "draft" in p.url][0]
            elif a.practice:
                room = start_practice(b.context, a.seat)
            else:
                room = open_live(b.context)
            Engine(room, practice=a.practice, llm=not a.no_llm).run()
    else:
        from bot.draft_browser import DraftBrowser
        with DraftBrowser() as db:
            if a.practice:
                room = start_practice(db.context, a.seat)
            else:
                room = open_live(db.context)
            Engine(room, practice=a.practice, llm=not a.no_llm).run()


if __name__ == "__main__":
    main()
