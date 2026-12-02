"""ESPN Fantasy API client (cookie auth). Reads via lm-api-reads, writes via lm-api-writes."""
import json, os, time
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent.parent
COOKIE_FILE = ROOT / "data" / "espn_cookies.json"
SEASON = int(os.environ.get("SEASON", "2026"))
READ = "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl"
WRITE = "https://lm-api-writes.fantasy.espn.com/apis/v3/games/ffl"
FAN = "https://fan.api.espn.com/apis/v2/fans"

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36"


def refresh_cookies_from_browser():
    """Pull espn_s2 + SWID out of the running Brave (CDP) and cache them."""
    from bot.browser import Browser
    with Browser() as b:
        ck = b.cookies("espn.com")
    if "espn_s2" not in ck or "SWID" not in ck:
        raise RuntimeError("ESPN not logged in: run scripts/espn_login.py")
    out = {"espn_s2": ck["espn_s2"], "SWID": ck["SWID"], "saved_at": time.time()}
    COOKIE_FILE.parent.mkdir(exist_ok=True)
    COOKIE_FILE.write_text(json.dumps(out))
    os.chmod(COOKIE_FILE, 0o600)
    return out


def load_cookies():
    if COOKIE_FILE.exists():
        return json.loads(COOKIE_FILE.read_text())
    return refresh_cookies_from_browser()


class ESPN:
    def __init__(self, league_id=None, season=SEASON):
        self.league_id = league_id or os.environ.get("LEAGUE_ID")
        self.season = season
        ck = load_cookies()
        self.swid = ck["SWID"] if ck["SWID"].startswith("{") else "{" + ck["SWID"] + "}"
        self.client = httpx.Client(
            cookies={"espn_s2": ck["espn_s2"], "SWID": self.swid},
            headers={"User-Agent": UA, "Accept": "application/json"},
            timeout=30,
        )

    # ---- generic ----
    def _get(self, url, params=None, headers=None, retry=True):
        r = self.client.get(url, params=params, headers=headers)
        if r.status_code in (401, 403) and retry:
            refresh_cookies_from_browser()
            self.__init__(self.league_id, self.season)
            return self._get(url, params, headers, retry=False)
        r.raise_for_status()
        return r.json()

    def _post(self, url, body, params=None):
        r = self.client.post(url, params=params, json=body,
                             headers={"Content-Type": "application/json", "Referer": "https://fantasy.espn.com/"})
        if r.status_code >= 400:
            raise RuntimeError(f"POST {url} -> {r.status_code}: {r.text[:500]}")
        return r.json() if r.text else {}

    # ---- discovery ----
    def my_fantasy_teams(self):
        """All fantasy entries for this SWID across games."""
        d = self._get(f"{FAN}/{self.swid}", params={"displayEvents": "true", "displayNow": "true", "source": "ESPN.com"})
        out = []
        for p in d.get("preferences", []):
            e = p.get("metaData", {}).get("entry", {})
            if e:
                out.append({"game": e.get("abbrev") or p.get("typeId"), "entryId": e.get("entryId"),
                            "entryName": e.get("entryName"), "seasonId": e.get("seasonId"),
                            "groups": [{"groupId": g.get("groupId"), "groupName": g.get("groupName"), "draftDate": g.get("draftDate"), "groupType": g.get("groupType")} for g in e.get("groups", [])]})
        return out

    # ---- league reads ----
    def league(self, views=("mSettings", "mTeam", "mRoster", "mDraftDetail", "mStatus")):
        return self._get(f"{READ}/seasons/{self.season}/segments/0/leagues/{self.league_id}",
                         params=[("view", v) for v in views])

    def view(self, view, extra_params=None, filter_=None, fresh=False):
        params = [("view", view)] + list((extra_params or {}).items())
        headers = {"x-fantasy-filter": json.dumps(filter_)} if filter_ else None
        if fresh:
            params.append(('_', str(time.time_ns())))
            headers = {**(headers or {}), 'Cache-Control': 'no-cache', 'Pragma': 'no-cache'}
        return self._get(f"{READ}/seasons/{self.season}/segments/0/leagues/{self.league_id}", params=params, headers=headers)

    def players(self, filter_, view="kona_player_info"):
        return self._get(f"{READ}/seasons/{self.season}/segments/0/leagues/{self.league_id}",
                         params={"view": view}, headers={"x-fantasy-filter": json.dumps(filter_)})

    def communication(self, topic_types=None, limit=200):
        """League chat / message board (kona_league_communication)."""
        f = {"topics": {"limit": limit, "sortMessageDate": {"sortPriority": 1, "sortAsc": False}}}
        if topic_types:
            f["topics"]["filterType"] = {"value": topic_types}
        return self.view("kona_league_communication", filter_=f)

    # ---- writes ----
    def transaction(self, body):
        return self._post(f"{WRITE}/seasons/{self.season}/segments/0/leagues/{self.league_id}/transactions/", body)


# ---------- roster / transaction writes (ESPN lm-api-writes) ----------
TEAM_ID = int(os.environ.get("TEAM_ID", "8"))
SLOT = {"QB": 0, "RB": 2, "WR": 4, "TE": 6, "FLEX": 23, "DST": 16, "K": 17, "BE": 20, "IR": 21}
SLOT_NAME = {v: k for k, v in SLOT.items()}
POS = {1: "QB", 2: "RB", 3: "WR", 4: "TE", 5: "K", 16: "DST"}


class ESPNWrites(ESPN):
    def _tx(self, tx_type, items, scoring_period, execution="EXECUTE"):
        body = {"isLeagueManager": False, "teamId": TEAM_ID, "type": tx_type, "memberId": self.swid,
                "scoringPeriodId": scoring_period, "executionType": execution, "items": items}
        return self.transaction(body)

    def set_lineup(self, moves, scoring_period):
        """moves: list of (playerId, fromSlotId, toSlotId)."""
        items = [{"playerId": pid, "type": "LINEUP", "fromLineupSlotId": a, "toLineupSlotId": b} for pid, a, b in moves]
        return self._tx("ROSTER", items, scoring_period)

    def add_drop(self, add_id, drop_id=None, scoring_period=None, to_slot=20, waiver=False, bid=0):
        items = [{"playerId": add_id, "type": "ADD", "toTeamId": TEAM_ID, "toLineupSlotId": to_slot}]
        if drop_id:
            items.append({"playerId": drop_id, "type": "DROP", "fromTeamId": TEAM_ID})
        body = {"isLeagueManager": False, "teamId": TEAM_ID, "type": "WAIVER" if waiver else "FREEAGENT", "memberId": self.swid,
                "scoringPeriodId": scoring_period, "executionType": "EXECUTE", "items": items}
        if waiver:
            body["bidAmount"] = bid
        return self.transaction(body)

    def drop(self, drop_id, scoring_period):
        # ESPN's frontend uses ROSTER for standalone drops; FREEAGENT requires an ADD item.
        return self._tx("ROSTER", [{"playerId": drop_id, "type": "DROP", "fromTeamId": TEAM_ID}], scoring_period)

    def propose_trade(self, other_team_id, give_ids, get_ids, scoring_period):
        items = [{"playerId": pid, "type": "TRADE", "fromTeamId": TEAM_ID, "toTeamId": other_team_id} for pid in give_ids]
        items += [{"playerId": pid, "type": "TRADE", "fromTeamId": other_team_id, "toTeamId": TEAM_ID} for pid in get_ids]
        body = {"isLeagueManager": False, "teamId": TEAM_ID, "type": "TRADE_PROPOSAL", "memberId": self.swid,
                "scoringPeriodId": scoring_period, "executionType": "EXECUTE", "items": items, "teamsInvolved": [TEAM_ID, other_team_id]}
        return self.transaction(body)

    # ---------- reads used in-season ----------
    def my_roster(self, scoring_period=None, fresh=False):
        params = {"scoringPeriodId": scoring_period} if scoring_period else None
        L = self.view("mRoster", extra_params=params, **({'fresh': True} if fresh else {}))
        t = next(t for t in L["teams"] if t["id"] == TEAM_ID)
        out = []
        for e in t["roster"]["entries"]:
            p = e["playerPoolEntry"]["player"]
            proj = None
            for s in p.get("stats", []):
                if s.get("statSourceId") == 1 and s.get("seasonId", self.season) == self.season and s.get("statSplitTypeId") == 1 and s.get("scoringPeriodId") == (scoring_period or s.get("scoringPeriodId")):
                    proj = s.get("appliedTotal")
            out.append({"id": p["id"], "name": p["fullName"], "pos": POS.get(p.get("defaultPositionId")), "slot": e["lineupSlotId"],
                        "slot_name": SLOT_NAME.get(e["lineupSlotId"], e["lineupSlotId"]), "eligible": p.get("eligibleSlots"),
                        "injury": p.get("injuryStatus"), "proTeam": p.get("proTeamId"), "proj": proj,
                        "proj_season": next((s.get("appliedTotal") for s in p.get("stats", []) if s.get("statSourceId") == 1 and s.get("statSplitTypeId") == 0 and s.get("seasonId", self.season) == self.season), None),
                        "droppable": p.get("droppable", False),
                        "locked": e.get("lineupLocked") or e["playerPoolEntry"].get("lineupLocked")})
        return out

    def transactions(self):
        L = self.view("mTransactions2")
        return L.get("transactions", []) or []

    def season_ranks(self):
        """Rank the full current-season player pool, not just our roster plus free agents."""
        data = self.players({"players": {"limit": 2000, "offset": 0,
                             "sortPercOwned": {"sortPriority": 1, "sortAsc": False},
                             "filterSlotIds": {"value": [0, 2, 4, 6, 16, 17, 23]}}})
        projections = []
        for entry in data.get("players", []):
            p = entry["player"]
            points = next((s.get("appliedTotal") for s in p.get("stats", [])
                           if s.get("statSourceId") == 1 and s.get("statSplitTypeId") == 0
                           and s.get("seasonId", self.season) == self.season), None)
            if points is not None:
                projections.append((p["id"], points))
        if len(projections) < 40:
            raise RuntimeError("Insufficient season projections to enforce top-40 protection")
        return {pid: rank for rank, (pid, _) in enumerate(sorted(projections, key=lambda x: -x[1]), 1)}

    def pending(self):
        L = self.view("mPendingTransactions")
        return L.get("pendingTransactions", []) or []

    def free_agents(self, positions=(1, 2, 3, 4, 5, 16), limit=60, scoring_period=None):
        f = {"players": {"filterStatus": {"value": ["FREEAGENT", "WAIVERS"]}, "filterSlotIds": {"value": [0, 2, 4, 6, 16, 17, 23]},
                         "limit": limit, "offset": 0, "sortPercOwned": {"sortPriority": 1, "sortAsc": False},
                         "filterRanksForScoringPeriodIds": {"value": [scoring_period or 1]}}}
        d = self.players(f)
        out = []
        for pl in d["players"]:
            p = pl["player"]
            out.append({"id": p["id"], "name": p["fullName"], "pos": POS.get(p.get("defaultPositionId")), "status": pl.get("status"),
                        "injury": p.get("injuryStatus"), "pct_owned": (p.get("ownership") or {}).get("percentOwned"),
                        "proj_season": next((s["appliedTotal"] for s in p.get("stats", []) if s.get("statSourceId") == 1 and s.get("statSplitTypeId") == 0 and s.get("seasonId", self.season) == self.season), None),
                        "proj_week": next((s["appliedTotal"] for s in p.get("stats", []) if s.get("statSourceId") == 1 and s.get("statSplitTypeId") == 1 and s.get("seasonId", self.season) == self.season and s.get("scoringPeriodId") == (scoring_period or 1)), None)})
        return out


def _trade_response(self, tx_id, accept, scoring_period=1, comment=""):
    body = {"isLeagueManager": False, "teamId": TEAM_ID, "type": "TRADE_ACCEPT" if accept else "TRADE_DECLINE", "memberId": self.swid,
            "scoringPeriodId": scoring_period, "executionType": "EXECUTE", "comment": comment, "relatedTransactionId": tx_id}
    return self.transaction(body)


ESPNWrites.decline_trade = lambda self, tx_id, scoring_period=1: _trade_response(self, tx_id, False, scoring_period)
ESPNWrites.accept_trade = lambda self, tx_id, scoring_period=1: _trade_response(self, tx_id, True, scoring_period)
