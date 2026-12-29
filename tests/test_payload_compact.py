"""Payload-cap flake regression: association/feelings/contract
projections stay compact regardless of slate size or tick
history, so the 15500 cap holds with headroom. Cap itself
must not be raised to pass this."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
from task_engine import (think_task_fast, _compact_association,
                         _compact_feelings_deep,
                         agent_power_contract)

# association projection: contract fields kept, dupes dropped
a = {"word": "seal", "field": "nature", "strength": 0.5,
     "confidence": 0.4, "memory_ids": [3],
     "relation_type": "cause", "relation": "cause",
     "provenance_tier": "stored", "potential_usefulness": 0.3,
     "why_kind": "x", "anchor": "y",
     "why_connected": {"bridge_path": ["ice", "seal"],
                       "via": "relation", "relation": None,
                       "anchor": None,
                       "evidence_tier": "stored"},
     "why": " ".join(["word"] * 40)}
c = _compact_association(a)
assert c["memory_ids"] == [3] and c["relation_type"] == "cause"
assert c["why_connected"]["bridge_path"] == ["ice", "seal"]
assert "relation" not in c and "evidence_tier" not in \
    c["why_connected"]
assert len(c["why"].split()) <= 14
assert len(json.dumps(c)) < 340, len(json.dumps(c))

# feelings projection: top-3 biases only, no internal vectors
fd = {"needs": {"care": 0.5}, "top_deficit": "care",
      "appraisal": {"threat": 0.3}, "dominant": "d",
      "mind_wants": "w", "mind_fears": "f",
      "tone_for_agent": "t",
      "steering": {
          "field_bias": {f"f{i}": i / 100 for i in range(10)},
          "method_bias": {f"m{i}": i / 100 for i in range(9)},
          "effort_penalty": {"blend": 0.01},
          "drives": {"care": 0.5},
          "effective_deficits": {"care": 0.6},
          "top_deficit": "care", "risk_appetite": 0.5}}
cf = _compact_feelings_deep(fd)
assert len(cf["steering"]["field_bias"]) == 3
assert len(cf["steering"]["method_bias"]) == 3
assert "effort_penalty" not in cf["steering"]
assert cf["needs"] and cf["top_deficit"] == "care"

# contract stays tight but complete
ap = agent_power_contract()
assert ap["server_llm"] is False
for k in ("verbalize_first", "propose", "critic",
          "low_confidence", "report", "translate",
          "dispatch", "world_model", "data_rule"):
    assert ap[k], k
assert len(json.dumps(ap)) < 2000, len(json.dumps(ap))

# end-to-end payload with grown state stays under cap
m = Mind(Store(tempfile.mktemp(suffix=".db")))
m.offline = True
m.observe("rain helps crops grow in fields", source="test")
m.observe("people talk and trust grows with care",
          source="test")
for _ in range(100):
    m.homeo.adjust(connection=-.45)
    m.tick()
r = think_task_fast(m, "test",
                    "student is scared of exams, how to help")
size = len(json.dumps(r))
assert size < 15500, size
print("payload compact OK", size)
