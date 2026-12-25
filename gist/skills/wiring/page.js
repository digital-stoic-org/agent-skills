// theme: the system's choice until the reader picks one, then remembered in this browser
{const r=document.documentElement,b=document.getElementById('tgl'),m=matchMedia('(prefers-color-scheme: dark)'),dark=()=>r.dataset.theme?r.dataset.theme==='dark':m.matches,say=()=>b.textContent=dark()?'☀️ Thème clair':'🌙 Thème sombre';
b.onclick=()=>{r.dataset.theme=dark()?'light':'dark';try{localStorage.setItem('wiring-theme',r.dataset.theme)}catch{}say()};m.onchange=say;say()}
const $=s=>document.querySelector(s),el=(t,x,c)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;if(c)e.className=c;return e};
const N=G.nodes,VIEWS={top:["Vue d'ensemble",!G.hasScreens?"Chaque case est un chantier, et chaque flèche résume les liens entre leurs fichiers. Clique sur un chantier, puis sur « Voir ses fichiers ».":"Chaque case est un espace du site. À gauche, le dossier où on le modifie et le script qui le publie. Clique sur un espace, puis sur « Voir ses écrans », pour ouvrir son parcours."],
scr:["Écrans et parcours","Chaque case est un écran. Une flèche veut dire qu'un lien ou un bouton mène à l'écran suivant ; en tirets, un retour en arrière. Les liens de menu partent d'une seule case « toutes les pages »."],
pub:[Object.values(G.nodes).some(n=>n.kind==="skill")?"Scripts et commandes":"Scripts et publication","De gauche à droite : ce que les scripts lisent, les scripts, puis ce qu'ils écrivent ou mettent en ligne. Un numéro donne l'ordre de lancement ; un trait en pointillé fin est déclaré dans les réglages, pas prouvé par le code."],
code:["Fichiers chargés","Quels fichiers les pages et le code de chaque espace chargent. Le signe ⧉ marque un fichier qui existe en plusieurs copies identiques."]};
const ORP={files:['Fichiers sans aucun lien',"Le script n'a trouvé aucun lien vers ces fichiers, ni depuis eux."],screens:['Écrans où rien ne mène',"Aucun lien ni bouton trouvé vers ces écrans."],scripts:["Scripts que personne n'appelle","Aucun autre script, événement ou commande ne les lance. C'est souvent normal : ils se lancent à la main."],outputs:['Fichiers générés que personne ne lit',"Un script les écrit, aucun ne les relit. C'est souvent le résultat final."]};
const REL={'déclenche':'r-trig','mène à':'r-nav','appelle':'r-call','lit':'r-read','écrit':'r-write','renvoie à':'r-link','mentionne':'r-ment'},RL={'déclenche':'déclenche','mène à':'mène à','appelle':'appelle','lit':'est lu par','écrit':'écrit','renvoie à':'renvoie à','mentionne':'mentionne'};
const KIND={src:"source : c'est ici qu'on modifie",gen:"généré : un script l'écrit, ne pas modifier à la main",script:'script ou code',ext:'service en ligne',page:'écran',menu:'groupe de pages',space:G.hasScreens?'espace du site':'chantier',event:'événement de Claude Code',skill:'commande tapée ou lancée dans Claude Code'};
const GIT={ok:'commité',mod:'modifié, pas encore commité',new:'jamais ajouté à git',out:'hors git (généré, ignoré ou hors du dépôt)'};
const GF={'':'Tous',ok:'Commité',no:'Pas commité',out:'Hors git'};
for(const v of['scr','code'])if(!G.edges.some(e=>e.view===v))delete VIEWS[v];
if(VIEWS.pub&&G.edges.some(e=>e.rel==='renvoie à'||e.rel==='mentionne'))VIEWS.pub=['Scripts et documents',VIEWS.pub[1]+" « renvoie à » est un lien écrit dans un document ; en pointillé, « mentionne » est un chemin cité entre accents graves."];
const lab=n=>n.label.replace(/\\n/g,' ');
let st={v:'top',g:'',git:'',off:[],f:null,chain:false,t:false},sel=null,viz=null,idx={},ms=0;
const flow=e=>e.rel==='lit'?[e.b,e.a]:[e.a,e.b];                      // a read is drawn along the data flow
G.edges.forEach((e,i)=>e.i=i);const IDS={};Object.keys(N).forEach((k,i)=>{IDS[k]='n'+i;idx['n'+i]=k});
const VE={};for(const v in VIEWS)VE[v]=G.edges.filter(e=>e.view===v);
const inView=v=>{const s=new Set();VE[v].forEach(e=>{s.add(e.a);s.add(e.b)});for(const k in N)if((v==='scr'&&N[k].kind==='page')||(v==='top'&&N[k].kind==='space'))s.add(k);return s};
const VN={};for(const v in VIEWS)VN[v]=inView(v);
for(const k in N)if(N[k].unres&&VIEWS[N[k].unv])VN[N[k].unv].add(k);
const unres=n=>n.unres.length+(n.unres.length>1?' liens non résolus':' lien non résolu');
const adj={};VE.pub.forEach(e=>[[e.a,e.b],[e.b,e.a]].forEach(([x,y])=>{if(N[y].kind==='script'&&N[y].group)(adj[x]??=new Set()).add(N[y].group)}));
const groupsOf=(k,v)=>v==='pub'?(N[k].kind==='script'?[N[k].group]:[...(adj[k]||[N[k].group])]):v==='code'?[N[k].cg]:[N[k].group];
const gitOk=(k,f)=>!f||(f==='no'?['mod','new'].includes(N[k].git):N[k].git===f);
const hasT=v=>[...(VN[v]||[])].some(k=>N[k].test);
function subset(){const showT=st.t||(st.f&&N[st.f].test)||(st.g&&[...VN[st.v]].filter(k=>groupsOf(k,st.v).includes(st.g)&&N[k].kind==='script').every(k=>N[k].test)),okT=k=>showT||!N[k].test;
 const all=VE[st.v].filter(e=>!st.off.includes(e.rel)&&okT(e.a)&&okT(e.b));let ns=new Set([...VN[st.v]].filter(okT)),es=all,ctx=new Set();
 if(!showT){const l=new Set(all.flatMap(e=>[e.a,e.b]));ns=new Set([...ns].filter(k=>l.has(k)||['page','space'].includes(N[k].kind)||N[k].unres))}
 if(st.f&&ns.has(st.f)){const keep=new Set([st.f]),ke=new Set();
  for(const d of [0,1]){let q=[st.f];const seen=new Set(q);while(q.length){const nx=[];for(const e of all){const p=flow(e);if(q.includes(p[d])){ke.add(e);const o=p[1-d];keep.add(o);if(!seen.has(o)){seen.add(o);nx.push(o)}}}q=st.chain?nx:[]}}
  return{ns:keep,es:[...ke],ctx}}
 if(st.g||st.git){const m=new Set([...ns].filter(k=>(!st.g||groupsOf(k,st.v).includes(st.g))&&gitOk(k,st.git)));es=all.filter(e=>m.has(e.a)||m.has(e.b));ns=new Set(m);es.forEach(e=>[e.a,e.b].forEach(k=>{if(!m.has(k)){ns.add(k);ctx.add(k)}}))}
 if(st.off.length){const l=new Set(es.flatMap(e=>[e.a,e.b]));ns=new Set([...ns].filter(k=>l.has(k)))}
 return{ns,es,ctx}}
const q=s=>'"'+s.replace(/"/g,'\\"')+'"';
function dot({ns,es,ctx}){const v=st.v,tb=v==='scr'&&!(st.f&&!st.chain),o=['digraph{',`rankdir=${tb?'TB':'LR'};nodesep=${v==='pub'||v==='code'?.16:.25};ranksep=${tb?.4:.6};node[fontname="Helvetica",fontsize=12,margin="0.12,0.07",height=0.3];edge[fontname="Helvetica",fontsize=11,arrowsize=0.7];`];
 const nd=k=>{const n=N[k],mk=(n.copy?' ⧉':'')+(n.git==='mod'?' ✎':n.git==='new'?' ✚':'')+(n.unres?'\\n'+unres(n):'');return`${IDS[k]}[id="${IDS[k]}",class="k-${n.kind} g-${n.git}${ctx.has(k)?' ctx':''}",shape=${n.kind==='ext'||n.kind==='event'?'ellipse':'box'},label=${q(n.label+mk)}];`};
 const skip=new Set();
 if(v==='scr'){const gs=[...new Set([...ns].map(k=>N[k].group))];Object.keys(G.spaces).filter(s=>gs.includes(s)).forEach((s,i)=>o.push(`subgraph cluster_${i}{label=${q(G.spaces[s])};fontname="Helvetica";fontsize=14;margin=14;`+[...ns].filter(k=>N[k].group===s).map(nd).join('')+'}'));
  if(tb)for(const m of ns)if(N[m].kind==='menu'){const src=new Set(es.map(e=>e.a)),t=es.filter(e=>e.a===m&&N[e.b].group===N[m].group).map(e=>e.b).sort((a,b)=>src.has(a)-src.has(b));for(let c=0;c<t.length;c+=4){const col=t.slice(c,c+4);col.slice(1).forEach((x,i)=>{skip.add(m+'|'+x);o.push(`${IDS[col[i]]}->${IDS[x]}[style=invis,weight=5];`)})}}}
 else ns.forEach(k=>o.push(nd(k)));
 for(const e of es){const[a,b]=flow(e),x=[];if(e.step||e.guessed)x.push(`label=" ${[e.step,e.guessed?'deviné':''].filter(Boolean).join(' ')} "`);if(tb&&(e.back||skip.has(a+'|'+b)||(N[a].kind==='menu'&&N[a].group!==N[b].group)))x.push('constraint=false');
  o.push(`${IDS[a]}->${IDS[b]}[id="e${e.i}",class="${REL[e.rel]}${e.back?' back':''}${e.declared?' decl':''}${e.guessed?' guess':''}"${x.length?','+x.join(','):''}];`)}
 return o.join('\n')+'}'}
function orphans(){const box=$('#orph'),only=$('#chk').checked,gl={ok:'commité',mod:'modifié',new:'jamais ajouté',out:'hors git'},c=G.count;
 const p=el('p',`Fichiers lus : ${c.read}. Avec leur case : ${c.box}. Rangés dans la case d'un dossier : ${c.folder}. Sans aucun lien : ${c.loose}. En plus, écartés par les réglages : ${c.excluded}${c.outside?` ; hors des dossiers lus : ${c.outside}`:''}.`);box.replaceChildren(p);
 for(const k in ORP){const all=G.orphans[k].filter(r=>!st.git||(st.git==='no'?['mod','new'].includes(r.git):r.git===st.git));if(!all.length&&k==='screens'&&!G.hasScreens)continue;const n=all.filter(r=>r.check).length,rows=only?all.filter(r=>r.check):all;
  const d=el('details');d.open=n>0&&n<30;d.append(el('summary',`${ORP[k][0]} : ${all.length}, dont ${n} à vérifier`),el('p',ORP[k][1]));
  if(rows.length){const w=el('div',null,'tw'),t=el('table'),h=el('tr');['Élément','À vérifier','Raison probable','Git'].forEach(x=>h.append(el('th',x)));const th=el('thead'),tb=el('tbody');th.append(h);t.append(th,tb);
   for(const r of rows){const tr=el('tr'),a=el('td'),v=r.id&&['scr','pub','code'].find(x=>VIEWS[x]&&VN[x].has(r.id));
    if(v){const b=el('button',lab(N[r.id])+(v==='scr'?' · '+G.spaces[N[r.id].group]:''),'ghost');b.type='button';b.title='Voir dans la carte';b.onclick=()=>go({v,f:r.id,chain:false,g:'',git:'',off:[]});a.append(b)}
    if(r.p)a.append(file(r.p));const y=el('td',r.why);r.cited.forEach(q=>y.append(file(q)));
    tr.append(a,el('td',r.check?'⚠️ oui':'non'),y,el('td',gl[r.git]||''));tb.append(tr)}w.append(t);d.append(w)}
  box.append(d)}}
function draw(){const o=st.v==='orp';$('#orph').hidden=!o;$('#cv').hidden=$('#state').hidden=$('#key').hidden=o;if(o){unsel();orphans();location.replace('#'+encodeURIComponent(JSON.stringify(st)));return}
 if(!viz)return;const t=performance.now(),s=subset(),cv=$('#cv');sel=null;$('#side').hidden=true;
 if(!s.ns.size){cv.replaceChildren(el('p','Rien ne correspond à ces filtres dans cet onglet.'))}
 else{let h=viz.renderString(dot(s),{format:'svg'});h=h.slice(h.indexOf('<svg')).replace(/<title>[^]*?<\/title>/g,'').replace(/<!--[^]*?-->\n?/g,'').replace(/ (fill|stroke|font-family|font-size)="[^"]*"/g,'').replace(/<polygon points="[^"]*"\/>/,'');cv.innerHTML=h;
  const g=cv.firstElementChild,w=parseFloat(g.getAttribute('width'))*4/3,room=cv.clientWidth-28;g.removeAttribute('height');g.setAttribute('width',Math.round($('#fit').checked?Math.min(w,room):w<=room?w:Math.max(room,w*.8)));
  cv.querySelectorAll('.node').forEach(n=>{const k=idx[n.id];n.tabIndex=0;n.setAttribute('role','button');n.setAttribute('aria-label',lab(N[k]));n.onclick=()=>sel===k?unsel():pick(k);n.ondblclick=()=>go({f:k,g:'',git:''});n.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();n.onclick()}}})}
 ms=Math.round(performance.now()-t);bar(s);location.replace('#'+encodeURIComponent(JSON.stringify(st)))}
function bar(s){const b=$('#state'),n=s.ns.size-s.ctx.size;b.replaceChildren();
 if(st.f){b.append(el('span','Isolé : '),el('b',lab(N[st.f])));const l=el('label'),c=el('input');c.type='checkbox';c.checked=st.chain;c.onchange=()=>go({chain:c.checked});l.append(c,' toute la chaîne');b.append(l)}
 b.append(el('span',`${n} case${n>1?'s':''} sur ${VN[st.v].size}${s.ctx.size?`, plus ${s.ctx.size} voisine${s.ctx.size>1?'s':''} en gris`:''} · ${s.es.length} lien${s.es.length>1?'s':''} · dessiné en ${ms} ms${hasT(st.v)&&!st.t&&![...s.ns].some(k=>N[k].test)?' · tests masqués':''}`));
 if(st.f||st.g||st.git||st.off.length){const x=el('button','Tout réafficher','ghost');x.type='button';x.onclick=()=>go({f:null,g:'',git:'',off:[]});b.append(x)}}
function unsel(){sel=null;$('#side').hidden=true;document.querySelectorAll('#cv .on,#cv .me').forEach(x=>x.classList.remove('on','me'));$('#cv svg')?.classList.remove('sel')}
const file=p=>{const m=p.match(/^([^\/\s:][^:]*\/[^:]+?)(?::\d+)?$/);if(!m)return el('span',p,'pf');const a=el('a',p,'pf');a.href=BASE+m[1].split('/').map(encodeURIComponent).join('/');a.target='_blank';return a};
const IN={'renvoie à':'Cité en lien par','mentionne':'Mentionné par','déclenche':'Déclenché par','mène à':'On y arrive depuis','appelle':'Appelé par','lit':'Lu par','écrit':'Écrit par'},OUT={'renvoie à':'Renvoie à','mentionne':'Mentionne','déclenche':'Déclenche','mène à':'Mène à','appelle':'Appelle','lit':'Lit','écrit':'Écrit'};
function pick(k){unsel();sel=k;const n=N[k],es=VE[st.v].filter(e=>(e.a===k||e.b===k)&&(st.t||n.test||!N[e.a].test&&!N[e.b].test)),svg=$('#cv svg');svg.classList.add('sel');document.getElementById(IDS[k])?.classList.add('me','on');
 es.forEach(e=>{document.getElementById('e'+e.i)?.classList.add('on');[e.a,e.b].forEach(x=>document.getElementById(IDS[x])?.classList.add('on'))});
 const out=[el('h2',lab(n)),el('p',KIND[n.kind]+(G.spaces[n.group]&&n.kind!=='space'?' · '+G.spaces[n.group]:G.zones[n.group]?' · '+G.zones[n.group]:''))],act=el('div',null,'act'),btn=(t,f)=>{const b=el('button',t);b.type='button';b.onclick=f;act.append(b)};
 if(n.git)out.push(el('p','Git : '+GIT[n.git]+(n.last&&n.git!=='new'?` · dernier commit ${n.last}`:'')));if(n.path)out.push(file(n.path));
 if(n.kind==='space'&&st.v==='top'&&!G.hasScreens)btn('Voir ses fichiers',()=>go({v:'pub',g:n.group,f:null}));
 if(n.kind==='space'&&st.v==='top'&&G.hasScreens)btn('Voir ses écrans',()=>go({v:'scr',g:n.group,f:null}));
 btn('Isoler',()=>go({f:k,chain:false,g:'',git:''}));btn('Isoler la chaîne',()=>go({f:k,chain:true,g:'',git:''}));out.push(act);
 for(const v in VIEWS)if(v!==st.v&&v!=='top'&&VN[v].has(k))btn('Voir dans « '+VIEWS[v][0]+' »',()=>go({v,f:k,chain:false,g:'',git:'',off:[]}));
 if(n.unres){out.push(el('h3',unres(n)),el('p',"Cible introuvable, ambiguë ou connue seulement à l'exécution : aucun lien n'est dessiné."));n.unres.forEach(p=>out.push(file(p)))}
 if(n.copy){out.push(el('h3','⧉ Copies identiques'));n.copy.forEach(p=>out.push(file(p)))}
 for(const[T,a,b]of[[IN,'b','a'],[OUT,'a','b']])for(const r in T){const l=es.filter(e=>e.rel===r&&e[a]===k);if(!l.length)continue;out.push(el('h3',T[r]));const u=el('ul');for(const e of l){const li=el('li',lab(N[e[b]])+(e.n>1?` (${e.n} fois)`:'')+(e.guessed?' (deviné)':''));li.append(file(e.proof));u.append(li)}out.push(u)}
 const x=el('button','Fermer','ghost');x.type='button';x.onclick=unsel;out.push(x);$('#side').replaceChildren(...out);$('#side').hidden=false}
function go(p){const v0=st.v;st={...st,...p};if(st.v!==v0){if(!('g'in p))st.g='';if(!('f'in p))st.f=null;st.off=p.off||[]}ui();draw()}
function ui(){document.querySelectorAll('[role=tab]').forEach(t=>t.setAttribute('aria-selected',t.dataset.v===st.v));const o=st.v==='orp';$('#chk').parentElement.hidden=!o;$('#fit').parentElement.hidden=o;$('#tst').parentElement.hidden=o||!hasT(st.v);$('#tst').checked=st.t;
 if(o){$('#intro').textContent="Sans lien ne veut pas dire inutile : chaque ligne donne la raison probable. Commence par les lignes « à vérifier ».";$('#g').parentElement.hidden=true;$('#rels').replaceChildren();$('#git').replaceChildren(...Object.keys(GF).map(k=>new Option(GF[k],k)));$('#git').value=st.git;$('#git').parentElement.hidden=false;return}
 $('#intro').textContent=VIEWS[st.v][1];
 const gs=G.groups[st.v],s=$('#g');s.parentElement.hidden=!gs.length;s.replaceChildren(new Option('Tous',''),...gs.map(([i,l])=>new Option(l,i)));s.value=st.g;$('#gl').textContent=st.v==='pub'?'Chantier':'Espace';
 const c={};VN[st.v].forEach(k=>{const x=N[k].git;if(x)c[x==='mod'||x==='new'?'no':x]=(c[x==='mod'||x==='new'?'no':x]||0)+1});
 $('#git').replaceChildren(...Object.keys(GF).map(k=>new Option(GF[k]+(k?` (${c[k]||0})`:''),k)));$('#git').value=st.git;$('#git').parentElement.hidden=!Object.keys(c).length;
 $('#rels').replaceChildren(...Object.keys(REL).filter(r=>VE[st.v].some(e=>e.rel===r)).map(r=>{const l=el('label',null,REL[r]),i=el('input');i.type='checkbox';i.checked=!st.off.includes(r);i.onchange=()=>go({off:i.checked?st.off.filter(x=>x!==r):[...st.off,r]});const t=el('span',RL[r]);t.style.color='var(--fg)';l.append(i,el('i'),t);return l}))}
$('#tabs').append(...Object.entries(VIEWS).map(([v,[t]])=>{const b=el('button',t,'ghost');b.type='button';b.setAttribute('role','tab');b.dataset.v=v;b.onclick=()=>go({v});return b}));
{const b=el('button',`Sans lien (${Object.values(G.orphans).flat().filter(r=>r.check).length} à vérifier)`,'ghost');b.type='button';b.setAttribute('role','tab');b.dataset.v='orp';b.onclick=()=>go({v:'orp'});$('#tabs').append(b)}
$('#chk').onchange=draw;$('#tst').onchange=e=>go({t:e.target.checked});
$('#g').onchange=e=>go({g:e.target.value,f:null});$('#git').onchange=e=>go({git:e.target.value,f:null});$('#fit').onchange=draw;
$('#s').oninput=e=>{const t=e.target.value.trim().toLowerCase(),r=$('#found');r.replaceChildren();if(t.length<2)return;const hit=[];for(const v of['scr','pub','code'])for(const k of VN[v]||[])if((lab(N[k])+' '+N[k].path).toLowerCase().includes(t))hit.push([v,k]);
 hit.sort((a,b)=>lab(N[b[1]]).toLowerCase().includes(t)-lab(N[a[1]]).toLowerCase().includes(t));
 hit.slice(0,14).forEach(([v,k])=>{const b=el('button',lab(N[k])+' · '+(G.spaces[N[k].cg||N[k].group]||G.zones[N[k].group]||VIEWS[v][0]),'ghost');b.type='button';b.onclick=()=>{r.replaceChildren();e.target.value='';go({v,f:k,chain:false,g:'',git:'',off:[]})};r.append(b)});
 r.append(el('span',hit.length?hit.length>14?`${hit.length-14} autres, précise le nom.`:'':'Aucun élément de ce nom.'))};
addEventListener('keydown',e=>{if(e.key==='Escape')unsel()});
const load=()=>{try{const h=JSON.parse(decodeURIComponent(location.hash.slice(1)));if((VIEWS[h.v]||h.v==='orp')&&(!h.f||N[h.f]))st={...st,...h}}catch{}};
Viz.instance().then(v=>{viz=v;load();ui();draw()});
