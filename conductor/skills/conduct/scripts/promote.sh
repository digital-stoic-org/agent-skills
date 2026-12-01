#!/usr/bin/env bash
# Promote a judged run to a versioned reference: <project>/references/<Tn>/<run-id>/. Never overwrites.
# Usage: promote.sh <run-id> <Tn> "<validation note>"   (promotion = the human's validation)
# Copies: workspace (no .git), git log of the simulated user's repo if any, session JSONL, pilot files, prompts snapshot, VERDICT line, README.
# Skips: screens, markers, review.html (regenerable). Sets references/<Tn>/CURRENT; README records the seed (upstream reference).
set -euo pipefail; . "$(dirname "$0")/common.sh"
[ $# -ge 3 ] || { echo "usage: $(basename "$0") <run-id> <Tn> \"<validation note>\"" >&2; exit 2; }
id="$1"; t="$2"; note="$3"; run="$RUNS/$id"; dst="$PROJECT/references/$t/$id"
G=/usr/bin/grep; [ -x "$G" ] || G=grep
[ -d "$run" ] || { echo "no run $id" >&2; exit 1; }
[ -e "$dst" ] && { echo "reference exists: $dst" >&2; exit 1; }
mkdir -p "$dst"/{sessions,pilot,prompts}

rsync -a --exclude .git "$run/workspace/" "$dst/workspace/"
if git -C "$run/workspace" rev-parse --verify -q HEAD >/dev/null 2>&1; then
  git -C "$run/workspace" log --stat -p > "$dst/git-log.txt"
fi
cp "$run"/sessions/-work/*.jsonl "$dst/sessions/"
for f in "$run"/PILOT.md "$run"/m*-sent.txt "$run"/m*-prompt.txt "$run"/m*-menu-answers.txt "$run"/m*-reply.txt; do
  if [ -f "$f" ]; then cp "$f" "$dst/pilot/"; fi
done
[ -d "$PROJECT/prompts/$t" ] && cp -a "$PROJECT/prompts/$t/." "$dst/prompts/"
v=$("$G" -F "run=$id " "$RUNS/VERDICTS.log" 2>/dev/null | tail -1 || true)
echo "$v" > "$dst/VERDICT.txt"

model=$("$G" -rhoE '"model":"claude-[a-z0-9-]+"' "$run/sessions" | sort | uniq -c | sort -rn | head -1 | "$G" -oE 'claude-[a-z0-9-]+' || echo "?")
effort=$("$G" -rhoE '(low|medium|high|xhigh|max) · /effort' "$run"/screens/*boot*.txt 2>/dev/null | head -1 | cut -d' ' -f1 || true)
seed=$(cat "$run/SEED.txt" 2>/dev/null || echo "seed/")
cat > "$dst/README.md" <<EOF
---
type: reference-session
test: $t
run: $id
promoted: $(date +%F)
model: $model
effort: ${effort:-?}
seed: ${seed}
---

# Reference session $t · $id

- Validation: $note
- Bench verdict: \`$v\`
- Content: \`workspace/\` (files produced, without .git), \`sessions/\` (raw JSONL logs), \`pilot/\` (slots and menus filled by the pilot, PILOT.md), \`prompts/\` (snapshot of the scripted messages and pilot rules), \`VERDICT.txt\`$( [ -f "$dst/git-log.txt" ] && echo ', `git-log.txt` (history of the simulated user'"'"'s repo)').
- Not copied: screens, markers, review page (\`runs/$id/\`, not versioned).
EOF
echo "$id" > "$PROJECT/references/$t/CURRENT"   # downstream references seeded from the previous one become stale (refs.sh)
echo "$dst"; du -sh "$dst" | cut -f1
