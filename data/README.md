# Local runtime data

Only this README is tracked. Restore the deployment's data securely outside GitHub when moving the bot.

Inputs referenced by the code include `espn_players.json`, `all_players_2026.json`, `pro_teams.json`, `bye_weeks.json`, `manager_profiles.json`, `members.json`, and the generated `draft_plan.json`. Some inputs are season- or league-specific. PFF projection caches and historical draft inputs may also be needed by particular commands.

Generated state includes scheduler/chat/trade/injury state, member memory, evidence caches, and browser profiles. ESPN session cookies are also stored here. These files are deliberately ignored; do not force-add them to Git.

See `bot/plan.py`, `bot/values.py`, and the runbook for input consumers. No automatic clean-install data bootstrap is provided.
