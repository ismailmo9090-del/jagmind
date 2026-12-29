"""Verdict hygiene: missing inflow is a labelled assumption
never silent zero, multiple flows sum, horizon-aware
headlines, contradictory levels named, infeasible stated
arithmetic is a done-infeasible verdict. Fresh fixtures."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import predict as p

# missing inflow: assumption named, slot named, conf lowered
v = p.surface_task(
    "Reservoir initial 400, drains 25 per hour. "
    "When empty?")
assert v["kind"] == "stock_flow", v
assert "Assuming no inflow" in v["headline"], v
assert "inflow_rate" in v["missing_slots"], v
assert v["confidence"] < 0.68, v
assert v["numbers"]["stock_out_hours"] == 16.0, v

# stated inflow: no assumption label, full confidence
v = p.surface_task(
    "Tank capacity 300, starts at 100, inflow 20 litres "
    "per hour, outflow 5 litres per hour. Hours to full?")
assert v["feasible"] is True and v["confidence"] == 0.68, v
assert "Assuming" not in v["headline"], v
assert abs(v["numbers"]["fill_hours"] - 200 / 15) < 1e-3, v

# multiple sources sum, never last-wins
f = p.parse_resource_flow(
    "Tank initial 200, pump adds 10 litres per hour, "
    "spring adds 6 litres per hour, drain draws 20 "
    "per hour.")
assert f["inflow_per_hour"] == 16.0, f
assert f["outflow_per_hour"] == 20.0, f

# horizon-aware: lasts horizon, headline says so
v = p.surface_task(
    "Tank initial 500 litres, inflow 90 per hour, "
    "outflow 130 per hour for 10 hours. What remains?")
assert v["feasible"] is True, v
assert "lasts the stated" in v["headline"], v
assert v["numbers"]["end_level"] == 100.0, v

# contradictory levels named, no drain time invented
v = p.surface_task(
    "Tank initial 600, capacity 500, inflow 10 per hour, "
    "outflow 20 per hour. When empty?")
assert v["kind"] == "stock_flow_contradiction", v
assert v["feasible"] is None, v
assert "stock_out_hours" not in v["numbers"], v

# infeasible arithmetic: done-infeasible with derivation
v = p.surface_task(
    "There are 17 indivisible tokens shared equally "
    "among 5 players, none left over. How many each?")
assert v["kind"] == "arithmetic_contradiction", v
assert v["feasible"] is False, v
assert v["numbers"]["remainder"] == 2, v

v = p.surface_task(
    "A crate holds a total of 30 bottles, made of 18 "
    "and 15 in two rows. Check the count.")
assert v["feasible"] is False, v
assert v["numbers"]["gap"] == 3.0, v

# consistent arithmetic is not flagged
v = p.surface_task(
    "20 tokens shared equally among 5 players, none "
    "left over. How many each?")
assert not v or v["kind"] != "arithmetic_contradiction", v
print("verdict hygiene OK")
