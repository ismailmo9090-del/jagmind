"""Professional live dashboard: true 3D neural network (Three.js),
live thinking stream, senses feed with sources, episodic recall."""

def dashboard_html(app_name, tagline):
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{app_name} · Live Mind</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<style>
:root{{--bg:#0b1116;--panel:#121b22;--panel2:#16222b;--line:#22333f;
--text:#e8f0f2;--muted:#8fa6b0;--accent:#2dd4bf;--amber:#f5b544;--rose:#fb7185}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);
font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}}
header{{display:flex;align-items:center;gap:16px;padding:14px 22px;
border-bottom:1px solid var(--line);background:rgba(18,27,34,.9);position:sticky;top:0;z-index:5}}
.logo{{width:38px;height:38px;border-radius:11px;display:grid;place-items:center;
background:linear-gradient(135deg,#0f766e,#2dd4bf);font-weight:800;color:#04211d;font-size:19px}}
header h1{{font-size:19px;margin:0}} header .sub{{color:var(--muted);font-size:12.5px}}
.live{{margin-left:auto;display:flex;align-items:center;gap:8px;color:var(--muted);font-size:13px}}
.dot{{width:9px;height:9px;border-radius:50%;background:#34d399;
box-shadow:0 0 0 0 rgba(52,211,153,.6);animation:pulse 1.8s infinite}}
@keyframes pulse{{70%{{box-shadow:0 0 0 9px rgba(52,211,153,0)}}100%{{box-shadow:0 0 0 0 rgba(52,211,153,0)}}}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
gap:12px;padding:16px 22px 0}}
.stat{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px 16px}}
.stat b{{font-size:26px;display:block}} .stat span{{color:var(--muted);font-size:12.5px}}
.layout{{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:14px;padding:14px 22px 22px}}
@media(max-width:1050px){{.layout{{grid-template-columns:1fr}}}}
.panel{{background:var(--panel);border:1px solid var(--line);border-radius:16px;
padding:16px 18px;margin-bottom:14px}}
.panel h2{{font-size:14px;letter-spacing:.06em;text-transform:uppercase;
color:var(--muted);margin:0 0 12px}}
#scene{{width:100%;height:600px;border-radius:12px;overflow:hidden;position:relative;
background:radial-gradient(ellipse at 50% 40%,#14303a 0%,#0b1116 70%)}}
#tooltip{{position:absolute;pointer-events:none;background:rgba(10,18,22,.92);
border:1px solid var(--line);border-radius:9px;padding:7px 11px;font-size:13px;
display:none;z-index:3}}
.hint{{color:var(--muted);font-size:12.5px;margin-top:9px}}
button{{background:#0f766e;color:#fff;border:0;border-radius:10px;padding:9px 15px;
font-size:13.5px;font-weight:600;cursor:pointer;margin:0 6px 8px 0}}
button:hover{{background:#0d9488}} button.ghost{{background:var(--panel2);
border:1px solid var(--line);color:var(--text)}}
input{{background:var(--panel2);border:1px solid var(--line);color:var(--text);
border-radius:10px;padding:9px 12px;font-size:14px;width:62%}}
.chain{{font-size:17px;line-height:1.55;color:#99f6e4;font-weight:600}}
.meta{{color:var(--muted);font-size:12.5px;margin-top:5px}}
.item{{border-top:1px solid var(--line);padding:10px 0;font-size:13.5px;line-height:1.5}}
.item:first-of-type{{border-top:0}}
.src{{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.05em;
text-transform:uppercase;color:#04211d;background:var(--accent);
border-radius:6px;padding:2px 7px;margin-right:7px}}
.src.news{{background:#7dd3fc}}.src.sport{{background:#fdba74}}
.src.cinema{{background:#f9a8d4}}.src.tech{{background:#a5b4fc}}
.src.knowledge{{background:#c4b5fd}}.src.weather{{background:#fde68a}}
.src.science{{background:#6ee7b7}}.src.agent{{background:#e2e8f0}}
.bar{{height:8px;background:#1e2c36;border-radius:6px;overflow:hidden;margin:3px 0 9px}}
.bar i{{display:block;height:100%;background:linear-gradient(90deg,#0f766e,var(--amber))}}
.tag{{display:inline-block;background:var(--panel2);border:1px solid var(--line);
border-radius:20px;padding:3px 11px;margin:2.5px;font-size:13px;cursor:pointer}}
.tag:hover{{border-color:var(--accent);color:var(--accent)}}
.answer{{background:#0d2622;border:1px solid #14532d;border-radius:12px;
padding:12px 14px;font-size:14.5px;line-height:1.6;margin-top:10px;display:none}}
.legend{{display:flex;flex-wrap:wrap;gap:12px;margin-top:10px;color:var(--muted);font-size:12px}}
.legend i{{width:10px;height:10px;border-radius:50%;display:inline-block;margin-right:5px}}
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
   Bigger node = thought about more. Lines = memory links.</div>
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
<script>
const COLORS={{life:0xf5b544,tech:0x2dd4bf,mind:0xa78bfa,feelings:0xfb7185,
education:0x4ade80,health:0xf8fafc,business:0xfacc15,art:0xf472b6,
world:0x38bdf8,nature:0x86efac,sport:0xfb923c,science:0xc084fc,
creator:0xfbbf24,general:0x94a3b8}};
const HEX={{life:'#f5b544',tech:'#2dd4bf',mind:'#a78bfa',feelings:'#fb7185',
education:'#4ade80',health:'#f8fafc',business:'#facc15',art:'#f472b6',
world:'#38bdf8',nature:'#86efac',sport:'#fb923c',science:'#c084fc',
creator:'#fbbf24',general:'#94a3b8'}};
document.getElementById('legend').innerHTML=Object.keys(HEX).slice(0,10)
 .map(k=>`<span><i style="background:${{HEX[k]}}"></i>${{k}}</span>`).join('');
const fmt=ts=>ts?new Date(ts*1000).toLocaleString():'never';

/* ---------- true 3D scene ---------- */
const box=document.getElementById('scene'), tip=document.getElementById('tooltip');
const scene=new THREE.Scene();
const camera=new THREE.PerspectiveCamera(58,box.clientWidth/600,0.1,2000);
camera.position.z=340;
const renderer=new THREE.WebGLRenderer({{antialias:true,alpha:true}});
renderer.setSize(box.clientWidth,600);renderer.setPixelRatio(devicePixelRatio);
box.appendChild(renderer.domElement);
scene.add(new THREE.AmbientLight(0xffffff,0.75));
const key=new THREE.PointLight(0x99f6e4,1.4);key.position.set(160,180,220);scene.add(key);
const group=new THREE.Group();scene.add(group);
let meshes={{}},edgeLines=[],selected=null,autoRotate=true;
function makeLabel(text){{
 const c=document.createElement('canvas');c.width=256;c.height=64;
 const g=c.getContext('2d');g.font='600 30px system-ui';g.textAlign='center';
 g.fillStyle='rgba(232,240,242,0.95)';g.fillText(text,128,40);
 const sp=new THREE.Sprite(new THREE.SpriteMaterial(
   {{map:new THREE.CanvasTexture(c),transparent:true,depthWrite:false}}));
 sp.scale.set(34,8.5,1);return sp;
}}
async function loadGraph(){{
 const g=await (await fetch('/graph?limit=240')).json();
 while(group.children.length)group.remove(group.children[0]);
 meshes={{}};edgeLines=[];
 const R=128,pos={{}};
 g.nodes.forEach((n,i)=>{{
   const t=Math.acos(1-2*(i+0.5)/g.nodes.length),p=Math.PI*(1+Math.sqrt(5))*i;
   pos[n.name]=new THREE.Vector3(R*Math.sin(t)*Math.cos(p),
                                 R*Math.cos(t),R*Math.sin(t)*Math.sin(p));
 }});
 /* gentle force relaxation so linked words pull together */
 for(let k=0;k<70;k++){{
   for(const e of g.edges){{
     const a=pos[e.a],b=pos[e.b];if(!a||!b)continue;
     const d=b.clone().sub(a),dist=Math.max(d.length(),1);
     const f=(dist-52)*0.004*Math.min(e.weight,3);
     a.add(d.multiplyScalar(f/dist));b.sub(d.multiplyScalar(f/dist));
   }}
 }}
 for(const e of g.edges){{
   const geo=new THREE.BufferGeometry().setFromPoints([pos[e.a],pos[e.b]]);
   const line=new THREE.Line(geo,new THREE.LineBasicMaterial(
     {{color:0x5b7d8a,transparent:true,opacity:0.28}}));
   line.userData=e;group.add(line);edgeLines.push(line);
 }}
 for(const n of g.nodes){{
   const r=2.2+Math.min(5.5,n.visits*0.55)+n.connections*0.28;
   const mesh=new THREE.Mesh(new THREE.SphereGeometry(r,20,20),
     new THREE.MeshStandardMaterial({{color:COLORS[n.field]||COLORS.general,
       emissive:COLORS[n.field]||COLORS.general,emissiveIntensity:0.35,
       roughness:0.35}}));
   mesh.position.copy(pos[n.name]);mesh.userData=n;
   if(n.connections>=6||n.visits>=6){{
     const label=makeLabel(n.name);label.position.y=r+6;mesh.add(label);
   }}
   group.add(mesh);meshes[n.name]=mesh;
 }}
 if(selected)highlight(selected);
}}
function highlight(name){{
 selected=name;
 const neighbours=new Set([name]);
 for(const l of edgeLines){{
   const hot=l.userData.a===name||l.userData.b===name;
   l.material.color.set(hot?0xf5b544:0x5b7d8a);
   l.material.opacity=hot?0.95:0.07;
   if(hot){{neighbours.add(l.userData.a);neighbours.add(l.userData.b);}}
 }}
 for(const [n,m] of Object.entries(meshes)){{
   const on=neighbours.has(n);
   m.material.transparent=!on;m.material.opacity=on?1:0.18;
   m.material.emissiveIntensity=n===name?1.1:on?0.55:0.1;
 }}
}}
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
box.addEventListener('wheel',e=>{{e.preventDefault();
 camera.position.z=Math.min(620,Math.max(150,
   camera.position.z*(e.deltaY<0?0.9:1.1)));}},{{passive:false}});
const ray=new THREE.Raycaster();
function pick(e){{
 const r=renderer.domElement.getBoundingClientRect();
 if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)return null;
 ray.setFromCamera(new THREE.Vector2(
   ((e.clientX-r.left)/r.width)*2-1,-((e.clientY-r.top)/r.height)*2+1),camera);
 const hits=ray.intersectObjects(Object.values(meshes));
 return hits.length?hits[0].object:null;
}}
function hover(e){{
 const hit=pick(e);
 if(hit){{
   const n=hit.userData,r=box.getBoundingClientRect();
   tip.style.display='block';
   tip.style.left=(e.clientX-r.left+14)+'px';
   tip.style.top=(e.clientY-r.top+10)+'px';
   tip.innerHTML=`<b>${{n.name}}</b> · ${{n.field}}<br>`+
     `${{n.connections}} links · used ${{n.visits}}×`;
   box.style.cursor='pointer';
 }}else{{tip.style.display='none';box.style.cursor='grab';}}
}}
(function animate(){{
 requestAnimationFrame(animate);
 if(autoRotate)group.rotation.y+=0.0016;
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
 if(!d.word){{el.innerHTML=`<b>${{name}}</b> — not learned yet.`;return;}}
 const w=d.word;
 el.innerHTML=`<div style="font-size:21px;font-weight:700;color:var(--text)">${{w.name}}
   <span class="meta">· ${{w.field}}</span></div>
  <div class="item"><b>${{d.connection_count}}</b> connections ·
   thought/used <b>${{w.visits}}</b> times<br>
   Learned: ${{fmt(w.created)}}<br>Last used: ${{fmt(w.last_used)}}<br>
   Novelty: ${{Math.round(w.novelty*100)}}%</div>
  <div><b>Linked to</b><br>`+
  d.connections.map(c=>`<span class="tag" onclick="inspect('${{c.name}}')">${{c.name}} · ${{c.weight.toFixed(1)}}</span>`).join('')+
  `</div><div style="margin-top:10px"><b>Thoughts with this word</b>`+
  (d.recent_thoughts_with_it.map(t=>
   `<div class="item"><span class="src">${{t.kind}}</span>${{t.text}}
    <div class="meta">${{fmt(t.ts)}} · score ${{t.score}}</div></div>`).join('')
   ||'<div class="meta">none yet</div>')+'</div>';
}}
function searchWord(){{
 const q=document.getElementById('search').value.trim().toLowerCase();
 if(q)inspect(q);
}}
async function askRecall(){{
 const q=document.getElementById('recallq').value.trim();if(!q)return;
 const r=await (await fetch('/recall?q='+encodeURIComponent(q))).json();
 const el=document.getElementById('recallout');el.style.display='block';
 el.innerHTML='<b>'+r.answer+'</b>'+r.memories.slice(1).map(m=>
  `<div class="item"><span class="src ${{m.source}}">${{m.source}}</span>${{m.text}}
   <div class="meta">${{fmt(m.ts)}}</div></div>`).join('');
}}
async function refresh(){{
 const s=await (await fetch('/status')).json();
 document.getElementById('stats').innerHTML=
  [['Words known',s.graph.nodes],['Memory links',s.graph.edges],
   ['Thoughts thought',s.graph.thoughts],['Character',s.character],
   ['Mood',s.mood_words]]
  .map(([k,v])=>`<div class="stat"><b>${{v}}</b><span>${{k}}</span></div>`).join('');
 const latest=s.recent_thoughts[0];
 document.getElementById('now').innerHTML=latest?
  `<div class="chain">${{latest.chain.length?latest.chain.join(' → '):latest.text}}</div>
   <div class="meta">${{latest.kind}} · judge score ${{latest.score}} · ${{fmt(latest.ts)}}</div>`
  :'waking up…';
 document.getElementById('livetext').textContent=
  'awake · '+(s.current_activity?s.current_activity.activity:'thinking')+
  ' · '+s.character;
 document.getElementById('mood').innerHTML=
  `<i>“${{s.expression}}”</i>`+s.feelings.dominant.map(d=>
   `<div class="meta" style="margin-top:8px">${{d.emotion}} · ${{Math.round(d.intensity*100)}}%</div>
    <div class="bar"><i style="width:${{d.intensity*100}}%"></i></div>`).join('')+
  `<div class="meta">Strongest need: ${{s.feelings.strongest_need}}</div>`;
 document.getElementById('recent').innerHTML=s.recent_thoughts.map(t=>
  `<div class="item"><span class="src">${{t.kind}}</span>${{t.text}}
   <div class="meta">score ${{t.score}} · ${{fmt(t.ts)}}</div></div>`).join('');
 const pr=await (await fetch('/processes')).json();
 const icons={thinking:'💭',seeing:'👁',hearing:'👂',feeling:'❤',
   working:'🛠',consolidating:'🧠'};
 document.getElementById('processes').innerHTML=
  Object.entries(pr.processes).map(([k,v])=>
   `<div class="item"><span class="src">${{icons[k]||''}} ${{k}}</span>
    ${{v.doing}}<div class="meta">${{v.beats}} beats · since ${{fmt(v.since)}}</div></div>`
  ).join('');
 const ep=await (await fetch('/episodes?limit=14')).json();
 document.getElementById('episodes').innerHTML=ep.episodes.length?
  ep.episodes.map(m=>
   `<div class="item"><span class="src ${{m.source}}">${{m.source}}</span>${{m.text}}
    <div class="meta">seen ${{fmt(m.ts)}}${{m.person?' · with '+m.person:''}}</div></div>`).join('')
  :'<div class="meta">Nothing seen yet — press “Look at the world”.</div>';
}}
async function act(url,method='GET'){{
 const r=await (await fetch(url,{{method}})).json();
 document.getElementById('out').innerHTML=
  '<div class="chain" style="margin-top:8px">'+
  (r.chain?r.chain.join(' → '):(r.idea||r.summary||
   (r.items||[]).join('<br>')||JSON.stringify(r)))+'</div>'+
  '<div class="meta">'+(r.why||r.thought||'')+
  (r.feasibility?' · feasibility: '+r.feasibility.label+' — '+r.feasibility.why:'')+
  (r.logic?' · logic confidence '+r.logic.confidence:'')+'</div>';
 await loadGraph();refresh();
}}
loadGraph();refresh();
setInterval(refresh,4000);setInterval(loadGraph,45000);
</script></body></html>"""
