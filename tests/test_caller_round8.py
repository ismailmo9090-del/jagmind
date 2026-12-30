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
r = te.think_task_fast(
    fresh(), "caller",
    "Invent a way for a small library to lend "
    "umbrellas without a deposit.")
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
