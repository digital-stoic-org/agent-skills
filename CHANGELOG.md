# Changelog

## 2026-12-25 · gist 0.16.0 (marketplace 0.63.0)

- **Markdown links:** `wiring` draws wikilinks and relative links between documents, and a weaker "mention" for a path cited between backticks. A target that matches no file or several is counted as unresolved, never guessed.
- **Ignored folders on demand:** the new setting `include_ignored` reads folders that git ignores, because hand-written sources sometimes live there. Environments, caches and dependency folders stay out, and `never_read` still applies.

## 2026-12-25 · gist 0.15.0 (marketplace 0.62.0)

- **PHP files are read:** `wiring` draws the includes and the calls of a function declared in another file, in any project and not only behind a PHP router, plus the files PHP reads and writes.
- **Links built while the code runs:** when a PHP target can be derived from a constant or a variable set once in the same file, the link is drawn dashed and marked as guessed. Otherwise the file shows its number of unresolved links and no target is drawn.
- **Plain words:** the page and the help say what is drawn and where the page is written, because `work` names the destination of the page and not the files it draws.

## 2026-12-24 · gist 0.14.0 (marketplace 0.61.0)

- **A map for one piece of work:** `wiring` takes a work folder as target (`/gist:wiring work <dir>`, or `--work <dir>` in a terminal). The settings and the page then live in `<dir>/wiring/`, which the script hides from git by itself, because such a map is a snapshot of the folders one task touches and not a file of the project.
- **Short refresh:** the folder defaults to the current directory, and every run ends with the exact command that rebuilds the page from anywhere. A symbolic link named `wiring` in a folder of the `PATH` gives the short form `wiring <folder>` or `wiring --work <dir>`; the script now works through such a link.

## 2026-12-24 · gist 0.13.0 (marketplace 0.60.0)

- **New skill:** `wiring` draws how the elements of a project are connected: which event or command triggers a script, what it calls, reads and writes, which screen leads to which, and what is linked to nothing. One self-contained page with filters (area, git state, kind of link, search, isolate one element or its whole chain), a light or dark theme, and the same links as text for an LLM.
- **Script first:** a script finds each link and its proof (`file:line`). The LLM only writes the settings of a project, once: folders, groups, names. A refresh takes a few seconds and no token.
- **Readers:** shell, Python, JavaScript, TypeScript, Claude Code hooks, skills and commands, Dockerfile, PHP router, static HTML, WeWeb export. A technology without reader is reported on the page.
- **Design system 0.7.0, full width:** the page and its text no longer have a maximum width (they were capped at 64rem, 68 and 44 characters), and titles are no longer balanced over two lines. Text wraps at the edge of the screen only. `verdict` pages follow. A static chart takes the new class `.viz.fix`, which keeps it from growing with the page. A site that copied `artifact-base.css` changes only when it copies it again.

## 2026-12-17 · conductor-harness 0.2.1 (marketplace 0.59.1)

- **Run report, French:** `labels.fr.json` now has its accents and French typography, and times follow the report language instead of the browser's.
- **Replay track:** pauses are shrunk to at most 5% of the active time, so long idle gaps no longer squeeze the events into a corner; clicks on the track still land on the right moment.
- **Small fixes:** an empty timeline search shows the "no events" note instead of a lone pause row, and the agent-tree line no longer shows a double separator when the mode is empty.

## 2026-12-16 · conductor-harness 0.2.0 (marketplace 0.59.0)

- **Run report:** `report.sh <id>` builds one self-contained `REPORT.html` per run from what the bench already records. It shows a timeline of every message, menu, permission prompt, skill, sub-agent and tool call, a terminal player synced with it, costs per agent with the `P_*` prices of `verdict.sh`, and an analysis with verdicts and evidence links. Stdlib-only Python, no venv; theme tokens in `scripts/report/themes/` (`REPORT_THEME`, default `digital-stoic`); with `DS_DIR` set it takes the gist design-system styling, like the review page. Secrets are redacted and the build fails on a leak.
- **Screen names:** `capture.sh` now names captures in epoch milliseconds, so two captures in the same second no longer overwrite each other. Old `HHMMSS` names still parse.

## 2026-12-01 · conductor-harness 0.1.0 (marketplace 0.58.0)

- **New plugin:** `conductor-harness` ships the `rehearse` skill. It runs interactive Claude Code in a disposable Docker container, drives it through tmux as a scripted simulated user, detects turn ends with hook markers, scores runs, builds an HTML review page and promotes judged runs to references.
- **Origin:** extracted from a private course test bench. Only the generic core moved; the course content, its external service and its reference runs stay private.
- **Replaces** the parked `park/test` harness (headless `claude -p` with pytest, host credentials mounted), which stays in park as a record.

## 2026-11-18 · dstoic 0.55.0 (marketplace 0.57.0)

- **New skills:** `diverge` and `converge` replace the parked `cognitive:brainstorm`. diverge opens a problem in rounds without scoring; converge decides on criteria Mat sets first. Both share one idea file per topic.
- **Handoffs dropped:** the brainstorm-to-probe and brainstorm-to-openspec-plan templates stay in park, since both targets are parked.

## 2026-11-18 · Cleanup (marketplace 0.56.0)

The repo now ships three plugins: dstoic, gist and toolsmith. Everything else moved to [park/](park/README.md), because daily practice stopped calling it.

- **Parked plugins:** biz, coach, cognitive, content, convert, cowork, experimental, gtd, lazy, openspec, philosopher, retrospect, ring, team, stoa, modtest, plus the `test/` harness.
- **dstoic 0.54.0:** its 14 skills moved to `park/dstoic-skills/`. It becomes the default plugin, and revisited skills land back in `dstoic/skills/`.
- **Docs:** PHILOSOPHY, PRACTICE, PRACTICE-llm, HARNESS-ENGINEERING, IDEAS, benchmarks, examples and CLAUDE.md.example moved to [docs/](docs/). The full catalog moved to `park/README-full.md`.
- **Removed:** session state files that did not belong in a public repo.
- **Commit:** the cleanup landed in `0be85b5`.
- **Resume point:** commit `3e3d86c` is the last one with the full layout. To restore a path from it, run `git checkout 3e3d86c -- <path>`.
