"""Motivation/needs round (loop 99, round 9).

Competence is earned from outcomes per need (SDT), cue
wanting sensitises separately from liking (Berridge &
Robinson incentive salience), and steering prices effort
by load (Shenhav et al. expected value of control).
Prior competence 0.5 keeps old steering numbers exact.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from homeostasis import Homeostasis

# --- competence is a tracked state, not the seek alias ---
h = Homeostasis()
assert h.competence() == 0.5
assert h.state()["variables"]["competence"] == 0.5
assert h.state()["variables"]["competence"] != h.v["seek"]
for _ in range(8):
    h.record_outcome("seek", 1.0, ["library", "books"])
print("competence after success", h.competence("seek"),
      "global", h.competence())
assert h.competence("seek") > 0.8
# other needs untouched: competence is per-need evidence
assert h.competence("care") == 0.5

failed = Homeostasis()
for _ in range(8):
    failed.record_outcome("seek", 0.0, ["library"])
print("competence after failure", failed.competence("seek"))
assert failed.competence("seek") < 0.2

# --- earned competence changes engagement (steering drive),
#     same deficit, same task ---
h.v["seek"] = 0.2; failed.v["seek"] = 0.2
fresh = Homeostasis(); fresh.v["seek"] = 0.2
b_win = h.steering(["garden"])["method_bias"]["blend"]
b_fresh = fresh.steering(["garden"])["method_bias"]["blend"]
b_fail = failed.steering(["garden"])["method_bias"]["blend"]
print("blend bias win/fresh/fail", b_win, b_fresh, b_fail)
assert b_win > b_fresh > b_fail
assert h.steering()["risk_appetite"] > failed.steering()["risk_appetite"]

# --- wanting sensitises without liking following, and cue
#     urge survives satiation (deficit zero) ---
w = Homeostasis()
for _ in range(10):
    w.record_outcome("play", 0.65, ["garden", "music"])
mot = w.motivation(["garden"])["play"]
print("wanting/liking", mot["wanting"], mot["liking"])
assert mot["wanting"] > mot["liking"] + 0.1
w.v["play"] = 0.95  # satiated: no deficit at all
assert w.deficits()["play"] == 0
cue = w.steering(["garden"])["method_bias"]
nocue = w.steering(["office"])["method_bias"]
print("satiated cue bias", cue, "no cue", nocue)
assert cue.get("imagine", 0) > 0
assert nocue == {}
# cue met with failure extinguishes wanting a little
before = w.motivation()["play"]["wanting"]
w.record_outcome("play", 0.0, ["garden"])
assert w.motivation()["play"]["wanting"] < before

# --- effort is priced by load (EVC): under high load the
#     costly methods lose more net bias than cheap recall,
#     at low load there is no penalty at all ---
calm = Homeostasis(); calm.v["seek"] = 0.2
assert calm.steering()["effort_penalty"] == {}
loaded = Homeostasis()
loaded.v.update({"seek": 0.1, "safety": 0.1, "calm": 0.1,
                 "care": 0.1, "play": 0.1})
pen = loaded.steering()["effort_penalty"]
print("load", loaded.cognitive_load()["load"], "penalties", pen)
assert pen["bisociation"] > pen["recall"] > 0

# --- motivation persists across snapshot/restore ---
snap = h.snapshot()
h3 = Homeostasis(); assert h3.restore(snap)
print("restored competence", h3.competence("seek"),
      "cue match", h3.motivation(["library"])["seek"]["cue_match"])
assert h3.competence("seek") == h.competence("seek")
assert h3.motivation(["library"])["seek"]["cue_match"] > 0
assert h3.state()["motivation"]["seek"]["wanting"] > 0.5

print("MOTIVATION NEEDS ALL OK")
