"""Phase 2 Stages 11+12+13: mechanism recombination,
parallel hypotheses, attention + workspace. Part 17 E, F, K.
Analogy is never proof; template-only ranks below simulated."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import predict as p
from store import Store

# E: eight operators over mechanism structure, full record
sources = [
    {"candidate_id": "src1", "move": "regulated_transfer",
     "entities": ["charger", "battery"],
     "bridge": {"bridge_path": ["charger", "battery"],
                "relation_type": "regulates"},
     "source_memory_ids": [11],
     "actions": [{"id": "charge", "cost": 1,
                  "preconditions": [{
                      "entity": "battery",
                      "property": "level", "op": "<=",
                      "value": 90}],
                  "effects": [{
                      "entity": "battery",
                      "property": "level", "op": "add",
                      "value": 10}]}]},
    {"candidate_id": "src2", "move": "queue_dispatch",
     "entities": ["scheduler", "queue"],
     "bridge": {"bridge_path": ["scheduler", "queue"],
                "relation_type": "orders"},
     "source_memory_ids": [12],
     "actions": [{"id": "dispatch", "cost": 1,
                  "effects": [{
                      "entity": "queue",
                      "property": "length", "op": "sub",
                      "value": 1}]}]}]
base = p.build_world_model({
    "entities": [
        {"id": "server", "properties": {"level": {
            "value": 50, "source": "stated",
            "role": "capacity"}}},
        {"id": "queue", "properties": {"length": {
            "value": 5, "source": "stated"}}}],
    "constraints": [{"id": "cap", "entity": "server",
                     "property": "level", "op": "<=",
                     "value": 100}]})
recs = p.recombine_mechanisms(sources, ["server", "queue"],
                              base_model=base)
ops = {r["operator"] for r in recs}
assert ops == set(p.RECOMBINATION_OPERATORS), ops
for r in recs:
    for k in ("source_concepts", "original_functions",
              "underlying_mechanisms", "transformation",
              "resulting_mechanism", "expected_benefit",
              "assumptions", "supporting_memory_ids",
              "confidence", "testable_prediction"):
        assert k in r, (k, r)
    assert r["analogy_is_proof"] is False
# model-simulated candidate outranks template-only ones
simulated = [r for r in recs if r["simulation"]]
assert simulated, recs
assert recs[0]["simulation"] is not None, recs[0]
assert recs[0]["rank_score"] > min(
    r["rank_score"] for r in recs)
# mechanism transfer maps by property fit: battery.level
# reads/writes land on server.level, not by word order
mt = next(r for r in recs
          if r["operator"] == "mechanism_transfer")
eff = mt["resulting_mechanism"]["actions"][0]["effects"][0]
assert eff["entity"] == "server", mt
print("E recombination operators OK",
      [(r["operator"], r["rank_score"]) for r in recs[:3]])

# thin word-list source: labelled, cannot outrank simulated
thin = p.recombine_mechanisms(
    [{"candidate_id": "t", "move": "combination",
      "entities": ["alpha", "beta"]}],
    ["server", "queue"], base_model=base)
assert all(r["template_only"] or not r["simulation"]
           for r in thin), thin
print("template-only labelling OK")

# F: competing hypotheses, opposite-direction evidence
# update, repeat evidence never counts twice, simulated
# evidence never moves confidence, pruning with reason
hyps = p.generate_hypotheses(
    gaps=[{"signature": "g1", "entities": ["tank"],
           "gap_type": "missing_info",
           "unknowns": [{"slot": "mechanism"}],
           "components": {"uncertainty": 0.8, "cost": 1.0},
           "support_ids": [3]}],
    candidates=[
        {"candidate_id": "a", "move": "x",
         "entities": ["tank"]},
        {"candidate_id": "b", "move": "y",
         "entities": ["tank"]}],
    sim_failures=[{"kind": "precondition_unmet"}])
kinds = [h["claim"]["kind"] for h in hyps]
assert "mechanism_explains" in kinds
assert "unknown_load_bearing" in kinds
assert kinds.count("candidate_best") == 2
for h in hyps:
    for k in ("supporting_evidence_ids",
              "contradicting_evidence_ids", "confidence",
              "required_investigation",
              "expected_information_gain",
              "investigation_cost", "status", "history"):
        assert k in h, (k, h)
mech = next(h for h in hyps
            if h["claim"]["kind"] == "mechanism_explains")
rival = next(h for h in hyps
             if h["claim"]["kind"]
             == "unknown_load_bearing")
upd = p.update_hypotheses(
    hyps, "ev1", supports=[mech["hypothesis_id"]],
    strength=0.8)
mech2 = next(h for h in upd
             if h["hypothesis_id"] == mech["hypothesis_id"])
rival2 = next(h for h in upd
              if h["hypothesis_id"]
              == rival["hypothesis_id"])
assert mech2["confidence"] > mech["confidence"]
assert rival2["confidence"] < rival["confidence"]
# repeat: same evidence id, no second count
upd2 = p.update_hypotheses(
    upd, "ev1", supports=[mech["hypothesis_id"]],
    strength=0.8)
mech3 = next(h for h in upd2
             if h["hypothesis_id"] == mech["hypothesis_id"])
assert mech3["confidence"] == mech2["confidence"]
assert mech3["history"][-1]["effect"] \
    == "repeat_not_counted"
# simulated evidence: logged, confidence unmoved
upd3 = p.update_hypotheses(
    upd, "ev-sim", supports=[mech["hypothesis_id"]],
    strength=0.9, simulated=True)
mech4 = next(h for h in upd3
             if h["hypothesis_id"] == mech["hypothesis_id"])
assert mech4["confidence"] == mech2["confidence"]
assert mech4["history"][-1]["effect"] \
    == "simulated_not_counted"
# strong contradiction prunes with a reason
pruned = p.update_hypotheses(
    hyps, "ev2", contradicts=[mech["hypothesis_id"]],
    strength=0.97)
mech5 = next(h for h in pruned
             if h["hypothesis_id"] == mech["hypothesis_id"])
assert mech5["status"] == "pruned", mech5
assert mech5["prune_reason"]
print("F hypotheses opposite update OK",
      mech["confidence"], "->", mech2["confidence"],
      "rival", rival["confidence"], "->",
      rival2["confidence"])

# K: attention prioritises, switching rule + distraction
# guard, feelings steer weights
items = [
    {"item_id": "urgent", "goal_relevance": 0.9,
     "novelty": 0.8, "importance": 0.9, "uncertainty": 0.8,
     "expected_information_gain": 0.9, "impact": 0.8,
     "time_sensitivity": 0.5, "cost": 1.0},
    {"item_id": "dull", "goal_relevance": 0.2, "cost": 1.0}]
att = p.decide_attention(items, current_focus_id="dull")
assert att["ranked"][0]["item_id"] == "urgent"
assert att["ranked"][0]["decision"] == "investigate"
assert att["ranked"][1]["decision"] == "ignore"
assert att["switched"] is True
assert att["investigate_first"] == "urgent"
guarded = p.decide_attention(items,
                             current_focus_id="dull",
                             recent_switches=3)
assert guarded["switched"] is False
assert guarded["switch_reason"] == "distraction_guard"
held = p.decide_attention(
    [{"item_id": "a", "goal_relevance": 0.6,
      "importance": 0.6, "cost": 1.0},
     {"item_id": "b", "goal_relevance": 0.55,
      "importance": 0.55, "cost": 1.0}],
    current_focus_id="b")
assert held["switched"] is False
curious = p.attention_score(
    items[0], feelings={"deficits": {"curiosity": 0.5}})
plain = p.attention_score(items[0])
assert curious["score"] != plain["score"]
print("K attention switching + guard OK")

# workspace compression preserves decision-changing fields,
# demotes resolved branches, restores across calls
ws = {
    "workspace_id": "w1", "objective": "keep tank serving",
    "model_id": "m1", "hypotheses": upd + pruned,
    "simulation_trace_refs": ["m1:normal", "m1:heavy_usage"],
    "evidence_ids": list(range(30)),
    "assumptions": [{"slot": "demand_fixed",
                     "confidence": 0.5}],
    "contradictions": [{"gap_signature": "g9",
                        "entities": ["tank"]}],
    "open_questions": [{"slot": "inflow_rate"}],
    "candidates": [{"candidate_id": "a", "move": "x"}],
    "next_action": "investigate:g1"}
compressed = p.compress_workspace(ws)
assert compressed["assumptions"] == ws["assumptions"]
assert compressed["contradictions"] == ws["contradictions"]
assert compressed["open_questions"] == ws["open_questions"]
assert compressed["next_action"] == "investigate:g1"
assert compressed["model_id"] == "m1"
assert all(h["status"] == "open"
           for h in compressed["hypotheses"])
assert compressed["resolved_hypothesis_refs"]
assert len(compressed["evidence_ids"]) == 12
st = Store(tempfile.mktemp(suffix=".db"))
st.save_problem_workspace(compressed)
restored = st.get_problem_workspace("w1")
assert restored["next_action"] == "investigate:g1"
assert restored["assumptions"] == ws["assumptions"]
print("workspace compression + restoration OK")
print("ALL recombination/hypotheses phase2 tests passed")
