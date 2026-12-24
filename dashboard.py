"""Professional live dashboard: true 3D neural network (Three.js),
live thinking stream, senses feed with sources, episodic recall."""

def dashboard_html(app_name, tagline):
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{app_name} · Live Mind</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<style>
:root{{--bg:#f7f6f3;--panel:#ffffff;--panel2:#f1efe9;--line:#e3e0d8;
--text:#1c2b33;--muted:#687782;--accent:#14532d;--navy:#173a5e;--amber:#b45309}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);
font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
-webkit-font-smoothing:antialiased}}
header{{display:flex;align-items:center;gap:14px;padding:16px 28px;
border-bottom:1px solid var(--line);background:#fff;position:sticky;top:0;z-index:5}}
.logo{{width:40px;height:40px;border-radius:10px;display:grid;place-items:center;
background:var(--navy);font-weight:700;color:#fff;font-size:19px;letter-spacing:.02em}}
header h1{{font-size:20px;margin:0;font-weight:700;letter-spacing:-.01em}}
header .sub{{color:var(--muted);font-size:13px;margin-top:1px}}
.live{{margin-left:auto;display:flex;align-items:center;gap:8px;color:var(--muted);
font-size:13px;background:var(--panel2);border:1px solid var(--line);
border-radius:999px;padding:7px 14px}}
.dot{{width:8px;height:8px;border-radius:50%;background:#15803d}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));
gap:14px;padding:22px 28px 0;max-width:1440px;margin:0 auto}}
.stat{{background:var(--panel);border:1px solid var(--line);border-radius:14px;
padding:16px 18px;box-shadow:0 1px 2px rgba(28,43,51,.04)}}
.stat b{{font-size:27px;display:block;font-weight:700;letter-spacing:-.02em}}
.stat span{{color:var(--muted);font-size:13px}}
.layout{{display:grid;grid-template-columns:minmax(0,1fr) 390px;gap:16px;
padding:16px 28px 30px;max-width:1440px;margin:0 auto}}
@media(max-width:1050px){{.layout{{grid-template-columns:1fr}}}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:16px;
padding:20px 22px;margin-bottom:16px;box-shadow:0 1px 2px rgba(28,43,51,.04)}}
.panel h2{{font-size:13px;letter-spacing:.07em;text-transform:uppercase;
color:var(--muted);margin:0 0 14px;font-weight:600}}
#scene{{width:100%;height:580px;border-radius:12px;overflow:hidden;position:relative;
background:#fbfaf7;border:1px solid var(--line)}}
#tooltip{{position:absolute;pointer-events:none;background:#fff;
border:1px solid var(--line);border-radius:9px;padding:8px 12px;font-size:13px;
display:none;z-index:3;box-shadow:0 6px 18px rgba(28,43,51,.12)}}
.hint{{color:var(--muted);font-size:13px;margin-top:10px}}
button{{background:var(--navy);color:#fff;border:0;border-radius:9px;padding:10px 16px;
font-size:14px;font-weight:600;cursor:pointer;margin:0 6px 8px 0}}
button:hover{{background:#102c47}} button.ghost{{background:#fff;
border:1px solid var(--line);color:var(--text)}}
button.ghost:hover{{border-color:#c9c4b8}}
input{{background:#fff;border:1px solid var(--line);color:var(--text);
border-radius:9px;padding:10px 13px;font-size:14px;width:62%}}
input:focus{{outline:2px solid #bcd3e8;border-color:var(--navy)}}
.chain{{font-size:17px;line-height:1.55;color:var(--navy);font-weight:600}}
.meta{{color:var(--muted);font-size:13px;margin-top:5px;line-height:1.55}}
.item{{border-top:1px solid var(--line);padding:11px 0;font-size:14px;line-height:1.55}}
.item:first-of-type{{border-top:0}}
.src{{display:inline-block;font-size:11px;font-weight:600;letter-spacing:.04em;
text-transform:uppercase;color:var(--navy);background:#e8eef4;
border-radius:6px;padding:2px 8px;margin-right:8px}}
.bar{{height:8px;background:#eceae3;border-radius:6px;overflow:hidden;margin:4px 0 10px}}
.bar i{{display:block;height:100%;background:var(--navy)}}
.tag{{display:inline-block;background:var(--panel2);border:1px solid var(--line);
border-radius:999px;padding:4px 12px;margin:3px;font-size:13px;cursor:pointer}}
.tag:hover{{border-color:var(--navy);color:var(--navy)}}
.answer{{background:#f0f6f1;border:1px solid #cfe3d4;border-radius:12px;
padding:13px 15px;font-size:14.5px;line-height:1.65;margin-top:12px;display:none}}
.legend{{display:flex;flex-wrap:wrap;gap:14px;margin-top:12px;color:var(--muted);font-size:12.5px}}
.legend i{{width:10px;height:10px;border-radius:50%;display:inline-block;margin-right:6px}}
footer{{max-width:1440px;margin:0 auto;padding:0 28px 28px;color:var(--muted);font-size:13px}}
</style></head><body>
<header>
 <div class="logo">J</div>
 <div><h1>{app_name}</h1><div class="sub">{tagline}</div></div>
 <div class="live"><span class="dot"></span><span id="livetext">awake · thinking</span></div>
</header>
<div class="stats" id="stats"></div>
<div class="layout">
 <div>
  <div class="panel">
   <h2>Neural network · words and their links in 3D</h2>
   <div id="scene"><div id="tooltip"></div></div>
   <div class="hint">Drag to rotate · scroll to zoom · hover a word · click to inspect.
   Bigger node = thought about more. Lines = memory links. <span id=\"growth\"></span></div>
   <div class="legend" id="legend"></div>
   <div style="margin-top:12px">
    <input id="search" placeholder="Search a word it knows…">
    <button onclick="searchWord()">Find in network</button>
   </div>
  </div>
  <div class="panel">
   <h2>Ask its memory — “have you seen this? where?”</h2>
   <input id="recallq" placeholder="What do you remember seeing?" style="width:62%">
   <button onclick="askRecall()">Recall</button>
   <div class="answer" id="recallout"></div>
  </div>
  <div class="panel">
   <h2>What it is seeing · eyes and ears, with sources</h2>
   <div id="episodes">loading…</div>
  </div>
 </div>
 <div>
  <div class="panel">
   <h2>Thinking right now</h2>
   <div id="now">waking up…</div>
   <div style="margin-top:14px">
    <button onclick="act('/own-thought')">Think on your own</button>
    <button onclick="act('/imagine')">Imagine</button>
    <button class="ghost" onclick="act('/sense','POST')">Look at the world</button>
    <button class="ghost" onclick="act('/dream','POST')">Dream</button>
   </div>
   <div id="out"></div>
  </div>
  <div class="panel"><h2>Sentence dive · thinking in whole sentences</h2>
   <div id="dive">waking…</div></div>
  <div class="panel"><h2>Parallel streams · all at once</h2>
   <div id="processes">waking…</div></div>
  <div class="panel"><h2>Feelings</h2><div id="mood">…</div></div>
  <div class="panel"><h2>Word inspector</h2>
   <div id="detail" class="meta">Click any word in the 3D network to see its
   connections, when it was learned, when it was last used, and the thoughts it appeared in.</div>
  </div>
  <div class="panel"><h2>Recent thoughts</h2><div id="recent"></div></div>
 </div>
</div>
<footer>JagMind · a mind that thinks, sees, hears, feels and works in parallel. Owner examples are never seed content.</footer>
<script>
const COLORS={{life:0xb45309,tech:0x173a5e,mind:0x5b5ea6,feelings:0xa63d57,
education:0x2f6f4e,health:0x7a8b99,business:0x8a6d1f,art:0x9c6644,
world:0x33658a,nature:0x4c7a57,sport:0xb85c38,science:0x6d597a,
creator:0xa2672a,general:0x8a97a3,coined:0x14532d}};
const HEX={{life:'#b45309',tech:'#173a5e',mind:'#5b5ea6',feelings:'#a63d57',
education:'#2f6f4e',health:'#7a8b99',business:'#8a6d1f',art:'#9c6644',
world:'#33658a',nature:'#4c7a57',sport:'#b85c38',science:'#6d597a',
creator:'#a2672a',general:'#8a97a3',coined:'#14532d'}};
document.getElementById('legend').innerHTML=Object.keys(HEX).slice(0,10)
 .map(k=>`<span><i style="background:${{HEX[k]}}"></i>${{k}}</span>`).join('');
const fmt=ts=>ts?new Date(ts*1000).toLocaleString():'never';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
/* Owner key: open /dashboard?key=OWNER_KEY once; it moves to
   sessionStorage and out of the URL, then rides as a header on
   memory routes (/episodes, /recall) which 401 without it once
   OWNER_KEY is set on the server. */
const OWNER_KEY=(()=>{{try{{const q=new URLSearchParams(location.search).get('key');
 if(q){{sessionStorage.setItem('jagmind_owner_key',q);
  history.replaceState(null,'',location.pathname);}}
 return sessionStorage.getItem('jagmind_owner_key')||'';}}catch(e){{return '';}}}})();
const ofetch=u=>fetch(u,{{headers:OWNER_KEY?{{'x-owner-key':OWNER_KEY}}:{{}}}});

/* ---------- true 3D scene ---------- */
const box=document.getElementById('scene'), tip=document.getElementById('tooltip');
const scene=new THREE.Scene();
const camera=new THREE.PerspectiveCamera(58,box.clientWidth/600,0.1,2000);
camera.position.z=340;
const renderer=new THREE.WebGLRenderer({{antialias:true,alpha:true}});
renderer.setSize(box.clientWidth,600);renderer.setPixelRatio(devicePixelRatio);
box.appendChild(renderer.domElement);
scene.add(new THREE.AmbientLight(0xffffff,0.75));
const key=new THREE.PointLight(0xffffff,0.9);key.position.set(160,180,220);scene.add(key);
const group=new THREE.Group();scene.add(group);
let meshes={{}},edgeLines=[],selected=null,autoRotate=true;
let knownWords=new Set(),growthTarget=1,lastTotals=null;
function makeLabel(text){{
 const c=document.createElement('canvas');c.width=256;c.height=64;
 const g=c.getContext('2d');g.font='600 30px system-ui';g.textAlign='center';
 g.fillStyle='rgba(28,43,51,0.92)';g.fillText(text,128,40);
 const sp=new THREE.Sprite(new THREE.SpriteMaterial(
   {{map:new THREE.CanvasTexture(c),transparent:true,depthWrite:false}}));
 sp.scale.set(34,8.5,1);return sp;
}}
async function loadGraph(){{
 const lim=2500;
 const g=await (await fetch('/graph?limit='+lim)).json();
 const totalNodes=g.total_nodes||g.nodes.length, totalEdges=g.total_edges||g.edges.length;
 growthTarget=Math.min(1.9,1+Math.log10(1+totalNodes)*0.32+Math.log10(1+totalEdges)*0.2);
 const grew=lastTotals&&(totalNodes>lastTotals[0]||totalEdges>lastTotals[1]);
 lastTotals=[totalNodes,totalEdges];
 document.getElementById('growth').textContent=` Mind size: ${{totalNodes}} words · ${{totalEdges}} links — the network grows as it learns.`;
 while(group.children.length)group.remove(group.children[0]);
 meshes={{}};edgeLines=[];
 const R=330,pos={{}};
 window._fitZ=R*growthTarget*2.55;
 g.nodes.forEach((n,i)=>{{
   const t=Math.acos(1-2*(i+0.5)/g.nodes.length),p=Math.PI*(1+Math.sqrt(5))*i;
   pos[n.name]=new THREE.Vector3(R*Math.sin(t)*Math.cos(p),
                                 R*Math.cos(t),R*Math.sin(t)*Math.sin(p));
 }});
 /* gentle force relaxation so linked words pull together */
 for(let k=0;k<10;k++){{
   for(const e of g.edges){{
     const a=pos[e.a],b=pos[e.b];if(!a||!b)continue;
     const d=b.clone().sub(a),dist=Math.max(d.length(),1);
     const f=(dist-46)*0.002*Math.min(e.weight,3);
     a.add(d.multiplyScalar(f/dist));b.sub(d.multiplyScalar(f/dist));
   }}
 }}
 const pts=[];for(const e of g.edges){{if(pos[e.a]&&pos[e.b])pts.push(pos[e.a],pos[e.b]);}}
 const seg=new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts),
   new THREE.LineBasicMaterial({{color:0xb9c2c9,transparent:true,opacity:0.28}}));
 group.add(seg);edgeLines=[seg];
 const pgeo=new THREE.BufferGeometry();
 const parr=new Float32Array(g.nodes.length*3),carr=new Float32Array(g.nodes.length*3);
 const col=new THREE.Color();
 g.nodes.forEach((n,i)=>{{const p=pos[n.name];
   parr.set([p.x,p.y,p.z],i*3);
   col.set(COLORS[n.field]||COLORS.general);carr.set([col.r,col.g,col.b],i*3);}});
 pgeo.setAttribute('position',new THREE.BufferAttribute(parr,3));
 pgeo.setAttribute('color',new THREE.BufferAttribute(carr,3));
 const ptsMesh=new THREE.Points(pgeo,new THREE.PointsMaterial(
   {{size:7,vertexColors:true,sizeAttenuation:true,transparent:true,opacity:0.95}}));
 ptsMesh.userData.nodes=g.nodes;group.add(ptsMesh);meshes={{_points:ptsMesh}};
 const labelled=[...g.nodes].sort((a,b)=>(b.connections+b.visits)-(a.connections+a.visits)).slice(0,70);
 for(const n of labelled){{const label=makeLabel(n.name);
   label.position.copy(pos[n.name]);label.position.y+=9;group.add(label);}}
 knownWords=new Set(g.nodes.map(n=>n.name));
 if(selected)highlight(selected);
}}
function highlight(name){{selected=name;}}
let drag=null;
renderer.domElement.addEventListener('pointerdown',e=>{{
 drag={{x:e.clientX,y:e.clientY,moved:false}};autoRotate=false;}});
addEventListener('pointermove',e=>{{
 if(drag){{
   const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
   if(Math.abs(dx)+Math.abs(dy)>3)drag.moved=true;
   group.rotation.y+=dx*0.007;group.rotation.x+=dy*0.007;
   drag.x=e.clientX;drag.y=e.clientY;
 }}
 hover(e);
}});
addEventListener('pointerup',e=>{{
 if(drag&&!drag.moved){{const hit=pick(e);if(hit)inspect(hit.userData.name);}}
 drag=null;setTimeout(()=>autoRotate=true,6000);
}});
box.addEventListener('wheel',e=>{{e.preventDefault();window._userZoom=true;clearTimeout(window._zoomT);window._zoomT=setTimeout(()=>window._userZoom=false,8000);
 camera.position.z=Math.min(1100,Math.max(170,
   camera.position.z*(e.deltaY<0?0.9:1.1)));}},{{passive:false}});
const ray=new THREE.Raycaster();
function pick(e){{
 const r=renderer.domElement.getBoundingClientRect();
 if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)return null;
 ray.setFromCamera(new THREE.Vector2(
   ((e.clientX-r.left)/r.width)*2-1,-((e.clientY-r.top)/r.height)*2+1),camera);
 ray.params.Points.threshold=9;
 const pm=meshes._points;if(!pm)return null;
 const hits=ray.intersectObject(pm);
 if(!hits.length)return null;
 return {{userData:pm.userData.nodes[hits[0].index]}};
}}
function hover(e){{
 const hit=pick(e);
 if(hit){{
   const n=hit.userData,r=box.getBoundingClientRect();
   tip.style.display='block';
   tip.style.left=(e.clientX-r.left+14)+'px';
   tip.style.top=(e.clientY-r.top+10)+'px';
   tip.innerHTML=`<b>${{esc(n.name)}}</b> · ${{esc(n.field)}}<br>`+
     `${{n.connections}} links · used ${{n.visits}}×`;
   box.style.cursor='pointer';
 }}else{{tip.style.display='none';box.style.cursor='grab';}}
}}
(function animate(){{
 requestAnimationFrame(animate);
 if(autoRotate)group.rotation.y+=0.0016;
 const cur=group.scale.x,next=cur+(growthTarget-cur)*0.02;
 group.scale.setScalar(next);
 if(window._fitZ&&!window._userZoom)
   camera.position.z+=(window._fitZ-camera.position.z)*0.03;
  renderer.render(scene,camera);
}})();
addEventListener('resize',()=>{{
 camera.aspect=box.clientWidth/600;camera.updateProjectionMatrix();
 renderer.setSize(box.clientWidth,600);}});

/* ---------- panels ---------- */
async function inspect(name){{
 highlight(name);
 const d=await (await fetch('/word/'+encodeURIComponent(name))).json();
 const el=document.getElementById('detail');
 if(!d.word){{el.innerHTML=`<b>${{esc(name)}}</b> — not learned yet.`;return;}}
 const w=d.word;
 el.innerHTML=`<div style="font-size:21px;font-weight:700;color:var(--text)">${{esc(w.name)}}
   <span class="meta">· ${{esc(w.field)}}</span></div>
  <div class="item"><b>${{d.connection_count}}</b> connections ·
   thought/used <b>${{w.visits}}</b> times<br>
   Learned: ${{fmt(w.created)}}<br>Last used: ${{fmt(w.last_used)}}<br>
   Novelty: ${{Math.round(w.novelty*100)}}%</div>
  <div><b>Linked to</b><br>`+
  d.connections.map(c=>`<span class="tag" data-w="${{esc(c.name)}}">${{esc(c.name)}} · ${{c.weight.toFixed(1)}}</span>`).join('')+
  `</div><div style="margin-top:10px"><b>Thoughts with this word</b>`+
  (d.recent_thoughts_with_it.map(t=>
   `<div class="item"><span class="src">${{esc(t.kind)}}</span>${{esc(t.text)}}
    <div class="meta">${{fmt(t.ts)}} · score ${{t.score}}</div></div>`).join('')
   ||'<div class="meta">none yet</div>')+'</div>';
}}
function searchWord(){{
 const q=document.getElementById('search').value.trim().toLowerCase();
 if(q)inspect(q);
}}
async function askRecall(){{
 const q=document.getElementById('recallq').value.trim();if(!q)return;
 const r=await (await ofetch('/recall?q='+encodeURIComponent(q))).json();
 const el=document.getElementById('recallout');el.style.display='block';
 if(!r.memories){{el.innerHTML='<div class="meta">Memories are owner-locked — open this page once with ?key=OWNER_KEY.</div>';return;}}
 el.innerHTML='<b>'+esc(r.answer)+'</b>'+r.memories.slice(1).map(m=>
  `<div class="item"><span class="src">${{esc(m.source)}}</span>${{esc(m.text)}}
   <div class="meta">${{fmt(m.ts)}}</div></div>`).join('');
}}
async function refresh(){{
 const s=await (await fetch('/status')).json();
 document.getElementById('stats').innerHTML=
  [['Words known',(s.counts||s.graph||{{}}).nodes],['Memory links',(s.counts||s.graph||{{}}).edges],
   ['Thoughts thought',(s.counts||s.graph||{{}}).thoughts],['Character',s.character],
   ['Mood',typeof s.feelings==='string'?s.feelings:(s.mood_words||'')]]
  .map(([k,v])=>`<div class="stat"><b>${{esc(v)}}</b><span>${{esc(k)}}</span></div>`).join('');
 const latest=s.recent_thoughts[0];
 document.getElementById('now').innerHTML=latest?
  `<div class="chain">${{esc(latest.chain.length?latest.chain.join(' → '):latest.text)}}</div>
   <div class="meta">${{esc(latest.kind)}} · judge score ${{latest.score}} · ${{fmt(latest.ts)}}</div>`
  :'waking up…';
 document.getElementById('livetext').textContent=
  'awake · '+(s.activity||(s.current_activity?s.current_activity.activity:'thinking'))+
  ' · '+s.character;
 const needs=(s.homeostasis||{{}}).needs||{{}};
 document.getElementById('mood').innerHTML=
  `<i>“${{esc(typeof s.feelings==='string'?s.feelings:(s.expression||''))}}”</i>`+
  Object.entries(needs).map(([k,v])=>
   `<div class="meta" style="margin-top:8px">${{esc(k)}} · ${{Math.round(v*100)}}%</div>
    <div class="bar"><i style="width:${{Math.round(v*100)}}%"></i></div>`).join('')+
  `<div class="meta">Top need: ${{esc((s.homeostasis||{{}}).top_need||'')}}</div>`;
 document.getElementById('recent').innerHTML=s.recent_thoughts.map(t=>
  `<div class="item"><span class="src">${{esc(t.kind)}}</span>${{esc(t.text)}}
   <div class="meta">score ${{t.score}} · ${{fmt(t.ts)}}</div></div>`).join('');
 const dv=s.sentence_dive; const ws=s.workspace||{{}};
 document.getElementById('dive').innerHTML=(dv&&dv.chain&&dv.chain.length)?
  dv.chain.map(n=>{{
   const sent=esc(n.sentence);
   return `<div class="item" style="margin-left:${{n.depth*18}}px">${{sent}}
    <div class="meta">depth ${{n.depth}}${{n.focus?' · dived into “'+esc(n.focus)+'”':''}}</div></div>`;}}).join('')
  +`<div class="meta">${{dv.sentences_thought}} sentences thought · max depth ${{dv.max_depth}} · ${{dv.backtracks}} backtracks</div>`
  :(ws.slots&&ws.slots.length?ws.slots.map(x=>`<div class="item"><span class="src">${{esc(x.name)}}</span>need ${{esc(x.need)}} · salience ${{x.salience}}<div class="meta">prediction error ${{x.prediction_error}} · novelty ${{x.novelty}}</div></div>`).join(''):'<div class="meta">Waking up…</div>');
 const pr=await (await fetch('/processes')).json();
 const icons={{}};
 document.getElementById('processes').innerHTML=
  Object.entries(pr.processes).map(([k,v])=>
   `<div class="item"><span class="src">${{esc(k)}}</span>
    ${{esc(v.doing)}}<div class="meta">${{v.beats}} beats · since ${{fmt(v.since)}}</div></div>`
  ).join('');
 const ep=await (await ofetch('/episodes?limit=14')).json();
 document.getElementById('episodes').innerHTML=!ep.episodes? '<div class="meta">Memories are owner-locked — open this page once with ?key=OWNER_KEY.</div>' :ep.episodes.length?
  ep.episodes.map(m=>
   `<div class="item"><span class="src">${{esc(m.source)}}</span>${{esc(m.text)}}
    <div class="meta">seen ${{fmt(m.ts)}}${{m.person?' · with '+esc(m.person):''}}</div></div>`).join('')
  :'<div class="meta">Nothing seen yet — press “Look at the world”.</div>';
}}
async function act(url,method='GET'){{
 const r=await (await fetch(url,{{method}})).json();
 document.getElementById('out').innerHTML=
  '<div class="chain" style="margin-top:8px">'+
  esc(r.chain?r.chain.join(' → '):(r.idea||r.summary||
   (r.items||[]).join(' · ')||JSON.stringify(r)))+'</div>'+
  '<div class="meta">'+esc(r.why||r.thought||'')+
  (r.feasibility?' · feasibility: '+esc(r.feasibility.label)+' — '+esc(r.feasibility.why):'')+
  (r.logic?' · logic confidence '+r.logic.confidence:'')+'</div>';
 await loadGraph();refresh();
}}
document.addEventListener('click',e=>{{const t=e.target.closest('[data-w]');if(t)inspect(t.dataset.w);}});
loadGraph().catch(()=>setTimeout(loadGraph,3000));refresh().catch(()=>setTimeout(refresh,3000));
setInterval(()=>refresh().catch(()=>{{}}),4000);setInterval(()=>loadGraph().catch(()=>{{}}),30000);
</script></body></html>"""
