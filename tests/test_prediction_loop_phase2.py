"""Phase 2 Stages 14+15+16 + loop integration.
Part 17 G, J, L, M: prediction calibration, process
evaluation, learning from report-back, no wasted cycles
on simple tasks. Simulation steers candidate ranking."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import predict as p
import task_engine as te
from mind import Mind
from store import Store

# G: prediction records, Brier, calibration, miss analysis;
# simulated actual never scores as real calibration
pred = p.make_prediction(
    "m1", "tank", "level", ">=", 0, 0.8,
    evidence_ids=[7],
    assumptions=[{"slot": "demand_fixed"}],
    unknowns=[{"slot": "inflow_rate"}])
assert pred["falsification_condition"]["op"] == "<"
assert pred["status"] == "open"
hit = p.score_prediction(pred, 40)
assert hit["score"]["correct"] is True
assert hit["score"]["brier"] == round(0.2 ** 2, 4)
miss = p.score_prediction(pred, -5)
assert miss["score"]["correct"] is False
assert miss["score"]["brier"] == round(0.8 ** 2, 4)
assert miss["miss_analysis"]["missing_variables"] == \
    ["inflow_rate"]
assert miss["miss_analysis"][
    "possibly_wrong_assumptions"] == ["demand_fixed"]
sim_scored = p.score_prediction(pred, 40, simulated=True)
assert sim_scored["status"] == "open"
cal = p.prediction_calibration([hit, miss])
assert cal["n"] == 2 and cal["hit_rate"] == 0.5
assert cal["brier"] == round((0.04 + 0.64) / 2, 4)
assert cal["bins"]
print("G prediction Brier/calibration OK", cal)

SPEC = {
    "objective": "serve demand without emptying tank",
    "entities": [
        {"id": "tank", "properties": {"level": {
            "value": 100, "source": "stated",
            "role": "capacity"}}},
        {"id": "demand", "properties": {"amount": {
            "value": 30, "source": "stated",
            "role": "demand"}}}],
    "relations": [{"a": "demand", "rel": "drains",
                   "b": "tank"}],
    "actions": [{"id": "serve", "cost": 1,
                 "preconditions": [{
                     "entity": "tank", "property": "level",
                     "op": ">=", "value": 30}],
                 "effects": [{
                     "entity": "tank", "property": "level",
                     "op": "sub", "value": 30}]}],
    "constraints": [{"id": "never_empty", "entity": "tank",
                     "property": "level", "op": ">=",
                     "value": 0}],
    "outcomes": [{"id": "served", "entity": "tank",
                  "property": "level", "op": ">=",
                  "value": 0}],
    "plan": [{"action": "serve", "repeat": 2}]}

m = Mind(Store(tempfile.mktemp(suffix=".db")))
m.offline = True
for t in ["tank level falls when demand is served",
          "reserve buffer keeps tank level safe under "
          "heavy demand",
          "queue scheduler orders demand for the tank"]:
    m.observe(t, source="test")

# loop integration: simulation runs, hypotheses/attention/
# workspace/prediction records exist, latency fields present
loop = te.cognitive_loop(
    m, "Design a tank serving system for heavy demand",
    {"status": "low_confidence", "confidence": 0.2,
     "inner_state": {}}, world_spec=SPEC)
# pre-revision robustness 4/6, discovery revision -> 1.0
assert loop["discovery"]["iterations"][0]["robustness"] \
    == round(4 / 6, 4), loop["discovery"]
assert loop["simulation"]["comparison"]["robustness"] \
    == 1.0, loop["simulation"]["comparison"]
assert loop["discovery"]["stop_reason"] == \
    "feasible_all_scenarios"
assert loop["hypotheses"], loop
assert loop["attention"]["investigate_first"]
assert loop["workspace"]["workspace_id"]
assert loop["prediction"]["prediction_id"]
assert loop["recombination"]
assert loop["latency"]["time_to_first_candidate_ms"] \
    is not None
assert loop["latency"]["simulation_ms"] >= 0
assert loop["latency"]["simulation_cost"]["scenarios"] == 7
assert loop["latency"]["simulation_skipped"] is False
# persisted + restorable
assert m.store.get_world_model(
    loop["world_model"]["model_id"])
assert m.store.list_hypotheses(status="open")
assert m.store.list_model_predictions(status="open")
assert m.store.get_problem_workspace(
    loop["workspace"]["workspace_id"])
compact = te._compact_loop(loop)
assert compact["world"]["simulation"]["robustness"] \
    == 1.0
assert len(str(compact["world"])) < 2500
print("loop integration OK",
      loop["latency"]["simulation_ms"], "ms sim")

# simulation steers ranking: simulated candidate beats an
# otherwise-equal template-only candidate
cands = [
    {"candidate_id": "sim_cand", "move": "combination",
     "entities": ["tank", "demand"],
     "source_memory_ids": [1],
     "assumptions": [{"slot": "a", "confidence": 0.5}],
     "unknowns": []},
    {"candidate_id": "tmpl_cand", "move": "combination",
     "entities": ["tank", "demand"],
     "source_memory_ids": [1],
     "assumptions": [{"slot": "a", "confidence": 0.5}],
     "unknowns": []}]
ev = te.evaluate_candidates(
    m, cands, "tank demand", [],
    simulation_scores={
        "sim_cand": {"simulated": True, "robustness": 1.0,
                     "worst_margin": 0.4,
                     "failure_kinds": []},
        "tmpl_cand": None})
assert ev["winner"] == "sim_cand", ev
cards = {c["candidate_id"]: c for c in ev["scorecards"]}
assert cards["sim_cand"]["simulation_adjustment"] > 0
assert cards["tmpl_cand"]["simulation_adjustment"] < 0
assert cards["tmpl_cand"]["template_only"] is True
print("simulation ranking steering OK")

# M: simple recall skips simulation entirely
simple = te.cognitive_loop(
    m, "What is the tank level?",
    {"status": "done", "confidence": 0.8})
assert simple["latency"]["simulation_skipped"] is True
assert simple["simulation"] is None
assert simple["candidates"] == []
print("M simple-task no-simulation OK")

# J: process evaluation from records, bounded bias, no
# core-rule rewriting; bias persists for future ranking
proc = loop["process_evaluation"]
assert proc["candidates_considered"] >= 1
assert proc["core_rules_rewritten"] is False
assert all(-0.12 <= v <= 0.12
           for v in proc["strategy_bias"].values())
print("J process evaluation OK", proc["stopping_reason"],
      proc["strategy_bias"])

# L: report-back moves hypotheses + scores predictions;
# simulated report does neither as real learning
exp = loop["experiment_dispatch"]
assert exp and exp.get("dispatch_id"), exp
# link prediction evidence to this dispatch for scoring
pred_rec = dict(loop["prediction"])
pred_rec["evidence_ids"] = [exp["dispatch_id"]]
m.store.save_model_prediction(pred_rec)
before = {h["hypothesis_id"]: h["confidence"]
          for h in m.store.list_hypotheses(limit=100)}
r = te.report_dispatch(
    m, exp["dispatch_id"], outcome="trial ran",
    worked=True, simulated=False, actual_outcome="40")
assert r["ok"], r
assert r["prediction_scores"], r
assert r["prediction_scores"][0]["correct"] is True
scored = [x for x in m.store.list_model_predictions()
          if x["status"] == "scored"]
assert scored and scored[0]["score"]["brier"] >= 0
print("L report-back prediction scoring OK",
      r["prediction_scores"], r["hypothesis_updates"])

# consolidation: open hypotheses -> research questions in
# gap queue, bounded, no ambient collection
cons = te.consolidate_phase2(m)
assert cons["ambient_collection"] is False
assert "research_questions" in cons
print("consolidation OK", len(cons["research_questions"]),
      cons["gaps_emitted"])

# agent_power contract describes the world-spec input
contract = te.agent_power_contract()
assert "world_spec" in contract["world_model"]
assert "never measurements" in contract["world_model"]
print("agent_power world contract OK")
print("ALL prediction/loop phase2 tests passed")
