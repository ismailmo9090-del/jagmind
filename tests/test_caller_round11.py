"""Caller-power round 11: computed share/rotation,
perturbation simulation, procedural operator decision
seed, decision-seed difference mapping, seed census
metrics, distinctive-content development audit.
General classes only."""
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


def parts(task, seeds=()):
    r = te.think_task_fast(fresh(seeds), "caller", task)
    assert r.get("caller_work"), (task, r.get("llm"))
    st = r["caller_work"]["structure"]
    return st, st["mechanism_skeleton"]["parts"]


# computed share with remainder + failing scenario
st, ps = parts(
    "How can a school with 250 students and "
    "6 computers give everyone weekly computer time?")
share = [p for p in ps if p["kind"] == "computed_share"]
assert share and share[0]["roles"]["remainder"] == 4, ps
assert share[0]["load_bearing"]

st, ps = parts(
    "How can a school with 300 students and "
    "6 computers give everyone weekly computer time?")
kinds = {p["kind"] for p in ps if p["load_bearing"]}
assert "computed_share" in kinds, ps
assert "simulation_result" in kinds, ps
assert st["mechanism_skeleton"]["seed_strength"] == \
    "held-or-computed"
metrics = st["structure_metrics"]
assert metrics["seed_strength"] == "held-or-computed"
assert metrics["load_bearing_by_origin"].get(
    "computed", 0) >= 2, metrics
assert "computed_share" in metrics["load_bearing_kinds"]

# single-quantity rotation: last waits N-1
st, ps = parts(
    "Design a queue system for a water tap shared "
    "by forty households in the morning.")
share = [p for p in ps if p["kind"] == "computed_share"]
assert share and share[0]["roles"]["value"] == 39, ps

# procedural operator decision seed + wall elimination
st, ps = parts(
    "Invent a way for a small library to lend "
    "umbrellas without a deposit.")
dec = [p for p in ps if p["kind"] == "decision_seed"
       and p["load_bearing"]]
assert dec, ps
assert "collateral" in (
    dec[0]["roles"].get("eliminated") or []), dec
assert dec[0]["roles"].get("shortlist"), dec

# property decision seed: difference kinds map to
# closing property classes (was never firing)
st, ps = parts(
    "Keep the seedlings dry and safe using a thick "
    "blanket, a wooden crate and a paper sheet, "
    "and explain the mechanism.")
dec = [p for p in ps if p["kind"] == "decision_seed"]
assert dec, ps

# distinctive-content audit: mentioning the computed
# share develops it; generic words do not
task = ("How can a school with 300 students and "
        "6 computers give everyone weekly computer "
        "time?")
st, ps = parts(task)
links = {p["id"]: p["text"] for p in ps}
good = [{
    "mechanism": "Each computer serves 50 students "
                 "in a weekly rotation because the "
                 "computed share is 50 each, so the "
                 "timetable gives every student a "
                 "slot and the list is checked daily.",
    "evidence_links": [ps[0]["id"]],
    "falsifier": "Students miss their weekly slot "
                 "in the rotation list.",
    "seed_parts_used": [p["id"] for p in ps
                        if p["load_bearing"]],
    "caller_added": ["timetable checking"]}]
scored = te._llm_score_candidates(
    task, st, links, good, caller=True)
audit = scored[0]["origin_audit"]
assert audit["load_bearing_developed"], audit
ab = te._seed_ablation(task, st, links, good)
assert ab["full"]["developed_load_bearing"] > \
    ab["seed_removed"]["developed_load_bearing"], ab

print("test_caller_round11 PASS")

# feelings flip proof: top need carries a
# counterfactual selection proof, or is suppressed
st, ps = parts(
    "Design a rota so hospital night staff share "
    "rest breaks fairly.")
fb = st["feelings_bias"]
if fb["top_need"]:
    assert fb["flip_proof"]["selection_flipped"], fb
    assert fb["flip_proof"]["state_dependent"] or \
        fb["flip_proof"]["direction_flipped"], fb
else:
    assert fb.get("suppressed"), fb
print("round11 feelings flip OK", fb["top_need"])

# router speech-act eligibility: question and
# noun-ask forms issue caller work
for _t in [
        "What should a night guard do when the "
        "gate bell stops working?",
        "Ways to keep a shared well clean for "
        "everyone who uses it?",
        "Advice for a tailor whose customers "
        "arrive all at once in the evening?"]:
    _r = te.think_task_fast(fresh(), "caller", _t)
    assert _r.get("caller_work") or \
        _r["status"] == "done", (_t, _r["status"])

# relation-shaped precedent: chain verbs match the
# goal with no shared nouns
st, ps = parts(
    "Invent a way for neighbours to share garden "
    "tools without arguments.",
    seeds=["A clerk records each borrowed key and "
           "the desk returns the token when the key "
           "comes back."])
prec = [p for p in ps
        if p["kind"] == "precedent_relation"]
assert prec, ps

# propose repair loop: repairable failure gets named
# reasons + one resubmit; second failure gates
m = fresh()
r = te.think_task_fast(
    m, "caller",
    "Invent a way for a small library to lend "
    "umbrellas without a deposit.")
cw = r["caller_work"]
bad = {"candidates": [{
    "mechanism": "Use a card.",
    "evidence_links": [],
    "falsifier": "It fails."}]}
out = te.submit_caller_work(m, cw["work_id"], bad)
res = out["result"]
assert res.get("caller_work"), res
assert res["caller_work"].get("repair"), res
assert res["caller_work"]["repair"]["reasons"], res
cw2 = res["caller_work"]
out2 = te.submit_caller_work(m, cw2["work_id"], bad)
res2 = out2["result"]
assert not res2.get("caller_work"), res2
assert res2["llm"]["outcome"] == "gated_out", res2
print("round11 router/repair/relation OK")

# front-gate false-done: raw operator headline
# demotes to caller work with computed seed
r = te.think_task_fast(
    fresh(), "caller",
    "Design a system for a library van visiting "
    "12 villages with 400 books each week.")
assert r.get("caller_work"), r["status"]
assert r["caller_work"]["structure"][
    "mechanism_skeleton"]["seed_strength"] == \
    "held-or-computed"

# correction always applied: correction + question
# issues caller work, never echo-abstains
r = te.think_task_fast(
    fresh(["The pharmacy closes at 8 in the "
           "evening."]), "caller",
    "Correction: the pharmacy does not close at 8 "
    "in the evening; it closes at 10 in the "
    "evening. A nurse finishes at 8:40 and needs "
    "25 minutes to reach it. Can she collect "
    "medicine the same evening?")
assert r.get("caller_work"), (r["status"], r.get("llm"))
print("round11 front-gate/correction OK")
