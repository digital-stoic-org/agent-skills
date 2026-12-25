#!/usr/bin/env python3
"""wiring: draw how the elements of a project are connected. One page, no LLM.
Usage: wiring.py [<folder>] [--settings FILE] [--out DIR]  read the project and (re)build its page; folder default: the current directory
       wiring.py [<folder>] --work DIR                      same, for one piece of work: settings and page in DIR/wiring/, hidden from git
       wiring.py scan <folder> [<folder>...]               inventory, to write the settings (first time)
Settings: <folder>/.claude/wiring.json (format: settings.md). Page: <folder>/build/wiring/index.html, with links.tsv beside it for an LLM.
Drawn: the links between the project files read in the folders listed in the settings ("roots"), committed or not. Never only temporary files.
In Markdown, wikilinks and relative links are links; a path cited between backticks is a weaker "mention". A target that matches no file or several is counted, never guessed.
Folders that git ignores are read only when the settings name them ("include_ignored"); environments, caches and dependencies stay out, "never_read" still applies.
"work" names where the settings and the page are written (DIR/wiring/), not what is drawn.
With --work, an explicit --settings or --out wins. The last line of a successful run is the command that rebuilds the page.
Exit: 0 page built (warnings are printed), 1 failure, 2 usage, missing or invalid settings. Needs python3, git and bun."""
import json, os, shlex, shutil, subprocess, sys
D = os.path.dirname(os.path.realpath(__file__))
def stop(msg, code=2): print('wiring: ' + msg, file=sys.stderr); sys.exit(code)
def root(p):
    if not os.path.isdir(p): stop(f'no such folder: {p}')
    r = subprocess.run(['git', '-C', p, 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    if r.returncode: stop(f'{p} is not in a git repository')
    return os.path.realpath(r.stdout.strip())
KEYS = {'title': str, 'project': list, 'roots': list, 'exclude': list, 'never_read': list, 'include_ignored': list, 'left_out': list, 'env_files': list, 'outside': list, 'spaces': list, 'zones': list, 'links': list, 'menu_threshold': (int, float)}
def check(s, R):
    """Problems of the settings that would make the map wrong or crash the reader."""
    bad = [f'unknown key "{k}"' for k in s if k not in KEYS] + [f'"{k}" has the wrong type' for k, t in KEYS.items() if k in s and not isinstance(s[k], t)]
    bad += [f'missing key "{k}"' for k in ('title', 'roots', 'zones', 'spaces') if k not in s]
    if bad: return bad
    ab = lambda p: p if p.startswith('/') else os.path.join(R, p)
    bad += [f'root not found: {p}' for p in s['roots'] if not os.path.isdir(ab(p))]
    bad += [f'include_ignored: folder not found: {p}' for p in s.get('include_ignored', []) if not os.path.isdir(ab(p))]
    for z in s['zones']:
        if not {'id', 'label', 'paths'} <= z.keys(): bad.append(f'zone without id, label or paths: {z}')
    for x in s['spaces']:
        if not {'id', 'label', 'type', 'src'} <= x.keys(): bad.append(f'space without id, label, type or src: {x}')
        elif x['type'] not in ('html', 'php-router', 'weweb'): bad.append(f'space {x["id"]}: unknown type {x["type"]}')
        elif not os.path.isdir(ab(x['src'])): bad.append(f'space {x["id"]}: folder not found: {x["src"]}')
    for l in s.get('links', []):
        if not {'from', 'rel', 'to', 'why'} <= l.keys() or l.get('rel') not in ('appelle', 'lit', 'écrit', 'déclenche'): bad.append(f'link needs from, rel (appelle|lit|écrit|déclenche), to, why: {l}')
    return bad
def main(a):
    if a and a[0] in ('-h', '--help'): print(__doc__); return 0
    if a and a[0] == 'scan':
        if len(a) < 2: stop('scan needs a folder')
        R = root(a[1]); rel = [os.path.relpath(os.path.realpath(p), R) for p in a[1:]]
        if any(p.startswith('..') for p in rel): stop('all folders must be in the same repository')
        print(f'# REPOSITORY ROOT\n{R}\n'); sys.stdout.flush()
        return subprocess.run([sys.executable, D + '/scan.py', R, *rel]).returncode
    opt = {}; pos = []; it = iter(a)
    for x in it:
        if x in ('--settings', '--out', '--work'):
            opt[x] = next(it, None)
            if not opt[x]: stop(f'{x} needs a value')
        elif x.startswith('-'): stop(f'unknown option {x}')
        else: pos.append(x)
    if len(pos) > 1: stop('give one folder')
    f = os.path.realpath(pos[0] if pos else '.'); R = root(f)
    work = opt.get('--work'); wd = work and os.path.realpath(work) + '/wiring'
    sf = os.path.realpath(opt.get('--settings') or (wd + '/wiring.json' if work else f + '/.claude/wiring.json')); out = os.path.realpath(opt.get('--out') or wd or f + '/build/wiring')
    if not os.path.isfile(sf):
        call = ' '.join(['work', work, *pos] if work else pos or ['.'])
        stop(f'no settings yet: {sf}\n  In Claude Code, run: /gist:wiring {call}' + ('' if a else '\n  Other uses: wiring.py --help'))
    if work and (os.path.isdir(wd) or out == wd):    # a work folder is never committed
        os.makedirs(wd, exist_ok=True)
        if not os.path.exists(wd + '/.gitignore'): open(wd + '/.gitignore', 'w', encoding='utf-8').write('*\n')
    try: s = json.load(open(sf, encoding='utf-8'))
    except ValueError as e: stop(f'{sf} is not valid JSON: {e}')
    if not isinstance(s, dict): stop(f'{sf}: an object is expected')
    s.setdefault('project', [os.path.relpath(f, R)] if f != R else ['.'])
    bad = check(s, R)
    if bad: stop(f'{sf}:\n  ' + '\n  '.join(bad))
    if not shutil.which('bun'): stop('bun is needed to build the page', 1)
    os.makedirs(out, exist_ok=True); full = out + '/.settings.json'
    json.dump(s, open(full, 'w', encoding='utf-8'), ensure_ascii=False)
    try:
        r = subprocess.run([sys.executable, D + '/links.py', R, full, out], capture_output=True, text=True)
        if r.returncode: stop('reading failed\n' + r.stderr[-1500:], 1)
        n = json.loads(r.stdout.strip().split('\n')[-1])
        p = subprocess.run([sys.executable, D + '/page.py', R, sf, out], capture_output=True, text=True)
        if p.returncode: stop('page failed\n' + p.stderr[-1500:], 1)
    finally: os.path.exists(full) and os.remove(full)
    c = n['to_check']
    print(f"page: {out}/index.html\nlinks: {n['links']} (text: {out}/links.tsv) | files read: {n['files']} | screens: {n['screens']} | {n['seconds']} s")
    print(f"without link, to check: {c['files']} files, {c['screens']} screens, {c['scripts']} scripts, {c['outputs']} outputs")
    W = json.load(open(out + '/graph.json', encoding='utf-8'))['warnings']
    for w in W: print(f"WARNING {w['kind']}: {w['text']} -> {', '.join(w['files'])}")
    if out.startswith(R + '/') and subprocess.run(['git', '-C', R, 'check-ignore', '-q', out + '/index.html']).returncode: print(f'NOTE: {os.path.relpath(out, R)} is not ignored by git; the page is regenerable (1.6 MB).')
    me = os.path.realpath(__file__); cmd = shutil.which('wiring')
    cmd = ['wiring'] if cmd and os.path.isabs(cmd) and os.path.realpath(cmd) == me else ['python3', me]
    cmd.append(f)
    for k, v in (('--work', work and os.path.dirname(wd)), ('--settings', opt.get('--settings') and sf), ('--out', opt.get('--out') and out)):
        if v: cmd += [k, v]
    print('refresh: ' + shlex.join(cmd))
    return 0
if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
