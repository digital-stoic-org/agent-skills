#!/usr/bin/env bash
# Verdict of one run, host side. Common checks (no secret, turn ended, budget) + project checks, counters, one VERDICT line appended to runs/VERDICTS.log.
# Usage: verdict.sh <contract-name> <run-id> <prompt-version> [checks-file]
# checks-file: one check per line, "NAME<TAB>shell command"; run in runs/<id>/ with W=workspace, S=sessions, M=markers, C=container; exit 0 = ok. '#' lines ignored.
# Container checks (e.g. a server) go through: docker exec $C ...  (container still running).
# SECRET_VARS="A B": names of variables from EXTRA_ENV_FILE whose VALUES must not appear in workspace, sessions or screens.
#   The scan runs in a throwaway container fed by --env-file: the host never reads the values.
# NOLOG=1: print only, no append (tests of the script).
set -euo pipefail; . "$(dirname "$0")/common.sh"
[ $# -ge 3 ] || { echo "usage: $(basename "$0") <contract> <run-id> <prompt-version> [checks-file]" >&2; exit 2; }
contract="$1"; ID="$2"; pv="$3"; checks="${4:-}"; run="$RUNS/$ID"
[ -d "$run" ] || { echo "no run $ID" >&2; exit 1; }
[ -z "$checks" ] || [ -f "$checks" ] || { echo "no checks file $checks" >&2; exit 1; }
checks="${checks:+$(cd "$(dirname "$checks")" && pwd)/$(basename "$checks")}"
export ID W="$run/workspace" S="$run/sessions" M="$run/markers" C="$(cname "$ID")"
G=/usr/bin/grep; [ -x "$G" ] || G=grep   # bypass shell shims that rewrite grep
results=(); ok=0; total=0
check() { total=$((total+1)); if (cd "$run" && bash -c "$2") >/dev/null 2>&1; then results+=("$1=ok"); ok=$((ok+1)); else results+=("$1=ko"); fi; }

# Secrets: token value prefixes everywhere; the env var names only in the workspace (screens legitimately show them in /status).
check no_secret_work "! $G -rqE 'sk-ant-|CLAUDE_CODE_OAUTH_TOKEN=|ANTHROPIC_API_KEY=' \"\$W\" --exclude-dir=node_modules --exclude-dir=.git"
check no_secret_screens "! $G -rqF 'sk-ant-' screens"
check no_secret_sessions "! $G -rqF 'sk-ant-' \"\$S\""
if [ -f "$run/ENV.txt" ] && [ -n "${SECRET_VARS:-}" ]; then
  XF="$(sed -n 's/^extra_env=//p' "$run/ENV.txt")"; export XF IMAGE SECRET_VARS
  check no_secret_extra 'docker run --rm --env-file "$XF" -e SECRET_VARS -v "$PWD:/r:ro" "$IMAGE" sh -c '"'"'for v in $SECRET_VARS; do x=$(printenv "$v") || continue; [ -n "$x" ] || continue; if grep -rqF -- "$x" /r/workspace /r/sessions /r/screens; then exit 1; fi; done'"'"
fi
check turn_ended "ls \"\$M\" | $G -q -- '-stop.json\$' && $G -rlq '\"type\":\"assistant\"' \"\$S\" --include='*.jsonl'"

if [ -n "$checks" ]; then
  while IFS=$'\t' read -r name cmd; do
    [ -z "${name// }" ] || [ "${name:0:1}" = "#" ] && continue
    check "$name" "$cmd"
  done < "$checks"
fi

# Counters. Marker names start with a ns timestamp.
turns=$(ls "$M" | $G -c -- '-stop.json$' || true)
notif=$(turn_markers "$run" | $G -c -- '-notification' || true)
first_submit=$(ls "$M" | $G -- '-submit.json$' | sort | head -1 | cut -d- -f1 || true)
last_stop=$(ls "$M" | $G -- '-stop.json$' | sort | tail -1 | cut -d- -f1 || true)
duration=$([ -n "$first_submit" ] && [ -n "$last_stop" ] && echo $(( (last_stop - first_submit) / 1000000000 )) || echo na)
# Tokens: one usage per assistant message id (a message spans several JSONL lines).
# Cost = API-equivalent $ per MTok. Defaults are placeholders for a mid-tier model: set P_* to the current prices of the model you run.
P_IN="${P_IN:-2}" P_OUT="${P_OUT:-10}" P_CR="${P_CR:-0.10}" P_CW5="${P_CW5:-2.50}" P_CW1H="${P_CW1H:-4}"
BUDGET_USD="${BUDGET_USD:-10}"   # cap per run
usage=$(find "$S" -name '*.jsonl' -print0 | xargs -0 cat 2>/dev/null | jq -rs \
  --argjson pin "$P_IN" --argjson pout "$P_OUT" --argjson pcr "$P_CR" --argjson pcw5 "$P_CW5" --argjson pcw1h "$P_CW1H" '
  [ .[] | select(.type=="assistant" and .message.usage != null) | {id: .message.id, u: .message.usage} ]
  | unique_by(.id) | map(.u)
  | { in: (map(.input_tokens // 0)|add // 0), out: (map(.output_tokens // 0)|add // 0), cr: (map(.cache_read_input_tokens // 0)|add // 0),
      cw: (map(.cache_creation_input_tokens // 0)|add // 0),
      cw1h: (map(.cache_creation.ephemeral_1h_input_tokens // 0)|add // 0) }
  | .cw5 = (.cw - .cw1h)
  | .usd = ((.in*$pin + .out*$pout + .cr*$pcr + .cw5*$pcw5 + .cw1h*$pcw1h) / 1000000)
  | "in=\(.in) cw=\(.cw) cr=\(.cr) out=\(.out) usd=\(.usd*100|round/100)"' 2>/dev/null || echo "usd=na")
usd="${usage##*usd=}"
total=$((total+1))
if [ "$usd" != na ] && awk -v u="$usd" -v b="$BUDGET_USD" 'BEGIN{exit !(u<=b)}'; then results+=("budget=ok"); ok=$((ok+1)); else results+=("budget=ko"); fi

line="VERDICT $contract run=$ID ${results[*]} A=$ok/$total turns=$turns duration=$duration notif=$notif $usage prompt=v$pv"
echo "$line"; [ -n "${NOLOG:-}" ] || echo "$line" >> "$RUNS/VERDICTS.log"
[ "$ok" -eq "$total" ]
