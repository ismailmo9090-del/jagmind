"""Working-memory round (loop 99, round 3): direct access.

The workspace maintains about four chunks bound to their served
need, one focus chunk (the winner), interference-diluted
precision, load-dependent decay and active removal of outdated
chunks. Maintenance must change who wins a close competition;
similar held chunks must blur each other; stale chunks must be
removed, not linger.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from workspace import Workspace

def bid(name, goal, need="seek", pe=.5, nov=.3):
    return {"name": name, "need": need, "prediction_error": pe,
            "goal_relevance": goal,
            "emotional_intensity": goal, "novelty": nov}

# 1. Capacity and single focus: six bidders, at most four chunks
#    held, exactly one focus, and it is the winner.
w = Workspace()
win, scored = w.compete([bid("a%d" % i, .9 - .1 * i,
                             need="n%d" % i) for i in range(6)])
wm = w.working_memory()
assert wm["capacity"] == 4 and len(wm["chunks"]) <= 4, wm
assert wm["focus"] == win["name"], wm
assert sum(1 for c in wm["chunks"] if c["focus"]) == 1, wm
assert w.broadcast()["working_memory"]["focus"] == win["name"]

# 2. Maintenance changes a close competition: a chunk held from
#    the previous tick beats a slightly stronger newcomer it
#    would otherwise lose to; without maintenance it loses.
w = Workspace()
w.compete([bid("held", .60), bid("other", .10)])
w.last_winner = None  # isolate WM from repeat-winner penalty
win, scored = w.compete([bid("held", .50), bid("fresh", .53)])
by = {s["name"]: s for s in scored}
assert by["held"]["wm"]["held"] and by["held"]["wm"]["bias"] > 0
assert by["fresh"]["wm"]["bias"] == 0
assert win["name"] == "held", scored
w2 = Workspace()
win2, _ = w2.compete([bid("held", .50), bid("fresh", .53)])
assert win2["name"] == "fresh"

# 3. Interference: two held chunks serving the same need dilute
#    each other's precision versus distinct-need chunks, and
#    share capacity (effective load below raw count).
def held_pair(need_b):
    w = Workspace()
    w.compete([bid("alpha", .9, need="seek"),
               bid("beta", .8, need=need_b)])
    return {c["name"]: c for c in w.working_memory()["chunks"]}, \
        w.working_memory()["load"]
same, load_same = held_pair("seek")
diff, load_diff = held_pair("care")
assert same["beta"]["precision"] < diff["beta"]["precision"], \
    (same, diff)
assert same["beta"]["interference"] > diff["beta"]["interference"]
assert load_same < load_diff <= 2.0, (load_same, load_diff)

# 4. Decay and active removal: a chunk that stops being bid for
#    decays out and is recorded as removed; it no longer biases
#    a later competition.
w = Workspace()
w.compete([bid("stale", .9), bid("x", .1)])
for _ in range(8):
    w.compete([bid("x", .9), bid("y", .8), bid("z", .7),
               bid("q", .6), bid("r", .5)])
assert "stale" not in w.wm, w.working_memory()
win, scored = w.compete([bid("stale", .50), bid("fresh", .53)])
by = {s["name"]: s for s in scored}
assert by["stale"]["wm"]["bias"] == 0 and win["name"] == "fresh"

# 5. Binding replacement: same name now serving a different need
#    is an outdated binding; it is removed before competing, so
#    it gets no maintenance bias on the new binding.
w = Workspace()
w.compete([bid("shift", .9, need="seek"), bid("x", .1)])
w.last_winner = None
win, scored = w.compete([bid("shift", .50, need="care"),
                         bid("fresh", .53, need="play")])
by = {s["name"]: s for s in scored}
assert by["shift"]["wm"]["bias"] == 0, scored
assert any(r["name"] == "shift" and
           r["reason"] == "binding_replaced"
           for r in w.wm_removed), w.wm_removed
assert win["name"] == "fresh", scored

# 6. Load-dependent decay (TBRS): under a crowded, high-pressure
#    tick a non-focus chunk decays faster than under a quiet one.
def decayed(pressure_pe):
    w = Workspace()
    w.compete([bid("focus", .95, need="play"),
               bid("kept", .85, need="seek")])
    before = w.wm["kept"]["activation"]
    # competitors strong enough to push "kept" out of direct
    # access either way; only incoming pressure differs
    win, scored = w.compete(
              [bid("focus", .6, need="play", pe=pressure_pe),
               bid("kept", .05, need="seek", pe=0),
               bid("c1", .6, need="care", pe=pressure_pe),
               bid("c2", .6, need="calm", pe=pressure_pe),
               bid("c3", .6, need="rage", pe=pressure_pe),
               bid("c4", .6, need="grief", pe=pressure_pe)])
    # activation at competition time, before capacity eviction
    kept = next(s for s in scored if s["name"] == "kept")
    return before, kept["wm"]["activation"]
b_hi, a_hi = decayed(.95)
b_lo, a_lo = decayed(0.0)
assert a_hi < a_lo, (a_hi, a_lo)

# 7. Working memory is short-term: a fresh workspace (restart)
#    holds nothing, while selection history is the persisted
#    part (covered by the attention test).
assert Workspace().working_memory()["chunks"] == []

print("working memory OK",
      "load same/diff", load_same, load_diff,
      "decay hi/lo", a_hi, a_lo)
