"""Mahnoor fix round 4 (F6/F8/F3/F4): phrasing-independent
transfer leak gate, broader indirect questions, provenance
bound by agent id, reserved names, require-key pending
rejection, production fail-closed routes, robustness null
consumers. Fresh neighbouring wordings throughout -- none
of these phrasings appeared in earlier rounds."""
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
    (["sea otters hold paws while sleeping so the raft "
      "does not drift apart on the current",
      "otter rafts anchor in kelp beds where the "
      "current slows near the shore"],
     "emulate sea otters for a night bus depot: how "
     "should drivers keep parked buses together in "
     "order through the night?"),
    (["beaver dams slow stream water and trap sediment "
      "behind woven branches across the channel",
      "beavers repair dam gaps quickly when water "
      "leaks through the branches"],
     "pattern a hillside farm terrace after beaver "
     "dams: how should farmers hold rainwater on "
     "steep slopes?"),
    (["a lighthouse rotates its beam so every stretch "
      "of coast gets light in turn through the night",
      "ships trust the lighthouse because the beam "
      "always returns on a predictable schedule"],
     "draw lessons from lighthouses for a single "
     "nurse checking many ward patients overnight"),
    (["reed beds filter marsh water because roots trap "
      "mud and slow the flow through dense stems",
      "reed beds shelter young fry among dense stems "
      "at the marsh edge in spring"],
     "inspired by reed beds, design a schoolyard "
     "drain: how should caretakers clean runoff "
     "before it reaches the playground?"),
    (["scout ants lay scent trails toward food and "
      "nestmates follow the strongest trail home",
      "a scent trail to exhausted food fades when "
      "ants stop renewing the scent"],
     "copy how scout ants mark routes for a parcel "
     "depot: how should dispatchers decide which "
     "delivery routes stay?"),
    # no transfer verb at all: structural gate still runs
    (["in a beehive, scout bees mark a rich flower "
      "patch and more bees follow the marked route",
      "a route to a poor flower patch fades when "
      "scout bees stop marking it"],
     "design a school library display rota for "
     "librarians deciding which book displays stay "
     "on the shelves"),
    # framing outside the helper's list entirely
    (["quarry pumps lift water from the pit because "
      "steam pressure drives the pistons upward",
      "quarry pumps stall when the boiler cools and "
      "pressure falls in the cylinder"],
     "propose a bakery oven routine in the manner of "
     "quarry pumps so bakers keep ovens hot all day"),
    (["a spider web catches insects because sticky "
      "threads hold whatever touches them lightly",
      "the spider repairs torn web threads each "
      "morning and waits at the centre for vibrations"],
     "treat the spider web as a blueprint for market "
     "guards noticing trouble early in the square"),
]
for seeds, task in CASES:
    r = te.think_task_fast(fresh(seeds), "t", task)
    sg = set().union(*(grams(s) for s in seeds))
    for surface in [r.get("new_idea") or "",
                    str(r.get("mind_says") or "")] + \
            [str(c) for c in r.get("candidates") or []]:
        leak = (grams(surface) & sg) - grams(task)
        assert not leak, (task, surface, leak)
    if r["status"] == "derived":
        assert r.get("source_mechanism_evidence"), \
            (task, r["status"], r.get("new_idea"))
        assert r["new_idea_provenance"].get(
            "analogy_is_proof") is False, task
    for w in te._headline_moves(r.get("new_idea") or ""):
        assert te._valid_move(w), (task, w)
    assert len(json.dumps(r)) <= 15500

# direct recall about the source itself still answers
r = te.think_task_fast(
    fresh(["termite mounds keep a steady temperature "
           "because chimneys draw hot air upward",
           "termites open and close mound vents as "
           "the day warms and cools"]),
    "t", "why do termite mounds keep a steady "
         "temperature?")
assert r["status"] == "done", r["status"]

# move validation vs the verb lexicon, punctuation-free
for w in ("lift", "funnel", "weave", "bubble",
          "stick", "melt", "thicken"):
    assert te._valid_move(w), w
for w in ("funnelle", "bubbling", "woven", "sticky",
          "off", "tam", "inkl", "dur", "los"):
    assert not te._valid_move(w), w
assert te._headline_moves(
    "whose moves are to lift; funnel -- and weave. "
    "Check the first round") == ["lift", "funnel",
                                  "weave"]
assert te._headline_moves(
    "moves: lift / funnel, weave") == ["lift",
                                        "funnel",
                                        "weave"]

# garbled moves in any punctuation abstain; clean
# lexicon moves stand derived with evidence stamped
_seed = ["quarry pumps lift water from the pit "
         "because steam pressure drives the pistons",
         "quarry pumps stall when the boiler cools"]
_task = ("apply the quarry pump pattern to a bakery: "
         "how should bakers keep ovens hot?")
for moves, ok in (("lift; funnel -- and weave", True),
                  ("lift, funnelle and weave", False),
                  ("lift; bubbling and weave", False),
                  ("woven, lift and weave", False),
                  ("lift, sticky and weave", False),
                  ("lift; off and weave", False)):
    bad = {"status": "derived", "confidence": 0.45,
           "new_idea": "Derived transfer hypothesis "
                       "for the bakery: bakers apply "
                       "the seeded pump pattern to "
                       "ovens, whose moves are to "
                       + moves + ". Check in the "
                       "first round whether ovens "
                       "improve.",
           "mind_says": "", "candidates": [],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._transfer_leak_gate(
        fresh(_seed), _task, dict(bad))
    if ok:
        # fragment frame never stands, clean moves or
        # not: rerouted composed headline or abstention
        assert "whose moves are to" not in str(
            out.get("new_idea") or ""), out
        if out["status"] == "derived":
            assert out.get("source_mechanism_evidence")
            assert out["new_idea_provenance"][
                "analogy_is_proof"] is False
    else:
        # garbled headline never stands: rerouted
        # clean through the seeded format, or abstains
        for garble in ("funnelle", "bubbling", "woven",
                       "sticky"):
            assert garble not in str(
                out.get("new_idea") or ""), (moves, out)
        for w in te._headline_moves(
                out.get("new_idea") or ""):
            assert te._valid_move(w), (moves, out)

# garble inside the seeded format itself abstains
# (no second reroute), punctuation notwithstanding
bad = {"status": "derived", "confidence": 0.45,
       "new_idea": "Derived transfer hypothesis for "
                   "the bakery: bakers apply the "
                   "seeded pump pattern to ovens, "
                   "whose moves are to lift; "
                   "funnelle -- and weave. Check in "
                   "the first round whether ovens "
                   "improve.",
       "mind_says": "", "candidates": [],
       "new_idea_provenance": {
           "tier": "derived",
           "status_kind": "seeded_composition",
           "analogy_is_proof": False},
       "source_mechanism_evidence": [
           "quarry pumps lift water from the pit"]}
out = te._transfer_leak_gate(fresh(_seed), _task,
                             dict(bad))
assert out["status"] == "low_confidence", out
assert not out.get("new_idea")

# leaking candidate / mind_says beside a clean headline
# are dropped / replaced, headline stands
bad = {"status": "derived", "confidence": 0.45,
       "new_idea": "Derived transfer hypothesis for "
                   "the bakery: bakers apply the "
                   "seeded pump pattern to ovens, "
                   "whose moves are to lift and "
                   "cool. Check in the first round "
                   "whether ovens improve.",
       "mind_says": "Quarry pumps lift water from "
                    "the pit because steam pressure "
                    "drives the pistons.",
       "candidates": [
           "Quarry pumps lift water from the pit "
           "because steam pressure drives the "
           "pistons for bakers."],
       "new_idea_provenance": {"tier": "derived"}}
out = te._transfer_leak_gate(fresh(_seed), _task,
                             dict(bad))
# fragment headline itself is garble now; whatever
# stands is composed clean or an honest abstention
assert "whose moves are to" not in str(
    out.get("new_idea") or ""), out
assert "steam pressure" not in str(
    out.get("mind_says")), out
assert "steam pressure" not in str(
    out.get("candidates")), out
assert not any("steam pressure" in str(c)
               for c in out.get("candidates") or [])

# ---- F8: broader indirect questions assert nothing ----
for q in ("confirm to the harbourmaster whether the "
          "ferry docked before the tide turned",
          "investigate for us why the millpond "
          "emptied overnight",
          "state whether the sluice gate was shut",
          "see how the web holds insects in wind",
          "check with the crew if the tank holds "
          "rainwater",
          "determine for the class how pumps lift "
          "water from a pit",
          "answer the keeper whether smoke calms bees",
          "report to the council how the dam slowed "
          "the flood",
          "describe to us whether the route faded",
          "we are curious how the raft stays together",
          "it is unknown whether the ferry crossed",
          "whether the tank holds rainwater is "
          "unknown",
          "how the dam holds the stream remains "
          "unclear",
          "nobody knows whether the trail faded",
          "the question remains how the web holds",
          "tell me about how the sluice holds runoff",
          "it remains to be determined whether the "
          "ferry crossed"):
    assert is_question_text(q), q
    assert extract_relations(q) == [], q
for a in ("the manual explains how pumps lift water",
          "the crew checks whether the tank holds "
          "water each morning",
          "the curious keeper checks whether the "
          "tank holds water",
          "the report describes how the sluice holds "
          "runoff after rain",
          "smoke calms bees during harvest",
          "when rain falls, crops grow in wet "
          "fields"):
    assert not is_question_text(a), a
assert extract_relations(
    "smoke calms bees during harvest")

# ---- F4: robustness null consumers ----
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
assert comp["feasible_meaningful"] is False, comp
for row in sim["scenarios"]:
    assert row["metrics"]["feasible"] is None, row
    assert row["metrics"]["feasibility"] is None, row
    assert row["metrics"]["feasible_meaningful"] \
        is False, row
cf = p.counterfactual(model, {"kind": "simultaneous"})
assert cf["outcome_delta"]["feasibility"] is None, cf
# null-robustness recombination confidence capped
sources = [{
    "candidate_id": "src1", "move": "regulated",
    "entities": ["charger", "battery"],
    "bridge": {"bridge_path": ["charger", "battery"],
               "relation_type": "regulates"},
    "source_memory_ids": [11],
    "actions": [{"id": "charge", "cost": 1,
                 "preconditions": [{
                     "entity": "battery",
                     "property": "level", "op": "<=",
                     "value": 90}],
                 "effects": [{
                     "entity": "battery",
                     "property": "level", "op": "add",
                     "value": 10}]}]}]
base = p.build_world_model({
    "entities": [
        {"id": "server", "properties": {"level": {
            "value": 50, "source": "stated",
            "role": "capacity"}}},
        {"id": "queue", "properties": {"length": {
            "value": 5, "source": "stated"}}}]})
recs = p.recombine_mechanisms(sources,
                              ["server", "queue"],
                              base_model=base)
simulated = [r for r in recs if r["simulation"]]
assert simulated, recs
for r in simulated:
    assert r["simulation"]["robustness"] is None, r
    assert r["confidence"] <= 0.5, r

# ---- F3/F4: API matrix ----
_db = tempfile.mktemp(suffix=".db")
os.environ["DB_PATH"] = _db
os.environ.pop("OWNER_KEY", None)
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
# pending key minted locally before auth is configured
r = c.post("/connect", json={"name": "PendingHelper",
                             "role": "assistant",
                             "field": "general"})
assert r.status_code == 200, r.text
assert r.json()["scope"] == "pending", r.text
PENDING = {"x-api-key": r.json()["api_key"]}
os.environ["OWNER_KEY"] = "round4-owner"
OWNER = {"x-owner-key": "round4-owner"}
keys = {}
for name in ("FerryHelper", "MillHelper",
             "FerryHelper"):  # same name, second agent
    r = c.post("/connect", headers=OWNER,
               json={"name": name, "role": "assistant",
                     "field": "general"})
    assert r.status_code == 200, r.text
    keys.setdefault(name, []).append(
        ({"x-api-key": r.json()["api_key"]},
         r.json()["agent_id"]))
ferry1, ferry1_id = keys["FerryHelper"][0]
ferry2, ferry2_id = keys["FerryHelper"][1]
mill, mill_id = keys["MillHelper"][0]
assert ferry1_id != ferry2_id
# reserved server-identity names refused at /connect
for name in ("Owner", "UNTRUSTED", " owner ",
             "untrusted"):
    r = c.post("/connect", headers=OWNER,
               json={"name": name, "role": "assistant",
                     "field": "general"})
    assert r.status_code == 400, (name, r.text)
# provenance bound by agent id, not name: the second
# FerryHelper cannot cite the first one's row
pid = api.store.save_provenance(
    "FerryHelper", "ferry task", "ferry idea",
    ["ferry"], [], [], confidence=0.5,
    agent_id=ferry1_id)
assert api.store.get_provenance(pid)["agent_id"] == \
    ferry1_id
r = c.post("/feedback", headers=ferry2,
           json={"thought": "ferry idea",
                 "worked": True, "provenance_id": pid})
assert r.json().get("provenance_id") != pid, r.text
r = c.post("/feedback", headers=ferry1,
           json={"thought": "ferry idea",
                 "worked": True, "provenance_id": pid})
assert r.json().get("provenance_id") == pid, r.text
# GET /agent/report dispatch binding (reporter passed):
# another agent's GET report is refused, owner's works
created = api.store.create_dispatch({
    "signature": "round4-dispatch-1", "kind": "research",
    "question_slots": {"entities": ["ferry"],
                       "unknowns": []},
    "owner": {"kind": "agent", "id": ferry1_id,
              "name": "FerryHelper"}})
did = created["dispatch_id"]
r = c.get("/agent/report", headers=mill, params={
    "agent": "FerryHelper", "dispatch_id": did,
    "result": "done", "worked": "true",
    "simulated": "false"})
assert r.json()["ok"] is False, r.text
assert api.store.get_dispatch(did)["status"] == "open"
r = c.get("/agent/report", headers=ferry1, params={
    "agent": "FerryHelper", "dispatch_id": did,
    "result": "done", "worked": "true",
    "simulated": "false"})
assert r.json()["ok"] is True, r.text
# require-key mode rejects pending scope on POST and
# agent routes; trusted agent still passes
os.environ["JAGMIND_REQUIRE_KEY"] = "1"
try:
    r = c.post("/agent/task", headers=PENDING, json={
        "agent": "PendingHelper",
        "task": "how should the clerk stack sacks?"})
    assert r.status_code == 401, r.text
    r = c.get("/agent/task", headers=PENDING, params={
        "agent": "PendingHelper",
        "task": "how should the clerk stack sacks?"})
    assert r.status_code == 401, r.text
    r = c.post("/observe", headers=PENDING, json={
        "text": "the ferry crosses the river"})
    assert r.status_code == 401, r.text
    r = c.post("/agent/task", headers=ferry1, json={
        "agent": "FerryHelper",
        "task": "how should the clerk stack sacks "
                "so the oldest grain ships first?"})
    assert r.status_code == 200, r.text
finally:
    os.environ.pop("JAGMIND_REQUIRE_KEY", None)
# production without OWNER_KEY fails closed on the
# thought/world routes too
_saved = os.environ.pop("OWNER_KEY")
os.environ["RENDER"] = "true"
try:
    for method, url, payload in (
            ("post", "/world/simulate",
             {"task": "move grain from a silo"}),
            ("get", "/imagine?seed=rain", None),
            ("get", "/own-thought", None),
            ("get", "/sentence-chain?seed=rain", None),
            ("get", "/sentence-dive?seed=rain", None)):
        r = getattr(c, method)(url, json=payload) \
            if payload else getattr(c, method)(url)
        assert r.status_code == 401, (url,
                                      r.status_code)
finally:
    os.environ.pop("RENDER", None)
    os.environ["OWNER_KEY"] = _saved

print("mahnoor fix round4 OK")
