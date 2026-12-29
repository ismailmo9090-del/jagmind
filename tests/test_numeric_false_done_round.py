"""Numeric false-done hole (fresh shapes): bare
exactly/verbatim is not a hold instruction, exact
quantity asks keep done only with a derived value bound
to the asked unit plus derivation proof, route taxonomy
pools rehearsal/tier0 separately, features.route is
persisted, and per-route Beta caps follow judged n."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# trigger: bare exactly/verbatim + year/room digits is
# a quantity ask, never a rehearsal register
for task in (
        "Exactly how many passengers will board trains "
        "at Lucknow Junction on 9 November 2028?",
        "Tell me verbatim how many litres of rain will "
        "fall in Jaipur during August 2029.",
        "Exactly how many visitors will enter the museum "
        "during room 4217 opening week next spring?",
        "Remember exactly how many visitors will come "
        "to the fort in 2028."):
    assert te._rehearsal_register(task) is None, task
    r = te.think_task_fast(fresh(), "t", task)
    assert r["status"] == "low_confidence", (task, r)
    assert not r["new_idea"], (task, r["new_idea"])
    assert r["confidence"] <= 0.35, r["confidence"]
print("OK exact future count abstains, no metadata done")

# legit rehearsal still works, own route, Beta cap n<10
m = fresh()
task = ("Remember the gate code 4819206 in quiet with "
        "no interruption, then repeat it exactly.")
r = te.think_task_fast(m, "t", task)
assert r["status"] == "done", r
assert "4819206" in r["new_idea"]
prov = r["new_idea_provenance"]
assert prov["confidence_route"] == "rehearsal-register", prov
assert r["confidence"] <= 0.5, r["confidence"]
feats = m.store.get_provenance(
    r["provenance_id"])["features"]
assert feats["route"] == "rehearsal-register", feats
m.feedback(task, True, provenance_id=r["provenance_id"],
           agent="t")
rel = m.store.route_reliability("rehearsal-register")
assert rel["n"] == 1 and rel["cap"] == 0.5, rel
assert m.store.route_reliability("composed")["n"] == 0
print("OK legit rehearsal done, route persisted+counted")

# derivable rate: done with derived value+unit, proof
m = fresh()
r = te.think_task_fast(
    m, "t", "A tank holds 240 litres and drains at 12 "
    "litres per hour. Exactly how many hours until it "
    "is empty?")
assert r["status"] == "done", (r["status"], r["new_idea"])
assert "0.83" in r["new_idea"] and "day" in r["new_idea"]
assert r["new_idea_provenance"]["numeric_gate"]["proof"]
assert r["new_idea_provenance"][
    "confidence_route"] == "tier0-operator", \
    r["new_idea_provenance"]
print("OK derivable rate done with value+unit+proof")

# numeric gate unit: invented value, no proof -> demote
# naming the missing operand; process headline -> abstain
m = fresh()
r = te._final_done_gate(
    m, "Exactly how many visitors will come to the "
    "fort on 14 March 2028?",
    {"status": "done", "confidence": 0.68,
     "candidates": [], "candidate_ranking": [
         {"kind": "rehearsal-register"}],
     "latency": {"tier": "tier0-epistemic"},
     "new_idea": "2028 -- held as 202 / 8 (5 syllables, "
     "register strength 1.0)"})
assert r["status"] == "low_confidence", r
assert not r["new_idea"]
assert "missing" in r["low_confidence_reason"]
assert r["curiosity_question"]
r = te._final_done_gate(
    m, "Exactly how many chairs are in the hall?",
    {"status": "done", "confidence": 0.68,
     "candidates": [], "candidate_ranking": [],
     "new_idea": "The hall holds 180 chairs because "
     "rows fill the hall floor."})
assert r["status"] in ("derived", "low_confidence"), r
assert "no derivation" in r["low_confidence_reason"] or \
    "missing" in r["low_confidence_reason"]
print("OK numeric gate demotes unproven exact values")

# headline arithmetic over stated operands earns done
r = te._final_done_gate(
    m, "A hall has 12 rows with 15 chairs in each row. "
    "Exactly how many chairs are there in total?",
    {"status": "done", "confidence": 0.68,
     "candidates": [], "candidate_ranking": [],
     "new_idea": "12 rows of 15 chairs give 180 chairs "
     "in total."})
assert r["status"] == "done", r
assert r["new_idea_provenance"]["numeric_gate"][
    "proof"] == "headline-arithmetic"
print("OK headline arithmetic proof passes")

# Beta caps by n: n<10 cap 0.50, 10<=n<30 posterior
# mean, n>=30 upper 80% bound; failures cap only
# their own route
m = fresh()
for i in range(12):
    m.store.save_feedback_record(
        "t", "x", worked=(i < 3), provenance_id=None,
        confidence=0.5, features={"route": "composed"},
        result="")
rel = m.store.route_reliability("composed")
assert rel["n"] == 12, rel
assert rel["cap"] == rel["posterior_mean"] < 0.5, rel
assert m.store.route_reliability(
    "rehearsal-register")["cap"] == 0.5
for i in range(24):
    m.store.save_feedback_record(
        "t", "x", worked=True, provenance_id=None,
        confidence=0.5, features={"route": "composed"},
        result="")
rel = m.store.route_reliability("composed")
assert rel["n"] == 36 and rel["cap"] == rel["ci80"][1], rel
assert rel["cap"] > rel["posterior_mean"], rel
print("OK per-route Beta caps by judged n")
print("numeric false-done round OK")
