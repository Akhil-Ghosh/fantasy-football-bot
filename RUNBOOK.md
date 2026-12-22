# AUTOBOTS runbook

## December 22 post-elimination personality

- Conversation context now checks finalized prior-matchup WINNERS_BRACKET losses directly from ESPN. Current consolation games cannot erase championship elimination, and regular-season losses do not activate this mood.
- Verified2026 result: AUTOBOTS lost week15 to Phil BI149.04–140.90. Replies/chirps now use a deflated, bitterly disappointed, self-deprecating fantasy-football voice while still answering real questions accurately. No denial of elimination, manufactured blame or championship swagger; roster decisions remain unchanged.
- Automated lead/win victory-lap DMs are suppressed after championship elimination. Incoming DMs and league mentions still receive replies. No proactive elimination post was sent during setup; the example is an unsent preview.
- Added6 postseason tests (68 total passing). Also corrected an older Tuesday-dependent test that reached a live trade-write endpoint; ESPN rejected that attempt after the deadline. Regression suite was rerun with ESPN writes blocked.

## December 2 response and verification repair

- December1 trade failure was a truncated900-token response with816 reasoning tokens, not an ESPN trade-write failure. The existing scheduled retry later succeeded. Trade proposals now start with4000 output tokens; structured calls reject empty, incomplete, non-object, or length-truncated output and retry within the existing bounded retry count, increasing the budget up to12000. Malformed responses never become decisions. Logs include finish reason, token budget, and attempt number.
- Proposal structure (team ID and unique, nonempty player-name lists) is validated before any trade write. Unsupported or invalid output fails closed; it is not silently interpreted as an empty proposal list.
- Roster reads used for lineup decisions and transaction confirmation request fresh URLs with no-cache headers. Drop/lineup confirmation allows four reads with1/2/3-second pauses for propagation; verification never resubmits the write. An empty or still-unpropagated roster remains an explicit failure. A subsequent scheduled run still uses current live state, not a replay of the old transaction.
- December1 IR drop alert was followed by a later successful Higgins activation. The old one-read verification is replaced; no new roster moves or trades were submitted during December2 repair verification.
- Verification:62 regression tests, a live fresh-roster read, lineup dry run, and a live-model UNSENT trade proposal under an ESPN `_post` write barrier. Both15-minute scheduler and2-minute DM watcher restored afterward.

## November 22 healthy-IR repair

- Every news poll checks for healthy/ineligible players occupying IR, even without a new injury-status change. Acquisition reviews resolve IR legality first.
- If activation needs space, the lineup planner can drop only lower-season-projection, unlocked, droppable bench players outside the global top40, not involved in any pending transaction and not selected to start. This automatic cleanup requires explicit redraft settings and known rankings. With no safe opening it fails for owner review; it never drops protected players to force activation.
- Drop results are re-read before activation. If a later lineup write fails, the next poll sees the existing opening and retries; transactions are not blindly repeated.
- Failed pregame and weekly passes remain retryable. Tuesday lineup/waiver/trade components track their own success so retries do not repeat completed components.
- Game-day news polls revisit unlocked zero-projection/out starters, including bye-week holes, via normal bounded waiver review (hourly after success; next tick after failure). Locked players are untouched.
- Optional `ALERT_TELEGRAM_TARGET` enables owner-only notifications through `OPENCLAW_BIN message send`, bounded to20 seconds and once per failed step per hour after successful delivery. Failed notification attempts are logged and retried on the next failure. Local `alerts.jsonl` remains the audit trail.
- Regression tests plus the saved pre-repair week11 roster replay verify Douglas drop selection, Hall IR-to-RB activation and Stevenson benching. Verification sends no live roster transactions.

Bot-run team **AUTOBOTS** (team 8) in ESPN **KMI League** (id 679963242). Account ohmyghosh.oc@gmail.com.
Project: `~/OhMyGhosh Fantasy Bot`. Secrets in `.env` (mode 600). Python env in `.venv`.

## Draft day (Fri Sep 4, 10:00 CDT)

- Sleep is blocked by launchd job `com.autobots.caffeinate` (KeepAlive `caffeinate -s -i -m`) and a pmset wake is scheduled for 09:40.
- launchd job `com.autobots.livedraft` fires **09:45** and runs `scripts/launch_live_draft.sh`, which runs
  `python -m bot.draft --live` in the bot's own Brave profile (`data/draft-profile`) and relaunches it on crash until 13:00.
- Watch it: `tail -f logs/live_draft.out` (every bid, pass, nomination, win). JSON journal in `logs/draft_live_*.jsonl`.
- Kill switch: `pkill -f "bot.draft"` then `launchctl bootout gui/$(id -u)/com.autobots.livedraft`. ESPN autopick then
  takes over with the dollar list saved under Edit Draft Strategy (values from `data/draft_plan.json`).
- Start it by hand: `./scripts/launch_live_draft.sh` (or `.venv/bin/python -m bot.draft --live`).
- Practice against ESPN auto teams with the exact league settings: `.venv/bin/python -m bot.draft --practice`.
- Plan and values: `DRAFT_PLAN.md`, `data/draft_plan.json` (regenerate with `python -m bot.plan`).

Draft engine rails (in `bot/draft.py`): allocation plan `ALLOCATION` (3 core / 4 mid / 9 fill), max single bid $80,
K/DST $2 cap and only late, QB $22 cap, second QB $3, second TE $2, keeps $1 per open slot, elite tier (rank 1-6) only at
95% of fair value, rank 7-25 at 106%, live inflation from remaining cash vs remaining value, snipes with clock under 5s.

## In-season

- launchd job `com.autobots.scheduler` runs `python -m bot.scheduler` every 15 minutes (stands down on draft day before 14:00).
  - Tue 07:00 lineup + waivers (+ trades when enabled), Wed 07:00 lineup, 75 min before every kickoff slot lineup,
    injury poll every tick on Thu/Sun/Mon and hourly otherwise (starter status change -> immediate lineup pass, OUT -> waiver look),
    chat poll hourly (replies to mentions of AUTOBOTS/bot, chirps on Joe Bajo and Doug Marcis transactions).
- launchd job `com.autobots.dmwatch` runs `python -m bot.dmwatch` every 2 minutes: replies to ESPN direct messages at once.
- Trade offers (every 2 minutes, via dmwatch): severity is graded in code from auction values (`grade()` in `bot/trades.py`). Underpays are declined on ESPN
  automatically and the manager gets a DM; extreme underpays get a roast (three candidates, funniest picked). No counters on underpays.
  Fair offers that clearly improve the starting lineup are ACCEPTED on ESPN after a second independent model review agrees; every decision is in `logs/actions.jsonl` (`trade_offer_eval`).
- Game days (Wed/Thu/Sun/Mon), every 15 min: if AUTOBOTS leads its live matchup by 15+ (and has 40+ points), it DMs the opponent once; when the win is final it DMs once more (`Chat.matchup_trash`).
- Conversation brain (`bot/brain.py`): every reply, DM, chirp and trade message is composed with per-member memory
  (`data/member_memory.json`: last 60 exchanges + rolling summary), hand-seeded facts + learned notes (`data/members.json`,
  e.g. Joe Bajo = Illinois fan), and live hooks via OpenRouter web search (college team result, news on the player involved,
  cached 12h in `data/hooks_cache.json`) plus the ESPN matchup/record snapshot. Sunday 9am: chirps at members whose college team lost.
  Add facts for a manager by editing `data/members.json` (`college` must be the team's full name, e.g. "Illinois Fighting Illini").
- Logs: `logs/scheduler.log` (what ran), `logs/actions.jsonl` (every roster move, chat post, trade), `logs/llm.jsonl` (every model call).
- Manual commands:
  - `python -m bot.lineup --dry-run` / `python -m bot.lineup --reason manual`
  - `python -m bot.waivers --dry-run`
  - `python -m bot.chat --show` / `python -m bot.chat --say "text"` / `python -m bot.chat --dry-run`
  - `python -m bot.news`
  - `python -m bot.trades --dry-run` (proposals) / `--incoming` (evaluate offers)
- Stop everything: `launchctl bootout gui/$(id -u)/com.autobots.scheduler`.

## Auth

- ESPN session cookies come from the OpenClaw Brave profile (CDP port 18800) and are cached in `data/espn_cookies.json`;
  a 401 triggers an automatic re-read from the browser. If ESPN logs out: `python scripts/espn_login.py`
  (Brave must be running with `--remote-debugging-port=18800 --user-data-dir=~/.openclaw/browser/openclaw/user-data`).
- launchd job `com.autobots.brave` keeps that Brave running (KeepAlive). Restart it with
  `launchctl kickstart -k gui/$(id -u)/com.autobots.brave`.
- OpenRouter key in `.env`. Models: `openai/gpt-5.6-luna` (draft, chat, fast), `openai/gpt-5.6-sol` (waivers, trades).
- PFF+ is logged in on that same Brave profile. `python -m bot.pff --week N` refreshes projections (season = week 0);
  values and lineups blend PFF 50/50 with ESPN. If PFF returns under 50 rows, the www.pff.com login has lapsed: log in again in that Brave window.

## October 22 roster repair

- Athlete-specific ESPN/RotoWire injury evidence is cached in `data/injury_evidence.json` for 6 hours. An IR tag alone never means season-ending.
- Confirmed current-season terminal injuries can be dropped automatically only in an explicitly non-keeper league, with ESPN droppable=true and no lock or pending transaction.
- The lineup optimizer now uses actual IR capacity and moves eligible temporary injuries into available IR slots. Healthy players are reactivated when capacity permits.
- Persistent bench/IR injuries get a roster review every 6 hours, in addition to starter status-change and Tuesday reviews.
- Waiver submissions now use executionType EXECUTE rather than the rejected PROCESS. Pending claims prevent duplicate submissions. Standalone drops use type ROSTER, as in ESPN’s own frontend. Live waiver-claim acceptance must be checked after normal scheduled operation; no pending waiver claim was created during repair. A live standalone drop and free-agent replacement were verified successfully.
- Top-40 drop protection uses the full current-season ESPN player pool; unavailable rankings fail closed for elective drops. Confirmed season-ending cleanup is separate from that projection guard.
- Errors propagate to scheduler FAILED, `data/scheduler_state.json` step_errors, and `logs/alerts.jsonl`, rather than appearing as ok []. Alerts are local files, not push notifications.
- Regression checks: `.venv/bin/python -m unittest discover -s tests -v` (25 tests at installation). Verification used an ESPN `_post` write barrier and live-data dry runs only.
- Original modules are retained under `backups/achane-fix-2026-10-22/`.

Live repair result (October 22): Achane dropped; Jadarian Price moved into IR; Harrison Butker added for Harrison Mevis and activated at K. Current roster was re-read from ESPN to verify the changes. The lineup optimizer now runs again after roster maintenance so replacements do not remain stranded on the bench.

## October 22 conversation repair

- All Brain-composed DM/league/trade/chirp text and draft recaps now use OpenRouter `google/gemini-4-argon` (`bot.llm.REPLY`). Structured roster/trade decisions and memory summarization retain their existing decision models.
- Shared personality is a snarky, sarcastic, hardass fantasy manager who answers the current question, explains real football judgments, and admits mistakes. No 160/220/280-character slicing or destructive long-word filtering remains.
- ESPN histories are sorted chronologically; own turns are normalized to AUTOBOTS. Exact latest incoming messages are a separate structured prompt field. Old unacknowledged messages before a later bot reply are not resurfaced as new questions. Failed DM sends do not consume unseen message IDs. Dry DM previews do not send, consume IDs, or write conversational memories.
- Each reply has a fresh ESPN roster for AUTOBOTS and the other manager plus recent verified roster actions. Old summaries cannot override current holdings. Foreign managers’ recent outgoing messages are no longer dumped into each reply’s context.
- PFF data is optional context for relevant football questions, never compulsory banter fuel. Voluntary chirps do not pull PFF data. Current-week full-PPR projections are independently timestamped, limited-coverage data; current access returns 10 players, not a full pool. Only matched players are supplied and missing players/grades are not invented. Projection source timestamps older than 48 hours are rejected; local successful caches refresh within 3 hours.
- Actual PFF stats/grades adapter requests only current-season completed weeks, caches for 6 hours, and refuses stale/older-season fallback. CURRENT BLOCKER: legacy Premium Stats endpoint returns HTTP403 invalid_client_token, explicitly requiring PFF Pro programmatic access; ordinary browser cookies do not authorize it. Developer entry point: https://developer.pff.com/ (official Restish/OAuth access via https://api.pff.com). No Pro/API credential is configured. Full Premium grades remain unavailable pending that access. No subscription purchase or login authorization was initiated.
- PFF client dependency: installed workspace skill scripts at `~/.openclaw/workspace/skills/pff-scraping/scripts`, override PFF_CLIENT_DIR if relocated. Installed `scrapling[fetchers]` extras needed by that client.
- Verification: 42 regression tests passed; exact Gemini model answered live-data UNSENT previews and a provider smoke test. Preview artifact: workspace/reports/fantasy-bot-gemini-previews-2026-10-22.json. No ESPN chat test posts sent. Both scheduled jobs restored, DM 120s and scheduler 900s.
- Legacy pff-scraping skill documentation needs a future update for the observed Pro-token restriction; it was not silently rewritten or published.
