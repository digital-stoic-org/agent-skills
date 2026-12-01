#!/usr/bin/env bash
# Start a disposable run: runs/<id>/ + container + interactive Claude Code in tmux. CONSUMES TOKENS: ask the human first.
# Usage: [CLAUDE_ARGS=...] [SEED_REF=<Tn>[/<ref-id>]] [EXTRA_ENV_FILE=f] [PRE_CLAUDE=cmd] [UNSET_ENV="A B"] run.sh [run-id]
#   no SEED_REF   : workspace = <project>/seed/, git init without commit.
#   SEED_REF=T1   : workspace = <project>/references/T1/<CURRENT>/workspace (or the given ref-id), git init + one seed commit.
#   EXTRA_ENV_FILE: second env file for project tools (e.g. a service token); never read, recorded in runs/<id>/ENV.txt.
#   PRE_CLAUDE    : shell command run in the container before Claude starts (e.g. log a CLI into a test account).
#   UNSET_ENV     : variables removed from Claude's own environment (tools keep them, the model never sees them).
#   PERSONA_NAME / PERSONA_EMAIL: git identity of the simulated user (default Participant / participant@example.test).
# Provenance written to runs/<id>/SEED.txt.
set -euo pipefail; . "$(dirname "$0")/common.sh"
id="${1:-$(date +%Y%m%d-%H%M%S)}"; run="$RUNS/$id"
[ -e "$run" ] && { echo "run $id exists" >&2; exit 1; }
envf="$(env_file)"
extra=()
if [ -n "${EXTRA_ENV_FILE:-}" ]; then
  [ -f "$EXTRA_ENV_FILE" ] || { echo "missing $EXTRA_ENV_FILE" >&2; exit 1; }
  extra=(--env-file "$EXTRA_ENV_FILE")
fi
if [ -n "${SEED_REF:-}" ]; then
  t="${SEED_REF%%/*}"; ref="${SEED_REF#*/}"
  [ "$ref" = "$SEED_REF" ] && ref="$(cat "$PROJECT/references/$t/CURRENT")"
  src="$PROJECT/references/$t/$ref/workspace"
  [ -d "$src" ] || { echo "no reference workspace $src" >&2; exit 1; }
  seed="references/$t/$ref"
else
  src="$PROJECT/seed"; seed="seed/"
  [ -d "$src" ] || { echo "no seed dir $src (create it, even empty)" >&2; exit 1; }
fi
mkdir -p "$run"/{workspace,sessions,markers,screens}
cp -a "$src/." "$run/workspace/"; rm -f "$run/workspace/.gitkeep"
echo "$seed" > "$run/SEED.txt"
[ -n "${EXTRA_ENV_FILE:-}" ] && echo "extra_env=$EXTRA_ENV_FILE" > "$run/ENV.txt"
docker run -d --rm --name "$(cname "$id")" --hostname participant \
  --env-file "$envf" "${extra[@]}" \
  -v "$run/workspace:/work" \
  -v "$run/sessions:/home/node/.claude/projects" \
  -v "$run/markers:/markers" \
  "$IMAGE" >/dev/null
pn="${PERSONA_NAME:-Participant}"; pe="${PERSONA_EMAIL:-participant@example.test}"
docker exec "$(cname "$id")" sh -c "cd /work && git init -q && git config user.email '$pe' && git config user.name '$pn'"
if [ -n "${SEED_REF:-}" ]; then
  docker exec "$(cname "$id")" sh -c "cd /work && git add -A && git commit -q -m 'Start: seeded from $seed'"
fi
if [ -n "${PRE_CLAUDE:-}" ]; then
  docker exec "$(cname "$id")" sh -c "$PRE_CLAUDE" >/dev/null 2>&1 || { echo "PRE_CLAUDE failed" >&2; exit 1; }
fi
unset_args=(); for v in ${UNSET_ENV:-}; do unset_args+=(-u "$v"); done
tx "$id" new-session -d -s "$TMUX_SESSION" -x 200 -y 50 -c /work env "${unset_args[@]}" claude ${CLAUDE_ARGS:-}
echo "$id"
