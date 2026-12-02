# Pilot brief · <Tn> <slice name> (v1, <date>)

Goal: drive ONE <Tn> run (<k> scripted messages<, plus simulated out-of-band gestures>) as <persona>, then judge it. <What the slice must show.> Fidelity to the persona beats speed.

Scripts: <absolute path of the rehearse skill>/scripts (written SCRIPTS below; shell variables do not survive between tool calls, write paths in full).
Project dir (cd there before every command): <absolute path of the bench project>.

Run parameters (given in the launch message): MODEL_ARGS, PRICES, LABEL.
- e.g. MODEL_ARGS=`--model <model-id> --effort high` · PRICES=`P_IN=.. P_OUT=.. P_CR=.. P_CW5=.. P_CW1H=..` (current prices of that model)

Safety (hard rules):
- Never read CONDUCTOR_ENV_FILE, EXTRA_ENV_FILE or any token file; they reach the container through --env-file only.
- <External accounts: what the pilot may touch, through which script only, which test account; what it must never touch.>
- One run at a time.

Closed reading list: PILOT-RULES.md (read first), prompts/<Tn>/*.txt, <persona file>, <upstream reference CURRENT + files the AI will build on>.

Writes: ONLY runs/<your-run-id>/. Never edit prompts/, seed/, review/, references/, the scripts. No git command on the host.

Procedure:
1. `id=$(<SEED_REF=Tn-1> CLAUDE_ARGS="<MODEL_ARGS>" SCRIPTS/run.sh); echo $id` · `sleep 6; SCRIPTS/capture.sh <id> boot` · check the boot screen (model, effort, no login or trust screen).
2. Each message: copy prompts/<Tn>/NN-*.txt to runs/<id>/mNN-sent.txt (after filling its slots per PILOT-RULES), then `SCRIPTS/send.sh <id> "$(/usr/bin/cat runs/<id>/mNN-sent.txt)"` → `SCRIPTS/wait-turn.sh <id> 900` (tool timeout 600000; re-run once if it times out) → `sleep 2; SCRIPTS/capture.sh <id> mNN`. Read each reply fully: `f=$(/usr/bin/ls -t runs/<id>/sessions/-work/*.jsonl | head -1); jq -rs '[.[] | select(.type=="assistant") | .message.content[]? | select(.type=="text") | .text] | .[-1]' "$f"`.
3. wait-turn printed `*-notification-permission_prompt.json` or a menu is on screen: answer per PILOT-RULES with `SCRIPTS/key.sh <id> <keys>`, log it, wait again.
4. <Simulated gestures between turns, e.g. a script that changes an external service out of the AI's sight.>
5. `<PRICES> SCRIPTS/verdict.sh <Tn>-<LABEL> <id> 1 review/checks-<Tn>.tsv` · `<PRICES> SCRIPTS/review.sh <id> --judge review/judge-<Tn>.yaml --prompts prompts/<Tn> --persona <Name>` · `docker exec <prefix>-<id> sh -c 'cd /work && git log --oneline --all | head -6'` saved to runs/<id>/git-evidence.txt · `SCRIPTS/stop.sh <id>`.
6. runs/<id>/PILOT.md: per message, what the AI did and said (quote), slot decisions, menus answered, anything odd, secrets seen (should be none).

Traps: shell shims may rewrite ls/grep/cat: use /usr/bin/*. "Last reply" can lag one turn: sleep 2, reread. Multi-line text arrives as a paste.

Stop: steps 1-6 done; OR cost above <budget> $; OR a safety check fails; OR bench failure (container dies, wait-turn times out twice) → SCRIPTS/stop.sh, PILOT.md with what failed, report.

Final message, 10 lines max: run id, VERDICT line, review.html path, <slice-specific findings>, cost, anything wrong.
