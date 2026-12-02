#!/usr/bin/env bash
# Block until a new Stop or Notification marker (idle_prompt ignored) appears after the last send; prints it. Usage: wait-turn.sh <run-id> [timeout-s=600]
# A printed *-notification-permission_prompt.json means a menu waits for key.sh; *-stop.json means the turn ended.
set -euo pipefail; . "$(dirname "$0")/common.sh"; need_id "${1:-}"
id="$1"; timeout="${2:-600}"; run="$RUNS/$id"
base="$(cat "$run/.stop-baseline" 2>/dev/null || echo 0)"
for ((t=0; t<timeout; t++)); do
  n="$(turn_markers "$run" | wc -l)"
  [ "$n" -gt "$base" ] && { turn_markers "$run" | tail -1; exit 0; }
  sleep 1
done
echo "timeout after ${timeout}s" >&2; exit 1
