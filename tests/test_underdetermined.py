"""Loop99-37: underdetermined-quantity fast path.

Two verified witnesses prove underdetermination; the
variables differing between them are the named missing
operands. Solvable controls must return None (Rehder
false-abstention guard) -- the operator path owns them.
Shapes invented here with fresh nouns/numbers.
Research: research/loop99-37-epistemic-underdetermination.md
"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import deep_mind as d
from store import Store
from mind import Mind
from task_engine import think_task_fast


def uq(task):
    t0 = time.time()
    r = d.underdetermined_quantity(task)
    assert (time.time() - t0) < 0.5, "tier-0 latency bound"
    return r


def check_witnesses(r):
    w = r["underdetermination"]["witnesses"]
    assert len(w) == 2
    assert w[0]["asked_value"] != w[1]["asked_value"]
    assert r["status"] == "low_confidence"
    assert r["confidence"] == 0.35
    assert r["underdetermination"]["missing_operands"]
    assert r["underdetermination"]["sufficient_additions"]


# asked_quantity parse fixes (prerequisites)
assert d.asked_quantity("How many are marked?")["noun"] == "marked"
assert d.asked_quantity("How many are there?")["noun"] == ""
aq = d.asked_quantity("How long is the shorter part?")
assert aq["kind"] == "length" and aq["noun"] == "part", aq
assert d.asked_quantity(
    "How long does filling take?")["kind"] == "duration"
assert d.asked_quantity(
    "How long is the rope?")["kind"] == "length"

# B1 split, comparative only: total and difference both
# free; witnesses share total 30, differ in difference.
r = uq("A ribbon is cut into two parts, one longer than "
       "the other. How long is the shorter part?")
check_witnesses(r)
u = r["underdetermination"]
assert u["schema"] == "part-whole-split"
assert u["degrees_of_freedom"] == 2
for wit in u["witnesses"]:
    assert abs(wit["shorter"] + wit["longer"]
               - wit["total"]) < 1e-9
    assert wit["longer"] > wit["shorter"]
assert "total length of the ribbon" in r["reason"]

# anti-template: different noun/total-stated variant gives
# different missing operands and witness numbers.
r2 = uq("A 40 cm ribbon is cut into two parts, one longer "
        "than the other. How long is the shorter part?")
check_witnesses(r2)
assert r2["underdetermination"]["degrees_of_freedom"] == 1
assert r2["reason"] != r["reason"]
assert "difference" in r2["reason"]

# B2 remainder, start missing
r = uq("A jug holds some milk. 3 litres are poured out. "
       "How many litres remain?")
check_witnesses(r)
assert r["underdetermination"]["schema"] == "remainder"
for wit in r["underdetermination"]["witnesses"]:
    assert wit["starting_amount"] - wit["change"] == \
        wit["asked_value"]
assert "starting amount" in r["reason"]

# B3 solvable control: derivable -> fast path None
assert uq("A 30 cm cord is cut into two parts. The longer "
          "part is 18 cm. How long is the shorter part?") is None
assert uq("A tank holds 20 litres. 5 litres are poured "
          "out. How many litres remain?") is None
assert uq("A coat originally costs 800 rupees and is "
          "reduced by 20%. What is the sale price?") is None
assert uq("Paint and water are mixed 3 to 1, 400 grams in "
          "total. How much water is in the mix?") is None
assert uq("Five test marks average 60. What is the total "
          "of the marks?") is None
assert uq("A rectangle has area 48 and width 6. What is "
          "the length?") is None

# B4 ratio without total
r = uq("Paint and water are mixed 4 to 1. How much water "
       "is in the mix?")
check_witnesses(r)
assert r["underdetermination"]["schema"] == "ratio"
for wit in r["underdetermination"]["witnesses"]:
    assert abs(wit["asked_value"] / wit["total"] - 0.2) < 1e-9

# B5 average, individual asked
r = uq("Five test marks average 60. What is the highest "
       "mark?")
check_witnesses(r)
assert r["underdetermination"]["schema"] == "average"
for wit in r["underdetermination"]["witnesses"]:
    assert abs(sum(wit["values"]) / 5 - 60) < 1e-9
    assert max(wit["values"]) == wit["asked_value"]

# B6 percent without base; no invented currency
r = uq("A coat is reduced by 25%. What is the sale price?")
check_witnesses(r)
assert r["underdetermination"]["schema"] == "percent-of-base"
for wit in r["underdetermination"]["witnesses"]:
    assert abs(wit["asked_value"]
               - wit["original_price"] * 0.75) < 1e-9
assert "rupee" not in r["reason"] and "dollar" not in r["reason"]

# B7 rate-time, both operands missing (decided: fire,
# naming volume and rate; never a duration headline)
r = uq("A pump fills a tank. How long does filling take?")
check_witnesses(r)
assert r["underdetermination"]["schema"] == "rate-time"
assert len(r["underdetermination"]["missing_operands"]) == 2
# rate stated, volume missing / volume stated, rate missing
r = uq("A pump moves 10 litres per minute into a tank. "
       "How long does filling take?")
check_witnesses(r)
assert "volume" in r["reason"]
r = uq("A tank of 200 litres is filled by a pump. How "
       "long does filling take?")
check_witnesses(r)
assert "rate" in r["reason"]

# B8 design control: how-many inside a walls/design task
assert uq("Design a staffing plan for a clinic with two "
          "nurses on each shift and no budget for hiring. "
          "How many volunteers should we recruit?") is None

# rectangle / unit-price / sum / difference-anchor schemas
r = uq("A rectangle has area 48. What is the width?")
check_witnesses(r)
assert r["underdetermination"]["schema"] == "rectangle"
r = uq("A rectangle has perimeter 40. What is the length?")
check_witnesses(r)
r = uq("How much do 6 pens cost?")
check_witnesses(r)
assert r["underdetermination"]["schema"] == "unit-price"
r = uq("Pens cost 10 rupees each. How much do they cost "
       "in total?")
check_witnesses(r)
r = uq("A basket has 12 apples and some oranges. How many "
       "fruit are there in total?")
check_witnesses(r)
assert r["underdetermination"]["schema"] == "sum-of-parts"
r = uq("A brother is 5 years older than a sister. How old "
       "is the brother?")
check_witnesses(r)
assert r["underdetermination"]["schema"] == \
    "difference-anchor"

# no schema bound -> None, never a generic abstention
assert uq("How many volunteers does a good festival "
          "need?") is None

# full path: tier-0 abstain with exact operands, fast;
# solvable control does not take the underdetermined route.
m = Mind(Store(tempfile.mktemp(suffix=".db"))); m.offline = True
t0 = time.time()
res = think_task_fast(
    m, "agent",
    "A ribbon is cut into two parts, one longer than the "
    "other. How long is the shorter part?")
assert time.time() - t0 < 1.0
assert res["status"] == "low_confidence"
assert res["latency"]["tier"] == "tier0-abstain"
assert "total length of the ribbon" in \
    res["low_confidence_reason"]
assert res["underdetermination"]["schema"] == \
    "part-whole-split"

m = Mind(Store(tempfile.mktemp(suffix=".db"))); m.offline = True
res = think_task_fast(
    m, "agent",
    "A 30 cm cord is cut into two parts. The longer part "
    "is 18 cm. How long is the shorter part?")
assert "underdetermination" not in res, res.get(
    "underdetermination")

print("test_underdetermined ALL OK")
