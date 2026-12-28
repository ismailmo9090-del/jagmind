"""Phase E imagination (section 8): bound scene state with
entities/relations/causal steps, seed fidelity ledger,
drift measured+labelled, simulated flag, imagine deadline
with partial incumbent. Fresh domain: greenhouse."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store

m = Mind(Store(tempfile.mktemp(suffix=".db"))); m.offline = True
for t in ["the greenhouse vents open when heat rises inside",
          "shade cloth covers the greenhouse seedlings at noon",
          "the water tank feeds greenhouse drip lines"]:
    m.observe(t, source="test")
r = m.imagine(seed="a gardener in the greenhouse with vents "
                   "and shade cloth and a water tank")
scene = r.get("scene_state")
assert scene, r.keys()
assert scene["simulated"] is True and scene["is_memory"] is False
assert r["simulated"] is True
names = {e["name"] for e in scene["entities"]}
assert "greenhouse" in names, scene["entities"]
for e in scene["entities"]:
    assert e["role"] and e["provenance"], e
ledger = scene["seed_fidelity_ledger"]
assert ledger["seed_words"], ledger
assert "drift_ratio" in scene["drift"]
assert scene["drift"]["labelled"] is True
assert isinstance(scene["causal_steps"], list)
assert isinstance(scene["relations"], list)
assert r["latency"]["budget_s"] == 2.5
print("bound scene OK", sorted(names),
      "drift", scene["drift"]["drift_ratio"],
      "steps", len(scene["causal_steps"]))

# deadline: tiny budget returns partial incumbent fast
t0 = time.time()
r2 = m.imagine(seed="a gardener in the greenhouse with vents",
               deadline_s=0.0001)
elapsed = time.time() - t0
assert r2["partial"] is True, r2.get("partial")
assert r2["scene_state"]["simulated"] is True
assert elapsed < 5, elapsed
print("imagine deadline partial OK", round(elapsed, 3), "s")
print("ALL bound scene tests passed")
