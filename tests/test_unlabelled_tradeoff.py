"""Unlabelled two-course tradeoff binding (loop99-35).

Structure assertions only: rule names, slot counts, flip
facts, no invented weights/defaults. Shapes are invented
for this test, not seeded solutions."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))+"/..")
from store import Store
from mind import Mind
from task_engine import think_task_fast
from deep_mind import operator_candidates, problem_root

def ops(task):
    return operator_candidates(
        task, problem_root(task, task.lower().split(), []),
        task.lower().split(), [])

def tradeoff(task):
    return [o for o in ops(task)
            if o["operator"] == "values-tradeoff"]

def run(task):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return think_task_fast(m, "agent", task)

# conditional with minimax-regret default: one course
# spends the reserve under a no-borrow wall, the other
# keeps a reserve but carries a stated risk
t = ("A clinic has one grant and cannot borrow. One course "
     "is to replace the generator completely now, leaving "
     "nothing in reserve if the pump fails. The other is to "
     "repair the generator, which keeps enough reserve to "
     "fix the pump, but the repair may not last the winter. "
     "Which course should the clinic take?")
c = tradeoff(t)
assert c, ops(t)
d = c[0]["derived"]
assert d["rule"] == "conditional", d
assert d["default"] and "repair" in d["default"], d
assert d["options"] == 2 and d["gain_slots"] >= 1, d
assert d["risk_slots"] >= 1 and d["flip_facts"], d
assert "minimax regret" in c[0]["text"], c[0]["text"]
assert "option a" not in c[0]["text"].lower()
r = run(t)
assert r["status"] == "done", r
assert "repair" in r["new_idea"], r["new_idea"]

# dominance in prose, no labels, no weights stated
t = ("A farmer must pick a pump. One way is to buy the "
     "local pump, which is cheaper, faster and safer and "
     "will finish the watering. The other is to buy the "
     "imported pump, which is slower and may break down. "
     "Which way should the farmer choose?")
c = tradeoff(t)
assert c and c[0]["derived"]["rule"] == "dominance", c
assert "local" in c[0]["derived"]["default"], c[0]["derived"]

# wall elimination: one course needs what the wall bans
t = ("A school cannot borrow money this year. One plan is "
     "to hire two extra teachers on credit, which keeps "
     "class sizes small. The other is to merge the two "
     "smallest classes, which saves the salary money but "
     "may crowd the room. Which plan should the school take?")
c = tradeoff(t)
assert c and c[0]["derived"]["rule"] == "wall-elimination", c
assert "merge" in c[0]["derived"]["default"], c[0]["derived"]

# conditional without default: symmetric recoverable risks,
# no invented winner, flip facts named
t = ("A baker is deciding. One option is to bake the full "
     "batch at dawn, which ensures fresh bread for the "
     "morning crowd, but unsold loaves may be wasted. The "
     "other is to bake in two smaller batches, which keeps "
     "bread fresh all day, but the second batch may miss "
     "the lunch rush. Which option should the baker choose?")
c = tradeoff(t)
assert c and c[0]["derived"]["rule"] == "conditional", c
assert c[0]["derived"]["default"] is None, c[0]["derived"]
assert c[0]["derived"]["flip_facts"], c[0]["derived"]

# non-tradeoff control: two events, no decision frame
t = ("One morning the miller repaired the wheel, and the "
     "other morning he ground the wheat. The village "
     "watched and waited for flour.")
assert not tradeoff(t), tradeoff(t)

# markers without a decision frame do not bind
t = ("One course of the river runs past the mill and the "
     "other runs past the fields. Both freeze in winter.")
assert not tradeoff(t), tradeoff(t)

# labelled tradeoff still wins its own path (no regression)
t = ("Option a: cost 400, reliability 9. Option b: cost "
     "300, reliability 6. Reliability matters most, then "
     "cost. Which option should she choose?")
c = tradeoff(t)
assert c and c[0]["derived"].get("winner") == "a", c

print("unlabelled tradeoff OK")
