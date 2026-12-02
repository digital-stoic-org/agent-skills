#!/usr/bin/env bash
# Send tmux key names (menus, permissions): 1, Enter, Escape, Down... Resets the wait baseline. Usage: key.sh <run-id> <key>...
set -euo pipefail; . "$(dirname "$0")/common.sh"; need_id "${1:-}"
id="$1"; shift; run="$RUNS/$id"
turn_markers "$run" | wc -l > "$run/.stop-baseline"
tx "$id" send-keys -t "$TMUX_SESSION" "$@"
