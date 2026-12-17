#!/usr/bin/env bash
# Self-contained HTML report of one run -> runs/<id>/REPORT.html (timeline, terminal player, costs and agents, analysis, findings).
# Usage: report.sh <run-id> [--analysis review/analysis-<id>.json] [--persona Name] [--task Tn] [--out file] [--lang en|fr]   |   report.sh --selftest
# Reads runs/<id>/ and the project files; prices: P_IN P_OUT P_CR P_CW5 P_CW1H as verdict.sh. REPORT_LANG (default en), REPORT_SECRET_RE (extra regex to redact).
# Python 3 standard library only (no venv). DS_DIR=<design-system dir> (+ bun) = Digital Stoic styling.
set -euo pipefail; . "$(dirname "$0")/common.sh"
if [ "${1:-}" = "--selftest" ]; then exec python3 -I "$CONDUCTOR/scripts/report/selftest.py" --suite; fi
need_id "${1:-}"
export RUNS CONDUCTOR_PROJECT="$PROJECT"
exec python3 -I "$CONDUCTOR/scripts/report/build_report.py" "$@"
