"""Emotion/feelings round (loop 99, round 8).

Scherer Component Process Model checks (goal relevance,
goal conduciveness, coping potential, causal attribution)
now scale how much an input moves the needs; Gross
reappraisal shrinks the felt move itself when coping is
high and the same input carries counter-evidence; and
Schwarz & Clore affect-as-information discounting reduces
steering weight when the mood's attributed source shares
nothing with the task in front, while leaving the feeling
itself untouched.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from homeostasis import Homeostasis

THREAT = ["danger", "threat", "pain", "fear"]

# --- goal relevance: threat about a pressing safety need
#     moves safety more than the same words when settled ---
settled = Homeostasis()
a1 = settled.feel(THREAT)
drop_settled = 0.7 - settled.v["safety"]
pressing = Homeostasis()
pressing.v["safety"] = 0.45  # deficit 0.25, relevance ~1
# keep coping equal-ish by raising calm to compensate
pressing.v["calm"] = 0.85
a2 = pressing.feel(THREAT)
drop_pressing = 0.45 - pressing.v["safety"]
print("relevance", a1["checks"]["goal_relevance"],
      a2["checks"]["goal_relevance"],
      "drops", round(drop_settled, 4), round(drop_pressing, 4))
assert a2["checks"]["goal_relevance"] > 0.9
assert a1["checks"]["goal_relevance"] == 0.0
assert drop_pressing > drop_settled * 1.25

# --- coping potential: exhausted resources amplify threat,
#     held resources buffer it ---
low = Homeostasis(); low.v["safety"] = 0.7; low.v["calm"] = 0.1
high = Homeostasis(); high.v["safety"] = 0.7; high.v["calm"] = 0.95
# equalise relevance by equal safety deficit (zero both)
low.feel(THREAT); high.feel(THREAT)
print("coping drops", round(0.7 - low.v["safety"], 4),
      round(0.7 - high.v["safety"], 4))
assert (0.7 - low.v["safety"]) > (0.7 - high.v["safety"]) * 1.15

# --- reappraisal: high coping + success/connection evidence
#     in the same input shrinks the felt move and lifts
#     seek; without counter-evidence nothing is reappraised ---
plain = Homeostasis(); plain.v["calm"] = 0.9; plain.v["safety"] = 0.85
ap = plain.feel(THREAT)
mixed = Homeostasis(); mixed.v["calm"] = 0.9; mixed.v["safety"] = 0.85
am = mixed.feel(THREAT + ["success", "win", "friend", "trust"])
print("reappraisal", ap["checks"]["reappraisal"],
      am["checks"]["reappraisal"],
      "safety", plain.v["safety"], mixed.v["safety"],
      "seek", plain.v["seek"], mixed.v["seek"])
assert not ap["checks"]["reappraisal"]["applied"]
assert am["checks"]["reappraisal"]["applied"]
assert mixed.v["safety"] > plain.v["safety"]
assert mixed.v["seek"] > plain.v["seek"]
# low coping blocks reappraisal even with counter-evidence
weak = Homeostasis(); weak.v["calm"] = 0.1; weak.v["safety"] = 0.3
aw = weak.feel(THREAT + ["success", "win", "friend", "trust"])
print("weak coping reappraisal", aw["checks"]["reappraisal"])
assert not aw["checks"]["reappraisal"]["applied"]

# --- attribution discount: incidental mood steers an
#     unrelated task less, integral mood keeps full weight,
#     and the feeling itself is never erased ---
h = Homeostasis(); h.feel(THREAT)
before = dict(h.v)
no_ctx = h.steering()
unrelated = h.steering(["library", "books", "reading"])
related = h.steering(["danger", "road", "night"])
print("discount", unrelated["attribution_discount"],
      "recall bias", no_ctx["method_bias"].get("recall"),
      unrelated["method_bias"].get("recall"),
      related["method_bias"].get("recall"))
assert unrelated["attribution_discount"].get("safety", 0) > 0.3
assert related["attribution_discount"] == {}
assert (unrelated["method_bias"]["recall"]
        < no_ctx["method_bias"]["recall"] * 0.7)
assert related["method_bias"] == no_ctx["method_bias"]
assert h.v == before  # discounting never touches the mood
# stale attribution stops discounting (source forgotten)
for _ in range(8):
    h.tick()
stale = h.steering(["library", "books"])
print("stale discount", stale["attribution_discount"])
assert stale["attribution_discount"] == {}

# --- checks + attribution persist across snapshot/restore ---
h2 = Homeostasis(); h2.feel(THREAT)
snap = h2.snapshot()
h3 = Homeostasis(); assert h3.restore(snap)
print("restored source", h3.state()["mood_source"],
      h3.state()["appraisal_checks"]["attribution_words"])
assert h3.state()["mood_source"]["safety"]["words"]
assert h3.steering(["library"])["attribution_discount"]

print("EMOTION APPRAISAL ALL OK")
