#!/bin/zsh
# Opens the KMI League draft room in the dedicated profile and runs the engine. Relaunches on crash until 13:00.
cd "/Users/akhilghosh/OhMyGhosh Fantasy Bot" || exit 1
mkdir -p logs
while true; do
  now=$(date +%H%M)
  if [ -z "$REHEARSAL" ] && [ "$now" -gt 1300 ]; then echo "$(date) past 13:00, stopping" >> logs/live_launcher.log; exit 0; fi
  echo "$(date) launching engine" >> logs/live_launcher.log
  out="logs/live_draft_$(date +%H%M%S).out"
  ln -sf "$(basename "$out")" logs/live_draft.out
  .venv/bin/python -m bot.draft --live >> "$out" 2>&1
  code=$?
  echo "$(date) engine exited code=$code ($out)" >> logs/live_launcher.log
  if grep -q "engine end\|draft complete" "$out" 2>/dev/null; then exit 0; fi
  sleep 15
done
