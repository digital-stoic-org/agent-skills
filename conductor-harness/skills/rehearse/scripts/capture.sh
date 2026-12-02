#!/usr/bin/env bash
# Save and print the current screen. Usage: capture.sh <run-id> [label]
set -euo pipefail; . "$(dirname "$0")/common.sh"; need_id "${1:-}"
id="$1"; f="$RUNS/$id/screens/$(date +%H%M%S)${2:+-$2}.txt"
tx "$id" capture-pane -p -t "$TMUX_SESSION" | tee "$f"
