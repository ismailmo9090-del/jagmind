"""Stated-quantity ledger (loop99-38): verdicts composed
from stated operands only; noun-swap invariance; operand
deletion -> named abstention; bound flip flips verdict."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import deep_mind as d

# stock-flow infeasible: 35*16=560 > 480, short 80
r = d.stated_quantity_ledger(
    "A tank holds 480 litres. The clinic uses 35 litres "
    "a day. No delivery can arrive. Will it last 16 days?")
assert r["status"] == "done" and r["confidence"] == 0.68
assert r["quantity_verdict"] == "infeasible"
assert "560" in r["text"] and "80" in r["text"]
assert "13.71" in r["text"]  # cover
assert r["quantity_ledger"]["inflow_wall"] is True
assert r["quantity_ledger"]["comparison"]["need"] == 560

# stock-flow feasible direction emits slack
r = d.stated_quantity_ledger(
    "A tank holds 600 litres. The clinic uses 35 litres "
    "a day. Will it last 16 days?")
assert r["quantity_verdict"] == "feasible"
assert "40" in r["text"]

# noun swap: same numbers/relations, unrelated nouns ->
# same verdict and derived numbers
r2 = d.stated_quantity_ledger(
    "A silo holds 480 sacks. The mill uses 35 sacks "
    "a day. No delivery can arrive. Will it last 16 days?")
assert r2["quantity_verdict"] == "infeasible"
assert r2["quantity_ledger"]["comparison"]["need"] == 560
assert "sack" in r2["text"]

# operand deletion: no flow -> abstain naming daily use
r = d.stated_quantity_ledger(
    "A tank holds 480 litres. Will it last 16 days?")
assert r["status"] == "low_confidence"
assert "daily use is not stated" in r["reason"]

# capacity product infeasible: 6*40=240 < 260
r = d.stated_quantity_ledger(
    "A ferry carries 40 passengers a trip. It will make "
    "exactly 6 trips. 260 passengers must cross. "
    "Can everyone cross?")
assert r["quantity_verdict"] == "infeasible"
assert "240" in r["text"] and "20" in r["text"]
# bound flip: 7 trips -> feasible
r = d.stated_quantity_ledger(
    "A ferry carries 40 passengers a trip. It will make "
    "exactly 7 trips. 260 passengers must cross. "
    "Can everyone cross?")
assert r["quantity_verdict"] == "feasible"

# aggregate groups vs stock: 288+100=388 <= 400
r = d.stated_quantity_ledger(
    "8 stations need 36 bottles each and 5 depots need "
    "20 bottles each. The store holds 400 bottles. "
    "Does it fit?")
assert r["quantity_verdict"] == "feasible"
assert "388" in r["text"]
# aggregate without capacity -> named missing
r = d.stated_quantity_ledger(
    "8 stations need 36 bottles each. Does it fit?")
assert r["status"] == "low_confidence"
assert "288" in r["reason"]

# duration ask
r = d.stated_quantity_ledger(
    "How long will it last if the clinic holds 480 "
    "litres and uses 35 litres a day?")
assert r["status"] == "done" and "13.71" in r["text"]

# approximation -> no exact verdict
r = d.stated_quantity_ledger(
    "A tank holds about 480 litres. The clinic uses 35 "
    "litres a day. Will it last 16 days?")
assert r["status"] == "low_confidence"
assert "approximately" in r["reason"]

# not this shape -> None (pipeline unchanged)
assert d.stated_quantity_ledger(
    "Design a poster for the clinic.") is None
assert d.stated_quantity_ledger(
    "Why is the sky blue?") is None

# asked_quantity feasibility forms
assert d.asked_quantity("Will it last 16 days?")["kind"] \
    == "feasibility"
assert d.asked_quantity("Does it fit?")["kind"] \
    == "feasibility"
assert d.asked_quantity("Is that enough?")["kind"] \
    == "feasibility"
assert d.asked_quantity("Can everyone cross?")["kind"] \
    == "feasibility"

print("test_stated_quantity_ledger ALL OK")
