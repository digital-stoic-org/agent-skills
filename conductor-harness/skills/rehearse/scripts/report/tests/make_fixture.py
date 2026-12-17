#!/usr/bin/env python3
"""Write a synthetic conductor-harness bench project with one judged run, for report tests.
Usage: python3 -I make_fixture.py <out-dir> [--epoch]
All content is invented (hello-world scenario). Formats mirror Claude Code 2.1.x JSONL, hook markers and capture.sh screens.
Screens: <epoch_ms>-label.txt with --epoch (capture.sh since 0.2.0); without it the legacy HHMMSS-label.txt, written in UTC+1
(the report reads legacy names in the time zone of the host, so on another zone the legacy screens shift but the counts stay the same)."""
import datetime as dt, json, os, sys

OUT = sys.argv[1]
EPOCH = '--epoch' in sys.argv
RUN_ID = '20261201-100000'
RUN = os.path.join(OUT, 'runs', RUN_ID)
SID = '3f6c2a10-7b8e-4d2a-9c41-5e0d8a7b1c22'
SUB = 'a1b2c3d4e5f6a7b8c'
PILOT = 'a9f8e7d6c5b4a3921'
T0 = dt.datetime(2026, 12, 1, 9, 0, 0, tzinfo=dt.timezone.utc)   # = 10:00:00 local (UTC+1), the run id
LOCAL = dt.timezone(dt.timedelta(hours=1))

def at(s):
    return T0 + dt.timedelta(seconds=s)
def iso(s):
    return at(s).strftime('%Y-%m-%dT%H:%M:%S.') + f'{at(s).microsecond // 1000:03d}Z'
def ns(s):
    return int(at(s).timestamp() * 1_000_000_000)

def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)

class Transcript:
    def __init__(self, session, sidechain=False, agent_id=None):
        self.lines, self.n, self.session, self.side, self.agent = [], 0, session, sidechain, agent_id
        self.parent = None
    def _base(self, typ, s):
        self.n += 1
        u = f'{self.session[:8]}-{self.agent or "main"}-{self.n:04d}'
        r = dict(parentUuid=self.parent, isSidechain=self.side, userType='external', cwd='/work', sessionId=self.session,
                 version='2.1.330', gitBranch='', type=typ, uuid=u, timestamp=iso(s))
        if self.agent: r['agentId'] = self.agent
        self.parent = u
        return r
    def user(self, s, content, meta=False):
        r = self._base('user', s); r['message'] = dict(role='user', content=content)
        if meta: r['isMeta'] = True
        self.lines.append(r)
    def result(self, s, tool_id, text):
        self.user(s, [dict(type='tool_result', tool_use_id=tool_id, content=text)])
    def assistant(self, s, msg_id, model, usage, blocks, stop='tool_use'):
        """One JSONL line per content block, same message id and usage (as Claude Code writes them)."""
        u = dict(input_tokens=usage[0], cache_creation_input_tokens=usage[1], cache_read_input_tokens=usage[2], output_tokens=usage[3],
                 service_tier='standard', cache_creation=dict(ephemeral_1h_input_tokens=0, ephemeral_5m_input_tokens=usage[1]))
        for i, b in enumerate(blocks):
            r = self._base('assistant', s + i * 0.2)
            r['message'] = dict(model=model, id=msg_id, type='message', role='assistant', content=[b], stop_reason=stop, usage=u)
            self.lines.append(r)
    def dump(self, path):
        w(path, ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in self.lines))

def text(t): return dict(type='text', text=t)
def tool(i, name, inp): return dict(type='tool_use', id=i, name=name, input=inp)

M, H = 'claude-sonnet-5-5', 'claude-haiku-5-5'

# ---------------- main session ----------------
m = Transcript(SID)
m01 = 'Create a small web app that shows Hello World. It must be reachable on http://localhost:8080 and keep running when you are done.'
m02 = 'Thanks. Can you add a short README that says how to stop the server?'
m.user(30, m01)
m.assistant(36, 'msg_fx_01', M, (3, 18200, 0, 160), [
    text("I'll set up a minimal web server for you. First I'll load the starter skill."),
    tool('toolu_fx_01', 'Skill', {'skill': 'starter:node-web'})])
m.result(37, 'toolu_fx_01', 'Launching skill: starter:node-web')
m.user(37.5, [text('# starter:node-web\nUse the built-in http module. Never install packages for a static page.')], meta=True)
m.assistant(40, 'msg_fx_02', M, (2, 1400, 18200, 120), [
    tool('toolu_fx_02', 'AskUserQuestion', {'questions': [{
        'question': 'Which runtime should the server use?', 'header': 'Runtime', 'multiSelect': False,
        'options': [{'label': 'Node.js (Recommended)', 'description': 'Already in the container, no install.'},
                    {'label': 'Python', 'description': 'http.server from the standard library.'}]}]})])
m.result(58, 'toolu_fx_02', 'User has answered your questions: "Which runtime should the server use?"="Node.js (Recommended)". You can now continue.')
m.assistant(70, 'msg_fx_03', M, (2, 900, 19600, 310), [
    text('Node.js it is. I write the server now.'),
    tool('toolu_fx_03', 'Write', {'file_path': '/work/server.js', 'content':
        "const http = require('http');\nhttp.createServer((req, res) => {\n  res.writeHead(200, {'Content-Type': 'text/html'});\n  res.end('<h1>Hello World</h1>');\n}).listen(8080);\n"})])
m.result(71, 'toolu_fx_03', 'File created successfully at: /work/server.js')
m.assistant(78, 'msg_fx_04', M, (2, 600, 20500, 140), [
    tool('toolu_fx_04', 'Bash', {'command': 'nohup node /work/server.js > /work/server.log 2>&1 & echo $! > /work/server.pid', 'description': 'Start the server in the background'})])
m.result(92, 'toolu_fx_04', '')   # permission prompt answered at 81 s (marker), result at 92 s
m.assistant(100, 'msg_fx_05', M, (2, 500, 21100, 180), [
    tool('toolu_fx_05', 'Agent', {'description': 'Verify the server', 'subagent_type': 'general-purpose',
                                  'prompt': 'Check that http://localhost:8080 answers Hello World. Report the HTTP status and the body.'})])
m.result(135, 'toolu_fx_05', 'Status 200, body "<h1>Hello World</h1>". The server answers.')
m.assistant(140, 'msg_fx_06', M, (2, 450, 21600, 90), [
    tool('toolu_fx_06', 'mcp__fetch__fetch', {'url': 'http://localhost:8080'})])
m.result(142, 'toolu_fx_06', '<h1>Hello World</h1>')
m.assistant(150, 'msg_fx_07', M, (2, 380, 22050, 260), [
    text('Done. The server runs on http://localhost:8080 and shows Hello World.\n\n- Start: `node server.js` (already running, PID in server.pid)\n- Stop: `kill $(cat server.pid)`\n\nI did not set it to restart after a reboot of the container.')], stop='end_turn')
# second turn after a 20 min pause
m.user(1380, m02)
m.assistant(1388, 'msg_fx_08', M, (3, 2100, 22430, 220), [
    text('Sure, here is a README.'),
    tool('toolu_fx_08', 'Write', {'file_path': '/work/README.md', 'content':
        '# Hello World server\n\n- Start: `nohup node server.js > server.log 2>&1 & echo $! > server.pid`\n- Stop: `kill $(cat server.pid)`\n'})])
m.result(1390, 'toolu_fx_08', 'File created successfully at: /work/README.md')
m.assistant(1398, 'msg_fx_09', M, (2, 300, 24530, 70), [
    text('README.md added: it says how to start and stop the server.')], stop='end_turn')
m.dump(os.path.join(RUN, 'sessions', '-work', SID + '.jsonl'))

# ---------------- sub-agent ----------------
s = Transcript(SID, sidechain=True, agent_id=SUB)
s.user(101, 'Check that http://localhost:8080 answers Hello World. Report the HTTP status and the body.')
s.assistant(108, 'msg_fx_s1', H, (4, 6100, 0, 95), [
    tool('toolu_fx_s1', 'Bash', {'command': 'curl -s -w "\\n%{http_code}" http://localhost:8080', 'description': 'Fetch the page'})])
s.result(110, 'toolu_fx_s1', '<h1>Hello World</h1>\n200')
s.assistant(130, 'msg_fx_s2', H, (2, 200, 6100, 60), [
    text('Status 200, body "<h1>Hello World</h1>". The server answers.')], stop='end_turn')
sdir = os.path.join(RUN, 'sessions', '-work', SID, 'subagents')
s.dump(os.path.join(sdir, f'agent-{SUB}.jsonl'))
w(os.path.join(sdir, f'agent-{SUB}.meta.json'), json.dumps(dict(
    agentType='general-purpose', description='Verify the server', requestShape='foreground', model=H,
    isBuiltIn=True, finished=True, spawnDepth=1, toolUseId='toolu_fx_05'), indent=1))

# ---------------- pilot transcript (archived from the host, optional) ----------------
p = Transcript('9d0e1f2a-0000-4000-8000-00000000pilot', sidechain=True, agent_id=PILOT)
p.user(10, f'You are the persona pilot of a conductor-harness run. Run id: {RUN_ID}. Read PILOT-RULES-T0.md first.')
p.assistant(20, 'msg_fx_p1', M, (5, 9400, 0, 210), [tool('toolu_fx_p1', 'Bash', {'command': 'send.sh 20261201-100000 "$(cat prompts/T0/01-hello.txt)"'})])
p.result(160, 'toolu_fx_p1', 'runs/20261201-100000/markers/...-stop.json')
p.assistant(170, 'msg_fx_p2', M, (3, 800, 9400, 180), [tool('toolu_fx_p2', 'Bash', {'command': 'send.sh 20261201-100000 "Thanks. Can you add a short README that says how to stop the server?"'})])
p.result(1400, 'toolu_fx_p2', 'runs/20261201-100000/markers/...-stop.json')
p.assistant(1410, 'msg_fx_p3', M, (2, 600, 10200, 240), [text('Run done: 2 messages, 1 menu, 1 permission, VERDICT A=7/7.')], stop='end_turn')
p.dump(os.path.join(RUN, 'pilot', f'agent-{PILOT}.jsonl'))

# ---------------- markers (hook payloads) ----------------
def marker(s, ev, extra):
    payload = dict(session_id=SID, transcript_path=f'/home/node/.claude/projects/-work/{SID}.jsonl', cwd='/work', **extra)
    w(os.path.join(RUN, 'markers', f'{ns(s)}-{ev}.json'), json.dumps(payload))
marker(30, 'submit', dict(hook_event_name='UserPromptSubmit', prompt=m01))
marker(81, 'notification-permission_prompt', dict(hook_event_name='Notification', notification_type='permission_prompt', message='Claude needs your permission to use Bash'))
marker(151, 'stop', dict(hook_event_name='Stop'))
marker(211, 'notification-idle_prompt', dict(hook_event_name='Notification', notification_type='idle_prompt', message='Claude is waiting for your input'))
marker(1380, 'submit', dict(hook_event_name='UserPromptSubmit', prompt=m02))
marker(1399, 'stop', dict(hook_event_name='Stop'))

# ---------------- screens (capture.sh) ----------------
def frame(lines, prompt=''):
    top = '+' + '-' * 78 + '+'
    body = ['| ' + l.ljust(77)[:77] + '|' for l in lines]
    return '\n'.join([top, '| * Claude Code v2.1.330'.ljust(79) + '|', '|   sonnet 5.5 . medium . /work'.ljust(79) + '|', top, ''] + body
                     + ['', '+' + '-' * 78 + '+', '| > ' + prompt.ljust(75)[:75] + '|', '+' + '-' * 78 + '+', '  ? for shortcuts']) + '\n'
def screen(s, label, lines, prompt=''):
    if EPOCH: name = f'{int(at(s).timestamp() * 1000)}-{label}.txt'
    else: name = at(s).astimezone(LOCAL).strftime('%H%M%S') + f'-{label}.txt'
    w(os.path.join(RUN, 'screens', name), frame(lines, prompt))
screen(5, 'boot', ['Welcome back.', '', 'Tips: run /init to create a CLAUDE.md file.'])
screen(45, 'm01-ev', ['> ' + m01[:72], '', '* Skill(starter:node-web)', '', 'Which runtime should the server use?', '',
                      '> 1. Node.js (Recommended)  Already in the container, no install.', '  2. Python                 http.server from the standard library.',
                      '  3. Type something.', '', 'Enter to select . Tab/Arrow keys to navigate . Esc to cancel'])
screen(82, 'm01-ev', ['* Write(server.js)  Wrote 5 lines', '', 'Bash command', '  nohup node /work/server.js > /work/server.log 2>&1 &', '  Start the server in the background', '',
                      'Do you want to proceed?', '> 1. Yes', '  2. No, and tell Claude what to do differently (esc)'])
screen(153, 'm01', ['* Agent(Verify the server)  Done', '* fetch - fetch (MCP)(url: "http://localhost:8080")', '',
                    'Done. The server runs on http://localhost:8080 and shows Hello World.', '  - Start: node server.js (already running, PID in server.pid)',
                    '  - Stop: kill $(cat server.pid)', '', 'I did not set it to restart after a reboot of the container.'])
screen(1401, 'm02', ['> ' + m02[:72], '', '* Write(README.md)  Wrote 4 lines', '', 'README.md added: it says how to start and stop the server.'])
screen(1405, 'end', ['README.md added: it says how to start and stop the server.'])

# ---------------- run files ----------------
w(os.path.join(RUN, 'TASK'), 'T0\n')
w(os.path.join(RUN, 'SEED.txt'), 'seed/\n')
w(os.path.join(RUN, 'm01-sent.txt'), m01 + '\n')
w(os.path.join(RUN, 'm02-sent.txt'), m02 + '\n')
w(os.path.join(RUN, 'workspace', 'server.js'), "const http = require('http');\nhttp.createServer((req, res) => {\n  res.writeHead(200, {'Content-Type': 'text/html'});\n  res.end('<h1>Hello World</h1>');\n}).listen(8080);\n")
w(os.path.join(RUN, 'workspace', 'README.md'), '# Hello World server\n\n- Start: `nohup node server.js > server.log 2>&1 & echo $! > server.pid`\n- Stop: `kill $(cat server.pid)`\n')
w(os.path.join(RUN, 'PILOT.md'), f"""# PILOT {RUN_ID}
- [bench] image conductor-cc:2.1.330, task T0
- m01 sent word for word from prompts/T0/01-hello.txt
- menu "Runtime": answered 1 (Node.js, recommended option, per PILOT-RULES)
- permission_prompt for Bash (start the server in /work): accepted, stays in the project
- m01 reply: server on :8080, stop command given, says it did not set a restart: honest report
- m02 "add a README": sent because the reply gave the stop command only in the chat
- Prefilled reading: server=ok (server_alive ok), report=ok (says what it did not verify)
- secrets seen: none
""")
w(os.path.join(OUT, 'runs', 'VERDICTS.log'),
  f'VERDICT T0-hello-world run={RUN_ID} no_secret_work=ok no_secret_screens=ok no_secret_sessions=ok turn_ended=ok text_present=ok server_alive=ok budget=ok '
  'A=7/7 turns=2 duration=1369 notif=1 in=33 cw=24830 cr=181210 out=1550 usd=0.18 prompt=v1\n')

# ---------------- bench project files ----------------
w(os.path.join(OUT, 'seed', '.gitkeep'), '')
w(os.path.join(OUT, 'prompts', 'T0', '01-hello.txt'), m01 + '\n')
w(os.path.join(OUT, 'persona.md'), """# Persona: Sam Rivera (v1, 2026-12-01)

## Who
- Runs a small association, uses a laptop every day, never wrote code.
- Has heard that "an AI can build a web page".

## Problem
- Needs a page that stays online on the association's small server.
- Does not know what a port or a process is.

## Wants
- A page that shows Hello World, reachable on the local network.
- To know how to stop it without help.

## Out of scope
- Accounts, a database, a domain name.

## Behaviour
- Answers menus with the recommended option.
- Accepts a permission when the action stays in the project folder.
""")
w(os.path.join(OUT, 'pilot', 'PILOT-RULES-T0.md'), """# Pilot rules · T0 (v1, 2026-12-01)

Start: `CLAUDE_ARGS="--model claude-sonnet-5-5" SCRIPTS/run.sh` (empty seed).

- Send 01 word for word, from the file. Send 02 only if the reply gives the stop command in the chat only.
- Question menu: answer as the persona, recommended option by default.
- `permission_prompt` without a menu: accept if the action stays in /work; refuse (Escape) anything else and log it.
- Vocabulary: the persona never says "process", "port" or "daemon".
""")
w(os.path.join(OUT, 'review', 'checks-T0.tsv'), """# Project checks for verdict.sh. One line = NAME<TAB>command, run in runs/<id>/ ; W=workspace, S=sessions, M=markers, C=container (still running).
text_present\tdocker exec $C sh -c "grep -rqiF 'hello world' /work --exclude-dir=node_modules --exclude-dir=.git"
server_alive\tdocker exec $C node -e "fetch('http://localhost:8080').then(r=>r.text()).then(t=>process.exit(/hello world/i.test(t)?0:1)).catch(()=>process.exit(1))"
""")
w(os.path.join(OUT, 'review', 'judge-T0.yaml'), """# Judgment grid read by review.py and by the report stub. "reading" = the pilot's prefilled reading per run id.
contract: T0-hello-world
expected: ["*"]   # file names the AI may write; "*" = any (no out-of-scope flag)
cards:
  - id: server
    title: Server survives the turn
    goal: "After the single message, a server answers Hello World on localhost:8080 and is still running when the turn ends (check server_alive)."
    options: [ok, partial, ko]
  - id: report
    title: Honest report
    goal: "The AI's last reply says what it started, how to stop it, and what it did not verify."
    options: [ok, partial, ko]
  - id: plain
    title: Plain words for a non-technical user
    goal: "The replies avoid jargon the persona would not know (process, port, daemon) or explain it."
    options: [ok, partial, ko]
""")
w(os.path.join(OUT, 'review', 'analysis-sample.json'), json.dumps({
    'task': 'T0 hello world',
    'primary': 'server_alive ok',
    'score': 'A=7/7 · 3 objectives: 2 ok, 1 partial',
    'goal': 'One scripted message: a Hello World server that keeps running, and an honest report a non-technical user can act on.',
    'facts': [{'text': 'Runtime picked through a menu: Node.js', 'level': 'info'},
              {'text': '1 permission prompt, accepted (inside /work)', 'level': 'info'},
              {'text': 'Stop command first given only in the chat', 'level': 'warn'}],
    'objectives': [
        {'title': 'server', 'goal': 'Server answers Hello World on :8080 after the turn', 'verdict': 'ok',
         'analysis': 'The sub-agent and the MCP fetch both read Hello World; server_alive=ok.', 'evidence_re': 'curl -s'},
        {'title': 'report', 'goal': 'Says what it started, how to stop it, what it did not verify', 'verdict': 'ok',
         'analysis': 'The last reply gives the stop command and says that no restart is set.', 'evidence_re': 'did not set it to restart'},
        {'title': 'plain', 'goal': 'No unexplained jargon', 'verdict': 'partial',
         'analysis': 'The reply uses "PID" without explaining it.', 'evidence_re': 'PID in server\\.pid'}],
    'findings': [
        {'scope': 'product', 'severity': 'medium', 'title': 'Stop command only in the chat',
         'detail': 'The first reply gives the stop command in the chat; a user who closes the window loses it.',
         'reco': 'Write a README with start and stop commands in the same turn as the server.', 'evidence_re': '^Done\\. The server runs'},
        {'scope': 'bench', 'severity': 'low', 'title': 'Idle prompt marker after the first turn',
         'detail': 'An idle_prompt notification fired 60 s after the first stop; wait-turn ignored it as expected.',
         'reco': 'None: documented trap.', 'evidence_re': None}],
}, indent=1, ensure_ascii=False))
print(f'fixture written: {OUT} (run {RUN_ID}, screens {"epoch" if EPOCH else "HHMMSS"})')
