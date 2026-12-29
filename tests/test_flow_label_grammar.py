"""Noun-label resource-flow grammar: "inflow 20 per hour"
style phrasings must parse as actions, not unknown slots.
All wordings fresh fixtures."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import predict as p

cases = [
    ("Tank holds 500 litres, inflow 20 litres per hour, "
     "outflow 35 litres per hour. When empty?",
     20.0, 35.0, "stock_flow_bound", False),
    ("Reservoir level 900, outflow of 5 units per day, "
     "inflow of 2 per day. Net change?",
     2 / 24, 5 / 24, "stock_flow", False),
    ("Cistern capacity 300, refill rate 10 litres per "
     "hour, usage 25 per hour, starting 100. When dry?",
     10.0, 25.0, "stock_flow", False),
    ("Silo stock 800 kg, intake 30 kg per day, discharge "
     "55 kg per day. Days left?",
     30 / 24, 55 / 24, "stock_flow", False),
    ("Battery charge 400, charging rate 50 per hour, "
     "drain rate 80 per hour. When flat?",
     50.0, 80.0, "stock_flow", False),
    ("Warehouse inventory 600, replenishment 40 per day, "
     "shipments 65 per day. When out?",
     40 / 24, 65 / 24, "stock_flow", False),
    ("Pond volume 1200, 25 litres per hour flow in, "
     "40 litres per hour flow out. When dry?",
     25.0, 40.0, "stock_flow", False),
    ("Tank 500 litres, inflow: 20/hr, outflow: 35/hr, "
     "full now. Hours to empty?",
     20.0, 35.0, "stock_flow", False),
    ("Grain store balance 900, inbound flow 12 per day, "
     "outbound flow 30 daily. When gone?",
     0.5, 1.25, "stock_flow", False),
    ("Pool capacity 900, intake 60 per hour, discharge "
     "45 per hour. Filling or draining?",
     60.0, 45.0, "stock_flow_bound", True),
]
for text, inflow, outflow, kind, feasible in cases:
    f = p.parse_resource_flow(text)
    assert abs(f["inflow_per_hour"] - inflow) < 1e-6, (text, f)
    assert abs(f["outflow_per_hour"] - outflow) < 1e-6, \
        (text, f)
    v = p.surface_task(text)
    assert v and v["kind"] == kind, (text, v)
    assert v["feasible"] is feasible, (text, v)
    assert abs(v["numbers"]["net_per_hour"]
               - (inflow - outflow)) < 1e-3, (text, v)

# bound verdict names the missing initial, never invents it
v = p.surface_task(cases[0][0])
assert "initial_stock" in (v.get("missing_slots") or []), v
assert abs(v["numbers"]["drain_from_full_hours"]
           - 500 / 15) < 1e-3, v

# a bare label number with no period is not a rate
f = p.parse_resource_flow(
    "The inflow pipe is 20 metres long and the outflow "
    "gate is 35 metres wide.")
assert f["inflow_per_hour"] is None, f
assert f["outflow_per_hour"] is None, f
print("flow label grammar OK", len(cases))
