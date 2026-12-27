"""Core generation: operator mechanisms from task structure.
Asserts structure/derived numbers, not seeded solutions."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))+"/..")
from store import Store
from mind import Mind
from task_engine import think_task_fast
from deep_mind import operator_candidates, problem_root

def run(task):
    m=Mind(Store(tempfile.mktemp(suffix=".db"))); m.offline=True
    return think_task_fast(m,"agent",task)

# batch arithmetic derived, not recited
t="A farmer has 340 kg tomatoes, cart holds 60 kg, ripening in 36 hours. Give one concrete mechanism to avoid loss."
ops=operator_candidates(t,problem_root(t,t.lower().split(),[]),t.lower().split(),[])
assert ops[0]["operator"]=="batch-by-capacity", ops
assert ops[0]["derived"]["trips"]==6 and ops[0]["derived"]["final_load"]==40
r=run(t); assert r["status"]=="done" and "6 loads" in r["new_idea"], r["new_idea"]
# externalise memory respects forbidden app
r=run("Imagine a new way for a small tea stall owner to remember regular customers orders without a phone app. Give one concrete mechanism.")
assert r["status"]=="done" and "customer" in r["new_idea"], r
assert "use an app" not in r["new_idea"].lower()
# imagination seed fidelity
r=run("Imagine what a library would be like if books could whisper to each other at night. Describe one concrete scene.")
assert r["status"]=="done" and "books whisper" in r["new_idea"] and "library" in r["new_idea"], r["new_idea"]
# split by category remainder derived
r=run("A clinic sees 90 patients a day, 15 emergency patients, 30 refill patients, one doctor. Reduce waiting with one concrete mechanism.")
assert r["status"]=="done" and "remaining 45" in r["new_idea"], r["new_idea"]
# nonsense abstains, no operator invented
r=run("florp zindle quax norp wuzzle")
assert r["status"]=="low_confidence" and not r["new_idea"]
print("operator mechanism OK")
