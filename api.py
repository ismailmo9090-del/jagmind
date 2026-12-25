"""FastAPI door: any agent connects here and gets a mind.
Routes backward compatible; payloads may gain fields."""
import gzip as _gzip, hashlib, hmac, json, os, secrets, threading, time
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel, Field
from config import APP_NAME, APP_TAGLINE, VERSION, BUILD, DB_PATH as _DB
from store import Store
from mind import Mind
from character import CHARACTERS
from senses import run_sense, SENSES
from dashboard import dashboard_html
from agent_gateway import Gateway, log_page
from task_engine import (think_task_fast, detect_language,
                         ask_question as _scoped_ask,
                         _curiosity_question)
from persistence import restore, save as _snap_save, start_autosave

restore(_DB)
store = Store()
try:
    from corpus import ingest as _ingest_corpus
    _ingest_corpus(store)  # book knowledge, additive, once/version
except Exception as _e:
    print(f"[corpus] ingest skipped: {_e}")
start_autosave(store.db_path, every=60)
mind = Mind(store)
gateway = Gateway(store.db)
store.set_state("awake_since", time.time())

@asynccontextmanager
async def lifespan(app):
    from parallel import start_parallel
    start_parallel(mind)
    # Precompute the expensive serialised responses in the
    # background so the first dashboard poll does not pay the
    # graph build + JSON + gzip cold; yield to any request that
    # arrives first.
    def _warm():
        for _ in range(50):
            if not mind.requests_inflight():
                break
            time.sleep(0.2)
        # status first: it is the dashboard's first paint and
        # builds in milliseconds; the graph pack follows.
        for key, ttl, builder in (
                ("status", 5, mind.status),
                ("graph:full", 300, store.graph_full)):
            try:
                _cached_json(key, ttl, builder)
            except Exception:
                pass
    threading.Thread(target=_warm, daemon=True).start()
    yield

app = FastAPI(title=APP_NAME, description=APP_TAGLINE, version=VERSION,
              lifespan=lifespan)
# The full 3D graph is ~65k words / 194k links of JSON; gzip
# keeps it near a megabyte on the wire.
app.add_middleware(GZipMiddleware, minimum_size=1024)

# --- security ---------------------------------------------------
# Keys issued by /connect are stored hashed (store.verify_agent_key)
# and actually verified here. Backward compatible by design:
# keyless legacy agents (GET-only bodies) keep working UNTIL the
# owner sets JAGMIND_REQUIRE_KEY=1, but a presented wrong key is
# always rejected, and owner-gated memory routes enforce
# OWNER_KEY (constant-time, header or legacy ?key=) whenever set.
# Gate contract (Mission V2): ONLY memory-bearing routes are
# owner-gated when OWNER_KEY is set -- /episodes, /recall,
# /tasks, /life-story, /agent/log, /agent/log-page,
# /inner-speech, /agent/result, /word/{name}. They quote lived
# episodes / agent exchanges verbatim (and /agent/result job ids
# are sequential), so left open they leak memory to anyone who
# knows the URL. Everything else stays public keyless even with
# OWNER_KEY set: /status, /own-thought, /imagine, /think,
# /sentence-chain, /sentence-dive, /feelings, /graph,
# /graph/full, /processes, /attachment and /activation (task and
# idea text redacted keyless; activated words are vocabulary).
# /agent/task?wait=N returns the finished result inline; without
# wait, its poll URL carries an unguessable per-job token so a
# keyless agent can retrieve its own result while sequential
# job ids alone stay gated.
def _owner_ok(request, key=""):
    # gate semantics: no OWNER_KEY configured -> route stays open
    owner = os.environ.get("OWNER_KEY", "")
    if not owner:
        return True
    given = request.headers.get("x-owner-key", "") or key
    return bool(given) and hmac.compare_digest(given, owner)

def _owner_presented(request, key=""):
    # credential semantics: only a configured, matching owner key
    # counts -- _owner_ok's open-when-unset must never validate a
    # presented credential or satisfy require-key mode.
    owner = os.environ.get("OWNER_KEY", "")
    given = request.headers.get("x-owner-key", "") or key
    return bool(owner and given) and hmac.compare_digest(given, owner)

def _gate(request, key=""):
    """Memory routes: owner key required whenever OWNER_KEY set."""
    if not _owner_ok(request, key):
        raise HTTPException(401, "owner key required for memories")

# --- English-only ingestion gate --------------------------------
# The mind thinks in English only. Non-English input is rejected
# at the API door BEFORE any observe/learn call, with the same
# low_confidence message task_engine uses, so a Hindi task can
# never be ingested as an episode and then merely labelled.
# Detection: shared detect_language (Devanagari script + Roman
# Hinglish function words) plus a generic non-Latin-script check
# for every other script. No per-language tuning.
def _unsupported_language(text):
    lang = detect_language(text or "")
    if lang != "english":
        return lang
    letters = [c for c in (text or "") if c.isalpha()]
    if letters:
        non_latin = sum(1 for c in letters if ord(c) > 0x24F)
        if non_latin / len(letters) > 0.25:
            return "non-english"
    return None

def _language_reject(text):
    """(language, exact message) or None when English."""
    lang = _unsupported_language(text)
    if not lang:
        return None
    return lang, (f"unsupported language ({lang}): mind thinks "
                  "in English only; calling agent must translate "
                  "the task to English and retry, then translate "
                  "the answer back")

# Serialized-response cache: /graph/full is ~4MB of JSON built
# from a 60s-cached dict, yet FastAPI re-serialised it on every
# poll (p95 ~2.5s local). Cache the bytes for the same window;
# gzip middleware still applies on the wire.
_json_cache = {}
_json_refreshing = set()
_json_locks = {}
_json_locks_guard = threading.Lock()
def _json_lock(key):
    with _json_locks_guard:
        return _json_locks.setdefault(key, threading.Lock())
def _cached_json(key, ttl, builder, request=None):
    # Stale-while-revalidate + PRE-GZIPPED bytes: GZipMiddleware
    # recompressing 4.6MB graph JSON per poll saturated the
    # free-tier CPU (live graph/full 8-16s). Compress once at
    # build, serve the same bytes; raw kept for non-gzip
    # clients. First-ever build is synchronous.
    def _pack(body):
        return (time.time(), body,
                _gzip.compress(body, compresslevel=6),
                hashlib.blake2b(body, digest_size=8).hexdigest())
    def _serve(hit):
        # ETag revalidation: repeat dashboard loads/polls of an
        # unchanged graph (~1.3MB gzipped) or status answer 304
        # with no body instead of re-sending the same bytes.
        gz = request is not None and "gzip" in (
            request.headers.get("accept-encoding") or "")
        etag = f'"{hit[3]}-gz"' if gz else f'"{hit[3]}"'
        cache = ("public, max-age=60, stale-while-revalidate=240"
                 if key.startswith("graph")
                 else "private, no-cache")
        headers = {"ETag": etag, "Cache-Control": cache,
                   "Vary": "Accept-Encoding"}
        if request is not None and etag in (
                request.headers.get("if-none-match") or ""):
            return Response(status_code=304, headers=headers)
        if gz:
            return Response(
                content=hit[2], media_type="application/json",
                headers={**headers,
                         "Content-Encoding": "gzip"})
        return Response(content=hit[1],
                        media_type="application/json",
                        headers=headers)
    now = time.time()
    hit = _json_cache.get(key)
    if hit:
        if now - hit[0] >= ttl and key not in _json_refreshing:
            _json_refreshing.add(key)
            def _refresh():
                try:
                    body = json.dumps(
                        builder(),
                        separators=(",", ":")).encode()
                    _json_cache[key] = _pack(body)
                except Exception:
                    pass
                finally:
                    _json_refreshing.discard(key)
            threading.Thread(target=_refresh,
                             daemon=True).start()
        return _serve(hit)
    # Single-flight first build: the startup warm thread and the
    # first dashboard poll used to build the multi-megabyte
    # graph pack concurrently, doubling CPU on the free tier.
    with _json_lock(key):
        hit = _json_cache.get(key)
        if hit:
            return _serve(hit)
        body = json.dumps(builder(),
                          separators=(",", ":")).encode()
        # Evict oldest unpinned entries (varied /graph?limit=
        # values must not flush the pre-gzipped graph:full/status
        # packs and force a rebuild on the next dashboard poll).
        while len(_json_cache) >= 16:
            _victim = next((k for k in _json_cache
                            if k not in ("graph:full", "status")
                            and k != key), None)
            if _victim is None:
                break
            _json_cache.pop(_victim, None)
        _json_cache[key] = _pack(body)
        return _serve(_json_cache[key])

@app.middleware("http")
async def _security(request, call_next):
    path = request.url.path
    presented = request.headers.get("x-api-key", "")
    if presented and not store.verify_agent_key(presented) \
            and not _owner_presented(request, presented):
        from fastapi.responses import JSONResponse
        return JSONResponse({"error": "invalid api key"}, 401)
    # A valid per-job poll token is its own credential: require-key
    # mode must not re-break the keyless poll URL it was handed in.
    _poll_ok = path == "/agent/result" and _job_token_ok(
        int(request.query_params.get("job") or 0)
        if str(request.query_params.get("job") or "").isdigit()
        else 0,
        request.query_params.get("token", ""))
    if os.environ.get("JAGMIND_REQUIRE_KEY") == "1" and \
            (request.method == "POST" or path.startswith("/agent/")) \
            and path not in ("/connect", "/agent/protocol") \
            and not _poll_ok \
            and not presented and not _owner_presented(request):
        from fastapi.responses import JSONResponse
        return JSONResponse(
            {"error": "api key required: POST /connect, then send "
                      "X-API-Key"}, 401)
    mind.request_started()
    try:
        resp = await call_next(request)
    finally:
        mind.request_finished()
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp

def _feelings_text(result):
    """feelings is the expression string on every route. The
    task engine's low_confidence shape carries feelings={} --
    normalise at the door (additive: the dict, when non-empty,
    rides along as feelings_raw; inner_state.feelings_deep is
    untouched) so clients never see two types for one field."""
    if isinstance(result, dict) and not isinstance(
            result.get("feelings"), str):
        raw = result.get("feelings")
        result = {**result,
                  "feelings": mind.feelings.express()}
        if raw:
            result["feelings_raw"] = raw
    return result

_S = lambda n=200: Field(default="", max_length=n)
class ConnectIn(BaseModel):
    name: str = Field(max_length=200); role: str = Field("assistant", max_length=100)
    field: str = Field("general", max_length=100)
    character: str = Field("friend", max_length=50)
class ObserveIn(BaseModel):
    text: str = Field(max_length=4000)
    person: str | None = Field(None, max_length=200)
    source: str = Field("agent", max_length=50)
class CharacterIn(BaseModel):
    character: str = Field(max_length=50); agent_id: int | None = None
class FeedbackIn(BaseModel):
    thought: str = _S(2000); worked: bool; note: str = _S(2000)
    provenance_id: int | None = None
    agent: str | None = Field(None, max_length=200)
    # Intervention report: a deliberate act, done before the
    # outcome, is causal evidence; all optional, old payloads
    # keep working with deliberate=False (no causal edge).
    deliberate: bool = False; action: str = _S(2000)
    outcome: str = _S(2000); prior: bool = True
    method: str = _S(200); fact_ids: list = Field(default=[], max_length=20)
class TaskIn(BaseModel):
    text: str = Field(max_length=2000)
class AgentTaskIn(BaseModel):
    agent: str = Field("agent", max_length=200)
    task: str = Field(max_length=2000)
class AskIn(BaseModel):
    agent: str = Field("agent", max_length=200)
    question: str = Field(max_length=2000); context: str = _S(2000)
class ReportIn(BaseModel):
    agent: str = Field("agent", max_length=200)
    power: str = _S(2000); result: str = _S(4000)
    worked: bool = True; provenance_id: int | None = None
    job: int | None = None
    deliberate: bool = False; action: str = _S(2000)
    outcome: str = _S(2000); prior: bool = True
    method: str = _S(200); fact_ids: list = Field(default=[], max_length=20)
class RegisterIn(BaseModel):
    name: str = Field(max_length=200)
    tools: list = Field(default=[], max_length=100)
    permissions: list = Field(default=[], max_length=100)
class CtrlTaskIn(BaseModel):
    agent: str = Field(max_length=200)
    goal: str = Field(max_length=2000)
    budget_steps: int = Field(10, ge=1, le=1000)
class AuthorizeIn(BaseModel):
    tool: str = Field(max_length=200)
    action: str = Field(max_length=1000); irreversible: bool = False
class StepIn(BaseModel):
    tool: str = Field(max_length=200)
    summary: str = Field(max_length=2000); ok: bool = True
class ClaimIn(BaseModel):
    evidence: str = _S(2000)

@app.get("/")
def root():
    return {"name": APP_NAME, "tagline": APP_TAGLINE, "version": VERSION,
            "build": BUILD,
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
                 person=body.name, source="connect")
    return {"agent_id": agent_id, "api_key": key,
            "character": body.character, "mind": APP_NAME}

@app.post("/observe")
def observe(body: ObserveIn):
    rej = _language_reject(body.text)
    if rej:
        lang, msg = rej
        return {"status": "low_confidence",
                "low_confidence_reason": msg, "language": lang,
                "learned_words": [], "words": [],
                "feelings": mind.feelings.express()}
    return mind.observe(body.text, person=body.person, source=body.source)

@app.get("/think")
def think(request: Request, seed: str = "", steps: int = 5, key: str = ""):
    return mind.wander(seed=seed[:200] or None,
                       steps=max(1, min(steps, 50)))

@app.get("/own-thought")
def own_thought(request: Request, key: str = ""):
    return mind.own_thought()

@app.get("/sentence-dive")
def sentence_dive(request: Request, key: str = ""):
    return mind.sentence_dive_step()

@app.get("/sentence-chain")
def sentence_chain(request: Request, key: str = ""):
    t = mind.own_thought()
    return {"chain": t["chain"], "thought": t["thought"]}

@app.get("/imagine")
def imagine(request: Request, seed: str = "", key: str = ""):
    return mind.imagine(seed=seed or None)

@app.post("/character")
def character(body: CharacterIn):
    if body.character not in CHARACTERS:
        raise HTTPException(400, f"character must be one of {list(CHARACTERS)}")
    result = mind.set_character(body.character)
    if body.agent_id:
        store.set_character(body.agent_id, body.character)
    return result

@app.post("/feedback")
def feedback(body: FeedbackIn):
    r = mind.feedback(body.thought, body.worked, body.note, body.provenance_id, body.agent,
                      deliberate=body.deliberate, action=body.action,
                      outcome=body.outcome, prior=body.prior,
                      method=body.method, fact_ids=body.fact_ids)
    return {"ok": True, "verdict": "strengthened" if body.worked else "weakened",
            "mood": mind.feelings.express(), **r}

@app.post("/sense")
def sense():
    return mind.sense_once()

@app.post("/dream")
def dream():
    return mind.dream()

@app.get("/feelings")
def feelings(request: Request, key: str = ""):
    return {**mind.feelings.state(), "expression": mind.feelings.express()}

@app.get("/status")
def status(request: Request, key: str = ""):
    # 5s time budget: dashboard polls reuse one build (counts
    # themselves are 10s-cached in store.counts).
    return _cached_json("status", 5, mind.status, request)

@app.get("/life-story")
def life_story(request: Request, key: str = ""):
    if not _owner_ok(request, key):
        raise HTTPException(401, "owner key required for memories")
    eps = list(reversed(store.recent_episodes(20)))
    # Each line is composed from what that episode actually
    # carries -- who was there, where it came from, the emotion
    # recorded with it, how long after the previous episode it
    # landed -- so the story's shape follows the life, not a
    # frame with the text swapped in.
    story = []
    prev_ts = None
    for e in eps:
        gap = (e.get("ts") or 0) - prev_ts if prev_ts else 0
        prev_ts = e.get("ts") or prev_ts
        when = ("after a quiet stretch of "
                f"{int(gap // 3600)}h" if gap >= 3600 else
                f"{int(gap // 60)} minutes on" if gap >= 120
                else "")
        who = (f"with {e['person']}" if e.get("person")
               else f"through {e['source']}"
               if e.get("source") not in (None, "", "agent")
               else "")
        mood = (f" ({e['emotion']})" if e.get("emotion")
                else "")
        lead = ", ".join(x for x in (when, who) if x)
        text = str(e.get("text") or "")[:160]
        story.append((f"{lead}: {text}{mood}" if lead
                      else f"{text}{mood}"))
    return {"episodes": len(eps), "story": story,
            "sources": sorted({e.get("source") or ""
                               for e in eps} - {""}),
            "people": sorted({e.get("person") or ""
                              for e in eps} - {""})}

@app.get("/attachment")
def attachment(request: Request, person: str = "", key: str = ""):
    st = mind.homeo.state()
    care_short = st["deficits"].get("care", 0)
    note = (f"care sits {round(care_short * 100)} points "
            f"short of settled and "
            f"{'leads every other need' if st['top_need'] == 'care' and care_short else 'no need leads' if not max(st['deficits'].values()) else st['top_need'] + ' leads instead'}"
            f", so thinking is steered toward "
            f"{st['steer']}"
            + (f"; {person} is who was asked about"
               if person else ""))
    return {"person": person, "homeostasis": st, "note": note}

@app.get("/episodes")
def episodes(request: Request, limit: int = 30, key: str = ""):
    if not _owner_ok(request, key):
        raise HTTPException(401, "owner key required for memories")
    return {"count": store.episode_count(),
            "episodes": store.recent_episodes(max(1, min(limit, 200)))}

@app.get("/recall")
def recall(request: Request, q: str = "", key: str = ""):
    if not _owner_ok(request, key):
        raise HTTPException(401, "owner key required for memories")
    return mind.recall(q)

@app.post("/task")
def task(body: TaskIn):
    return {"task_id": store.add_task(body.text), "status": "pending"}

@app.get("/tasks")
def tasks(request: Request, key: str = ""):
    if not _owner_ok(request, key):
        raise HTTPException(401, "owner key required for memories")
    return {"tasks": store.tasks()}

@app.get("/processes")
def processes_route(request: Request, key: str = ""):
    from parallel import processes
    return {"processes": processes()}

@app.get("/graph")
def graph(request: Request, limit: int = 220, key: str = ""):
    limit = max(1, min(limit, 3000))
    return _cached_json(f"graph:{limit}", 60,
                        lambda: store.graph(limit=limit),
                        request)

@app.get("/graph/full")
def graph_full(request: Request, key: str = ""):
    return _cached_json("graph:full", 300, store.graph_full, request)

# Last task activation, for the dashboard wave: when any agent
# gives the mind a task, the words it lit up are recorded here
# and the dashboard polls this to animate the spread.
_activation = {"seq": 0, "ts": 0, "agent": "", "task": "",
               "activated": [], "associates": [], "idea": ""}
def _record_activation(agent, task, result):
    try:
        inner = result.get("inner_state") or {}
        assoc = [a.get("word") for a in inner.get("associations") or []
                 if isinstance(a, dict) and a.get("word")]
        skel = inner.get("idea_skeletons") or []
        _activation.update(
            seq=_activation["seq"] + 1, ts=time.time(),
            agent=str(agent)[:200], task=str(task)[:300],
            activated=[str(w)[:80] for w in
                       (result.get("activated") or [])][:24],
            associates=assoc[:24],
            idea=str((skel[0] or {}).get("core_concept") or
                     result.get("new_idea") or "")[:300])
    except Exception:
        pass

@app.get("/activation")
def activation(request: Request, key: str = ""):
    # Public for the dashboard wave, but task/idea text is memory:
    # keyless callers get seq/ts/agent + activated vocabulary only.
    # The owner (presented key) still sees the full record.
    if _owner_presented(request, key):
        return _activation
    return {**_activation, "task": "", "idea": ""}

@app.get("/word/{name}")
def word(request: Request, name: str, key: str = ""):
    _gate(request, key)
    detail = store.word_detail(name)
    if not detail:
        raise HTTPException(404, "unknown word")
    return detail

_ctrl = {"agents": {}, "tasks": {}, "seq": 0}
@app.post("/agents/register")
def register(body: RegisterIn):
    _ctrl["agents"][body.name] = {"tools": body.tools,
                                  "permissions": body.permissions}
    return {"ok": True, "agent": body.name}
@app.post("/ctrl/tasks")
def ctrl_task(body: CtrlTaskIn):
    _ctrl["seq"] += 1
    tid = _ctrl["seq"]
    _ctrl["tasks"][tid] = {"agent": body.agent, "goal": body.goal,
                           "budget": body.budget_steps, "steps": [],
                           "status": "open"}
    return {"task_id": tid, "status": "open"}
@app.post("/ctrl/tasks/{task_id}/authorize")
def authorize(task_id: int, body: AuthorizeIn):
    return {"task_id": task_id, "tool": body.tool,
            "authorized": not body.irreversible,
            "note": (f"{body.action} cannot be undone, so it "
                     f"waits for the owner" if body.irreversible
                     else f"{body.action} can be undone; "
                          f"{body.tool} may proceed")}
@app.post("/ctrl/tasks/{task_id}/step")
def ctrl_step(task_id: int, body: StepIn):
    t = _ctrl["tasks"].get(task_id)
    if t: t["steps"].append(body.model_dump())
    return {"task_id": task_id, "recorded": bool(t)}
@app.post("/ctrl/tasks/{task_id}/claim-done")
def claim_done(task_id: int, body: ClaimIn):
    t = _ctrl["tasks"].get(task_id)
    if t: t["status"] = "claimed-done"
    return {"task_id": task_id, "status": t["status"] if t else "unknown",
            "evidence": body.evidence}

@app.get("/inner-speech")
def inner_speech(request: Request, goal: str = "", key: str = ""):
    _gate(request, key)
    t = mind.own_thought()
    chain = t.get("chain") or []
    goal_words = {w.strip(".,;:!?").lower()
                  for w in (goal or "").split() if len(w) > 2}
    touched = [w for w in chain
               if str(w).lower() in goal_words]
    if goal and touched:
        frame = (f"toward {goal}: the chain reaches "
                 f"{', '.join(touched)} on its way through "
                 f"{len(chain)} steps")
    elif goal:
        frame = (f"toward {goal}: nothing in the current "
                 f"chain touches it yet; the mind is on "
                 f"{chain[0] if chain else 'nothing named'}")
    else:
        frame = (f"no goal given; {len(chain)} steps from "
                 f"{chain[0] if chain else 'silence'}")
    return {"goal": goal,
            "inner_speech": f"{frame} -- {t['thought']}",
            "thought": t["thought"], "chain": chain,
            "feelings": mind.feelings.express()}

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return dashboard_html(APP_NAME, APP_TAGLINE)

# ---------- Agent gateway: body <-> mind, fully logged ----------
@app.get("/agent/protocol")
def protocol():
    return {"mind": APP_NAME,
            "how": ["Translate task to English first (mind thinks in English only; Hindi/nonsense/weak retrieval returns status low_confidence with reason). GET /agent/task?agent=NAME&task=ENGLISH_TASK&wait=20 -> evidence + inner_state + language_sense_task; translate final answer back to user language",
                    "Loop: A understand (goal/givens/constraints/hidden assumption/readings literal-game-metaphor-physical), B/C recall+jump from evidence, D generate 15 ideas naming memory/mechanism, E criticise separately (goal/physics/constraints/non-obvious) and answer the sceptic objection in inner_state.perspectives, weighing counter_evidence/bias_flags, F retry different reading max 3 then low_confidence/one question, G report evidence used",
                    "GET /agent/report?agent=NAME&power=...&result=...&worked=true&fact_ids=1,2 (fact_ids from evidence.cases you used)",
                    "Memory routes need owner key when OWNER_KEY set; /agent/log shows every exchange"],
            "rule": "Agent is body/power/language; mind guides, remembers, feels. Owner above both."}

@app.post("/agent/ask")
def agent_ask(body: AskIn):
    """Answer FROM the question: seeded by its words, evidence
    cited, honest low_confidence when the mind lacks knowledge.
    Never a recent sentence-stack unrelated to the question."""
    rej = _language_reject(body.question)
    if rej:
        lang, msg = rej
        return {"mind_says": msg, "status": "low_confidence",
                "low_confidence_reason": msg, "language": lang,
                "chain": [], "sentence_chain": [], "focus": None,
                "focus_word": None, "depth": 0, "surprise": 0.0,
                "connection": [], "coherence": 0.0,
                "evidence_text": "", "evidence": {},
                "associations": [], "problem_root": None,
                "language_sense_task": msg,
                "provenance_id": None,
                "feelings": mind.feelings.express(),
                "instruction": (
                    f"That question arrived as {lang} "
                    f"('{body.question[:40]}'); translate it "
                    f"to English, ask again, and carry the "
                    f"answer back into {lang}.")}
    # scoped to THIS question first, before think_task observes
    # it as an episode (else the question becomes its own evidence)
    scoped = _scoped_ask(mind, body.question)
    try:
        question_surprise = mind.predictor.surprise(
            body.question)[0]
    except Exception:
        question_surprise = mind.last_surprise
    result = think_task_fast(mind, body.agent, body.question,
                             gateway)
    inner = result.get("inner_state") or {}
    ev = dict(inner.get("evidence") or {})
    # ask evidence must touch THIS question's chain/focus:
    # think_task's general evidence once appended
    # "people --used-for--> talk" to a vaccines answer
    _touch = {str(w).lower() for w in
              (scoped.get("chain") or [])
              + [scoped.get("focus")]}
    _touch |= {w.rstrip("s") for w in list(_touch)}
    _focus_touch = {str(scoped.get("focus") or "").lower()}
    _focus_touch |= {w.rstrip("s") for w in list(_focus_touch)}
    if _touch - {"none", ""}:
        # a fact counts only if it is about the focus, or
        # joins two chain nodes: one endpoint merely naming
        # the question's object (people--used-for-->talk in
        # a vaccines answer) is company, not evidence
        ev["book_facts"] = [
            b for b in ev.get("book_facts") or []
            if {str(b.get("a", "")).lower().rstrip("s"),
                str(b.get("b", "")).lower().rstrip("s")}
            & _focus_touch
            or {str(b.get("a", "")).lower().rstrip("s"),
                str(b.get("b", "")).lower().rstrip("s")}
            <= _touch]
        ev["cases"] = [
            c for c in ev.get("cases") or []
            if _focus_touch & {
                t.strip(".,;:!?").lower().rstrip("s")
                for t in str(c.get("text", "")).split()}
            or len(_touch & {
                t.strip(".,;:!?").lower().rstrip("s")
                for t in str(c.get("text", "")).split()}) >= 2]
    cases = ev.get("cases") or []
    book = ev.get("book_facts") or []
    facts = ([c["text"] for c in cases]
             + [b["fact"] for b in book])
    answer = scoped["mind_says"]
    status = scoped["status"]
    focus = scoped.get("focus")
    chain = scoped.get("chain") or []
    if status == "done" and facts:
        # composed from the evidence mix: lived cases and book
        # facts are named as what they are, in the proportions
        # actually retrieved, tied to the focus they touch
        # do not re-quote what mind_says already quoted: name
        # the mix, and only spell out pieces not yet on the page
        shown = answer.lower()
        new_cases = [c["text"] for c in cases
                     if c["text"].lower() not in shown]
        new_book = [b["fact"] for b in book
                    if b["fact"].lower() not in shown]
        parts = []
        if cases:
            parts.append(
                f"{len(cases)} lived "
                f"{'case' if len(cases) == 1 else 'cases'}"
                + (": " + "; ".join(new_cases[:2])
                   if new_cases else " (quoted above)"))
        if book:
            parts.append(
                f"{len(book)} from the books"
                + (": " + "; ".join(new_book[:2])
                   if new_book else " (quoted above)"))
        answer += (f" On {focus or 'this'}, memory gives "
                   + " | ".join(parts)
                   + f" -- {len(facts)} "
                   f"{'piece' if len(facts) == 1 else 'pieces'} "
                   f"in all, reached through "
                   f"{' -> '.join(map(str, chain[:4])) or focus}.")
    elif status != "done":
        # honest low, composed from what is missing: the focus
        # that could not be grounded, the closest path walked,
        # and how far coherence got
        missing = focus or "the thing asked about"
        closest = (" -> ".join(map(str, chain[:4]))
                   if chain else "no path at all")
        answer += (f" What is missing is a grounded link for "
                   f"{missing}: the closest I can walk is "
                   f"{closest}, coherence "
                   f"{round(scoped.get('coherence') or 0, 2)}, "
                   f"and {len(facts)} usable "
                   f"{'fact' if len(facts) == 1 else 'facts'} "
                   f"touch it.")
    gateway.log(body.agent, "ask", "agent->mind->agent",
                question=body.question, answer=answer,
                meta={"status": status})
    # Superset of the pre-7d3bb92 shape: sentence_chain /
    # focus_word / depth / surprise restored, populated from
    # THIS question (scoped chain; surprise from observing it
    # inside think_task), alongside the newer chain/focus.
    return {"mind_says": answer, "status": status,
            "chain": scoped["chain"], "focus": scoped["focus"],
            "sentence_chain": scoped["chain"],
            "focus_word": scoped["focus"],
            "depth": len(scoped["chain"]),
            "surprise": question_surprise,
            "connection": scoped["connection"],
            "coherence": scoped["coherence"],
            "evidence_text": scoped["evidence"],
            "evidence": ev,
            "evidence_ranked": scoped.get("evidence_ranked", []),
            "analogies": scoped.get("analogies", []),
            "associations": result.get("activated"),
            "problem_root": inner.get("problem_root"),
            "language_sense_task":
                result.get("language_sense_task"),
            "provenance_id": result.get("provenance_id"),
            "feelings": mind.feelings.express(),
            "instruction": _ask_instruction(
                status, focus, cases, book, chain)}

def _ask_instruction(status, focus, cases, book, chain):
    ids = [c.get("id") for c in cases if c.get("id") is not None]
    if status == "done":
        cite = (f"fact_ids={','.join(map(str, ids))}"
                if ids else "the fact_ids you used")
        mix = " and ".join(
            x for x in (f"{len(cases)} lived" if cases else "",
                        f"{len(book)} book" if book else "")
            if x) or "no"
        return (f"Answer on {focus or 'the question'} from the "
                f"{mix} pieces above, then POST /agent/report "
                f"with {cite} and whether it worked.")
    return (f"No grounded chain for {focus or 'this'} yet "
            f"({' -> '.join(map(str, chain[:3])) or 'no path'} "
            f"is as far as memory walks): narrow the question "
            f"to one named thing, or supply the missing fact "
            f"via /observe, then ask again.")

def _report_says(agent, power, result, worked, deliberate,
                 method, fact_ids):
    # acknowledgement composed from what was actually reported:
    # the act, its outcome, whether it was deliberate, the
    # method named and the evidence it consumed
    act = (power or result or "that").strip()[:120]
    outcome = (result or "").strip()[:120]
    bits = [f"{act} -> {outcome}" if outcome and power
            else act]
    bits.append("it worked" if worked else "it did not work")
    if deliberate:
        bits.append("done deliberately, so it counts as "
                    "causal evidence")
    if method:
        bits.append(f"method {method} is on record")
    if fact_ids:
        bits.append(f"{len(fact_ids)} cited "
                    f"{'fact' if len(fact_ids) == 1 else 'facts'} "
                    f"will be weighed by this outcome")
    return (f"{agent}, noted: " + "; ".join(bits)
            + ". I will remember it that way.")

@app.post("/agent/report")
def agent_report(body: ReportIn):
    threading.Thread(target=lambda: (
        mind.observe(f"{body.power} -> {body.result}",
                     person=body.agent, source="agent-report"),
        mind.feedback(body.power, body.worked, body.result[:300], body.provenance_id or (_jobs.get(body.job) or {}).get("provenance_id"), body.agent,
                      deliberate=body.deliberate, action=body.action,
                      outcome=body.outcome, prior=body.prior,
                      method=body.method, fact_ids=body.fact_ids)),
        daemon=True).start()
    gateway.log(body.agent, "report", "agent->mind", question="",
                answer=body.result, power=body.power,
                meta={"worked": body.worked,
                      "deliberate": body.deliberate,
                      "method": body.method})
    return {"ok": True,
            "mind_says": _report_says(
                body.agent, body.power, body.result,
                body.worked, body.deliberate, body.method,
                body.fact_ids)}

@app.get("/agent/log")
def agent_log(request: Request, limit: int = 100, key: str = ""):
    if not _owner_ok(request, key):
        raise HTTPException(401, "owner key required for memories")
    return {"entries": gateway.entries(max(1, min(limit, 200)))}

@app.get("/agent/log-page", response_class=HTMLResponse)
def agent_log_page(request: Request, key: str = ""):
    _gate(request, key)
    return log_page(APP_NAME)

_jobs = {}; _job_seq = [0]; _job_tokens = {}
def _job_token_ok(job, token):
    """Unguessable per-job poll token: whoever started a job can
    retrieve its result keyless, sequential ids alone cannot."""
    want = _job_tokens.get(job, "")
    return bool(want and token) and hmac.compare_digest(token, want)
def _task_language_reject(agent, task):
    """Full task shape, low_confidence, nothing ingested."""
    rej = _language_reject(task)
    if not rej:
        return None
    lang, msg = rej
    return {"agent": agent, "task": task,
            "status": "low_confidence", "confidence": 0.0,
            "low_confidence_reason": msg, "language": lang,
            "curiosity_question": _curiosity_question(
                "language", lang, ""),
            "loop": {"mode": "agent_language_sense", "note": msg},
            "activated": [], "remote_associates": [],
            "relations": [], "new_idea": "", "candidates": [],
            "candidate_scores": [], "provenance_id": None,
            "learned": {"from_task": False, "new_words": []},
            "feelings": mind.feelings.express(),
            "inner_state": {"problem_root": None, "evidence": {},
                            "activated_memories": [],
                            "associations": [],
                            "counterfactuals": [],
                            "slate_quality": {},
                            "idea_skeletons": [],
                            "feelings_deep": {},
                            "perspectives": [],
                            "counter_evidence": [],
                            "bias_flags": [],
                            "warnings": [msg]},
            "language_sense_task": msg,
            "plan": ["Translate the task to English and retry."]}
@app.get("/agent/result")
def agent_result(request: Request, job: int = 0, key: str = "",
                 token: str = ""):
    # Job ids are sequential and results quote the task verbatim:
    # once OWNER_KEY is set, polling needs the owner key, a
    # connected agent's own key, or the unguessable per-job token
    # handed to whoever started the job (the poll URL carries it,
    # so a keyless GET-only agent can retrieve its own result
    # without sequential ids leaking everyone else's).
    if os.environ.get("OWNER_KEY") and not _owner_presented(request, key) \
            and not _job_token_ok(job, token) \
            and not store.verify_agent_key(
                request.headers.get("x-api-key", "")):
        raise HTTPException(401, "owner or agent key required")
    return _jobs.get(job) or {"error": "unknown job", "jobs": list(_jobs)[-5:]}

@app.get("/agent/task")
def agent_task_get(agent: str = "agent", task: str = "", wait: int = 0):
    task, agent = task[:2000], agent[:200]
    if not task:
        return {"error": "task query parameter required",
                "example": "/agent/task?agent=Sarvam&task=your+task+here&wait=20"}
    _job_seq[0] += 1; job_id = _job_seq[0]
    _job_tokens[job_id] = secrets.token_urlsafe(24)
    for _old in list(_jobs)[:-200]:
        _jobs.pop(_old, None); _job_tokens.pop(_old, None)
    poll = f"/agent/result?job={job_id}&token={_job_tokens[job_id]}"
    rejected = _task_language_reject(agent, task)
    if rejected is not None:
        rejected["job"] = job_id; rejected["poll"] = poll
        _jobs[job_id] = rejected
        return rejected
    _jobs[job_id] = {"job": job_id, "status": "thinking", "agent": agent,
                     "task": task, "feelings": mind.feelings.express(),
                     "poll": poll}
    def _run():
        try:
            r = _feelings_text(
                think_task_fast(mind, agent, task, gateway))
            r["job"] = job_id; r["poll"] = poll
            _jobs[job_id] = r  # keep low_confidence status
            _record_activation(agent, task, r)
        except Exception as e:
            _jobs[job_id] = {"job": job_id, "status": "error",
                             "error": str(e), "poll": poll}
        _snap_save(store.db_path)
    t = threading.Thread(target=_run, daemon=True); t.start()
    if wait: t.join(min(wait, 50))
    return _jobs[job_id]

@app.get("/agent/report")
def agent_report_get(agent: str = "agent", power: str = "",
                     result: str = "", worked: bool = True,
                     provenance_id: int = 0, job: int = 0,
                     deliberate: bool = False, action: str = "",
                     outcome: str = "", prior: bool = True,
                     method: str = "", fact_ids: str = ""):
    agent, power, result = agent[:200], power[:2000], result[:4000]
    action, outcome, method = action[:2000], outcome[:2000], method[:200]
    pid = provenance_id or (_jobs.get(job) or {}).get("provenance_id")
    def _learn():
        mind.observe(f"{power} -> {result}", person=agent,
                     source="agent-report")
        mind.feedback(power or result, worked, result[:300], pid, agent,
                      deliberate=deliberate, action=action,
                      outcome=outcome, prior=prior, method=method,
                      fact_ids=[int(x) for x in fact_ids.split(",")
                                if x.strip().isdigit()])
    threading.Thread(target=_learn, daemon=True).start()
    gateway.log(agent, "report", "agent->mind", question="",
                answer=result, power=power,
                meta={"worked": worked, "via": "GET",
                      "deliberate": deliberate, "method": method})
    return {"ok": True,
            "mind_says": _report_says(
                agent, power, result, worked, deliberate,
                method,
                [x for x in fact_ids.split(",") if x.strip()])}

@app.post("/agent/task")
def agent_task(body: AgentTaskIn):
    rejected = _task_language_reject(body.agent, body.task)
    if rejected is not None:
        return rejected
    result = _feelings_text(
        think_task_fast(mind, body.agent, body.task, gateway))
    _record_activation(body.agent, body.task, result)
    _snap_save(store.db_path)
    return result
