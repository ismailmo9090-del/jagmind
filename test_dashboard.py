"""Dashboard contract tests: fast, no server, no network.

Run: python3 test_dashboard.py
Extracts the inline JS, syntax-checks it with node (when present)
and exercises fitScene / applyQuality / inspectLocal against stubs.
"""
import re
import shutil
import subprocess
import tempfile

from dashboard import dashboard_html

HTML = dashboard_html("JagMind", "tag")
JS = re.findall(r"<script>(.*?)</script>", HTML, re.S)[-1]


def fn(name):
    m = re.search(r"\n(?:async )?function %s\(.*?\n\}\n" % name, JS, re.S)
    assert m, name
    return m.group(0)


# ---- kept promises: real spheres, infinite zoom, wave, task bar
for marker in ("InstancedMesh", "SphereGeometry", "/graph/full",
               "startWave", "giveTask", 'id="taskbar"',
               "backdrop-filter", "clampDist(6000"[:9]):
    assert marker in HTML, marker
assert "Math.min(6000,Math.max(3,d))" in JS  # zoom range kept
assert "THREE.Points" not in HTML

# ---- single source of counts
assert "graphCounts={nodes:totalNodes,edges:totalEdges}" in JS
assert "syncCountCards()" in JS
assert 'data-stat="${id}"' in JS
assert "graphCounts?graphCounts.nodes:sc.nodes" in JS
assert "graphCounts?graphCounts.edges:sc.edges" in JS
# status-vs-graph comparison rebuilt the scene every minute
assert "Math.abs(n-totalNodes)" not in JS
assert "lastStatusNodes" in JS

# ---- keyless inspector: local first, /word only behind the key
inspect_body = fn("inspect")
assert inspect_body.index("inspectLocal(name)") < \
    inspect_body.index("if(!OWNER_KEY)")
assert inspect_body.index("if(!OWNER_KEY)") < \
    inspect_body.index("ofetch('/word/'")
assert "fetch(" not in fn("inspectLocal")
assert "idxByName=new Map(names.map((n,i)=>" \
       "[String(n).toLowerCase(),i]))" in JS

# ---- pause offscreen / hidden, degrade steps
for marker in ("IntersectionObserver", "visibilitychange",
               "if(!document.hidden)refresh()",
               "if(!document.hidden)pollActivation()",
               "box.dataset.quality", "box.dataset.fps",
               "applyQuality()", "goodWindows>=3"):
    assert marker in JS, marker

# ---- layout: viewport fit, compact locked, balance, mobile
for marker in ("fitScene()", "100dvh", "locked-note",
               "panel.compact", 'id="episodes-panel"',
               "scroll-padding-top", "overflow-x:auto"):
    assert marker in HTML, marker
assert HTML.count('id="recent"') == 1
# Recent thoughts sits in the left column (before the right column
# opens with Thinking right now)
assert HTML.index('id="recent"') < HTML.index("Thinking right now")

node = shutil.which("node")
if node:
    with tempfile.NamedTemporaryFile(
            "w", suffix=".js", delete=False) as f:
        f.write(JS)
        path = f.name
    subprocess.run([node, "--check", path], check=True)

    harness = r"""
const assert=require('assert');
// --- fitScene stubs ---
let box={clientHeight:650,dataset:{},
  getBoundingClientRect:()=>({top:box._top})};
box.style={};  // style.height drives clientHeight, as in a browser
Object.defineProperty(box.style,'height',{
  get(){return box._h;},set(v){box._h=v;box.clientHeight=parseInt(v);}});
let window={scrollY:0,innerHeight:800};
let resize=()=>{};
""" + fn("fitScene") + r"""
box._top=237;window.innerHeight=800;fitScene();
assert.strictEqual(box.style.height,'549px');   // task bar on screen
box._top=237;window.innerHeight=1400;fitScene();
assert.strictEqual(box.style.height,'650px');   // tall screen cap
box._top=430;window.innerHeight=500;fitScene();
assert.strictEqual(box.style.height,'320px');   // short screen floor
box._top=215;window.innerHeight=667;fitScene();
assert.strictEqual(box.style.height,'438px');   // phone portrait
window.scrollY=900;box._top=215-900;fitScene(); // scrolled: same size
assert.strictEqual(box.style.height,'438px');

// --- applyQuality stubs ---
let degradeStep=0,basePixelCap=1.5,pixelCap=1.5,sizedW=9,labelCap=26;
let renderer={pr:0,setPixelRatio(v){this.pr=v;}};
let refreshLabels=()=>{};
class SphereGeometry{constructor(r,w,h){this.parameters=
  {radius:r,widthSegments:w,heightSegments:h};}
  dispose(){this.disposed=true;}}
let THREE={SphereGeometry};
let spheres={geometry:new SphereGeometry(1,9,7)};
""" + fn("applyQuality") + r"""
degradeStep=1;applyQuality();
assert.strictEqual(pixelCap,1.25);assert.strictEqual(box.dataset.quality,'1');
degradeStep=2;applyQuality();assert.strictEqual(pixelCap,1);
degradeStep=3;applyQuality();
assert.strictEqual(labelCap,12);
assert.strictEqual(spheres.geometry.parameters.widthSegments,7);
degradeStep=0;applyQuality();                    // recovery restores
assert.strictEqual(pixelCap,1.5);assert.strictEqual(labelCap,26);
assert.strictEqual(spheres.geometry.parameters.widthSegments,9);

// --- inspectLocal stubs: populates with no fetch at all ---
const esc=s=>String(s??'');
const num=(v,d=2)=>Number(v).toFixed(d);
let el={innerHTML:''};
let document={getElementById:()=>el};
let N=3,names=['alpha','beta','gamma'],fields=['mind','life'],
    fieldIdx=[0,1,0],degree=[2,1,1],lived=[3,0,1],visits=[9,2,4],
    adj=[[1,15,2,5],[0,15],[0,5]],
    idxByName=new Map(names.map((n,i)=>[n.toLowerCase(),i]));
""" + fn("inspectLocal") + r"""
assert.strictEqual(inspectLocal('ALPHA'),0);
assert.ok(el.innerHTML.includes('alpha'));
assert.ok(el.innerHTML.includes('beta'));
assert.ok(el.innerHTML.includes('2</b> connections'));
assert.strictEqual(inspectLocal('nope'),-1);
assert.ok(el.innerHTML.includes('Not in the sphere graph'));
N=0;assert.strictEqual(inspectLocal('alpha'),-1);
assert.ok(el.innerHTML.includes('still loading'));
console.log('node harness OK');
"""
    with tempfile.NamedTemporaryFile(
            "w", suffix=".js", delete=False) as f:
        f.write(harness)
        hpath = f.name
    out = subprocess.run([node, hpath],
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "node harness OK" in out.stdout, out.stdout
    print("dashboard JS + harness OK")
else:
    print("dashboard markers OK (node absent, JS checks skipped)")
print("dashboard tests OK")
