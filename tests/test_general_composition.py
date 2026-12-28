"""Stage 5 general mechanism composition + derived tier.

Fresh domains (nursery benches, dye vats, grain silo) that no
existing operator family covers. Paired controls: composition
off -> None; feasible derived emit vs impossible abstain;
missing critical quantity -> speculative only, no mechanism
claim; candidate diversity by move signature; structured
contract fields on every candidate.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d

NURSERY = ("A hillside nursery keeps one 900-litre cistern. "
           "Drip lines use 5 litres per hour per bench "
           "across 12 benches, the cistern is refilled "
           "every 3 days, and two benches must never dry "
           "out. Propose a watering mechanism.")

# paired control: composition off emits nothing
assert d.general_composition(NURSERY, enabled=False) is None
print("paired control off OK")

# derived tier emits with computed arithmetic
r = d.general_composition(NURSERY)
assert r["status"] == "done", r
assert r["provenance_tier"] == "derived", r
assert 0.45 < r["confidence"] <= 0.78, r["confidence"]
top = r["mechanism_candidates"][0]
assert top["provenance_tier"] == "derived"
calc = {q["name"]: q["value"]
        for q in top["quantities_computed"]}
assert calc["total_rate"] == 60.0, calc          # 5 x 12
assert calc["stock_endurance_hours"] == 15.0, calc
assert calc["protected_reserve"] == 720.0, calc  # 2x5x72h
assert calc["unprotected_budget"] == 180.0, calc
assert "bench" in r["text"] and "720" in r["text"], r["text"]
print("derived emit + arithmetic OK")

# diversity: genuinely different moves, no duplicates
moves = [tuple(c["moves"]) for c in r["mechanism_candidates"]]
assert len(moves) == len(set(moves)), moves
assert len(moves) >= 4, moves
families = {m[0] for m in moves}
assert {"buffer_store", "sequence_parallel",
        "feedback_threshold"} <= families, families
tiers = {c["provenance_tier"]
         for c in r["mechanism_candidates"]}
assert "derived" in tiers and "speculative" in tiers, tiers
print("candidate diversity OK", sorted(families))

# structured contract on every candidate (inspiration trail)
for c in r["mechanism_candidates"]:
    for k in ("moves", "steps", "entities", "relations",
              "quantities_computed", "provenance_tier",
              "confidence", "assumptions", "unknowns",
              "benefits", "limitations", "inspiration_trail"):
        assert k in c, (k, c)
    tr = c["inspiration_trail"]
    for k in ("supporting_memories", "concepts_combined",
              "new_elements", "assumptions", "unknowns",
              "benefits", "limitations"):
        assert k in tr, (k, tr)
    assert c["steps"] and all("move" in s and "actor" in s
                              and "object" in s
                              for s in c["steps"]), c
print("structured contract OK")

# impossible numbers abstain, shortfall named, no emit
bad = NURSERY.replace("900-litre", "200-litre")
rb = d.general_composition(bad)
assert rb["status"] == "low_confidence", rb
assert rb["text"] == ""
assert rb["infeasibility"]["shortfall"] == 520.0, rb
print("impossible abstain OK")

# missing critical quantity: rate+groups, no stock ->
# speculative only, unknowns name the missing slot
miss = ("Dye vats use 8 litres per hour per vat across "
        "6 vats and two vats must never run dry. "
        "Propose a mechanism.")
rm = d.general_composition(miss)
assert rm["status"] == "low_confidence", rm
assert any(u["slot"] == "stock" for u in rm["unknowns"]), rm
assert rm["text"] == ""  # candidates named, not emitted
print("missing quantity speculative-only OK")

# noun-swap invariance: same structure, new domain words,
# arithmetic follows the stated numbers not a frame
swap = ("A grain store keeps one 600-kg silo. Mills draw "
        "4 kg per hour per mill across 10 mills, the silo "
        "is refilled every 2 days, and three mills must "
        "never stop. Design a feeding mechanism.")
rs = d.general_composition(swap)
assert rs["status"] == "done", rs
calc = {q["name"]: q["value"] for q in
        rs["mechanism_candidates"][0]["quantities_computed"]}
assert calc["total_rate"] == 40.0, calc
assert calc["protected_reserve"] == 576.0, calc  # 3x4x48
assert "mill" in rs["text"], rs["text"]
print("noun swap OK")

# no bindable slots -> None, existing pipeline unchanged
assert d.general_composition(
    "Write a poem about autumn leaves.") is None
print("unbindable None OK")

# transfer move carries stored/book tier + bridge, labelled
assoc = [{"word": "reservoir", "confidence": 0.5,
          "relation": "book: reservoir --stores--> water",
          "memory_ids": ["relation:reservoir|stores|water"]}]
rt = d.general_composition(NURSERY, associations=assoc)
tr = [c for c in rt["mechanism_candidates"]
      if c["moves"] == ["transfer_principle"]]
assert tr and tr[0]["provenance_tier"] == "book", rt
assert tr[0]["inspiration_trail"]["supporting_memories"]
print("transfer tier OK")

# integration: think_task_fast emits derived, not abstain
from store import Store
from mind import Mind
import task_engine
fd, path = tempfile.mkstemp(suffix=".db"); os.close(fd)
m = Mind(Store(path)); m.offline = True
res = task_engine.think_task_fast(m, "tester", NURSERY)
assert res["status"] == "done", res.get("status")
assert res["provenance_tier"] == "derived", res
assert len(res["mechanism_candidates"]) >= 4
res2 = task_engine.think_task_fast(m, "tester", bad)
assert res2["status"] == "low_confidence", res2["status"]
assert res2["infeasibility"]["shortfall"] == 520.0
print("think_task_fast integration OK")
print("ALL general composition tests passed")
