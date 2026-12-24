#!/usr/bin/env python3
"""wiring: compact inventory of the technical files of a project, the only input needed to write the settings. No LLM.
Usage: scan.py <repo root> <folder> [<folder>...]   Prints names, counts and header lines. Never opens a secret-named or owner-only file."""
import collections, os, re, subprocess, sys
ROOT = sys.argv[1].rstrip('/') + '/'
SECRET = re.compile(r'\.env|secret|credential|passwd|token|\.(key|pem|p12|pfx|crt)$|npmrc|pypirc', re.I)
CODE = ('.sh', '.bash', '.py', '.php', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.jsx', '.html', '.css', '.conf', '.tmpl', '.tf', '.go', '.rs', '.rb', '.java', '.vue', '.svelte', '.sql', 'Makefile', 'Dockerfile')
def shebang(f):
    try: return '.' not in os.path.basename(f) and os.stat(ROOT + f).st_mode & 0o044 and not SECRET.search(f) and open(ROOT + f, 'rb').read(2) == b'#!'
    except OSError: return False
fs = []
for a in sys.argv[2:]:
    for o in (['ls-files'], ['ls-files', '-o', '--exclude-standard']): fs += subprocess.run(['git', '-C', ROOT, *o, a], capture_output=True, text=True).stdout.split('\n')
fs = sorted({f for f in fs if (f.endswith(CODE) or f.endswith(('SKILL.md', 'hooks.json')) or re.search(r'(^|/)commands/[\w-]+\.md$', f) or os.path.isfile(ROOT + f) and shebang(f)) and '/node_modules/' not in f and os.path.isfile(ROOT + f) and os.stat(ROOT + f).st_mode & 0o044})   # owner-only files are never opened
print('# FOLDERS (technical files by type)')
d = collections.defaultdict(collections.Counter)
for f in fs: d[os.path.dirname(f)][os.path.splitext(f)[1] or 'script'] += 1
for k, c in sorted(d.items()): print(k, ' '.join(f'{x}:{n}' for x, n in c.most_common()))
def head(f): return open(ROOT + f, encoding='utf-8', errors='replace').read()
print('\n# SCRIPTS (first words of the header)')
for f in fs:
    if (f.endswith(('.sh', '.py', 'SKILL.md', '.ts', '.mjs')) or '/commands/' in f or '.' not in os.path.basename(f)) and not SECRET.search(f):
        t = head(f); m = re.search(r'^(?:#(?!!)\s*|//\s*|"""|\'\'\'|description:\s*)(.{8,160})', t, re.M); print(f, '|', m[1] if m else '')
print('\n# SHELL FILES THAT DEFINE PATHS (names only)')
for f in fs:
    if f.endswith(('.sh', '.conf')) and not SECRET.search(f):
        v = re.findall(r'^\s*([A-Z][A-Z0-9_]+)="(?=[^"\n]*/)', head(f), re.M)
        if v: print(f, ' '.join(v))
print('\n# CLAUDE CODE HOOKS (event: scripts)')
for f in fs:
    if f.endswith('hooks.json'):
        import json
        for ev, g in (json.loads(head(f)).get('hooks') or {}).items(): print(f, ev + ':', ' '.join(sorted({h['command'].split('/')[-1].strip('"') for x in g for h in x['hooks'] if 'command' in h})))
print('\n# PHP ROUTERS (routes by file)')
for f in fs:
    if f.endswith('.php') and not SECRET.search(f):
        r = re.findall(r"case '((?:GET |POST )?/[\w/-]*)'", head(f)); j = re.search(r"preg_match\('#\^/\(([a-z|]+)\)", head(f))
        if r: print(f, len(r), 'routes', ('journeys: ' + j[1]) if j else '', ' '.join(r[:40]))
print('\n# HTML FOLDERS (pages and folders they link to)')
h = collections.defaultdict(list)
for f in fs:
    if f.endswith('.html'): h[os.path.dirname(f)].append(f)
for k, l in sorted(h.items()):
    if len(l) < 3 and '/archive' in k: continue
    out = collections.Counter(os.path.normpath(os.path.join(k, x.split('?')[0])) if not x.startswith('/') else x for f in l for x in re.findall(r'href="((?!https?:|mailto:|#|data:)[^"#]+)"', head(f)) if not x.endswith(('.css', '.js')))
    ext = collections.Counter(x if x.startswith('/') else os.path.dirname(x) for x in out if x.startswith('/') or os.path.dirname(x) != k)
    print(k, len(l), 'pages:', ' '.join(os.path.basename(x)[:-5] for x in l[:16]), '| leaves to:', ' '.join(list(ext)[:8]) or '-')
