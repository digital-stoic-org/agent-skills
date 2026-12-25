#!/usr/bin/env bash
# Tests of wiring on a small project made up here, one file per reader. Usage: tests/run.sh   Exit 0 = all pass. No LLM, no network.
set -uo pipefail
W="$(cd "$(dirname "$0")/.." && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
ok=0; ko=0
is() { if [ "$2" = "$3" ]; then ok=$((ok+1)); else ko=$((ko+1)); printf 'KO %s\n   expected: %s\n   got:      %s\n' "$1" "$2" "$3"; fi; }
has() { case "$3" in *"$2"*) ok=$((ok+1));; *) ko=$((ko+1)); printf 'KO %s\n   missing: %s\n' "$1" "$2";; esac; }
hasnt() { case "$3" in *"$2"*) ko=$((ko+1)); printf 'KO %s\n   must not appear: %s\n' "$1" "$2";; *) ok=$((ok+1));; esac; }
f() { mkdir -p "$(dirname "$T/p/$1")"; cat > "$T/p/$1"; }

# ---- the project
f conf/paths.conf <<'X'
APP_SRC="$ROOT/app"
X
f bin/lib.sh <<'X'
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SITE="$ROOT/out/site"
. "$ROOT/conf/paths.conf"
render() { python3 "$ROOT/bin/render.py" "$ROOT/tpl/$1" "$2"; }
X
f bin/1_build.sh <<'X'
#!/usr/bin/env bash
# Usage: 1_build.sh   echo "$ROOT/bin/ghost.sh" in a comment is not a call
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
rsync -a \
  --delete \
  "$APP_SRC/" "$SITE/app/"
TITLE="x" render page.tpl "$SITE/page.html"
echo "next: $ROOT/bin/2_send.sh"
rm -f "$SITE/old.html"
cat > "$SITE/robots.txt" <<'EOF'
cp "$ROOT/tpl/never.txt" "$SITE/never.txt"
EOF
X
f bin/2_send.sh <<'X'
#!/usr/bin/env bash
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
rclone sync "$SITE" "ftp.host.example.net:www.example.org"
X
f bin/all.sh <<'X'
#!/bin/sh
# Usage: all.sh
cd "$(dirname "$0")" || exit 1
./1_build.sh && \
  ./2_send.sh
X
f bin/render.py <<'X'
"""Usage: render.py page.tpl page.html"""
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
data = json.load(open(HERE.parent / "data/values.json"))
(HERE.parent / "data/report.html").write_text("x")
X
f data/values.json <<<'{}'
f data/report.html <<<'x'
f tpl/never.txt <<<'x'
f tpl/page.tpl <<<'x'
f tool/cli <<'X'
#!/usr/bin/env node
const path = require("path"), cp = require("child_process"), fs = require("fs");
const { helper } = require("./helper");   // require("./ghost") in a comment
const run = (name, args) => cp.spawnSync(path.join(__dirname, name), args);
run("worker", []);
fs.readFileSync(path.join(__dirname, "..", "data", "values.json"), "utf8");
X
f tool/helper.js <<'X'
#!/usr/bin/env node
module.exports = { helper: 1 };
X
f tool/worker <<'X'
#!/usr/bin/env bash
true
X
f tool/main.ts <<'X'
import {
  one,
} from "./one.js";
import type { T } from '../types';
export { one };
X
f types/index.d.ts <<<'export type T = 1;'
f tool/one.ts <<<'export const one = 1;'
f plug/.claude-plugin/plugin.json <<<'{"name":"demo"}'
f plug/hooks/hooks.json <<'X'
{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"${CLAUDE_PLUGIN_ROOT}/hooks/start.sh"}]}]}}
X
f plug/hooks/start.sh <<<'#!/bin/sh'
f plug/ref/rules.md <<<'Rules.'
f plug/skills/go/SKILL.md <<'X'
Run `${CLAUDE_PLUGIN_ROOT}/hooks/start.sh`, then follow ref/rules.md.
X
f mod/hooks/hooks.json <<<'{"modules":["./register.ts"]}'
f mod/hooks/register.ts <<'X'
import { pit } from './pit.ts'
export const register = on => { pit(on) }
X
f mod/hooks/pit.ts <<'X'
export const pit = on => {
  on('session.start', async () => {})
  on('command.run', { command: 'pit' }, () => {})   // on('ghost.event')
}
X
f image/Dockerfile <<'X'
FROM scratch
COPY serve.py /
X
f image/serve.py <<<'print(1)'
f app/index.html <<<'<link rel="stylesheet" href="app.css"><a href="two.html">2</a><!-- <a href="lost.html"> --><a href="/shop/start">shop</a>'
f app/two.html <<<'<a href="index.html">1</a>'
f app/lost.html <<<'<p>nobody leads here</p>'
f app/app.css <<<'a{}'
f shop/index.php <<'X'
<?php
require __DIR__ . '/views.php';
switch ($path) {
        case '/': redirect('/start');
        case '/start': html(v_start());
        case '/pay': html(v_pay());
    }
X
f shop/views.php <<'X'
<?php
function v_start() {
    return '<a href="' . u('/pay') . '">';
}
function v_pay() {
    return '<a href="' . u('/start') . '">';   // u('/ghost')
}
X
f srv/main.go <<<'package main'
f lonely.py <<<'print(1)'
f notes/secret-plan.txt <<<'CANARY-1'
f .env <<<'KEY=CANARY-2'
f bin/owner.sh <<<'echo CANARY-3'; chmod 600 "$T/p/bin/owner.sh"
f .gitignore <<'X'
build/
out/
X
mkdir -p "$T/p/out/site" "$T/p/extra"
f .claude/wiring.json <<'X'
{"title":"Demo","roots":["bin","conf","data","tpl","tool","types","plug","mod","image","app","shop","srv"],"exclude":[],"env_files":["bin/lib.sh","conf/paths.conf"],"outside":[],
 "spaces":[{"id":"app","label":"App","type":"html","src":"app"},{"id":"shop","label":"Shop","type":"php-router","src":"shop"}],
 "zones":[{"id":"pub","label":"Publish","paths":["bin/","conf/"]},{"id":"tool","label":"Tool","paths":["tool/"]},{"id":"plug","label":"Plugin","paths":["plug/","mod/"]},{"id":"img","label":"Image","paths":["image/"]}]}
X
G=(git -C "$T/p" -c user.name=t -c user.email=t@example.invalid); "${G[@]}" init -q; "${G[@]}" add -A; "${G[@]}" commit -qm init
echo '# changed' >> "$T/p/bin/2_send.sh"; f tool/new.sh <<<'#!/bin/sh'
export PYTHONDONTWRITEBYTECODE=1

# ---- the links
o="$(python3 "$W/wiring.py" "$T/p" 2>&1)"; is "exit code" 0 $?
got="$(tail -n +2 "$T/p/build/wiring/links.tsv" | cut -f1-3 | sed 's/\t/ /g' | LC_ALL=C sort)"
want="$(LC_ALL=C sort <<'X'
ev:SessionStart triggers f:plug/hooks/start.sh
f:plug/skills/go/SKILL.md calls f:plug/hooks/start.sh
f:plug/skills/go/SKILL.md reads f:plug/ref/rules.md
f:bin/1_build.sh reads f:bin/lib.sh
f:bin/1_build.sh calls f:bin/render.py
f:bin/1_build.sh reads f:tpl/page.tpl
f:bin/1_build.sh writes f:out/site/page.html
f:bin/2_send.sh reads f:out/site/page.html
f:bin/lib.sh calls f:bin/render.py
f:bin/1_build.sh reads f:app
f:bin/1_build.sh writes f:out/site/app
f:bin/1_build.sh writes f:out/site/robots.txt
f:bin/2_send.sh reads f:bin/lib.sh
f:bin/2_send.sh reads f:out/site
f:bin/2_send.sh reads f:out/site/app
f:bin/2_send.sh reads f:out/site/robots.txt
f:bin/2_send.sh writes x:ftp.host.example.net:www.example.org
f:bin/all.sh calls f:bin/1_build.sh
f:bin/all.sh calls f:bin/2_send.sh
f:bin/lib.sh reads f:conf/paths.conf
f:bin/render.py reads f:data/values.json
f:bin/render.py writes f:data/report.html
f:tool/cli calls f:tool/helper.js
f:tool/cli calls f:tool/worker
f:tool/cli reads f:data/values.json
f:tool/main.ts calls f:tool/one.ts
f:tool/main.ts reads f:types/index.d.ts
f:mod/hooks/hooks.json calls f:mod/hooks/register.ts
f:mod/hooks/register.ts calls f:mod/hooks/pit.ts
ev:session.start triggers f:mod/hooks/pit.ts
ev:/pit triggers f:mod/hooks/pit.ts
f:image/Dockerfile reads f:image/serve.py
grp:app reads f:app/app.css
f:shop/index.php calls f:shop/views.php
p:app:index.html leads_to p:app:two.html
p:app:two.html leads_to p:app:index.html
p:shop:/start leads_to p:shop:/pay
p:shop:/pay leads_to p:shop:/start
X
)"
d="$(diff <(echo "$want") <(echo "$got"))"; is "links: nothing lost, nothing invented" "" "$d"
hasnt "no ghost from a comment" ghost "$(cat "$T/p/build/wiring/graph.json")"

# ---- what the map must say
has "unread technology" "WARNING unread: Go : 1 fichier" "$o"
has "new folder" "WARNING new:" "$o"
q() { python3 -c 'import json,sys; g=json.load(open(sys.argv[1])); print(eval(sys.argv[2]))' "$T/p/build/wiring/graph.json" "$1"; }
is "screen nobody leads to" "['p:app:lost.html']" "$(q "[r['id'] for r in g['orphans']['screens'] if r['check']]")"
is "a hand-run script with a usage line is not suspect" "[False]" "$(q "[r['check'] for r in g['orphans']['scripts'] if r['p']=='bin/all.sh']")"
is "git: modified, new, committed" "mod new ok" "$(q "' '.join([g['nodes']['f:bin/2_send.sh']['git'], next(r['git'] for l in g['orphans'].values() for r in l if r.get('p')=='tool/new.sh'), g['nodes']['f:bin/1_build.sh']['git']])")"
is "source or generated" "gen src" "$(q "g['nodes']['f:data/report.html']['kind']+' '+g['nodes']['f:data/values.json']['kind']")"
is "order of a chain" "1 2" "$(q "' '.join(str(e['step']) for e in g['edges'] if e['a']=='f:bin/all.sh')")"
hasnt "secrets are not copied" CANARY "$(cat "$T/p/build/wiring/"*; python3 "$W/wiring.py" scan "$T/p")"
page="$(cat "$T/p/build/wiring/index.html")"; has "page: the warning is shown" "Carte incomplète" "$page"; hasnt "page: no temporary marker" "/*VIZ*/" "$page"
is "nothing else written in the project" "?? tool/new.sh" "$("${G[@]}" status --short | grep -v 2_send)"

# ---- bad input
rc() { python3 "$W/wiring.py" "$@" >/dev/null 2>&1; echo $?; }
is "no settings" 2 "$(rc "$T/p/bin")"; is "no folder" 2 "$(rc "$T/none")"; is "unknown option" 2 "$(rc "$T/p" --x)"
echo '{"title":"x","roots":["nope"],"zones":[],"spaces":[]}' > "$T/bad.json"; has "wrong root is named" "root not found: nope" "$(python3 "$W/wiring.py" "$T/p" --settings "$T/bad.json" 2>&1)"
echo '{"title":' > "$T/bad.json"; is "broken JSON" 2 "$(rc "$T/p" --settings "$T/bad.json")"
# ---- a work folder as target, the refresh line, the command through a symbolic link
cfg="$(cat "$T/p/.claude/wiring.json")"; mkdir -p "$T/p/work-a/wiring" "$T/other" "$T/link"; printf '%s\n' "$cfg" > "$T/p/work-a/wiring/wiring.json"
o="$(cd "$T/p" && python3 "$W/wiring.py" --work work-a 2>&1)"; is "work: exit code" 0 $?
is "work: page under the work folder" yes "$([ -f "$T/p/work-a/wiring/index.html" ] && [ -f "$T/p/work-a/wiring/links.tsv" ] && echo yes)"
is "work: self-ignore file" "*" "$(cat "$T/p/work-a/wiring/.gitignore" 2>&1)"
is "work: git sees nothing of it" "" "$("${G[@]}" status --porcelain -uall | grep work-a)"
hasnt "work: no NOTE" "not ignored by git" "$o"
has "work: skill call when settings are missing" "/gist:wiring work none" "$(cd "$T/p" && python3 "$W/wiring.py" --work none 2>&1)"
echo '# kept' > "$T/p/work-a/wiring/.gitignore"; o2="$(python3 "$W/wiring.py" "$T/p" --work "$T/p/work-a" 2>&1)"
is "work: an existing ignore file is kept" "# kept" "$(cat "$T/p/work-a/wiring/.gitignore")"; echo '*' > "$T/p/work-a/wiring/.gitignore"

printf '#!/bin/sh\n' > "$T/other/wiring"; chmod +x "$T/other/wiring"
o="$(cd "$T/p" && PATH="$T/other:$PATH" python3 "$W/wiring.py" --work work-a 2>&1)"; last="$(tail -n 1 <<<"$o")"
has "refresh line: script path when no command" "refresh: python3 $(realpath "$W")/wiring.py " "$last"
tsv="$(cat "$T/p/work-a/wiring/links.tsv" 2>/dev/null)"; rm -f "$T/p/work-a/wiring/index.html" "$T/p/work-a/wiring/links.tsv"
case "$last" in "refresh: "*) (cd "$T" && bash -c "${last#refresh: }" >/dev/null 2>&1);; esac
is "refresh line: rebuilds the same page from elsewhere" yes "$([ -f "$T/p/work-a/wiring/index.html" ] && [ -n "$tsv" ] && [ "$tsv" = "$(cat "$T/p/work-a/wiring/links.tsv")" ] && echo yes)"

ln -s "$(realpath "$W")/wiring.py" "$T/link/wiring"
o="$(cd "$T/p" && PATH="$T/link:$PATH" wiring 2>&1)"; is "symbolic link, no argument: exit code" 0 $?
has "symbolic link, no argument: page" "page: $(realpath "$T/p")/build/wiring/index.html" "$o"
has "refresh line: short command" "refresh: wiring $(realpath "$T/p")" "$(tail -n 1 <<<"$o")"
o="$(cd "$T/p/bin" && python3 "$W/wiring.py" 2>&1)"; is "no argument, no settings: exit code" 2 $?
has "no argument, no settings: points to help" "--help" "$o"
python3 "$W/wiring.py" --help >/dev/null 2>&1; is "help exit code" 0 $?
# ---- PHP: calls and includes between files, links built while the code runs
g() { mkdir -p "$(dirname "$T/q/$1")"; cat > "$T/q/$1"; }
g lib/text.php <<'X'
<?php
function clean($s) { return trim($s); }
function shout($s) { return strtoupper(clean($s)); }
X
g web/page.php <<'X'
<?php
require_once dirname(__DIR__) . '/lib/text.php';
include __DIR__ . '/parts/head.php';
// shout('in a comment')
echo "shout(1) in a string";
echo clean($_GET['q']);
X
g web/parts/head.php <<<'<p><?= shout("x") ?></p><script>clean(1)</script>'
g web/parts/foot.php <<<'<hr>'
g web/run.php <<'X'
<?php
const PARTS = '/parts/';
require __DIR__ . PARTS . 'foot.php';
require __DIR__ . '/parts/' . $_GET['p'] . '.php';
$step = 'step_' . $_GET['s'];
$step();
X
g .claude/wiring.json <<<'{"title":"Q","roots":["lib","web"],"spaces":[],"zones":[{"id":"web","label":"Web","paths":["web/","lib/"]}]}'
git -C "$T/q" init -q
python3 "$W/wiring.py" "$T/q" >/dev/null 2>&1; is "php: exit code" 0 $?
got="$(tail -n +2 "$T/q/build/wiring/links.tsv" 2>/dev/null | cut -f1-3 | sed 's/\t/ /g' | LC_ALL=C sort)"
want="$(LC_ALL=C sort <<'X'
f:web/page.php calls f:lib/text.php
f:web/page.php calls f:web/parts/head.php
f:web/parts/head.php calls f:lib/text.php
f:web/run.php calls f:web/parts/foot.php
X
)"
is "php: calls and includes, nothing invented" "" "$(diff <(echo "$want") <(echo "$got"))"
has "php: a derived link is marked guessed" "guessed: web/run.php:3" "$(cat "$T/q/build/wiring/links.tsv" 2>/dev/null)"
is "php: unresolved links are counted on their file" "f:web/run.php=2" "$(python3 -c 'import json,sys; print(" ".join(k+"="+str(len(n["unres"])) for k,n in json.load(open(sys.argv[1]))["nodes"].items() if n.get("unres")))' "$T/q/build/wiring/graph.json" 2>&1)"

# ---- Markdown: wikilinks, relative links, paths cited between backticks
m() { mkdir -p "$(dirname "$T/m/$1")"; cat > "$T/m/$1"; }
m notes/a.md <<'X'
See [[b]], [[b|again]], [[sub/c#part]], [[dup]] and [[nope]].
A [relative link](sub/c.md#part), [the web](https://example.org/x.md), [here](#top).
Run `tools/run.py`, not `missing.py`.
```
[[inside-a-fence]]
```
Write `[[inside-code]]`.
X
m notes/b.md <<<'b'
m notes/sub/c.md <<<'c'
m notes/dup.md <<<'d'
m other/dup.md <<<'d'
m tools/run.py <<<'print(1)'
m .claude/wiring.json <<<'{"title":"M","roots":["notes","other","tools"],"spaces":[],"zones":[{"id":"n","label":"Notes","paths":["notes/"]}]}'
git -C "$T/m" init -q
python3 "$W/wiring.py" "$T/m" >/dev/null 2>&1
got="$(tail -n +2 "$T/m/build/wiring/links.tsv" 2>/dev/null | cut -f1-3 | sed 's/\t/ /g' | LC_ALL=C sort)"
want="$(LC_ALL=C sort <<'X'
f:notes/a.md links f:notes/b.md
f:notes/a.md links f:notes/sub/c.md
f:notes/a.md mentions f:tools/run.py
X
)"
unres() { python3 -c 'import json,sys; print(" ".join(k+"="+str(len(n["unres"])) for k,n in json.load(open(sys.argv[1]))["nodes"].items() if n.get("unres")))' "$1" 2>&1; }
is "markdown: links, mentions and unresolved" "$want
f:notes/a.md=2" "$got
$(unres "$T/m/build/wiring/graph.json")"

# ---- a folder that git ignores, included on demand
i() { mkdir -p "$(dirname "$T/i/$1")"; cat > "$T/i/$1"; }
i .gitignore <<<$'out/\nbuild/'
i src/doc.md <<<'x'
i out/make.py <<<'open(__file__.replace("x", "y"))'
i build/make.py <<'X'
from pathlib import Path
Path(__file__).parent.parent.joinpath
open(Path(__file__).parent.parent / "src/doc.md")
X
i build/.venv/lib/dep.py <<<'1'
i build/env/pyvenv.cfg <<<'1'
i build/env/dep.py <<<'1'
i build/node_modules/dep.js <<<'1'
i build/__pycache__/dep.pyc <<<'1'
i build/private.md <<<'CANARY-4'
S='{"title":"I","roots":["src"],"never_read":["build/private.md"],"spaces":[],"zones":[{"id":"s","label":"S","paths":["src/","build/"]}]'
mkdir -p "$T/i/.claude"; echo "$S}" > "$T/i/.claude/wiring.json"; git -C "$T/i" init -q
read_() { python3 "$W/wiring.py" "$T/i" 2>&1 | grep -o 'files read: [0-9]*'; tail -n +2 "$T/i/build/wiring/links.tsv" | cut -f1-3 | sed 's/\t/ /g'; }
before="$(read_)"; echo "$S,\"include_ignored\":[\"build\"]}" > "$T/i/.claude/wiring.json"
is "ignored folder: read only when the settings name it" "files read: 1
files read: 2
f:build/make.py reads f:src/doc.md" "$before
$(read_)"

echo "wiring tests: $ok passed, $ko failed"; [ "$ko" -eq 0 ]
