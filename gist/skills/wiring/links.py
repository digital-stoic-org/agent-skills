#!/usr/bin/env python3
"""wiring: settings + project files -> <out>/graph.json and <out>/links.tsv. No LLM, reads only; every link carries its proof (file:line).
Usage: links.py <repo root> <settings.json> <out dir>      (normally started by wiring.py)
One reader per technology: shell, Python, JavaScript and TypeScript, Claude Code hooks, skills and commands, Dockerfile, PHP files, PHP router, static HTML pages, Markdown links, WeWeb export.
What no reader understands is listed in "warnings", never passed over in silence. Secret-named and owner-only files are never opened."""
import ast, collections, glob, hashlib, json, os, re, shlex, subprocess, sys, time, urllib.parse
T0 = time.time(); TIMES = {}
ROOT = os.path.realpath(sys.argv[1]) + '/'; S = json.load(open(sys.argv[2])); OUTD = sys.argv[3]
SECRET = re.compile(r'(^|/)\.env|secret|credential|passwd|auth-tokens|(^|/)private(/|$)|\.(key|pem|p12|pfx|crt)$|npmrc|pypirc', re.I)
OUTSIDE = [os.path.normpath(p) for p in S.get('outside', [])]
N, E = {}, {}
def ab(p): return os.path.normpath(p if p.startswith('/') else ROOT + p)
def rel(p): return p[len(ROOT):] if p.startswith(ROOT) else p
def rd(p):
    if SECRET.search(rel(p)) or not os.stat(p).st_mode & 0o044: return ''
    return open(p, encoding='utf-8', errors='replace').read()
def globre(g):
    """* stays inside a folder, ** crosses folders."""
    o = re.escape(g).replace(r'\*\*/', '(?:.*/)?').replace(r'\*\*', '.*').replace(r'\*', '[^/]*').replace(r'\?', '[^/]')
    return re.compile(o + r'(?:/.*)?$' if not g.endswith('*') else o + '$')
EXCL = [globre(g) for g in S.get('exclude', [])]
def excluded(r): return any(x.match(r) for x in EXCL)
NEVER = [globre(g) for g in S.get('never_read', [])]
def lnum(t, i): return t[:i].count('\n') + 1
def git(*a): return subprocess.run(['git', '-C', ROOT, *a], capture_output=True, text=True).stdout
ROOTS = [r.rstrip('/') for r in S['roots']]
tracked = set(filter(None, git('ls-files', '-z', *ROOTS).split('\0')))
untracked = set(filter(None, git('ls-files', '-o', '--exclude-standard', '-z', *ROOTS).split('\0')))
modified = set(filter(None, git('diff', '--name-only', '-z', 'HEAD', '--', *ROOTS).split('\0')))
# folders that git ignores, read only when the settings name them; environments, caches and dependencies stay out
DEPS = re.compile(r'(^|/)(node_modules|bower_components|vendor|site-packages|\.?venv|\.tox|__pycache__|\.cache|\.\w+_cache|\.git)/|\.pyc$')
INCL = [r.rstrip('/') for r in S.get('include_ignored', [])]
VENV = {}
def in_venv(f):
    d = os.path.dirname(f)
    if d not in VENV: VENV[d] = bool(d) and (os.path.isfile(ROOT + d + '/pyvenv.cfg') or in_venv(d))
    return VENV[d]
def own_output(f):
    """A page built by this tool, here or elsewhere: never read back."""
    d = os.path.dirname(ROOT + f)
    return os.path.realpath(d) == os.path.realpath(OUTD) or os.path.isfile(d + '/links.tsv') and os.path.isfile(d + '/graph.json')
ignored = {f for f in (git('ls-files', '-o', '-i', '--exclude-standard', '-z', *INCL).split('\0') if INCL else []) if f and not DEPS.search(f) and not in_venv(f) and not own_output(f)}
FILES = sorted(f for f in tracked | untracked | ignored if os.path.isfile(ROOT + f) and not excluded(f) and not any(x.match(f) for x in NEVER) and '/node_modules/' not in f)
FSET = set(FILES)
TIMES['liste des fichiers et état git'] = time.time() - T0
LANG = {}
def lang(r):
    """sh, py, js or None: by extension, else by the first line."""
    if r in LANG: return LANG[r]
    x = os.path.splitext(r)[1]; k = {'.sh': 'sh', '.bash': 'sh', '.py': 'py', '.mjs': 'js', '.cjs': 'js', '.ts': 'js', '.tsx': 'js', '.jsx': 'js', '.php': 'php'}.get(x)
    if not k and x in ('', '.js') and os.path.isfile(ROOT + r) and not SECRET.search(r):
        t = rd(ROOT + r) if x == '.js' else open(ROOT + r, 'rb').read(80).decode('utf-8', 'replace'); h = t.split('\n')[0]
        if h.startswith('#!'): k = 'js' if 'node' in h or 'bun' in h else 'py' if 'python' in h else 'sh' if 'sh' in h else None
        elif x == '.js' and re.search(r'\bprocess\.(exit|argv|stdin|env|stdout)|module\.exports|require\("(?:node:)?fs"\)', t) and not re.search(r'\b(window|document)\.', t): k = 'js'
    LANG[r] = k; return k
def plugin_root(p):
    while p.startswith(ROOT) and p != ROOT:
        if os.path.isfile(p + '/.claude-plugin/plugin.json'): return p
        p = os.path.dirname(p)
def zone(r):
    for z in S['zones']:
        if any(r == p.rstrip('/') or r.startswith(p if os.path.isdir(ROOT + p) is False else p.rstrip('/') + '/') for p in z['paths']): return z['id']
    return ''
def node(i, label, kind, group='', path='', view=''):
    n = N.setdefault(i, dict(id=i, label=label, kind=kind, group=group, path=path)); return i
def norm(q):
    """A path that reaches the project through a link (a symlink) -> its real form."""
    q = os.path.normpath(q)
    if q.startswith('/') and not q.startswith(ROOT):
        z = os.path.realpath(q)
        if z.startswith(ROOT): return z
    return q
def fnode(p):
    """Any absolute path -> node. Files and folders of the repository keep their name; outside folders are cut to two levels."""
    p = norm(p)
    for o in OUTSIDE:
        if p == o or p.startswith(o + '/'):
            base = os.path.dirname(o); parts = p[len(base) + 1:].split('/')[:2]; q = base + '/' + '/'.join(parts)
            isdir = os.path.isdir(q) or '.' not in parts[-1]
            return node('d:' + q, '/'.join(parts) + ('/' if isdir else ''), 'data')
    if not p.startswith(ROOT): return None
    r = rel(p)
    if SECRET.search(r) and not (r in FSET and r.endswith(('.sh', '.py', '.js'))): return None      # code with a sensitive name: shown by name, never opened
    isdir = os.path.isdir(p); name = os.path.basename(r)
    if re.match(r'(index|main|README|mod|__init__|setup|config)\b', name) or name in ('src', 'lib', 'php', 'site', 'data', 'assets', 'pages', 'public', 'scripts'): name = '/'.join(r.split('/')[-2:])
    sk = re.search(r'(?:^|/)(?:skills/([\w-]+)/SKILL\.md|commands/([\w-]+)\.md)$', r)
    if sk:
        pr = plugin_root(os.path.dirname(p)); pre = json.load(open(pr + '/.claude-plugin/plugin.json')).get('name', '') + ':' if pr else ''
        return node('f:' + r, '/' + pre + (sk[1] or sk[2]), 'skill', zone(r), r)
    if name == 'Dockerfile': return node('f:' + r, '/'.join(r.split('/')[-2:]), 'script', zone(r), r)
    if not isdir and '.' not in name: name = '/'.join(r.split('/')[-2:])
    return node('f:' + r, name + ('/' if isdir else ''), 'script' if not isdir and os.path.isfile(p) and lang(r) else 'data', zone(r), r)
def edge(a, r, b, f, line, view, n=1, **k):
    if not a or not b or a == b: return
    key = (a, r, b, view)
    if key in E:
        E[key]['n'] += n
        if not k.get('guessed'): E[key].pop('guessed', None)
    else: E[key] = dict(a=a, rel=r, b=b, proof=rel(f) + (':%d' % line if line else ''), view=view, n=n, **k)

# ---------- shell ----------
def expand(s, v):
    for _ in range(8):
        t = re.sub(r'\$\{(\w+):?-([^}]*)\}', lambda m: v.get(m[1]) or m[2], s)
        t = re.sub(r'\$\{(\w+)%/\}', lambda m: v[m[1]].rstrip('/') if m[1] in v else m[0], t)
        t = re.sub(r'\$\{(\w+)\}|\$(\w+)', lambda m: v.get(m[1] or m[2], m[0]), t)
        if t == s: break
        s = t
    return s
def cut(s):
    """Path with a part known only at run time -> its folder."""
    s = s.replace('\0', ''); s = re.split(r'[$*`]', s)[0] if re.search(r'[$*`]', s) else s + '\0'
    return s[:-1] if s.endswith('\0') else s[:s.rfind('/') + 1]
def sh_assign(l, me, v):
    m = re.match(r'\s*(?:export\s+|local\s+|readonly\s+)?(\w+)=(.*)$', l)
    if not m: return False
    k, x = m[1], m[2].strip()
    x = re.sub(r'"?\$\((?:readlink|realpath) -f "?\$(?:\{BASH_SOURCE\[0\]\}|0)"?\)"?', '"$0"', x)
    if x == '"$0"': v[k] = me; return True
    if re.match(r'"\$\(cd "\$\(dirname "\$(\w+)"\)', x) and v.get(re.match(r'"\$\(cd "\$\(dirname "\$(\w+)"\)', x)[1]) == me: x = re.sub(r'\$\(dirname "\$\w+"\)', '$(dirname "$0")', x)
    c = re.match(r'''"?\$\(cd "?\$\(dirname "?\$(?:\{BASH_SOURCE\[0\]\}|0)"?\)((?:/\.\.)*)"? (?:>/dev/null )?&& pwd\)"?''', x)
    if c: v[k] = os.path.normpath(os.path.dirname(me) + c[1]); return True
    if re.match(r'''"?\$\(''', x): v.pop(k, None); return True
    q = re.match(r'"([^"]*)"|\'([^\']*)\'|(\S*)$', x)
    if q:
        val = q[1] if q[1] is not None else q[2] if q[2] is not None else q[3]
        if val: v[k] = expand(val, v) if q[2] is None else val
    return bool(q)
BASEV = {'HOME': os.path.expanduser('~')}
for f in S.get('env_files', []):
    for l in rd(ab(f)).split('\n'): sh_assign(l, ab(f), BASEV)
def shell(f):
    p = ROOT + f; t = rd(p); me = fnode(p); v = dict(BASEV); cwd = [os.path.dirname(p)]; L, buf, st, tag = [], '', 0, None
    for i, l in enumerate(t.split('\n'), 1):                      # logical lines: heredocs dropped, continued lines joined
        if tag:
            if l.strip() == tag: tag = None
            continue
        if re.match(r'\s*#', l): continue
        l = re.sub(r'\s#\s.*$', '', l); h = re.search(r'<<-?\s*[\'"]?(\w+)[\'"]?', l)
        if h: tag = h[1]; l = l.replace(h[0], '')
        st = st if buf else i
        if l.rstrip().endswith('\\'): buf += l.rstrip()[:-1] + ' '; continue
        L.append((st, buf + l)); buf = ''
    fns = {m[1]: m[2] for m in (re.match(r'\s*(\w+)\(\) \{(.*\$[1@].*)\}\s*$', l) for _, l in L) if m}
    nets = {m[1] for m in re.finditer(r'^(\w+)\(\) \{(.*?)^\}', t, re.M | re.S) if re.search(r'\bcurl\b|\bwget\b', m[2])} | {'curl', 'wget'}
    def split(l):
        """Commands of a line, separators inside quotes left alone; each with its output redirection."""
        out, cur, q, j = [], '', None, 0
        while j < len(l):
            c = l[j]
            if c == '\\' and q != "'": cur += l[j:j + 2]; j += 2; continue
            if q: q = None if c == q else q
            elif c in '"\'': q = c
            elif l[j:j + 2] in ('&&', '||'): out.append(cur); cur = ''; j += 2; continue
            elif c in ';|' : out.append(cur); cur = ''; j += 1; continue
            elif c == '>' and cur[-1:] in ' \t0123456789&' and cur:
                m = re.match(r'>>?\s*("[^"]*"|[^\s;&|)]+)', l[j:])
                if m and not re.search(r'\d$|&$', cur) and not m[1].startswith('&'): cur += '\0' + m[1].strip('"') + '\0'
                if m: cur = re.sub(r'\d$', '', cur) if re.search(r'\s\d$', cur) else cur; j += m.end(); continue
            cur += c; j += 1
        return [x.strip() for x in out + [cur] if x.strip()]
    def run(i, l, v, depth=0):
        l = l.strip()
        if re.match(r'\w+="?\$\((?:cd|readlink|realpath) ', l) and '; ' not in l and sh_assign(l, p, v): return
        for a1 in re.finditer(r'(?:^|; )(\w+="?\$\((?:cd|readlink|realpath) .*?\)"?|\w+="[^"$]*\$\w+/[\w./-]+")(?=; |$)', l): sh_assign(a1[1], p, v); l = l.replace(a1[1], ':', 1)
        l = re.sub(r'\$\(dirname "?\$(?:\{BASH_SOURCE\[0\]\}|0)"?\)', os.path.dirname(p), l)
        if re.match(r'(?:\w+)="?\$\(cd ', l) and sh_assign(l, p, v): return
        l = re.sub(r'\$\(([^()]*(?:\([^()]*\))?[^()]*)\)', lambda m: subs(m, i, v, depth), l)
        for t2 in re.findall(r'\[\[(.*?)\]\]', l):
            for m in re.finditer(r'-[fs] "([^"]+)"', t2): put('lit', m[1], v, i, only_known=True)
        l = re.sub(r'\[\[.*?\]\]', '[ ]', l)
        for c in split(l):
            c = re.sub(r'^\(?[\w*?|".-]+\)\s+', '', c)          # arm of a case
            c = re.sub(r'^(?:(?:if|then|else|elif|do|while|until|!|\(|\{)\s+)+', '', c); m = re.match(r'for (\w+) in (.+)$', c)
            if m: v[m[1]] = expand(m[2].replace('"', ''), v); continue
            if re.match(r'\w+\(\)', c): continue
            if c.startswith('['):
                for m in re.finditer(r'-[fs] "([^"]+)"', c): put('lit', m[1], v, i, only_known=True)
                continue
            for m in re.finditer('\0([^\0]*)\0', c):
                if re.fullmatch(r'[\w./$~{}:%#*-]*[/$.][\w./$~{}:%#*-]*', m[1]) and m[1][0] != '-': put('écrit', m[1], v, i)
            c = re.sub('\0[^\0]*\0', ' ', c).strip()
            if c and not re.match(r'(?:\S*/)?(?:echo|printf|die|mkdir|rm|chmod|trap|set|find|shopt|usage|test|exit|return|break|continue|local \w+$)(?:\s|$)', c): cmd(i, c, v, depth)
    def subs(m, i, v, depth):
        if depth < 3 and not re.match(r'(cd|dirname|basename|date|id|pwd|tailscale|mktemp|realpath)\b', m[1]): run(i, m[1], v, depth + 1)
        return '$DYN'
    steps = [0]
    def put(r, x, v, i, only_known=False):
        x = cut(expand(x, v))
        if re.match(r'https?://[\w.-]+', x): h = x.split('/')[2].rstrip('*'); e = node('x:' + h, h, 'ext'); edge(me, r, e, p, i, 'pub'); return
        if not x or x in ('/', '.') or x.startswith(('/dev/', '/tmp', '/usr/')) and not x.startswith(ROOT): return
        if x.endswith(('.tmp', '.part')): return
        if not x.startswith('/') and cwd[0] is None: return                      # after a cd to a folder known only at run time
        q = norm(x if x.startswith('/') else cwd[0] + '/' + x)
        if r == 'écrit' and q.startswith(ROOT) and (not os.path.isdir(os.path.dirname(q)) or not x.startswith('/') and not os.path.exists(q)): return
        n = fnode(q) if (q.startswith('/') and (r == 'écrit' or os.path.exists(q) or any(q.startswith(o) for o in OUTSIDE))) else None
        if n and not (only_known and N[n]['id'].startswith('f:')) : edge(me, r, n, p, i, 'pub')
    def cmd(i, c, v, depth):
        while True:
            m = re.match(r'(\w+)=("[^"]*"|\'[^\']*\'|\S*)\s+(?=\S)', c)
            if not m: break
            c = c[m.end():]
        if sh_assign(c, p, v) or not c: return
        c = re.sub(r'<\s*\(.*?\)|<<<', ' ', c)
        try: a = shlex.split(c)
        except ValueError: a = c.replace('"', ' ').split()
        if not a: return
        if a[0].startswith('$'):
            x = expand(a[0], v)
            if '$' not in x: a = x.split() + a[1:]
        k = os.path.basename(a[0]); args = [x for x in a[1:]]; path = [x for x in args if not x.startswith(('-', '(')) and ('/' in x or '$' in x or re.search(r'\.\w{2,5}$', x))]
        if k in fns and depth < 3:
            b = fns[k].replace('"$@"', ' '.join('"%s"' % x for x in args))
            for j, x in enumerate(args, 1): b = b.replace('$%d' % j, x)
            return run(i, b, v, depth + 1)
        if k == 'cd':
            q = expand(args[0], v) if args else ''
            cwd[0] = os.path.normpath(os.path.join(cwd[0] or '/', q)) if q and '$' not in q and (q.startswith('/') or cwd[0]) else None
            return
        if k in ('.', 'source'):
            if not args: return
            q = expand(re.sub(r'^\$DYN', os.path.dirname(p), args[0]), v)
            if q.startswith(ROOT) and os.path.isfile(q) and not SECRET.search(rel(q)):
                for l2 in rd(q).split('\n'):
                    sh_assign(l2, q, v); m = re.match(r'\s*(\w+)\(\) \{(.*\$[1@].*)\}\s*$', l2)
                    if m: fns.setdefault(m[1], m[2])                         # one-line functions of a sourced file
            return put('lit', q, v, i)
        if k in ('rsync', 'cp', 'mv', 'ln') or (k == 'rclone' and args[0] in ('sync', 'copy')):
            path = [x for x in path if not re.search(r'^(sync|copy)$', x)]
            if len(path) < 2: return
            for x in path[:-1]: put('lit', x, v, i)
            d = expand(path[-1], v); m = re.match(r'([\w.-]+):([\w./-]+)$', d)
            return edge(me, 'écrit', node('x:' + d, m[2] + '\\n(' + m[1].split('.')[-2].upper() + ')', 'ext'), p, i, 'pub') if m else put('écrit', path[-1], v, i)
        if k == 'unzip' and '-d' in args: put('lit', path[0], v, i); return put('écrit', args[args.index('-d') + 1], v, i)
        if k == 'unzip': return
        if k == 'wrangler': 
            for x in path: put('lit', x, v, i)
            pj = next((x.split('=')[1] for x in args if x.startswith('--project-name=')), 'wrangler'); return edge(me, 'écrit', node('x:' + pj, pj + '\\n(Cloudflare)', 'ext'), p, i, 'pub')
        if k in nets:
            for x in args:
                if re.match(r'https?:', expand(x, v)): put('lit', x, v, i)
        known = False
        for j, x in enumerate(args):
            if x in ('-o', '--output') and j + 1 < len(args) and k not in ('find', 'set', 'done', 'grep') and args[j + 1][:1] not in '-(': put('écrit', args[j + 1], v, i); known = True
            elif x in ('-i', '-c') and j + 1 < len(args) and '/' in expand(args[j + 1], v): put('lit', args[j + 1], v, i); known = True
        sc, rest = [], []
        for x in [a[0]] + args:
            q = expand(x, v)
            if '$' in q or q.startswith('-'): rest.append(x); continue
            if '/' not in q and not re.search(r'\.\w+$', q): rest.append(x); continue                 # a bare word is not a path
            if '*' in q and (q.startswith('/') or cwd[0]):
                g = [y for y in map(norm, sorted(glob.glob(os.path.join(cwd[0] or '/', q)))) if y.startswith(ROOT) and os.path.isfile(y) and lang(rel(y)) and y != p]
                if g and len(g) <= 40: sc += g; continue
            c2 = [y for y in (norm(os.path.join(cwd[0] or '/nowhere', q)), norm(os.path.dirname(p) + '/../' + q)) if os.path.isfile(y) and y.startswith(ROOT)]
            if c2 and lang(rel(c2[0])): sc.append(c2[0])
            else: rest.append(x)
        for x in sc:
            if x == p: continue
            edge(me, 'appelle', fnode(x), p, i, 'pub'); e = E.get((me, 'appelle', fnode(x), 'pub'))
            if e and 'step' not in e and not depth: steps[0] += 1; e['step'] = steps[0]
        rest = [x for x in rest if x in path and not re.match('https?:', expand(x, v))]
        if sc and len(rest) >= 2 and re.match(r'(?:\S*/)?(?:python3?|bash|sh|node|bun|[\w.-]+\.(?:sh|py))$', a[0] if not a[0].startswith('$') else expand(a[0], v)): put('lit', rest[0], v, i); put('écrit', rest[-1], v, i)       # tool <in> <out>
        elif k in ('cat', 'yq', 'grep', 'curl', 'awk', 'jq', 'sed', 'pandoc') and not known:
            for x in rest: put('lit', x, v, i)

    for i, l in L: run(i, l, v)
    # safety net: a quoted "$VAR/path" that is a script of the project, in a line too nested for the reader above; and require(...) inside node -e
    done = {e['b'] for e in E.values() if e['a'] == me}
    for i, l in L:
        if re.match(r'\s*(echo|printf|say|cp|rsync)\b', l): continue
        q = [expand(m[0].strip('"'), v) for m in re.finditer(r'"\$\{?\w+\}?(?:/[\w./-]+)?"', l)]
        for m in re.finditer(r'argv\[1\]\s*\+\s*"(/[\w./-]+)"', l): q += [x + m[1] for x in v.values() if x.startswith(ROOT)]
        for x in q:
            if x.startswith(ROOT) and os.path.isfile(x) and x != p and lang(rel(x)):
                b = fnode(x)
                if b not in done or (me, 'appelle', b, 'pub') in E: edge(me, 'appelle', b, p, i, 'pub')
    if steps[0] < 2:
        for e in E.values():
            if e['a'] == me: e.pop('step', None)

# ---------- Node ----------
def args_of(t, i):
    """Arguments of the call whose ( is at i, split at top level."""
    d, q, cur, out = 0, None, '', []
    for j in range(i, min(len(t), i + 1500)):
        c = t[j]
        if q:
            cur += c
            if c == q and t[j - 1] != '\\': q = None
            continue
        if c in '"\'`': q = c
        if c in '([{':
            d += 1
            if d == 1: continue
        if c in ')]}':
            d -= 1
            if d == 0: return out + [cur.strip()] if cur.strip() else out
        if c == ',' and d == 1: out.append(cur.strip()); cur = ''; continue
        cur += c
    return out
JV = {}
def jsval(x, V):
    x = x.strip()
    m = re.fullmatch(r'"([^"]*)"|\'([^\']*)\'|`([^`$]*)`', x)
    if m: return next(y for y in m.groups() if y is not None)
    if re.fullmatch(r'\w+', x): return V.get(x)
    if ' || ' in x: return next((y for y in (jsval(z, V) for z in reversed(x.split(' || '))) if y), None)
    m = re.match(r'path\.(join|resolve|dirname)\(', x)
    if m and x.endswith(')'):
        a = [jsval(y, V) for y in args_of(x, m.end() - 1)]
        if not a or a[0] is None: return None
        if m[1] == 'dirname': return os.path.dirname(a[0])
        return os.path.normpath('/'.join(y if y is not None else '*' for y in a)) if None not in a else '/'.join(a[:a.index(None)]) + '/*'
    m = re.fullmatch(r'(.+?)\s*\+\s*(["\'].*["\'])', x)
    if m: a, b = jsval(m[1], V), jsval(m[2], V); return a + b if a and b else None
    return None
def jsfile(q):
    b = re.sub(r'\.(js|mjs|jsx)$', '', q)
    return next((y for y in (q, *(b + x for x in ('.ts', '.tsx', '.js', '.mjs', '.cjs', '.jsx', '.json', '/index.ts', '/index.js', '.d.ts', '/index.d.ts'))) if os.path.isfile(y)), None)
def jsvars(p):
    if p in JV: return JV[p]
    V = JV[p] = {'__dirname': os.path.dirname(p), '__filename': p}; t = re.sub(r'(?m)(^|[\s;{}])//[^\n]*', lambda m: m[1] + ' ' * (len(m[0]) - len(m[1])), rd(p)); V[''] = t
    for m in re.finditer(r'(?:\b(?:const|let|var)\s+|,\s*)(?:(\w+)|\{([^}]*)\})\s*=\s*(?=[\w"\'`])', t):
        x = args_of('(' + re.split(r'\n|;', t[m.end():m.end() + 400])[0] + ')', 0)
        if not x: continue
        if m[1]:
            z = jsval(x[0], V)
            if z: V.setdefault(m[1], z)
        elif x[0].startswith('require('):
            q = jsval(args_of(x[0], 7)[0], V); q = q and jsfile(q if q.startswith('/') else os.path.normpath(os.path.dirname(p) + '/' + q))
            if q and q.startswith(ROOT) and q != p:
                o = jsvars(q)
                for n in re.findall(r'\w+', m[2]): n in o and V.setdefault(n, o[n])
    return V
def nodejs(f):
    p = ROOT + f; V = jsvars(p); t = V['']; me = fnode(p)
    def at(x):
        if not x or '*' in x: return None
        q = jsfile(x if x.startswith('/') else os.path.normpath(os.path.dirname(p) + '/' + x)); return q if q and q.startswith(ROOT) and q != p else None
    def call(q, i): q and edge(me, 'appelle' if lang(rel(q)) else 'lit', fnode(q), p, lnum(t, i), 'pub')
    for m in re.finditer(r'\b(require|import|spawnSync|spawn|execFileSync|execFile|fork|readFileSync|readFile|readdirSync|writeFileSync|writeFile|appendFileSync)\s*\(', t):
        a = args_of(t, m.end() - 1); k = m[1]
        if not a: continue
        if k in ('require', 'import'):
            x = jsval(a[0], V)
            if x and x.startswith(('.', '/')): call(at(x), m.start())
        elif k.startswith(('spawn', 'exec', 'fork')):
            x = jsval(a[0], V)
            if a[0] == 'process.execPath' or x in ('node', 'bash', 'sh', 'python3'): x = next((y for y in (jsval(z, V) for z in (args_of(a[1], 0) if len(a) > 1 and a[1][:1] == '[' else [])) if y and '/' in y), None)
            if x and '/' in x: call(at(x), m.start())
        else:
            x = jsval(a[0], V); w = k.startswith(('write', 'append'))
            if x and x.startswith('/') and x.startswith(ROOT) and '*' not in x and x != p and (w or os.path.exists(x)): edge(me, 'écrit' if w else 'lit', fnode(x), p, lnum(t, m.start()), 'pub')
    for m in re.finditer(r'\$\{(\w+)\}/([\w./-]+\.(?:md|json|ya?ml|html))', t):                                      # a path given in a message
        q = V.get(m[1]) and os.path.normpath(V[m[1]] + '/' + m[2])
        if q and q.startswith(ROOT) and os.path.isfile(q): edge(me, 'lit', fnode(q), p, lnum(t, m.start()), 'pub')
    for m in re.finditer(r'\b(?:from|import)\s+["\'](\.[^"\']+)["\']', t):
        q = at(m[1]); st = t.rfind('import', 0, m.start() + 6)
        if q and st >= 0 and re.match(r'import\s+type\b[^;]*?from', t[st:m.end()]): edge(me, 'lit', fnode(q), p, lnum(t, m.start()), 'pub')      # types only: read, not run
        else: call(q, m.start())
    # a local function that runs the script named by its first parameter: the call that gives the name proves the link
    for m in re.finditer(r'(?:const (\w+) = \((\w+)[^)]*\) =>|function (\w+)\((\w+)[^)]*\))[^\n]{0,200}?(?:spawnSync|execFileSync)\((?:process\.execPath, \[)?path\.join\(([^)]*?),\s*(\w+)\)', t):
        if m[6] != (m[2] or m[4]): continue
        d = jsval('path.join(' + m[5] + ')', V)
        for c in re.finditer(r'\b' + (m[1] or m[3]) + r'\("([\w./-]+)"', t): d and call(at(d + '/' + c[1]), c.start())

# ---------- Claude Code: hooks and skills ----------
def module_events(p, z, seen):
    if p in seen or SECRET.search(rel(p)): return
    seen.add(p); t = jsvars(p)['']
    for m in re.finditer(r'''\bon\(\s*['"]([\w.-]+)['"]\s*(?:,\s*(\{[^}]*\}))?''', t):
        c = re.search(r'''command:\s*['"]([\w:-]+)['"]''', m[2] or '') if m[1] == 'command.run' else None
        ev = node('ev:/' + c[1], '/' + c[1], 'skill', z) if c else node('ev:' + m[1], m[1], 'event', z)
        edge(ev, 'déclenche', fnode(p), p, lnum(t, m.start()), 'pub')
    for m in re.finditer(r'\b(?:from|import)\s+["\'](\.[^"\']+)["\']', t):
        q = jsfile(os.path.normpath(os.path.dirname(p) + '/' + m[1]))
        if q and q.startswith(ROOT) and lang(rel(q)) == 'js': module_events(q, z, seen)
def hooks_json(f):
    p = ROOT + f; t = rd(p); pr = plugin_root(os.path.dirname(p)) or os.path.dirname(p)
    try: J = json.loads(t)
    except ValueError: return
    H = J.get('hooks') if isinstance(J.get('hooks'), dict) else {}
    for x in J.get('modules') or []:                                       # hooks module: the events are declared in the code, on('event', ...)
        q = os.path.normpath(os.path.dirname(p) + '/' + x)
        if os.path.isfile(q) and q.startswith(ROOT):
            edge(fnode(p), 'appelle', fnode(q), p, lnum(t, t.find(x)), 'pub'); module_events(q, zone(f), set())
    for ev, groups in H.items():
        pos = t.find('"%s"' % ev)
        for g in groups:
            for h in g.get('hooks', []):
                c = h.get('command', ''); pos = max(t.find(json.dumps(c)[1:-1], pos + 1), pos)
                for x in re.findall(r'[^\s"\']+', c):
                    q = re.sub(r'\$\{?(?:CLAUDE_PLUGIN_ROOT|CLAUDE_PROJECT_DIR)\}?', pr, x)
                    if q.startswith(ROOT) and os.path.isfile(q): edge(node('ev:' + ev, ev, 'event', zone(f)), 'déclenche', fnode(q), p, lnum(t, pos), 'pub')
def skill_md(f):
    p = ROOT + f; pr = plugin_root(os.path.dirname(p)); 
    if not pr: return
    for i, l in enumerate(rd(p).split('\n'), 1):
        for x in re.findall(r'\$\{?CLAUDE_PLUGIN_ROOT\}?/([\w./-]*[\w-])', l):
            q = pr + '/' + x
            if os.path.isfile(q) and q != p: edge(fnode(p), 'appelle' if lang(rel(q)) else 'lit', fnode(q), p, i, 'pub')
        if '/tests/' in f: continue
        for x in re.findall(r'(?<![\w/}.])((?:bin|ref|hooks|skills|commands|scripts)/[\w./-]*\w)', l):        # a rule text that names a file of its own plugin
            q = pr + '/' + x
            if os.path.isfile(q) and q != p: edge(fnode(p), 'appelle' if lang(rel(q)) else 'lit', fnode(q), p, i, 'pub')

def dockerfile(f):
    d = os.path.dirname(ROOT + f)
    for i, l in enumerate(rd(ROOT + f).split('\n'), 1):
        m = re.match(r'\s*(?:COPY|ADD)\s+(.*)$', l)
        for x in (m[1].split()[:-1] if m else []):
            q = os.path.normpath(d + '/' + x)
            if not x.startswith('--') and q != d and os.path.exists(q) and q.startswith(ROOT): edge(fnode(ROOT + f), 'lit', fnode(q), ROOT + f, i, 'pub')

# ---------- Python ----------
def python(f):
    p = ROOT + f; t = rd(p)
    try: tree = ast.parse(t)
    except SyntaxError: return
    me = fnode(p); here = os.path.dirname(p); V = {'__file__': p}; doc = ast.get_docstring(tree) or '\n'.join(t.split('\n')[:8])
    u = re.search(re.escape(os.path.basename(f)) + r'((?:[ \t]+[^\s()→"#]+)+)', doc); argv = u[1].split() if u else []
    def ev(x):
        """Value of a constant path expression, None when known only at run time."""
        if isinstance(x, ast.Constant): return x.value if isinstance(x.value, str) else None
        if isinstance(x, ast.Name): return V.get(x.id)
        if isinstance(x, ast.JoinedStr):
            o = ''
            for y in x.values:
                z = y.value if isinstance(y, ast.Constant) else ev(y.value)
                if z is None: return o + '*' if '/' in o else None
                o += z
            return o
        if isinstance(x, ast.BinOp) and isinstance(x.op, (ast.Div, ast.Add)):
            a, b = ev(x.left), ev(x.right)
            if a is None: return None
            return (a.rstrip('/') + '/' if isinstance(x.op, ast.Div) else a) + (b if b is not None else '*')
        if isinstance(x, ast.Attribute): a = ev(x.value); return os.path.dirname(a) if x.attr == 'parent' and a else None
        if isinstance(x, ast.IfExp): return ev(x.orelse) or ev(x.body)
        if isinstance(x, ast.Subscript):
            if isinstance(x.value, ast.Attribute) and x.value.attr == 'parents' and isinstance(x.slice, ast.Constant):
                a = ev(x.value.value)
                for _ in range(x.slice.value + 1): a = os.path.dirname(a) if a else None
                return a
            if isinstance(x.value, ast.Attribute) and x.value.attr == 'argv' and isinstance(x.slice, ast.Constant) and isinstance(x.slice.value, int):
                k = x.slice.value - 1
                return argv[k] if 0 <= k < len(argv) and re.search(r'\w\.\w{2,5}$', argv[k]) and not argv[k].startswith(('<', '[')) else None
            return None
        if isinstance(x, ast.Call):
            n = ast.unparse(x.func); a = [ev(y) for y in x.args]
            if n.split('.')[-1] in ('resolve', 'absolute'): return ev(x.func.value)
            if n.split('.')[-1] in ('Path', 'abspath', 'realpath', 'str', 'expanduser', 'Request') and a: return a[0]
            if n.endswith('dirname') and a and a[0]: return os.path.dirname(a[0])
            if n.endswith('path.join') and a and a[0]: return '/'.join([y.rstrip('/') if y else '*' for y in a])
            if n.endswith('glob') and a: return (ev(x.func.value) + '/' + a[0]) if n != 'glob.glob' and isinstance(x.func, ast.Attribute) and ev(x.func.value) and a[0] else a[0]
        return None
    base = [here, os.path.dirname(here)]
    def put(r, s, line):
        if not s: return
        if re.match(r'https?://', s): return edge(me, r, node('x:' + s.split('/')[2].rstrip('*'), s.split('/')[2].split('.')[0] + '\\n(' + '.'.join(s.split('/')[2].rstrip('*').split('.')[-2:]) + ')', 'ext'), p, line, 'pub')
        s = cut(s)
        if not s or s in ('/', '.', './'): return
        c = [s] if s.startswith('/') else [os.path.normpath(b + '/' + s) for b in base]
        c = [y for y in map(norm, c) if y.startswith(ROOT) or any(y.startswith(o) for o in OUTSIDE)]
        hit = next((y for y in c if os.path.exists(y)), None) or (c[0] if c and r == 'écrit' else None)
        if hit: edge(me, r, fnode(hit), p, line, 'pub')
    # a local function that opens or globs its own parameter: the link is proved by the call that gives the path
    par = {}
    for fd in [x for x in ast.walk(tree) if isinstance(x, ast.FunctionDef)]:
        names = [y.arg for y in fd.args.args]
        for c in [y for y in ast.walk(fd) if isinstance(y, ast.Call)]:
            n = ast.unparse(c.func); w = 'écrit' if n in ('open', 'io.open') and len(c.args) > 1 and re.search('[wax]', ev(c.args[1]) or '') else 'lit' if n in ('open', 'io.open') or n.endswith('glob') else None
            if w and c.args and isinstance(c.args[0], ast.Name) and c.args[0].id in names: par[(fd.name, names.index(c.args[0].id))] = w
    order = [x for x in ast.walk(tree) if hasattr(x, 'lineno')]; order.sort(key=lambda x: (x.lineno, x.col_offset))
    for x in order:
        if isinstance(x, ast.Assign):
            for tg in x.targets:
                if isinstance(tg, ast.Name):
                    z = ev(x.value)
                    if z: V[tg.id] = z
                elif isinstance(tg, ast.Tuple) and isinstance(x.value, ast.Tuple):
                    for a, b in zip(tg.elts, x.value.elts):
                        if isinstance(a, ast.Name) and ev(b): V[a.id] = ev(b)
        if isinstance(x, ast.Call):
            n = ast.unparse(x.func); last = n.split('.')[-1]
            if n in ('os.chdir',) and x.args and ev(x.args[0]): base[:0] = [ev(x.args[0])]
            elif any((n, i) in par for i in range(len(x.args))):
                for i, y in enumerate(x.args):
                    if (n, i) in par and ev(y): put(par[(n, i)], ev(y), x.lineno)
            elif n in ('open', 'io.open') and x.args:
                mode = next((ev(y) for y in x.args[1:2]), None) or next((ev(k.value) for k in x.keywords if k.arg == 'mode'), None) or 'r'
                put('écrit' if re.search('[wax]', mode) else 'lit', ev(x.args[0]), x.lineno)
            elif last in ('read_text', 'read_bytes') and isinstance(x.func, ast.Attribute): put('lit', ev(x.func.value), x.lineno)
            elif last in ('write_text', 'write_bytes') and isinstance(x.func, ast.Attribute): put('écrit', ev(x.func.value), x.lineno)
            elif last in ('glob', 'listdir', 'iterdir'): put('lit', ev(x) or (ev(x.args[0]) + '/*' if x.args and ev(x.args[0]) else None), x.lineno)
            elif last == 'urlopen' and x.args: put('lit', ev(x.args[0]), x.lineno)

# ---------- screens ----------
SPACES = {s['id']: s for s in S['spaces']}; PAGE = {}; URL = {}
def page(s, r, label, path=''): PAGE[(s, r)] = node(f'p:{s}:{r}', label, 'page', s, path); return PAGE[(s, r)]
def allp(s): return node('all:' + s, 'toutes les pages', 'menu', s)
def blank(m): return re.sub(r'[^\n]', ' ', m[0])
def php_functions(src):
    fn = {}
    for f in glob.glob(src + '/**/*.php', recursive=True):
        t = re.sub(r'^\s*//[^\n]*|\s//\s[^\n]*', blank, rd(f), flags=re.M)
        for m in re.finditer(r'^function (\w+)\(.*?(?:^\}|\Z)', t, re.M | re.S): fn[m[1]] = (f, lnum(t, m.start()), m[0])
    return fn
def routes_of(s):
    """(route, code run by the route, its first line), in the order of the router; one journey only when the space names one."""
    src = ab(s['src']); idx = rd(src + '/index.php'); j = s.get('journey'); out = []
    allj = {x.get('journey') for x in S['spaces'] if x['src'] == s['src']} - {None}
    guards = [(m.start(), m[1]) for m in re.finditer(r"\b%s === '(\w+)'" % re.escape(s.get('journey_const', 'JOURNEY')), idx)]
    blocks = [(m.start(), m.end()) for m in re.finditer(r'switch\s*\(.*?\n    \}', idx, re.S)] or []
    for a, b in blocks:
        g = [x for q, x in guards if 0 < a - q < 160]
        if j and g and g[-1] != j: continue
        if j and not g and len(allj) > 1 and any(x == j for q, x in guards if any(0 < c - q < 160 for c, _ in blocks)): continue
        cs = list(re.finditer(r"case '((?:GET |POST )?)(/[\w/-]*)':", idx[a:b]))
        for k, m in enumerate(cs): out.append((m[2], idx[a + m.end():a + (cs[k + 1].start() if k + 1 < len(cs) else b - a)], lnum(idx, a + m.start())))
    for m in re.finditer(r"\$path === '(/[\w/-]+)'\)\s*\{(.*?)\n\}", idx, re.S):
        g = [x for q, x in guards if 0 <= m.start() - q < 60]
        if not j or (g and g[-1] == j): out.append((m[1], m[2], lnum(idx, m.start())))
    return src, idx, out
def php_space(s):
    sid = s['id']; src, idx, rs = routes_of(s); fn = php_functions(src); names = []
    lay = {n for n, (f, _, _) in fn.items() if os.path.basename(f).startswith('layout')}
    lay |= {n for x in list(lay) for n in re.findall(r'\b(\w+)\(', fn[x][2]) if n in fn}                     # and what the layout itself calls: menus, progress bars
    def shows(b): return [n for n in re.findall(r'\b(\w+)\(', b) if n in fn and n not in lay]
    for r, b, _ in rs:
        if r != '/' and r not in names and not (re.fullmatch(r"\s*redirect\('[^']+'\);\s*", b)): names.append(r)
    alias = {r: m[1] for r, b, _ in rs for m in [re.fullmatch(r"\s*redirect\('([^']+)'\);\s*", b)] if m}
    if '/' not in alias:
        m = next((re.search(r"redirect\('([^']+)'", b) for r, b, _ in rs if r == '/'), None); alias['/'] = m[1] if m and m[1] in names else names[0]
    s['first'] = alias['/']; res = lambda x: x if x in names else alias.get(x)
    scr = collections.Counter(n for r, b, _ in rs for n in set(shows(b)))
    for r in names:
        b = next(b for q, b, _ in rs if q == r); w = shows(b); page(sid, r, r, rel(fn[w[0]][0]) if w else rel(src + '/index.php'))
    hits = collections.defaultdict(list)
    def lits(a, f, n0, code, seen):
        for m in re.finditer(r"'(/[\w/-]+)'", code):
            t = res(m[1])
            if t and t != a: hits[t].append((a, f, n0 + code[:m.start()].count('\n')))
        for c in set(shows(code)):
            if c not in seen: seen.add(c); lits(a, *fn[c][:2], fn[c][2], seen)
    for r, b, n in rs:
        if r in names: lits(r, src + '/index.php', n, b, set())
    for t, l in hits.items():
        froms = {a for a, _, _ in l}
        if len(names) > 6 and len(froms) >= S.get('menu_threshold', .6) * (len(names) - 1): edge(allp(sid), 'mène à', PAGE[(sid, t)], l[0][1], l[0][2], 'scr', n=len(froms))
        else:
            for a, f, n in l: edge(PAGE[(sid, a)], 'mène à', PAGE[(sid, t)], f, n, 'scr', back=names.index(t) < names.index(a))
WW = {}
for sid, s in SPACES.items():
    src = ab(s['src'])
    if s['type'] == 'weweb':
        for f in sorted(glob.glob(src + '/data/*.json')):
            t = rd(f)
            try: r = (json.loads(t).get('page') or {}).get('paths', {}).get('default')
            except ValueError: continue
            if r: WW[(sid, r)] = (f, t); page(sid, r, '/' + ('' if r == 'home' else r))
    elif s['type'] == 'html':
        for f in sorted(glob.glob(src + '/*.html')):
            if not excluded(rel(f)): page(sid, os.path.basename(f), os.path.basename(f)[:-5], rel(f))
t1 = time.time()
for f in FILES:
    k = lang(f)
    if k == 'sh': shell(f)
    elif k == 'py': python(f)
    elif k == 'js': nodejs(f)
    elif f.endswith('.json') and os.path.basename(f) in ('hooks.json', 'settings.json'): hooks_json(f)
    elif f.endswith('.md'): skill_md(f)
    elif os.path.basename(f) == 'Dockerfile': dockerfile(f)
SITE = next((ab(s['src']) for s in S['spaces'] if s['type'] == 'weweb'), None)
# a script that reads A and writes a folder of the site publishes A at that address
for (a, r, b, _), e in list(E.items()):
    if SITE and r == 'écrit' and N[b]['id'].startswith('d:' + SITE + '/'):
        for (a2, r2, c, _), _e in list(E.items()):
            if a2 == a and r2 == 'lit':
                for s in S['spaces']:
                    if 'f:' + rel(ab(s['src'])) == c: URL[s['id']] = N[b]['id'][len('d:' + SITE + '/'):].strip('/')
TIMES['scripts, hooks et skills'] = time.time() - t1; t1 = time.time()
for s in S['spaces']:
    if s['type'] == 'php-router': php_space(s)
def target(url):
    u = re.split(r'[?#]', url)[0].strip('/'); p = u.split('/')
    for sid, base in URL.items():
        if p[0] != base: continue
        s = SPACES[sid]; rest = p[1:]
        if s['type'] == 'php-router':
            if s.get('journey'):
                if not rest or rest[0] != s['journey']: continue
                rest = rest[1:]
            return PAGE.get((sid, '/' + '/'.join(rest) if rest else s['first']))
        return PAGE.get((sid, '/'.join(rest) or 'index.html'))
    for (sid, r) in WW:
        if r == (u or 'home'): return PAGE[(sid, r)]
src_space = {ab(s['src']): s['id'] for s in S['spaces'] if s['type'] == 'html'}
code_group = {}
for s in S['spaces']: code_group.setdefault(ab(s['src']), []).append(s['id'])
def cnode(p, g):
    n = fnode(p)
    if n: N[n].setdefault('cg', g)
    return n
for d, sid in src_space.items():
    files = [ROOT + N[n]['path'] for (s, _), n in PAGE.items() if s == sid]; hits = collections.defaultdict(list)
    for f in files:
        t = re.sub(r'<!--.*?-->|/\*.*?\*/|^\s*//[^\n]*', blank, rd(f), flags=re.S | re.M); me = PAGE[(sid, os.path.basename(f))]
        for m in re.finditer(r'''(?:href|location(?:\.href)?)\s*=\s*\\?["'`]([^"'`#\\]+)''', t):
            u = m[1]
            if re.match(r'https?:|mailto:|tel:|data:|\$\{', u) or re.search(r'\.(css|js|svg|png|jpg|pdf)\b', u): continue
            if u.startswith('/'): b = target(u)
            else:
                q = os.path.normpath(os.path.join(d, u.split('?')[0])); h = [x for x in src_space if q.startswith(x + '/')]
                b = PAGE.get((src_space[h[0]], q[len(h[0]) + 1:])) if h else None
            if b: hits[b].append((me, f, lnum(t, m.start())))
        for m in re.finditer(r'''(?:src|href)\s*=\s*["']([^"'?#]+\.(?:js|css))["']''', t):
            q = os.path.realpath(os.path.join(d, m[1]))
            if not m[1].startswith('http') and os.path.exists(q) and q.startswith(ROOT):
                g = node('grp:' + sid, '%s\\n(%d page%s)' % (SPACES[sid]['label'], len(files), 's' * (len(files) > 1)), 'menu', sid); N[g]['cg'] = sid
                edge(g, 'lit', cnode(q, sid), f, lnum(t, m.start()), 'code')
        for m in re.finditer(r'''<img[^>]*?\bsrc\s*=\s*["']([^"'?#]+\.(?:svg|png|jpe?g|webp))["']''', t):
            q = os.path.realpath(os.path.join(d, m[1]))
            if not m[1].startswith(('http', 'data:')) and os.path.exists(q) and q.startswith(ROOT) and 'grp:' + sid in N: edge('grp:' + sid, 'lit', cnode(q, sid), f, lnum(t, m.start()), 'code')
    for b, l in hits.items():
        froms = {a for a, _, _ in l}
        if len(files) > 2 and len(froms - {b}) >= S.get('menu_threshold', .6) * (len(files) - 1): edge(allp(sid), 'mène à', b, l[0][1], l[0][2], 'scr', n=len(froms))
        else:
            for a, f, n in l: edge(a, 'mène à', b, f, n, 'scr')
for (sid, r), (f, t) in WW.items():
    for m in re.finditer(r'"(/[a-z][\w/.-]*)"|"href":"((?!https?:|mailto:|#)[^"]+)"', t):
        b = target(m[1] or m[2]); b and edge(PAGE[(sid, r)], 'mène à', b, f, 0, 'scr')
for src, sids in code_group.items():
    if SPACES[sids[0]]['type'] != 'php-router': continue
    g = sids[0]; top = src if os.path.basename(src) != 'php' else os.path.dirname(src)
    for f in glob.glob(src + '/**/*.php', recursive=True):
        if not os.path.basename(f).startswith('layout'): continue
        t = rd(f)
        for m in re.finditer(r'href="(/[\w/-]+)"', t):
            b = target(m[1])
            for sid in sids: b and sid in URL and edge(allp(sid), 'mène à', b, f, lnum(t, m.start()), 'scr')
    for f in sorted(x for x in glob.glob(top + '/**/*.php', recursive=True) if rel(x) in FSET):
        for i, l in enumerate(rd(f).split('\n'), 1):
            if re.match(r'\s*(//|#|\*)', l): continue
            l = re.sub(r'\s//\s.*', '', l); dn = os.path.dirname(f)
            for m in re.finditer(r"['\"]/?([\w/-]*[\w-]+\.(?:css|svg|json|js))['\"]", l):
                q = [x for x in glob.glob(top + '/**/' + os.path.basename(m[1]), recursive=True) if rel(x) in FSET]
                if len(q) == 1: edge(cnode(f, g), 'lit', cnode(q[0], g), f, i, 'code')
            for m in re.finditer(r"['\"]/?((?:[\w-]+/)+)['\"]", l):
                for q in (dn + '/' + m[1], top + '/' + m[1]):
                    if os.path.isdir(q) and glob.glob(q + '*.*') and len(glob.glob(q + '*')) > 5: edge(cnode(f, g), 'lit', cnode(q, g), f, i, 'code'); break
# ---------- PHP: includes, function calls, file reads and writes ----------
PHPTOK = re.compile(r"""(?P<c>/\*.*?(?:\*/|\Z)|(?://|\#(?!\[))(?:(?!\?>)[^\n])*)|(?P<s>'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")|(?P<h><<<[ \t]*(["']?)(\w+)\4.*?\n[ \t]*\5\b)|(?P<end>\?>)""", re.S)
def php_code(t):
    """(code, bare), same length as t: comments and HTML blanked in both, the content of strings blanked in bare too."""
    code, bare, i = [], [], 0
    def add(a, b=None): code.append(a); bare.append(a if b is None else b)
    while i < len(t):
        o = re.compile(r'<\?(?:php\b|=)').search(t, i)
        if not o: break
        add(blank([t[i:o.end()]])); i = o.end()
        while True:
            m = PHPTOK.search(t, i)
            if not m: add(t[i:]); i = len(t); break
            add(t[i:m.start()]); i = m.end(); x = m[0]
            if m['c']: add(blank([x]))
            elif m['s']: add(x, x[0] + blank([x[1:-1]]) + x[0])
            elif m['h']: add(x, blank([x]))
            else: add(' ;'); break
    add(blank([t[i:]]))
    return ''.join(code), ''.join(bare)
def expr(code, bare, i):
    """The expression that starts at i: up to ; , or an unmatched closing bracket. -> [(code part, bare part)] split on the . operator."""
    d, a, out = 0, i, []
    for j in range(i, len(bare) + 1):
        c = bare[j] if j < len(bare) else ';'
        if c in '([{': d += 1
        elif c in ')]}' and d: d -= 1
        elif d == 0 and (c in ';,)]}.' or c == '?'):
            out.append((code[a:j].strip(), a + len(code[a:j]) - len(code[a:j].lstrip()))); a = j + 1
            if c != '.': break
    return [(x, bare[k:k + len(x)]) for x, k in out]
def value(parts, p, C, V):
    """(value, guessed) of a concatenation, None when a part is known only while the code runs."""
    out, guessed = '', False
    for x, b in parts:
        v = None
        if len(x) > 1 and x[0] in '"\'' and x[-1] == x[0] and b[1:-1].strip() == '':
            v = x[1:-1]
            if x[0] == '"' and '$' in v:
                names = re.findall(r'\{?\$(\w+)\}?', v)
                if not all(n in V for n in names) or re.search(r'\$\w+(?:\[|->)', v): return None
                v = re.sub(r'\{?\$(\w+)\}?', lambda m: V[m[1]], v); guessed = True
        elif x == '__DIR__': v = os.path.dirname(p)
        elif x == '__FILE__': v = p
        elif x.startswith('dirname(') and x.endswith(')'):
            a = value(expr(x, b, 8), p, C, V)
            if a: v = os.path.dirname(a[0]); guessed |= a[1]; n = re.search(r',\s*(\d+)\s*\)$', x); v = os.path.normpath(v + '/..' * (int(n[1]) - 1)) if n else v
        elif x.startswith('(') and x.endswith(')'):
            a = value(expr(x, b, 1), p, C, V)
            if a: v = a[0]; guessed |= a[1]
        elif re.fullmatch(r'\$\w+', x) and x[1:] in V: v = V[x[1:]]; guessed = True
        elif re.fullmatch(r'\w+', x) and x in C: v = C[x]; guessed = True
        if v is None: return None
        out += v
    return out, guessed
def php_pass():
    src = {f: php_code(rd(ROOT + f)) for f in FILES if lang(f) == 'php'}
    router = {}
    for d, sids in code_group.items():
        if SPACES[sids[0]]['type'] == 'php-router': router[os.path.dirname(d) if os.path.basename(d) == 'php' else d] = sids[0]
    def nd(q, g): return cnode(q, g) if g else fnode(q)
    def link(f, r, q, i, guessed=False):
        g = next((g for top, g in router.items() if (ROOT + f).startswith(top + '/')), None); view = 'code' if g else 'pub'
        a, b = nd(ROOT + f, g), nd(q, g)
        if (a, r, b, view) not in E: edge(a, r, b, ROOT + f, lnum(src[f][0], i), view, **({'guessed': True} if guessed else {}))
        elif not guessed: E[(a, r, b, view)].pop('guessed', None)
    def unresolved(f, i):
        g = next((g for top, g in router.items() if (ROOT + f).startswith(top + '/')), None); a = nd(ROOT + f, g)
        if a: N[a].setdefault('unres', []).append(f'{f}:{lnum(src[f][0], i)}'); N[a]['unv'] = 'code' if g else 'pub'
    defs, own, inc = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
    for f, (code, bare) in src.items():                       # functions declared outside a class
        inside = []
        for m in re.finditer(r'(?<![\w$>:])(?:class|trait|interface|enum)\b[^;{()]*\{', bare):
            d, j = 1, m.end()
            while j < len(bare) and d: d += {'{': 1, '}': -1}.get(bare[j], 0); j += 1
            inside.append((m.start(), j))
        for m in re.finditer(r'\bfunction\s+&?\s*(\w+)\s*\(', bare):
            if not any(a < m.start() < b for a, b in inside): defs[m[1].lower()].add(f); own[f].add(m[1].lower())
    env = {}
    for f, (code, bare) in src.items():                       # constants and variables a file sets once, then includes and file accesses
        p = ROOT + f; C, V = {}, {}
        sets = collections.defaultdict(list)
        for m in re.finditer(r'\$(\w+)\s*(?:\[[^\]]*\]\s*)?([-+*/.?]*)=(?![=>])\s*', bare): sets[m[1]].append(None if m[2] or '[' in m[0] else m.end())
        for m in re.finditer(r'\b(?:function|fn)\b[^(;{]*\(([^{;]*?)\)\s*(?:use\s*\(([^)]*)\))?|\bas\s+([^)]*)\)', bare):
            for n in re.findall(r'\$(\w+)', ' '.join(filter(None, m.groups()))): sets[n].append(None)
        consts = collections.defaultdict(list)
        for m in re.finditer(r'\bconst\s+(\w+)\s*=\s*', bare): consts[m[1]].append(m.end())
        for m in re.finditer(r'\bdefine\s*\(\s*(["\'])(\s*)\1\s*,\s*', bare): consts[code[m.start(2):m.end(2)]].append(m.end())
        for _ in range(3):
            for found, into in ((consts, C), (sets, V)):
                for n, l in found.items():
                    z = len(l) == 1 and l[0] is not None and value(expr(code, bare, l[0]), p, C, V)
                    if z: into[n] = z[0]
        env[f] = (C, V, sets)
        def path(r, i, at, f=f, code=code, bare=bare, p=p, C=C, V=V):
            z = value(expr(code, bare, at), p, C, V)
            if not z: return unresolved(f, i)
            v, guessed = z
            if not v or '://' in v: return
            q = os.path.normpath(v if v.startswith('/') else os.path.dirname(p) + '/' + v)
            if not q.startswith(ROOT): return
            if os.path.isfile(q) or r == 'écrit' and os.path.isdir(os.path.dirname(q)):
                if r == 'appelle': inc[f].add(rel(q)); inc[rel(q)].add(f)
                link(f, r, q, i, guessed)
            elif guessed: unresolved(f, i)
        for m in re.finditer(r'(?<![\w$>:])(?:require|include)(?:_once)?\b\s*', bare): path('appelle', m.start(), m.end())
        for m in re.finditer(r'(?<![\w$>:])(?<!function )(file_get_contents|file_put_contents|readfile|parse_ini_file|fopen|file)\s*\(\s*', bare):
            a = expr(code, bare, m.end()); mode = re.match(r'[^;]*?,\s*["\'][rbt]*[waxc]', code[m.end():m.end() + 200]) if m[1] == 'fopen' else None
            path('écrit' if m[1] == 'file_put_contents' or mode else 'lit', m.start(), m.end())
    def near(f):
        seen, q = {f}, [f]
        while q:
            for x in inc[q.pop()]:
                if x not in seen: seen.add(x); q.append(x)
        return seen
    def call(f, name, i, guessed=False):
        """The file that declares name: among those linked to f by includes, else the only one. Several -> unresolved, never a choice."""
        name = name.lower()
        if name not in defs or name in own[f]: return True
        c = defs[name] & near(f) or defs[name]
        if len(c) > 1: return unresolved(f, i)
        link(f, 'appelle', ROOT + next(iter(c)), i, guessed); return True
    for f, (code, bare) in src.items():
        C, V, sets = env[f]
        for m in re.finditer(r'(?<![\w$>:\\])(?<!function )(?<!new )(\w+)\s*\(', bare): call(f, m[1], m.start())
        closures = {m[1] for m in re.finditer(r'\$(\w+)\s*=\s*(?:static\s+)?(?:fn|function)\b', bare)}
        for m in re.finditer(r'(?<![\w>:$])(?:\$(\w+)\s*\(|call_user_func(?:_array)?\s*\(\s*(?:\$(\w+)|(["\'])(\s*)\3))', bare):
            if m[3]: call(f, code[m.start(4):m.end(4)], m.start()); continue
            n = m[1] or m[2]
            if n in closures: continue
            if n in V and V[n].lower() in defs: call(f, V[n], m.start(), True)
            elif not (n in V and re.fullmatch(r'\w+', V[n])): unresolved(f, m.start())     # a built-in function held in a variable is no link
php_pass()
# ---------- Markdown: wikilinks, relative links, cited paths ----------
def md_pass():
    by = collections.defaultdict(list)
    for f in FILES: by[os.path.basename(f)].append(f)
    def matches(t):
        """Files that a name or the end of a path designates; the exact path from the repository root wins."""
        for n in (t, t + '.md'):
            if '/' in n and n in FSET: return [n]
        return [f for n in (t, t + '.md') for f in by.get(os.path.basename(n), []) if f == n or f.endswith('/' + n)]
    for f in FILES:
        if not f.endswith('.md') or os.path.getsize(ROOT + f) > 600000: continue
        t = re.sub(r'(?ms)^[ \t]*(```|~~~).*?(?:^[ \t]*\1[^\n]*$|\Z)|<!--.*?-->', blank, rd(ROOT + f)); here = os.path.dirname(ROOT + f); me = None
        def link(r, g, i):
            nonlocal me
            if g == f: return
            me = me or fnode(ROOT + f); b = fnode(ROOT + g)
            if r == 'mentionne' and any((me, x, b, 'pub') in E for x in ('renvoie à', 'appelle', 'lit')): return
            edge(me, r, b, ROOT + f, lnum(t, i), 'pub')
        def unresolved(i):
            a = fnode(ROOT + f)
            if a: N[a].setdefault('unres', []).append(f'{f}:{lnum(t, i)}'); N[a]['unv'] = 'pub'
        spans = list(re.finditer(r'(`+)([^`\n]+?)\1', t)); plain = re.sub(r'(`+)([^`\n]+?)\1', blank, t)
        for m in re.finditer(r'\[\[([^\[\]\n]+)\]\]', plain):
            x = re.split(r'\\?\||#', m[1])[0].strip()
            if not x: continue
            c = matches(x)
            if len(c) == 1: link('renvoie à', c[0], m.start())
            else: unresolved(m.start())
        for m in re.finditer(r'(?<!\[)\[(?:[^\[\]\n]|\[[^\[\]\n]*\])*\]\(\s*(<[^>\n]+>|[^)\s]+)(?:\s+"[^"\n]*")?\s*\)', plain):
            x = urllib.parse.unquote(re.split(r'[#?]', m[1].strip('<>'))[0])
            if not x or re.match(r'[a-zA-Z][\w+.-]*:', x): continue
            q = os.path.normpath(ROOT + x.lstrip('/') if x.startswith('/') else here + '/' + x)
            if rel(q) in FSET: link('renvoie à', rel(q), m.start())
            elif not os.path.exists(q): unresolved(m.start())
        for m in spans:
            x = re.sub(r':\d+(?:-\d+)?$', '', m[2].strip())
            if not re.fullmatch(r'[\w./-]*\w\.\w{1,5}', x): continue
            q = rel(os.path.normpath(here + '/' + x))
            c = [q] if q in FSET else [g for g in by.get(os.path.basename(x), []) if g == x or g.endswith('/' + x)]
            if len(c) == 1: link('mentionne', c[0], m.start())
md_pass()
TIMES['écrans et fichiers chargés'] = time.time() - t1; t1 = time.time()

# a script that writes or reads many files of one folder outside the folders read: one box for that folder
PROJ = [p.rstrip('/') + '/' for p in S.get('project', [])]
def far(n):
    r = N[n]['path']; b = next((p for p in PROJ if r.startswith(p)), None)
    if not b or not n.startswith('f:') or any((r + '/').startswith(x + '/') for x in ROOTS + INCL) or r.count('/') < b.count('/') + 2: return None
    return b + '/'.join(r[len(b):].split('/')[:2])
many = collections.Counter((e['a'], far(e['b'])) for e in E.values() if e['view'] == 'pub'); fold = {d for (a, d), c in many.items() if d and c > 3}
for k, e in list(E.items()):
    if e['view'] != 'pub': continue
    a, b = e['a'], e['b']; fa, fb = far(a), far(b)
    if fa in fold or fb in fold:
        del E[k]; f, _, n = e['proof'].rpartition(':')
        edge(fnode(ROOT + fa) if fa in fold else a, e['rel'], fnode(ROOT + fb) if fb in fold else b, f, int(n), 'pub', n=e['n'], **({'guessed': True} if e.get('guessed') else {}))

# reading a folder = reading what other scripts put in it
for (a, r, b, v), e in list(E.items()):
    if r == 'lit' and v == 'pub' and b[0] in 'df':
        for (a2, r2, c, v2), _ in list(E.items()):
            if r2 == 'écrit' and v2 == 'pub' and c != b and a2 != a and c.startswith(b + '/'): f, _, n = e['proof'].rpartition(':'); edge(a, 'lit', c, f, int(n), 'pub')
# links nobody can prove by reading: given in the settings, drawn apart
for l in S.get('links', []):
    a, b = (fnode(ab(x)) if not x.startswith('x:') else node(x, x[2:], 'ext') for x in (l['from'], l['to']))
    if (a, l['rel'], b, 'pub') not in E: edge(a, l['rel'], b, 'réglages : ' + l['why'], 0, 'pub', declared=True)

for (a, r, b, v) in [k for k in E if k[1] == 'lit' and (k[0], 'appelle', k[2], k[3]) in E and N[k[2]]['kind'] == 'script']: del E[(a, r, b, v)]      # a module both run and read for its types: one link

# overview: spaces, their source and the script that publishes them
def sn(sid): c = sum(k[0] == sid for k in PAGE); return node('s:' + sid, '%s\\n%d écran%s' % (SPACES[sid]['label'], c, 's' * (c > 1)), 'space', sid)
for sid in SPACES: sn(sid)
for e in [e for e in E.values() if e['view'] == 'scr']:
    a, b = N[e['a']]['group'], N[e['b']]['group']
    if a != b: E.setdefault(('s:' + a, 'mène à', 's:' + b, 'top'), dict(a='s:' + a, rel='mène à', b='s:' + b, proof=e['proof'], view='top', n=1))
for sid, s in SPACES.items():
    src = ab(s['src'])
    if s['type'] == 'weweb':
        for e in [e for e in E.values() if e['view'] == 'pub' and e['rel'] == 'écrit' and e['b'] == 'd:' + src]:
            E.setdefault((e['a'], 'écrit', 's:' + sid, 'top'), {**e, 'b': 's:' + sid, 'view': 'top'})
            for g in [g for g in E.values() if g['view'] == 'pub' and g['a'] == e['a'] and g['b'].startswith('x:') and g['rel'] == 'lit']: E.setdefault((g['a'], 'lit', g['b'], 'top'), {**g, 'view': 'top'})
        continue
    for e in [e for e in E.values() if e['view'] == 'pub' and e['rel'] == 'lit' and e['b'] == 'f:' + rel(src)]:
        w = next((g for g in E.values() if g['view'] == 'pub' and g['a'] == e['a'] and g['rel'] == 'écrit'), None)
        if w: E.setdefault((e['a'], 'lit', e['b'], 'top'), {**e, 'view': 'top'}); E.setdefault((e['a'], 'écrit', 's:' + sid, 'top'), {**w, 'b': 's:' + sid, 'view': 'top'})

if not any(e['view'] == 'top' for e in E.values()):                        # no screen group, or none that a script publishes or that leads to another
    for i in [i for i in N if i.startswith('s:')]: del N[i]
    cnt = collections.Counter(n['group'] for n in N.values() if n['id'].startswith('f:'))
    for z in S['zones']: cnt[z['id']] and node('z:' + z['id'], '%s\\n%d élément%s' % (z['label'], cnt[z['id']], 's' * (cnt[z['id']] > 1)), 'space', z['id'])
    for e in [e for e in E.values() if e['view'] == 'pub']:
        a, b = N[e['a']]['group'], N[e['b']]['group']
        if a and b and a != b: edge('z:' + a, e['rel'], 'z:' + b, e['proof'].rsplit(':', 1)[0], 0, 'top')

# state of each file: copies, source or generated, git
fam = collections.defaultdict(list)
for n in N.values():
    q = ROOT + n['path']
    if n['path'] and n['id'].startswith('f:') and n.get('cg') and os.path.isfile(q) and q.endswith(('.js', '.css', '.svg')): fam[(os.path.basename(q), hashlib.md5(open(q, 'rb').read()).hexdigest())].append(n['id'])
copies = []
for (name, h), l in sorted(fam.items()):
    if len(l) > 1:
        copies.append(dict(name=name, n=len(l), paths=[N[i]['path'] for i in l]))
        for i in l: N[i]['copy'] = [N[x]['path'] for x in l if x != i]
written = {e['b'] for e in E.values() if e['rel'] == 'écrit'}
ig = subprocess.run(['git', '-C', ROOT, 'check-ignore', '--stdin'], input='\n'.join(n['path'] for n in N.values() if n['path']), capture_output=True, text=True).stdout.split('\n')
last = {}
for l in git('log', '-n', '400', '--format=@%cs %h', '--name-only', '--', *ROOTS).split('\n'):
    if l.startswith('@'): cur = l[1:]
    elif l and l not in last: last[l] = cur
for n in N.values():
    r = n['path']
    if n['kind'] == 'data': n['kind'] = 'gen' if n['id'] in written else 'src'
    if n['id'].startswith('d:'): n['git'] = 'out'
    elif not r: n['git'] = ''
    elif r in ig: n['git'] = 'out'
    else:
        inn = lambda s: any(x == r or x.startswith(r + '/') for x in s)
        n['git'] = 'mod' if inn(modified) or (inn(untracked) and inn(tracked)) else 'new' if inn(untracked) else 'ok' if inn(tracked) else 'out'
        n['last'] = last.get(r) or max((v for k, v in last.items() if k.startswith(r + '/')), default='')
same = collections.Counter(n['label'] for n in N.values() if n['id'].startswith('f:'))
for n in N.values():
    if n['id'].startswith('f:') and n['kind'] != 'skill' and same[n['label']] > 1 and n['path'].count('/') > 1:
        d = n['label'].endswith('/'); n['label'] = '/'.join(n['path'].split('/')[-(n['label'].strip('/').count('/') + 2):]) + '/' * d
for n in N.values(): n['test'] = bool(re.search(r'/tests?/|\.test\.', n['path']))
for n in list(N):                                                                    # nodes without any link, screens and spaces apart
    if N[n]['kind'] not in ('page', 'space') and not N[n].get('unres') and not any(n in (e['a'], e['b']) for e in E.values()): del N[n]
TIMES['états, copies et vue d’ensemble'] = time.time() - t1; TIMES['total'] = time.time() - T0
# ---------- orphans: four kinds, each with its probable reason ----------
linked = {n['path'] for n in N.values() if n['path']}; dirs = [r for r in linked if os.path.isdir(ROOT + r)]
infolder = {f: next(d for d in dirs if f.startswith(d + '/')) for f in FILES if f not in linked and any(f.startswith(d + '/') for d in dirs)}
loose = [f for f in FILES if f not in linked and f not in infolder]
hidden = [f for f in infolder if lang(f)]
handrun = [n for n in N.values() if n['kind'] == 'script' and n['path'] in FSET and lang(n['path']) in ('sh', 'py', 'js') and not any(e['b'] == n['id'] and e['rel'] != 'écrit' for e in E.values())]
want = {}
for f in loose + hidden + [n['path'] for n in handrun]: want.setdefault(os.path.basename(f), []).append(f)
cited = collections.defaultdict(list)
if want:
    big = re.compile(r'(?<![\w-])(' + '|'.join(sorted((re.escape(b) for b in want if len(b) > 4), key=len, reverse=True)) + r')(?![\w-])')
    more = [f for f in git('ls-files', '-z', *S.get('project', [])).split('\0') if f and f not in FSET and os.path.isfile(ROOT + f) and not excluded(f) and not any(x.match(f) for x in NEVER) and f.endswith(('.md', '.tsv', '.yaml', '.sh', '.py'))]
    for f in FILES + more:
        if f.endswith(('.md', '.html', '.yaml', '.yml', '.json', '.tsv', '.txt', '.css')) or lang(f):
            if os.path.getsize(ROOT + f) > 600000 or '/tests/' in f and not lang(f): continue
            for b in set(big.findall(rd(ROOT + f))):
                for t2 in want[b]:
                    if t2 != f and len(cited[t2]) < 12: cited[t2].append(f)
def gitof(r): return 'mod' if r in modified else 'new' if r in untracked else 'out' if r in ignored else 'ok'
LOG = re.compile(r'(^|/)(DELTAS|CHANGELOG|HISTORY|JOURNAL|RESULTS)[\w.-]*$|journal', re.I)
def row(r, why, check, **k):
    c = cited.get(r, [])
    if c and all(LOG.search(x) for x in c) and lang(r): why, check = 'nommé seulement dans un journal de changements : peut-être plus utilisé', True
    return dict(p=r, why=why, check=check, git=gitof(r), cited=c[:3], **k)
HAND = r'usage|lancé|run once|run it|\b(?:python3?|bash|sh|node|bun)\s+\S*\w\.\w+|\bregenerat|\brebuild'
O = dict(files=[], screens=[], scripts=[], outputs=[])
for f in loose + hidden:
    x = os.path.splitext(f)[1].lower(); b = os.path.basename(f)
    if f in infolder and '/tests/' not in f: O['files'].append(row(f, 'code rangé dans la case ' + os.path.basename(infolder[f]) + '/, sans lien propre', not cited.get(f)))
    elif lang(f) in ('sh', 'py', 'js') and re.search(HAND, rd(ROOT + f)[:3000], re.I): O['files'].append(row(f, 'lancé à la main : il a un mode d’emploi', False))
    elif f.endswith('.d.ts'): O['files'].append(row(f, 'déclarations de types', False))
    elif SECRET.search(f): O['files'].append(row(f, 'nom sensible : jamais ouvert', False))
    elif lang(f) or x in ('.js', '.css', '.html', '.ts'): O['files'].append(row(f, 'nommé dans un autre fichier' if cited.get(f) else "code que rien ne lance ni ne charge", not cited.get(f)))
    elif re.search(r'(^|/)\.?(in|inbox|inputs?)/', f): O['files'].append(row(f, 'reçu, rangé dans un dossier d’entrées', False))
    elif re.search(r'(^|/)(skills/[\w-]+/SKILL|commands/[\w-]+)\.md$', f): O['files'].append(row(f, 'commande de Claude Code faite de texte seul', False))
    elif x == '.md': O['files'].append(row(f, 'document', False))
    elif b.startswith('.') or x in ('.example', '.toml', '.conf', '.yml', '.yaml', '.json', '.tsv'): O['files'].append(row(f, 'configuration ou données' + ('' if cited.get(f) else ', jamais nommées'), False))
    else: O['files'].append(row(f, 'nommé dans un autre fichier' if cited.get(f) else 'image ou document que rien ne nomme', not cited.get(f)))
inc = {e['b'] for e in E.values() if e['view'] == 'scr'}
for (sid, r), k in PAGE.items():
    if k in inc: continue
    n = N[k]; s0 = SPACES[sid]; ent = r in ('home', 'index.html') or s0.get('first') == r; tech = s0['type'] == 'php-router' and n['path'].endswith('/index.php')
    O['screens'].append(dict(id=k, why="page d'entrée" if ent else 'adresse technique, pas un vrai écran' if tech else 'aucun lien trouvé vers cet écran', check=not ent and not tech, git=n['git'], cited=[]))
for n in handrun:
    h = rd(ROOT + n['path'])[:3000]; test = '/tests/' in n['path'] or '.test.' in n['path']
    O['scripts'].append(row(n['path'], 'test' if test else 'lancé à la main : il a un mode d’emploi' if re.search(HAND, h, re.I) else 'nommé dans un autre fichier' if cited.get(n['path']) else 'aucun appel ni mode d’emploi trouvé', not test and not re.search(HAND, h, re.I) and not cited.get(n['path']), id=n['id']))
rdset = {e['b'] for e in E.values() if e['rel'] == 'lit'}
for n in N.values():
    if n['kind'] == 'gen' and n['id'] not in rdset:
        fin = n['label'].endswith(('.html', '.docx', '.pdf', '.png', '/'))
        O['outputs'].append(dict(p=n['path'], id=n['id'], why='résultat final probable' if fin else 'généré, mais aucun script ne le relit', check=not fin, git=n['git'], cited=[]))
for l in O.values(): l.sort(key=lambda r: (not r['check'], r.get('p') or r['id']))
allin = {f for f in tracked | untracked | ignored if os.path.isfile(ROOT + f)}
proj = [p for p in S.get('project', []) if p]
inproj = set(filter(None, git('ls-files', '-z', *proj).split('\0'))) if proj else set()
count = dict(read=len(FILES), box=len([f for f in FILES if f in linked]), folder=len(infolder), loose=len(loose), excluded=len(allin - FSET), outside=len([f for f in inproj if f not in allin]))
TIMES['orphelins'] = time.time() - t1 - TIMES['états, copies et vue d’ensemble']; TIMES['total'] = time.time() - T0
# ---------- what the map does not know ----------
W = []
UNREAD = {'.go': 'Go', '.rs': 'Rust', '.rb': 'Ruby', '.java': 'Java', '.kt': 'Kotlin', '.swift': 'Swift', '.c': 'C', '.cc': 'C++', '.cpp': 'C++', '.cs': 'C#', '.vue': 'Vue', '.svelte': 'Svelte', '.astro': 'Astro', '.lua': 'Lua', '.pl': 'Perl', '.sql': 'SQL', '.tf': 'Terraform', '.ps1': 'PowerShell', '.ex': 'Elixir', '.dart': 'Dart', '.scala': 'Scala', '.nix': 'Nix', '.zsh': 'zsh', '.fish': 'fish'}
un = collections.defaultdict(list)
for f in FILES:
    x = os.path.splitext(f)[1]; b = os.path.basename(f)
    if x in UNREAD: un[UNREAD[x]].append(f)
    elif b in ('Makefile', 'makefile', 'justfile', 'Justfile', 'Taskfile.yml'): un[b].append(f)
    elif re.search(r'(^|/)\.github/workflows/.*\.ya?ml$', f) or b in ('.gitlab-ci.yml',): un['intégration continue'].append(f)
    elif b == 'package.json' and re.search(r'"scripts"\s*:', rd(ROOT + f)): un['commandes de package.json'].append(f)
    elif x == '' and lang(f) is None and not SECRET.search(f) and os.stat(ROOT + f).st_mode & 0o044 and open(ROOT + f, 'rb').read(2) == b'#!': un['script au langage inconnu'].append(f)
for k, l in sorted(un.items()): W.append(dict(kind='unread', text=f"{k} : {len(l)} fichier{'s' if len(l) > 1 else ''} que le script ne sait pas lire. Leurs liens manquent.", files=l[:6]))
LEFT = [p.rstrip('/') for p in S.get('left_out', [])]
codeish = lambda f: os.path.splitext(f)[1] in UNREAD or os.path.splitext(f)[1] in ('.sh', '.py', '.js', '.mjs', '.ts', '.tsx', '.php', '.html') or os.path.basename(f) == 'SKILL.md'
allp_ = set(filter(None, (git('ls-files', '-z', *proj) + git('ls-files', '-o', '--exclude-standard', '-z', *proj)).split('\0'))) if proj else set()
new = collections.Counter(os.path.dirname(f) for f in allp_ if codeish(f) and not re.search(r'(^|/)\.(?!github/|claude/)', f) and not any((f + '/').startswith(r + '/') for r in ROOTS + LEFT) and not excluded(f) and not any(x.match(f) for x in NEVER))
if new: W.append(dict(kind='new', text=f"{sum(new.values())} fichiers techniques sont dans des dossiers que les réglages ne citent pas.", files=[d for d, _ in new.most_common(8)]))
nz = [n['path'] for n in N.values() if n['kind'] in ('script', 'skill') and n['path'] in FSET and not n['group'] and n['path'] not in {N[p]['path'] for p in PAGE.values()}]
nz = [p for p in nz if lang(p) != 'php']
if nz: W.append(dict(kind='zone', text=f"{len(nz)} script{'s' if len(nz) > 1 else ''} sans chantier dans les réglages.", files=nz[:6]))
for f in S.get('env_files', []):
    if not os.path.isfile(ab(f)): W.append(dict(kind='settings', text='Réglage à corriger : ce fichier de variables n’existe pas.', files=[f]))
for sid, s in SPACES.items():
    if not any(k[0] == sid for k in PAGE): W.append(dict(kind='settings', text=f"Réglage à corriger : aucun écran trouvé pour « {s['label']} ».", files=[s['src']]))
for z in S['zones']:
    if not any(zone(f) == z['id'] for f in FILES): W.append(dict(kind='settings', text=f"Réglage à corriger : le chantier « {z['label']} » ne contient aucun fichier lu.", files=z['paths'][:4]))

groups = {'scr': [[s['id'], s['label']] for s in S['spaces']], 'pub': [[z['id'], z['label']] for z in S['zones']], 'code': [[v[0], ' / '.join(SPACES[x]['label'] for x in v)] for v in code_group.values() if SPACES[v[0]]['type'] != 'weweb'], 'top': []}
json.dump(dict(title=S['title'], nodes=N, edges=list(E.values()), copies=copies, groups=groups, spaces={k: v['label'] for k, v in SPACES.items()}, zones={z['id']: z['label'] for z in S['zones']}, orphans=O, count=count, warnings=W, zones_first=any(i.startswith('z:') for i in N), types=sorted({s['type'] for s in SPACES.values()}), times=TIMES, files=len(FILES)), open(OUTD + '/graph.json', 'w'), ensure_ascii=False, indent=1)
EN = {'appelle': 'calls', 'lit': 'reads', 'écrit': 'writes', 'déclenche': 'triggers', 'mène à': 'leads_to', 'renvoie à': 'links', 'mentionne': 'mentions'}
with open(OUTD + '/links.tsv', 'w') as o:
    o.write('from\trelation\tto\tcount\tproof\n')
    for e in sorted((e for e in E.values() if e['view'] != 'top'), key=lambda e: (e['view'], e['a'], e['rel'], e['b'])): o.write('\t'.join([e['a'], EN[e['rel']], e['b'], str(e['n']), ('declared: ' + e['proof'].split(' : ', 1)[-1]) if e.get('declared') else ('guessed: ' if e.get('guessed') else '') + e['proof']]) + '\n')
print(json.dumps(dict(files=len(FILES), boxes=len(N), links=sum(e['view'] != 'top' for e in E.values()), screens=len(PAGE), to_check={k: sum(r['check'] for r in v) for k, v in O.items()}, seconds=round(time.time() - T0, 2)), ensure_ascii=False))
