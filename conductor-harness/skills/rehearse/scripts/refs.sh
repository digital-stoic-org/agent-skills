#!/usr/bin/env bash
# List references with their seed; flag STALE when the upstream reference is no longer CURRENT. Usage: refs.sh
set -euo pipefail; . "$(dirname "$0")/common.sh"
G=/usr/bin/grep; [ -x "$G" ] || G=grep
for r in "$PROJECT"/references/*/*/README.md; do
  [ -f "$r" ] || continue
  d="$(dirname "$r")"; t="$(basename "$(dirname "$d")")"; id="$(basename "$d")"
  seed="$("$G" -m1 '^seed:' "$r" | cut -d' ' -f2-)"; flag=""
  cur="$(cat "$PROJECT/references/$t/CURRENT" 2>/dev/null || true)"
  [ "$id" = "$cur" ] && flag="CURRENT"
  if [[ "$seed" == references/* ]]; then
    up="${seed#references/}"; ut="${up%%/*}"; uid="${up#*/}"
    [ "$uid" = "$(cat "$PROJECT/references/$ut/CURRENT" 2>/dev/null)" ] || flag="$flag STALE(upstream $ut not current)"
  fi
  printf '%-4s %-16s seed=%-32s %s\n' "$t" "$id" "$seed" "$flag"
done
