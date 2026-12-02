#!/bin/sh
# Hook -> marker file in /markers. Prints NOTHING (stdout of UserPromptSubmit would reach the model).
# Notification markers carry their type: <ts>-notification-<type>.json (e.g. permission_prompt, idle_prompt).
ev="${1:-unknown}"
ts="$(date +%s%N)"
tmp="/markers/.${ts}-${ev}.tmp"
cat > "$tmp" 2>/dev/null || exit 0
if [ "$ev" = notification ]; then
  t="$(sed -n 's/.*"notification_type"[[:space:]]*:[[:space:]]*"\([a-z_]*\)".*/\1/p' "$tmp" | head -1)"
  [ -n "$t" ] && ev="notification-$t"
fi
mv "$tmp" "/markers/${ts}-${ev}.json"
exit 0
