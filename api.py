"""FastAPI door: any agent connects here and gets a mind."""
import asyncio, random, secrets, time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from config import APP_NAME, APP_TAGLINE, VERSION
from store import Store
from mind import Mind, CHARACTERS
from senses import run_sense, SENSES
from dashboard import dashboard_html
from agent_gateway import Gateway, log_page
from task_engine import think_task, think_task_fast

from persistence import restore, save as _snap_save, start_autosave
from config import DB_PATH as _DB
restore(_DB)
store = Store()
start_autosave(store.db_path, every=60)
mind = Mind(store)
gateway = Gateway(store.db_path)
store.set_state("awake_since", time.time())
_sense_index = 0


@asynccontextmanager
async def lifespan(app):
    # Six parallel streams: thinking, seeing, hearing, feeling,
    # working, consolidating — all at once, none waiting.
    from parallel import start_parallel
    start_parallel(mind, run_sense, [s.__name__.replace("sense_", "")
                                     for s in SENSES])
    yield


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


@app.get("/sentence-dive")
def sentence_dive():
    """One beat of sentence-first thinking: a whole proposition,
    then a dive into its most charged constituent."""
    return mind.sentence_dive_step()


@app.get("/sentence-chain")
def sentence_chain():
    """The sentence stack (working memory) and recent dive tree."""
    return mind.sentence_dive.chain()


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


_status_cache = {"ts": 0, "data": None}

@app.get("/status")
def status():
    # Full status walks 200+ modules; cache it so dashboard polling
    # every 4s cannot blow the free-tier memory limit.
    now = time.time()
    if _status_cache["data"] is None or now - _status_cache["ts"] > 30:
        _status_cache["data"] = mind.status()
        _status_cache["ts"] = now
        import gc; gc.collect()
    return _status_cache["data"]


@app.get("/life-story")
def life_story():
    """The mind's evolving life story, rebuilt from lived episodes."""
    return mind.life_story()


@app.get("/attachment")
def attachment(person: str | None = None):
    """Internal working models: who is expected to be there."""
    return mind.attachment_model(person)


@app.get("/episodes")
def episodes(limit: int = 30, key: str = ""):
    import os as _os
    owner = _os.environ.get("OWNER_KEY", "")
    if owner and key != owner:
        return {"error": "owner key required for memories"}
    """What the mind has seen, and from which source."""
    return {"count": store.episode_count(),
            "episodes": store.recent_episodes(limit)}


@app.get("/recall")
def recall(q: str):
    """Ask the mind: have you seen this? Where?"""
    return mind.recall(q)


class TaskIn(BaseModel):
    text: str


@app.post("/task")
def add_task(body: TaskIn):
    """Give the mind work; the working stream does it in parallel
    while thinking/seeing/feeling continue untouched."""
    return {"task_id": store.add_task(body.text), "status": "pending"}


@app.get("/tasks")
def list_tasks():
    return {"tasks": store.tasks()}


@app.get("/processes")
def list_processes():
    """The parallel streams, live."""
    from parallel import processes
    return {"processes": processes()}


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


class AgentRegisterIn(BaseModel):
    name: str
    tools: list = []
    permissions: list = []

class CtrlTaskIn(BaseModel):
    agent: str
    goal: str
    budget_steps: int = 50

class AuthorizeIn(BaseModel):
    tool: str
    action: str
    irreversible: bool = False

class StepIn(BaseModel):
    tool: str
    summary: str
    error: bool = False
    progress: float = 0.0
    context_load: float = 0.0

class ClaimIn(BaseModel):
    evidence: str = ""

@app.post("/agents/register")
def agents_register(body: AgentRegisterIn):
    return mind.agent_control.register(body.name, body.tools, body.permissions)

@app.post("/ctrl/tasks")
def ctrl_task(body: CtrlTaskIn):
    return mind.agent_control.start_task(body.agent, body.goal, body.budget_steps)

@app.post("/ctrl/tasks/{task_id}/authorize")
def ctrl_authorize(task_id: int, body: AuthorizeIn):
    return mind.agent_control.authorize(task_id, body.tool, body.action, body.irreversible)

@app.post("/ctrl/tasks/{task_id}/step")
def ctrl_step(task_id: int, body: StepIn):
    return mind.agent_control.report_step(task_id, body.tool, body.summary,
                                          body.error, body.progress, body.context_load)

@app.post("/ctrl/tasks/{task_id}/claim-done")
def ctrl_claim(task_id: int, body: ClaimIn):
    return mind.agent_control.claim_done(task_id, body.evidence)

@app.get("/inner-speech")
def inner_speech(goal: str | None = None):
    """The mind talking itself through a goal."""
    return mind.inner_speech(goal)


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return dashboard_html(APP_NAME, APP_TAGLINE)


# ---------- Agent gateway: body <-> mind, fully logged ----------
class AgentAskIn(BaseModel):
    agent: str = "agent"
    question: str
    context: str = ""

class AgentReportIn(BaseModel):
    agent: str = "agent"
    power: str
    result: str = ""
    worked: bool | None = None

@app.get("/agent/protocol")
def agent_protocol():
    return {
      "how_to_connect": [
        "1. POST /connect {name, role, field, character} -> agent_id + api_key",
        "2. POST /agent/ask {agent, question, context} -> mind guidance",
        "3. Act with your own power/tools, then POST /agent/report "
        "{agent, power, result, worked} -> mind learns from outcome",
        "4. GET /agent/log -> every exchange, visible",
        "5. GET /agent/log-page -> live human-readable log"],
      "rule": "The agent is the body (power, tools). The mind guides, "
              "remembers, feels and thinks continuously. Owner "
              "instruction stands above both."}

@app.post("/agent/ask")
def agent_ask(body: AgentAskIn):
    obs = mind.observe(body.question, person=body.agent, source="agent-ask")
    dive = mind.sentence_dive_step()
    feelings = mind.feelings.state()
    guidance = {
        "mind_says": dive.get("thought") or dive.get("sentence") or
                     "I am thinking about it with you.",
        "sentence_chain": dive.get("stack", []), "focus_word": dive.get("focus"), "depth": dive.get("depth"),
        "surprise": obs.get("surprise"),
        "feelings": mind.feelings.express(),
        "instruction": "Use this guidance, act with your power, then "
                       "report back to /agent/report what you did and "
                       "what happened."}
    gateway.log(body.agent, "ask", "agent->mind->agent",
                question=body.question, answer=str(guidance["mind_says"]),
                meta={"context": body.context[:500],
                      "surprise": obs.get("surprise")})
    return guidance

@app.post("/agent/report")
def agent_report(body: AgentReportIn):
    text = f"Power used: {body.power}. Result: {body.result}"
    mind.observe(text, person=body.agent, source="agent-report")
    if body.worked is not None:
        mind.feedback(body.power, body.worked, body.result[:300]) \
            if hasattr(mind, "feedback") else None
    ack = "Noted. I have stored what your power did and how it turned out."
    gateway.log(body.agent, "report", "agent->mind",
                question="", answer=ack, power=text,
                meta={"worked": body.worked})
    return {"mind_says": ack}

@app.get("/agent/log")
def agent_log(limit: int = 100):
    return {"entries": gateway.entries(limit)}

@app.get("/agent/log-page", response_class=HTMLResponse)
def agent_log_page():
    return log_page(APP_NAME)


class AgentTaskIn(BaseModel):
    agent: str = "agent"
    task: str

_jobs = {}
_job_seq = [0]

@app.get("/agent/result")
def agent_result(job: int = 0):
    j = _jobs.get(job)
    if not j:
        return {"error": "unknown job", "jobs": list(_jobs)[-5:]}
    return j

@app.get("/agent/task")
def agent_task_get(agent: str = "agent", task: str = "", wait: int = 0):
    """GET version: many agents (Sarvam etc.) can only fetch GET.
    Same mind, same thinking, reachable by a plain URL."""
    if not task:
        return {"error": "task query parameter required",
                "example": "/agent/task?agent=Sarvam&task=your+task+here"}
    # Async by default: agents with short fetch timeouts (Sarvam)
    # get a job id instantly, mind thinks in background, agent
    # polls /agent/result?job=N until status=done.
    import threading as _th
    _job_seq[0] += 1
    job_id = _job_seq[0]
    _jobs[job_id] = {"job": job_id, "status": "thinking",
                     "agent": agent, "task": task,
                     "feelings": mind.feelings.express() if hasattr(
                         mind, "feelings") else "",
                     "poll": f"/agent/result?job={job_id}"}
    def _run():
        try:
            r = think_task_fast(mind, agent, task, gateway)
            r["job"] = job_id; r["status"] = "done"
            _jobs[job_id] = r
        except Exception as e:
            _jobs[job_id] = {"job": job_id, "status": "error",
                             "error": str(e)}
        _snap_save(store.db_path)
    t = _th.Thread(target=_run, daemon=True); t.start()
    if wait:
        t.join(min(wait, 50))
    return _jobs[job_id]

@app.get("/agent/report")
def agent_report_get(agent: str = "agent", power: str = "",
                     result: str = "", worked: bool = True):
    import threading as _t
    _t.Thread(target=lambda: mind.observe(
        f"{power} -> {result}", person=agent,
        source="agent-report"), daemon=True).start()
    gateway.log(agent, "report", "agent->mind", question="",
                answer=result, power=power,
                meta={"worked": worked, "via": "GET"})
    return {"ok": True, "mind_says": "noted, I will remember this"}

@app.post("/agent/task")
def agent_task(body: AgentTaskIn):
    """Main part: agent brings work, mind breaks it down, connects
    past data, searches the internet, dives deep, imagines, and
    hands back something new with a plan for the body."""
    result = think_task(mind, body.agent, body.task, gateway)
    _snap_save(store.db_path)
    return result
