"""Core generation round 28: rate-schedule construction.
Typed quantities: a budget can never be the work load;
mode/budget allocations solved exactly; infeasible is a
done answer with exact shortfall, never a relaxed wall.
Asserts derived arithmetic, not seeded solutions."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))+"/..")
from store import Store
from mind import Mind
from task_engine import think_task_fast
from deep_mind import operator_candidates, problem_root

def ops(t):
    return operator_candidates(
        t, problem_root(t, t.lower().split(), []),
        t.lower().split(), [])

def run(task):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return think_task_fast(m, "agent", task)

# A: required rate + cumulative checkpoints + slack buffer
t = ("A bindery must finish 1440 notebooks in 4 days, "
     "working 6 hours a day; the stitching machine does "
     "70 notebooks an hour. What pace keeps it on time?")
o = ops(t)[0]
assert o["operator"] == "rate-schedule", o
assert o["derived"]["required_rate"] == 60
assert o["derived"]["utilisation"] == round(60/70, 3)
assert "360 by day 1" in o["text"] and "1440 by day 4" in o["text"]
assert "buffer at the end" in o["text"]
# A infeasible: exact shortfall, no relaxed deadline
t2 = t.replace("1440", "2400")
o2 = ops(t2)[0]
assert o2["operator"] == "rate-schedule"
assert "cannot fit" in o2["text"] and "720 notebooks" in o2["text"]
# anti-template: numbers move rate, checkpoints and verdict
assert o["text"] != o2["text"] and "600 by day 1" in o2["text"]
# B: mode/budget blocks, budget totalled, block wall kept,
# budget never divided as work (no checkpoint artefact)
t3 = ("An oven uses 4 units of gas per hour while baking "
      "and 1 unit per hour while idling. In a 9 hour shift "
      "exactly 5 hours must be baking, blocks at least 2 "
      "hours at a time, only 26 units of gas and no refill. "
      "Give a schedule.")
o3 = ops(t3)[0]
assert o3["operator"] == "rate-schedule", o3
assert o3["derived"]["resource_total"] == 24
assert "baking 3 h" in o3["text"] and "idling 2 h" in o3["text"]
assert "leaving 2 unused" in o3["text"]
assert not any(c["operator"] in ("checkpoint-feedback",
               "deadline-sequencing", "rate-and-reorder")
               for c in ops(t3))
# B infeasible: impossibility arithmetic, still done-shaped
t4 = ("A kiln burns 6 units of fuel per hour while firing "
      "and 2 units per hour while cooling. In an 8 hour "
      "shift exactly 6 hours must be firing, only 30 units "
      "of fuel left. Give a schedule.")
o4 = ops(t4)[0]
assert o4["operator"] == "rate-schedule"
assert "cannot fit" in o4["text"] and "10 more" in o4["text"]
# B budget-capped mode time when no exact hours stated
t5 = ("A press uses 5 units of ink per hour while printing "
      "and 1 unit per hour while resting, in a 10 hour "
      "shift with only 26 units of ink. How should it run?")
o5 = ops(t5)[0]
assert o5["operator"] == "rate-schedule"
assert o5["derived"]["resource_total"] == 26
assert "capped by the budget" in o5["text"]
# plural honesty: loaves, never loave
o6 = ops("A baker must finish 100 loaves in 5 hours.")[0]
assert "20 loaves an hour" in o6["text"], o6["text"]
assert " loave " not in o6["text"]
# end-to-end tier-0 done, fast path
r = run(t3)
assert r["status"] == "done", r
assert "24 units of gas" in r["new_idea"], r["new_idea"]
print("rate schedule OK")
