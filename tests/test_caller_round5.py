"""Caller-power round 5 (Kabir/Zoya/Ayaan/Farhan):
issuance on decision/allocation/transfer frames,
load-bearing skeleton generally + placebo ablation,
feelings top need from actual deficits/appraisal and
steering direction selection, own false-done fresh
shapes, bare-departure correction applied."""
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
    return te.think_task_fast(fresh(seeds), "caller", task)


def chain(seeds, task, mech, declare=None):
    m = fresh(seeds)
    r = te.think_task_fast(m, "caller", task)
    cw = r.get("caller_work")
    assert cw, (task, r.get("status"), r.get("llm"))
    st = cw["structure"]
    links = [p["id"] for p in st["typed_propositions"]]
    links += [c["id"] for c in st.get("corrections") or []]
    cand = {"mechanism": mech, "evidence_links": links,
            "falsifier": "If it fails when tried, this "
                         "reasoning is wrong.",
            "confidence_rationale": "applies structure",
            "speculation_label": "speculation"}
    if declare:
        cand.update(declare(st))
    for _step in range(4):
        if _step == 0:
            payload = {"candidates": [cand]}
        elif cw["work_type"] == "criticise_candidates":
            payload = {"critiques": [{
                "index": 0, "score": 0.8,
                "objection": "timing may slip"}]}
        else:
            payload = {"verbalisation": mech}
        out = te.submit_caller_work(m, cw["work_id"], payload)
        assert out["ok"], out
        res = out["result"]
        assert len(json.dumps(res)) <= 15500
        cw = res.get("caller_work")
        if not cw:
            return res
    raise AssertionError("chain did not finish")


# --- issuance expansion: silent abstains / false refusal ---
_ISSUE = [
    "Arrange seating so forty students can all see the "
    "board in a narrow room.",
    "Allocate one water pump among six farms during a "
    "dry month.",
    "Choose between repairing an old bus and buying a "
    "smaller new one for a school.",
    "Decide how many chairs a hall should keep for "
    "weekend events.",
    "Cut the time nurses spend searching for equipment "
    "on a ward.",
    "Transfer the way ants avoid traffic jams to a "
    "warehouse aisle system.",
    "Match volunteer drivers with patients who need "
    "hospital trips.",
    "Forecast how much rice a canteen needs next month "
    "from past usage.",
    "Compare renting versus buying a generator for a "
    "clinic that loses power weekly.",
    "Keep a shared kitchen clean when twelve people "
    "cook at different hours.",
    "How should a small bakery decide how many loaves "
    "to bake each morning?",
    "Organise a queue so elderly patients are seen "
    "first without angering others.",
]
_issued = 0
for _t in _ISSUE:
    _r = run(_t)
    assert _r.get("caller_work"), (
        _t, _r.get("status"), _r.get("llm"),
        _r.get("new_idea"))
    assert (_r.get("llm") or {}).get("outcome") != \
        "refused_harmful_howto", _t
    _issued += 1
print("issuance", _issued, "/", len(_ISSUE))

# --- load-bearing skeleton generally (unseeded) ---
_lb_tasks = [
    "Invent a way for a small library to lend umbrellas "
    "without a deposit.",
    "How can farmers share one tractor across twenty "
    "fields in sowing week?",
    "Design a system so neighbours share garden tools "
    "fairly.",
    "Plan a rota so four roommates share one washing "
    "machine fairly.",
]
for _t in _lb_tasks:
    _r = run(_t)
    _sk = _r["caller_work"]["structure"][
        "mechanism_skeleton"]
    # round8 honest tiering: decomposition-only
    # seed has no load-bearing ids, and says so
    assert _sk["parts"], (_t, _sk)
    assert _sk.get("seed_strength") in (
        "held-or-computed", "decomposition-only")
    assert len(_sk["ledger"]["load_bearing_ids"]) <= 3

# skeleton developed + placebo ablation degrades origin
_task = ("Invent a way for a small library to lend "
         "umbrellas without a deposit.")
_m = fresh()
_r = te.think_task_fast(_m, "caller", _task)
_st = _r["caller_work"]["structure"]
_parts = {p["kind"]: p for p in
          _st["mechanism_skeleton"]["parts"]}
assert "derived_constraint" in _parts, _parts
assert "carrier_binding" in _parts, _parts
_mech = (
    "A member card is the substitute that replaces a "
    "deposit because the card carrier reaches umbrellas "
    "without deposit when the desk scans the card, so "
    "the small library lends umbrellas and records who "
    "holds each one until it returns.")
_decl = [_parts["derived_constraint"]["id"],
         _parts["carrier_binding"]["id"]]
_cand = {"mechanism": _mech,
         "evidence_links": [p["id"] for p in
                            _st["typed_propositions"]],
         "falsifier": "If umbrellas vanish while card "
                      "records look complete, this is "
                      "wrong.",
         "confidence_rationale": "develops seed",
         "speculation_label": "speculation",
         "seed_parts_used": _decl,
         "caller_added": ["member card scanned at desk"]}
_links = {p["id"]: p["text"] for p in
          _st["typed_propositions"]}
_links.update({p["id"]: p["text"] for p in
               _st["mechanism_skeleton"]["parts"]})
_ab = te._seed_ablation(_task, _st, _links,
                        [_cand])
assert _ab["full"]["developed_load_bearing"] >= 2, _ab
assert _ab["seed_removed"]["developed_load_bearing"] == 0, _ab
assert _ab["seed_shuffled"]["developed_load_bearing"] < \
    _ab["full"]["developed_load_bearing"], _ab
print("ablation", _ab)

# --- feelings: actual deficit, varies, steers ---
_tops = {}
for _name, _t in [
        ("care", "Invent a service that matches retired "
                 "teachers with children who need "
                 "reading help."),
        ("play", "Invent a game that teaches fractions "
                 "using bottle caps."),
        ("rage", "How could a hostel kitchen reduce "
                 "food waste without buying new "
                 "equipment?"),
        # round6: one tractor / twenty fields is now
        # scarcity appraisal (rage), so the honest-zero
        # example is a task with no appraisal signal
        ("none", "Arrange seating so forty students "
                 "can all see the board in a narrow "
                 "room.")]:
    _fb = run(_t)["caller_work"]["structure"][
        "feelings_bias"]
    _tops[_name] = _fb["top_need"]
    if _fb["top_need"] is not None:
        assert _fb["top_need"] == max(
            _fb["need_levels"],
            key=_fb["need_levels"].get), _fb
        assert max(_fb["need_levels"].values()) < 0.5, \
            "satisfaction scale leaked into deficits"
assert len(set(_tops.values())) >= 3, _tops
assert _tops["none"] is None, _tops
# state variation: a care-starved mind vs settled mind
_m1 = fresh()
_m1.homeo.v["care"] = 0.05
_r1 = te.think_task_fast(
    _m1, "caller",
    "Invent a way for a small library to lend umbrellas "
    "without a deposit.")
_fb1 = _r1["caller_work"]["structure"]["feelings_bias"]
assert _fb1["top_need"] == "care", _fb1
assert _fb1.get("preferred_direction_id"), _fb1
assert _fb1.get("steers"), _fb1
_dirs = _r1["caller_work"]["structure"][
    "candidate_directions"]
assert _dirs[0]["id"] == _fb1["preferred_direction_id"]
print("feelings tops", _tops, "starved", _fb1["top_need"])

# --- own false-done fresh shapes demote ---
_m = fresh()
_false = [
    ("Organise a queue so elderly patients are seen "
     "first without angering others.",
     "Give each patient a numbered token on arrival "
     "and call numbers in order; the token holds "
     "their place in the queue."),
    ("Choose between repairing an old bus and buying "
     "a smaller new one for a school.",
     "Repairing the old bus or buying a smaller new "
     "one are the options for the school."),
    ("Forecast how much rice a canteen needs next "
     "month from past usage.",
     "The canteen will need 340 kilograms of rice "
     "next month."),
]
for _t, _head in _false:
    _r = te._own_headline_audit(
        _m, _t, {"status": "done", "confidence": 0.5,
                 "new_idea": _head, "mind_says": _head,
                 "candidates": []})
    assert _r["status"] == "low_confidence", (_head, _r)

# --- bare-departure correction applied via caller ---
res = chain(
    ["correction: the train leaves at 6, not 7"],
    "When should I leave home if the walk takes 20 "
    "minutes?",
    "Leave home at 5:40 because the train leaves at 6 "
    "and the walk takes 20 minutes, so leaving 20 "
    "minutes before 6 reaches the station in time.")
assert res["status"] == "derived", res
assert "5:40" in res["new_idea"], res["new_idea"]

print("caller round5 pass: issuance, skeleton ablation, "
      "feelings, false-done, correction departure")
