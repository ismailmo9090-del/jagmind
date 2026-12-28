"""Procedural + reflection records (blueprint 4D/10, Stages 1/3).

Writers are real (feedback deliberate outcome, consolidation
pattern + repeated success markers), records are structured
with support ids, originals are never overwritten, and
candidate generation actually reads them: paired control --
same mind, same candidate, score differs with vs without the
procedure record, and a failure report moves it back down.
Fresh domain (repair cafe), temp DBs only.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from store import Store
from mind import Mind


def fresh():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return m


# --- feedback writer: deliberate action becomes a procedure ---
m = fresh()
m.observe("heating element faults stop kettles boiling",
          source="test")
r = m.feedback("continuity test on the heating element",
               worked=True, result="element replaced, kettle boils",
               deliberate=True,
               action="run continuity test before replacing element",
               outcome="fault isolated to the element")
pid = r.get("procedure_written")
assert pid, r
procs = m.store.procedures_for(["continuity", "element"])
assert procs and procs[0]["id"] == pid, procs
proc = procs[0]
assert proc["preconditions"], proc
assert proc["steps"] and proc["steps"][0]["action_words"], proc
assert proc["expected_results"], proc
assert proc["validation_method"], proc
assert proc["success_count"] == 1 and \
    proc["failure_count"] == 0, proc

# failure report against the same procedure demotes it and
# keeps the failure case; the record is refined, not replaced
r2 = m.feedback("continuity test on the heating element",
                worked=False,
                result="element passed but thermostat failed",
                deliberate=True,
                action="run continuity test before replacing element",
                outcome="fault was the thermostat")
assert r2.get("procedure_written") == pid, r2
proc = m.store.procedures_for(["continuity", "element"])[0]
assert proc["success_count"] == 1 and \
    proc["failure_count"] == 1, proc
assert proc["failure_cases"], proc

# --- paired control: generation reads the procedure record ---
# (concept-word chain: name/junk words sink evaluate() to the
# score floor by design, which would mask the record bonus)
cand = {"kind": "walk", "method": "walk",
        "chain": ["rain", "crops", "fields", "water"]}
m_with, m_without = fresh(), fresh()
for mm in (m_with, m_without):
    mm.observe("rain helps crops grow in fields", source="test")
    mm.observe("people talk and trust grows with care",
               source="test")
m_with.store.save_procedure(
    name="irrigation check",
    preconditions=["rain", "fields"],
    steps=[{"action_words": ["check", "rain", "water",
                             "fields"]}],
    expected_results="crops watered evenly",
    limitations=["heavy rain floods low fields"],
    failure_cases=["flooded field after storm"],
    validation_method="harvest outcome report",
    support_ids=[1, 2], success=4, failure=1,
    provenance="test",
    words=["rain", "crops", "fields", "water"])
ev_with = m_with.generator.evaluate(dict(cand))
ev_without = m_without.generator.evaluate(dict(cand))
assert ev_without["record_bonus"] == 0, ev_without
assert ev_with["record_bonus"] > 0, ev_with
assert ev_with["score"] > ev_without["score"], \
    (ev_with["score"], ev_without["score"])
assert ev_with["procedure_support"], ev_with
assert ev_with["procedure_support"][0]["overlap"] >= 2

# failure-prone procedure bids the same candidate DOWN
m_fail = fresh()
m_fail.observe("rain helps crops grow in fields", source="test")
m_fail.observe("people talk and trust grows with care",
               source="test")
m_fail.store.save_procedure(
    name="irrigation check",
    steps=[{"action_words": ["check", "rain"]}],
    success=0, failure=5, provenance="test",
    words=["rain", "crops", "fields", "water"])
ev_fail = m_fail.generator.evaluate(dict(cand))
assert ev_fail["record_bonus"] < 0, ev_fail
assert ev_fail["score"] < ev_without["score"]

# outcome report by procedure_id moves confidence
before = m_with.store.procedures_for(["rain", "crops"])[0]
m_with.feedback("irrigation check", worked=False,
                result="field flooded",
                procedure_id=before["id"])
after = m_with.store.procedures_for(["rain", "crops"])[0]
assert after["failure_count"] == before["failure_count"] + 1
assert after["confidence"] < before["confidence"]

# --- consolidation writer: reflection from repeated pattern ---
m = fresh()
for t in ("volunteers test heating elements with continuity meters",
          "heating elements fail often in old kettles",
          "continuity meters reveal heating element breaks",
          "repair volunteers check heating elements first"):
    m.observe(t, source="test")
eps_before = [(e["id"], e["text"])
              for e in m.store.recent_episodes(10)]
out = m.dream()
assert out.get("reflections_written"), out
refs = m.store.reflections_for(["heating", "elements"])
assert refs, "reflection not retrievable"
ref = refs[0]
assert len(ref["evidence_ids"]) >= 3, ref
assert ref["confidence"] > 0.4, ref
assert ref["claim_relations"], ref
# originals preserved byte-identical
eps_after = [(e["id"], e["text"])
             for e in m.store.recent_episodes(10)]
assert eps_before == eps_after

# reflection also steers evaluation (paired): same episodes,
# one mind consolidated (reflection written), the other not
m_ref = fresh()
for t in ("rain helps crops grow in wet fields",
          "crops need rain during dry weeks",
          "farmers watch rain over crop fields",
          "rain returns and crops recover in fields"):
    m_ref.observe(t, source="test")
m_ref.dream()
cand2 = {"kind": "walk", "method": "walk",
         "chain": ["rain", "crops", "fields"]}
ev_ref = m_ref.generator.evaluate(dict(cand2))
m_plain = fresh()
for t in ("rain helps crops grow in wet fields",
          "crops need rain during dry weeks",
          "farmers watch rain over crop fields",
          "rain returns and crops recover in fields"):
    m_plain.observe(t, source="test")
ev_plain = m_plain.generator.evaluate(dict(cand2))
assert ev_ref["reflection_support"], ev_ref
assert ev_ref["record_bonus"] > ev_plain["record_bonus"]

# --- consolidation writer: procedure from repeated success ---
m = fresh()
m.observe("toasters trip the workshop breaker switch",
          source="test")
for _ in range(3):
    m.feedback("inspect cord then test element then replace",
               worked=True, result="toaster repaired")
out = m.dream()
assert out.get("procedures_written"), out
procs = m.store.procedures_for(["inspect", "cord", "element"])
assert procs, "consolidation procedure not retrievable"
assert procs[0]["success_count"] >= 2, procs[0]
# repeated sleep does not inflate counts (refractory or
# evidence-set counts)
m.dream()
procs2 = m.store.procedures_for(["inspect", "cord", "element"])
assert procs2[0]["success_count"] == \
    procs[0]["success_count"], (procs, procs2)

# --- typed-record recall beside episode recall ---
records = m.store.recall_records("inspect cord element")
assert records["procedures"], records
ans = m.recall("toasters breaker switch")
assert ans["found"], ans
assert "records" in ans, ans.keys()

print("procedure/reflection records OK")
