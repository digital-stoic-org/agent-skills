#!/usr/bin/env bash
# Watch a run without disturbing the driver. Usage: watch.sh [run-id] [attach|snap] [interval-s=1]
#   attach (default): read-only tmux client, keeps the 200x50 size. Detach: Ctrl-b d.
#   snap: refreshes the last 40 screen lines + latest markers, no tmux client. Quit: Ctrl-c.
# run-id defaults to the most recent run. ONCE=1 prints one snapshot and exits (snap mode).
set -euo pipefail; . "$(dirname "$0")/common.sh"
id="${1:-$(ls -1 "$RUNS" | grep -E '^[0-9]{8}-[0-9]{6}$' | tail -1)}"; mode="${2:-attach}"; every="${3:-1}"
need_id "$id"; run="$RUNS/$id"
docker inspect "$(cname "$id")" >/dev/null 2>&1 || { echo "container $(cname "$id") not running" >&2; exit 1; }
case "$mode" in
  attach)
    if docker exec "$(cname "$id")" tmux -L "$TMUX_SOCK" -V >/dev/null && \
       docker exec -it "$(cname "$id")" tmux -L "$TMUX_SOCK" attach -t "$TMUX_SESSION" -f read-only,ignore-size; then :
    else
      echo "attach -f failed, falling back to -r (read-only, may resize)" >&2
      docker exec -it "$(cname "$id")" tmux -L "$TMUX_SOCK" attach -r -t "$TMUX_SESSION"
    fi ;;
  snap)
    while :; do
      out="$(tx "$id" capture-pane -p -t "$TMUX_SESSION" | grep -v '^[[:space:]]*$' | tail -40)"
      marks="$(ls -1 "$run/markers" | tail -5 | sed -E 's/^([0-9]{10})[0-9]*-/\1 /' | while read -r s ev; do echo "$(date -d "@$s" +%H:%M:%S) $ev"; done)"
      [ "${ONCE:-0}" = 1 ] || clear
      printf '== %s  %s ==\n%s\n-- markers (last 5) --\n%s\n' "$id" "$(date +%H:%M:%S)" "$out" "$marks"
      [ "${ONCE:-0}" = 1 ] && break
      sleep "$every"
    done ;;
  *) echo "mode: attach|snap" >&2; exit 2 ;;
esac
