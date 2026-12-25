"""Live dashboard: the whole mind as real spheres in 3D.

Every word the mind knows is one shaded sphere (InstancedMesh,
count == node count, no sampling), every memory link a line.
Infinite logarithmic zoom, click/search fly-to, and when any
agent gives the mind a task an activation wave spreads through
the network hop by hop. Clean glass panels, navy/cream/marigold,
no neon: show the real data, do not decorate it.
"""

_TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__APP_NAME__ · Live Mind</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<style>
:root{--ink:#1c2b33;--muted:#66757f;--navy:#173a5e;--deep:#0e2238;
--cream:#faf7f0;--marigold:#d9930d;--line:rgba(23,58,94,.14);
--glass:rgba(255,255,255,.5);--glass-line:rgba(255,255,255,.82);
--glass-grad:linear-gradient(135deg,rgba(255,255,255,.58),rgba(255,255,255,.34) 46%,rgba(255,255,255,.46))}
*{box-sizing:border-box}
html{scroll-padding-top:86px}
body{margin:0;color:var(--ink);
font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
-webkit-font-smoothing:antialiased;
background:
 radial-gradient(900px 520px at 12% -8%,rgba(217,147,13,.19),transparent 60%),
 radial-gradient(1000px 620px at 92% 0%,rgba(23,58,94,.18),transparent 62%),
 radial-gradient(760px 520px at 55% 112%,rgba(47,111,78,.15),transparent 60%),
 linear-gradient(180deg,#f8f5ee,#f3efe6)}
header{display:flex;align-items:center;gap:14px;padding:12px 28px;
position:sticky;top:0;z-index:30;background:linear-gradient(180deg,rgba(253,251,246,.94),rgba(250,247,240,.88));
box-shadow:0 6px 22px rgba(28,43,51,.08);
backdrop-filter:blur(18px) saturate(1.45);-webkit-backdrop-filter:blur(18px) saturate(1.45);
border-bottom:1px solid var(--line)}
.logo{width:41px;height:41px;border-radius:12px;display:grid;place-items:center;
background:linear-gradient(145deg,#1d4a78,#102c47);font-weight:700;color:#f7ead2;
font-size:19px;box-shadow:0 6px 16px rgba(16,44,71,.28),inset 0 1px 0 rgba(255,255,255,.35)}
header>div:nth-child(2){min-width:0}
header h1{font-size:20px;margin:0;font-weight:720;letter-spacing:-.015em;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
header .sub{color:var(--muted);font-size:13px;margin-top:1px;
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.live{margin-left:auto;flex:none;display:flex;align-items:center;gap:8px;color:var(--muted);
font-size:13px;background:var(--glass);border:1px solid var(--glass-line);
border-radius:999px;padding:7px 14px;box-shadow:0 4px 14px rgba(28,43,51,.07);
backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px)}
.dot{width:8px;height:8px;border-radius:50%;background:#2f9e5f;
box-shadow:0 0 0 4px rgba(47,158,95,.16);animation:pulse 2.6s ease-in-out infinite}
@keyframes pulse{0%,100%{box-shadow:0 0 0 3px rgba(47,158,95,.18)}
50%{box-shadow:0 0 0 7px rgba(47,158,95,.05)}}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));
gap:14px;padding:18px 28px 0;max-width:1460px;margin:0 auto;min-height:92px}
.stat{background:var(--glass-grad);border:1px solid var(--glass-line);border-radius:18px;
padding:13px 18px;min-width:0;box-shadow:0 10px 28px rgba(28,43,51,.09),inset 0 1px 0 rgba(255,255,255,.9),inset 0 -1px 0 rgba(255,255,255,.35);
backdrop-filter:blur(18px) saturate(1.45);-webkit-backdrop-filter:blur(18px) saturate(1.45)}
.stat b{font-size:26px;display:block;font-weight:730;letter-spacing:-.02em;color:var(--deep);
white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.stat span{color:var(--muted);font-size:13px}
.layout{display:grid;grid-template-columns:minmax(0,1fr) 392px;gap:16px;
padding:16px 28px 30px;max-width:1460px;margin:0 auto;align-items:start}
.layout>div{min-width:0}
#recent,#episodes{max-height:520px;overflow-y:auto;padding-right:6px}
#processes{max-height:460px;overflow-y:auto;padding-right:6px}
#recent::-webkit-scrollbar,#episodes::-webkit-scrollbar,
#processes::-webkit-scrollbar{width:6px}
#recent::-webkit-scrollbar-thumb,#episodes::-webkit-scrollbar-thumb,
#processes::-webkit-scrollbar-thumb{background:rgba(23,58,94,.25);border-radius:6px}
@media(max-width:1050px){.layout{grid-template-columns:1fr;padding:14px 14px 24px}
.stats{padding:16px 14px 0}header{padding:13px 16px}}
.panel{background:var(--glass-grad);border:1px solid var(--glass-line);border-radius:18px;
padding:20px 22px;margin-bottom:16px;scroll-margin-top:86px;min-width:0;
box-shadow:0 12px 32px rgba(28,43,51,.09),inset 0 1px 0 rgba(255,255,255,.9),inset 0 -1px 0 rgba(255,255,255,.35);
backdrop-filter:blur(18px) saturate(1.45);-webkit-backdrop-filter:blur(18px) saturate(1.45)}
.panel h2{font-size:12.5px;letter-spacing:.08em;text-transform:uppercase;
color:var(--muted);margin:0 0 14px;font-weight:650}
.panel.compact{padding:14px 18px}
.panel.compact h2{margin-bottom:7px}
.locked-note{display:flex;gap:8px;align-items:center;color:var(--muted);
font-size:13px;line-height:1.45;background:rgba(23,58,94,.06);
border:1px dashed rgba(23,58,94,.24);border-radius:10px;padding:8px 11px;margin-top:10px}
.panel.compact .locked-note{margin-top:0}
.answer .locked-note{margin-top:0;border:0;background:none;padding:0}
.panel.flash{animation:flash 1.1s ease}
@keyframes flash{0%{box-shadow:0 0 0 3px rgba(217,147,13,.55)}
100%{box-shadow:0 12px 32px rgba(28,43,51,.09)}}
#scene{width:100%;height:min(650px,max(340px,calc(100dvh - 286px)));
border-radius:16px;overflow:hidden;position:relative;
background:radial-gradient(720px 520px at 50% 42%,#16324f 0%,#102a44 46%,#0b1e33 100%);
border:1px solid rgba(16,44,71,.55);box-shadow:inset 0 1px 0 rgba(255,255,255,.14),
inset 0 -40px 80px rgba(0,0,0,.28);touch-action:none;cursor:grab}
#scene:active{cursor:grabbing}
@media(max-width:640px){.panel{padding:16px}}
#scene canvas{display:block}
.glassbar{position:absolute;z-index:4;display:flex;align-items:center;gap:8px;
background:rgba(13,32,52,.46);border:1px solid rgba(255,255,255,.22);
border-radius:14px;padding:8px 11px;color:#eef3f8;font-size:12.5px;
backdrop-filter:blur(12px) saturate(1.3);-webkit-backdrop-filter:blur(12px) saturate(1.3);
box-shadow:0 8px 24px rgba(0,0,0,.25)}
#scenecount{top:12px;left:12px;font-weight:600;letter-spacing:.01em}
#scenecount b{color:#f4c95d}
#scenecontrols{top:12px;right:12px;padding:5px}
#scenecontrols button{margin:0;padding:6px 11px;font-size:12.5px;border-radius:9px;
background:rgba(255,255,255,.12);color:#eef3f8;border:1px solid rgba(255,255,255,.18)}
#scenecontrols button:hover{background:rgba(255,255,255,.22)}
#legendbar{left:12px;top:58px;flex-wrap:wrap;max-width:min(500px,58%)}
#legendbar i{width:9px;height:9px;border-radius:50%;display:inline-block;margin-right:5px;
box-shadow:inset -2px -2px 3px rgba(0,0,0,.35),inset 1px 1px 2px rgba(255,255,255,.55)}
#taskbar{left:50%;transform:translateX(-50%);bottom:12px;width:min(680px,94%);
padding:7px}
#taskbar input{flex:1;min-width:0;width:auto;background:rgba(255,255,255,.92);border:0}
#taskbar button{margin:0;background:var(--marigold);color:#241703;white-space:nowrap}
#taskbar button:hover{background:#c07f08}
@media(max-width:900px){#taskbar{bottom:10px;left:8px;right:8px;
transform:none;width:auto}
#taskbar input{font-size:16px}
#legendbar{top:86px;left:10px;max-width:calc(100% - 20px);font-size:11.5px;padding:6px 9px;gap:6px;
max-height:76px;overflow-y:auto}
#scenecount{max-width:46%;font-size:11.5px}
#scenecontrols button{padding:5px 8px;font-size:11.5px}}
#tooltip{position:absolute;pointer-events:none;z-index:6;display:none;
background:rgba(250,247,240,.94);border:1px solid var(--line);border-radius:11px;
padding:8px 12px;font-size:13px;color:var(--ink);
box-shadow:0 10px 26px rgba(0,0,0,.28);backdrop-filter:blur(8px)}
.hint{color:var(--muted);font-size:13px;margin-top:11px;line-height:1.55}
button{background:var(--navy);color:#fff;border:0;border-radius:10px;padding:10px 16px;
font-size:14px;font-weight:620;cursor:pointer;margin:0 6px 8px 0;
box-shadow:0 4px 12px rgba(23,58,94,.2)}
button:hover{background:#102c47}button.ghost{background:rgba(255,255,255,.7);
border:1px solid var(--line);color:var(--ink);box-shadow:none}
button.ghost:hover{border-color:#b9c4cd}
input{background:rgba(255,255,255,.85);border:1px solid var(--line);color:var(--ink);
border-radius:10px;padding:10px 13px;font-size:14px;width:62%}
input:focus{outline:2px solid rgba(217,147,13,.55);border-color:var(--marigold)}
.chain{font-size:17px;line-height:1.55;color:var(--navy);font-weight:620}
.meta{color:var(--muted);font-size:13px;margin-top:5px;line-height:1.55}
.item{border-top:1px solid var(--line);padding:11px 0;font-size:14px;line-height:1.55}
.item:first-of-type{border-top:0}
.src{display:inline-block;font-size:11px;font-weight:650;letter-spacing:.04em;
text-transform:uppercase;color:var(--navy);background:rgba(23,58,94,.09);
border-radius:6px;padding:2px 8px;margin-right:8px}
.bar{height:8px;background:rgba(23,58,94,.1);border-radius:6px;overflow:hidden;margin:4px 0 10px}
.bar i{display:block;height:100%;background:linear-gradient(90deg,#2f6f8f,var(--marigold));
border-radius:6px;transition:width .8s ease}
.tag{display:inline-block;background:rgba(255,255,255,.72);border:1px solid var(--line);
border-radius:999px;padding:4px 12px;margin:3px;font-size:13px;cursor:pointer}
.tag:hover{border-color:var(--marigold);color:var(--navy)}
.answer{background:rgba(240,246,241,.8);border:1px solid rgba(47,111,78,.25);
border-radius:13px;padding:13px 15px;font-size:14.5px;line-height:1.65;
margin-top:12px;display:none}
footer{max-width:1460px;margin:0 auto;padding:0 28px 28px;color:var(--muted);font-size:13px}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.row input{flex:1 1 200px;width:auto;min-width:0}
.row button{margin:0}
.chain,.item,.meta{overflow-wrap:anywhere}
.tag{max-width:100%;overflow-wrap:anywhere}
@media(max-width:640px){
 html{scroll-padding-top:76px}.panel{scroll-margin-top:76px}
 header{gap:10px;padding:10px 14px}.logo{width:36px;height:36px;flex:none}
 header h1{font-size:17px}header .sub{font-size:12px}
 .live{padding:6px 10px;font-size:12px;max-width:42%}
 .live #livetext{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
 .stats{display:flex;overflow-x:auto;padding:14px 14px 2px;min-height:80px;
  scrollbar-width:none}.stats::-webkit-scrollbar{display:none}
 .stat{flex:0 0 146px;padding:11px 14px}.stat b{font-size:22px}
 footer{padding:0 14px 22px}
 input{width:100%}}
</style></head><body>
<header>
 <div class="logo">J</div>
 <div><h1>__APP_NAME__</h1><div class="sub">__TAGLINE__</div></div>
 <div class="live"><span class="dot"></span><span id="livetext">awake · thinking</span></div>
</header>
<div class="stats" id="stats"></div>
<div class="layout">
 <div>
  <div class="panel">
   <h2>The whole mind · every word a sphere, every link a line</h2>
   <div id="scene">
    <div class="glassbar" id="scenecount">loading the mind…</div>
    <div class="glassbar" id="scenecontrols">
     <button onclick="resetView()">Reset view</button>
     <button id="rotbtn" onclick="toggleRotate()">Pause turn</button>
    </div>
    <div class="glassbar" id="legendbar"></div>
    <div class="glassbar" id="taskbar">
     <input id="taskin" placeholder="Give the mind a task… (English)"
       onkeydown="if(event.key==='Enter')giveTask()">
     <button onclick="giveTask()">Think</button>
    </div>
    <div id="tooltip"></div>
   </div>
   <div class="hint">Drag to turn · scroll or pinch to zoom — right into one word, or
   out to the whole mind · click a sphere to fly to it and see its links ·
   double-click to dive close · shift-drag to pan. <span id="growth"></span></div>
   <div id="taskout"></div>
   <div class="row" style="margin-top:12px">
    <input id="search" placeholder="Search a word it knows…"
      onkeydown="if(event.key==='Enter')searchWord()">
    <button onclick="searchWord()">Fly to word</button>
   </div>
  </div>
  <div class="panel">
   <h2>Ask its memory — “have you seen this? where?”</h2>
   <div class="row">
    <input id="recallq" placeholder="What do you remember seeing?"
      onkeydown="if(event.key==='Enter')askRecall()">
    <button onclick="askRecall()">Recall</button>
   </div>
   <div class="answer" id="recallout"></div>
  </div>
  <div class="panel" id="episodes-panel">
   <h2>What it is seeing · eyes and ears, with sources</h2>
   <div id="episodes">loading…</div>
  </div>
  <div class="panel"><h2>Recent thoughts</h2><div id="recent"></div></div>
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
  <div class="panel" id="inspector-panel"><h2>Word inspector</h2>
   <div id="detail" class="meta">Click any sphere in the mind to fly to it and see
   its connections, when it was learned, when it was last used, and the
   thoughts it appeared in.</div>
  </div>
 </div>
</div>
<footer>__APP_NAME__ · a mind that thinks, sees, hears, feels and works in parallel.
Owner examples are never seed content.</footer>
<script>
const FIELD_COLORS={life:'#c26a1b',tech:'#5b8fc4',mind:'#8b8fd9',
feelings:'#c65b77',education:'#4da873',health:'#93a8b5',business:'#c9a227',
art:'#b57e52',world:'#5d97bd',nature:'#6da368',sport:'#cf7a4a',
science:'#9a86b8',creator:'#c08a3e',general:'#9aa7b1',coined:'#3f9e6b',
cyber:'#4fb3a9',people:'#d08a5a',name:'#7d8a96',chunk:'#a8b0b8',
history:'#b59a6a',language:'#7fa6c9',food:'#cf9455',home:'#a3b18a'};
const FALLBACK=['#8fa8bf','#c2a878','#93b8a4','#c49ab0','#a8a2c8','#b8b09a'];
function fieldColor(f){if(FIELD_COLORS[f])return FIELD_COLORS[f];
 let h=0;for(const c of String(f))h=(h*31+c.charCodeAt(0))>>>0;
 return FALLBACK[h%FALLBACK.length];}
const fmt=ts=>ts?new Date(ts*1000).toLocaleString():'never';
const num=(v,d=2)=>(typeof v==='number'&&isFinite(v))?v.toFixed(d):esc(v??'—');
const pct=v=>(typeof v==='number'&&isFinite(v))?Math.round((Math.abs(v)<=1.5?v*100:v))+'%':'—';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;',
'>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const OWNER_KEY=(()=>{try{const q=new URLSearchParams(location.search).get('key');
 if(q){sessionStorage.setItem('jagmind_owner_key',q);
  history.replaceState(null,'',location.pathname);}
 return sessionStorage.getItem('jagmind_owner_key')||'';}catch(e){return '';}})();
const ofetch=(u,opts={})=>fetch(u,{...opts,headers:{...(opts.headers||{}),...(OWNER_KEY?{'x-owner-key':OWNER_KEY}:{})}});
/* No-key contract: public panels render from public routes only
   (/status /graph/full /processes /activation /own-thought
   /imagine); memory routes (/episodes /recall /word/*,
   POST /sense /dream) are never even fetched without an owner
   key, so the network log stays 401-free. The one exception is
   polling our own task via its per-job token URL. */
const LOCKED='<div class="locked-note"><span aria-hidden="true">\u{1F512}</span>'+
 '<span>Owner-locked — memories stay private. Open this page once '+
 'with ?key=OWNER_KEY to view them.</span></div>';

/* ================= the living mind =================
   One real shaded sphere per word (InstancedMesh, count ==
   node count), all links as one LineSegments. Deterministic
   volume layout: field clusters spread through x/y/z depth so
   the mind expands in every direction, linked words pulled
   gently together. Logarithmic zoom from inside one word out
   to the whole mind. */
const box=document.getElementById('scene'),tip=document.getElementById('tooltip');
const scene=new THREE.Scene();
scene.background=new THREE.Color(0x0b1e33);
scene.fog=new THREE.FogExp2(0x0b1e33,0.00007);
const camera=new THREE.PerspectiveCamera(56,1,0.5,9000);
const renderer=new THREE.WebGLRenderer({antialias:true,alpha:false});
const basePixelCap=Math.min(devicePixelRatio||1,1.5);
let pixelCap=basePixelCap;
renderer.setPixelRatio(pixelCap);
box.appendChild(renderer.domElement);
scene.add(new THREE.HemisphereLight(0xdfeaf5,0x16283a,0.5));
const sun=new THREE.DirectionalLight(0xffffff,1.2);
sun.position.set(420,520,640);scene.add(sun);
const fill=new THREE.PointLight(0xf4c95d,0.32,2600);
fill.position.set(-520,-260,420);scene.add(fill);
const rim=new THREE.DirectionalLight(0x9fc4e8,0.55);
rim.position.set(-380,180,-620);scene.add(rim);
const group=new THREE.Group();scene.add(group);

let N=0,names=[],fields=[],fieldIdx=[],visits=[],lived=[],degree=[],
    canonicalNodes=0,canonicalEdges=0,
    pos=null,baseScale=null,baseCol=null,adj=[],idxByName=new Map(),
    spheres=null,edgeObj=null,totalNodes=0,totalEdges=0,loadedAt=0;
const _m4=new THREE.Matrix4(),_q=new THREE.Quaternion(),
      _v=new THREE.Vector3(),_s=new THREE.Vector3(),_c=new THREE.Color(),
      _fc=new THREE.Color();
function setSphere(i,scale){_v.set(pos[i*3],pos[i*3+1],pos[i*3+2]);
 _s.setScalar(scale);_m4.compose(_v,_q,_s);spheres.setMatrixAt(i,_m4);}

function hashSeed(str){let h=2166136261;
 for(let i=0;i<str.length;i++){h^=str.charCodeAt(i);h=Math.imul(h,16777619);}
 return h>>>0;}
function rng(seed){let a=seed>>>0;return()=>{a|=0;a=a+0x6D2B79F5|0;
 let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;
 return((t^t>>>14)>>>0)/4294967296;};}

function layout(g){
 N=g.names.length;names=g.names;fields=g.fields;fieldIdx=g.field_idx;
 visits=g.visits;lived=g.lived;degree=g.degree;
 /* drawn = arrays actually rendered; total_* is the
    canonical count /status shares (single source) */
 totalNodes=g.drawn_nodes??g.total_nodes;
 totalEdges=g.drawn_edges??g.total_edges;
 canonicalNodes=g.total_nodes;canonicalEdges=g.total_edges;
 idxByName=new Map(names.map((n,i)=>[String(n).toLowerCase(),i]));
 pos=new Float32Array(N*3);baseScale=new Float32Array(N);
 baseCol=new Float32Array(N*3);adj=Array.from({length:N},()=>[]);
 /* field cluster centres on a sphere, words scattered through
    the volume around them: depth in every axis */
 const centres=fields.map((f,i)=>{
  const t=Math.acos(1-2*(i+0.5)/Math.max(fields.length,1)),
        p=Math.PI*(1+Math.sqrt(5))*i,R=255;
  return[R*Math.sin(t)*Math.cos(p),R*Math.cos(t)*0.82,R*Math.sin(t)*Math.sin(p)];});
 for(let i=0;i<N;i++){
  const r=rng(hashSeed(names[i])),c=centres[fieldIdx[i]]||[0,0,0];
  const u=r()*2-1,th=r()*Math.PI*2,rr=Math.sqrt(1-u*u),
        rad=34+205*Math.pow(r(),0.62);
  let x=c[0]+rad*rr*Math.cos(th),y=c[1]+rad*u*0.9,z=c[2]+rad*rr*Math.sin(th);
  const hub=1-Math.min(0.34,degree[i]/420); /* hubs drawn to the heart */
  pos[i*3]=x*hub;pos[i*3+1]=y*hub;pos[i*3+2]=z*hub;
  baseScale[i]=Math.min(7.5,1.55+Math.log1p(visits[i]+lived[i]*2)*0.85
                           +Math.sqrt(degree[i])*0.15);
  _c.set(fieldColor(fields[fieldIdx[i]]));
  const livedBoost=lived[i]>0?1.05:0.86;
  baseCol[i*3]=Math.min(1,_c.r*livedBoost);
  baseCol[i*3+1]=Math.min(1,_c.g*livedBoost);
  baseCol[i*3+2]=Math.min(1,_c.b*livedBoost);
 }
 const e=g.edges;
 for(let k=0;k<e.length;k+=3){adj[e[k]].push(e[k+1],e[k+2]);
                               adj[e[k+1]].push(e[k],e[k+2]);}
 /* two gentle relaxation passes: linked words lean together,
    the cloud keeps its volume */
 for(let pass=0;pass<2;pass++){
  for(let k=0;k<e.length;k+=3){
   const a=e[k]*3,b=e[k+1]*3;
   const dx=pos[b]-pos[a],dy=pos[b+1]-pos[a+1],dz=pos[b+2]-pos[a+2];
   const d=Math.sqrt(dx*dx+dy*dy+dz*dz)||1;
   if(d>72){const f=(d-72)/d*0.012;
    pos[a]+=dx*f;pos[a+1]+=dy*f;pos[a+2]+=dz*f;
    pos[b]-=dx*f;pos[b+1]-=dy*f;pos[b+2]-=dz*f;}
  }
 }
}

let hiLines=null,waveLines=null,shell=null;
/* Counts contract: the Words/Links stat cards read /status only
   (single source, refreshed every poll). graphCounts is just
   what is drawn on screen -- spheres/links after the filler
   filter -- and is labelled as drawn, never as the totals. */
let graphCounts=null;
const HI_MAX=700,WAVE_MAX=40000;
function dynLines(max,color,opacity){
 const geo=new THREE.BufferGeometry();
 geo.setAttribute('position',
  new THREE.BufferAttribute(new Float32Array(max*6),3));
 geo.setDrawRange(0,0);
 const obj=new THREE.LineSegments(geo,new THREE.LineBasicMaterial(
  {color,transparent:true,opacity,depthWrite:false}));
 obj.frustumCulled=false;return obj;
}
function buildScene(){
 while(group.children.length){const o=group.children[0];
  group.remove(o);if(o.geometry)o.geometry.dispose();
  if(o.material)o.material.dispose();}
 spheres=new THREE.InstancedMesh(
  new THREE.SphereGeometry(1,degradeStep>=3?7:9,degradeStep>=3?5:7),
  new THREE.MeshStandardMaterial({roughness:0.5,metalness:0.0}),
  N);
 spheres.frustumCulled=false;
 for(let i=0;i<N;i++){setSphere(i,baseScale[i]);
  _c.setRGB(baseCol[i*3],baseCol[i*3+1],baseCol[i*3+2]);
  spheres.setColorAt(i,_c);}
 spheres.instanceMatrix.needsUpdate=true;
 if(spheres.instanceColor)spheres.instanceColor.needsUpdate=true;
 group.add(spheres);
 /* every link, one draw */
 const epos=new Float32Array(totalEdges*6);let w=0;
 for(let i=0;i<N;i++){const a=adj[i];
  for(let k=0;k<a.length;k+=2){const j=a[k];if(j<=i)continue;
   epos[w++]=pos[i*3];epos[w++]=pos[i*3+1];epos[w++]=pos[i*3+2];
   epos[w++]=pos[j*3];epos[w++]=pos[j*3+1];epos[w++]=pos[j*3+2];}}
 const egeo=new THREE.BufferGeometry();
 egeo.setAttribute('position',new THREE.BufferAttribute(epos.subarray(0,w),3));
 edgeObj=new THREE.LineSegments(egeo,new THREE.LineBasicMaterial(
  {color:0x8fb4d6,transparent:true,opacity:0.09,depthWrite:false}));
 edgeObj.frustumCulled=false;group.add(edgeObj);
 hiLines=dynLines(HI_MAX,0xf4c95d,0.95);group.add(hiLines);
 waveLines=dynLines(WAVE_MAX,0xffd27a,0.9);group.add(waveLines);
 shell=new THREE.Mesh(new THREE.SphereGeometry(1,36,24),
  new THREE.MeshBasicMaterial({color:0xf4c95d,transparent:true,opacity:0,
   side:THREE.BackSide,depthWrite:false}));
 shell.visible=false;group.add(shell);
 buildLabels();
 graphCounts={nodes:totalNodes,edges:totalEdges};
 document.getElementById('scenecount').innerHTML=
  `<b>${graphCounts.nodes.toLocaleString()}</b> spheres drawn · `+
  `<b>${graphCounts.edges.toLocaleString()}</b> links drawn`;
 document.getElementById('growth').textContent=
  ` Drawing ${graphCounts.nodes.toLocaleString()} word spheres and `+
  `${graphCounts.edges.toLocaleString()} links — every word that `+
  `passes the filler filter, nothing sampled. The totals above `+
  `(${canonicalNodes.toLocaleString()} words, `+
  `${canonicalEdges.toLocaleString()} links) are the same `+
  `canonical count this graph payload carries.`;
 const counts={};fieldIdx.forEach(f=>counts[fields[f]]=(counts[fields[f]]||0)+1);
 document.getElementById('legendbar').innerHTML=
  Object.entries(counts).sort((a,b)=>b[1]-a[1]).slice(0,9)
  .map(([f])=>`<span><i style="background:${fieldColor(f)}"></i>${esc(f)}</span>`)
  .join('');
 hubIdx=degree.map((d,i)=>[d+visits[i]*2,i])
  .sort((a,b)=>b[0]-a[0]).slice(0,40).map(x=>x[1]);
 loadedAt=Date.now();
 if(selectedIdx>=0)showLinks(selectedIdx);
}

/* labels: a small sprite pool — hubs when far, the selected
   word and its neighbours when close */
const labelPool=[];
function buildLabels(){
 labelPool.length=0;
 for(let i=0;i<40;i++){
  const c=document.createElement('canvas');c.width=320;c.height=80;
  const tex=new THREE.CanvasTexture(c);
  const sp=new THREE.Sprite(new THREE.SpriteMaterial(
   {map:tex,transparent:true,depthWrite:false}));
  sp.visible=false;sp.userData={canvas:c,tex,word:''};
  group.add(sp);labelPool.push(sp);
 }
 refreshLabels();
}
function drawLabel(sp,word){
 if(sp.userData.word===word)return;sp.userData.word=word;
 const g=sp.userData.canvas.getContext('2d');
 g.clearRect(0,0,320,80);g.font='600 34px system-ui';g.textAlign='center';
 g.shadowColor='rgba(6,18,32,.9)';g.shadowBlur=7;
 g.fillStyle='rgba(250,247,240,.96)';g.fillText(word,160,50);
 sp.userData.tex.needsUpdate=true;
}
let selectedIdx=-1,hubIdx=[],labelCap=26;
function refreshLabels(){
 if(!labelPool.length||!N)return;
 let want=[];
 if(selectedIdx>=0){
  want=[selectedIdx];
  const nb=[];const a=adj[selectedIdx];
  for(let k=0;k<a.length;k+=2)nb.push([a[k],a[k+1]]);
  nb.sort((x,y)=>y[1]-x[1]);
  want=want.concat(nb.slice(0,Math.max(0,labelCap-1)).map(x=>x[0]));
 }else if(cam.dist<1500){
  want=hubIdx.slice(0,labelCap);
 }
 labelPool.forEach((sp,i)=>{
  if(i>=want.length){sp.visible=false;return;}
  const idx=want[i];drawLabel(sp,names[idx]);
  sp.position.set(pos[idx*3],pos[idx*3+1]+baseScale[idx]+4.5,pos[idx*3+2]);
  sp.visible=true;sp.userData.idx=idx;
 });
}

/* camera: target + spherical, logarithmic infinite zoom */
const cam={target:new THREE.Vector3(),theta:0.6,phi:1.12,dist:920};
let fly=null,autoTurn=true,lastTouch=0;
function applyCam(){
 const sp=Math.sin(cam.phi);
 camera.position.set(
  cam.target.x+cam.dist*sp*Math.sin(cam.theta),
  cam.target.y+cam.dist*Math.cos(cam.phi),
  cam.target.z+cam.dist*sp*Math.cos(cam.theta));
 camera.lookAt(cam.target);
 camera.near=Math.max(0.05,cam.dist/4000);
 camera.far=Math.max(9000,cam.dist*8);
 camera.updateProjectionMatrix();
}
function flyTo(worldPos,dist,ms=1100){hideTip();
 fly={t0:performance.now(),ms,
  fromT:cam.target.clone(),toT:worldPos.clone(),
  fromD:cam.dist,toD:dist};
 lastTouch=performance.now();
}
function worldPos(i){return new THREE.Vector3(pos[i*3],pos[i*3+1],pos[i*3+2])
 .applyMatrix4(group.matrixWorld);}
function resetView(){selectedIdx=-1;showLinks(-1);refreshLabels();hideTip();
 flyTo(new THREE.Vector3(),920);}
function toggleRotate(){autoTurn=!autoTurn;
 document.getElementById('rotbtn').textContent=
  autoTurn?'Pause turn':'Resume turn';}

/* picking: nearest sphere to the pointer ray, in group space */
const _ray=new THREE.Raycaster(),_inv=new THREE.Matrix4();
function pick(e){
 if(!N)return -1;
 const r=renderer.domElement.getBoundingClientRect();
 if(e.clientX<r.left||e.clientX>r.right||
    e.clientY<r.top||e.clientY>r.bottom)return -1;
 _ray.setFromCamera(new THREE.Vector2(
  ((e.clientX-r.left)/r.width)*2-1,
  -((e.clientY-r.top)/r.height)*2+1),camera);
 group.updateMatrixWorld();
 _inv.copy(group.matrixWorld).invert();
 const o=_ray.ray.origin.clone().applyMatrix4(_inv);
 const d=_ray.ray.direction.clone().transformDirection(_inv);
 /* hoisted locals + division only for points already inside
    the current best cone: this scans every sphere on hover */
 const ox=o.x,oy=o.y,oz=o.z,dx=d.x,dy=d.y,dz=d.z,P=pos,S=baseScale;
 let best=-1,bestScore=1;
 for(let i=0,j=0;i<N;i++,j+=3){
  const px=P[j]-ox,py=P[j+1]-oy,pz=P[j+2]-oz;
  const t=px*dx+py*dy+pz*dz;if(t<0)continue;
  const cx=px-dx*t,cy=py-dy*t,cz=pz-dz*t;
  const dist2=cx*cx+cy*cy+cz*cz;
  const thresh=S[i]*1.5+t*0.014;
  if(dist2<bestScore*thresh*thresh){
   bestScore=dist2/(thresh*thresh);best=i;}
 }
 return best;
}

function showLinks(idx){
 if(!hiLines)return;
 const attr=hiLines.geometry.attributes.position;let w=0;
 if(idx>=0){
  const nb=[];const a=adj[idx];
  for(let k=0;k<a.length;k+=2)nb.push([a[k],a[k+1]]);
  nb.sort((x,y)=>y[1]-x[1]);
  for(const[j]of nb.slice(0,HI_MAX)){
   attr.array[w++]=pos[idx*3];attr.array[w++]=pos[idx*3+1];
   attr.array[w++]=pos[idx*3+2];attr.array[w++]=pos[j*3];
   attr.array[w++]=pos[j*3+1];attr.array[w++]=pos[j*3+2];
  }
 }
 hiLines.geometry.setDrawRange(0,w/3);attr.needsUpdate=true;
}
function selectWord(idx,flyDist){
 if(idx<0)return;selectedIdx=idx;showLinks(idx);refreshLabels();
 flyTo(worldPos(idx),flyDist||Math.min(cam.dist,64));
 inspect(names[idx]);
}

/* pointer controls: rotate / pan / pinch / wheel zoom */
const cvs=renderer.domElement;
const pointers=new Map();let dragMoved=0,pinchD=0,hoverEv=null,hoverAt=0,hoverIdx=-1;
function hideTip(){hoverEv=null;hoverIdx=-1;tip.style.display='none';box.style.cursor='grab';}
box.addEventListener('pointermove',e=>{if(e.target!==cvs)hideTip();});
box.addEventListener('pointerleave',hideTip);
cvs.addEventListener('pointerdown',e=>{
 cvs.setPointerCapture(e.pointerId);
 pointers.set(e.pointerId,{x:e.clientX,y:e.clientY,
  pan:e.shiftKey||e.button===2||e.button===1});
 dragMoved=0;lastTouch=performance.now();fly=null;hideTip();
 if(pointers.size===2){const p=[...pointers.values()];
  pinchD=Math.hypot(p[0].x-p[1].x,p[0].y-p[1].y);}
});
cvs.addEventListener('pointermove',e=>{
 hoverEv=e;
 const p=pointers.get(e.pointerId);
 if(!p)return;
 const dx=e.clientX-p.x,dy=e.clientY-p.y;
 dragMoved+=Math.abs(dx)+Math.abs(dy);
 p.x=e.clientX;p.y=e.clientY;lastTouch=performance.now();
 if(pointers.size===2){
  const q=[...pointers.values()];
  const d=Math.hypot(q[0].x-q[1].x,q[0].y-q[1].y);
  if(pinchD>0&&d>0)cam.dist=clampDist(cam.dist*pinchD/d);
  pinchD=d;return;
 }
 if(p.pan){
  const s=cam.dist*0.0011;
  const right=new THREE.Vector3().setFromMatrixColumn(camera.matrix,0);
  const up=new THREE.Vector3().setFromMatrixColumn(camera.matrix,1);
  cam.target.addScaledVector(right,-dx*s).addScaledVector(up,dy*s);
 }else{
  cam.theta-=dx*0.0052;
  cam.phi=Math.min(3.05,Math.max(0.09,cam.phi-dy*0.0052));
 }
});
function endPointer(e){
 const wasClick=pointers.size===1&&dragMoved<6;
 pointers.delete(e.pointerId);
 if(wasClick){const idx=pick(e);if(idx>=0)selectWord(idx);}
 lastTouch=performance.now();
}
cvs.addEventListener('pointerup',endPointer);
cvs.addEventListener('pointercancel',e=>pointers.delete(e.pointerId));
cvs.addEventListener('contextmenu',e=>e.preventDefault());
cvs.addEventListener('dblclick',e=>{const idx=pick(e);
 if(idx>=0)selectWord(idx,16);});
function clampDist(d){return Math.min(6000,Math.max(3,d));}
box.addEventListener('wheel',e=>{e.preventDefault();hideTip();
 cam.dist=clampDist(cam.dist*Math.exp(e.deltaY*0.00135));
 lastTouch=performance.now();fly=null;},{passive:false});

function hover(){
 if(!hoverEv||pointers.size||fly){if(tip.style.display!=='none')hideTip();return;}
 const now=performance.now();if(now-hoverAt<90)return;hoverAt=now;
 /* re-pick every tick: auto-rotation moves spheres under a still
    pointer, so a cached word would go stale/mismatched */
 const idx=pick(hoverEv);
 if(idx>=0){
  const r=box.getBoundingClientRect();
  if(idx!==hoverIdx){hoverIdx=idx;
   tip.innerHTML=`<b>${esc(names[idx])}</b> · ${esc(fields[fieldIdx[idx]])}<br>`+
    `${degree[idx]} links · lived ${lived[idx]}× · used ${visits[idx]}×`;}
  tip.style.display='block';
  tip.style.left=Math.max(6,Math.min(hoverEv.clientX-r.left+14,
   r.width-tip.offsetWidth-6))+'px';
  tip.style.top=Math.max(6,Math.min(hoverEv.clientY-r.top+12,
   r.height-tip.offsetHeight-6))+'px';
  box.style.cursor='pointer';
 }else{hoverIdx=-1;tip.style.display='none';box.style.cursor='grab';}
}

/* activation wave: a task lights the mind hop by hop */
let wave=null,lastActSeq=-1;
const GOLD=[1.0,0.78,0.28],WHITE=[1.0,0.96,0.88];
function startWave(words){
 if(!N||!spheres)return;
 endWave(true);
 const seeds=[...new Set(words.map(w=>idxByName.get(
  String(w).toLowerCase())).filter(i=>i!==undefined))];
 if(!seeds.length)return;
 const hop=new Map(),parent=new Map(),queue=[];
 seeds.forEach(i=>{hop.set(i,0);queue.push(i);});
 let head=0;
 while(head<queue.length&&hop.size<26000){
  const i=queue[head++],h=hop.get(i);
  if(h>=7)continue;
  const a=adj[i];
  for(let k=0;k<a.length;k+=2){const j=a[k];
   if(!hop.has(j)){hop.set(j,h+1);parent.set(j,i);queue.push(j);
    if(hop.size>=26000)break;}}
 }
 const levels=[...hop.entries()].sort((a,b)=>a[1]-b[1]);
 const cen=new THREE.Vector3();
 seeds.forEach(i=>cen.add(new THREE.Vector3(
  pos[i*3],pos[i*3+1],pos[i*3+2])));
 cen.divideScalar(seeds.length);
 wave={t0:performance.now(),levels,parent,seeds,lit:new Set(),
       edgeW:0,centroid:cen,fading:false,next:0};
 shell.position.copy(cen);shell.visible=true;
 const attr=waveLines.geometry.attributes.position;
 waveLines.geometry.setDrawRange(0,0);attr.needsUpdate=true;
 lastTouch=performance.now();
}
function endWave(instant){
 if(!wave)return;
 for(const i of wave.lit){
  _c.setRGB(baseCol[i*3],baseCol[i*3+1],baseCol[i*3+2]);
  spheres.setColorAt(i,_c);setSphere(i,baseScale[i]);
 }
 if(spheres.instanceColor)spheres.instanceColor.needsUpdate=true;
 spheres.instanceMatrix.needsUpdate=true;
 waveLines.geometry.setDrawRange(0,0);
 shell.visible=false;wave=null;
}
function stepWave(now){
 if(!wave)return;
 const el=(now-wave.t0)/1000;
 const hopFloat=el/0.42;               /* one hop every .42s */
 const attr=waveLines.geometry.attributes.position;
 let dirty=false,matrixDirty=false;
 while(wave.next<wave.levels.length&&wave.levels[wave.next][1]<=hopFloat){
  const[i,h]=wave.levels[wave.next++];
  if(wave.lit.has(i))continue;
  wave.lit.add(i);dirty=true;
  const t=Math.max(0,1-h/7);
  _c.setRGB(baseCol[i*3]+(GOLD[0]-baseCol[i*3])*t,
            baseCol[i*3+1]+(GOLD[1]-baseCol[i*3+1])*t,
            baseCol[i*3+2]+(GOLD[2]-baseCol[i*3+2])*t);
  if(h===0)_c.setRGB(WHITE[0],WHITE[1],WHITE[2]);
  spheres.setColorAt(i,_c);
  if(h===0){setSphere(i,baseScale[i]*2.1);matrixDirty=true;}
  const p=wave.parent.get(i);
  if(p!==undefined&&wave.edgeW<WAVE_MAX*6){
   let w=wave.edgeW;
   attr.array[w++]=pos[p*3];attr.array[w++]=pos[p*3+1];
   attr.array[w++]=pos[p*3+2];attr.array[w++]=pos[i*3];
   attr.array[w++]=pos[i*3+1];attr.array[w++]=pos[i*3+2];
   wave.edgeW=w;
  }
 }
 if(dirty){
  if(spheres.instanceColor)spheres.instanceColor.needsUpdate=true;
  if(matrixDirty)spheres.instanceMatrix.needsUpdate=true;
  waveLines.geometry.setDrawRange(0,wave.edgeW/3);
  attr.needsUpdate=true;
 }
 const grow=Math.min(1,el/3.4);
 shell.scale.setScalar(24+grow*560);
 shell.material.opacity=0.13*(1-grow)+0.02;
 if(el>4.6){ /* fade home */
  const f=Math.min(1,(el-4.6)/1.1);
  for(const i of wave.lit){
   _c.setRGB(baseCol[i*3],baseCol[i*3+1],baseCol[i*3+2]);
   spheres.getColorAt(i,_fc);_fc.lerp(_c,0.14);
   spheres.setColorAt(i,_fc);
  }
  if(spheres.instanceColor)spheres.instanceColor.needsUpdate=true;
  waveLines.material.opacity=0.9*(1-f);
  shell.material.opacity*=0.9;
  if(f>=1){waveLines.material.opacity=0.9;endWave(true);}
 }
}
async function pollActivation(){
 try{
  const a=await (await ofetch('/activation')).json();
  if(lastActSeq<0){lastActSeq=a.seq;
   if(a.seq&&Date.now()/1000-a.ts<12&&sceneOnScreen)
    startWave([...(a.activated||[]),...(a.associates||[])]);
   return;}
  if(a.seq>lastActSeq){lastActSeq=a.seq;
   if(sceneOnScreen)
    startWave([...(a.activated||[]),...(a.associates||[])]);
   if(a.task)showTaskResult(a.agent,a.task,a.idea,'');
  }
 }catch(e){}
}
function showTaskResult(agent,task,idea,root){
 const el=document.getElementById('taskout');
 el.innerHTML=`<div class="answer" style="display:block">
  <span class="src">${esc(agent||'mind')}</span><b>${esc(task)}</b>`+
  ((root&&idea)?`<div style="margin-top:6px">Underneath it
   sits <b>${esc(root)}</b>; the mind points toward
   <b>${esc(idea)}</b>.</div>`
   :idea?`<div style="margin-top:6px">The mind points toward
   <b>${esc(idea)}</b>.</div>`
   :root?`<div class="meta">Underneath it sits
   ${esc(root)}, no direction yet.</div>`:'')+
  `</div>`;
}
async function giveTask(){
 const inp=document.getElementById('taskin');
 const task=inp.value.trim();if(!task)return;
 inp.value='';showTaskResult('dashboard',task,'thinking…','');
 try{
  let d=await (await ofetch('/agent/task?agent=dashboard&wait=50&task='+
   encodeURIComponent(task))).json();
  /* the poll URL carries its own per-job token, so polling works
     keyless; bounded so a stuck job cannot loop forever */
  for(let tries=0;d.status==='thinking'&&d.poll&&tries<40;tries++){
   await new Promise(r=>setTimeout(r,1500));
   d=await (await ofetch(d.poll)).json();
  }
  if(d.status==='thinking'){
   showTaskResult('dashboard',task,'thinking…','');
   return;
  }
  const inner=d.inner_state||{};
  startWave([...(d.activated||[]),
   ...((inner.associations||[]).map(a=>a.word))]);
  const sk=(inner.idea_skeletons||[])[0]||{};
  showTaskResult('dashboard',task,sk.core_concept||d.new_idea||'',
   (inner.problem_root||{}).real_need_underneath||'');
  const a=await (await ofetch('/activation')).json();
  lastActSeq=Math.max(lastActSeq,a.seq);
  refresh().catch(()=>{});
 }catch(e){showTaskResult('dashboard',task,'mind unreachable — try again','');}
}

/* render loop: breathing rhythm, fly tween, fps auto-degrade.
   Paused entirely while the tab is hidden or the globe is
   offscreen — no render, no hover picking, no wave stepping. */
let frames=0,fpsAt=performance.now(),degradeStep=0,goodWindows=0;
let pageVisible=!document.hidden,sceneOnScreen=true,pausedAt=0;
box.dataset.quality='0';
if('IntersectionObserver'in window){
 new IntersectionObserver(es=>{
  sceneOnScreen=es[0].isIntersecting;
  if(!sceneOnScreen)hideTip();
 },{rootMargin:'80px'}).observe(box);
}
document.addEventListener('visibilitychange',()=>{
 pageVisible=!document.hidden;
 if(pageVisible){refresh().catch(()=>{});pollActivation();}
});
function applyQuality(){
 pixelCap=degradeStep>=2?1:degradeStep===1?
  Math.min(basePixelCap,1.25):basePixelCap;
 renderer.setPixelRatio(pixelCap);sizedW=0;resize();
 labelCap=degradeStep>=3?12:26;refreshLabels();
 if(spheres&&degradeStep>=3&&spheres.geometry.parameters.widthSegments!==7){
  spheres.geometry.dispose();
  spheres.geometry=new THREE.SphereGeometry(1,7,5);}
 if(spheres&&degradeStep<3&&spheres.geometry.parameters.widthSegments!==9){
  spheres.geometry.dispose();
  spheres.geometry=new THREE.SphereGeometry(1,9,7);}
 box.dataset.quality=String(degradeStep);
}
function animate(){
 requestAnimationFrame(animate);
 const now=performance.now();
 if(!pageVisible||!sceneOnScreen){
  if(!pausedAt)pausedAt=now;
  frames=0;fpsAt=now;return;
 }
 if(pausedAt){
  const shift=now-pausedAt;pausedAt=0;
  if(wave)wave.t0+=shift;
  if(fly)fly.t0+=shift;
  lastTouch+=shift;frames=0;fpsAt=now;
 }
 if(fly){
  const t=Math.min(1,(now-fly.t0)/fly.ms);
  const e=1-Math.pow(1-t,3);
  cam.target.lerpVectors(fly.fromT,fly.toT,e);
  cam.dist=fly.fromD*Math.pow(fly.toD/fly.fromD,e);
  if(t>=1)fly=null;
 }
 if(autoTurn&&!pointers.size&&now-lastTouch>6000)group.rotation.y+=0.00085;
 group.scale.setScalar(1+Math.sin(now/2400)*0.007); /* breathing */
 applyCam();hover();stepWave(now);
 /* fog scaled to zoom: far cloud fades into the deep backdrop
    when inside the mind instead of washing pale; whole-mind
    view keeps the original gentle depth cueing */
 const fogT=Math.min(0.006,Math.max(0.000028,0.065/cam.dist));
 scene.fog.density+=(fogT-scene.fog.density)*0.08;
 if(edgeObj){const cap=degradeStep>=2?0.05:0.09;
  const eT=Math.min(cap,cam.dist<120?0.04:cam.dist<420?0.065:0.09);
  edgeObj.material.opacity+=(eT-edgeObj.material.opacity)*0.08;}
 const labelScale=Math.max(9,cam.dist*0.052);
 for(const sp of labelPool)if(sp.visible)
  sp.scale.set(labelScale,labelScale/4,1);
 renderer.render(scene,camera);
 frames++;
 if(now-fpsAt>2400){
  const fps=frames*1000/(now-fpsAt);frames=0;fpsAt=now;
  box.dataset.fps=String(Math.round(fps));
  if(fps<24&&degradeStep<3){
   /* 1: pixel ratio 1.25 · 2: pixel ratio 1 + fainter edges ·
      3: coarser spheres + fewer labels. One step per window. */
   degradeStep++;goodWindows=0;applyQuality();
  }else if(fps>55&&degradeStep>0){
   /* wide hysteresis (degrade <24, recover >55 sustained) so
      quality cannot flap on a borderline machine */
   if(++goodWindows>=3){degradeStep--;goodWindows=0;applyQuality();}
  }else goodWindows=0;
 }
}
let sizedW=0,sizedH=0;
function resize(){
 const w=box.clientWidth,h=box.clientHeight;
 if(!w||!h||(w===sizedW&&h===sizedH))return;
 sizedW=w;sizedH=h;
 camera.aspect=w/h;renderer.setSize(w,h);applyCam();
}
/* Panel height fits the viewport at load: measure where the globe
   actually starts (header + stat cards + panel heading above it)
   and size it so its bottom edge — the task bar — is on screen.
   Capped at the full 650px on tall screens, floored so the mind
   stays usable on short ones. Document-top based, so scrolling
   never resizes it. */
function fitScene(){
 const docTop=box.getBoundingClientRect().top+window.scrollY;
 const avail=window.innerHeight-docTop-14;
 const h=Math.round(Math.max(320,Math.min(650,avail)));
 if(Math.abs(box.clientHeight-h)>2)box.style.height=h+'px';
 resize();
}
let resizeQueued=false;
addEventListener('resize',()=>{
 if(resizeQueued)return;resizeQueued=true;
 requestAnimationFrame(()=>{resizeQueued=false;fitScene();});
});

async function loadGraph(){
 const g=await (await ofetch('/graph/full')).json();
 layout(g);buildScene();resize();
}
let lastStatusNodes=null;
async function maybeReload(){
 /* never rebuild the whole mind on a timer: only when it has
    genuinely grown, or every five minutes. Growth is status-vs-
    its-own-last-value: status and graph totals now share one
    canonical snapshot, so growth is real growth; comparing
    status to itself still avoids a rebuild while a
    stale-while-revalidate refresh lands. */
 try{
  const s=await (await ofetch('/status')).json();
  const n=(s.counts||{}).nodes||0;
  const grew=lastStatusNodes!==null&&Math.abs(n-lastStatusNodes)>25;
  lastStatusNodes=n;
  if(grew||Date.now()-loadedAt>300000)await loadGraph();
 }catch(e){}
}

/* ================= panels ================= */
let inspectSeq=0;
function inspectLocal(name){
 /* Everything the graph payload already carries — no fetch, so a
    click always populates the inspector at once and a keyless
    page never touches the owner-locked /word route. */
 const el=document.getElementById('detail');
 if(!N){el.innerHTML=`<b>${esc(name)}</b><div class="meta">`+
   `The mind is still loading — try again in a moment.</div>`;return -1;}
 const idx=idxByName.get(String(name).toLowerCase());
 if(idx===undefined){el.innerHTML=`<b>${esc(name)}</b>`+
   `<div class="meta">Not in the sphere graph — not learned yet, `+
   `or a filtered filler word.</div>`;return -1;}
 const nb=[];const a=adj[idx];
 for(let k=0;k<a.length;k+=2)nb.push([a[k],a[k+1]]);
 nb.sort((x,y)=>y[1]-x[1]);
 el.innerHTML=`<div style="font-size:21px;font-weight:720;color:var(--ink)">${esc(names[idx])}
   <span class="meta">· ${esc(fields[fieldIdx[idx]])}</span></div>
  <div class="item"><b>${degree[idx]}</b> connections ·
   lived <b>${lived[idx]}</b>× · used <b>${visits[idx]}</b>×</div>
  <div><b>Strongest links</b><br>`+
  (nb.slice(0,24).map(([j,w])=>`<span class="tag" data-w="${esc(names[j])}">${esc(names[j])} · ${num(w,1)}</span>`).join('')
   ||'<span class="meta">none yet</span>')+`</div>`;
 return idx;
}
async function inspect(name){
 const el=document.getElementById('detail');
 const panel=document.getElementById('inspector-panel');
 if(panel){panel.classList.remove('flash');void panel.offsetWidth;
  panel.classList.add('flash');
  /* stacked layout: the inspector sits below the globe, so a
     tap must bring it into view or the click looks dead */
  if(window.innerWidth<1050)
   panel.scrollIntoView({behavior:'smooth',block:'nearest'});}
 const seq=++inspectSeq;
 const idx=inspectLocal(name);
 if(idx<0)return;
 if(!OWNER_KEY){el.insertAdjacentHTML('beforeend',LOCKED);return;}
 /* owner: enrich with learned/last-used/thoughts; any failure
    keeps the local view and says so instead of blanking it */
 el.insertAdjacentHTML('beforeend',
  '<div class="meta" id="detail-loading">loading memory detail…</div>');
 let d=null;
 try{
  const r=await ofetch('/word/'+encodeURIComponent(names[idx]));
  if(r.ok)d=await r.json();
 }catch(e){}
 if(seq!==inspectSeq)return;
 const loading=document.getElementById('detail-loading');
 if(!d||!d.word){
  if(loading)loading.outerHTML='<div class="locked-note"><span>'+
   'Memory detail unavailable — the owner key was not accepted. '+
   'Showing graph data only.</span></div>';
  return;
 }
 const w=d.word;
 el.innerHTML=`<div style="font-size:21px;font-weight:720;color:var(--ink)">${esc(w.name)}
   <span class="meta">· ${esc(w.field)}</span></div>
  <div class="item"><b>${d.connection_count}</b> connections ·
   thought/used <b>${w.visits}</b> times<br>
   Learned: ${fmt(w.created)}<br>Last used: ${fmt(w.last_used)}<br>
   Novelty: ${Math.round(w.novelty*100)}%</div>
  <div><b>Linked to</b><br>`+
  d.connections.map(c=>`<span class="tag" data-w="${esc(c.name)}">${esc(c.name)} · ${c.weight.toFixed(1)}</span>`).join('')+
  `</div><div style="margin-top:10px"><b>Thoughts with this word</b>`+
  (d.recent_thoughts_with_it.map(t=>
   `<div class="item"><span class="src">${esc(t.kind)}</span>${esc(t.text)}
    <div class="meta">${fmt(t.ts)} · score ${num(t.score)}</div></div>`).join('')
   ||'<div class="meta">none yet</div>')+'</div>';
}
function searchWord(){
 const q=document.getElementById('search').value.trim().toLowerCase();
 if(!q)return;
 const idx=idxByName.get(q);
 if(idx!==undefined)selectWord(idx,42);
 else inspect(q);
}
async function askRecall(){
 const q=document.getElementById('recallq').value.trim();if(!q)return;
 const el=document.getElementById('recallout');el.style.display='block';
 if(!OWNER_KEY){el.innerHTML=LOCKED;return;}
 const r=await (await ofetch('/recall?q='+encodeURIComponent(q))).json();
 if(!r.memories){el.innerHTML=LOCKED;return;}
 el.innerHTML='<b>'+esc(r.answer)+'</b>'+r.memories.slice(1).map(m=>
  `<div class="item"><span class="src">${esc(m.source)}</span>${esc(m.text)}
   <div class="meta">${fmt(m.ts)}</div></div>`).join('');
}
async function refresh(){
 const s=await (await ofetch('/status')).json();
 const sc=s.counts||s.graph||{};
 document.getElementById('stats').innerHTML=
  [['nodes','Words known',sc.nodes],
   ['edges','Memory links',sc.edges],
   ['thoughts','Thoughts thought',sc.thoughts],
   ['character','Character',s.character],
   ['mood','Mood',typeof s.feelings==='string'?s.feelings:(s.mood_words||'')]]
  .map(([id,k,v])=>`<div class="stat" data-stat="${id}"><b>${esc(
   typeof v==='number'?v.toLocaleString():v)}</b><span>${esc(k)}</span></div>`).join('');
 fitScene();
 const recent=s.recent_thoughts||[];const latest=recent[0];
 document.getElementById('now').innerHTML=latest?
  `<div class="chain">${esc((latest.chain||[]).length?latest.chain.join(' → '):latest.text)}</div>
   <div class="meta">${esc(latest.kind)} · judge score ${num(latest.score)} · ${fmt(latest.ts)}</div>`
  :'waking up…';
 document.getElementById('livetext').textContent=
  (()=>{const a=s.activity||(s.current_activity?
   s.current_activity.activity:'thinking');
   return 'awake, '+a+' as the '+s.character;})();
 const needs=(s.homeostasis||{}).needs||{};
 document.getElementById('mood').innerHTML=
  `<i>“${esc(typeof s.feelings==='string'?s.feelings:(s.expression||''))}”</i>`+
  Object.entries(needs).map(([k,v])=>
   `<div class="meta" style="margin-top:8px">${esc(k)} · ${Math.round(v*100)}%</div>
    <div class="bar"><i style="width:${Math.round(v*100)}%"></i></div>`).join('')+
  `<div class="meta">Top need: ${esc((s.homeostasis||{}).top_need||'')}</div>`;
 document.getElementById('recent').innerHTML=recent.map(t=>
  `<div class="item"><span class="src">${esc(t.kind)}</span>${esc(t.text)}
   <div class="meta">score ${num(t.score)} · ${fmt(t.ts)}</div></div>`).join('');
 const dv=s.sentence_dive;const ws=s.workspace||{};
 document.getElementById('dive').innerHTML=(dv&&dv.chain&&dv.chain.length)?
  dv.chain.map(n=>`<div class="item" style="margin-left:${n.depth*18}px">${esc(n.sentence)}
    <div class="meta">depth ${n.depth}${n.focus?' · dived into “'+esc(n.focus)+'”':''}</div></div>`).join('')
  +`<div class="meta">${dv.sentences_thought} sentences thought · max depth ${dv.max_depth} · ${dv.backtracks} backtracks</div>`
  :(ws.slots&&ws.slots.length?ws.slots.map(x=>`<div class="item"><span class="src">${esc(x.name)}</span>need ${esc(x.need)} · salience ${pct(x.salience)}<div class="meta">prediction error ${pct(x.prediction_error)} · novelty ${pct(x.novelty)}</div></div>`).join(''):'<div class="meta">Waking up…</div>');
 const pr=await (await ofetch('/processes')).json();
 document.getElementById('processes').innerHTML=
  Object.entries(pr.processes||{}).map(([k,v])=>
   `<div class="item"><span class="src">${esc(k)}</span>
    ${esc(v.doing)}<div class="meta">${v.beats} beats · since ${fmt(v.since)}</div></div>`
  ).join('');
 const epPanel=document.getElementById('episodes-panel');
 if(!OWNER_KEY){document.getElementById('episodes').innerHTML=LOCKED;
  if(epPanel)epPanel.classList.add('compact');return;}
 const ep=await (await ofetch('/episodes?limit=14')).json();
 if(epPanel)epPanel.classList.toggle('compact',!ep.episodes);
 document.getElementById('episodes').innerHTML=!ep.episodes?LOCKED
  :ep.episodes.length?ep.episodes.map(m=>
   `<div class="item"><span class="src">${esc(m.source)}</span>${esc(m.text)}
    <div class="meta">seen ${fmt(m.ts)}${m.person?' · with '+esc(m.person):''}</div></div>`).join('')
  :'<div class="meta">Nothing seen yet — press “Look at the world”.</div>';
}
async function act(url,method='GET'){
 if(method!=='GET'&&!OWNER_KEY){
  document.getElementById('out').innerHTML=LOCKED;return;}
 const r=await (await ofetch(url,{method})).json();
 document.getElementById('out').innerHTML=
  '<div class="chain" style="margin-top:8px">'+
  esc(r.chain?r.chain.join(' → '):(r.idea||r.summary||
   (r.items||[]).join(' · ')||JSON.stringify(r)))+'</div>'+
  '<div class="meta">'+esc(r.silent&&r.silent_reason?
   r.silent_reason:(r.why||r.thought||''))+
  (r.feasibility?' · feasibility: '+esc(r.feasibility.label)+' — '+esc(r.feasibility.why):'')+
  (r.logic?' · logic confidence '+pct(r.logic.confidence):'')+'</div>';
 refresh().catch(()=>{});
}
document.addEventListener('click',e=>{
 const t=e.target.closest('[data-w]');
 if(t){const idx=idxByName.get(t.dataset.w.toLowerCase());
  if(idx!==undefined)selectWord(idx,42);else inspect(t.dataset.w);}
});
fitScene();animate();
loadGraph().then(()=>pollActivation())
 .catch(()=>setTimeout(()=>loadGraph().catch(()=>{}),3000));
refresh().catch(()=>setTimeout(refresh,3000));
setInterval(()=>{if(!document.hidden)refresh().catch(()=>{});},4000);
setInterval(()=>{if(!document.hidden)pollActivation();},2000);
setInterval(()=>{if(!document.hidden)maybeReload();},60000);
</script></body></html>
"""


_html_cache = {}


def dashboard_html(app_name, tagline):
    # The template is static per (name, tagline): render once,
    # serve the same string on every poll instead of re-scanning
    # ~49KB of HTML per request.
    key = (app_name, tagline)
    hit = _html_cache.get(key)
    if hit is None:
        hit = (_TEMPLATE.replace("__APP_NAME__", app_name)
               .replace("__TAGLINE__", tagline))
        _html_cache.clear()
        _html_cache[key] = hit
    return hit
