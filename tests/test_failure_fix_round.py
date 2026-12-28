"""Failure-fix round paired tests. Fresh domains throughout
(aquarium sump, vineyard rows, tram, bindery, market stall,
tram depot); no blind/probe task wording reused. Each fix
has a paired control that must stay unchanged."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d
import task_engine as te
from mind import Mind
from store import Store

def fresh():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return m

# 1. net flow: multiplier + drain + start + target all
# accounted; paired control without drain differs exactly.
t = ("An aquarium sump holds 3000 litres when full. "
     "Two return pumps each let in 30 litres per minute, "
     "and the skimmer drains 15 litres per minute. "
     "The sump starts with 1200 litres. "
     "How long until it is full?")
r = d.stated_quantity_ledger(t)
assert r["status"] == "done", r
assert "40" in r["text"], r["text"]  # 1800/45
assert "1200" in r["text"] and "3000" in r["text"]
t2 = t.replace("and the skimmer drains 15 litres per "
               "minute. ", "")
r2 = d.stated_quantity_ledger(t2)
assert r2["status"] == "done" and "30" in r2["text"], r2
# unaccounted stated quantity blocks a stock-flow done
t3 = ("A tank holds 900 litres. A pump adds 30 litres "
      "per hour and a heater uses 10 litres per hour "
      "beside 7 spare valves. How long will it last?")
r3 = d.stated_quantity_ledger(t3)
assert r3 is None or r3["status"] == "low_confidence", r3
# operator guard: a candidate ignoring stated rates is
# marked critical and ranked below the accounting one
ops = d.operator_candidates(t, d.problem_root(t, [], []),
                           [], [])
assert ops and not ops[0].get("unaccounted_critical"), ops[0]
print("net-flow accounting + guard OK")

# 2. aggregate routing override vs simple recall control
agg = te.classify_task(
    "A tram carries 9 people per carriage, one carriage "
    "leaves every 15 seconds, and it runs 6 hours a day. "
    "How many people can it carry in a day?")
assert agg["task_class"] == "complex", agg
simple = te.classify_task("What is the tram depot name?")
assert simple["task_class"] == "simple_recall", simple
print("aggregate routing OK")

# 3. composition slots: each-group rate, number-word groups,
# clause protected, infeasible named; qualitative stock+
# protected without rate emits speculative, unknowns named
v = ("A vineyard has one 700 litre header tank. Five rows "
     "each draw 6 litres per hour, refilled every 3 days. "
     "Two rows hold young vines that must never dry out. "
     "Propose a watering mechanism that protects those "
     "two rows.")
slots = d.parse_task_slots(v)
assert slots["groups"]["value"] == 5, slots
assert slots["protected"]["value"] == 2, slots
assert slots["protected"]["noun"] == "row", slots
rv = d.general_composition(v)
assert rv["status"] == "low_confidence", rv
assert rv["infeasibility"]["shortfall"] == 164.0, rv
q = ("A hill refuge has a 600 litre water tank. Twelve "
     "bunks in total, and three bunks are reserved for "
     "injured climbers who must never go without water. "
     "Invent a mechanism that decides each evening how "
     "much water to offer.")
rq = d.general_composition(q)
assert rq["status"] == "done", rq
assert rq["provenance_tier"] == "speculative", rq
assert any(u["slot"] == "rate_per_group"
           for u in rq["unknowns"]), rq["unknowns"]
print("composition generality + speculative emit OK")

# aggregate ledger: profit, capacity chain, piecewise
p = ("A market stall sells 70 scarves in the morning and "
     "50 in the evening. Morning scarves cost 4 coins, "
     "evening scarves cost 6 coins. The stall pays 100 "
     "coins rent and 20 coins per assistant, and there "
     "are 2 assistants. What is the profit for the day?")
rp = d.aggregate_ledger(p)
assert rp and "440" in rp["text"], rp  # 580-140
b = ("A bindery binds 45 books per hour on press A and "
     "25 per hour on press B. An order has 1255 books. "
     "Press B breaks after 6 hours and is repaired "
     "3 hours later. How long until the whole order "
     "is bound?")
rb = d.aggregate_ledger(b)
assert rb and rb["quantity_ledger"]["derived"]["duration_hours"] == 19.0, rb
print("aggregate ledger OK")

# 4. contradiction merge: negated near-duplicate stored
# beside, linked contradicts, keep raised; exact duplicate
# control still merges
m = fresh()
m.observe("the tram depot gate opens for night trams "
          "every evening", source="test")
r = m.observe("the tram depot gate does not open for "
              "night trams every evening", source="test")
assert r["encoding"] == "full", r
assert r["signals"]["contradiction"] >= 0.8, r["signals"]
assert r["contradicts_episode_id"], r
assert m.store.episode_count() == 2
assert any(x["rel"] == "contradicts" for x in
           m.store.typed_relations(["tram", "depot"]))
r2 = m.observe("the tram depot gate opens for night "
               "trams every evening", source="test")
assert r2["encoding"] == "duplicate_merged", r2
assert m.store.episode_count() == 2
print("contradiction polarity OK")

# 5. dispatch survives tight budget + low-confidence
# simple routing; enrichment is what gets skipped
m = fresh()
m.observe("tram depot gate opens for night trams",
          source="test")
loop = te.cognitive_loop(
    m, "What is the tram depot signal rule?",
    {"status": "low_confidence", "confidence": 0.2,
     "inner_state": {}}, budget_s=0.06)
assert loop["dispatches"]["dispatches"], loop["dispatches"]
assert loop["curiosity"]["queue"], loop["curiosity"]
print("dispatch under tight budget OK",
      loop["skipped_stages"])

# 6. candidate contamination: prior-task memory words do
# not enter candidate entities without a bridge
m = fresh()
mems = [{"id": 1, "words": ["vineyard", "rows", "tank",
                            "water"]},
        {"id": 2, "words": ["submarine", "periscope",
                            "torpedo", "harbour"]}]
cands = te.compose_candidates(
    m, "Design a vineyard watering mechanism", mems)
for c in cands:
    assert not ({"submarine", "periscope", "torpedo"} &
                set(c["entities"])), c
print("candidate anchoring OK", len(cands))

# 7. imagine seed relations: bound coverage stays lived-
# honest at 0, seed-bound coverage names stated relations
m = fresh()
r = m.imagine(seed="a keeper beside the lantern in the "
                   "tower at dawn")
fd = r["fidelity_detail"]
assert fd["bound_coverage"] == 0, fd
assert fd["seed_bound_coverage"] > 0, fd
assert fd["seed_relations"], fd
assert all(x["source"] == "stated-in-seed"
           for x in fd["seed_relations"])
assert r["form"] == "schematic", r["form"]
print("imagine seed binding OK", fd["seed_relations"])
print("ALL failure-fix round tests passed")
