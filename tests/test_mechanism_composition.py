"""Loop99-44: mechanism composition (M1 chaining + M2
asked-sort gate). Paired controls: feasible/infeasible,
missing-link abstention shape, noun swap, direction flip,
pace suppression vs genuine schedule ask."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d


def ops(task, words):
    return d.operator_candidates(
        task, d.problem_root(task, words, []), words, [])


def comp(task, words):
    return [o for o in ops(task, words)
            if o["operator"] == "mechanism-composition"]


W = ["depot", "crate", "van"]
# trips x duration: infeasible names shortfall + closing change
bad = ("A depot must move 340 crates. One van holds 40 "
       "crates, each round trip takes 35 minutes, and the "
       "yard is open for 5 hours. Can one van do it in time?")
c = comp(bad, W)
assert len(c) == 1 and c[0]["derived"]["feasible"] == 0, c
assert "315 minutes" in c[0]["text"] and "15 minutes over" \
    in c[0]["text"], c[0]["text"]
assert c[0]["composition"]["links"] == [
    "batch-by-capacity", "trips-x-duration"]
assert c[0]["check"] and "first trip" in c[0]["check"]
# pace fragments suppressed on the feasibility ask
names = [o["operator"] for o in ops(bad, W)]
assert "deadline-sequencing" not in names, names
assert "checkpoint-feedback" not in names, names
print("trips-duration infeasible OK")

# feasible pair: spare named, wording flips with direction
good = bad.replace("340 crates", "200 crates")
c2 = comp(good, W)
assert c2 and c2[0]["derived"]["feasible"] == 1, c2
assert "125 minutes spare" in c2[0]["text"], c2[0]["text"]
assert c2[0]["text"] != c[0]["text"]
print("trips-duration feasible OK")

# missing link control: no trip duration -> no composition
missing = ("A depot must move 340 crates. One van holds 40 "
           "crates, and the yard is open for 5 hours. "
           "Can one van do it in time?")
assert comp(missing, W) == []
print("missing-link no-chain OK")

# noun swap invariance: same structure, different nouns,
# text follows the nouns (not a fixed frame)
swap = ("A bakery must move 340 loaves. One cart holds 40 "
        "loaves, each round trip takes 35 minutes, and the "
        "yard is open for 5 hours. Can one cart do it in "
        "time?")
c3 = comp(swap, ["bakery", "loaf", "cart"])
assert c3 and "loaves" in c3[0]["text"] \
    and "cart" in c3[0]["text"], c3
assert "crates" not in c3[0]["text"]
print("noun swap OK")

# trips x cost vs budget (zero-operator shape before)
cost = ("A depot must move 340 crates. One van holds 40 "
        "crates and each trip costs 120 rupees. The budget "
        "is 900 rupees. Can one van do it within budget?")
c4 = comp(cost, W)
assert c4 and c4[0]["derived"]["spend"] == 1080, c4
assert c4[0]["derived"]["feasible"] == 0
assert "180 rupees over" in c4[0]["text"], c4[0]["text"]
cost_ok = cost.replace("900 rupees", "1200 rupees")
c4b = comp(cost_ok, W)
assert c4b and c4b[0]["derived"]["feasible"] == 1, c4b
print("trips-cost OK")

# resources x yield x periods vs demand
yld = ("6 looms each weave 14 scarves per shift, and "
       "there are 3 shifts before the fair. The stall "
       "needs 300 scarves. Will they have enough?")
c5 = comp(yld, ["loom", "scarf", "shift"])
assert c5 and c5[0]["derived"]["made"] == 252, c5
assert "48 short" in c5[0]["text"], c5[0]["text"]
yld_ok = yld.replace("300 scarves", "240 scarves")
c5b = comp(yld_ok, ["loom", "scarf", "shift"])
assert c5b and c5b[0]["derived"]["feasible"] == 1, c5b
print("yield-demand OK")

# rate x loss x horizon vs demand
rate = ("A kiln fires 90 tiles per day, 20 percent crack, "
        "and the order needs 720 good tiles in 12 days. "
        "Can they finish in time?")
c6 = comp(rate, ["kiln", "tile", "day"])
assert c6 and c6[0]["derived"]["made_good"] == 864, c6
assert c6[0]["derived"]["feasible"] == 1
rate_bad = rate.replace("720 good tiles", "900 good tiles")
c6b = comp(rate_bad, ["kiln", "tile", "day"])
assert c6b and c6b[0]["derived"]["feasible"] == 0, c6b
assert "more day" in c6b[0]["text"], c6b[0]["text"]
print("rate-loss OK")

# extra unexplained numeral vetoes the chain (coverage)
extra = bad.replace("5 hours", "5 hours with 2 helpers")
assert comp(extra, W) == [], comp(extra, W)
print("numeral coverage veto OK")

# asked-sort forms parse; count ask does not chain
assert d.asked_quantity(bad)["kind"] == "feasibility"
assert d.asked_quantity(
    "Will the ferry manage before dark?")["kind"] == \
    "feasibility"
count_ask = bad.replace("Can one van do it in time?",
                        "How many trips are needed?")
assert comp(count_ask, W) == []
print("asked-sort gate OK")

# paired control: genuine schedule ask keeps pace operator
pace = ("A bakery must finish 60 loaves in 2 hours with "
        "one oven. What pace and checkpoint schedule "
        "should they follow per hour?")
assert any(o["operator"] == "rate-schedule"
           for o in ops(pace, ["bakery", "loaf", "oven"]))
print("pace control kept OK")
print("ALL OK")

# tier-0 acceptance: composed verdict headlines (anchor
# gate recognises spare/over verdict syntax), no garble wall
from task_engine import _tier0_operator
fresh = ("A cooperative must shift 260 sacks of grain. One "
         "tractor trailer holds 35 sacks, each round trip "
         "takes 28 minutes, and the gate stays open for 4 "
         "hours. Can one trailer do it in time?")
op, root, _ops = _tier0_operator(
    fresh, ["cooperative", "sack", "grain", "tractor",
            "trailer", "gate"], [])
assert op and op["operator"] == "mechanism-composition", op
assert "none stated" not in op["text"], op["text"]
assert "trailer" in op["text"]
print("tier0 composition headline OK")
