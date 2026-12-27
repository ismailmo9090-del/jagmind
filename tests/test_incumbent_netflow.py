"""Loop99-41: net-flow stock ledger, mechanism-ask pace
suppression, wave-0 abstention incumbent."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d
from deep_mind import operator_candidates, stated_quantity_ledger

# net rate: inflow clause before outflow clause (sign must
# not cross clauses); 1400/(130-90) per hour = 35h = 1.46d
r = stated_quantity_ledger(
    "A tank holds 1400 litres. Trucks add 90 litres an "
    "hour and the mill uses 130 litres an hour. "
    "How long will the water last?")
assert r and r["status"] == "done", r
assert abs(r["quantity_ledger"]["derived"]["cover_days"]
           - 1400/960) < 0.01, r["quantity_ledger"]
assert "net" in r["text"], r["text"]
print("net-flow clause signing OK")

# outflow first, inflow second: gross-only would say
# 900/50=18d; net 30/day -> 30d
r = stated_quantity_ledger(
    "A silo holds 900 kilograms. The bakery uses 50 "
    "kilograms a day and deliveries bring 20 kilograms "
    "a day. How many days will it last?")
assert r and r["status"] == "done", r
assert abs(r["quantity_ledger"]["derived"]["cover_days"]
           - 30) < 0.01, r
print("net-flow gross-vs-net OK")

# inflow >= outflow: does not run down, no fake cover
r = stated_quantity_ledger(
    "A pond holds 500 litres. A stream adds 60 litres "
    "an hour and the pump draws 45 litres an hour. "
    "How long will the water last?")
assert r and r["status"] == "done", r
assert "does not run down" in r["text"], r["text"]
print("net-gain verdict OK")

# paired control: no inflow, plain cover unchanged
r = stated_quantity_ledger(
    "A tank holds 600 litres and the camp uses 50 "
    "litres an hour. How long will the water last?")
assert r and r["status"] == "done", r
assert abs(r["quantity_ledger"]["derived"]["cover_days"]
           - 0.5) < 0.01, r
print("plain cover control OK")

# mechanism ask + stated resources/walls: pace operators
# suppressed, never headline
ops = operator_candidates(
    "A farmer must move 40 crates of peaches across a "
    "muddy yard in two hours. He cannot drive on the "
    "mud and cannot lift a crate alone. He has planks, "
    "a sled, rope and a pulley. How can the crates "
    "reach the shed?",
    {"constraints": ["cannot drive on the mud",
                     "cannot lift a crate alone"]}, [], [])
names = [o["operator"] for o in ops]
assert "deadline-sequencing" not in names, names
assert "checkpoint-feedback" not in names, names
print("mechanism-ask pace suppression OK")

# paired control: genuine schedule ask keeps deadline op
ops = operator_candidates(
    "A depot must clear 300 crates inside 5 hours before "
    "the road closes. How should the clearing be "
    "sequenced?", {"constraints": []}, [], [])
assert any(o["operator"] == "deadline-sequencing"
           for o in ops), [o["operator"] for o in ops]
print("schedule-ask control OK")

# wave-0 incumbent composer: category + missing piece
import task_engine as te
class _Store:
    def word_grounding(self, words):
        return {w: {"lived_support": 1, "visits": 2,
                    "connections": 3}
                for w in words if w in ("tank", "water")}
inc = te._abstention_incumbent(
    "How long will the tank water last?",
    ["tank", "water", "zxqv"], [], set(), 0.9, _Store())
assert inc["category"] and inc["missing"], inc
assert not inc["stage1"], inc  # familiar cue deliberates
inc2 = te._abstention_incumbent(
    "What does the blorple do with the fnord?",
    ["blorple", "fnord"], [], {"blorple", "fnord"},
    0.2, _Store())
assert inc2["category"] == "unknown-term", inc2
assert inc2["stage1"], inc2
# deadline publish carries waves/exit_reason compactly
dl = te._Deadline(2.5)
dl.waves.append({"stage": "wave0", "yield_n": 0, "ms": 3})
dl.exit_reason = "stage1"
pub = dl.publish()
assert pub["exit_reason"] == "stage1", pub
assert pub["waves"] == "wave0:0", pub
print("wave-0 incumbent OK")
print("ALL OK")
