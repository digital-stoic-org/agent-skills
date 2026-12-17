---
name: rehearse
description: Conduct interactive Claude Code sessions inside a disposable Docker container to test a harness (seed CLAUDE.md, slash commands, plugins, MCP, prompts) against a scripted simulated user. Drives the real TUI through tmux, detects turn ends with hook markers, scores runs (checks, secrets, cost budget), builds an HTML review page, promotes judged runs to versioned references. Use when asked to simulate a user session, replay a scripted conversation, benchmark a CLAUDE.md or plugin change, run a "bench"/"banc" run, or test Claude Code behaviour in isolation.
---

# rehearse

Real interactive Claude Code (not `claude -p`) in a throwaway container; the host session (the conductor) types, waits, reads, judges. Isolation: only 3 mounts (workspace, session logs, markers), uid `node`, no host home, no host MCP/plugins, token via `--env-file` only.

## Layout

- Tool (this skill, read-only): `scripts/`, `image/`, `templates/`, `examples/hello-world/`. SCRIPTS = `<this skill's base dir>/scripts`, always written as an absolute path (shell vars do not survive between tool calls).
- Project (the user's, writable; cwd or `CONDUCTOR_PROJECT`): `seed/` (start workspace), `prompts/<Tn>/NN-*.txt` (frozen messages), `review/checks-<Tn>.tsv` + `review/judge-<Tn>.yaml`, `runs/<id>/` (gitignored), `references/<Tn>/<id>/` + `CURRENT`. New project = copy `examples/hello-world/` out of the plugin first; never run inside the plugin dir.
- Run dir `runs/<id>/`: `workspace/` (= /work), `sessions/-work/*.jsonl`, `markers/<ns>-{submit,stop,notification-<type>}.json`, `screens/*.txt`, `SEED.txt`, pilot files `mNN-sent.txt`, `PILOT.md`, `review.html`, `REPORT.html`.

## Env

- `CONDUCTOR_ENV_FILE` (required for run): file outside any repo with `CLAUDE_CODE_OAUTH_TOKEN=` (from `claude setup-token`) or `ANTHROPIC_API_KEY=`. NEVER read it, cat it, grep it or echo it.
- `IMAGE` (default `conductor-cc:<CC_VERSION>`), `CC_VERSION` (default 2.1.330), `CONDUCTOR_PREFIX` (container prefix, default `cond`).
- run.sh: `CLAUDE_ARGS`, `SEED_REF=<Tn>[/<id>]`, `EXTRA_ENV_FILE`, `PRE_CLAUDE`, `UNSET_ENV`, `PERSONA_NAME`, `PERSONA_EMAIL`.
- verdict.sh / review.sh: `P_IN P_OUT P_CR P_CW5 P_CW1H` ($/MTok of the model run; defaults are placeholders), `BUDGET_USD` (default 10), `SECRET_VARS`, `DS_DIR` (optional gist design-system dir for review styling), `CONDUCTOR_VENV`.
- report.sh: same `P_*` and `DS_DIR` as review.sh (bun + gist design system; unset = plain page), plus `REPORT_LANG` (`en` default, `fr`), `REPORT_THEME` (name in `scripts/report/themes/` or a `.css` path, default `digital-stoic`; tokens only) and `REPORT_SECRET_RE` (extra regex to redact).

## Gates

- `build.sh`: free. `run.sh` and every pilot run: consume tokens on the operator's plan or API key → ask the human before each run or batch.
- External accounts touched by simulated gestures: test accounts only, through a dedicated script, never from the AI's container.
- No git on the host inside the run workspace except read-only `git log`.

## Loop

1. `SCRIPTS/build.sh [project-image-dir]` (once per CC_VERSION / image change). Project image: Dockerfile with `ARG BASE` then `FROM ${BASE}`, set `IMAGE=<tag>`.
2. `id=$(SCRIPTS/run.sh)` → prints the id; reuse it literally afterwards. `sleep 6; SCRIPTS/capture.sh <id> boot`.
3. Per message: `SCRIPTS/send.sh <id> "$(/usr/bin/cat prompts/<Tn>/NN-x.txt)"` → `SCRIPTS/wait-turn.sh <id> 900` (tool timeout 600000) → `sleep 2; SCRIPTS/capture.sh <id> mNN` → read the last reply from the JSONL.
4. wait-turn prints `*-stop.json` = turn over; `*-notification-permission_prompt.json` or a menu on screen = answer with `SCRIPTS/key.sh <id> 1|Enter|Escape|Down...`, then wait again.
5. `SCRIPTS/verdict.sh <contract> <id> <prompt-version> review/checks-<Tn>.tsv` (container still up for `docker exec $C` checks) → one `VERDICT` line in `runs/VERDICTS.log`.
6. `SCRIPTS/review.sh <id> --judge review/judge-<Tn>.yaml --prompts prompts/<Tn> --persona <Name>` → `runs/<id>/review.html`; human judges, pastes back JSON.
7. `SCRIPTS/report.sh <id> --persona <Name> [--analysis review/analysis-<id>.json]` → `runs/<id>/REPORT.html` (see Report).
8. `SCRIPTS/stop.sh <id>`. Human validates → `SCRIPTS/promote.sh <id> <Tn> "<note>"`; `SCRIPTS/refs.sh` flags downstream references seeded from a non-CURRENT one.
- Watch live without disturbing: `SCRIPTS/watch.sh <id>` (read-only tmux attach) or `watch.sh <id> snap`.

## Report

`report.sh` builds one self-contained `REPORT.html` per run: review.html is where the human judges; REPORT.html is where anyone reads what happened.
- Tabs: Context, Summary, Terminal (screen player synced with the timeline), Timeline (messages, menus, permissions, skills, MCP, sub-agents, files, tools, pauses > 15 min), Costs and agents, Analysis, Findings, Pilot notes. A tab without source data is hidden.
- Analysis contract: `--analysis <file>` written by the conductor after the run, schema `templates/analysis.schema.json`; without it, a stub from `review/judge-<Tn>.yaml` with verdicts `?`. `evidence_re` links an objective or finding to its timeline event.
- Prices: the `P_*` of verdict.sh, one price set for all models (the Costs tab warns if the run used several); unset = verdict.sh defaults; all set to 0 → tokens only.
- Secrets: redacted, then the output is scanned and the build fails on a leak.
- Python 3 standard library only (`python3 -I`, no venv). Screen names: epoch ms, legacy `HHMMSS` still parse. `report.sh --selftest` runs the fixture tests.

## Delegating a run

Long runs go to a sub-agent (pilot) with a brief from `templates/PILOT-BRIEF.md` + `templates/PILOT-RULES.md`: closed reading list, writes only `runs/<id>/`, slot rules, menu/permission policy, stop conditions (cost cap, 2 timeouts, safety), 10-line final report. Pilot gets absolute paths. Re-check its report on disk (VERDICTS.log, PILOT.md, screens) before relaying.

## Replays and references

- One change per replay when possible; log each change (seed, image, prompts, model) and its observed effect in a deltas journal; changes landing together are confounded.
- `references/` = immutable records; only promote.sh writes there.
- `SEED_REF=<Tn>` starts the next slice from the CURRENT reference of the previous one, with one seed commit.

## Traps (observed)

- Multi-line `send-keys -l` text arrives as ONE paste wrapped in `<pasted_content>`: faithful to pasting, not to typing.
- `idle_prompt` notification fires ~60 s after an unanswered stop; wait-turn ignores it.
- `/status` opens a dialog: `key.sh <id> Escape` before the next prompt.
- The input box shows a greyed prompt suggestion; a capture makes it look typed.
- The welcome banner may say "Claude API" under an OAuth token: trust `/status`.
- "Last reply" read from JSONL can lag one turn: sleep 2, reread.
- In default permission mode, read-only commands pass silently; writes raise a `permission_prompt`.
- Host shell shims (rtk and similar) may rewrite ls/grep/cat output: use /usr/bin/*.
- A server started by the AI must survive its turn to be checked: test with a `docker exec $C` check before stop.sh.
- Token is visible to anyone who can run `docker inspect` on the host.
- Bad or expired token: the submit marker appears but NO stop marker (API error 401 on screen), so wait-turn times out. On a first-turn timeout, capture the screen before retrying.
