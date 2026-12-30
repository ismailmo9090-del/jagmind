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

# --- skeleton seed + caller_added origin contract ---
_seeds = ["a locked cage opens with a member code "
          "and records who took each tool",
          "neighbours return tools to the cage and "
          "the cage weighs each return"]
_task = ("invent a new way for a small library to "
         "lend tools to neighbours without staff")
_m2 = fresh(_seeds)
_r = te.think_task_fast(_m2, "caller", _task)
assert _r.get("caller_work"), _r.get("llm")
_st = _r["caller_work"]["structure"]
_skel = _st["mechanism_skeleton"]
assert _skel["parts"], _skel
assert _skel["ledger"]["seed_hash"]
assert _skel["ledger"]["load_bearing_ids"], _skel
assert all(p["id"].startswith("seedpart:")
           for p in _skel["parts"])
# directions/gaps/feelings: no boilerplate echoes
_blob = json.dumps(_st)
for _bad in ("patient unchanged",
             "verification signal",
             "unresolved beside",
             "no relevant mechanism precedent"):
    assert _bad not in _blob, _bad
# direction principle is roles/relations, not the
# task clause echoed back
_dir_blob = json.dumps(_st["candidate_directions"])
assert "small library lend tools" not in _dir_blob
_fb = _st["feelings_bias"]
assert _fb["top_need"] is None or _fb["top_need"] == max(
    _fb["need_levels"], key=_fb["need_levels"].get)
assert "deficit" in _fb["why"]
_mech = ("Neighbours return tools to a locked cage "
         "because the cage weighs each return and "
         "records who took each tool, so the small "
         "library lends tools without staff while a "
         "member code opens the cage only for the "
         "neighbour who borrowed the tool.")
_decl = _skel["ledger"]["load_bearing_ids"]
_links = {p["id"]: p["text"] for p in
          _st["typed_propositions"]}
_links.update({p["id"]: p["text"]
               for p in _skel["parts"]})
_cand = {"mechanism": _mech,
         "evidence_links": list(_links)[:5],
         "falsifier": "If tools vanish while the "
                      "cage record looks complete, "
                      "this is wrong.",
         "confidence_rationale": "develops seed",
         "speculation_label": "speculation",
         "seed_parts_used": _decl,
         "caller_added": ["member code opens cage "
                          "only for borrower"]}
_sc = te._llm_score_candidates(
    _task, _st, _links, [_cand], caller=True)[0]
assert not _sc["gate_reasons"], _sc
_oa = _sc["origin_audit"]
assert _oa["classification"] == "seed-originated", _oa
assert len(_oa["load_bearing_developed"]) >= 2, _oa
assert _oa["seed_originated_proportion"] > 0.5, _oa
assert not _oa["undeclared_flag"], _oa
# undeclared caller content flagged + demoted
_undecl = dict(_cand)
_undecl.pop("seed_parts_used")
_undecl.pop("caller_added")
_sc2 = te._llm_score_candidates(
    _task, _st, _links, [_undecl], caller=True)[0]
assert _sc2["origin_audit"]["undeclared_flag"], _sc2
assert _sc2["score"] < _sc["score"], (_sc2, _sc)
# claiming an unissued seed part gates
_fake = dict(_cand)
_fake["seed_parts_used"] = ["seedpart:99"]
_sc3 = te._llm_score_candidates(
    _task, _st, _links, [_fake], caller=True)[0]
assert any("unissued seed" in g
           for g in _sc3["gate_reasons"]), _sc3
# Mahnoor round-4 origin audit (1): a token
# caller_added declaration must not suppress the
# undeclared flag -- only content the declared
# text actually covers is credited, and the flag
# judges the ratio that remains. The honest
# declaration above covers enough (ratio <= 0.55,
# unflagged); a one-word or unrelated declaration
# leaves the ratio high and is flagged + demoted.
assert _oa["developed_ratio"] >= 0.5, _oa
assert _oa["seed_minimum_met"], _oa
assert te._caller_passing([_sc]), _sc
for _token_text in ("borrower",
                    "purple elephant dances quietly"):
    _token = dict(_cand,
                  caller_added=[_token_text])
    _sct = te._llm_score_candidates(
        _task, _st, _links, [_token],
        caller=True)[0]
    assert _sct["origin_audit"][
        "undeclared_ratio"] > 0.55, _sct
    assert _sct["origin_audit"][
        "undeclared_flag"], _sct
    assert _sct["score"] < _sc["score"], (_sct, _sc)
# Mahnoor round-4 origin audit (2): role-shuffled
# mechanism develops only 1/3 load-bearing seed
# parts. It must not classify seed-originated,
# and claiming all seed parts while below the
# minimum (min(2,total) developed, ratio >= 0.5)
# gates -- no promotion on a false seed claim.
# An honest partial claim (only the developed
# part declared) may still promote, labelled
# seed-developed-insufficient. Honest 2/3 above
# still classifies seed-originated and passes.
_shuffled_mech = (
    "Neighbours return tools to a locked cage "
    "because each return weighs the cage and "
    "records who took each tool, so the small "
    "library lends tools without staff while a "
    "member code opens the cage only for the "
    "neighbour who borrowed the tool.")
_shuf = dict(_cand, mechanism=_shuffled_mech)
_scs = te._llm_score_candidates(
    _task, _st, _links, [_shuf], caller=True)[0]
_oas = _scs["origin_audit"]
assert len(_oas["load_bearing_developed"]) == 1, _oas
assert _oas["load_bearing_total"] == 3, _oas
assert _oas["developed_ratio"] < 0.5, _oas
assert not _oas["seed_minimum_met"], _oas
assert _oas["classification"] == \
    "seed-developed-insufficient", _oas
assert any("below minimum" in g
           for g in _scs["gate_reasons"]), _scs
assert not te._caller_passing([_scs]), _scs
_partial = dict(
    _shuf,
    seed_parts_used=_oas["load_bearing_developed"])
_scp = te._llm_score_candidates(
    _task, _st, _links, [_partial], caller=True)[0]
assert _scp["origin_audit"]["classification"] == \
    "seed-developed-insufficient", _scp
assert not _scp["gate_reasons"], _scp
assert te._caller_passing([_scp]), _scp
print("origin audit fix: token declaration "
      "flagged 2/2, shuffled 1/3 gated + not "
      "seed-originated, honest partial promotes "
      "insufficient, honest 2/3 seed-originated")
# placebo ablation: seed removed/shuffled degrades
_ab = te._seed_ablation(_task, _st, _links, [_cand])
assert _ab["load_bearing"], _ab
assert _ab["full"]["developed_load_bearing"] > \
    _ab["seed_removed"]["developed_load_bearing"]
assert _ab["full"]["developed_load_bearing"] > \
    _ab["seed_shuffled"]["developed_load_bearing"]
assert _ab["full"]["passing"] > \
    _ab["seed_removed"]["passing"]
print("ablation:", json.dumps(_ab))
# full chain with declaration promotes, origin kept
res = chain(
    _seeds, _task, _mech,
    declare=lambda st: {
        "seed_parts_used": st["mechanism_skeleton"]
            ["ledger"]["load_bearing_ids"],
        "caller_added": ["member code opens cage "
                         "only for borrower"]})
assert res["status"] == "derived", res
_oa2 = (res.get("new_idea_provenance") or {}).get(
    "origin_audit") or {}
assert _oa2.get("classification") == \
    "seed-originated", _oa2
# unseeded: skeleton from roles/wall, honest origin
_r = te.think_task_fast(
    fresh(), "caller",
    "invent a new way for a hostel to share one "
    "washing machine among sixty students without "
    "a booking app")
_st2 = _r["caller_work"]["structure"]
assert _st2["mechanism_skeleton"]["parts"], _st2
assert _st2["curiosity_gaps"], _st2
assert "unknown_mechanism_role" in json.dumps(
    _st2["curiosity_gaps"]) or \
    "unknown_substitute" in json.dumps(
        _st2["curiosity_gaps"])
assert len(json.dumps(_r)) <= 15500

print("caller round4 pass: skeleton seed, origin "
      "audit, ablation load-bearing, de-boilerplate")
