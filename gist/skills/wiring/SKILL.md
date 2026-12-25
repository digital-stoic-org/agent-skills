---
name: wiring
description: 'Draw how the elements of a project are connected - which script calls, reads or writes what, which event or command triggers it, which screen leads to which, and what is linked to nothing. One self-contained HTML page with filters, built by a script; the LLM only chooses what to look at and how to name it. Use when: map of a project, wiring, dependencies between files, who uses this file, source or generated, user journeys, orphan files, cartographie, voir les liens.'
argument-hint: '<folder> | work <dir> [<folder>...] | revise <folder>'
user-invocable: true
---

# wiring

The map draws the links between the project files read in the folders listed in the settings (`roots`), committed or not. The page is written in `F/build/wiring/`, or in `D/wiring/` for `work <dir>`: `work` names where the settings and the page go, not what is drawn. Say both to the user when you present the page.

`W` = this skill's directory. `F` = the folder given (default: the current project). `D` = the work folder, when `work <dir>` is typed.

Division of labour: the script finds every link and its proof (`file:line`). You choose folders, groups and names, in one settings file. Never add a link by hand that the script could find: report the gap.

In Markdown, a wikilink or a relative link is a link, and a path cited between backticks is a weaker "mention". Git-ignored folders are read only when the settings name them (`include_ignored`).

## Which case

| target | settings | page |
|---|---|---|
| project folder `F` | `F/.claude/wiring.json` | `F/build/wiring/` |
| work folder `D` | `D/wiring/wiring.json` | `D/wiring/` |

| state | do |
|---|---|
| no settings file | Create |
| it exists | Refresh |
| `revise` typed | Revise |

Work folder: the map is a snapshot for one piece of work, never committed (the script hides `D/wiring/` from git). Its roots are the folders the user or the task at hand names (several folders of one repository allowed), not the whole project. Pass `--work D` to every Refresh.

## Create (once per target)

1. `python3 W/wiring.py scan F` (several folders of one repository allowed). It prints the inventory. This is your main input: do not explore the project beside it.
2. Read `W/settings.md`. If a choice stays unclear, open at most 6 files of the inventory, 60 lines each. Never open a file whose name suggests a secret, and obey the project rules on folders not to read (put them in `never_read`).
3. Write the settings file (path in Which case). Put technical folders you leave out on purpose in `left_out`.
4. Run Refresh, then Check, then show the user, short: the names of the groups, what is excluded or left out, and what you hesitated on. They correct; you edit the settings and run again.

## Refresh (no choice to make)

`python3 W/wiring.py F`, or `python3 W/wiring.py F --work D`. In a terminal, without any LLM: `wiring <folder>` or `wiring --work <dir>` (if the command is installed); the last output line is the command to retype. `--settings FILE` and `--out DIR` override the two paths. Report the page path, the counts, and every WARNING in plain words:
- `unread`: a technology without reader. Say which links are missing. Do not hide it, do not write a reader unasked.
- `new`: technical folders the settings do not mention. Offer Revise.
- `zone`, `settings`: a settings line to fix. Fix it, run again.

## Check (after Create or Revise)

The script can be wrong without saying so. Before you present the map:
1. Open the proof of 5 links in `links.tsv`, one of each kind when there are several kinds. A false link is an engine bug: report it with the line.
2. Take 3 links you saw in the code while choosing (an entry point, an import, a written file) and look for them in `links.tsv`. A missing one is a gap to report.
3. For each item listed as "to check" that you intend to mention, search its name in the project first (`git grep`).
4. Say "the script found no link", never "unused" or "dead".

## Revise (from time to time)

Look only at what changed: the `new` and `settings` warnings, zones that no longer fit. Edit the settings, do not rewrite them: names the user corrected stay.

## Limits

- The code is read, not run. In PHP, a target built from constants or variables set once in the same file is drawn dashed, marked "deviné" (guessed); otherwise the file shows a count of unresolved links and no target is drawn. In the other languages a path built at run time is cut to its known folder or missed. A link known to exist and impossible to prove goes in `links`, with its reason; it is drawn dotted.
- Seen by no reader: paths handed to a function or a library, files opened from a path in a variable, network calls outside shell and Python.
- Readers: shell, Python, JavaScript, TypeScript, Claude Code hooks, skills and commands, Dockerfile, PHP (includes, function calls between files, file reads and writes; no class methods), PHP router, Markdown (wikilinks, relative links, paths cited between backticks), static HTML, WeWeb export.
- Write only `F/.claude/wiring.json` and `F/build/wiring/`; for a work folder, only `D/wiring/`. Never commit.
- The interface of the page is in French.
