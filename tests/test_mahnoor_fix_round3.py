"""Mahnoor fix round 3 (F6/F8/F3/F4): every transfer
headline leak-gated, indirect questions assert nothing,
provenance/dispatch bound to their principal, production
fail-closed, robustness null without outcomes.
Fresh wordings throughout."""
import json, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from meaning import extract_relations, is_question_text
from mind import Mind
from store import Store
import task_engine as te


def fresh(seeds):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


def grams(t, n=4):
    w = re.findall(r"[a-z]+", str(t).lower())
    return {" ".join(w[i:i + n])
            for i in range(len(w) - n + 1)}


# ---- F6: neighbouring transfer phrasings never leak ----
CASES = [
    (["a frozen millpond surface insulates the water "
      "below, so carp survive under the ice all winter",
      "millpond ice thickens on cold nights and melts "
      "from the edges when spring sun warms it",
      "the ice sheet slows heat loss from the pond "
      "while light still reaches the weeds below"],
     "apply the millpond ice pattern to a greenhouse: "
     "how should the owner keep seedlings warm through "
     "cold nights?"),
    (["termite mounds keep a steady temperature because "
      "chimneys draw hot air upward",
      "termites open and close mound vents as the day "
      "warms and cools"],
     "borrow the termite mound principle for a school "
     "classroom: how should teachers keep rooms cool "
     "without fans?"),
    (["mangrove roots trap silt and shelter young fish "
      "among the tangled roots at the shoreline",
      "mangrove roots slow storm water, so the coast "
      "behind them floods less during cyclones"],
     "apply the mangrove pattern to a city drainage "
     "system: how should engineers protect streets "
     "from flooding?"),
    (["a spider web catches insects because sticky "
      "threads hold whatever touches them",
      "the spider repairs torn web threads each "
      "morning and waits at the centre for vibrations"],
     "use the spider web pattern for a market square: "
     "how should guards notice trouble early?"),
    (["in a beehive, scout bees mark a rich flower "
      "patch and more bees follow the marked route",
      "a route to a poor flower patch fades when scout "
      "bees stop marking it"],
     "what can a harbour crew learn from beehives "
     "about deciding which routes to keep sailing?"),
    (["in a beehive, scout bees mark a rich flower "
      "patch and more bees follow the marked route",
      "a route to a poor flower patch fades when scout "
      "bees stop marking it"],
     "how could a school library copy beehives when "
     "librarians decide which book displays stay?"),
    (["antibodies prevent pathogens from spreading "
      "because memory cells feed antibody production",
      "pathogens cause fever when they spread through "
      "the body"],
     "borrow how antibodies work so clinic nurses can "
     "stop medicine shortages spreading"),
]
for seeds, task in CASES:
    r = te.think_task_fast(fresh(seeds), "t", task)
    head = r.get("new_idea") or ""
    sg = set().union(*(grams(s) for s in seeds))
    leak = (grams(head) & sg) - grams(task)
    assert not leak, (task, head, leak)
    if r["status"] == "derived":
        assert r.get("source_mechanism_evidence"), \
            (task, r["status"], head)
        assert r["new_idea_provenance"].get(
            "analogy_is_proof") is False, (task, head)
    mm = re.search(r"moves are to ([a-z, ]+?)\.", head)
    if mm:
        for w in re.findall(r"[a-z]+", mm.group(1)):
            if w == "and":
                continue
            assert te._known_verb(w) or \
                te._plausible_lemma(w), (task, head, w)
            assert w not in ("tam", "inkl", "dur", "los",
                             "bee", "root", "thread",
                             "below", "behind"), head
    assert len(json.dumps(r)) <= 15500

# garbled-move extraction units: chopped stems and noun
# heads are not moves; real lemmas survive
assert te._move_lemma("taming", "owner", "the",
                      "horses") == "tame"
assert te._move_lemma("sprinkling", "owner", "the",
                      "seedlings") == "sprinkle"
assert te._move_lemma("loss", "heat", "slows",
                      "while") is None
assert te._move_lemma("during", "below", "plants",
                      "winter") is None
assert te._move_lemma("bees", "scout", "in",
                      "mark") is None
assert te._move_lemma("threads", "web", "torn",
                      "each") is None
assert te._move_lemma("seeking", "bees", "scout",
                      "nectar") == "seek"

# gate unit: a derived headline quoting a source clause
# verbatim abstains/reroutes, never stands as derived
m = fresh(["quarry pumps lift water from the pit "
           "because steam pressure drives the pistons",
           "quarry pumps stall when the boiler cools "
           "and pressure falls"])
bad = {"status": "derived", "confidence": 0.45,
       "new_idea": "Quarry pumps lift water from the "
                   "pit because steam pressure drives "
                   "the pistons for the bakery team.",
       "mind_says": "", "candidates": [],
       "new_idea_provenance": {"tier": "derived"}}
out = te._transfer_leak_gate(
    m, "apply the quarry pump pattern to a bakery: "
       "how should bakers keep ovens hot?", dict(bad))
assert not (out["status"] == "derived" and
            "steam pressure drives" in
            (out.get("new_idea") or "")), out
if out["status"] == "derived":
    assert out.get("source_mechanism_evidence")
    assert out["new_idea_provenance"][
        "analogy_is_proof"] is False

# garbled moves in a seeded-format headline abstain
bad2 = {"status": "derived", "confidence": 0.45,
        "new_idea": "Derived transfer hypothesis for "
                    "the greenhouse: owner applies the "
                    "seeded pond pattern to seedlings, "
                    "whose moves are to tam, seek and "
                    "inkl. Check in the first round "
                    "whether seedlings improve.",
        "mind_says": "", "candidates": [],
        "new_idea_provenance": {
            "tier": "derived",
            "status_kind": "seeded_composition",
            "analogy_is_proof": False},
        "source_mechanism_evidence": [
            "pond ice insulates the water below"]}
out = te._transfer_leak_gate(
    fresh(["pond ice insulates the water below, so "
           "fish survive the winter"]),
    "apply the pond pattern to a greenhouse: how "
    "should the owner protect seedlings?", dict(bad2))
assert out["status"] == "low_confidence", out
assert not out.get("new_idea")

# ---- F8: indirect questions assert nothing ----
for q in ("tell me whether the night ferry carries "
          "freight across the estuary",
          "I wonder if smoke calms bees during harvest",
          "please explain how the sluice gate holds "
          "back runoff",
          "explain why the millpond stays full",
          "do you know whether the cooper bands barrels",
          "can you tell me how the lighthouse beam "
          "rotates",
          "let me know if the tank holds rainwater",
          "she asked whether the ferry crosses at dawn"):
    assert is_question_text(q), q
for a in ("the night ferry carries freight across "
          "the estuary",
          "the manual explains how pumps lift water",
          "smoke calms bees during harvest. how does "
          "it work?",
          "when rain falls, crops grow in wet fields"):
    assert not is_question_text(a), a
assert extract_relations(
    "tell me whether smoke calms bees") == []
assert extract_relations(
    "please explain how smoke calms bees") == []

# correction cannot supersede an indirect question, and
# legacy OUT rows naming one never vote as stale
m = fresh([])
m.observe("tell me whether the night ferry carries "
          "freight across the estuary at midnight",
          source="test")
m.observe("freight crosses the estuary aboard the "
          "night ferry at midnight every day",
          source="test")
rec = m.store.record_correction(
    "the night ferry carries passengers across the "
    "estuary at dawn, freight only at noon",
    negated="freight at midnight")
sup_texts = [s["text"] for s in rec["superseded"]]
assert not any(t.startswith("tell me") for t in
               sup_texts), sup_texts
assert any("freight crosses" in t for t in sup_texts)
# legacy row: hand-plant a correction superseding an
# indirect question; _out_sets must ignore it
rows = m.store.corrections()
rows.append({"assertion": "planted legacy row",
             "anchors": ["ferry"], "status": "in",
             "superseded": [{
                 "episode_id": 424242,
                 "text": "I wonder if the night ferry "
                         "carries freight at midnight",
                 "status": "out"}]})
m.store.set_state("corrections_v1", rows)
assert 424242 not in m.store.out_episode_ids()

# ---- F4: robustness null when no outcomes parsed ----
import predict as p
spec = {
    "objective": "move grain",
    "entities": [{"id": "silo", "properties": {
        "level": {"value": 80, "source": "stated",
                  "role": "capacity"}}},
        {"id": "demand", "properties": {
            "amount": {"value": 20, "source": "stated",
                       "role": "demand"}}}],
    "actions": [{"id": "serve", "cost": 1,
                 "preconditions": [{
                     "entity": "silo",
                     "property": "level", "op": ">=",
                     "value": 20}],
                 "effects": [{
                     "entity": "silo",
                     "property": "level", "op": "sub",
                     "value": 20}]}],
    "plan": [{"action": "serve", "repeat": 2}]}
model = p.build_world_model(spec)
sim = p.simulate_scenarios(model)
comp = sim["comparison"]
assert comp["outcomes_total"] == 0, comp
assert comp["robustness"] is None, comp
assert comp["robustness_meaningful"] is False, comp
disc = p.discovery_loop(model, max_iterations=2)
assert disc["stop_reason"] == "no_outcomes_parsed", disc

# ---- F3/F4: API matrix extensions ----
_db = tempfile.mktemp(suffix=".db")
os.environ["DB_PATH"] = _db
os.environ["OWNER_KEY"] = "round3-owner"
os.environ.pop("JAGMIND_REQUIRE_KEY", None)
os.environ.pop("RENDER", None)
os.environ.pop("RENDER_SERVICE_ID", None)
os.environ.pop("JAGMIND_PRODUCTION", None)
_s = Store(_db)
_s.set_state("corpus_version", 999)
_s.db.close()
import api
from fastapi.testclient import TestClient
c = TestClient(api.app, raise_server_exceptions=False)
OWNER = {"x-owner-key": "round3-owner"}
keys = {}
for name in ("FerryHelper", "MillHelper"):
    r = c.post("/connect", headers=OWNER,
               json={"name": name, "role": "assistant",
                     "field": "general"})
    assert r.status_code == 200, r.text
    keys[name] = {"x-api-key": r.json()["api_key"]}
    keys[name + "_id"] = r.json()["agent_id"]

# provenance bound to owning agent: FerryHelper earns a
# provenance row; MillHelper citing it is ignored
pid = api.store.save_provenance(
    "FerryHelper", "ferry task", "ferry idea",
    ["ferry"], [], [], confidence=0.5)
r = c.post("/feedback", headers=keys["MillHelper"],
           json={"thought": "ferry idea", "worked": True,
                 "provenance_id": pid})
assert r.status_code == 200, r.text
assert r.json().get("provenance_id") != pid, r.text
r = c.post("/feedback", headers=keys["FerryHelper"],
           json={"thought": "ferry idea", "worked": True,
                 "provenance_id": pid})
assert r.json().get("provenance_id") == pid, r.text
r = c.get("/agent/report", headers=keys["MillHelper"],
          params={"agent": "FerryHelper",
                  "power": "ferry plan",
                  "result": "it worked", "worked": "true",
                  "provenance_id": pid})
assert r.status_code == 200, r.text

# dispatch bound to creating agent; other agent's report
# refused, owner's report accepted, identity/trust are
# server-derived (claimed person/trust ignored)
created = api.store.create_dispatch({
    "signature": "round3-dispatch-1", "kind": "research",
    "question_slots": {"entities": ["ferry"],
                       "unknowns": []},
    "owner": {"kind": "agent",
              "id": keys["FerryHelper_id"],
              "name": "FerryHelper"}})
did = created["dispatch_id"]
r = c.post("/agent/report", headers=keys["MillHelper"],
           json={"agent": "FerryHelper",
                 "dispatch_id": did, "result": "done",
                 "worked": True, "simulated": False,
                 "new_observations": [{
                     "text": "the estuary ferry docks "
                             "beside the granary",
                     "person": "Owner",
                     "source_trust": 1.0}]})
assert r.json()["ok"] is False, r.text
assert r.json()["dispatch"]["refused"] == \
    "dispatch_not_yours", r.text
assert api.store.get_dispatch(did)["status"] == "open"
r = c.post("/agent/report", headers=keys["FerryHelper"],
           json={"agent": "Owner", "dispatch_id": did,
                 "result": "done", "worked": True,
                 "simulated": False,
                 "new_observations": [{
                     "text": "the estuary ferry docks "
                             "beside the granary",
                     "person": "Owner",
                     "source_trust": 1.0}]})
assert r.json()["ok"] is True, r.text
ep = api.store.db.execute(
    "SELECT person FROM episodes WHERE text LIKE "
    "'%estuary ferry docks%' ORDER BY id DESC "
    "LIMIT 1").fetchone()
assert ep and ep[0] == "FerryHelper", ep

# anonymous task ingestion stores no claimed person
r = c.post("/agent/task", json={
    "agent": "Owner",
    "task": "how should the granary clerk stack sacks "
            "so the oldest grain ships first?"})
assert r.status_code == 200, r.text
assert r.json().get("agent") == "untrusted", r.text
persons = [row[0] for row in api.store.db.execute(
    "SELECT DISTINCT person FROM episodes")]
assert "Owner" not in persons, persons

# production without OWNER_KEY fails closed on task and
# control routes; local keyless GET task still works
_saved = os.environ.pop("OWNER_KEY")
os.environ["RENDER"] = "true"
try:
    for method, url, payload in (
            ("get", "/agent/task?agent=X&task=hello",
             None),
            ("post", "/agent/task",
             {"agent": "X", "task": "hello there"}),
            ("post", "/agent/ask",
             {"agent": "X", "question": "what is a "
                                        "ferry?"}),
            ("get", "/think", None),
            ("post", "/task", {"text": "do a thing"}),
            ("post", "/agents/register",
             {"name": "X", "tools": [],
              "permissions": []}),
            ("post", "/ctrl/tasks",
             {"agent": "X", "goal": "win",
              "budget_steps": 3})):
        r = getattr(c, method)(url, json=payload) \
            if payload else getattr(c, method)(url)
        assert r.status_code == 401, (url, r.status_code)
finally:
    os.environ.pop("RENDER", None)
    os.environ["OWNER_KEY"] = _saved
r = c.get("/agent/task", params={
    "agent": "LocalHelper",
    "task": "मुझे नाव के बारे में बताओ"})
assert r.status_code == 200, r.text

print("mahnoor fix round3 OK")
