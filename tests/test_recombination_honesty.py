"""Recombination honesty: word-bag sources yield one
template-only record (not eight labelled duplicates),
typed/action structure yields distinct mechanism records
with slots, cross-domain never transfers to itself."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import predict as p
from mind import Mind
from store import Store
from task_engine import compose_candidates

# word bags: adjacency is not a relation
srcs = [
    {"candidate_id": "c1", "move": "combination",
     "entities": ["lighthouse", "keeper", "lamp"],
     "bridge": {"bridge_path": ["lighthouse", "keeper"],
                "relation_type": "combined_with"}},
    {"candidate_id": "c2", "move": "inversion",
     "entities": ["library", "reader", "shelf"],
     "bridge": {"bridge_path": ["library", "reader"],
                "relation_type": "inverted"}}]
recs = p.recombine_mechanisms(
    srcs, ["lighthouse", "library", "reader"])
assert len(recs) == 1, recs
assert recs[0]["template_only"] is True, recs
assert len(recs[0].get("duplicate_operators") or []) >= 5
assert recs[0]["mechanism_slots"]["causal_steps"] == 0
assert recs[0]["analogy_is_proof"] is False

# typed relation + action: distinct mechanism records
srcs2 = [{
    "candidate_id": "c3", "move": "transfer",
    "entities": ["battery", "charger"],
    "relations": [{"a": "charger", "rel": "cause",
                   "b": "battery"}],
    "actions": [{
        "id": "charge", "trigger": "each_step",
        "preconditions": [{
            "entity": "battery", "property": "level",
            "op": "<", "value": 100}],
        "effects": [{
            "entity": "battery", "property": "level",
            "op": "add", "value": 10}]}]}]
recs2 = p.recombine_mechanisms(srcs2, ["battery", "phone"])
assert len(recs2) >= 3, recs2
# functional transfer is function-only by design and must
# be labelled template_only; the rest carry causal steps
assert all(r["mechanism_slots"]["causal_steps"] >= 1
           for r in recs2
           if r["operator"] != "functional_transfer"), recs2
assert all(r["template_only"] is (
    r["mechanism_slots"]["causal_steps"] == 0)
    for r in recs2), recs2
ops = {r["operator"] for r in recs2}
assert "inversion" in ops and "mechanism_transfer" in ops

# cross-domain candidate requires distinct distant source
m = Mind(Store(tempfile.mktemp(suffix=".db")))
m.offline = True
mems = [{"id": 1, "words": ["lighthouse", "keeper", "lamp"],
         "text": "lighthouse keeper lamp", "source": "test"}]
cands = compose_candidates(
    m, "combine lighthouse with a lending library", mems)
assert not any(c["move"] == "cross_domain_transfer"
               for c in cands), cands
for c in cands:
    slots = c["mechanism_slots"]
    assert "causal_step" in slots and "thin" in slots, c
    assert "testable_prediction" in slots, c
print("recombination honesty OK", len(recs), len(recs2))
