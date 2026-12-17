#!/usr/bin/env python3
"""End-to-end check of the run report.
Usage: python3 -I selftest.py <REPORT.html> [EXPECT.json]   check one generated report
       python3 -I selftest.py --print-expect <REPORT.html>  print the EXPECT.json values of a report
       python3 -I selftest.py --suite                       build the two fixtures and run the tests (report.sh --selftest)
Report checks: embedded data parses, every tab has its section, events/screens/agents present, no token-like string anywhere
(screens decompressed), and, with EXPECT.json, the counts of the reference run. Prints PASS/FAIL lines; exit 1 on any FAIL.
Writes the extracted <script> next to the report (.selftest.js) for `node --check`.
The suite covers tests 1-6 of the spec; the browser check and the leak check are run by hand."""
import base64, filecmp, gzip, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, 'tests')
RUN_ID = '20261201-100000'
SECRET = [re.compile(r'sk-ant-[A-Za-z0-9_\-]+'), re.compile(r'eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}')]

fails = []
def check(name, ok, info=''):
    print(('PASS ' if ok else 'FAIL ') + name + (f' ({info})' if info else ''))
    if not ok: fails.append(name)

def load(path):
    """-> (html text, data D, screens)."""
    s = open(path, encoding='utf-8').read()
    m = re.search(r'const D = (\{.*?\});\nconst SCREENS_B64 = "([A-Za-z0-9+/=]*)";', s, re.S)
    if not m: return s, None, None
    D = json.loads(m.group(1).replace('<\\/', '</'))
    return s, D, json.loads(gzip.decompress(base64.b64decode(m.group(2))).decode('utf-8'))

def numbers(D, screens):
    """The values compared with EXPECT.json."""
    c = D['cost']
    return dict(events=len(D['events']), screens=len(screens), pauses=len(D['pauses']), agents=[a['id'] for a in c['agents']],
                tabs=D['tabs'], counts=D['counts'], usd_list=round(sum(p.get('usd', 0) for p in c['series']), 6),
                evidence={i['title']: i['ev'] for k in ('objectives', 'findings') for i in D['analysis'][k]})

def check_report(path, expect=None, tag=''):
    s, D, screens = load(path)
    check(tag + 'data block present', D is not None)
    if D is None: return
    tabs = re.findall(r'data-tab="([a-z]+)"', s)
    check(tag + 'tabs have a section each', bool(tabs) and all(re.search(rf'<section id="{t}"', s) for t in tabs), ','.join(tabs))
    check(tag + 'tabs = data tabs', tabs == D['tabs'])
    check(tag + 'html lang', re.search(r'<html lang="[a-z]{2,3}(-[A-Za-z0-9]+)?">', s) is not None)
    check(tag + 'events', len(D['events']) > 0, str(len(D['events'])))
    check(tag + 'screens match the Terminal tab', (len(screens) > 0) == ('player' in tabs), str(len(screens)))
    if 'context' in tabs: check(tag + 'context persona', bool(D.get('context', {}).get('persona')))
    c = D.get('cost', {})
    check(tag + 'cost agents', len(c.get('agents', [])) > 0, ','.join(a['id'] for a in c.get('agents', [])))
    check(tag + 'prices', bool(c.get('priced')) == any(v > 0 for v in c.get('prices', {}).values()), 'priced' if c.get('priced') else 'tokens only')
    blob = s + json.dumps(screens, ensure_ascii=False)
    check(tag + 'no token-like string', not any(r.search(blob) for r in SECRET))
    n = numbers(D, screens)
    if expect:
        E = json.load(open(expect, encoding='utf-8'))
        for k in ('events', 'screens', 'pauses', 'tabs', 'counts', 'evidence'):
            check(f'{tag}expected {k}', n[k] == E[k], f'{n[k]} vs {E[k]}')
        check(tag + 'expected agents', sorted(n['agents']) == sorted(E['agents']))
        check(tag + 'expected list cost', abs(n['usd_list'] - E['usd_list']) < 0.0005, f"{n['usd_list']:.6f} vs {E['usd_list']}")
    open(path + '.selftest.js', 'w', encoding='utf-8').write(s[s.index('<script>') + 8:s.rindex('</script>')])
    print(f"{tag}usd_list={n['usd_list']:.6f} events={n['events']} screens={n['screens']}")
    return n

# ---------- suite ----------
def run(cmd, env=None):
    return subprocess.run(cmd, env=env, capture_output=True, text=True)

def build(project, out, *extra, **env):
    e = {k: v for k, v in os.environ.items() if not k.startswith('P_') and k not in ('RUNS', 'CONDUCTOR_PROJECT', 'REPORT_LANG')}
    e.update(CONDUCTOR_PROJECT=project, **env)
    return run([sys.executable, '-I', os.path.join(HERE, 'build_report.py'), RUN_ID, '--out', out, *extra], e)

def suite():
    tmp = tempfile.mkdtemp(prefix='report-selftest-')
    sample = lambda proj: ['--analysis', os.path.join(proj, 'review', 'analysis-sample.json'), '--persona', 'Sam Rivera']
    try:
        # 1. fixtures regenerate identically to the shipped ones
        gen = {}
        for name, flags in (('fixture', ['--epoch']), ('fixture-legacy', [])):
            gen[name] = os.path.join(tmp, name)
            r = run([sys.executable, '-I', os.path.join(TESTS, 'make_fixture.py'), gen[name], *flags])
            check(f'1 {name} generated', r.returncode == 0, r.stderr.strip()[-120:])
            cmp = filecmp.dircmp(gen[name], os.path.join(TESTS, name))
            def same(d): return not (d.left_only or d.right_only or d.diff_files or d.funny_files) and all(same(s) for s in d.subdirs.values())
            check(f'1 {name} equals the shipped copy', same(cmp))
        # 2. both fixtures build and match EXPECT.json
        expect = os.path.join(TESTS, 'EXPECT.json'); nums = {}
        for name, proj in gen.items():
            out = os.path.join(tmp, name + '.html')
            r = build(proj, out, *sample(proj))
            check(f'2 {name} builds', r.returncode == 0, (r.stdout + r.stderr).strip()[-160:])
            if r.returncode == 0: nums[name] = check_report(out, expect, name + ': ')
        if len(nums) == 2: check('2 both fixtures give the same numbers', nums['fixture'] == nums['fixture-legacy'])
        # 3. node --check on the extracted script (the selftest above wrote it)
        node = shutil.which('node')
        for name in gen:
            js = os.path.join(tmp, name + '.html.selftest.js')
            if node and os.path.isfile(js):
                r = run([node, '--check', js]); check(f'3 node --check {name}', r.returncode == 0, r.stderr.strip()[-160:])
            else: print(f'SKIP 3 node --check {name} (node or script missing)')
        # 4. no analysis: stub, verdicts '?'
        proj = gen['fixture']; out = os.path.join(tmp, 'stub.html')
        r = build(proj, out, '--analysis', '-')
        check('4 build without analysis', r.returncode == 0, (r.stdout + r.stderr).strip()[-160:])
        if r.returncode == 0:
            _, D, _ = load(out); objs = D['analysis']['objectives']
            check('4 stub verdicts are ?', bool(objs) and all(o['verdict'] == '?' for o in objs), f'{len(objs)} objectives')
            check('4 stub score from the VERDICT line', 'A=7/7' in D['analysis']['score'], D['analysis']['score'])
        # 5. optional sources missing: screens/, PILOT.md, runs/VERDICTS.log, persona.md
        bare = os.path.join(tmp, 'bare'); shutil.copytree(gen['fixture'], bare)
        shutil.rmtree(os.path.join(bare, 'runs', RUN_ID, 'screens')); os.remove(os.path.join(bare, 'runs', RUN_ID, 'PILOT.md'))
        os.remove(os.path.join(bare, 'runs', 'VERDICTS.log')); os.remove(os.path.join(bare, 'persona.md'))
        out = os.path.join(tmp, 'bare.html'); r = build(bare, out, *sample(bare))
        check('5 build with missing sources', r.returncode == 0, (r.stdout + r.stderr).strip()[-160:])
        if r.returncode == 0:
            s, D, _ = load(out)
            hidden = [t for t in ('player', 'pilotnotes', 'context') if t not in D['tabs'] and f'data-tab="{t}"' not in s and f'<section id="{t}"' not in s]
            check('5 Terminal, Pilot notes and Context hidden', hidden == ['player', 'pilotnotes', 'context'], ','.join(D['tabs']))
            check_report(out, tag='5 bare: ')
        # 6. prices: defaults, then all zero
        proj = gen['fixture']
        out = os.path.join(tmp, 'p-default.html'); r = build(proj, out, *sample(proj))
        _, D, _ = load(out); c = D['cost']
        check('6 default prices: tokens and USD', c['priced'] and sum(p['usd'] for p in c['series']) > 0 and sum(p['o'] for p in c['series']) > 0)
        out = os.path.join(tmp, 'p-zero.html')
        r = build(proj, out, *sample(proj), P_IN='0', P_OUT='0', P_CR='0', P_CW5='0', P_CW1H='0')
        check('6 zero prices build', r.returncode == 0, r.stderr.strip()[-160:])
        if r.returncode == 0:
            _, D, _ = load(out); c = D['cost']
            check('6 zero prices: tokens only, no USD', not c['priced'] and sum(p['usd'] for p in c['series']) == 0 and sum(p['o'] for p in c['series']) > 0)
            check_report(out, tag='6 zero prices: ')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__':
    a = sys.argv[1:]
    if a == ['--suite']: suite()
    elif len(a) == 2 and a[0] == '--print-expect':
        _, D, screens = load(a[1]); print(json.dumps(numbers(D, screens), indent=1))
    elif 1 <= len(a) <= 2 and not a[0].startswith('--'): check_report(a[0], a[1] if len(a) > 1 else None)
    else: sys.exit(__doc__)
    sys.exit(1 if fails else 0)
