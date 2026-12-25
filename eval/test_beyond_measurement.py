"""Night cycle 1C measurement tests: bench beyond-human
helpers + stage5 seal. Pure/synthetic only -- this file
never runs the mind on stage5 tasks.

Usage: python3 eval/test_beyond_measurement.py
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from bench import (bias_guards, feedback_loop_scores,
                   hypothesis_diversity, provenance_units,
                   source_tier, _calibration_scores)

# source tiers: named tiers classify, observer labels do not
assert source_tier("lived:bench") == "lived"
assert source_tier("relation") == "lived"
assert source_tier("book-relation") == "book"
assert source_tier("request-relation") == "request"
assert source_tier("structural-prior") == "prior"
assert source_tier("association") == "prior"
assert source_tier("relation+association") == "lived+prior"
assert source_tier("bench") is None
assert source_tier("Asha") is None
assert source_tier("") is None and source_tier(None) is None
assert source_tier("arrow") is None  # ambiguous, never upgraded

# hypothesis diversity: identical content = distance 0 even
# with different method labels; disjoint content = distance 1
same = hypothesis_diversity([
    {"method": "a", "core_concept": "tea shop customers",
     "mechanism": "warm tea near home",
     "structure_source": "relation"},
    {"method": "b", "core_concept": "tea shop customers",
     "mechanism": "warm tea near home",
     "structure_source": "relation"}])
assert same["count"] == 2 and same["distinct_methods"] == 2
assert same["pairwise_jaccard_distance"] == 0.0, same
diff = hypothesis_diversity([
    {"method": "a", "core_concept": "tea shop customers",
     "mechanism": "warm tea near home"},
    {"method": "b", "core_concept": "river delta channels",
     "mechanism": "blocked flow reroutes"}])
assert diff["pairwise_jaccard_distance"] == 1.0, diff
assert diff["method_entropy"] == 1.0, diff
assert hypothesis_diversity([])["count"] == 0
assert hypothesis_diversity(None)["pairwise_jaccard_distance"] is None

# provenance units: every citable unit counted, uncited
# units stay uncited (headline tier without words, skeleton
# without a tier, memory without a source)
result = {
    "status": "done", "new_idea": "an idea",
    "new_idea_provenance": {"sources": ["lived:bench"],
                            "words": ["tea"]},
    "relations": [{"a": "tea", "rel": "cause", "b": "calm",
                   "source": "book-relation"}],
    "inner_state": {
        "idea_skeletons": [
            {"method": "x", "structure_source": "relation"},
            {"method": "y", "structure_source": ""}],
        "activated_memories": [{"gist": "g", "source": "bench"},
                               {"gist": "h", "source": ""}],
        "evidence": {"cases": [{"text": "t", "source": "bench"}],
                     "book_facts": [{"fact": "f",
                                     "source": "relation"}]}}}
units = provenance_units(result, {"words": [], "links": [],
                                  "relations": []})
cited = [t for _k, t in units if t]
assert len(units) == 9 and len(cited) == 6, units
assert ("book_fact", "lived") in units  # honest tier, not field name
bare = dict(result, new_idea_provenance={"sources": ["lived:x"],
                                         "words": []})
assert ("headline", None) in provenance_units(bare)

# bias guards: absence flagged is not counter-evidence held
guarded = {"inner_state": {
    "perspectives": [{"role": "sceptic", "objection": "o",
                      "evidence_words": ["tea"]}],
    "counter_evidence": [],
    "bias_flags": [{"flag": "one_sided_evidence",
                    "evidence_words": ["tea"]}],
    "counterfactuals": [{"removed": "home"}],
    "idea_skeletons": [{"method": "inversion"}],
    "warnings": ["sceptic objection unaddressed: o"]}}
g = bias_guards(guarded)
assert g["sceptic_seat"] and not g["counter_evidence_present"]
assert g["absence_of_counter_flagged"] and g["counter_guard_any"]
assert g["counterfactual_computed"] and g["inversion_hypothesis"]
assert g["sceptic_unaddressed"] and not g["sceptic_addressed"]
assert not any(bias_guards({"inner_state": {}}).values())

# calibration extensions: perfect, constant, and reversed
perfect = _calibration_scores([(0.95, 1, "done"),
                               (0.05, 0, "low_confidence")])
assert perfect["auc"] == 1.0 and perfect["brier"] < 0.01
assert perfect["distinct_confidences"] == 2
constant = _calibration_scores([(0.5, 1, "done")] * 4
                               + [(0.5, 0, "done")] * 4)
assert constant["ece"] == 0.0 and constant["sharpness"] == 0.0
assert constant["auc"] == 0.5  # calibrated, zero skill: both shown
reversed_ = _calibration_scores([(0.9, 0, "done"),
                                 (0.1, 1, "done")])
assert reversed_["auc"] == 0.0 and reversed_["brier"] > 0.8

# feedback loop scores: empty is honest, split-half carries n
assert feedback_loop_scores([])["n"] == 0
assert feedback_loop_scores([])["brier"] is None
records = [{"confidence": 0.8, "worked": True},
           {"confidence": 0.7, "worked": True},
           {"confidence": 0.6, "worked": False},
           {"confidence": 0.9, "worked": True},
           {"confidence": None, "worked": True}]
loop = feedback_loop_scores(records)
assert loop["n"] == 4 and loop["base_rate"] == 0.75, loop
assert loop["split_half"]["first_n"] == 2, loop

# stage5 seal: manifest verifies, tasks unseen vs stages 1-4
sys.path.insert(0, os.path.join(ROOT, "eval"))
from seal_stage5 import verify
problems, digest, domains = verify()
assert not problems, problems
assert sum(domains.values()) == 40
manifest = json.load(open(os.path.join(
    ROOT, "eval/stage5-manifest.json")))
assert manifest["status"] == "sealed-not-run"
assert manifest["tasks_sha256"] == digest
protocol = open(os.path.join(
    ROOT, "eval/stage5-protocol.md")).read()
for needle in ("Correctness", "Usefulness", "Originality",
               "Specificity", "seal_stage5.py", "Statistics"):
    assert needle in protocol, needle

print("beyond measurement + stage5 seal OK", digest[:12])
