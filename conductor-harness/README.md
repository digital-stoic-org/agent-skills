# 🎼 conductor-harness

Test a Claude Code harness the way a real user meets it. The `rehearse` skill runs **interactive** Claude Code inside a disposable Docker container, and a host session (the conductor) plays a scripted user: it types messages, answers menus, waits for each turn to end, then judges the run.

Headless `claude -p` tests miss what users actually hit: menus, permission prompts, pasted text, slash commands, a model that stops to ask. This bench drives the real terminal UI through tmux, so those moments show up in the run.

```mermaid
flowchart LR
  H["Conductor session (host)"] -->|"send-keys"| T["tmux: claude"]
  T -->|"hooks"| M["markers/"]
  M -->|"wait-turn"| H
  T --> W["workspace/ + sessions/"]
  W -->|"verdict + review + report"| R["VERDICT line + review.html + REPORT.html"]
  subgraph C["Disposable container"]
    T
  end
```

## What you get

- **Isolation**: three mounts only (workspace, session logs, markers), non-root user, no host home, no host plugins or MCP servers, a pinned Claude Code version.
- **Turn detection**: hooks write `submit`, `stop` and typed `notification` markers. `wait-turn.sh` returns on a stop or a permission prompt, and ignores the idle reminder.
- **Scoring**: `verdict.sh` runs your checks plus built-in ones (no secret leaked, turn ended, cost under budget) and appends one `VERDICT` line per run.
- **Review page**: `review.sh` builds a self-contained HTML page with the thread, the files, the screens and a judgment grid. You correct the AI's prefilled reading and paste back a JSON.
- **Run report**: `report.sh` builds a self-contained `REPORT.html` with a timeline of every message, menu, permission prompt, skill, sub-agent and tool call, a terminal player synced with it, costs per agent, and an analysis with evidence links. It needs only the Python standard library; set `DS_DIR` to style it with the gist design system, as for the review page.
- **References**: `promote.sh` freezes a judged run so that the next slice can start from it (`SEED_REF`). `refs.sh` flags the references that went stale.

## Quick start

```bash
cp -r <plugin>/skills/rehearse/examples/hello-world ~/my-bench && cd ~/my-bench
export CONDUCTOR_ENV_FILE=~/somewhere-outside-git/conductor.env   # CLAUDE_CODE_OAUTH_TOKEN=... or ANTHROPIC_API_KEY=...
S=<plugin>/skills/rehearse/scripts
$S/build.sh                                   # free
id=$($S/run.sh)                               # consumes tokens
$S/send.sh $id "$(cat prompts/T0/01-hello.txt)"; $S/wait-turn.sh $id; $S/capture.sh $id end
$S/verdict.sh T0-hello-world $id 1 review/checks-T0.tsv
python3 -m venv .venv && .venv/bin/pip install -r $S/requirements.txt
$S/review.sh $id --judge review/judge-T0.yaml --prompts prompts/T0
$S/report.sh $id --persona Sam                # runs/$id/REPORT.html, no venv
$S/stop.sh $id
```

The host needs Docker, bash, jq and rsync, plus Python 3.10+ for the review page. tmux runs inside the container.

## Your own tools in the container

Write a project Dockerfile that starts with `ARG BASE` and `FROM ${BASE}`, then add your CLIs, plugins or MCP servers. Build it with `IMAGE=my-bench:1 $S/build.sh ./image` and keep `IMAGE` set for the other scripts. A tool that needs its own credentials gets them through `EXTRA_ENV_FILE`. `PRE_CLAUDE` logs that tool in before Claude starts, and `UNSET_ENV` keeps those variables out of the model's environment. `SECRET_VARS` then lets `verdict.sh` check that their values never leaked into the run.

## ⚠️ Know before you run

- Each run consumes tokens on the plan or API key in `CONDUCTOR_ENV_FILE`. The scripts never read that file; Docker receives it through `--env-file`.
- Anyone who can run `docker inspect` on the host can see the token.
- Driving a subscription account from scripts may fall under your plan's usage terms. Check them, or use an API key.

Origin: extracted from the test bench of a hands-on course, where it replayed a whole training session slice by slice against a simulated participant.
