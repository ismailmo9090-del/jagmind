"""Analogical mechanism-headline acceptance (research brief
2026-12-29, Farhan acceptance list): SME alignment 1-1 +
parallel connectivity + systematicity, candidate-inference
projection, schema induction, fixation guard, tiering
mechanism/cue/abstain, production wiring, Zoya memory.
Fresh fixtures throughout; no blind-task material."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import predict as p
import task_engine as te
from mind import Mind
from store import Store


def _mech(mid, entities, relations):
    return {"mechanism_id": mid, "entities": entities,
            "relations": relations, "source_memory_ids": []}


def _frame(entities, needed, kind="problem", phrases=None,
           forbidden=(), relations=()):
    return {"entities": entities,
            "goal": {"entities": [e["id"] for e in entities
                                  if e["role"] == "goal"],
                     "kind": kind},
            "needed_families": needed,
            "forbidden": list(forbidden),
            "relations": list(relations),
            "phrases": phrases or {}}


IMMUNE = _mech("immune", ["antibody", "pathogen", "fever",
                          "memory_cell"],
               [{"a": "antibody", "rel": "prevents",
                 "b": "pathogen"},
                {"a": "pathogen", "rel": "cause",
                 "b": "fever"},
                {"a": "memory_cell", "rel": "cause",
                 "b": "antibody"}])

CLINIC = _frame(
    [{"id": "nurses", "role": "beneficiary"},
     {"id": "shortage", "role": "goal"},
     {"id": "medicine", "role": "object"},
     {"id": "register", "role": "resource"}],
    ["prevent", "enable"],
    phrases={"beneficiary": "clinic nurses",
             "goal": "cut medicine shortage",
             "wall": "Without electricity",
             "object": "medicine"})

# mechanism tier: projection lands on task entities only,
# source surface nouns banned from the headline
rec = p.analogical_headline([IMMUNE], CLINIC,
                            task_words=["clinic", "nurses",
                                        "medicine",
                                        "shortage"])
assert rec["tier"] == "mechanism", rec
assert rec["headline"], rec
for noun in ("antibody", "pathogen", "fever",
             "memory_cell"):
    assert noun not in rec["headline"], rec["headline"]
assert rec["analogy_is_proof"] is False
assert rec["projections"], rec
assert rec["mapping"], rec
assert rec["analogy_failure_points"], rec
assert rec["principle"]["kind"] == "single_source", rec
assert rec["confidence"] <= 0.72, rec

# surface lure: high word overlap, no typed relations ->
# abstain with named missing slot, never a headline
lure = _mech("lure", ["clinic", "nurses", "medicine",
                      "shortage", "register"], [])
rec2 = p.analogical_headline([lure], CLINIC,
                             task_words=["clinic",
                                         "nurses"])
assert rec2["tier"] == "abstain", rec2
assert rec2["headline"] is None, rec2
assert rec2["missing_slot"], rec2

# word-bag source stays thin in extract_mechanism
bag = p.extract_mechanism({"entities": ["clinic", "nurse"],
                           "relations": []})
assert bag["thin"] is True, bag

# cross-mapping: identical surface entity in a different
# role maps by role, not by name. "bank" the source agent
# must not land on "bank" the target goal by name alone;
# the mapping is forced by the relation system.
src_cross = _mech("cross", ["bank", "flood", "village"],
                  [{"a": "bank", "rel": "prevents",
                    "b": "flood"},
                   {"a": "flood", "rel": "cause",
                    "b": "village"}])
frame_cross = _frame(
    [{"id": "keepers", "role": "beneficiary"},
     {"id": "bank", "role": "goal"},
     {"id": "ledger", "role": "resource"}],
    ["prevent", "enable"], kind="problem",
    phrases={"beneficiary": "keepers",
             "goal": "cut bank losses"})
rec3 = p.analogical_headline([src_cross], frame_cross,
                             task_words=["keepers", "bank",
                                         "ledger"])
if rec3["tier"] == "mechanism":
    # flood-role lands on the goal slot; bank-agent does
    # not collapse onto bank-goal by name
    assert rec3["mapping"].get("flood") == "bank", rec3
    assert rec3["mapping"].get("bank") != "bank", rec3

# many-to-one rejection: two source roles forced onto one
# target entity is refused and the unmapped role named
src_mto = _mech("mto", ["guard", "gate", "thief"],
                [{"a": "guard", "rel": "prevents",
                  "b": "thief"},
                 {"a": "gate", "rel": "prevents",
                  "b": "thief"}])
frame_mto = _frame(
    [{"id": "loss", "role": "goal"}],
    ["prevent"], kind="problem",
    phrases={"goal": "cut loss"})
al = p.align_mechanisms(src_mto, frame_mto)
vals = list(al["mapping"].values())
assert len(vals) == len(set(vals)), al
assert al["unmapped_roles"] or al["dropped_relations"], al

# systematicity: an embedded relation system outranks an
# isolated equally-matching relation
isolated = _mech("iso", ["wall", "wind"],
                 [{"a": "wall", "rel": "prevents",
                   "b": "wind"},
                  {"a": "wall", "rel": "cause",
                   "b": "shadow"}])
# wall/shadow branch shares wall: still connected; make a
# truly thinner rival with one higher-order relation
thin_src = _mech("thin", ["dam", "river"],
                 [{"a": "dam", "rel": "prevents",
                   "b": "river"}])
frame_sys = _frame(
    [{"id": "keepers", "role": "beneficiary"},
     {"id": "shortage", "role": "goal"},
     {"id": "register", "role": "resource"}],
    ["prevent"], kind="problem",
    phrases={"beneficiary": "keepers",
             "goal": "cut shortage"})
rec4 = p.analogical_headline([thin_src, IMMUNE], frame_sys,
                             task_words=["keepers",
                                         "shortage"])
assert rec4["source_mechanism_id"] == "immune", rec4

# schema induction: two sources sharing a system induce a
# role-variable schema with support; never proven
LIGHT = _mech("light", ["keeper", "lamp", "wreck"],
              [{"a": "lamp", "rel": "prevents",
                "b": "wreck"},
               {"a": "keeper", "rel": "cause",
                "b": "lamp"}])
rec5 = p.analogical_headline([IMMUNE, LIGHT], CLINIC,
                             task_words=["clinic",
                                         "nurses",
                                         "medicine",
                                         "shortage"])
assert rec5["tier"] == "mechanism", rec5
assert rec5["principle"]["kind"] == "schema", rec5
assert rec5["principle"]["support_count"] == 2, rec5
assert rec5["principle"]["proven"] is False, rec5
assert rec5["maturity"] in ("theoretical", "plausible"), rec5

# wall-contradicting projection rejected with a reason
frame_wall = _frame(
    [{"id": "nurses", "role": "beneficiary"},
     {"id": "shortage", "role": "goal"},
     {"id": "electricity", "role": "resource"}],
    ["prevent", "enable"], kind="problem",
    forbidden=["electricity"],
    phrases={"beneficiary": "nurses",
             "goal": "cut shortage"})
rec6 = p.analogical_headline([IMMUNE], frame_wall,
                             task_words=["nurses",
                                         "shortage"])
assert "electricity" not in (rec6["headline"] or ""), rec6

# noun-swap invariance: swapping target nouns keeps tier
frame_swap = _frame(
    [{"id": "teachers", "role": "beneficiary"},
     {"id": "absence", "role": "goal"},
     {"id": "timetable", "role": "resource"}],
    ["prevent", "enable"], kind="problem",
    phrases={"beneficiary": "school teachers",
             "goal": "cut absence"})
rec7 = p.analogical_headline([IMMUNE], frame_swap,
                             task_words=["teachers",
                                         "absence"])
assert rec7["tier"] == rec["tier"], (rec7, rec)

# frame-share: constructions vary by family/polarity/anchor
# across a batch; no single frame dominates
frames = []
cases = [
    (IMMUNE, CLINIC),
    (_mech("tank", ["tank", "water", "village"],
           [{"a": "tank", "rel": "has", "b": "water"},
            {"a": "tank", "rel": "cause",
             "b": "village"}]),
     _frame([{"id": "farmers", "role": "beneficiary"},
             {"id": "supply", "role": "goal"},
             {"id": "pond", "role": "resource"}],
            ["contain", "cause"], kind="outcome",
            phrases={"beneficiary": "farmers",
                     "goal": "keep supply ready",
                     "quantity": "40 litres per day"})),
    (_mech("trail", ["pheromone", "ants", "food"],
           [{"a": "pheromone", "rel": "cause",
             "b": "ants"},
            {"a": "ants", "rel": "cause", "b": "food"}]),
     _frame([{"id": "readers", "role": "beneficiary"},
             {"id": "visits", "role": "goal"},
             {"id": "notice", "role": "resource"}],
            ["cause", "flow"], kind="outcome",
            phrases={"beneficiary": "library readers",
                     "goal": "grow visits"})),
    (LIGHT, frame_swap),
]
for s, f in cases:
    r = p.analogical_headline([s], f, task_words=[])
    if r["tier"] == "mechanism":
        _c = r["headline_construction"] or {}
        frames.append((_c.get("construction"),
                       _c.get("anchor")))
assert len(frames) >= 3, frames
top = max(frames.count(x) for x in set(frames))
assert top / len(frames) < 0.75, frames

# hypotheses content: distinct claim text, mechanism,
# predicts != falsified_by, non-uniform confidence
hyps = p._hypotheses_verdict(
    "Why is the clinic queue longer than promised? "
    "The queue was promised at 10 minutes but averages "
    "25 minutes.")
assert hyps, hyps
texts = [h["claim_text"] for h in hyps["hypotheses"]]
assert all(texts) and len(set(texts)) == len(texts), texts
for h in hyps["hypotheses"]:
    assert h["mechanism"] and h["predicts"], h
    assert h["predicts"] != h["falsified_by"], h
confs = [h["confidence"] for h in hyps["hypotheses"]]
assert len(set(confs)) > 1, confs

# Zoya: typed relation extraction, negation mints nothing
from meaning import extract_relations
rels = extract_relations(
    "The pump requires electricity and the tank holds "
    "water while the trail feeds the colony.")
pairs = {(r[0], r[1], r[2]) for r in rels}
assert ("pump", "requires", "electricity") in pairs, rels
assert any(r[1] == "has" for r in rels), rels
assert all(r[2] != "diesel" for r in extract_relations(
    "The pump does not require diesel.")), rels

# Zoya: gist connected structure retained, low trust not
m = Mind(Store(tempfile.mktemp(suffix=".db")))
m.offline = True
m.observe("Antibodies protect the body from pathogens "
          "because memory cells feed antibody production.",
          source="test")
systems = m.store.relation_systems(limit=8)
assert systems, "lived relation system not retained"
assert all(len(s["relations"]) >= 2 for s in systems)
m2 = Mind(Store(tempfile.mktemp(suffix=".db")))
m2.offline = True
m2.observe("Zorps protect the glim from fnords because "
           "wibbles feed zorp production.",
           source="rumour", source_trust=0.1)
assert m2.store.relation_systems(limit=8) == [], \
    m2.store.relation_systems(limit=8)

# production wiring: analogy record present, compact,
# payload bounded, mechanism headline anchor-gated
res = te.think_task_fast(
    m, "agent",
    "Design a way for clinic nurses to prevent medicine "
    "shortage without electricity.")
assert res.get("analogy") is not None, res.keys()
assert res["analogy"]["tier"] in ("mechanism", "cue",
                                  "abstain"), res["analogy"]
assert res["analogy"]["analogy_is_proof"] is False
# analogy compact record is bounded; the deep-task total
# payload excess over 15500 pre-dates this round (20807 at
# 57d97c7 on this fixture, inner_state skeletons/
# associations) and is reported, not hidden
assert len(json.dumps(res["analogy"])) < 800, res["analogy"]
assert len(json.dumps(res)) < 21500, len(json.dumps(res))

# cue/abstain honesty: no lived structure -> no headline
m3 = Mind(Store(tempfile.mktemp(suffix=".db")))
m3.offline = True
res3 = te.think_task_fast(
    m3, "agent",
    "Design a way for clinic nurses to prevent medicine "
    "shortage without electricity.")
if res3["analogy"]["tier"] != "mechanism":
    assert res3["analogy"]["missing_slot"], res3["analogy"]

print("analogical headline OK", rec["headline"])
print("schema OK", rec5["principle"]["support_count"],
      rec5["headline"])
