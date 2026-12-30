"""Round-2 failure-fix paired tests. Fresh domains
(pumps, clinic vehicle, windpump school, ferry terminal,
marbles, lathe, keys); no blind task wording reused.
Each mechanism has a paired control."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d
from mind import Mind
from store import Store
from task_engine import think_task_fast


def fresh():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return m


# 1. criteria tradeoff: scorecard, derived running cost,
# payback sensitivity; control without decision frame None
t = ("A water board must choose between two pumps. "
     "Pump A costs 30000 coins, uses 80 litres per hour, "
     "and lasts 8 years. Pump B costs 42000 coins, uses "
     "60 litres per hour, and lasts 10 years. Fuel costs "
     "3 coins per litre and the pump runs 800 hours per "
     "year. Which pump should it choose and why?")
r = d.structured_tradeoff(t)
assert r["status"] == "done" and r["provenance_tier"] == "derived"
assert r["tradeoff"]["recommendation"] == "pump b", r
assert r["tradeoff"]["derived_annual_cost"]["pump a"] == 192000
assert "0.25 years" in r["text"] and "flips" in r["text"]
assert d.structured_tradeoff(
    "Pump A costs 30000 coins. Pump B costs 42000 coins.") is None
# dominance control: better on every stated criterion
t2 = ("Choose between two fans. Fan A costs 100 coins "
      "and lasts 5 years. Fan B costs 200 coins and "
      "lasts 3 years. Which fan should she choose?")
r2 = d.structured_tradeoff(t2)
assert r2["tradeoff"]["dominated"] == ["fan b"], r2
assert "dominates" in r2["text"]
print("criteria tradeoff OK")

# 2. expected-loss either/or + quantified exposure;
# criteria-missing control abstains naming the gap
t = ("A hill clinic can either buy a second vehicle for "
     "coverage or a battery bank for the medicine fridge, "
     "not both this year. Power cuts happen about four "
     "times a month for three hours. Which should it "
     "choose and why?")
r = d.structured_tradeoff(t)
assert r["status"] == "done", r
assert r["tradeoff"]["frequencies"][0]["exposure_per_year"] == 144
assert "expected loss" in r["text"]
assert "Unknowns" in r["text"]
t2 = ("A club can either paint the hall or plant trees, "
      "not both. Which should it choose?")
r2 = d.structured_tradeoff(t2)
assert r2["status"] == "low_confidence", r2
assert "no criterion" in r2["reason"]
print("expected-loss tradeoff + gap OK")

# 3. batching threshold-or-deadline
t = ("A shared workshop shares one lathe. Running the "
     "lathe for a full batch costs the same power as "
     "running it for a half batch, but waiting to fill a "
     "batch delays members' parts by hours. How should "
     "the workshop schedule batches?")
r = d.structured_tradeoff(t)
assert r["status"] == "done" and "threshold-or-deadline" in r["text"]
assert "lathe" in r["text"] and "Sensitivity" in r["text"]
print("batching tradeoff OK")

# 4. epistemic either/or: known/unknown/assumed, label
# conflict, no average, evidence named; control None
t = ("A sealed box contains either 18 or 26 marbles; "
     "nobody has counted them. A label on the box says "
     "22. How many marbles are in the box?")
r = d.epistemic_structure(t)
assert r["status"] == "low_confidence"
assert r["epistemic"]["label_conflicts"] is True
assert r["epistemic"]["base_rate"] is None
assert "Do not average" in r["reason"]
assert "counting" in r["reason"]
assert d.epistemic_structure(
    "There are either 18 or 26 marbles in the open box, "
    "counted twice.") is None
print("epistemic structure OK")

# 5. false belief: possessive object, goes-to absence,
# tells-nobody, comes-home; locations clean
m = fresh()
r = think_task_fast(
    m, "agent",
    "Ravi puts his keys in the green bowl and goes to "
    "school. While he is out, his mother moves the keys "
    "to the hall shelf and tells nobody. Ravi comes "
    "home. Where will Ravi look first, and where are "
    "they really?")
assert r["status"] == "done", r
assert "green bowl" in r["new_idea"]
assert "hall shelf" in r["new_idea"]
assert "tells nobody" not in r["new_idea"], r["new_idea"]
assert "goes to school" not in r["new_idea"]
print("false belief OK")

# 6. creative recombination: bridged candidates,
# speculative tier, only task entities; control None
t = ("Combine a windpump mechanism with a school to "
     "invent a new service for a dry village.")
r = d.creative_recombination(t)
# round7: own speculative template is derived,
# never done (false-done elimination)
assert r["status"] == "derived"
assert r["provenance_tier"] == "speculative"
assert len(r["recombination"]["candidates"]) == 3
assert all(c["bridge"] for c in
           r["recombination"]["candidates"])
assert "litres" not in r["text"]
assert d.creative_recombination(
    "Invent a service for a village.") is None
print("creative recombination OK")

# 7. imagine scene: seed-bound transitions, fidelity
# honest; control without imagine frame None
t = ("Imagine a ferry terminal at dusk in fog: "
     "passengers queue by the gate, a horn sounds from "
     "the water, and the ticket clerk counts the till. "
     "What happens in the next ten minutes?")
r = d.imagine_scene(t)
assert r["status"] == "derived"
assert r["scene"]["fidelity"] == "seed_bound_schematic"
assert "passengers queue" in r["text"]
assert "no lived detail is claimed" in r["text"]
assert d.imagine_scene("What happens next at the ferry?") is None
print("imagine scene OK")

# 8. full path sequential contamination: arithmetic task
# first, then recombination/scene/tradeoff headlines must
# not carry prior-task unit words without a bridge
m = fresh()
r1 = think_task_fast(
    m, "agent",
    "A tank holds 900 litres. Two pumps each let in 20 "
    "litres per minute and a drain leaks 10 litres per "
    "minute. The tank starts with 300 litres. How long "
    "until it is full?")
for t in [
        "Combine a windpump mechanism with a school to "
        "invent a new service for a dry village.",
        "Imagine a ferry terminal at dusk in fog: "
        "passengers queue by the gate, a horn sounds "
        "from the water, and the ticket clerk counts "
        "the till. What happens in the next ten minutes?",
        "A shared workshop shares one lathe. Running the "
        "lathe for a full batch costs the same power as "
        "running it for a half batch, but waiting to "
        "fill a batch delays members' parts by hours. "
        "How should the workshop schedule batches?"]:
    r = think_task_fast(m, "agent", t)
    # round7: speculative own templates abstain +
    # issue caller work, never headline done
    assert r["status"] in (
        "done", "derived", "low_confidence"), (t, r)
    if t.startswith(("Combine", "Imagine")):
        assert r["status"] != "done", (t, r["status"])
    assert "litres" not in (r["new_idea"] or ""), r["new_idea"]
    assert "via litres" not in (r["new_idea"] or "")
print("sequential contamination guard OK")
print("ALL OK")
