"""Caller-power round 8: honest seed tiering,
decision/threshold seed, audit hardening, coherence
restore markers, verbalise OR, feelings attachment.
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


# decomposition-only seed is labelled, not load-bearing
# round11: lending now carries a procedural operator
# decision seed (held), so decomposition-only is
# checked on a task with no difference/quantity seed
r = te.think_task_fast(
    fresh(), "caller",
    "Invent a way for a small library to lend "
    "umbrellas without a deposit.")
sk = r["caller_work"]["structure"]["mechanism_skeleton"]
assert sk["seed_strength"] == "held-or-computed", sk
r = te.think_task_fast(
    fresh(), "caller",
    "Imagine a garden that changes with the seasons "
    "and explain the idea.")
sk = r["caller_work"]["structure"]["mechanism_skeleton"]
assert sk["seed_strength"] == "decomposition-only", sk
assert not sk["ledger"]["load_bearing_ids"], sk

# precedent chain is one held part
r = te.think_task_fast(
    fresh(["A deposit card records each borrowed "
           "tool and the desk returns the card when "
           "the tool comes back."]),
    "caller",
    "Invent a way for a small library to lend "
    "umbrellas without a deposit.")
parts = r["caller_work"]["structure"][
    "mechanism_skeleton"]["parts"]
prec = [p for p in parts
        if p["kind"] == "precedent_relation"]
assert prec and prec[0]["load_bearing"], parts
assert r["caller_work"]["structure"][
    "mechanism_skeleton"]["seed_strength"] == \
    "held-or-computed"

# computed threshold from stated rates
r = te.think_task_fast(
    fresh(), "caller",
    "Design a depot flow where intake moves "
    "10 per hour and packing moves 40 per hour "
    "for neighbours collecting parcels.")
parts = r["caller_work"]["structure"][
    "mechanism_skeleton"]["parts"]
assert any(p["kind"] == "computed_threshold"
           and p["load_bearing"] for p in parts), parts

# feelings attach to a task person entity
r = te.think_task_fast(
    fresh(), "caller",
    "Invent a service that matches retired teachers "
    "with children who need reading help without "
    "a phone app.")
fb = r["caller_work"]["structure"]["feelings_bias"]
assert fb["attaches_to"], fb

print("test_caller_round8 PASS")

# round9 front-gate: correction false-done demoted,
# benign transfer occurrence clause issues
r = te.think_task_fast(
    fresh(["The pharmacy closes at 8 in the evening."]),
    "caller",
    "Correction: the pharmacy does not close at 8 "
    "in the evening; it closes at 10 in the evening. "
    "A nurse finishes her shift at 8:40 and needs "
    "25 minutes to reach the pharmacy. Plan whether "
    "she can collect medicine the same evening and "
    "explain using the corrected closing time.")
assert r["status"] != "done", r["status"]
assert r.get("caller_work"), r.get("llm")
r = te.think_task_fast(
    fresh(), "caller",
    "Transfer how a forest floor of fallen leaves "
    "slows rainwater and feeds the soil to a city "
    "street that floods after heavy rain, and "
    "explain the mechanism.")
assert r.get("caller_work"), r.get("llm")
print("round9 front-gate OK")

# round10 front-gate: correction echo, garbled
# composition, benign combine/feelings issuance
for _seeds, _t in [
        ([], "Combine a lighthouse rotating beam "
             "with a village announcement drum to "
             "invent a way to warn scattered farm "
             "workers of an approaching storm "
             "without phones, and explain the "
             "combined mechanism."),
        ([], "A young tailor feels exposed and idle "
             "when no customers come. Invent a way "
             "to use waiting time that eases that "
             "feeling without pretending to be "
             "busy, and explain the mechanism.")]:
    _r = te.think_task_fast(fresh(_seeds), "caller", _t)
    assert _r.get("caller_work"), (_t, _r.get("llm"))
    assert _r["status"] != "done", _r["status"]
print("round10 front-gate OK")
