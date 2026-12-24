"""FastAPI door: any agent connects here and gets a mind."""
import asyncio, random, secrets, time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from config import APP_NAME, APP_TAGLINE, VERSION, SENSE_EVERY, DREAM_EVERY, THINK_MIN_SECONDS, THINK_MAX_SECONDS
from store import Store
from mind import Mind, CHARACTERS
from senses import run_sense, SENSES
from dashboard import dashboard_html

store = Store()
mind = Mind(store)
store.set_state("awake_since", time.time())
_sense_index = 0


async def heartbeat():
    """Continuous living stream: the mind never sits idle.

    Every few seconds it thinks, imagines, wanders, reflects or
    feels grateful — by itself. Senses rotate through the world.
    Nobody has to say "think" or "imagine".
    """
    global _sense_index
    last = {"sense": 0, "dream": time.time()}
    while True:
        now = time.time()
        try:
            if now - last["sense"] >= SENSE_EVERY:
                store.set_state("current_activity",
                                {"activity": "looking at the world",
                                 "ts": now})
                await asyncio.to_thread(run_sense, mind, _sense_index)
                _sense_index += 1
                last["sense"] = now
            await asyncio.to_thread(mind.live_tick)
            if now - last["dream"] >= DREAM_EVERY:
                mind.dream()
                last["dream"] = now
        except Exception:
            pass  # a heartbeat never dies because one sense failed
        await asyncio.sleep(random.uniform(THINK_MIN_SECONDS,
                                           THINK_MAX_SECONDS))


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
    source: str = 'agent'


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
    return mind.observe(body.text, person=body.person,
                        source=getattr(body, 'source', 'agent'))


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


@app.get("/episodes")
def episodes(limit: int = 30):
    """What the mind has seen, and from which source."""
    return {"count": store.episode_count(),
            "episodes": store.recent_episodes(limit)}


@app.get("/recall")
def recall(q: str):
    """Ask the mind: have you seen this? Where?"""
    return mind.recall(q)


@app.get("/graph")
def graph(limit: int = 220):
    """The neural network: words, connections, usage, timestamps."""
    return store.graph(limit=limit)


@app.get("/word/{name}")
def word(name: str):
    """One word: connections, learned when, last used, thoughts."""
    detail = store.word_detail(name)
    if not detail:
        raise HTTPException(404, f"'{name}' not learned yet")
    return detail


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return dashboard_html(APP_NAME, APP_TAGLINE)
