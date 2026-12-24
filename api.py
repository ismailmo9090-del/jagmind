"""FastAPI door: any agent connects here and gets a mind."""
import asyncio, secrets, time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from config import APP_NAME, APP_TAGLINE, VERSION, SENSE_EVERY, WANDER_EVERY, DREAM_EVERY
from store import Store
from mind import Mind, CHARACTERS
from senses import run_sense, SENSES

store = Store()
mind = Mind(store)
store.set_state("awake_since", time.time())
_sense_index = 0


async def heartbeat():
    """The mind's pulse: sense, wander, dream — forever, cheaply."""
    global _sense_index
    last = {"sense": 0, "wander": 0, "dream": 0}
    while True:
        now = time.time()
        try:
            if now - last["sense"] >= SENSE_EVERY:
                await asyncio.to_thread(run_sense, mind, _sense_index)
                _sense_index += 1
                last["sense"] = now
            if now - last["wander"] >= WANDER_EVERY:
                thought = mind.own_thought()
                if thought["score"] < 0.45:
                    mind.imagine()
                last["wander"] = now
            if now - last["dream"] >= DREAM_EVERY:
                mind.dream()
                last["dream"] = now
            mind.decay_mood()
        except Exception:
            pass  # a heartbeat never dies because one sense failed
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(heartbeat())
    yield
    task.cancel()


app = FastAPI(title=APP_NAME, description=APP_TAGLINE, version=VERSION,
              lifespan=lifespan)


class ConnectIn(BaseModel):
    name: str
    role: str = "assistant"
    field: str = "general"
    character: str = "friend"


class ObserveIn(BaseModel):
    text: str
    person: str | None = None


class CharacterIn(BaseModel):
    character: str
    agent_id: int | None = None


class FeedbackIn(BaseModel):
    thought: str
    worked: bool
    note: str = ""


@app.get("/")
def root():
    return {"name": APP_NAME, "tagline": APP_TAGLINE, "version": VERSION,
            "dashboard": "/dashboard", "docs": "/docs"}


@app.post("/connect")
def connect(body: ConnectIn):
    if body.character not in CHARACTERS:
        raise HTTPException(400, f"character must be one of {list(CHARACTERS)}")
    key = secrets.token_hex(16)
    agent_id = store.add_agent(body.name, body.role, body.field,
                               body.character, key)
    mind.set_character(body.character)
    mind.observe(f"{body.name} connected as {body.role} in {body.field}",
                 person=body.name)
    return {"agent_id": agent_id, "api_key": key, "mind": APP_NAME,
            "character": body.character,
            "message": f"{APP_NAME} is awake and fitted to you, {body.name}. "
                       f"I will keep thinking while you sleep."}


@app.post("/observe")
def observe(body: ObserveIn):
    return mind.observe(body.text, person=body.person)


@app.get("/think")
def think(seed: str | None = None, steps: int = 12):
    return mind.wander(seed=seed, steps=steps)


@app.get("/own-thought")
def own_thought():
    """A thought nobody prompted: trigger comes from inside the mind."""
    return mind.own_thought()


@app.get("/imagine")
def imagine(seed: str | None = None):
    return mind.imagine(seed=seed)


@app.post("/character")
def character(body: CharacterIn):
    result = mind.set_character(body.character)
    if not result["ok"]:
        raise HTTPException(400, result["error"])
    if body.agent_id:
        store.set_character(body.agent_id, body.character)
    return result


@app.post("/feedback")
def feedback(body: FeedbackIn):
    mind.observe(body.thought + " " + body.note)
    if body.worked:
        mind.feel(joy=0.06, energy=0.04, curiosity=0.02)
        verdict = "That thought worked. The path that made it grows stronger."
    else:
        mind.feel(calm=-0.02, curiosity=0.05)
        verdict = "That thought failed. Noted — failure is also memory."
    store.save_thought("feedback", f"{body.thought} -> {body.worked}",
                       0.8 if body.worked else 0.2, [])
    return {"ok": True, "verdict": verdict, "mood": mind.mood}


@app.post("/sense")
def sense_now():
    global _sense_index
    result = run_sense(mind, _sense_index)
    _sense_index += 1
    return result


@app.post("/dream")
def dream_now():
    return mind.dream()


@app.get("/feelings")
def feelings():
    return {**mind.feelings.state(),
            "expression": mind.feelings.express(character=mind.character)}


@app.get("/status")
def status():
    return mind.status()


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>{APP_NAME} — live mind</title>
<style>
body{{font-family:system-ui,sans-serif;background:#fdf6e9;color:#243b3a;
margin:0;padding:24px;max-width:860px;margin:auto}}
h1{{color:#0f4c4c}} .card{{background:#fff;border:1.5px solid #ecd9b8;
border-radius:14px;padding:16px 20px;margin:14px 0}}
.chain{{font-size:18px;color:#14666a}} .small{{color:#8a7a63;font-size:13px}}
button{{background:#0f4c4c;color:#fff;border:0;border-radius:10px;
padding:10px 18px;font-size:15px;cursor:pointer;margin-right:8px}}
.bar{{height:10px;background:#f0e2c8;border-radius:6px;overflow:hidden}}
.bar i{{display:block;height:100%;background:#e8a33d}}
</style></head><body>
<h1>{APP_NAME}</h1><p>{APP_TAGLINE}</p>
<div class="card" id="mood">loading…</div>
<div>
<button onclick="act('/own-thought')">Think on your own</button>
<button onclick="act('/think')">Wander</button>
<button onclick="act('/imagine')">Imagine</button>
<button onclick="act('/sense','POST')">Look at the world</button>
<button onclick="act('/dream','POST')">Dream</button>
</div>
<div class="card" id="out">The mind is thinking…</div>
<div class="card"><b>Recent thoughts</b><div id="recent"></div></div>
<script>
async function refresh(){{
  const s = await (await fetch('/status')).json();
  let bars = Object.entries(s.mood).map(([k,v]) =>
    `<div class="small">${{k}} ${{Math.round(v*100)}}%</div>
     <div class="bar"><i style="width:${{v*100}}%"></i></div>`).join('');
  let emo = s.feelings.dominant.map(d =>
    `<div class="small">${{d.emotion}} ${{Math.round(d.intensity*100)}}%</div>
     <div class="bar"><i style="width:${{d.intensity*100}}%"></i></div>`).join('');
  document.getElementById('mood').innerHTML =
    `<b>Character:</b> ${{s.character}} — ${{s.tone}}<br>
     <b>Mood:</b> ${{s.mood_words}}<br><i>“${{s.expression}}”</i><br>
     <b>Feelings:</b>${{emo}}<b>Strongest need:</b> ${{s.feelings.strongest_need}}<br>${{bars}}
     <div class="small">Memory graph: ${{s.graph.nodes}} words,
     ${{s.graph.edges}} links, ${{s.graph.thoughts}} thoughts</div>`;
  document.getElementById('recent').innerHTML = s.recent_thoughts.map(t =>
    `<p class="small">[${{t.kind}} · score ${{t.score}}] ${{t.text}}</p>`).join('');
}}
async function act(url, method='GET'){{
  const r = await (await fetch(url, {{method}})).json();
  document.getElementById('out').innerHTML =
    '<div class="chain">' + (r.chain ? r.chain.join(' → ') :
      (r.idea || r.summary || (r.items||[]).join('<br>') || JSON.stringify(r))) +
    '</div><div class="small">' + (r.thought || '') +
    (r.score!==undefined ? ' · judge score ' + r.score +
      (r.wake_body ? ' · WORTH WAKING THE BODY' : '') : '') + '</div>';
  refresh();
}}
refresh(); setInterval(refresh, 8000);
</script></body></html>"""
