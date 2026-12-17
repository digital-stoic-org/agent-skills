#!/usr/bin/env bash
# Save and print the current screen. Usage: capture.sh <run-id> [label]
set -euo pipefail; . "$(dirname "$0")/common.sh"; need_id "${1:-}"
ms=$(date +%s%3N); case "$ms" in *N) ms=$(( $(date +%s) * 1000 ));; esac   # epoch ms; BSD date has no %N
id="$1"; f="$RUNS/$id/screens/${ms}${2:+-$2}.txt"
tx "$id" capture-pane -p -t "$TMUX_SESSION" | tee "$f"
