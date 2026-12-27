"""Procedural memory / habit round (loop 99, round 6).

Habit is not just cached success. Three mechanisms from the
literature now change method bidding in the thinking loop:
outcome devaluation whose grip weakens with overtraining
(Dickinson assay: moderately trained behaviour tracks the
outcome's current value, overtrained behaviour slips through
satiation), slow recency/extinction decay of an unrun habit,
and sequence chunking (Graybiel: a repeatedly successful
method pair fuses, so the first primes the second).
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from store import Store
from mind import Mind


def fresh_mind():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    m = Mind(Store(path)); m.offline = True
    m.observe("people talk and trust grows with care",
              source="test")
    return m


def train(m, method, times, need="care"):
    ctx = m._context_tokens(need, ["people", "trust", "care"])
    for _ in range(times):
        m._record_method(method, 0.9, context=ctx)
    return ctx


# --- devaluation: satiation discounts a moderate habit ---
m = fresh_mind()
ctx = train(m, "recall", 4)
m.homeo.v = dict(m.homeo.BASE)          # outcome need at base
bias_hungry, arb_hungry = m.habit_goal_bias(
    "care", ["people", "trust"])
m.homeo.v["care"] = 1.0                  # outcome satiated
bias_full, arb_full = m.habit_goal_bias(
    "care", ["people", "trust"])
assert bias_full.get("recall", 0) < bias_hungry.get("recall", 0), \
    (bias_hungry, bias_full)
rec = arb_full["methods"]["recall"]
assert rec["satiation"] > 0.9 and rec["devaluation_factor"] < 0.75, rec

# --- overtraining slips through devaluation ---
m2 = fresh_mind()
train(m2, "recall", 40)
h2 = m2.habit_strength("recall", ctx)
h1 = m.habit_strength("recall", ctx)
assert h2["devaluation_sensitivity"] < h1["devaluation_sensitivity"], \
    (h1, h2)
m2.homeo.v = dict(m2.homeo.BASE); m2.homeo.v["care"] = 1.0
_, arb2 = m2.habit_goal_bias("care", ["people", "trust"])
assert arb2["methods"]["recall"]["devaluation_factor"] > \
    rec["devaluation_factor"], arb2

# --- recency: an unrun habit decays, slowly ---
m3 = fresh_mind()
ctx3 = train(m3, "recall", 10)
fresh = m3.habit_strength("recall", ctx3)
m3.tick_count += 4000                    # two half-lives unrun
stale = m3.habit_strength("recall", ctx3)
assert stale["strength"] < fresh["strength"], (fresh, stale)
assert stale["recency"] < 0.3, stale
assert stale["strength"] > 0, stale      # durable, not erased

# --- sequence chunk: recall repeatedly followed by blend ---
m4 = fresh_mind()
ctx4 = m4._context_tokens("care", ["people", "trust", "care"])
for _ in range(8):
    m4._record_method("recall", 0.9, context=ctx4)
    m4._record_method("blend", 0.9, context=ctx4)
m4._record_method("recall", 0.9, context=ctx4)   # chunk opener runs
m4.homeo.v = dict(m4.homeo.BASE)
bias4, arb4 = m4.habit_goal_bias("care", ["people", "trust"])
assert arb4["methods"]["blend"]["chunk_from"] == "recall", arb4
assert arb4["methods"]["blend"]["chunk_strength"] > 0.3, arb4
# a method never chunked after recall gets no priming
assert arb4["methods"].get("walk", {}).get(
    "chunk_strength", 0) == 0, arb4

print("ALL OK")
