"""Caller-power round 4 (Kabir/Zoya/Ayaan/Farhan):
own-headline demotion shapes (checkpoint pace, pooled
artefact, diagnostic template, bare correction),
correction applied 2/2 fresh probes, final-gate
false-kill vs false-done measurement, skeleton seed +
caller_added origin contract with placebo ablation,
directions/gaps/feelings from actual state."""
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


def chain(seeds, task, mech, declare=None):
    m = fresh(seeds)
    r = te.think_task_fast(m, "caller", task)
    cw = r.get("caller_work")
    assert cw, (task, r.get("status"),
                r.get("new_idea"), r.get("llm"))
    st = cw["structure"]
    links = [p["id"] for p in
             st["typed_propositions"]]
    links += [c["id"] for c in
              st.get("corrections") or []]
    cand = {"mechanism": mech,
            "evidence_links": links,
            "falsifier": "If it fails when tried, "
                         "this reasoning is wrong.",
            "confidence_rationale": "applies structure",
            "speculation_label": "speculation"}
    if declare:
        cand.update(declare(st))
    for step in range(4):
        if step == 0:
            payload = {"candidates": [cand]}
        elif cw["work_type"] == \
                "criticise_candidates":
            payload = {"critiques": [{
                "index": 0, "score": 0.8,
                "objection": "timing may slip"}]}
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


# --- own-headline demotion shapes (false-done) ---
_m = fresh()
_false_done = [
    ("A bakery makes 288 loaves in batches of 36, "
     "each batch takes 24 minutes, with a 15 minute "
     "cleaning stop. How long in total?",
     "Divide the 24 minutes into 6-minute "
     "checkpoints: at each one, compare what has "
     "actually moved against 9 loaves expected by "
     "then, and apply the correction decided in "
     "advance."),
    ("What is the cheapest way to buy at least 41 "
     "metres of ribbon?",
     "combine_pool: for+ of -> rupee [54 metre]. "
     "Computed: pooled_total=54 metre."),
    ("What does a river delta have in common with "
     "a family tree?",
     "River delta family could be supply side drop "
     "or demand side peak. Start with supply side "
     "drop."),
]
for _task, _head in _false_done:
    _r = te._own_headline_audit(
        _m, _task,
        {"status": "done", "confidence": 0.5,
         "new_idea": _head, "mind_says": _head,
         "candidates": []})
    assert _r["status"] == "low_confidence", (_head, _r)
# salad shapes still gated by final gate
for _head in (
        "The nurses move the shifts. The shifts move "
        "the nurses. The nurses move the ward.",
        "Move the tokens. Then move the cards. Then "
        "move the boxes. Then move the chairs."):
    _r = te._final_done_gate(
        _m, "how could a ward organise nurse shifts "
            "without a manager",
        {"status": "derived", "confidence": 0.5,
         "new_idea": _head, "mind_says": _head,
         "candidates": [_head],
         "new_idea_provenance": {"tier": "derived"}})
    assert _r["status"] == "low_confidence", _r

# --- correction applied: fresh probes 2/2 ---
res = chain(
    ["A notebook costs 60 rupees.",
     "correction: a notebook costs 45 rupees, "
     "not 60 rupees"],
    "How much money should a student keep aside "
    "for four notebooks, and why?",
    "The student should keep aside 180 rupees for "
    "four notebooks because each notebook costs 45 "
    "rupees, so four notebooks total 180 rupees.")
assert res["status"] == "derived", res
assert "180" in res["new_idea"]
res = chain(
    ["The morning assembly starts at eight thirty.",
     "correction: the morning assembly starts at "
     "eight fifteen, not eight thirty"],
    "The walk to school takes ten minutes. When "
    "should a student leave home for the morning "
    "assembly, and why?",
    "The student should leave home at eight five "
    "because the walk takes ten minutes and the "
    "morning assembly starts at eight fifteen, so "
    "leaving at eight five arrives on time.")
assert res["status"] == "derived", res
assert "eight five" in res["new_idea"]

# --- final-gate false-kill: coherent mechanisms ---
res = chain(
    [], "What does a beehive have in common with a "
        "small city, and why?",
    "A beehive and a small city both split work "
    "between specialists, because forager bees bring "
    "food while guard bees watch the entrance, so "
    "the colony keeps running without money or "
    "laws, and each bee follows local signals from "
    "neighbours the way city workers follow signs "
    "and schedules.")
assert res["status"] == "derived", res
res = chain(
    [], "Imagine rain falls only on fields whose "
        "farmers thanked the rain. What would "
        "change, and why?",
    "Farmers would thank the rain every morning "
    "because a thanked field receives rain while a "
    "silent field stays dry, so gratitude becomes a "
    "daily farming task, and a sick farmer's field "
    "could fail while a neighbour's thanked field "
    "grows.")
assert res["status"] == "derived", res

print("caller round4 part1 pass: false-done 3/3 "
      "demoted, salad 2/2 gated, correction 2/2, "
      "coherent mechanisms 2/2 promoted")
