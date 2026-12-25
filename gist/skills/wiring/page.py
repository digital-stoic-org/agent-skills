#!/usr/bin/env python3
"""wiring: <out>/graph.json -> <out>/index.html, one self-contained page. Graphviz runs in the browser, so every filter redraws. No LLM.
Usage: page.py <repo root> <settings.json> <out dir>      (normally started by wiring.py)"""
import datetime, json, os, re, subprocess, sys, time
from html import escape
D = os.path.dirname(os.path.abspath(__file__)); ROOT, SET, O = map(os.path.realpath, sys.argv[1:4]); G = json.load(open(O + '/graph.json')); N, E = G['nodes'], G['edges']
L = lambda i: N[i]['label'].split('\\n')[0]
F = []
sp = [i for i in N if N[i]['kind'] == 'space']; inc = {e['b'] for e in E if e['view'] == 'top' and e['rel'] == 'mène à'}; out = {e['a'] for e in E if e['view'] == 'top' and e['rel'] == 'mène à'}
alone = [L(i) for i in sp if not any(i in (e['a'], e['b']) and (e['rel'] == 'mène à' or not G['spaces']) for e in E if e['view'] == 'top')]
if alone: F.append("Le script n'a trouvé aucun lien entre les autres espaces ou chantiers et : " + ', '.join(alone) + '.')
c = {}
for x in G['copies']: c.setdefault(x['name'], []).append(x['n'])
if c: F.append(f"{len(c)} fichiers chargés par les pages existent en plusieurs copies identiques : {', '.join(c)}. Une modification est à refaire dans chaque copie.")
new = [n for n in N.values() if n['git'] in ('new', 'mod')]
F.append(f"{len(new)} fichier{'s' if len(new) > 1 else ''} de la carte n{'e sont' if len(new) > 1 else 'e est'} pas commité{'s' if len(new) > 1 else ''} : {', '.join(L(n['id']) for n in new)}." if new else 'Tous les fichiers suivis par git sont commités.')
T_ = lambda i: '/tests/' in N[i]['path'] or '/test/' in N[i]['path']
to = {}
for e in E:
    if e['view'] != 'top': to.setdefault(e['b'], []).append(e['a']); to.setdefault(e['a'], []).append(e['b']) if e['rel'] == 'écrit' else None
only = [i for i, l in to.items() if i.startswith('f:') and not T_(i) and all(T_(x) for x in l) and not any(e['a'] == i for e in E) and re.search(r'\.\w+$', N[i]['path']) and not i.endswith('.json')]
if only: F.append('Fichiers que seuls les tests lisent ou lancent, d’après le script : ' + ', '.join(L(i) for i in only) + '.')
ur = [(L(i), len(n['unres'])) for i, n in N.items() if n.get('unres')]
if ur: F.append(f"Liens non résolus (cible introuvable, ambiguë ou connue seulement à l'exécution ; rien n'est dessiné) : " + ', '.join(f'{a} ({n})' for a, n in ur) + '.')
if any(e.get('guessed') for e in E): F.append("Un trait en tirets marqué « deviné » est déduit d'une constante ou d'une variable du même fichier : à vérifier avant de s'y fier.")
S = json.load(open(SET, encoding='utf-8'))
drawn = 'Cette carte dessine les liens entre tous les fichiers lus dans : ' + ', '.join('tout le dépôt' if r in ('.', './') else r for r in S['roots']) + '. La page est écrite dans ' + os.path.relpath(O, ROOT) + ' ; ce dossier est la destination, pas ce qui est dessiné.'
dec = [e for e in E if e.get('declared')]
if dec: F.append(f"{len(dec)} lien est déclaré dans les réglages, car le code seul ne le prouve pas : " + ', '.join(f"{L(e['a'])} {e['rel']} {L(e['b'])}" for e in dec) + '.')
chk = {k: sum(r['check'] for r in v) for k, v in G['orphans'].items()}
pl = lambda n, a, b: f'{n} {a if n < 2 else b}'
F.append(f"À vérifier parmi les éléments sans lien : {pl(chk['files'], 'fichier', 'fichiers')}, {pl(chk['screens'], 'écran', 'écrans')}, {pl(chk['scripts'], 'script', 'scripts')} et {pl(chk['outputs'], 'fichier généré', 'fichiers générés')}. Le détail est dans l'onglet « Sans lien ».")
key = '<span><b style="border-color:var(--ok);background:var(--ok-weak)"></b>commande de Claude Code</span><span><b style="border-color:var(--warn);background:var(--warn-weak);border-radius:1rem"></b>événement</span>' if any(n['kind'] in ('skill', 'event') for n in N.values()) else ''
limits = ["Le script lit le code sans l'exécuter. Un lien construit pendant l'exécution peut donc manquer."] + (["Le site WeWeb est lu dans sa dernière version publiée en local, pas dans l'éditeur.", "Les fichiers d'accès du site ne sont jamais ouverts ; seul leur nom peut apparaître."] if 'weweb' in G['types'] else []) + ['Les fichiers secrets ne sont jamais ouverts.', '« Hors git » regroupe les fichiers ignorés et ceux qui sont hors du dépôt.', '« Sans lien » veut dire que le script n’a rien trouvé, pas que le fichier est inutile.']
href = lambda q: escape(os.path.relpath(q if q.startswith('/') else ROOT + '/' + q, O))
warn = ('<details class="warnbox"' + (' open' if any(w['kind'] != 'new' for w in G['warnings']) else '') + f"><summary>⚠️ Carte incomplète : {len(G['warnings'])} point{'s' if len(G['warnings']) > 1 else ''} à connaître</summary><ul>" + ''.join(f"<li>{escape(w['text'])} " + ' '.join(f'<a class="pf" href="{href(x)}">{escape(x)}</a>' for x in w['files']) + '</li>' for w in G['warnings']) + '</ul></details>\n') if G['warnings'] else ''
now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')
src = f'''<!-- @title: {escape(G['title'])} --><!-- @body: mode-outil -->
<style>
/* @font: ebgaramond-400 */ /* @font: ebgaramond-400i */ /* @font: hanken-400 */ /* @font: hanken-600 */ /* @font: jetbrains-400 */
/* @base */
{open(D + '/page.css').read()}</style>
<script>try{{const t=localStorage.getItem('wiring-theme');if(t==='dark'||t==='light')document.documentElement.dataset.theme=t}}catch{{}}</script>
<div class="page mode-outil"><div class="head"><h1>{escape(G['title'])}</h1><button class="tgl" id="tgl" type="button"></button></div><p>{escape(drawn)}</p><p id="intro"></p>
<div class="tabs" role="tablist" id="tabs"></div>
<div class="tools"><label>Chercher <input type="search" id="s" placeholder="un écran, un script, un fichier" autocomplete="off"></label><label><span id="gl">Espace</span> <select id="g"></select></label><label>Git <select id="git"></select></label><span class="tools" id="rels" style="margin:0"></span><label><input type="checkbox" id="fit"> tout dans la largeur</label><label><input type="checkbox" id="tst"> avec les tests</label><label><input type="checkbox" id="chk" checked> seulement « à vérifier »</label></div>
<div class="found" id="found"></div><div class="state" id="state" aria-live="polite"></div>
{warn}<div class="cv" id="cv"><p>Dessin en cours…</p></div>
<div class="orph" id="orph" hidden></div>
<div class="key" id="key"><span><b></b>source, à modifier ici</span><span><b class="g"></b>généré, ne pas modifier</span><span><b class="s"></b>script ou groupe de pages</span><span><b class="w"></b>pas commité (✎ modifié, ✚ jamais ajouté)</span><span>⧉ plusieurs copies</span>{key}</div>
<aside class="side" id="side" hidden></aside>
<h2>Ce que le script a remarqué</h2><ul class="find">{''.join(f'<li>{escape(x)}</li>' for x in F)}</ul>
<h2>Limites</h2><ul class="find">{''.join(f'<li>{escape(x)}</li>' for x in limits)}</ul>
<p>Les liens viennent du code, lu par un script sans LLM en {str(round(G['times']['total'], 1)).replace('.', ',')} s ; les noms et le choix des dossiers viennent des <a href="{href(SET)}">réglages</a>. La même carte existe en texte, une ligne par lien, pour un LLM : <a href="links.tsv">links.tsv</a>. Générée le {now}.</p></div>
<script>/*VIZ*/</script>
<script>const BASE={json.dumps(os.path.relpath(ROOT, O) + '/')};const G={json.dumps({**{k: G[k] for k in ('nodes', 'edges', 'groups', 'spaces', 'zones', 'orphans', 'count')}, 'hasScreens': not G['zones_first']}, ensure_ascii=False).replace('</', '<' + chr(92) + '/')};
{open(D + '/page.js').read()}</script>'''
open(O + '/map.src.html', 'w').write(src)
subprocess.run(['bun', os.path.join(D, '../design-system/artifact-build.mjs'), '--standalone', O + '/map.src.html', O + '/index.html'], check=True, stdout=subprocess.DEVNULL)
h = open(O + '/index.html').read(); h = h.replace('/*VIZ*/', open(D + '/vendor/viz-global.js').read().replace('</script', '<\\/script'), 1); open(O + '/index.html', 'w').write(h); os.remove(O + '/map.src.html')
for f in ('index.html', 'links.tsv'): os.chmod(O + '/' + f, 0o644)
print('\n'.join(F))
