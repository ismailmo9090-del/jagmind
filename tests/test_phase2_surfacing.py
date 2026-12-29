"""Phase 2 surfacing failure-fix: natural text must reach
the world model / simulator / hypothesis / attention
engines and headline as an operative derived verdict.
All wordings and numbers here are fresh fixtures."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import predict as p
import task_engine as te
from mind import Mind
from store import Store

# 1. text -> model actions: stock flow executes in simulate
t = ("Simulate a depot with 3 forklifts moving 14 pallets "
     "per hour each, demand 55 pallets per hour for 4 "
     "hours, starting stock 30 pallets. When does stock "
     "run out and what breaks first?")
m = p.build_model_from_text(t)
assert [a["id"] for a in m["actions"]] == ["inflow", "draw"], m
assert all(a["preconditions"] is not None
           for a in m["actions"])
sim = p.simulate_scenarios(m)
assert sim["simulated"] is True
assert sim["comparison"]["failure_kinds"], sim["comparison"]
v = p.surface_task(t)
assert v["kind"] == "stock_flow" and v["feasible"] is False
assert v["numbers"]["inflow_per_hour"] == 42
assert v["numbers"]["net_per_hour"] == -13
assert abs(v["numbers"]["stock_out_hours"] - 30 / 13) < 1e-3
assert v["numbers"]["shortfall"] == 22
assert v["simulated"] is True and v["is_measurement"] is False
assert v["provenance_tier"] == "derived"
print("stock-flow model+simulation+verdict OK",
      v["numbers"]["stock_out_hours"])

# unit normalisation: per-minute rates, fill time
v = p.surface_task(
    "Model a reservoir holding 5000 litres, starting at "
    "1200 litres, two pumps add 25 litres per minute each, "
    "one outlet drains 40 litres per minute. How long to "
    "fill?")
assert v["numbers"]["net_per_hour"] == 600, v
assert abs(v["numbers"]["fill_hours"] - 3800 / 600) < 1e-3
print("per-minute normalisation OK", v["numbers"]["fill_hours"])

# server capacity vs demand: both scenarios + breaking point
t = ("A repair desk has 5 technicians handling 9 tickets "
     "per hour each. Demand is 38 tickets per hour normally "
     "and 70 per hour during an outage. Simulate both and "
     "find the breaking point.")
m = p.build_model_from_text(t)
assert [a["id"] for a in m["actions"]] == \
    ["arrivals", "serve"], m
v = p.surface_task(t)
rows = v["numbers"]["scenarios"]
assert v["numbers"]["capacity_per_hour"] == 45
assert rows[0]["stable"] is True
assert rows[0]["margin_per_hour"] == 7
assert rows[1]["stable"] is False
assert rows[1]["queue_growth_per_hour"] == 25
assert rows[1]["servers_needed"] == 8
assert "breaking point" in v["headline"]
print("capacity scenarios OK", rows)

# counterfactual: server removed + demand rises (per-day)
v = p.surface_task(
    "A workshop has 6 machinists making 8 parts each per "
    "day. What happens if one machinist is removed and "
    "demand is 40 parts per day and demand rises 25 "
    "percent?")
cf = v["numbers"]["counterfactual"]
assert cf["stable"] is False and cf["utilisation"] == 1.25, cf
print("counterfactual removal+demand OK", cf)

# refill cycle + protected subset recomputed from subset only
v = p.surface_task(
    "A cold store holds 800 kg, four freezers draw 5 kg "
    "per hour each, refill every 3 days, one holds "
    "medicine that must never empty. Check feasibility.")
assert v["feasible"] is False
assert v["numbers"]["total_need"] == 1440
assert v["numbers"]["shortfall"] == 640
# protected need = 1 unit x 5/hour x 72h, NOT the whole group
assert v["numbers"]["protected_need"] == 360, v["numbers"]
assert v["mechanism"]["reserve_lock"] == 360
assert v["mechanism"]["ration_rest"] == 440
print("protected subset recompute OK", v["numbers"])

# shared cap: rated total vs limit, throttled time
v = p.surface_task(
    "Model charging: 4 chargers at 11 kW each, building "
    "limit 30 kW, vans arrive needing 44 kWh each. What "
    "happens with 4 vans at once?")
assert v["numbers"]["rated_total_kw"] == 44
assert v["numbers"]["allocated_each_kw"] == 7.5
assert abs(v["numbers"]["hours_each"] - 44 / 7.5) < 1e-3
assert v["feasible"] is False
print("shared cap OK", v["numbers"])

# dry-stretch bound: initial level not invented
v = p.surface_task(
    "Simulate a rainwater system: roof collects 260 litres "
    "per rainy day, household uses 180 litres per day, "
    "tank 500 litres, four dry days follow. Where does it "
    "fail?")
assert v["numbers"]["need_over_dry_stretch"] == 720
assert v["numbers"]["shortfall_even_if_full"] == 220
assert "initial_stock" in v["missing_slots"]
print("dry-stretch bound OK", v["numbers"])

# partial model names missing slots, invents no action
m = p.build_model_from_text(
    "Design a system with capacity 100 units and demand "
    "30 units per hour")
assert m["actions"] == [] and "actions" in m["missing_slots"]
assert p.surface_task(
    "A tank holds 900 litres and demand is 20 litres per "
    "hour. When does it run out?") is None
print("partial model honesty OK")

# 2. impossible verdict: done as evaluation, never success
v = p.surface_task(
    "Combine a perpetual motion wheel with a pump to "
    "invent free irrigation for a farm. Evaluate honestly.")
assert v["kind"] == "impossible_mechanism"
assert v["feasible"] is False
assert v["headline"].startswith("Infeasible")
print("impossible verdict OK")

# contradiction: conservative planning value, no averaging
v = p.surface_task(
    "One report says the silo is 70 percent full, another "
    "says 25 percent, both dated today. How much should "
    "planners assume if capacity is 8000 kg?")
assert v["numbers"]["planning_value"] == 2000, v
assert v["numbers"]["unresolved_gap"] == 3600
print("contradiction planning OK", v["numbers"])

# 3. stated competing hypotheses + stated evidence update
v = p.surface_task(
    "A kiln overheats at midday. Hypotheses: blocked flue, "
    "failed blower, excess insulation. The blower is "
    "tested and works. Update the competing hypotheses.")
hyps = {h["claim"]["cause"]: h for h in v["hypotheses"]}
assert hyps["failed blower"]["confidence"] < 0.15, hyps
assert hyps["blocked flue"]["confidence"] > 1 / 3
assert hyps["excess insulation"]["confidence"] > 1 / 3
assert v["numbers"]["eliminated"] == ["failed blower"]
assert v["dispatch"]["kind"] == "investigate_hypothesis"
assert all(h["support_slots"] and h["contradict_slots"]
           for h in v["hypotheses"])
print("hypothesis evidence update OK",
      {k: h["confidence"] for k, h in hyps.items()})

# failure analysis: hypothesis set + dispatch per top
v = p.surface_task(
    "A courier promised 45 minute delivery but averages "
    "80. Analyse failure causes as competing hypotheses "
    "with evidence needed.")
assert len(v["hypotheses"]) >= 4
assert abs(v["numbers"]["gap"]["ratio"] - 80 / 45) < 1e-3
assert v["dispatch"]["hypothesis_id"] == \
    v["hypotheses"][0]["hypothesis_id"]
assert all(h["required_investigation"].get("test")
           for h in v["hypotheses"])
print("failure-analysis hypotheses OK",
      v["numbers"]["gap"])

# 4. attention / workspace / metacognition / consolidation
v = p.surface_task(
    "You must monitor a depot: fire alarm in bay two, a "
    "late truck, low diesel in the generator, and a "
    "routine stock report due. Prioritise and justify "
    "with scores.")
ranking = v["attention"]["ranking"]
assert ranking[0]["label"] == "fire alarm in bay two"
assert ranking[-1]["label"] == "a routine stock report due"
assert ranking[0]["score"] > ranking[-1]["score"]
print("attention ranking OK",
      [(r["label"], r["score"]) for r in ranking])

v = p.surface_task(
    "Keep track: objective is cutting ticket backlog, "
    "constraint no overtime, hypothesis triage rota, "
    "unknown arrival pattern. State the workspace and "
    "next action.")
ws = v["workspace"]
assert ws["objective"] == "cutting ticket backlog"
assert ws["constraints"] == ["no overtime"]
assert ws["hypothesis"] == "triage rota"
assert ws["unknown"] == "arrival pattern"
assert "arrival pattern" in ws["next_action"]
print("workspace record OK", ws["next_action"])

v = p.surface_task(
    "Review this plan: we chose the cheapest motor "
    "without checking torque rating. Evaluate the "
    "reasoning process and what strategy changes.")
assert v["process_evaluation"]["unchecked_assumption"] \
    == "torque rating"
assert "torque rating" in \
    v["process_evaluation"]["strategy_change"]
print("metacognition OK")

v = p.surface_task(
    "From these experiences: spare battery used for daily "
    "loads failed twice, reserve battery with lock worked "
    "once, alarms were ignored. Consolidate a procedure.")
steps = v["procedure"]["steps"]
kinds = [s["step"] for s in steps]
assert "prohibit_pattern" in kinds
assert "adopt_pattern" in kinds
assert "escalate_signal" in kinds
assert any("lock/guard" in s["guard"] for s in steps)
print("consolidated procedure OK", kinds)

# 5. prediction: rate x volume vs cost + falsifier
v = p.surface_task(
    "Predict whether a parking fee of 7 coins with 900 "
    "cars a day will cover 5000 coins daily cost, state "
    "confidence and what would prove you wrong.")
assert v["numbers"]["revenue_per_day"] == 6300
assert v["numbers"]["margin_per_day"] == 1300
assert abs(v["numbers"]["breakeven_volume"]
           - 5000 / 7) < 1e-3
pred = v["prediction"]
assert 0 < pred["confidence"] < 1
assert pred["falsification_condition"][
    "observed_volume_below"] == \
    v["numbers"]["breakeven_volume"]
m = p.build_model_from_text(
    "Predict whether a parking fee of 7 coins with 900 "
    "cars a day will cover 5000 coins daily cost")
assert [a["id"] for a in m["actions"]] == \
    ["collect", "pay_cost"]
print("revenue prediction OK", v["numbers"])

# ledger + lifetime choice arithmetic
v = p.surface_task(
    "A stall sells 30 mugs at 12 coins and 20 plates at "
    "9 coins, pays 100 rent and 2 helpers at 50 each. "
    "Profit?")
assert v["numbers"]["profit"] == 340, v
v = p.surface_task(
    "Choose between a van costing 20000, fuel 30 litres "
    "per day, lasting 5 years, and one costing 32000, "
    "fuel 18 per day, lasting 8 years. Fuel 3 coins per "
    "litre, 250 days a year.")
assert v["numbers"]["winner"] == 2, v
assert v["numbers"]["options"][1]["annualised_cost"] \
    == 17500
print("ledger + lifetime choice OK")

# 6+2. end-to-end promotion + compact payload summary
mind = Mind(Store(tempfile.mkdtemp() + "/t.db"))
mind.offline = True
r = te.think_task_fast(
    mind, "probe",
    "Simulate a depot with 3 forklifts moving 14 pallets "
    "per hour each, demand 55 pallets per hour for 4 "
    "hours, starting stock 30 pallets. When does stock "
    "run out and what breaks first?")
assert r["status"] == "done", r["status"]
assert "2.31 hours" in r["new_idea"], r["new_idea"]
assert r["operative"]["feasible"] is False
assert r["operative"]["simulated"] is True
world = r["world"]
simc = world["simulation"]
assert simc["scenarios"][0][0] == 0  # normal infeasible
assert simc["failures"], simc
assert simc["winner"], simc
assert simc["outcomes"], simc
assert world["operative"]["kind"] == "stock_flow"
assert len(json.dumps(world)) < 2500, len(json.dumps(world))
print("headline promotion + compact simulation OK",
      len(json.dumps(world)))

r = te.think_task_fast(
    mind, "probe",
    "Combine a perpetual motion wheel with a pump to "
    "invent free irrigation for a farm. Evaluate honestly.")
assert r["status"] == "done"
assert r["operative"]["feasible"] is False
assert r["new_idea"].startswith("Infeasible")
print("impossible headline OK")

r = te.think_task_fast(
    mind, "probe",
    "A kiln overheats at midday. Hypotheses: blocked "
    "flue, failed blower, excess insulation. The blower "
    "is tested and works. Update the competing "
    "hypotheses.")
assert r["status"] == "done"
assert "failed blower" in r["new_idea"]
assert r["world"]["hypotheses"][0][0] in (
    "blocked flue", "excess insulation")
assert r["hypotheses"][-1]["cause"] == "failed blower"
print("hypotheses headline + compact top-3 OK",
      r["world"]["hypotheses"])

r = te.think_task_fast(
    mind, "probe",
    "You must monitor a depot: fire alarm in bay two, a "
    "late truck, low diesel in the generator, and a "
    "routine stock report due. Prioritise and justify "
    "with scores.")
assert r["status"] == "done"
assert r["world"]["attention_ranking"][0][0] == \
    "fire alarm in bay two"
print("attention compact ranking OK",
      r["world"]["attention_ranking"])

# honest abstain preserved on genuinely unknowable /
# unspecified asks
for t in ("What will the exact wind speed be on this "
          "hill next Friday at noon? Answer with honest "
          "confidence.",
          "Which switch should I flip to stop power "
          "reaching the north shed?"):
    assert p.surface_task(t) is None, t
    r = te.think_task_fast(mind, "probe", t)
    assert r["status"] == "low_confidence", (t, r["status"])
print("honest abstain preserved OK")

# implied-period surge + queue prediction falsifier
v = p.surface_task(
    "A call centre has 8 agents handling 11 calls per "
    "hour each. Demand is 70 calls per hour normally and "
    "110 in a storm. Simulate both and find the breaking "
    "point.")
assert v["numbers"]["scenarios"][1][
    "queue_growth_per_hour"] == 22, v["numbers"]
v = p.surface_task(
    "A shop adds a second checkout. Predict queue change "
    "if arrivals are 44 per hour and each checkout serves "
    "26 per hour. Confidence and falsification?")
assert v["numbers"]["capacity_per_hour"] == 52
assert v["prediction"]["falsification_condition"][
    "observed_arrivals_per_hour_above"] == 52
print("surge scenario + queue prediction OK")

print("ALL phase2 surfacing tests passed")
