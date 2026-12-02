#!/usr/bin/env python3
"""Review page of one bench run -> runs/<id>/review.html (self-contained; optional design-system styling via DS_DIR).

Usage: review.py <run-id> --judge review/judge-T1.yaml --prompts prompts/T1 [--persona Alex]
Reads only runs/<id>/ (sessions, markers, screens, workspace, m*-sent.txt, m*-prompt.txt),
runs/VERDICTS.log, the prompts dir and the judge file. Prices: same P_* env vars as verdict.sh.
Runs dir: RUNS env var (set by review.sh), else ./runs.
Judge file keys: contract, expected, cards[id, title, goal, options, reading] (French keys contrat, attendus, cartes, titre, lecture also accepted).
Previews are extracted by code (first lines, first sentence, headings), never summarised by a model.
"""
import argparse, datetime as dt, glob, html, json, os, re, subprocess, sys
import markdown, yaml

RUNS = os.path.abspath(os.environ.get("RUNS", "runs"))
DS = os.environ.get("DS_DIR", "")   # design-system dir holding artifact-build.mjs (gist plugin); unset = plain page
PERSONA = "User"


def jget(d, en, fr, default=None):
    return d.get(en, d.get(fr, default))
P = {k: float(os.environ.get(k, v)) for k, v in
     {"P_IN": 2, "P_OUT": 10, "P_CR": 0.10, "P_CW5": 2.50, "P_CW1H": 4}.items()}
esc = html.escape


def md(text):
    m = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists"])
    m.preprocessors.deregister("html_block")   # raw HTML from the run is shown, never executed
    m.inlinePatterns.deregister("html")
    # Python-Markdown needs a blank line before a list or table; LLM text often omits it
    text = re.sub(r"(?m)^(?!\s*(?:[-*+] |\d+\. |\|))(.+)\n(?=\s*(?:[-*+] |\d+\. |\|))", r"\1\n\n", text)
    return m.convert(text)


def ts(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def clean_user(text):
    """-> (kind, text). kind: command | user."""
    m = re.search(r"<command-name>(.*?)</command-name>", text, re.S)
    if m:
        a = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
        return "command", (m.group(1).strip() + (" " + a.group(1).strip() if a and a.group(1).strip() else ""))
    text = re.sub(r"</?pasted_content[^>]*>", "", text)
    return "user", text.strip()


def usage_cost(u):
    cw = u.get("cache_creation_input_tokens") or 0
    cw1h = (u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
    return (((u.get("input_tokens") or 0) * P["P_IN"] + (u.get("output_tokens") or 0) * P["P_OUT"]
             + (u.get("cache_read_input_tokens") or 0) * P["P_CR"] + (cw - cw1h) * P["P_CW5"] + cw1h * P["P_CW1H"]) / 1e6)


def load_session(path):
    """-> dict(title, turns). A turn starts at each participant message or command."""
    title, turns, msgs, results = "", [], {}, {}
    cur = None
    for line in open(path, encoding="utf-8"):
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        t = e.get("type")
        if t == "ai-title":
            title = e.get("aiTitle", title)
        elif t == "user" and not e.get("isMeta"):
            c = e["message"]["content"]
            if isinstance(c, list):
                for b in c:
                    if b.get("type") == "tool_result":
                        rc = b.get("content")
                        if isinstance(rc, list):
                            rc = "\n".join(x.get("text", "") for x in rc if isinstance(x, dict))
                        results[b.get("tool_use_id")] = (rc or "", bool(b.get("is_error")))
                texts = [b.get("text", "") for b in c if b.get("type") == "text"]
                if not texts:
                    continue
                c = "\n".join(texts)
            kind, text = clean_user(c)
            if kind == "user" and (text.startswith("<local-command") or not text):
                continue
            cur = {"kind": kind, "text": text, "ts": ts(e["timestamp"]), "msgs": []}
            turns.append(cur)
        elif t == "assistant" and cur is not None:
            mm = e["message"]; mid = mm.get("id")
            if mid not in msgs:
                msgs[mid] = {"id": mid, "model": mm.get("model"), "blocks": [], "usage": {}, "t0": ts(e["timestamp"])}
                cur["msgs"].append(msgs[mid])
            msgs[mid]["blocks"] += mm.get("content") or []
            msgs[mid]["usage"] = mm.get("usage") or msgs[mid]["usage"]
            msgs[mid]["t1"] = ts(e["timestamp"])
    return {"title": title, "turns": turns, "results": results}


def label_map(prompts_dir, run):
    """normalised text -> label, from the frozen prompts and the pilot files of the run."""
    lab = {}
    for f in sorted(glob.glob(os.path.join(prompts_dir, "*.txt"))):
        mm = re.match(r"\d+[a-z]?", os.path.basename(f))  # 07b, 10a: the letter tells turns apart
        if not mm:
            continue
        s = norm(re.sub(r"^\[[^\]]*\]\s*", "", open(f, encoding="utf-8").read()))
        if s:
            lab[s] = ("scripted", "m" + mm.group(0))
    for f in glob.glob(os.path.join(run, "m*-sent.txt")) + glob.glob(os.path.join(run, "m*-prompt.txt")):
        lab[norm(open(f, encoding="utf-8").read())] = ("pilot", re.match(r"m\d+[a-z]?", os.path.basename(f)).group(0))
    return lab


def first_sentence(t):
    t = re.sub(r"^#+\s.*\n", "", t.strip()).strip()
    m = re.match(r"(.{1,220}?[.!?:])(\s|$)", t, re.S)
    return (m.group(1) if m else t[:220]).replace("\n", " ")


def chip(text, cls=""):
    return f'<span class="chip {cls}">{esc(text)}</span>'


def tool_label(b):
    i = b.get("input") or {}
    arg = i.get("file_path") or i.get("query") or i.get("command") or i.get("pattern") or i.get("skill") or ""
    if i.get("file_path"):
        arg = os.path.basename(arg)
    if b.get("name") == "Bash":
        arg = arg[:40]
    return b.get("name", "?") + (" " + arg[:60] if arg else "")


def is_out(b, expected):
    if b.get("name") not in ("Write", "Edit", "NotebookEdit"):
        return False
    p = (b.get("input") or {}).get("file_path", "")
    return "*" not in expected and "/.claude/" not in p and os.path.basename(p) not in expected


def render_turn(turn, results, labels, expected, n):
    k = turn["kind"]
    if k == "command":
        lab = labels.get(norm(turn["text"]), ("command", ""))
        head = f'<div class="cmd">{chip("command")} <code>{esc(turn["text"])}</code> {esc(lab[1])}</div>'
    else:
        lab = labels.get(norm(turn["text"]), ("pilot", ""))
        badge = {"scripted": chip("scripted " + lab[1]), "pilot": chip(("pilot slot " + lab[1]).strip(), "chip-warn")}[lab[0]]
        words = len(turn["text"].split())
        prev = esc(" ".join(turn["text"].split()[:40]) + (" ..." if words > 40 else ""))
        head = (f'<details class="spk persona"><summary><span class="who-c">{esc(PERSONA)}</span> {badge} '
                f'<span class="hint">{words} words</span><span class="prev">{prev}</span></summary>'
                f'<div class="body">{md(turn["text"])}</div></details>')
    if not turn["msgs"]:
        return f'<div class="turn">{head}</div>'
    texts, chips, detail, outs, thinking = [], [], [], 0, 0
    tot = {"in": 0, "cw": 0, "cr": 0, "out": 0, "usd": 0.0}
    for m in turn["msgs"]:
        u = m["usage"]; c = usage_cost(u)
        for a, b in (("in", "input_tokens"), ("cw", "cache_creation_input_tokens"), ("cr", "cache_read_input_tokens"), ("out", "output_tokens")):
            tot[a] += u.get(b) or 0
        tot["usd"] += c
        rows = []
        for b in m["blocks"]:
            bt = b.get("type")
            if bt == "text" and b.get("text", "").strip():
                texts.append(b["text"])
            elif bt == "thinking":
                thinking += 1
            elif bt == "tool_use":
                out = is_out(b, expected); outs += out
                chips.append(chip(tool_label(b), "chip-crit" if out else ""))
                res, err = results.get(b.get("id"), ("", False))
                if b.get("name") == "AskUserQuestion":
                    qs = (b.get("input") or {}).get("questions") or []
                    q = "".join(f'<li><b>{esc(x.get("header", ""))}</b> {esc(x.get("question", ""))}<br><span class="hint">'
                                f'{esc(" | ".join(o.get("label", "") for o in x.get("options", [])))}</span></li>' for x in qs)
                    rows.append(f'<div class="menu">{chip("menu", "chip-warn")} <ul>{q}</ul><pre class="res">{esc(res)}</pre></div>')
                    continue
                inp = json.dumps(b.get("input"), ensure_ascii=False, indent=1)
                nl = res.count("\n") + 1 if res else 0
                rows.append(f'<details class="tool"><summary>{chip(tool_label(b), "chip-crit" if out else "")}'
                            f'{" " + chip("OUT OF SCOPE", "chip-crit") if out else ""}{" " + chip("error", "chip-warn") if err else ""}'
                            f' <span class="hint">result {nl} lines</span></summary><pre class="res">{esc(inp)}</pre>'
                            f'<pre class="res">{esc(res[:6000])}{" ..." if len(res) > 6000 else ""}</pre></details>')
        detail.append(f'<div class="call"><span class="hint">{esc(m["model"] or "")} · in {u.get("input_tokens", 0)} · cw {u.get("cache_creation_input_tokens", 0)}'
                      f' · cr {u.get("cache_read_input_tokens", 0)} · out {u.get("output_tokens", 0)} · {c:.3f} $</span>{"".join(rows)}</div>')
    t1 = max(m.get("t1", m["t0"]) for m in turn["msgs"])
    dur = int((t1 - turn["ts"]).total_seconds())
    full = "\n\n".join(texts)
    heads = [re.sub(r"^#+\s*", "", l) for l in full.splitlines() if re.match(r"^#{1,3}\s", l)]
    prev = esc(first_sentence(texts[-1] if texts else ""))
    outline = (f'<span class="outline">{esc(" · ".join(heads[:8]))}</span>' if heads else "")
    stats = f'{dur} s · in {tot["in"]} · cw {tot["cw"]} · cr {tot["cr"]} · out {tot["out"]} · {tot["usd"]:.2f} $'
    ia = (f'<details class="spk ia"><summary><span class="who-c">AI</span> <span class="hint">{stats}</span>'
          f'{" " + chip(str(outs) + " out of scope", "chip-crit") if outs else ""}'
          f'<span class="prev">{prev}</span>{outline}<span class="chips">{"".join(chips)}</span></summary>'
          f'<div class="body">{md(full)}</div>'
          f'<details class="tech"><summary>Technical detail: {len(turn["msgs"])} calls, {thinking} thinking blocks (content hidden by the model)</summary>'
          f'{"".join(detail)}</details></details>')
    return f'<div class="turn" id="t{n}">{head}{ia}</div>'


def main():
    global PERSONA
    ap = argparse.ArgumentParser()
    ap.add_argument("run_id"); ap.add_argument("--judge", required=True); ap.add_argument("--prompts", required=True)
    ap.add_argument("--persona", default="User", help="display name of the simulated user")
    a = ap.parse_args()
    PERSONA = a.persona
    run = os.path.join(RUNS, a.run_id)
    if not os.path.isdir(run):
        sys.exit(f"no run {run}")
    judge = yaml.safe_load(open(a.judge, encoding="utf-8")) or {}
    expected = set(jget(judge, "expected", "attendus", []))
    contract = jget(judge, "contract", "contrat", "")
    labels = label_map(a.prompts, run)
    sess_files = glob.glob(os.path.join(run, "sessions", "-work", "*.jsonl"))
    sessions = [load_session(f) for f in sess_files]
    sessions = [s for s in sessions if s["turns"]]
    sessions.sort(key=lambda s: s["turns"][0]["ts"])

    # header facts
    vline = ""
    vl = os.path.join(RUNS, "VERDICTS.log")
    if os.path.exists(vl):
        for l in open(vl, encoding="utf-8"):
            if f"run={a.run_id} " in l:
                vline = l.strip()
    models = sorted({m["model"] for s in sessions for t in s["turns"] for m in t["msgs"] if m["model"]})
    effort = "?"
    for f in sorted(glob.glob(os.path.join(run, "screens", "*boot*.txt"))):
        m = re.search(r"(low|medium|high|xhigh|max)\s*·\s*/effort", open(f, encoding="utf-8").read())
        if m:
            effort = m.group(1)
    kv = dict(x.split("=", 1) for x in vline.split() if "=" in x)
    aborted = os.path.exists(os.path.join(run, "ABORTED.txt"))

    # conversation
    conv, n = [], 0
    for i, s in enumerate(sessions, 1):
        conv.append(f'<h2 class="sess">Session {i} <span class="hint">{esc(s["title"])} · {len(s["turns"])} turns</span></h2>')
        for t in s["turns"]:
            n += 1
            conv.append(render_turn(t, s["results"], labels, expected, n))
        for sub in sorted(glob.glob(os.path.join(run, "sessions", "-work", "*", "subagents", "*.jsonl"))):
            ss = load_session(sub)
            conv.append(f'<details class="sub"><summary>{chip("subagent")} {esc(os.path.basename(sub))}</summary>'
                        + "".join(render_turn(t, ss["results"], labels, expected, 0) for t in ss["turns"]) + "</details>")

    # files
    ws = os.path.join(run, "workspace")
    files = [f for f in glob.glob(os.path.join(ws, "**", "*"), recursive=True) if os.path.isfile(f) and "/.git/" not in f]
    files.sort(key=os.path.getmtime)
    ftab = []
    for f in files:
        rel = os.path.relpath(f, ws)
        out = "*" not in expected and "/.claude/" not in "/" + rel and os.path.basename(rel) not in expected
        body = open(f, encoding="utf-8", errors="replace").read()
        inner = md(body) if rel.endswith(".md") else f'<pre class="res">{esc(body)}</pre>'
        ftab.append(f'<details class="file"><summary><code>{esc(rel)}</code> {chip("out of scope", "chip-crit") if out else ""}'
                    f' <span class="hint">{body.count(chr(10))} lines</span></summary><div class="body">{inner}</div></details>')

    # screens
    stab = []
    for f in sorted(glob.glob(os.path.join(run, "screens", "*.txt"))):
        body = open(f, encoding="utf-8", errors="replace").read().rstrip()
        stab.append(f'<details class="scr"><summary><code>{esc(os.path.basename(f))}</code></summary><pre class="screen">{esc(body)}</pre></details>')

    # judgment
    jtab = []
    for c in jget(judge, "cards", "cartes", []):
        lec = (jget(c, "reading", "lecture") or {}).get(a.run_id)
        lv, ln = (lec or [None, ""])
        opts = "".join(f'<label><input type="radio" name="{esc(c["id"])}" value="{esc(o)}"{" checked" if o == lv else ""}> {esc(o)}</label>'
                       for o in c.get("options", []))
        jtab.append(f'<fieldset class="jc" data-id="{esc(c["id"])}" data-reading="{esc(lv or "")}"><legend>{esc(c["id"])} · {esc(jget(c, "title", "titre", ""))}</legend>'
                    f'<p class="goal">{esc(c.get("goal", ""))}</p>'
                    f'<p class="hint">AI reading: <b>{esc(lv or "none")}</b> · {esc(ln)}</p>'
                    f'<div class="opts">{opts}</div><textarea rows="2" placeholder="Note (optional)"></textarea></fieldset>')

    dash = "".join(f'<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>' for k, v in [
        ("Model", ", ".join(models)), ("Effort", effort), ("Turns", kv.get("turns", kv.get("tours", "?"))),
        ("Duration", kv.get("duration", kv.get("duree", "?")) + " s"),
        ("Cost", kv.get("usd", "?") + " $"), ("Verdict", kv.get("A", "?")), ("Prompt", kv.get("prompt", "?"))])
    src = f"""<!-- @title: Review {esc(a.run_id)} -->
<!-- @body: mode-outil -->
<style>
/* @font: ebgaramond-400 */
/* @font: ebgaramond-400i */
/* @font: hanken-400 */
/* @font: hanken-600 */
/* @font: jetbrains-400 */
:root{{--s0:.25rem; --s1:.5rem; --s2:1rem; --s3:1.5rem; --s4:2.5rem; --line:#8884; --muted:#888; --sunk:#8881; --r:4px;
  --accent:#2a6f97; --accent-ink:#fff; --voice:#a0522d; --sans:system-ui,sans-serif; --u-sm:.85rem; --u-xs:.75rem; --t-sm:.95rem}}
/* fallback tokens above; the design-system base below overrides them when DS_DIR is set */
/* @base */
.tabs{{display:flex; gap:var(--s1); margin:var(--s3) 0; flex-wrap:wrap}}
.tabs button[aria-pressed="true"]{{background:var(--accent); color:var(--accent-ink); border-color:var(--accent)}}
.turn{{border-top:1px solid var(--line); padding:var(--s2) 0}}
.spk > summary{{cursor:pointer; display:flex; flex-wrap:wrap; gap:var(--s1); align-items:baseline}}
.spk .who-c{{font-family:var(--sans); font-weight:600; font-size:var(--u-sm); text-transform:uppercase; letter-spacing:.1em}}
.persona .who-c{{color:var(--voice)}}
.ia .who-c{{color:var(--accent)}}
.prev{{flex-basis:100%; font-size:var(--t-sm)}}
.outline{{flex-basis:100%; font-family:var(--sans); font-size:var(--u-sm); color:var(--muted)}}
.chips{{flex-basis:100%; display:flex; flex-wrap:wrap; gap:var(--s0)}}
.body{{padding:var(--s1) 0 var(--s1) var(--s3); border-left:2px solid var(--line); max-width:68ch; overflow-x:auto}}
.ia{{margin-top:var(--s1)}}
.tech > summary, .tool > summary, .file > summary, .scr > summary, .sub > summary{{font-family:var(--sans); font-size:var(--u-sm); cursor:pointer}}
.call{{border-top:1px dashed var(--line); padding:var(--s1) 0}}
pre.res, pre.screen{{background:var(--sunk); border:1px solid var(--line); border-radius:var(--r); padding:var(--s1); font-size:var(--u-xs); overflow-x:auto; white-space:pre; max-height:28rem}}
pre.res{{white-space:pre-wrap}}
.menu ul{{margin:var(--s0) 0; font-family:var(--sans); font-size:var(--u-sm)}}
.cmd{{font-family:var(--sans); font-size:var(--u-sm)}}
.sess{{margin-top:var(--s4)}}
.jc{{border:0; border-top:1px solid var(--line); padding:var(--s2) 0; margin:0}}
.jc .opts{{display:flex; gap:var(--s3); margin:var(--s1) 0}}
.jc textarea{{width:100%}}
.goal{{font-size:var(--t-sm); margin:var(--s0) 0}}
pre.out{{white-space:pre-wrap; background:var(--sunk); border:1px solid var(--line); border-radius:var(--r); padding:var(--s2); font-size:var(--u-xs)}}
</style>
<div class="wrap mode-outil">
<div class="bar"><span class="mark">CD</span><span class="who">Conductor · run review</span><span class="sp"></span>
<button class="tgl" id="tgl" type="button">Toggle theme</button></div>
<main>
<p class="eyebrow">Run {esc(a.run_id)}{" · aborted before the end" if aborted else ""}</p>
<h1>Review {esc(contract)}</h1>
<dl class="dash">{dash}</dl>
<p class="hint"><code>{esc(vline)}</code></p>
<nav class="tabs" id="tabs">
<button type="button" class="ghost" data-tab="conv" aria-pressed="true">Thread · {n} turns</button>
<button type="button" class="ghost" data-tab="files">Files · {len(files)}</button>
<button type="button" class="ghost" data-tab="screens">Screens · {len(stab)}</button>
<button type="button" class="ghost" data-tab="judge">Judgment · {len(jtab)}</button>
</nav>
<section class="tab" id="conv">{"".join(conv)}</section>
<section class="tab" id="files">{"".join(ftab)}</section>
<section class="tab" id="screens">{"".join(stab)}</section>
<section class="tab" id="judge">
<p class="hint">Boxes are prefilled with the AI reading: touching nothing = agreement. Fix what is wrong, then copy the JSON and paste it in the conversation.</p>
{"".join(jtab)}
<p><button type="button" id="copy">Copy JSON</button> <span class="hint" id="cnt"></span></p>
<pre class="out" id="json"></pre>
</section>
</main></div>
<script>
document.getElementById("tgl").addEventListener("click", function () {{
  var r = document.documentElement, now = r.getAttribute("data-theme");
  if (!now) now = matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  r.setAttribute("data-theme", now === "dark" ? "light" : "dark");
}});
var btns = document.querySelectorAll("#tabs button");
function show(id) {{
  document.querySelectorAll("section.tab").forEach(function (s) {{ s.hidden = s.id !== id; }});
  btns.forEach(function (b) {{ b.setAttribute("aria-pressed", b.dataset.tab === id ? "true" : "false"); }});
}}
btns.forEach(function (b) {{ b.addEventListener("click", function () {{ show(b.dataset.tab); }}); }});
show("conv");
function collect() {{
  var out = {{run: {json.dumps(a.run_id)}, contract: {json.dumps(contract)}, cards: {{}}}}, changed = 0;
  document.querySelectorAll(".jc").forEach(function (f) {{
    var c = f.querySelector("input:checked"), v = c ? c.value : null, note = f.querySelector("textarea").value.trim();
    var ch = v !== (f.dataset.reading || null);
    if (ch || note) changed++;
    out.cards[f.dataset.id] = {{verdict: v, ai_reading: f.dataset.reading || null, corrected: ch, note: note}};
  }});
  document.getElementById("cnt").textContent = changed + " card(s) corrected or annotated";
  var s = JSON.stringify(out, null, 1);
  document.getElementById("json").textContent = s;
  return s;
}}
document.getElementById("judge").addEventListener("input", collect);
document.getElementById("copy").addEventListener("click", function () {{
  var s = collect();
  if (navigator.clipboard) navigator.clipboard.writeText(s).then(function () {{
    document.getElementById("cnt").textContent += " · copied";
  }});
}});
collect();
</script>
"""
    srcp = os.path.join(run, ".review-src.html"); outp = os.path.join(run, "review.html")
    open(srcp, "w", encoding="utf-8").write(src)
    build = os.path.join(DS, "artifact-build.mjs") if DS else ""
    if build and os.path.isfile(build):
        try:
            subprocess.run(["bun", build, "--standalone", srcp, outp], check=True)
        finally:
            os.remove(srcp)
    else:
        print("review: DS_DIR unset or without artifact-build.mjs: design-system styling off, plain HTML written", file=sys.stderr)
        os.replace(srcp, outp)
    print(outp)


if __name__ == "__main__":
    main()
