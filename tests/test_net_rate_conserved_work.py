"""Loop99-50: signed combined rates + conserved work +
belief place-slot hygiene. Paired controls throughout."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d
import task_engine as t


def ops(task):
    return d.operator_candidates(
        task, d.problem_root(task, [], []), [], [])


def by_name(task, name):
    return [o for o in ops(task) if o["operator"] == name]


# opposing flows: net, not single flow, decides duration
o = by_name("A reservoir holds 1200 litres and loses 20 "
            "litres per hour through a crack while a pump "
            "adds 50 litres per hour. Starting empty, how "
            "many hours until it is full?",
            "net-combined-rate")
assert o and o[0]["derived"]["net_rate"] == 30
assert o[0]["derived"]["duration_hours"] == 40
assert "40 hours" in o[0]["text"]
# reorder heuristic must not headline over opposing flows
assert not by_name("A reservoir holds 1200 litres and "
                   "loses 20 litres per hour while a pump "
                   "adds 50 litres per hour. Starting "
                   "empty, how many hours until it is full?",
                   "rate-and-reorder")

# outflow beats inflow: never fills, said plainly
o = by_name("A tank holds 600 litres, a tap adds 10 litres "
            "per hour and a leak drains 25 litres per hour. "
            "How many hours until it is full?",
            "net-combined-rate")
assert o and o[0]["derived"]["feasible"] == 0
assert "never fills" in o[0]["text"]

# single inflow + capacity + duration ask still computes
o = by_name("A drum holds 500 litres and a hose adds 25 "
            "litres per hour. Starting empty, how many "
            "hours until it is full?", "net-combined-rate")
assert o and o[0]["derived"]["duration_hours"] == 20

# control: plain consumption reorder ask unchanged
o = by_name("A shop uses 30 packets a day and wants a "
            "reorder mark. How should it reorder?",
            "rate-and-reorder")
assert o and o[0]["derived"]["rate"] == 30

# conserved work, both directions
o = by_name("If 9 masons build a wall in 8 days, how long "
            "would 6 masons take at the same rate?",
            "conserved-work")
assert o and o[0]["derived"]["duration_days"] == 12
o = by_name("8 painters finish a hall in 6 days. How many "
            "painters are needed to finish in 4 days?",
            "conserved-work")
assert o and o[0]["derived"]["agents_needed"] == 12
# control: same crew size is no inverse problem
assert not by_name("9 masons build a wall in 8 days. How "
                   "long would 9 masons take?",
                   "conserved-work")

# belief: plain move-to parses, place slot clean, reason true
for task, bel, world in (
    ("Meera put her passport in the kitchen tin and went "
     "to the market. While she was out, her brother moved "
     "the passport to the study drawer. Where will Meera "
     "look first, and why?", "kitchen tin", "study drawer"),
    ("Ravi placed his keys in the blue box and left. His "
     "sister moved the keys to the red bag unseen. Where "
     "will Ravi look first?", "blue box", "red bag")):
    f = t._belief_files(task)["focal"]
    assert f["believed_location"] == bel, f
    assert f["world_location"] == world, f
    assert f["state"] == "false_belief", f
    head = t._belief_headline(f)
    assert "agree" not in head and "the her" not in head
    assert "the his" not in head

# control: witnessed move updates belief, knows
f = t._belief_files(
    "Ana put the letter in the desk and stayed. Ben moved "
    "the letter to the shelf while Ana watched. Where will "
    "Ana look first?")["focal"]
assert f["state"] == "knows" and f["believed_location"] == "shelf"

print("test_net_rate_conserved_work ALL OK")
