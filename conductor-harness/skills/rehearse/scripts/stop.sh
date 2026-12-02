#!/usr/bin/env bash
# Stop the disposable container (--rm removes it). runs/<id>/ stays. Usage: stop.sh <run-id>
set -euo pipefail; . "$(dirname "$0")/common.sh"; need_id "${1:-}"
docker stop "$(cname "$1")" >/dev/null && echo "stopped $(cname "$1")"
