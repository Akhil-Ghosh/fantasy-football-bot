"""Conservative, athlete-specific injury evidence. IR alone never means season-ending."""
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "injury_evidence.json"
OVERVIEW = "https://site.web.api.espn.com/apis/common/v3/sports/football/nfl/athletes/{pid}/overview"
INJURED = {"OUT", "DOUBTFUL", "INJURY_RESERVE"}


def redraft(settings):
    draft = settings.get("draftSettings", {})
    return all(draft.get(k) == 0 for k in ("keeperCount", "keeperCountFuture"))


def terminal_evidence(report, name, season):
    """Require a current-season, affirmative report about this athlete, not general league news."""
    published = str(report.get("published") or "")
    iso = re.search(r"\b(20\d{2})-(\d{2})-\d{2}", published)
    named = re.search(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b.*\b(20\d{2})\b", published)
    if iso:
        year_month = (int(iso[1]), int(iso[2]))
    elif named:
        year_month = (int(named[2]), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].index(named[1]) + 1)
    else:
        return False
    if not (season, 7) <= year_month < (season + 1, 7):
        return False
    text = " ".join(str(report.get(k) or "") for k in ("headline", "story", "description"))
    surname = name.split()[-1]
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if not re.search(rf"\b{re.escape(surname)}\b", sentence, re.I):
            continue
        if re.search(r"\b(not|isn't|won't be|avoided|avoid|could|might|may|possibly|potentially|potential|feared|concern)\b", sentence, re.I):
            continue
        if any(int(year) < season for year in re.findall(r"\b20\d{2}\b", sentence)):
            continue
        if re.search(r"\b(?:lost|out|done|ruled out) for (?:the )?(?:rest of (?:the )?)?season\b|\bseason[- ]ending\b", sentence, re.I):
            return True
        if re.search(rf"\b(?:out|done|sidelined)\b.*\b(?:rest|remainder) of (?:the )?{season}\b", sentence, re.I):
            return True
    return False


def enrich(roster, season, now=None):
    now = time.time() if now is None else now
    try:
        cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    except (ValueError, OSError):
        cache = {}
    result = []
    changed = False
    for player in roster:
        p = dict(player)
        p["season_ending"] = False
        if p.get("injury") in INJURED:
            key = f"{season}:{p['id']}"
            entry = cache.get(key, {})
            if now - entry.get("fetched_at", 0) > 6 * 3600:
                try:
                    response = httpx.get(OVERVIEW.format(pid=p["id"]), timeout=15)
                    response.raise_for_status()
                    report = response.json().get("rotowire") or {}
                    if not isinstance(report, dict):
                        report = {}
                    entry = {"fetched_at": now, "report": report, "source": OVERVIEW.format(pid=p["id"])}
                    cache[key] = entry
                    changed = True
                except (httpx.HTTPError, ValueError):
                    # Unknown/stale evidence must never cause an automatic drop.
                    entry = {}
            if now - entry.get("fetched_at", 0) <= 6 * 3600:
                report = entry.get("report", {})
                p["season_ending"] = terminal_evidence(report, p["name"], season)
                p["injury_report"] = {k: report.get(k) for k in ("headline", "story", "published")}
                p["injury_source"] = entry.get("source")
        result.append(p)
    if changed:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        temp = CACHE.with_suffix(".tmp")
        temp.write_text(json.dumps(cache))
        temp.replace(CACHE)
    return result


def capacities(settings):
    counts = settings.get("rosterSettings", {}).get("lineupSlotCounts", {})
    if not counts:
        raise RuntimeError("ESPN roster slot limits unavailable")
    return sum(int(v) for k, v in counts.items() if int(k) != 21), int(counts.get("21", 0))
