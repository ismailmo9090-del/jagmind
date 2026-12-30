"""Caller-power round 6 (Kabir/Zoya/Ayaan/Farhan):
correction quantity scope, feelings structural
appraisal + steering depth, precedent skeleton depth
+ origin tiers, benign matching issuance. General
classes only; no blind-task tuning."""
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


def run(task, seeds=()):
    return te.think_task_fast(fresh(seeds), "caller", task)


def chain(seeds, task, mech, declare=None):
    m = fresh(seeds)
    r = te.think_task_fast(m, "caller", task)
    cw = r.get("caller_work")
    assert cw, (task, r.get("status"), r.get("llm"))
    st = cw["structure"]
    links = [p["id"] for p in st["typed_propositions"]]
    links += [c["id"] for c in st.get("corrections") or []]
    cand = {"mechanism": mech, "evidence_links": links,
            "falsifier": "If it fails when tried, this "
                         "reasoning is wrong.",
            "confidence_rationale": "applies structure",
            "speculation_label": "speculation"}
    if declare:
        cand.update(declare(st))
    for _step in range(4):
        if _step == 0:
            payload = {"candidates": [cand]}
        elif cw["work_type"] == "criticise_candidates":
            payload = {"critiques": [{
                "index": 0, "score": 0.8,
                "objection": "timing may slip"}]}
        else:
            payload = {"verbalisation": mech}
        out = te.submit_caller_work(m, cw["work_id"], payload)
        assert out["ok"], out
        res = out["result"]
        assert len(json.dumps(res)) <= 15500
        cw = res.get("caller_work")
        if not cw:
            return res
    raise AssertionError("chain did not finish")


# --- 1. correction applied: per-quantity negation scope ---
# unit shapes: denied value banned, corrected citable,
# in every surface arrangement of the same class
_shapes = [
    ("the hall holds not 60 but 40 people", 40, 60),
    ("the hall holds 40 people, not 60", 40, 60),
    ("the hall does not hold 60 people; it holds "
     "40 people", 40, 60),
    ("the ticket costs 45 rupees instead of 60 rupees",
     45, 60),
    ("the class has 28 students rather than 35", 28, 35),
    ("the ferry carries eighteen bicycles not "
     "twenty-five", 18, 25),
    ("the pump takes not 20 minutes but 35 minutes",
     35, 20),
]
for _assertion, _good, _bad in _shapes:
    _cit, _ban = te._correction_quantities(_assertion, [])
    assert _good in [v for v, _c, _s in _cit], (
        _assertion, _cit, _ban)
    assert _bad in [v for v, _c, _s in _ban], (
        _assertion, _cit, _ban)
    assert _bad not in [v for v, _c, _s in _cit], (
        _assertion, _cit)
# negation binding another noun does not ban the value;
# not-only affirms
_cit, _ban = te._correction_quantities(
    "the hall has no deposit and holds 40 people", [])
assert [v for v, _c, _s in _cit] == [40.0], (_cit, _ban)
_cit, _ban = te._correction_quantities(
    "the class holds not only 40 but 50 students", [])
assert {v for v, _c, _s in _cit} == {40.0, 50.0}, _cit
# superseded quantity banned even when the assertion
# never mentions it
_cit, _ban = te._correction_quantities(
    "the hall holds 40 people",
    ["The hall holds 60 people for events."])
assert 60.0 in [v for v, _c, _s in _ban], (_cit, _ban)

# end to end: corrected value usable in follow-up
# reasoning, headline carries the applied correction
res = chain(
    ["The hall holds 60 people for events.",
     "correction: the hall holds not 60 but 40 people"],
    "How should we plan seating and ticket sales for "
    "the hall event?",
    "Sell only 40 tickets because the hall holds 40 "
    "people, so capping sales at 40 keeps every ticket "
    "holder seated in the hall.")
assert res["status"] == "derived", res
assert "40" in res["new_idea"], res["new_idea"]
res = chain(
    ["correction: the ferry carries eighteen bicycles "
     "not twenty-five"],
    "How should the ferry crew plan bicycle loading "
    "for the crossing?",
    "Load eighteen bicycles because the ferry carries "
    "eighteen bicycles, so the crew stops boarding "
    "bicycles once eighteen are secured on deck.")
assert res["status"] == "derived", res
# superseded value applied instead: gated, never derived
res = chain(
    ["correction: the ticket costs 45 rupees instead "
     "of 60 rupees"],
    "How should the stall price tickets and plan the "
    "day's takings?",
    "Price each ticket at 60 rupees because the ticket "
    "costs 60 rupees, so the stall totals takings from "
    "60 rupees per ticket sold.")
assert res["status"] != "derived", res
print("round6 correction scope OK")
