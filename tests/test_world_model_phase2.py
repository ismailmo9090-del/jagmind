"""Phase 2 Stages 9+10+14: world model, simulator,
discovery loop, counterfactual. Part 17 A-D, H, I.
Fixtures live only in this harness; a fresh-domain twin
with the same structure proves no fixture memorisation."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import predict as p
from store import Store


def tank_spec(level=100, drain=30, entity="tank",
              prop="level", action="serve"):
    return {
        "objective": "serve demand without emptying",
        "entities": [
            {"id": entity, "properties": {prop: {
                "value": level, "unit": "units",
                "source": "stated", "role": "capacity"}}},
            {"id": "demand", "properties": {"amount": {
                "value": drain, "source": "stated",
                "role": "demand"}}}],
        "relations": [{"a": "demand", "rel": "drains",
                       "b": entity}],
        "actions": [{"id": action, "cost": 1,
                     "preconditions": [{
                         "entity": entity, "property": prop,
                         "op": ">=", "value": drain}],
                     "effects": [{
                         "entity": entity, "property": prop,
                         "op": "sub", "value": drain}]}],
        "constraints": [{"id": "never_empty",
                         "entity": entity, "property": prop,
                         "op": ">=", "value": 0}],
        "outcomes": [{"id": "served", "entity": entity,
                      "property": prop, "op": ">=",
                      "value": 0}],
        "plan": [{"action": action, "repeat": 2}]}


# A: structured entities/mechanisms/relationships, values
# source-tagged, nothing invented
m = p.build_world_model(tank_spec())
assert m["missing_slots"] == [], m
assert m["entities"][0]["properties"]["level"]["source"] \
    == "stated"
assert m["relations"] and m["actions"][0]["preconditions"]
assert m["dependencies"], m
assert m["simulated"] is False
print("A structured world model OK")

# invalid spec pieces dropped with named errors; bare scalar
# is assumed, never silently stated
bad = p.build_world_model({"entities": [
    {"id": "x", "properties": {"level": 5}},
    {"id": "x", "properties": {}},
    "junk"],
    "actions": [{"id": "a", "preconditions": [
        {"entity": "x", "property": "level",
         "op": "~~", "value": 1}]}]})
assert bad["errors"], bad
assert bad["entities"][0]["properties"]["level"]["source"] \
    == "assumed"
assert "constraints" in bad["missing_slots"]
assert bad["partial"] is True
print("spec validation + source honesty OK")

# text model: stated quantities parsed, actions/outcomes
# named missing instead of invented (H: hidden assumptions)
tm = p.build_model_from_text(
    "Design a system with capacity 100 units and demand "
    "30 units per hour without network access")
vals = {e["id"]: e["properties"] for e in tm["entities"]}
assert vals["capacity"]["amount"]["value"] == 100
assert vals["capacity"]["amount"]["source"] == "stated"
assert vals["demand"]["amount"]["value"] == 30
assert "actions" in tm["missing_slots"]
assert "outcomes" in tm["missing_slots"]
assert tm["actions"] == []
print("H partial text model, no invented actions OK")

# B+C: multiple scenarios, state transitions executed,
# failures discovered by perturbation, deterministic trace
sim = p.simulate_scenarios(m)
comp = sim["comparison"]
assert sim["simulated"] is True
assert comp["robustness"] == round(4 / 6, 4), comp
by = {r["scenario"]: r for r in sim["scenarios"]}
assert by["normal"]["final_state"]["tank.level"] == 40
assert by["normal"]["metrics"]["feasible"] is True
assert by["heavy_usage"]["final_state"]["tank.level"] == -20
assert by["heavy_usage"]["metrics"]["feasible"] is False
assert any(f["kind"] == "constraint_violated"
           for f in by["heavy_usage"]["failures"])
assert any(f["kind"] == "precondition_unmet"
           for f in by["low_resource"]["failures"])
# network failure perturbs nothing here and says so
assert by["network_failure"]["applied_perturbations"] == []
assert "network_failure" not in \
    comp["informative_scenarios"]
# trace shape: trigger/preconditions/delta/errors/alts
step = by["normal"]["trace"][0]
for k in ("trigger", "preconditions", "action",
          "state_delta", "errors", "alternatives"):
    assert k in step, step
assert step["state_delta"]["tank.level"] == {
    "from": 100, "to": 70}
# byte-reproducible
a = json.dumps(p.simulate(m, "heavy_usage"),
               sort_keys=True)
b = json.dumps(p.simulate(m, "heavy_usage"),
               sort_keys=True)
assert a == b
print("B+C scenarios + transitions + determinism OK",
      comp["robustness"], comp["worst_margin"])

# I: simulated failure drives a computed revision and
# re-simulation; bounded loop stops with a named reason
disc = p.discovery_loop(m, max_iterations=4)
assert disc["stop_reason"] == "feasible_all_scenarios", disc
rev = disc["iterations"][0]["revision"]
assert rev["kind"] == "add_reserve", rev
assert rev["amount"] == 22.01, rev
assert rev["original_value"] == 100
assert rev["source"] == "assumed"
assert disc["final_comparison"]["robustness"] == 1.0
assert disc["simulated"] is True
# bound: one iteration cannot loop forever
disc1 = p.discovery_loop(m, max_iterations=1)
assert len(disc1["iterations"]) == 1
assert disc1["stop_reason"] in (
    "iteration_budget", "feasible_all_scenarios",
    "no_improvement", "repeated_failure_pattern",
    "no_computable_revision", "time_budget")
print("I discovery revision + bound OK", rev)

# D: counterfactual flips, labelled hypothetical, diff
# names the flipped assumption + outcome delta
cf = p.counterfactual(m, {"kind": "resource_scale",
                          "factor": 0.1})
assert cf["hypothetical"] is True and cf["simulated"]
assert cf["flipped"]["factor"] == 0.1
assert cf["state_diff"], cf
assert cf["outcome_delta"]["feasibility"] < 0
cf2 = p.counterfactual(m, {"kind": "remove_component",
                           "entity": "tank"})
assert "serve" in cf2["hidden_dependencies"], cf2
assert cf2["new_failures"], cf2
cf3 = p.counterfactual(m, {"kind": "simultaneous"})
assert cf3["flipped"]["kind"] == "simultaneous"
assert p.counterfactual(m, {"kind": "nope"})["ok"] is False
print("D counterfactual diff OK", cf["outcome_delta"])

# fresh-domain twin, same structure, different nouns/numbers
twin = p.build_world_model(tank_spec(
    level=80, drain=25, entity="reservoir", prop="volume",
    action="release"))
tsim = p.simulate_scenarios(twin)
assert tsim["comparison"]["robustness"] < 1.0
tdisc = p.discovery_loop(twin, max_iterations=4)
assert tdisc["final_comparison"]["robustness"] >= \
    tsim["comparison"]["robustness"]
print("fresh-domain twin OK",
      tsim["comparison"]["robustness"],
      tdisc["final_comparison"]["robustness"])

# persistence: simulated flag stored in the record itself
st = Store(tempfile.mktemp(suffix=".db"))
st.save_world_model(m)
assert st.get_world_model(m["model_id"])["model_id"] \
    == m["model_id"]
tid = st.save_sim_trace(by["normal"])
traces = st.list_sim_traces(m["model_id"])
assert traces[0]["simulated"] is True
assert traces[0]["trace_id"] == tid
print("persistence simulated-flag OK")
print("ALL world model phase2 tests passed")
