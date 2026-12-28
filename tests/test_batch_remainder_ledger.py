"""Loop99-45: per-trip/pack capacity, remainder/spare
interpretation, resource/wall ledger (M3 slice 1).
Paired controls: exact division spare=0, per-demand
rejection, pack clause mismatch, ledger provenance."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d


def batch(task, words):
    return [o for o in d.operator_candidates(
        task, d.problem_root(task, words, []), words, [])
        if o["operator"] == "batch-by-capacity"]


# per-trip capacity is a container, not a demand rate
q = ("A shuttle carries 28 riders per trip. How many "
     "trips are needed to move 150 riders, and how many "
     "seats are empty on the last trip?")
c = batch(q, ["shuttle", "rider", "trip"])
assert c and c[0]["derived"]["trips"] == 6, c
assert c[0]["derived"]["final_load"] == 10
assert c[0]["derived"]["spare_capacity"] == 18
assert "18 rider places unfilled" in c[0]["text"]
print("per-trip capacity + spare OK")

# exact division: spare zero, wording flips
q2 = q.replace("150 riders", "140 riders")
c2 = batch(q2, ["shuttle", "rider", "trip"])
assert c2 and c2[0]["derived"]["spare_capacity"] == 0
assert "exactly full" in c2[0]["text"]
print("exact division OK")

# noun swap: structure follows stated nouns/numbers
q3 = ("A ferry carries 9 cars per trip. How many trips "
      "are needed to move 175 cars?")
c3 = batch(q3, ["ferry", "car", "trip"])
assert c3 and c3[0]["derived"]["trips"] == 20
assert c3[0]["derived"]["spare_capacity"] == 5
print("noun swap OK")

# pack-of capacity: container noun is the asked unit
q4 = ("A clinic needs 62 tablets. Tablets come in "
      "strips of 15. How many strips must it buy, and "
      "how many tablets are left over?")
c4 = batch(q4, ["clinic", "tablet", "strip"])
assert c4 and c4[0]["derived"]["trips"] == 5, c4
assert c4[0]["derived"]["spare_capacity"] == 13
print("pack-of capacity OK")

# control: pack clause names a different noun -> no batch
q5 = ("A clinic needs 62 tablets. Bandages come in "
      "boxes of 15. How many boxes must it buy?")
assert batch(q5, ["clinic", "tablet", "box"]) == []
print("pack mismatch control OK")

# control: per-recipient demand is not container capacity
q6 = ("Each house needs 100 litres a day. The tank "
      "holds 6000 litres. How many days does it last?")
c6 = batch(q6, ["house", "litre", "tank"])
assert all(o["derived"].get("capacity") != 100
           for o in c6), c6
print("demand-not-capacity control OK")

# resource/wall ledger: stated properties only, walls typed
q7 = ("A potter must keep clay workable with no "
      "electricity and no bought ice. She has wet "
      "sacking, clay pots, sand and a shaded pit. How "
      "can she keep the clay from drying out?")
led = d.resource_wall_ledger(
    q7, d.problem_root(q7, ["potter", "clay"], []))
names = {r["name"]: r for r in led["resources"]}
assert names["sacking"]["properties"] == ["wet"]
assert names["sand"]["provenance"] == "none"
assert any("electricity" in w["text"]
           for w in led["walls"]), led
print("resource/wall ledger OK")

# control: no resources stated -> empty ledger resources
led2 = d.resource_wall_ledger("How many trips are needed?")
assert led2["resources"] == []
print("ledger empty control OK")
print("ALL OK")
