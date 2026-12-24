"""Acceptance: loop, relational thought, homeostasis steering, bench."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from store import Store
from mind import Mind
mind = Mind(Store(tempfile.mktemp(suffix=".db")))
mind.observe("rain helps crops grow in fields", source="test")
mind.observe("people talk and trust grows with care", source="test")
r = mind.own_thought()
print(r)
assert r["chain"] and r["evidence"] and r["coherence"] >= 0
assert "connects to" in r["thought"]
acts = {}
for _ in range(100):
    mind.homeo.adjust(connection=-.45)
    a = mind.tick()["activity"]; acts[a] = acts.get(a, 0) + 1
print("connection-deficit activities:", acts)
assert acts.get("social", 0) >= 20
from bench import run
b = run(200)
print(b)
assert all(b[k] > 0 for k in ["mean_coherence","mean_groundedness",
    "novelty_rate","pct_thoughts_with_causal_content","need_diversity",
    "learning_rate"])
print("ALL OK")
