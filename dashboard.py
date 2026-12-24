"""Live dashboard: watch the mind think and see its neural network.

3D-style word graph on canvas (drag to rotate, scroll to zoom,
click a word to inspect it). No external libraries, works offline.
"""

def dashboard_html(app_name, tagline):
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{app_name} — live mind</title>
<style>
*{{box-sizing:border-box}} body{{font-family:system-ui,sans-serif;background:#fdf6e9;
color:#243b3a;margin:0;padding:18px}}
h1{{color:#0f4c4c;margin:0}} .sub{{color:#14666a;margin:2px 0 14px}}
.grid{{display:grid;grid-template-columns:1fr 340px;gap:14px}}
@media(max-width:900px){{.grid{{grid-template-columns:1fr}}}}
.card{{background:#fff;border:1.5px solid #ecd9b8;border-radius:14px;padding:14px 18px;margin-bottom:14px}}
#graph{{width:100%;height:560px;background:#10201f;border-radius:12px;cursor:grab;touch-action:none}}
.small{{color:#8a7a63;font-size:13px}} .chain{{font-size:17px;color:#14666a}}
button{{background:#0f4c4c;color:#fff;border:0;border-radius:10px;padding:9px 16px;
font-size:14px;cursor:pointer;margin:0 6px 8px 0}}
input{{padding:9px 12px;border:1.5px solid #ecd9b8;border-radius:10px;font-size:14px;width:60%}}
.bar{{height:9px;background:#f0e2c8;border-radius:6px;overflow:hidden;margin-bottom:5px}}
.bar i{{display:block;height:100%;background:#e8a33d}}
.stat{{display:inline-block;margin-right:18px}} .stat b{{font-size:22px;color:#0f4c4c}}
.tag{{display:inline-block;background:#eef6f4;border:1px solid #bcdcd6;border-radius:20px;
padding:2px 10px;margin:2px;font-size:13px;cursor:pointer}}
</style></head><body>
<h1>{app_name}</h1><p class="sub">{tagline}</p>
<div class="card" id="stats">loading…</div>
<div class="grid">
 <div>
  <div class="card">
    <b>Neural network of words</b>
    <span class="small">— drag to rotate · scroll to zoom · click a word</span>
    <canvas id="graph"></canvas>
    <div style="margin-top:10px">
      <input id="search" placeholder="Search a word… e.g. charger">
      <button onclick="searchWord()">Find</button>
    </div>
  </div>
  <div class="card"><b>What it is thinking right now</b><div id="now">…</div></div>
 </div>
 <div>
  <div class="card">
    <button onclick="act('/own-thought')">Think on your own</button>
    <button onclick="act('/imagine')">Imagine</button>
    <button onclick="act('/sense','POST')">Look at the world</button>
    <button onclick="act('/dream','POST')">Dream</button>
    <div id="out" class="small">The mind is thinking…</div>
  </div>
  <div class="card" id="mood">…</div>
  <div class="card" id="detail"><b>Word inspector</b>
    <p class="small">Click any word in the network to see its connections,
    when it was learned, when it was last used, and recent thoughts with it.</p></div>
  <div class="card"><b>Recent thoughts</b><div id="recent"></div></div>
 </div>
</div>
<script>
const COLORS={{life:'#e8a33d',tech:'#4fc3c7',mind:'#b388eb',feelings:'#ef7d9b',
education:'#7fc97f',health:'#f2f2f2',business:'#ffd166',art:'#f49ac1',
world:'#90caf9',nature:'#a5d6a7',sport:'#ffab91',science:'#ce93d8',
creator:'#ffcc80',general:'#b0bec5'}};
let nodes=[],edges=[],rotX=0.4,rotY=0.6,zoom=1,drag=null,selected=null,hover=null;
const cv=document.getElementById('graph'),ctx=cv.getContext('2d');
function resize(){{cv.width=cv.clientWidth*devicePixelRatio;cv.height=560*devicePixelRatio;}}
addEventListener('resize',resize);
async function loadGraph(){{
  const g=await (await fetch('/graph')).json();
  const R=230;
  nodes=g.nodes.map((n,i)=>{{
    const t=Math.acos(1-2*(i+0.5)/g.nodes.length),p=Math.PI*(1+Math.sqrt(5))*i;
    return {{...n,x:R*Math.sin(t)*Math.cos(p),y:R*Math.cos(t),z:R*Math.sin(t)*Math.sin(p)}};
  }});
  const byName=Object.fromEntries(nodes.map(n=>[n.name,n]));
  edges=g.edges.filter(e=>byName[e.a]&&byName[e.b])
               .map(e=>({{a:byName[e.a],b:byName[e.b],w:e.weight}}));
}}
function project(n){{
  let {{x,y,z}}=n;
  let y1=y*Math.cos(rotX)-z*Math.sin(rotX),z1=y*Math.sin(rotX)+z*Math.cos(rotX);
  let x2=x*Math.cos(rotY)+z1*Math.sin(rotY),z2=-x*Math.sin(rotY)+z1*Math.cos(rotY);
  const s=zoom*620/(620+z2);
  return {{sx:cv.width/2+x2*s*devicePixelRatio,sy:cv.height/2+y1*s*devicePixelRatio,s,z:z2}};
}}
function draw(){{
  ctx.clearRect(0,0,cv.width,cv.height);
  const P=new Map(nodes.map(n=>[n,project(n)]));
  ctx.lineWidth=1;
  for(const e of edges){{
    const a=P.get(e.a),b=P.get(e.b);
    const hot=selected&&(e.a.name===selected||e.b.name===selected);
    ctx.strokeStyle=hot?'rgba(232,163,61,0.95)':'rgba(160,200,195,0.20)';
    ctx.lineWidth=hot?2.2:Math.min(2,e.w*0.5);
    ctx.beginPath();ctx.moveTo(a.sx,a.sy);ctx.lineTo(b.sx,b.sy);ctx.stroke();
  }}
  const sorted=[...nodes].sort((a,b)=>P.get(b).z-P.get(a).z);
  for(const n of sorted){{
    const p=P.get(n),r=(3+Math.min(9,n.visits*0.7)+n.connections*0.35)*p.s*devicePixelRatio;
    ctx.beginPath();ctx.arc(p.sx,p.sy,r,0,7);
    ctx.fillStyle=COLORS[n.field]||COLORS.general;ctx.fill();
    if(n.name===selected){{ctx.strokeStyle='#e8a33d';ctx.lineWidth=3;ctx.stroke();}}
    if(p.s>0.82||n.name===selected||n.connections>=6){{
      ctx.fillStyle='rgba(255,250,238,0.92)';
      ctx.font=`${{11*devicePixelRatio}}px system-ui`;
      ctx.fillText(n.name,p.sx+r+3,p.sy+4);
    }}
    n._sx=p.sx;n._sy=p.sy;n._r=Math.max(r,9*devicePixelRatio);
  }}
  requestAnimationFrame(draw);
}}
cv.addEventListener('pointerdown',e=>drag={{x:e.clientX,y:e.clientY,moved:false}});
cv.addEventListener('pointermove',e=>{{
  if(!drag)return;
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(Math.abs(dx)+Math.abs(dy)>3)drag.moved=true;
  rotY+=dx*0.008;rotX+=dy*0.008;drag.x=e.clientX;drag.y=e.clientY;
}});
cv.addEventListener('pointerup',e=>{{
  if(drag&&!drag.moved){{
    const r=cv.getBoundingClientRect();
    const mx=(e.clientX-r.left)*devicePixelRatio,my=(e.clientY-r.top)*devicePixelRatio;
    let best=null,bd=1e9;
    for(const n of nodes){{const d=(n._sx-mx)**2+(n._sy-my)**2;
      if(d<bd&&d<n._r*n._r*4){{bd=d;best=n;}}}}
    if(best)inspect(best.name);
  }}
  drag=null;
}});
cv.addEventListener('wheel',e=>{{e.preventDefault();
  zoom=Math.min(2.4,Math.max(0.45,zoom*(e.deltaY<0?1.1:0.9)));}},{{passive:false}});
function fmt(ts){{return ts?new Date(ts*1000).toLocaleString():'never';}}
async function inspect(name){{
  selected=name;
  const d=await (await fetch('/word/'+encodeURIComponent(name))).json();
  if(!d.word){{document.getElementById('detail').innerHTML='<b>'+name+'</b> not learned yet.';return;}}
  const w=d.word;
  document.getElementById('detail').innerHTML=
   `<b style="font-size:20px;color:#0f4c4c">${{w.name}}</b>
    <span class="small">(${{w.field}})</span><br>
    Connections: <b>${{d.connection_count}}</b> · Thought/used: <b>${{w.visits}}</b> times<br>
    Learned: ${{fmt(w.created)}}<br>Last used: ${{fmt(w.last_used)}}<br>
    Novelty: ${{Math.round(w.novelty*100)}}%<br><br>
    <b>Connected to:</b><br>`+
    d.connections.map(c=>`<span class="tag" onclick="inspect('${{c.name}}')">${{c.name}} · ${{c.weight.toFixed(1)}}</span>`).join('')+
    `<br><br><b>Recent thoughts with this word:</b>`+
    (d.recent_thoughts_with_it.map(t=>
      `<p class="small">[${{t.kind}} · ${{fmt(t.ts)}}] ${{t.text}}</p>`).join('')
      ||'<p class="small">none yet</p>');
}}
function searchWord(){{
  const q=document.getElementById('search').value.trim().toLowerCase();
  if(q)inspect(q);
}}
async function refresh(){{
  const s=await (await fetch('/status')).json();
  document.getElementById('stats').innerHTML=
   `<span class="stat"><b>${{s.graph.nodes}}</b> words</span>
    <span class="stat"><b>${{s.graph.edges}}</b> connections</span>
    <span class="stat"><b>${{s.graph.thoughts}}</b> thoughts</span>
    <span class="stat">Character <b style="font-size:16px">${{s.character}}</b></span>
    <span class="stat">Mood <b style="font-size:16px">${{s.mood_words}}</b></span>`;
  const latest=s.recent_thoughts[0];
  document.getElementById('now').innerHTML=latest?
   `<div class="chain">${{latest.chain.length?latest.chain.join(' → '):latest.text}}</div>
    <div class="small">${{latest.kind}} · judge score ${{latest.score}} · ${{fmt(latest.ts)}}</div>`
   :'waking up…';
  let emo=s.feelings.dominant.map(d=>
   `<div class="small">${{d.emotion}} ${{Math.round(d.intensity*100)}}%</div>
    <div class="bar"><i style="width:${{d.intensity*100}}%"></i></div>`).join('');
  document.getElementById('mood').innerHTML=
   `<b>Feelings</b><br><i>“${{s.expression}}”</i><br>${{emo}}
    <div class="small">Strongest need: ${{s.feelings.strongest_need}}</div>`;
  document.getElementById('recent').innerHTML=s.recent_thoughts.map(t=>
   `<p class="small">[${{t.kind}} · ${{t.score}}] ${{t.text}}</p>`).join('');
}}
async function act(url,method='GET'){{
  const r=await (await fetch(url,{{method}})).json();
  document.getElementById('out').innerHTML=
   '<div class="chain">'+(r.chain?r.chain.join(' → '):
     (r.idea||r.summary||(r.items||[]).join('<br>')||JSON.stringify(r)))+'</div>'+
   '<div class="small">'+(r.why||r.thought||'')+
   (r.feasibility?' · feasibility: '+r.feasibility.label+' — '+r.feasibility.why:'')+
   (r.logic?' · logic confidence '+r.logic.confidence:'')+'</div>';
  await loadGraph();refresh();
}}
resize();loadGraph().then(draw);refresh();
setInterval(refresh,8000);setInterval(loadGraph,30000);
</script></body></html>"""
