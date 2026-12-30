"""Caller-power round 3 (Kabir/Zoya/Ayaan): structure
richness with JagMind-seeded directions, correction
applied reasoning without final-gate false-kill,
enumerated numeric optimum selection, gerund-subject
salad artefact, payload cap preserved."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
for _k in [k for k in list(os.environ)
           if k.startswith("JAGMIND_LLM")]:
    del os.environ[_k]
import task_engine as te
from mind import Mind
from store import Store


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


def run(task, seeds=()):
    return te.think_task_fast(
        fresh(seeds), "caller", task)


def chain(seeds, task, mech):
    m = fresh(seeds)
    r = te.think_task_fast(m, "caller", task)
    cw = r.get("caller_work")
    assert cw, (task, r.get("llm"))
    links = [p["id"] for p in
             cw["structure"]["typed_propositions"]]
    links += [c["id"] for c in
              cw["structure"].get("corrections")
              or []]
    cand = {"mechanism": mech,
            "evidence_links": links,
            "falsifier": "If the plan fails when "
                         "tried, this reasoning "
                         "is wrong.",
            "confidence_rationale": "applies "
                                    "structure",
            "speculation_label": "speculation"}
    for step in range(4):
        if step == 0:
            payload = {"candidates": [cand]}
        elif cw["work_type"] == \
                "criticise_candidates":
            payload = {"critiques": [{
                "index": 0,
                "objection": "timing may slip",
                "severity": "low"}]}
        else:
            payload = {"verbalisation": mech}
        out = te.submit_caller_work(
            m, cw["work_id"], payload)
        assert out["ok"], out
        res = out["result"]
        assert len(json.dumps(res)) <= 15500
        cw = res.get("caller_work")
        if not cw:
            return res
    raise AssertionError("chain did not finish")


# --- structure richness, unseeded: honest graph ---
r = run("invent a new way for a small library to "
        "lend tools to neighbours without staff")
assert r.get("caller_work"), r.get("llm")
st = r["caller_work"]["structure"]
m = st["structure_metrics"]
assert m["typed_propositions"] >= 3, m
assert m["candidate_directions"] >= 1, m
assert m["directions_by_origin"][
    "jagmind-task-structure"] >= 1, m
assert m["curiosity_gaps"] >= 2, m
assert m["derived_constraints"] >= 1, m
assert st["mechanism_precedents"] == []
assert "no relevant mechanism precedent" in \
    st["graph_note"]
fb = st["feelings_bias"]
# round5: top_need is the actual largest deficit or
# None when no need presses -- never a constant label
assert fb["direction_bias"]
assert fb["top_need"] is None or fb["top_need"] == max(
    fb["need_levels"], key=fb["need_levels"].get)
assert fb["why"] and fb["attaches_to"]
d0 = st["candidate_directions"][0]
assert d0["principle_chain"] and d0["slots"]
assert d0["failure_points"]
assert any(s.get("unbound") for s in d0["slots"])
assert len(json.dumps(r)) <= 15500

# --- structure richness, seeded: precedent + chain ---
r = run(
    "invent a new way for a small library to lend "
    "tools to neighbours without staff",
    ["a locked cage opens with a member code and "
     "records who took each tool",
     "neighbours return tools to the cage and the "
     "cage weighs each return"])
st = r["caller_work"]["structure"]
m = st["structure_metrics"]
assert m["mechanism_precedents"] >= 1, m
assert m["memory_propositions"] >= 2, m
assert m["association_chains"] >= 1, m
assert m["association_steps"] >= 2, m
assert m["directions_by_origin"][
    "jagmind-precedent"] >= 1, m
prec = st["mechanism_precedents"][0]
assert prec["relation_steps"], prec
assert prec["provenance_tier"]
chain0 = st["association_chains"][0]
assert chain0["hops"] >= 2 and chain0["steps"]
assert len(json.dumps(r)) <= 15500

# --- numeric optimum: derivation + selection gate ---
task = ("A shop sells pencil boxes of 4 for 90 "
        "rupees and boxes of 7 for 140 rupees. "
        "What is the cheapest way to buy at least "
        "38 pencils?")
opt = te._numeric_optimum(
    task,
    "buying six boxes of 7 gives forty-two "
    "pencils for 840 rupees")
assert opt["optimum"]["cost"] == 790.0, opt
assert opt["claim_optimal"] is False, opt
opt = te._numeric_optimum(
    task,
    "buying five boxes of 7 and one box of 4 "
    "reaches thirty-nine pencils for 790 rupees")
assert opt["claim_optimal"] is True, opt
r = run(task)
st = r["caller_work"]["structure"]
assert st["numeric_derivation"]["optimum"][
    "cost"] == 790.0, st.get("numeric_derivation")
# non-optimal caller candidate gates out
scored = te._llm_score_candidates(
    task, st,
    {p["id"]: p["text"] for p in
     st["typed_propositions"]},
    [{"mechanism":
      "Buying six boxes of 7 from the shop gives "
      "forty-two pencils for 840 rupees, so the "
      "pencils needed are covered because every "
      "box holds seven pencils.",
      "evidence_links": [
          st["typed_propositions"][0]["id"]],
      "falsifier": "If a cheaper mix reaches "
                   "thirty-eight pencils, this "
                   "is wrong.",
      "confidence_rationale": "box arithmetic",
      "speculation_label": "speculation"}],
    caller=True)
assert any("non-optimal" in g for g in
           scored[0]["gate_reasons"]), scored
# own headline non-optimum demotes, optimum stands
_m = fresh()
_r = te._own_headline_audit(
    _m, task,
    {"status": "done", "confidence": 0.5,
     "new_idea": "The cheapest way is buying six "
                 "boxes of 7 for 840 rupees.",
     "mind_says": "", "candidates": []})
assert _r["status"] == "low_confidence", _r
_r = te._own_headline_audit(
    _m, task,
    {"status": "done", "confidence": 0.5,
     "new_idea": "Buying five boxes of 7 and one "
                 "box of 4 gives thirty-nine "
                 "pencils for 790 rupees, the "
                 "cheapest way to reach at least "
                 "thirty-eight pencils because most "
                 "pencils come from the cheaper "
                 "box.",
     "mind_says": "", "candidates": []})
assert _r["status"] == "done", _r
# most-within-budget objective
opt = te._numeric_optimum(
    "A store sells bags of 3 apples for 50 rupees "
    "and bags of 5 apples for 70 rupees. What is "
    "the most apples you can buy within 200 "
    "rupees?",
    "buying two bags of 5 and one bag of 3 gives "
    "thirteen apples for 190 rupees")
assert opt["optimum"]["items"] == 13, opt
assert opt["claim_optimal"] is True, opt

# --- correction applied: value-faithful stands ---
res = chain(
    ["A bus ticket to the next town costs 80 "
     "rupees.",
     "correction: a bus ticket to the next town "
     "costs 65 rupees, not 80 rupees"],
    "How much money should a student keep aside "
    "for a bus trip to the next town and back, "
    "and why?",
    "The student should keep aside 130 rupees "
    "for the bus trip there and back because "
    "each ticket costs 65 rupees, so two "
    "tickets total 130 rupees.")
assert res["status"] == "derived", res
assert "130" in res["new_idea"], res["new_idea"]
# stale value never leads: stale candidate gates
res = chain(
    ["The school library opens at nine in the "
     "morning.",
     "correction: the school library opens at "
     "eight in the morning, not nine"],
    "how should students plan morning reading to "
    "use the school library before classes",
    "Students should reach the school library "
    "at eight in the morning when it opens, so "
    "they get reading time before classes "
    "because the library now opens at eight, "
    "not nine.")
assert res["status"] == "derived", res
# gerund-subject clause is not salad
res = chain(
    ["The water pump runs for two hours every "
     "morning.",
     "correction: the water pump runs for forty "
     "minutes every morning, not two hours"],
    "How should a farmer plan morning irrigation "
    "if the water pump is the only source?",
    "The farmer should water the thirstiest "
    "beds first during the forty minutes the "
    "pump runs each morning, because forty "
    "minutes is too short for every bed, so "
    "rotating beds across mornings keeps each "
    "bed watered.")
assert res["status"] == "derived", res

# --- correction structure carries values ---
r = run(
    "How much money should a student keep aside "
    "for a bus trip to the next town and back, "
    "and why?",
    ["A bus ticket to the next town costs 80 "
     "rupees.",
     "correction: a bus ticket to the next town "
     "costs 65 rupees, not 80 rupees"])
corr = r["caller_work"]["structure"][
    "corrections"][0]
assert corr["citable_values"] == [65.0], corr
assert corr["banned_values"] == [80.0], corr
assert corr["applied_form"]

print("caller structure round3 tests pass: "
      "richness, precedent chain, optimum, "
      "correction applied x3, payload cap")
