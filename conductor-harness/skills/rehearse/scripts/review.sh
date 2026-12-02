#!/usr/bin/env bash
# Review page of one run -> runs/<id>/review.html. Usage: review.sh <run-id> --judge f --prompts d [--persona Name]  (P_* prices as verdict.sh)
# Python venv: CONDUCTOR_VENV (default <project>/.venv) with requirements.txt installed.
set -euo pipefail; . "$(dirname "$0")/common.sh"
venv="${CONDUCTOR_VENV:-$PROJECT/.venv}"
[ -f "$venv/bin/activate" ] || { echo "missing $venv: python3 -m venv $venv && $venv/bin/pip install -r $CONDUCTOR/scripts/requirements.txt" >&2; exit 1; }
. "$venv/bin/activate"
RUNS="$RUNS" python3 "$CONDUCTOR/scripts/review.py" "$@"
