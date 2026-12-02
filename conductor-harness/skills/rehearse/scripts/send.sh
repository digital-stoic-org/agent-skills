#!/usr/bin/env bash
# Type text then submit. Usage: send.sh <run-id> "text"   (ESC=1 sends Escape before Enter)
# Multi-line text arrives as a paste (<pasted_content>), as when a user pastes a prompt.
set -euo pipefail; . "$(dirname "$0")/common.sh"; need_id "${1:-}"
id="$1"; text="${2:?text}"; run="$RUNS/$id"
turn_markers "$run" | wc -l > "$run/.stop-baseline"
tx "$id" send-keys -t "$TMUX_SESSION" -l -- "$text"
sleep 0.5
[ "${ESC:-0}" = 1 ] && { tx "$id" send-keys -t "$TMUX_SESSION" Escape; sleep 0.2; }
tx "$id" send-keys -t "$TMUX_SESSION" Enter
