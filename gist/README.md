# gist

Visual output that a reader grasps at a glance. The name comes from gist perception: the ability to take in the meaning of a scene in a fraction of a second.

## Skills

| skill | what it does |
|---|---|
| `design-system` | Digital Stoic visual system v0.5 "Tablette" (dark versant "Ardoise"): tokens, type, classes, chart parameters, and an assembler (`bun artifact-build.mjs`) that injects the base CSS and fonts into a source page. |
| `verdict` | Self-contained HTML review page (ex `review-html`): cards typed by the action the reader takes, silence has a meaning per card type, and only the deviations come back as JSON. Ships the visual grammar catalog (`grammaires/`) and its generator (`grammaires/src/`). Its template is assembled from a source by the design-system builder (base CSS and fonts injected, tool mode, verdict state tokens `--no` `--ok-weak` `--warn-weak` `--no-weak` since DS 0.6). |
| `wiring` | One page that shows how the elements of a project are connected: what triggers, calls, reads, writes or leads to what, and what is linked to nothing. A script reads the code and gives the proof of each link (`file:line`); the LLM only writes the settings (`<project>/.claude/wiring.json`), once. Refresh without LLM: `python3 skills/wiring/wiring.py <folder>`, or the `wiring` command below. Tests: `bash skills/wiring/tests/run.sh`. |

To get the `wiring` command, make a symbolic link named `wiring` in a folder of your `PATH` to `skills/wiring/wiring.py` of your clone. Then `wiring <folder>` rebuilds the map of a project (default: the current directory), and `wiring --work <dir>` the map of one piece of work, kept in `<dir>/wiring/` and hidden from git. The last output line is the command to retype.

## Third-party code

`skills/wiring/vendor/` holds Viz.js (MIT), which contains Graphviz (EPL) and Expat (MIT); see its README.

## Fonts

The `design-system` skill embeds EB Garamond, Hanken Grotesk and JetBrains Mono as base64 data URIs. These fonts are distributed under the SIL Open Font License 1.1; the licence texts ship in `skills/design-system/fonts/`. `verdict/template.html` embeds the same families.
