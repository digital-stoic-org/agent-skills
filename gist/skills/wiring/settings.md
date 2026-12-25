# wiring.json: the choices a script cannot make

One file per project: `<folder>/.claude/wiring.json`, committed with the project. For a work folder: `<dir>/wiring/wiring.json`, not committed. Paths are relative to the root of the git repository, or absolute. Labels: short, plain words, in the language of the reader. JSON without comments.

```yaml
title: page title                    # required
project: [folder]                    # the whole project, to count what is left out and to spot new folders; default = the folder given
roots: [folder]                      # required: folders the engine reads
exclude: [glob]                      # noise inside the roots: archives, mood boards, vendored code, rollback copies
never_read: [glob]                   # must not even be opened (rule of the project or of its owner)
include_ignored: [folder]            # folders that git ignores but that hold hand-written sources; default: none
left_out: [folder]                   # technical folders left out on purpose; any other one outside the roots is reported as new
env_files: [file]                    # shell files that define path variables used by other scripts, in load order; never a secret file
outside: [folder]                    # absolute folders outside the repository that scripts read or write (generated site, builds)
spaces:                              # required, [] when there is none: groups of SCREENS a person can walk through
  - {id: short, label: text, type: html, src: folder}
zones:                               # required: work areas; every script, command and rule text belongs to one, first match wins; 4 to 9
  - {id: short, label: text, paths: [path prefix]}
links:                               # rare: a link the code cannot prove; drawn dotted, marked "declared"
  - {from: path, rel: appelle|lit|écrit|déclenche, to: path, why: reason}
menu_threshold: 0.6                  # a link present on this share of the pages is a menu link
```

- `spaces.type`: `html` = folder of static pages · `php-router` = folder of the `index.php` that routes, with `journey: name` when one router serves several (constant `JOURNEY`, or its name in `journey_const`) · `weweb` = exported site holding `data/*.json` (`src` may be under `outside`).
- `roots`: name the technical folders one by one, or the folder of the project itself when it is small. Files at the top of the project are read only if the project folder is a root.
- Git-ignored files are not read, unless their folder is named in `include_ignored`. Inside such a folder `never_read` and `exclude` still apply, and virtual environments, caches and dependency folders stay out. An empty zone over an ignored folder is the usual sign that it is needed.
- Markdown: wikilinks (`[[name]]`) and relative links are read. A target that matches no file of the roots, or several, is counted as unresolved on its file. A path between backticks that designates one file is a weaker link, a mention.
- `exclude` = noise inside a root, never shown. `left_out` = a technical folder outside the roots, known and left aside.
- Tests get a zone of their own: the page hides them until asked. Configuration files follow the work area they configure.
- A site of 2 or 3 pages still makes a space when a visitor walks through it.
- Style guides and one-off mock-ups are not spaces. A former version that someone may still open keeps its own space or zone, and its label says so.
- Globs: `*` stays inside a folder, `**` crosses folders. A bare folder also covers what is under it.
- Without `spaces`, the overview shows the zones and the links between them.
