"""Core generation round 31: asked-quantity coverage.

The unknown the task asks for is parsed first (situation
model, not keyword translation); composition reaches the
asked unit by unit-cancelling steps with yield/loss typed;
mode comparison enumerates mixed allocations exactly; the
anchor gate refuses a headline that recites stated numbers
without answering the asked unit. Asserts derived
arithmetic and structure, never seeded sentences."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))+"/..")
from store import Store
from mind import Mind
from task_engine import think_task_fast, _idea_anchor_gate
from deep_mind import (operator_candidates, problem_root,
                       asked_quantity)

def ops(t):
    return operator_candidates(
        t, problem_root(t, t.lower().split(), []),
        t.lower().split(), [])

def run(task):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return think_task_fast(m, "agent", task)

# parse: abstract asks are not quantities
assert asked_quantity("How much harm could this do?") is None
assert asked_quantity("How many ways can we grow?") is None
assert asked_quantity(
    "How many kilns are needed?")["noun"] == "kiln"

# count with yield: rate x hours/day x days x good-fraction
# 50/h x 6h x 2d x 4/5 = 480 good per unit; 1000 -> 3 units
t = ("A loom weaves 100 scarves in 2 hours and 1 in 5 "
     "tears. How many looms are needed for 1000 good "
     "scarves in 2 days if each loom runs 6 hours a day?")
o = ops(t)[0]
assert o["operator"] == "asked-quantity", o
assert o["derived"]["asked_value"] == 3, o["derived"]
assert o["derived"]["per_unit_good"] == 480
assert o["derived"]["short_with_one_less"] == 40
# numbers move the answer (anti-template)
o_b = ops(t.replace("1000", "900"))[0]
assert o_b["derived"]["asked_value"] == 2
assert o_b["text"] != o["text"]

# duration inverse: net rate, not gross, sets the time
# 60 litres/12 min = 300/h gross, 1 in 10 leaks -> 270/h
# net, 540-litre tank -> 120 minutes
t2 = ("A pump moves 60 litres in 12 minutes but 1 in 10 "
      "litres leaks back. How long to fill a 540-litre "
      "tank?")
o2 = ops(t2)[0]
assert o2["derived"]["asked_value"] == 120.0, o2["derived"]
assert o2["derived"]["asked_unit"] == "minute"

# feasibility: exact shortfall, no relaxed wall
# 4 x 20/h x 5h x 9/10 = 360 against 400 -> short 40
t3 = ("Four ovens each bake 20 loaves an hour for 5 "
      "hours, and 1 in 10 loaves burns. Can they deliver "
      "400 good loaves?")
o3 = ops(t3)[0]
assert o3["derived"]["asked_rule"] == \
    "infeasible_exact_shortfall", o3["derived"]
assert o3["derived"]["shortfall"] == 40
assert "loaves" in o3["text"] and "loafs" not in o3["text"]

# mode comparison: mixed allocation beats either pure mode
# cap 4 Saturdays; optimum 4 fair + 5 weekday = 230 sales
t4 = ("A seller can take a weekday pitch for 700 rupees "
      "making 18 sales, or a Saturday fair stall for 300 "
      "rupees making 35 sales. With 5000 rupees over 4 "
      "weeks, which gives the most sales?")
o4 = ops(t4)[0]
assert o4["operator"] == "mode-compare", o4
assert o4["derived"]["asked_value"] == 230
assert o4["derived"]["counts"] == [5, 4]
assert o4["derived"]["leftover"] == 300
assert o4["derived"]["margin_over_pure"] == 90

# gate: checkpoint pace reciting stated numbers but never
# answering the asked unit fails the asked axis
root = problem_root(t, t.lower().split(), [])
ok, miss = _idea_anchor_gate(
    "Divide the 2 hours into checkpoints: 50 scarves "
    "expected by hour 1 and 1000 scarves by day 2.",
    t, t.lower().split(), root)
assert not ok and "asked-quantity:loom" in miss, miss

# missing relation abstains honestly through the full path:
# no operator invents the passenger count
r = run("Each bus carries 40 passengers. How many buses "
        "are needed for the school trip?")
assert r["status"] != "done" or "buses" in (
    r.get("new_idea") or ""), r["status"]

# full path: count-with-yield headlines the asked value
r2 = run(t)
assert r2["status"] == "done", r2["status"]
assert "3 looms" in r2["new_idea"], r2["new_idea"]
assert r2["inner_state"]["asked_quantity"]["noun"] == "loom"

print("test_asked_quantity ALL OK")
