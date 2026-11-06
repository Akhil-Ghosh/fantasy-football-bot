# AUTOBOTS fantasy football bot

ESPN fantasy football automation for draft bidding, lineup management, injury review, waiver moves, trades, and contextual league-chat/DM replies. Runs on a Mac Mini using launchd and a managed Brave browser.

## Setup

Requires Python 3.12+, [uv](https://docs.astral.sh/uv/), Brave with remote debugging, an authenticated ESPN session, and an OpenRouter API key.

```sh
uv sync --locked
cp .env.example .env
mkdir -p data logs
```

Fill in `.env` locally. Connect Brave on `CDP_URL` and authenticate ESPN. See [RUNBOOK.md](RUNBOOK.md) for the existing deployment, schedules, commands, and known limitations.

**This is a source backup of an existing deployment, not a turnkey clean install.** Runtime data and league-specific inputs must be restored or prepared separately; see [data/README.md](data/README.md). The optional PFF grades integration also uses an external client adapter configured by `PFF_CLIENT_DIR`; subscription/API access must be verified separately.

## Verification

```sh
uv run python -m unittest discover -s tests -v
```

Tests use mocks and do not submit ESPN roster moves or messages. Before running any operational command, check its behavior in the runbook: scheduled jobs can make real roster changes, accept/decline trades, and post messages.

## Repository contents

- `bot/`: ESPN client, browser integration, decision engines, conversation brain, and schedulers.
- `scripts/`: browser login and draft utilities.
- `tests/`: roster and conversation regression checks.
- `RUNBOOK.md`, `DRAFT_PLAN.md`: deployment and draft documentation.

Credentials, cookies, browser profiles, logs, conversational memories, runtime caches, and local backups are excluded from version control. Existing Mac Mini launchd jobs are machine-local and are not installed by cloning this repo.
