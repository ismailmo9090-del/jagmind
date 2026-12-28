"""Stage 4 curiosity (blueprint section 7). Fresh domain:
boatyard sealant. Structured gaps, EIG ranking that flips
with cost/uncertainty, signature dedup + refractory +
budget loop prevention."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te

def fresh():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return m

# ranking arithmetic: priority = unc*red*rel/(cost+risk),
# components exposed; raising cost flips the order
cheap = te.gap_components("missing_info", 0.8, 1.0, cost=0.5)
dear = te.gap_components("missing_info", 0.8, 1.0, cost=5.0)
assert cheap["priority"] > dear["priority"], (cheap, dear)
assert abs(cheap["expected_information_gain"]
           - 0.8 * cheap["reducibility"]) < 1e-3
for k in ("uncertainty", "reducibility", "goal_relevance",
          "cost", "risk", "expected_information_gain"):
    assert k in cheap
print("EIG components + cost flip OK", cheap["priority"],
      dear["priority"])

m = fresh()
m.observe("sealant protects the wooden hull from salt water",
          source="test")
m.observe("sealant does not protect the wooden hull in winter",
          source="test")
m.observe("the slipway winch lifts boats at high tide",
          source="test")
task = "How can the boatyard keep hulls dry with sealant?"
gaps = te.detect_gaps(m, task, {"status": "low_confidence",
                                "confidence": 0.2,
                                "inner_state": {}})
types = {g["gap_type"] for g in gaps}
assert "contradiction" in types, gaps
assert "weak_hypothesis" in types, gaps
for g in gaps:
    qs = g["question_slots"]
    assert qs["gap_type"] == g["gap_type"]
    assert qs["entities"] and qs["unknowns"], g
    assert g["signature"] and g["known"] is not None
    assert g["components"]["priority"] == g["priority"]
assert gaps == sorted(gaps, key=lambda g: -g["priority"])
print("gap detectors OK", sorted(types))

# queue: dedup on re-detect, budget selection, refractory
q1 = te.exploration_queue(m, task, {"status": "low_confidence",
                                    "confidence": 0.2,
                                    "inner_state": {}},
                          budget_units=2.0)
assert q1["queue"], q1
assert q1["spent_units"] <= 2.0
assert any(s["skip_reason"] == "budget_exhausted"
           for s in q1["skipped"]) or len(q1["queue"]) == q1["detected"], q1
top = q1["queue"][0]
m.store.mark_gap(top["signature"], refractory_s=3600,
                 attempt=True)
q2 = te.exploration_queue(m, task, {"status": "low_confidence",
                                    "confidence": 0.2,
                                    "inner_state": {}},
                          budget_units=6.0)
assert all(g["signature"] != top["signature"]
           for g in q2["queue"]), q2
assert any(s["signature"] == top["signature"]
           and s["skip_reason"] == "refractory"
           for s in q2["skipped"]), q2
# same gap re-detected merges, never duplicates the row
rows = m.store.list_gaps(limit=50, include_refractory=True)
sigs = [r["signature"] for r in rows]
assert len(sigs) == len(set(sigs)), sigs
print("queue dedup/refractory/budget OK",
      len(q1["queue"]), "selected")
print("ALL curiosity gap tests passed")
