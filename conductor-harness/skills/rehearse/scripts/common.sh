# Sourced by scripts/*.sh. Shared settings of the conductor bench.
# Tool dir (this skill, read-only) vs project dir (seed/, prompts/, runs/, references/: yours, writable).
CONDUCTOR="$(cd "$(dirname "$0")/.." && pwd)"
PROJECT="$(cd "${CONDUCTOR_PROJECT:-$PWD}" && pwd)"
RUNS="$PROJECT/runs"
CC_VERSION="${CC_VERSION:-2.1.330}"
IMAGE="${IMAGE:-conductor-cc:${CC_VERSION}}"
PREFIX="${CONDUCTOR_PREFIX:-cond}"   # container name = <prefix>-<run-id>
TMUX_SOCK="conductor"
TMUX_SESSION="cc"
# Env file with CLAUDE_CODE_OAUTH_TOKEN=... (from `claude setup-token`) or ANTHROPIC_API_KEY=...
# Passed to docker with --env-file only; no script ever reads it. Keep it outside any repo.
env_file() { [ -n "${CONDUCTOR_ENV_FILE:-}" ] && [ -f "$CONDUCTOR_ENV_FILE" ] || { echo "set CONDUCTOR_ENV_FILE to an env file outside the repo (CLAUDE_CODE_OAUTH_TOKEN=... or ANTHROPIC_API_KEY=...)" >&2; exit 1; }; echo "$CONDUCTOR_ENV_FILE"; }
need_id() { [ -n "$1" ] || { echo "usage: $(basename "$0") <run-id> ..." >&2; exit 2; }; }
cname() { echo "$PREFIX-$1"; }
tx() { local id="$1"; shift; docker exec "$(cname "$id")" tmux -L "$TMUX_SOCK" "$@"; }
# Markers that end a wait: stop + any notification except idle_prompt (fires ~60 s after an unanswered stop).
turn_markers() { ls "$1/markers" | grep -E -- '-(stop|notification(-[a-z_]+)?)\.json$' | grep -v -- '-notification-idle_prompt\.json$' || true; }
