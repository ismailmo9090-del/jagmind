"""Work 2/3 round: typed propositions, episode
grouping, stored pool fidelity, direct grounded
routes. Fresh domains only."""
import os, sys, tempfile, json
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

props = te.typed_propositions(
    "vents pull cool air into the kiln so the fire "
    "burns evenly")
p = props[0]
assert p["predicate"] == "pull"
assert {a["role"]: a["entity"] for a in p["args"]}[
    "agent"] == "vents"
assert p["arg3"] == "kiln" and p["prep"] == "into"
assert p["assertion_status"] == "asserted"
assert any(x["order"] == 2 and
           x["predicate"] == "CAUSE" for x in props)
mentioned = te.typed_propositions(
    "she asked whether the tank holds water")
# per-proposition scope: asking event asserted,
# embedded complement mentioned/unproved
assert mentioned[0]["assertion_status"] == "asserted"
assert mentioned[1]["assertion_status"] == "mentioned"
assert mentioned[1]["proof_state"] == "unproved"
eps = te.group_episodes([
    "the keeper opens the gate",
    "the gate lets water into the channel",
    "a comet crosses the winter sky"])
assert len(eps) == 2 and len(eps[0]["texts"]) == 2
m = fresh(["memory cells feed antibody production "
           "because pathogens cause fever"])
rows = m.store.typed_relations(["cells", "fever"])
assert any(r["verb"] == "feed" and
           r["connective"] == "because"
           for r in rows), rows
print("OK typed fidelity")

# direct grounded routes
r = te.think_task_fast(fresh([
    "soap lifts grease off dishes because soap "
    "molecules bind grease and water together"]),
    "t", "Why does soap clean greasy dishes?")
assert r["status"] == "done", r["status"]
r = te.think_task_fast(fresh(), "t",
    "Three talks must be ordered: the safety talk "
    "comes before the tools talk, and the tools "
    "talk comes before the practice session. In "
    "what order should the talks run?")
assert r["status"] == "done" and \
    "safety" in r["new_idea"], r["new_idea"]
r = te.think_task_fast(fresh(), "t",
    "A crate holds at most 20 kilograms. Boxes "
    "weigh 7, 6, 5 and 4 kilograms. Which boxes "
    "fit in the crate without exceeding the limit, "
    "using as much capacity as possible?")
assert r["status"] == "done" and \
    "18" in r["new_idea"], r["new_idea"]
r = te.think_task_fast(fresh([
    "Sara put the keys in the blue tin and left "
    "the kitchen",
    "while Sara was away, Tom moved the keys from "
    "the blue tin to the drawer"]), "t",
    "Where will Sara look for the keys when she "
    "returns, and where are the keys really?")
assert r["status"] == "done" and \
    "blue tin" in r["new_idea"] and \
    "drawer" in r["new_idea"], r["new_idea"]
r = te.think_task_fast(fresh([
    "the lighthouse keeper lights the lamp at dusk "
    "so ships see the rocks",
    "fog hides the lamp so the keeper rings a bell "
    "that ships hear through fog"]), "t",
    "Imagine a foggy night at the lighthouse: "
    "describe what the keeper does and what the "
    "ships perceive.")
# seed-echo scene composition is a cue, not a
# derived mechanism (fix round): relations are a
# subset of the givens with no new inference
assert r["status"] == "low_confidence" and \
    "seed echo" in r["low_confidence_reason"], r
assert len(json.dumps(r)) <= 15500
print("OK direct grounded routes")
print("fidelity transfer round OK")
