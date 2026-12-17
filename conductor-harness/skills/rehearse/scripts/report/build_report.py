#!/usr/bin/env python3
"""Self-contained HTML report of one conductor run: timeline (user, AI, menus, permissions, skills, MCP, sub-agents, files, tools),
terminal capture player synced with the timeline, costs and agents, analysis against the objectives, findings.

Usage: python3 -I build_report.py <run-id> [--analysis analysis.json|-] [--persona Name] [--task Tn] [--out REPORT.html] [--lang en|fr]
  Run id -> runs/<id>/ (RUNS env var, else <project>/runs; project = CONDUCTOR_PROJECT, else the current dir). Default output runs/<id>/REPORT.html.
  --analysis: JSON written by the conductor (schema: templates/analysis.schema.json). '-' or no file: a stub is built from
    review/judge-<task>.yaml (verdicts '?', to fill in by the conductor). Task: --task, else runs/<id>/TASK, else the contract of the last VERDICT line.
  --persona: display name of the simulated user (default User). --lang: UI language, else REPORT_LANG, default en (labels.<lang>.json).
Reads the run dir (sessions/**/*.jsonl, markers/, screens/, pilot/*.jsonl, PILOT.md, TASK), runs/VERDICTS.log and the project files
(persona.md, prompts/<task>/01-*.txt, pilot/PILOT-RULES-<task>.md or PILOT-RULES.md, review/judge-<task>.yaml). All of them are optional:
a tab without data is hidden (Context needs persona.md).
Prices: P_IN P_OUT P_CR P_CW5 P_CW1H ($ per million tokens, same variables and defaults as verdict.sh), one price set for every model.
Secrets: token-like strings are redacted (REPORT_SECRET_RE adds one regex); the output is scanned and the build fails if one survives.
Design system: DS_DIR (dir holding artifact-build.mjs, gist design-system) + bun -> styled page; unset = plain page with fallback tokens.
Theme: REPORT_THEME = name in themes/ or a .css path (default digital-stoic): the color, font and size tokens the template reads.
Standard library only (bun is optional); run it with python3 -I."""
import argparse, base64, datetime as dt, gzip, html, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ALL_TABS = ['context', 'synth', 'player', 'timeline', 'costs', 'analysis', 'findings', 'pilotnotes']

ap = argparse.ArgumentParser(description='Self-contained HTML report of one conductor run.')
ap.add_argument('run_id')
ap.add_argument('--analysis', default='-', help="analysis JSON file; '-' (default) builds a stub from review/judge-<task>.yaml")
ap.add_argument('--persona', default='User', help='display name of the simulated user')
ap.add_argument('--task', default='', help='task id, e.g. T0 (default: runs/<id>/TASK, else the last VERDICT contract)')
ap.add_argument('--out', default='', help='output file (default runs/<id>/REPORT.html)')
ap.add_argument('--lang', default='', help='UI language (default: REPORT_LANG, else en)')
args = ap.parse_args()

# ---------- paths: same rule as common.sh ----------
BENCH = os.path.abspath(os.environ.get('CONDUCTOR_PROJECT') or os.getcwd())
RUNS = os.path.abspath(os.environ.get('RUNS') or os.path.join(BENCH, 'runs'))
RUN = os.path.join(RUNS, args.run_id)
if not os.path.isdir(RUN) and os.path.isdir(args.run_id):
    RUN = os.path.abspath(args.run_id); RUNS = os.path.dirname(RUN)
if not os.path.isdir(RUN):
    sys.exit(f'no run {RUN}')
RUN_ID = os.path.basename(RUN.rstrip('/'))
OUT = args.out or os.path.join(RUN, 'REPORT.html')

# ---------- UI labels ----------
LANG = args.lang or os.environ.get('REPORT_LANG') or 'en'
if not re.fullmatch(r'[A-Za-z]{2,3}(-[A-Za-z0-9]+)?', LANG):
    sys.exit(f'bad --lang {LANG!r}')
def load_labels(lang):
    with open(os.path.join(HERE, f'labels.{lang}.json'), encoding='utf-8') as fh:
        return json.load(fh)
LABELS = load_labels('en')
if LANG != 'en':
    if os.path.isfile(os.path.join(HERE, f'labels.{LANG}.json')): LABELS.update(load_labels(LANG))
    else: print(f'report: no labels.{LANG}.json, using en', file=sys.stderr); LANG = 'en'
def lab(key, **kw):
    return LABELS[key].format(**kw) if kw else LABELS[key]

# ---------- prices: same variables and defaults as verdict.sh ----------
try:
    PRICES = {k: float(os.environ.get(k, v)) for k, v in {'P_IN': 2, 'P_OUT': 10, 'P_CR': 0.10, 'P_CW5': 2.50, 'P_CW1H': 4}.items()}
except ValueError as e:
    sys.exit(f'bad price variable: {e}')
PRICED = any(v > 0 for v in PRICES.values())

# ---------- secrets ----------
SECRET_RES = [
    re.compile(r'sk-ant-[A-Za-z0-9_\-]+'),
    re.compile(r'eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}'),
    re.compile(r'([A-Z0-9_]*(?:TOKEN|KEY|SECRET)\s*[=:]\s*)\S+'),
]
SCAN_RES = SECRET_RES[:2]   # shapes that must never survive redaction, in the data or in the output
if os.environ.get('REPORT_SECRET_RE'):
    try: extra = re.compile(os.environ['REPORT_SECRET_RE'])
    except re.error as e: sys.exit(f'bad REPORT_SECRET_RE: {e}')
    SECRET_RES.append(extra); SCAN_RES.append(extra)
def redact(s):
    if not isinstance(s, str): return s
    for r in SECRET_RES:
        s = r.sub(lambda m: (m.group(1) if m.groups() and m.group(1) else '') + '[REDACTED]', s)
    return s

def ts_iso(s):
    return int(dt.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp() * 1000)

def read(p):
    try:
        with open(p, encoding='utf-8') as fh: return fh.read()
    except OSError: return ''

events = []
def add(t, kind, title, detail='', flag='', src='main'):
    events.append(dict(t=t, kind=kind, title=redact(title)[:220], detail=redact(detail)[:20000], flag=flag, src=src))

# ---------- sessions ----------
def jsonl_files():
    for root, _, files in os.walk(os.path.join(RUN, 'sessions')):
        for f in files:
            if f.endswith('.jsonl'):
                yield os.path.join(root, f)

def text_of(content):
    if isinstance(content, str): return content
    out = []
    for c in content or []:
        if isinstance(c, dict):
            if c.get('type') == 'text': out.append(c.get('text', ''))
            elif c.get('type') == 'tool_result':
                cc = c.get('content')
                out.append(cc if isinstance(cc, str) else text_of(cc))
    return '\n'.join(out)

for path in sorted(jsonl_files()):
    src = 'sub' if '/subagents/' in path else 'main'
    recs = []
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            try: recs.append(json.loads(line))
            except ValueError: pass
    results = {}
    for r in recs:
        if r.get('type') == 'user' and isinstance(r.get('message', {}).get('content'), list):
            for c in r['message']['content']:
                if isinstance(c, dict) and c.get('type') == 'tool_result':
                    results[c.get('tool_use_id')] = text_of([c])
    for r in recs:
        t = r.get('timestamp'); typ = r.get('type'); msg = r.get('message') or {}
        if not t or typ not in ('user', 'assistant'): continue
        t = ts_iso(t); content = msg.get('content')
        if typ == 'user':
            if isinstance(content, str) or (isinstance(content, list) and any(isinstance(c, dict) and c.get('type') == 'text' for c in content)):
                txt = text_of(content).strip()
                if not txt or r.get('isMeta'): continue   # skill bodies, reminders
                if src == 'main' and not txt.startswith('<') and 'Another Claude session' not in txt and not txt.startswith('['):
                    add(t, 'user', txt.split('\n')[0], txt, '', src)
            continue
        for c in content if isinstance(content, list) else []:
            if not isinstance(c, dict): continue
            ct = c.get('type')
            if ct == 'text' and c.get('text', '').strip():
                txt = c['text'].strip()
                add(t, 'ai', txt.split('\n')[0], txt, '', src)
            elif ct == 'tool_use':
                name = c.get('name', ''); inp = c.get('input') or {}
                res = results.get(c.get('id'), '')
                if name == 'Skill':
                    add(t, 'skill', inp.get('skill') or inp.get('name') or '?', json.dumps(inp, ensure_ascii=False, indent=1), '', src)
                elif name == 'AskUserQuestion':
                    qs = inp.get('questions') or []
                    lines = []
                    for q in qs:
                        lines.append('Q: ' + q.get('question', ''))
                        for o in q.get('options') or []:
                            lines.append('   - ' + o.get('label', '') + ' : ' + o.get('description', ''))
                    lines.append('\n' + lab('ev_answer') + ':\n' + res)
                    head = ' / '.join(q.get('header') or q.get('question', '')[:30] for q in qs)
                    add(t, 'menu', lab('ev_menu', n=len(qs), head=head), '\n'.join(lines), '', src)
                elif name == 'Bash':
                    cmd = inp.get('command', ''); desc = inp.get('description') or cmd.split('\n')[0]
                    add(t, 'tool', 'Bash: ' + desc, '$ ' + cmd + '\n\n--- ' + lab('ev_result') + ' ---\n' + res[:6000], '', src)
                elif name.startswith('mcp__'):
                    add(t, 'mcp', name.replace('mcp__', ''), json.dumps(inp, ensure_ascii=False, indent=1)[:4000] + '\n\n--- ' + lab('ev_result') + ' ---\n' + res[:3000], '', src)
                elif name in ('Agent', 'Task'):
                    add(t, 'agent', lab('ev_launch') + ' ' + (inp.get('description') or ''), (inp.get('prompt') or '')[:8000], '', src)
                elif name in ('Write', 'Edit', 'NotebookEdit'):
                    add(t, 'file', name + ' ' + (inp.get('file_path') or ''), (inp.get('content') or inp.get('new_string') or '')[:6000], '', src)
                else:
                    add(t, 'tool', name + ' ' + (inp.get('file_path') or inp.get('pattern') or inp.get('description') or ''), json.dumps(inp, ensure_ascii=False)[:3000], '', src)
first_session_t = min((e['t'] for e in events), default=None)

# ---------- markers (optional) ----------
mdir = os.path.join(RUN, 'markers')
for f in sorted(os.listdir(mdir)) if os.path.isdir(mdir) else []:
    m = re.match(r'(\d+)-(.+)\.json$', f)
    if not m: continue
    t = int(m.group(1)) // 1_000_000; k = m.group(2)
    if k == 'notification-permission_prompt': add(t, 'perm', lab('ev_perm'), '', '', 'main')
    elif k == 'stop': add(t, 'stop', lab('ev_stop'), '', '', 'main')

# ---------- screens (optional): <epoch_ms>-label.txt, or legacy HHMMSS-label.txt ----------
screens = []
sdir = os.path.join(RUN, 'screens')
def legacy_day():
    """Legacy names carry no date: use the local date of the first session timestamp, else of the run id."""
    if first_session_t is not None: return dt.datetime.fromtimestamp(first_session_t / 1000).date()
    m = re.match(r'(\d{4})(\d{2})(\d{2})', RUN_ID)
    try: return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None
    except ValueError: return None
DAY = None
for f in sorted(os.listdir(sdir)) if os.path.isdir(sdir) else []:
    m = re.match(r'(\d{13})(?:-(.*))?\.txt$', f)
    if m: t, label = int(m.group(1)), m.group(2) or ''
    else:
        m = re.match(r'(\d{2})(\d{2})(\d{2})(?:-(.*))?\.txt$', f)
        if not m: continue
        DAY = DAY or legacy_day()
        if DAY is None: continue
        try: t = int(dt.datetime(DAY.year, DAY.month, DAY.day, int(m.group(1)), int(m.group(2)), int(m.group(3))).timestamp() * 1000)   # host local time zone
        except ValueError: continue
        label = m.group(4) or ''
    with open(os.path.join(sdir, f), encoding='utf-8', errors='replace') as fh:
        screens.append(dict(t=t, label=label, text=redact(fh.read())))
screens.sort(key=lambda s: s['t'])

events.sort(key=lambda e: e['t'])
for i, e in enumerate(events): e['id'] = i

# pauses: gaps > 15 min between consecutive events
pauses = []
for a, b in zip(events, events[1:]):
    if b['t'] - a['t'] > 15 * 60 * 1000: pauses.append(dict(a=a['t'], b=b['t']))

# ---------- pilot notes, verdict lines (optional) ----------
pilot_path = os.path.join(RUN, 'PILOT.md')
has_pilot_notes = os.path.isfile(pilot_path)
pilot = []
for line in read(pilot_path).splitlines():
    if line.startswith('- ') and '[bench]' not in line: pilot.append(redact(line[2:]))
verdicts = [l.strip() for l in read(os.path.join(RUNS, 'VERDICTS.log')).splitlines() if re.search(rf'\brun={re.escape(RUN_ID)}(\s|$)', l)]

# ---------- costs and agent flows: per-message usage of every agent (Claude under test, its sub-agents, the pilot) ----------
def usage_cost(u):
    """$ of one usage block with the P_* prices (same formula as verdict.sh)."""
    cw = u.get('cache_creation_input_tokens') or 0
    cw1h = (u.get('cache_creation') or {}).get('ephemeral_1h_input_tokens') or 0
    return ((u.get('input_tokens') or 0) * PRICES['P_IN'] + (u.get('output_tokens') or 0) * PRICES['P_OUT']
            + (u.get('cache_read_input_tokens') or 0) * PRICES['P_CR'] + (cw - cw1h) * PRICES['P_CW5'] + cw1h * PRICES['P_CW1H']) / 1e6

def usage_series(path, agent_id):
    """One point per assistant message id: time, usage, tools used, skills invoked."""
    msgs = {}
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            try: r = json.loads(line)
            except ValueError: continue
            if r.get('type') != 'assistant': continue
            m = r.get('message') or {}; mid = m.get('id')
            if not mid: continue
            p = msgs.setdefault(mid, dict(t=ts_iso(r['timestamp']) if r.get('timestamp') else 0, a=agent_id, model=m.get('model', '?'), u=None, tools=[], skills=[]))
            if m.get('usage') and p['u'] is None: p['u'] = m['usage']
            for c in m.get('content') or []:
                if isinstance(c, dict) and c.get('type') == 'tool_use':
                    p['tools'].append(c.get('name', '?'))
                    if c.get('name') == 'Skill': p['skills'].append((c.get('input') or {}).get('skill', '?'))
    out = []
    for p in msgs.values():
        u = p.pop('u') or {}
        cw = u.get('cache_creation_input_tokens', 0) or 0
        cw1h = (u.get('cache_creation') or {}).get('ephemeral_1h_input_tokens', 0) or 0
        p.update(i=u.get('input_tokens', 0) or 0, o=u.get('output_tokens', 0) or 0,
                 cr=u.get('cache_read_input_tokens', 0) or 0, cw=cw, cw1h=cw1h, usd=0.0)
        if PRICED and u: p['usd'] = round(usage_cost(u), 6)
        out.append(p)
    return sorted(out, key=lambda p: p['t'])

agents, series = [], []
for path in sorted(jsonl_files()):
    if '/subagents/' in path:
        aid = os.path.basename(path)[len('agent-'):-len('.jsonl')]
        meta = {}
        mp = path[:-len('.jsonl')] + '.meta.json'
        if os.path.exists(mp):
            try:
                with open(mp, encoding='utf-8') as fh: meta = json.load(fh)
            except ValueError: pass
        agents.append(dict(id=aid, label=lab('agent_sub', desc=redact(meta.get('description', aid))), role='sub', parent='main',
                           mode=lab('mode_background') if meta.get('requestShape') == 'background' else lab('mode_foreground'), type=meta.get('agentType', '')))
    else:
        aid = 'main'
        agents.append(dict(id='main', label=lab('agent_main'), role='main', parent='pilot', mode='', type=''))
    series += usage_series(path, aid)
pdir_runs = os.path.join(RUN, 'pilot')
if os.path.isdir(pdir_runs):
    for f in sorted(os.listdir(pdir_runs)):
        if f.endswith('.jsonl'):
            agents.append(dict(id='pilot', label=lab('agent_pilot', name=args.persona), role='pilot', parent='conductor', mode=lab('mode_background'), type='general-purpose'))
            series += usage_series(os.path.join(pdir_runs, f), 'pilot')
            break
series.sort(key=lambda p: p['t'])
cur_skill = {}
for p in series:
    if p['a'] == 'pilot': p['skill'] = lab('skill_pilot')
    elif p['a'] != 'main': p['skill'] = lab('skill_sub')
    else: p['skill'] = cur_skill.get('main', lab('skill_none'))
    for s in p['skills']:
        if p['a'] == 'main': cur_skill['main'] = s
    del p['skills']
for a in agents:
    pts = [p for p in series if p['a'] == a['id']]
    a.update(msgs=len(pts), models=sorted({p['model'] for p in pts}), i=sum(p['i'] for p in pts), o=sum(p['o'] for p in pts),
             cr=sum(p['cr'] for p in pts), cw=sum(p['cw'] for p in pts), usd=round(sum(p['usd'] for p in pts), 4), t0=pts[0]['t'] if pts else 0, t1=pts[-1]['t'] if pts else 0,
             tools=len([1 for p in pts for _ in p['tools']]), scope='bench' if a['role'] in ('pilot', 'conductor') else 'product')
models = sorted({p['model'] for p in series})
warnings = [lab('warn_models', n=len(models), models=', '.join(models))] if PRICED and len(models) > 1 else []
cost = dict(agents=agents, series=series, priced=PRICED, prices=PRICES, warnings=warnings)

# ---------- task and context (project files, all optional) ----------
def task_from_verdicts():
    for l in reversed(verdicts):
        m = re.match(r'VERDICT\s+(\S+)', l)
        if m: return m.group(1).split('-')[0]
    return ''
TASK = (args.task or read(os.path.join(RUN, 'TASK')).strip() or task_from_verdicts()).strip()
def md_sections(txt):
    secs, cur = {}, None
    for line in txt.splitlines():
        if line.startswith('## '): cur = line[3:].strip(); secs[cur] = []
        elif cur and line.strip().startswith('- '): secs[cur].append(line.strip()[2:])
    return secs
persona_txt = read(os.path.join(BENCH, 'persona.md'))
persona_title = next((l[2:].strip() for l in persona_txt.splitlines() if l.startswith('# ')), '')
first_prompt = ''
pdir = os.path.join(BENCH, 'prompts', TASK) if TASK else ''
if pdir and os.path.isdir(pdir):
    f1 = sorted(f for f in os.listdir(pdir) if f.startswith('01-'))
    if f1: first_prompt = read(os.path.join(pdir, f1[0])).strip()
rules_txt = (read(os.path.join(BENCH, 'pilot', f'PILOT-RULES-{TASK}.md')) if TASK else '') or read(os.path.join(BENCH, 'pilot', 'PILOT-RULES.md'))
rules_goal = [l for l in rules_txt.splitlines() if l.startswith(('Goal', 'Start'))]
rules = [l.strip()[2:] for l in rules_txt.splitlines() if l.strip().startswith('- ')]
persona_secs = md_sections(redact(persona_txt))
context = dict(task=TASK, persona_title=redact(persona_title), persona=persona_secs, first_prompt=redact(first_prompt),
               rules_title=next((l[2:] for l in rules_txt.splitlines() if l.startswith('# ')), ''),
               rules_goal=[redact(x) for x in rules_goal], rules=[redact(x) for x in rules])

# ---------- analysis: file written by the conductor, else a stub from the judge file ----------
def judge_cards():
    """Cards (id, goal) of review/judge-<task>.yaml; yaml if importable, else a regex fallback."""
    txt = read(os.path.join(BENCH, 'review', f'judge-{TASK}.yaml')) if TASK else ''
    if not txt: return []
    try:
        import yaml
        doc = yaml.safe_load(txt) or {}
        cards = doc.get('cards', doc.get('cartes')) or []
        return [dict(title=str(c['id']), goal=str(c.get('goal') or '')) for c in cards if isinstance(c, dict) and 'id' in c]
    except Exception:   # no yaml module, or a file it cannot parse: fall back to the regex reader
        pass
    cards, cur = [], None
    for line in txt.splitlines():
        m = re.match(r'\s*-\s*id:\s*(\S+)', line)
        if m: cur = dict(title=m.group(1), goal=''); cards.append(cur); continue
        m = re.match(r'\s*goal:\s*"?(.*?)"?\s*$', line)
        if m and cur: cur['goal'] = m.group(1)
    return cards

def stub_analysis():
    """No analysis file: objectives from the judge file (verdict '?'), the VERDICT line as score, no primary line."""
    cards = [dict(title=c['title'], goal=c['goal'], verdict='?', analysis=lab('stub_todo'), evidence_re=None) for c in judge_cards()]
    a = re.search(r'A=(\d+/\d+)', verdicts[-1]) if verdicts else None
    return dict(task=TASK, primary='', score=lab('stub_score', a=a.group(1)) if a else lab('stub_noscore'), goal=lab('stub_goal'),
                facts=[{'text': lab('stub_fact'), 'level': 'warn'}], objectives=cards, findings=[])

VERDICT_MAP = {'ok': 'ok', 'partial': 'partial', 'partiel': 'partial', 'ko': 'ko'}
SEVERITY_MAP = {'high': 'high', 'haute': 'high', 'medium': 'medium', 'moyenne': 'medium', 'low': 'low', 'basse': 'low'}
def sv(x): return '' if x is None else str(x)
def normalize(a):
    """Accepted values: verdict ok|partial|ko|? (partiel), severity high|medium|low (haute|moyenne|basse), scope product|bench (plugin = product)."""
    if not isinstance(a, dict): a = {}
    out = dict(task=sv(a.get('task') or TASK), primary=sv(a.get('primary')), score=sv(a.get('score')), goal=sv(a.get('goal')), facts=[], objectives=[], findings=[])
    for f in a.get('facts') or []:
        if isinstance(f, dict): out['facts'].append(dict(text=sv(f.get('text')), level=f.get('level') if f.get('level') in ('info', 'warn', 'bad') else 'info'))
    for o in a.get('objectives') or []:
        if isinstance(o, dict):
            out['objectives'].append(dict(title=sv(o.get('title')), goal=sv(o.get('goal')), verdict=VERDICT_MAP.get(sv(o.get('verdict')).lower(), '?'),
                                          analysis=sv(o.get('analysis')), evidence_re=o.get('evidence_re')))
    for f in a.get('findings') or []:
        if isinstance(f, dict):
            out['findings'].append(dict(scope='bench' if f.get('scope') == 'bench' else 'product', severity=SEVERITY_MAP.get(sv(f.get('severity')).lower(), 'low'),
                                        title=sv(f.get('title')), detail=sv(f.get('detail')), reco=sv(f.get('reco')), evidence_re=f.get('evidence_re')))
    return out

analysis = None
if args.analysis != '-':
    if os.path.isfile(args.analysis):
        with open(args.analysis, encoding='utf-8') as fh: analysis = json.load(fh)
    else:
        print(f'report: no analysis file {args.analysis}, building a stub', file=sys.stderr)
analysis = normalize(analysis if analysis is not None else stub_analysis())
# evidence links: first event matching a regex on title+detail; a finding with evidence flags its event
for kind in ('objectives', 'findings'):
    for item in analysis[kind]:
        rx = item.pop('evidence_re', None)
        item['ev'] = None
        if rx:
            try: r = re.compile(rx, re.I | re.M)
            except re.error: continue
            for e in events:
                if r.search(e['title'] + '\n' + e['detail']):
                    item['ev'] = e['id']
                    if kind == 'findings': e['flag'] = '!'
                    break

counts = {}
for e in events: counts[e['kind']] = counts.get(e['kind'], 0) + 1
first, last = (events[0]['t'], events[-1]['t']) if events else (0, 0)
paused = sum(p['b'] - p['a'] for p in pauses)

# a tab without data is hidden (nav link and section); summary, timeline, costs and analysis always stay
shown = {'synth', 'timeline', 'costs', 'analysis'}
if persona_secs: shown.add('context')   # the Context tab is the persona canvas (+ the test card); no persona.md, no tab
if screens: shown.add('player')
if analysis['findings']: shown.add('findings')
if has_pilot_notes: shown.add('pilotnotes')
tabs = [t for t in ALL_TABS if t in shown]

data = dict(run=RUN_ID, lang=LANG, persona=args.persona, tabs=tabs, context=context, cost=cost, events=events, pauses=pauses, pilot=pilot, verdicts=[redact(v) for v in verdicts],
            analysis=analysis, counts=counts, first=first, last=last, active_min=round((last - first - paused) / 60000), total_min=round((last - first) / 60000))
screens_json = json.dumps(screens, ensure_ascii=False)
if any(r.search(screens_json) for r in SCAN_RES):
    sys.exit('ABORT: secret-like pattern survived redaction in screens')
screens_b64 = base64.b64encode(gzip.compress(screens_json.encode('utf-8'), 9)).decode('ascii')

# ---------- template: labels, hidden tabs, then data in one pass ----------
tpl = read(os.path.join(HERE, 'template.html'))
# ---------- theme: tokens only, from themes/<name>.css or a .css path (REPORT_THEME, default digital-stoic) ----------
theme_arg = os.environ.get('REPORT_THEME') or 'digital-stoic'
theme_p = theme_arg if theme_arg.endswith('.css') else os.path.join(HERE, 'themes', theme_arg + '.css')
if not os.path.isfile(theme_p): sys.exit(f'report: no theme {theme_p}')
theme = read(theme_p)
tpl = tpl.replace('/* __THEME__: tokens of the selected theme (themes/<name>.css, REPORT_THEME), inserted by build_report.py */', theme.rstrip(), 1)
missing = sorted(set(re.findall(r'var\((--[\w-]+)', tpl)) - set(re.findall(r'(--[\w-]+)\s*:', tpl)))
if missing: print(f'report: theme {os.path.basename(theme_p)} misses ' + ' '.join(missing), file=sys.stderr)
def label_sub(m):
    if m.group(1) not in LABELS: sys.exit(f'template uses a missing label: {m.group(1)}')
    return html.escape(LABELS[m.group(1)], quote=True)
tpl = re.sub(r'\{\{L:(\w+)\}\}', label_sub, tpl)
tpl = re.sub(r'<!--tab:(\w+)-->(.*?)<!--/tab:\1-->', lambda m: m.group(2) if m.group(1) in tabs else '', tpl, flags=re.S)
inject = {'/*__DATA__*/null': json.dumps(data, ensure_ascii=False).replace('</', '<\\/'),
          '/*__LABELS__*/null': json.dumps(LABELS, ensure_ascii=False).replace('</', '<\\/'),
          '__SCREENS_B64__': screens_b64, '__RUN_ID__': html.escape(RUN_ID)}
out = re.sub('|'.join(re.escape(k) for k in inject), lambda m: inject[m.group(0)], tpl)

# ---------- assembly: the template is a fragment (title/body markers, <style> with @font/@base, body, <script>) ----------
# DS_DIR set (design-system dir holding artifact-build.mjs, needs bun): the assembler injects the base CSS and the fonts and wraps the document.
# Otherwise a plain document is written with the fallback tokens of the template. Either way the scan below runs on the FINAL text.
DS = os.environ.get('DS_DIR', '')
build_js = os.path.join(DS, 'artifact-build.mjs') if DS else ''
def wrap_plain(frag):
    title = html.unescape((re.search(r'<!--\s*@title:\s*(.*?)\s*-->', frag, re.S) or [None, RUN_ID])[1])
    return ('<!doctype html>\n<html lang="%s">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<meta name="color-scheme" content="light dark">\n<title>%s</title>\n</head>\n<body class="mode-outil">\n%s\n</body>\n</html>\n') % (LANG, html.escape(title), frag.strip())
final = None
if build_js and os.path.isfile(build_js) and shutil.which('bun'):
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    work = tempfile.mkdtemp(prefix='report-ds-', dir=os.path.dirname(os.path.abspath(OUT)))
    try:
        src_p, out_p = os.path.join(work, 'src.html'), os.path.join(work, 'out.html')
        with open(src_p, 'w', encoding='utf-8') as fh: fh.write(out)
        r = subprocess.run(['bun', build_js, '--standalone', src_p, out_p], capture_output=True, text=True)
        if r.returncode != 0: sys.exit('ABORT: design-system assembly failed: ' + (r.stderr or r.stdout).strip()[-300:])
        with open(out_p, encoding='utf-8') as fh: final = fh.read()
        final = final.replace('<html lang="fr">', '<html lang="%s">' % LANG, 1)   # the assembler hardcodes fr
    finally:
        shutil.rmtree(work, ignore_errors=True)
else:
    print('report: DS_DIR unset or without artifact-build.mjs/bun: design-system styling off, plain HTML written', file=sys.stderr)
    final = wrap_plain(out)

leak = [r.pattern for r in SCAN_RES if r.search(final)]
if leak:
    sys.exit(f'ABORT: secret-like pattern survived redaction: {leak}')
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
with open(OUT, 'w', encoding='utf-8') as fh:
    fh.write(final)
print(f'wrote {OUT}: {len(events)} events, {len(screens)} screens, {len(pauses)} pause(s), {os.path.getsize(OUT)//1024} KB')
