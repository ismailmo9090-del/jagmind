"""Attention round (2026-12-27): integrated priority map.

Selection history reshapes workspace competition: a bidder whose
wins were rewarded captures later competitions even at low current
goal relevance (value-driven capture), a repeatedly failing winner
is suppressed below its base priority, value extinguishes slowly,
and the history survives a snapshot/restore (redeploy).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from workspace import Workspace

def bid(name, goal, pe=.5, emo=None, nov=.3):
    return {"name": name, "need": "seek", "prediction_error": pe,
            "goal_relevance": goal,
            "emotional_intensity": goal if emo is None else emo,
            "novelty": nov}

# 1. No history: base priority decides, history_bias is zero.
w = Workspace()
win, scored = w.compete([bid("explore", .9), bid("social", .1)])
assert win["name"] == "explore", scored
assert all(s["priority"]["history_bias"] == 0 for s in scored)

# 2. Value-driven capture: social wins were rewarded repeatedly;
#    now, at low goal relevance, it beats a stronger current goal
#    it would otherwise lose to.
w = Workspace()
for _ in range(6):
    w.learn_outcome("social", .95)
win, scored = w.compete([bid("explore", .45), bid("social", .1)])
by = {s["name"]: s for s in scored}
assert by["social"]["priority"]["base"] < by["explore"]["priority"]["base"]
assert by["social"]["priority"]["history_bias"] > 0
assert win["name"] == "social", scored

# 3. Suppression: a winner that keeps failing is pushed below its
#    own base and eventually loses to a weaker current goal.
w = Workspace()
for _ in range(8):
    w.learn_outcome("explore", .05)
win, scored = w.compete([bid("explore", .9), bid("social", .7)])
by = {s["name"]: s for s in scored}
assert by["explore"]["priority"]["suppression"] > .5
assert by["explore"]["salience"] < by["explore"]["priority"]["base"]
assert win["name"] == "social", scored

# 4. Extinction is slow: one unrewarded win does not erase value,
#    and value decays only slightly across lost competitions.
w = Workspace()
for _ in range(6):
    w.learn_outcome("social", .95)
before = w.priority_history["social"]["value"]
w.learn_outcome("social", 0.0)
after_one_miss = w.priority_history["social"]["value"]
assert after_one_miss > before * .8, (before, after_one_miss)
for _ in range(50):
    w.compete([bid("explore", .95), bid("social", .05)])
    w.last_winner = None  # isolate decay from repeat penalty
decayed = w.priority_history["social"]["value"]
assert decayed < after_one_miss and decayed > after_one_miss * .85, decayed

# 5. A good outcome releases suppression.
w = Workspace()
for _ in range(6):
    w.learn_outcome("explore", .05)
supp = w.priority_history["explore"]["suppression"]
w.learn_outcome("explore", .9)
assert w.priority_history["explore"]["suppression"] < supp * .6

# 6. Snapshot/restore round-trips (redeploy continuity), bounded
#    and clamped.
w = Workspace()
for _ in range(4):
    w.learn_outcome("imagine", .9)
snap = w.snapshot_history()
w2 = Workspace(); w2.restore_history(snap)
assert w2.priority_history["imagine"]["value"] == \
    w.priority_history["imagine"]["value"]
w2.restore_history({"x": {"value": 5, "suppression": -2}})
assert w2.priority_history["x"]["value"] == 1.0
assert w2.priority_history["x"]["suppression"] == 0.0

print("attention priority OK",
      "capture", by["explore"]["priority"],
      "value", round(before, 3), "->", round(decayed, 3))
