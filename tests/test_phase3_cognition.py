"""Phase 3 Stages 18-27: deep association analysis,
branching futures, idea development, how-to-achieve
(thinking only), critical evaluation (never auto-approve),
adaptive strategy. Fresh fixtures."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import predict as p
from mind import Mind
from store import Store
from task_engine import think_task_fast

# Stage 19 deep association: typed mechanism analysed
src = {"candidate_id": "x", "move": "transfer",
       "entities": ["immune", "antibody", "pathogen"],
       "relations": [{"a": "antibody", "rel": "cause",
                      "b": "pathogen"}],
       "source_memory_ids": [7]}
a = p.deep_association_analysis(
    src, ["network", "firewall", "pathogen"])
assert a["original_mechanism"]["causal_steps"] == 1, a
assert a["underlying_principle"] == "cause", a
assert a["similarities"] == ["pathogen"], a
assert a["analogy_is_proof"] is False, a
assert a["analogy_failure_points"], a
assert a["maturity"] in p.MATURITY_TIERS, a

# thin source labelled thin, maturity idea
thin = p.deep_association_analysis(
    {"entities": ["cloud", "rain"],
     "bridge": {"bridge_path": ["cloud", "rain"],
                "relation_type": "combined_with"}},
    ["server"])
assert thin["thin"] is True, thin
assert thin["maturity"] == "idea", thin

# Stage 20 branching futures: imagined labelled
bf = p.branching_futures(
    {"scenarios": [{"scenario": "normal",
                    "metrics": {"feasible": True,
                                "margin": 2.0},
                    "failures": []}]},
    assumptions=[{"slot": "demand_holds"}])
assert bf["simulated"] is True, bf
assert bf["is_measurement"] is False, bf
assert {b["kind"] for b in bf["branches"]} == {
    "imagined", "hypothesis"}, bf

# Stages 21-23 idea development + how-to + critique
cand = {"candidate_id": "c9", "move": "combination",
        "entities": ["lighthouse", "library"],
        "source_memory_ids": [3],
        "bridge": {"bridge_path": ["lighthouse", "library"],
                   "relation_type": "combined_with"},
        "mechanism_slots": {
            "thin": True,
            "causal_step": {"relation_type":
                            "combined_with"},
            "testable_prediction": {"check": "trial"}},
        "assumptions": [{"slot": "entities_compose",
                         "confidence": 0.5}],
        "unknowns": [{"slot": "interaction_effect"}]}
dev = p.idea_development(
    "combine lighthouse and library", [cand],
    memories=[{"id": 3}])
idea = dev["developed_ideas"][0]
assert dev["execution_boundary"] == "thinking_only", dev
assert idea["how_to_achieve"]["cost"]["known"] is False
assert idea["how_to_achieve"]["maturity"] == "idea", idea
assert idea["critical_evaluation"]["auto_approved"] \
    is False, idea
assert idea["critical_evaluation"]["verdict"] in (
    "revise", "reject", "improve"), idea
assert len(idea["critical_evaluation"]
           ["perspectives"]) == 8, idea
assert idea["speculation_is_fact"] is False, idea
assert idea["origin"]["source_memory_ids"] == [3], idea

# Stage 24 strategy
assert p.thinking_strategy("simple")["strategy"] == \
    "direct_retrieval"
assert p.thinking_strategy(
    "creative")["strategy"] == "associative_imagination"
assert p.thinking_strategy(
    "complex", "low_confidence")["strategy"] == \
    "curiosity_exploration"

# end-to-end surface: developed ideas ride the payload,
# payload cap still holds
m = Mind(Store(tempfile.mktemp(suffix=".db")))
m.offline = True
m.observe("pheromone trails guide ants to food and fade "
          "when unused", source="test")
m.observe("a lighthouse keeper rotates the lamp to warn "
          "ships from rocks", source="test")
r = think_task_fast(
    m, "test",
    "Combine a lighthouse and a lending library into a "
    "new service concept.")
assert len(json.dumps(r)) < 15500, len(json.dumps(r))
assert r.get("thinking_strategy"), r.keys()
dev2 = r.get("idea_development") or {}
assert dev2.get("developed_ideas"), dev2
first = dev2["developed_ideas"][0]
assert first["execution_boundary"] == "thinking_only"
assert first["auto_approved"] is False
assert first["maturity"] in p.MATURITY_TIERS, first
print("phase3 cognition OK", first["maturity"],
      first["critical_verdict"])
