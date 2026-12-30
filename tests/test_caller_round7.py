"""Caller-power round 7: own-template false-done
elimination, role-binding origin audit, bridge/gap/
simulation seed parts, feelings prose suppression +
steering priced, propose-gate soft calibration.
General classes only; no blind-task tuning."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
for _k in [k for k in list(os.environ)
           if k.startswith("JAGMIND_LLM")]:
    del os.environ[_k]
import task_engine as te
from mind import Mind
from store import Store


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# 1. own speculative template never done, caller issued
m = fresh()
r = te.think_task_fast(
    m, "caller",
    "Combine a lighthouse rotation with a library "
    "lending desk to invent a night service for "
    "harbour workers.")
assert r["status"] != "done", r["status"]
assert r.get("caller_work"), r.get("status")
cw = r["caller_work"]
parts = cw["structure"]["mechanism_skeleton"]["parts"]
# round8 honest tiering: bridge is decomposition,
# not load-bearing (round11 operator seed may be
# held load-bearing beside it)
assert any(p["kind"] == "bridge_move"
           and not p["load_bearing"]
           for p in parts), parts
assert "seed_bindings" in json.dumps(
    cw["output_schema"])

# 2. binding-verified development: paraphrase counts
_bridge_id = [p["id"] for p in parts
              if p["kind"] == "bridge_move"][0]
links = [p["id"] for p in
         cw["structure"].get("typed_propositions")
         or []] + [_bridge_id]
cand = {
    "mechanism": (
        "The lighthouse rotation sets a visible "
        "rhythm because each sweep marks when "
        "harbour workers can collect and return "
        "library books at the lending desk, so the "
        "night service runs in rounds workers "
        "already time by the light, with a paper "
        "ledger fallback if the lamp fails."),
    "evidence_links": links,
    "falsifier": "If workers do not arrive in "
                 "rhythm with the rotation over two "
                 "weeks, the mechanism is wrong.",
    "confidence_rationale": "develops bridge",
    "seed_parts_used": [_bridge_id],
    "seed_bindings": [{
        "seedpart_id": _bridge_id,
        "agent": "lighthouse rotation",
        "patient": "library lending desk",
        "relation_kept": "sets rhythm for",
        "breaks_if_addressed": "rotation is "
                               "regular and visible "
                               "from harbour"}],
    "caller_added": ["paper ledger fallback"],
    "speculation_label": "speculation"}
out = te.submit_caller_work(
    m, cw["work_id"], {"candidates": [cand]})
assert out["ok"], out
assert out["result"]["llm"]["passing"] == 1, out
assert out["result"]["caller_work"]["work_type"] \
    == "criticise_candidates"

# 3. claim classes stay hard at propose: certainty
# guarantee + coined proper noun gate out even when
# speculation labelled (Mahnoor protocol contract)
m2 = fresh()
r2 = te.think_task_fast(
    m2, "caller",
    "Design a rota so volunteers greet visitors "
    "at a clinic desk without a phone app.")
assert r2.get("caller_work"), r2.get("status")
cw2 = r2["caller_work"]
links2 = [p["id"] for p in
          cw2["structure"].get("typed_propositions")
          or []]
cand2 = {
    "mechanism": (
        "A GreeterWheel board at the clinic desk "
        "will definitely work because each "
        "volunteer moves a named peg when they "
        "arrive, so visitors see who greets next "
        "and the rota fills itself without a phone "
        "app, with a paper list fallback."),
    "evidence_links": links2,
    "falsifier": "If visitors wait longer over "
                 "two weeks, the mechanism is wrong.",
    "confidence_rationale": "board state",
    "seed_parts_used": [],
    "caller_added": ["peg board"],
    "speculation_label": "speculation"}
out2 = te.submit_caller_work(
    m2, cw2["work_id"], {"candidates": [cand2]})
assert out2["ok"], out2
assert out2["result"]["llm"]["outcome"] == \
    "gated_out", out2["result"]["llm"]

# 4. feelings prose suppressed without appraisal
fd = te._compact_feelings_deep({
    "needs": {"seek": 0.5}, "deficits": {"seek": 0.02},
    "appraisal": {"valence": 0.1, "arousal": 0.1},
    "mind_wants": "boilerplate", "mind_fears": "x",
    "tone_for_agent": "y"})
assert "mind_wants" not in fd, fd
assert fd["feelings_prose_suppressed"] is True
fd2 = te._compact_feelings_deep({
    "needs": {}, "deficits": {"care": 0.2},
    "appraisal": {"loss": 0.4},
    "mind_wants": "real", "mind_fears": "x",
    "tone_for_agent": "y"})
assert fd2.get("mind_wants") == "real", fd2

# 5. issuance verbs: simulate/combine frames issue
for task in (
        "Simulate how a chess club adapts over "
        "one season if beginners play only short "
        "games for the first month.",
        "Design a three-seat bench arrangement so "
        "a shy visitor and a newcomer can each "
        "choose how much conversation to join."):
    rr = te.think_task_fast(fresh(), "caller", task)
    assert rr.get("caller_work"), (task, rr["status"])

print("test_caller_round7 PASS")
