"""Mahnoor FAIL fix round acceptance (2026-12-29):
mechanism tier needs real matched structure, analogy
promotion is derived/hedged never plain done, schema loop
broken, no source-noun leakage in compact/provenance,
payload cap real, extraction hypothetical guard, semantic
frame-share, epistemic + tradeoff fresh failures.
Fresh wordings throughout; no probe-task tuning."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import predict as p
import task_engine as te
from deep_mind import structured_tradeoff
from meaning import extract_relations
from mind import Mind
from store import Store


def _mech(mid, rels, ids=(21,), kind="lived", refs=()):
    return {"mechanism_id": mid, "entities": [],
            "relations": rels,
            "source_memory_ids": list(ids),
            "source_kind": kind,
            "provenance_refs": list(refs)}


def _frame(ents, needed, rels=(), kind="problem",
           phrases=None):
    return {"entities": ents,
            "goal": {"entities": [e["id"] for e in ents
                                  if e["role"] == "goal"],
                     "kind": kind},
            "needed_families": needed, "forbidden": [],
            "relations": list(rels),
            "phrases": phrases or {}}


# 1. slot-only match (matched_count=1, kind=slot) demotes
# to cue with named missing slot; organ-substitution
# tautology never headlines
src = _mech("orchard", [
    {"a": "netting", "rel": "prevents", "b": "hail"},
    {"a": "hail", "rel": "cause", "b": "bruising"}])
frame = _frame(
    [{"id": "growers", "role": "beneficiary"},
     {"id": "spoilage", "role": "goal"},
     {"id": "crates", "role": "resource"}],
    ["prevent"],
    phrases={"beneficiary": "orchard growers",
             "goal": "cut spoilage"})
r = p.analogical_headline([src], frame,
                          task_words=["growers",
                                      "spoilage"])
assert r["tier"] == "cue" and r["headline"] is None, r
assert r["matched_count"] == 1, r
assert r["matched"][0]["kind"] == "slot", r
assert "slot_only_match" in r["missing_slot"], r

# hub-pile source, still slot-only: cue
hub = _mech("hub", [
    {"a": "lantern", "rel": "prevents", "b": "collision"},
    {"a": "lantern", "rel": "has", "b": "glass"},
    {"a": "lantern", "rel": "near", "b": "dock"}])
r = p.analogical_headline([hub], frame,
                          task_words=["growers",
                                      "spoilage"])
assert r["tier"] != "mechanism" and not r["headline"], r

# connected matched system + distinct projection headlines,
# hedged, with provenance
tri = _mech("tri", [
    {"a": "sentinel", "rel": "prevents", "b": "intruder"},
    {"a": "intruder", "rel": "cause", "b": "alarm"},
    {"a": "sentinel", "rel": "cause", "b": "alarm"}])
connected = _frame(
    [{"id": "nurses", "role": "beneficiary"},
     {"id": "shortage", "role": "goal"},
     {"id": "ledger", "role": "resource"},
     {"id": "queue", "role": "object"}],
    ["prevent", "cause"],
    rels=[{"a": "ledger", "rel": "prevents",
           "b": "shortage"},
          {"a": "shortage", "rel": "cause", "b": "queue"}],
    phrases={"beneficiary": "clinic nurses",
             "goal": "cut shortage"})
r = p.analogical_headline([tri], connected,
                          task_words=["nurses", "ledger",
                                      "shortage",
                                      "queue"])
assert r["tier"] == "mechanism", r
assert r["headline"].startswith("Analogy hypothesis:"), r
assert r["relation_matched_count"] >= 2, r
assert r["confidence"] <= 0.58, r
assert r["source_kind"] == "lived", r
assert r["source_memory_ids"] == [21], r

# 2+4. compact: role-var mapping, no source nouns anywhere,
# source kind + ids retained, strings truncated
compact = te._compact_analogy(r)
blob = json.dumps(compact)
for noun in ("sentinel", "intruder", "alarm"):
    assert noun not in blob, blob
assert compact["source_kind"] == "lived", compact
assert compact["source_memory_ids"], compact
assert all(k.startswith("role_")
           for k in compact["mapping"]), compact
long_rec = dict(r)
long_rec["headline"] = "x" * 5000
long_rec["analogy_failure_points"] = ["y" * 5000]
long_rec["mapping"] = {"sentinel": "z" * 500}
c2 = te._compact_analogy(long_rec)
assert len(json.dumps(c2)) < 1200, len(json.dumps(c2))
assert "sentinel" not in json.dumps(c2), c2

# provenance-free source demotes even with structure
anon = _mech("anon", tri["relations"], ids=())
r = p.analogical_headline([anon], connected,
                          task_words=["nurses", "ledger"])
assert r["tier"] == "cue", r
assert "missing_provenance" in r["missing_slot"], r
# book source with refs may headline, kind distinguishable
book = _mech("book", tri["relations"], ids=(),
             kind="book", refs=["conceptnet:sentinel"])
r = p.analogical_headline([book], connected,
                          task_words=["nurses", "ledger"])
assert r["tier"] == "mechanism", r
assert r["source_kind"] == "book", r

# 3. schema alone never headlines; schema without evidence
# ids never re-enters the pool; stored schema needs ids
schema = _mech("schema", [
    {"a": "role_0", "rel": "prevent", "b": "role_1"},
    {"a": "role_1", "rel": "cause", "b": "role_2"},
    {"a": "role_0", "rel": "cause", "b": "role_2"}],
    ids=(31,), kind="schema")
r = p.analogical_headline([schema], connected,
                          task_words=["nurses", "ledger"])
assert r["tier"] == "cue" and r["headline"] is None, r
assert "schema_only" in r["missing_slot"], r

m = Mind(Store(tempfile.mktemp(suffix=".db")))
m.offline = True
m.store.save_reflection(
    claim_entities=["prevent", "cause"],
    claim_relations=[
        {"a": "role_0", "rel": "prevent", "b": "role_1",
         "source": "analogical_schema"},
        {"a": "role_1", "rel": "cause", "b": "role_2",
         "source": "analogical_schema"}],
    evidence_ids=[], confidence=0.6,
    derived_from="analogical_schema",
    scope_words=["prevent", "cause", "nurses"])
pool = te._analogy_sources(m, "task", ["nurses"], [],
                           connected)
assert all(s.get("source_kind") != "schema"
           for s in pool), pool
# with evidence ids it enters, labelled schema
m.store.save_reflection(
    claim_entities=["prevent", "cause"],
    claim_relations=[
        {"a": "role_0", "rel": "prevent", "b": "role_1",
         "source": "analogical_schema"},
        {"a": "role_1", "rel": "cause", "b": "role_2",
         "source": "analogical_schema"},
        {"a": "role_0", "rel": "cause", "b": "role_2",
         "source": "analogical_schema"}],
    evidence_ids=[31], confidence=0.5,
    derived_from="analogical_schema",
    scope_words=["prevent", "cause", "nurses"])
pool = te._analogy_sources(m, "task", ["nurses"], [],
                           connected)
schemas = [s for s in pool
           if s.get("source_kind") == "schema"]
assert schemas and schemas[0]["source_memory_ids"], pool

# 5. payload: deep-task fixture under the real cap, and
# analogy compact bounded with long strings (above)
m2 = Mind(Store(tempfile.mktemp(suffix=".db")))
m2.offline = True
m2.observe("Antibodies protect the body from pathogens "
           "because memory cells feed antibody "
           "production.", source="test")
res = te.think_task_fast(
    m2, "agent",
    "Design a way for clinic nurses to prevent medicine "
    "shortage without electricity.")
assert len(json.dumps(res)) < 15500, len(json.dumps(res))
assert res["analogy"]["tier"] in ("cue", "abstain",
                                  "mechanism"), res
assert res["status"] != "derived" or \
    res["new_idea"].startswith("Analogy hypothesis:"), res

# lived relation systems carry episode provenance ids
systems = m2.store.relation_systems(limit=8)
assert systems and any(s["memory_ids"] for s in systems), \
    systems

# 6. extraction: hypothetical/conditional/desired mint
# nothing; protects beneficiary is not a cause target;
# needs object stays in its clause; negation mints nothing
for text in (
        "Hypothetically, a roster prevents absence "
        "because clerks feed the roster.",
        "If the embankment prevents flooding, the "
        "village stays dry.",
        "We need a way that prevents absence without "
        "extra staff.",
        "Farmers want a system that stores rainwater.",
        "A barrier would prevent erosion here.",
        "Suppose a ledger prevents shortage."):
    assert extract_relations(text) == [], \
        (text, extract_relations(text))
rels = {(a, rel, b) for a, rel, b, _ in extract_relations(
    "The watchman protects the village from floods.")}
assert ("watchman", "prevents", "floods") in rels, rels
assert not any(rel == "cause" and b == "village"
               for _a, rel, b in rels), rels
rels = {(a, rel, b) for a, rel, b, _ in extract_relations(
    "The bridge needs repair because rust weakens "
    "steel.")}
assert ("bridge", "requires", "repair") in rels, rels
assert ("bridge", "requires", "rust") not in rels, rels
assert extract_relations(
    "Pumps do not prevent shortage.") == []
rels = {(a, rel, b) for a, rel, b, _ in extract_relations(
    "The pump requires electricity and the tank holds "
    "water.")}
assert ("pump", "requires", "electricity") in rels, rels

# hypotheses from simulated failures are labelled simulated
hyps = p.generate_hypotheses(
    sim_failures=[{"kind": "resource_shortfall"},
                  {"kind": "queue_overload"}])
assert hyps and all(h["simulated"] is True
                    for h in hyps), hyps

# 7. hypothesis content varies with structure, not nouns:
# structurally unlike gaps give unlike skeletons
def _skeleton(text, ents):
    out = text
    for e in sorted(ents, key=len, reverse=True):
        out = out.replace(e, "{E}")
    return out

gap_cases = [
    ({"entities": ["alpha", "beta"],
      "gap_type": "quantity_rate", "unknowns": [],
      "support_ids": [1, 2, 3],
      "components": {"uncertainty": 0.4}},
     ["alpha", "beta"]),
    ({"entities": ["gamma", "delta"],
      "gap_type": "coverage", "unknowns": [],
      "support_ids": [1, 2],
      "components": {"uncertainty": 0.4}},
     ["gamma", "delta"]),
    ({"entities": ["epsilon", "zeta"],
      "gap_type": "coverage",
      "unknowns": [{"slot": "cost_a"},
                   {"slot": "cost_b"}],
      "support_ids": [],
      "components": {"uncertainty": 0.4}},
     ["epsilon", "zeta"]),
    ({"entities": ["eta", "theta"],
      "gap_type": "timing",
      "unknowns": [{"slot": "inflow_rate"}],
      "support_ids": [],
      "components": {"uncertainty": 0.4}},
     ["eta", "theta"]),
]
skeletons = []
for gap, ents in gap_cases:
    hs = p.generate_hypotheses(gaps=[gap])
    mech_h = [h for h in hs
              if h["claim"]["kind"]
              == "mechanism_explains"][0]
    skeletons.append(_skeleton(mech_h["claim_text"], ents))
assert len(set(skeletons)) >= 3, skeletons
top = max(skeletons.count(s) for s in set(skeletons))
assert top / len(skeletons) <= 0.5, skeletons

# epistemic fresh failures: into-parse, teller not a
# false believer, everyone is not an agent
bf = te._belief_files(
    "Sara put the key on the mat. Tom moved the key "
    "into the drawer while Sara was away. Where will "
    "Sara look for the key?")
assert bf["focal"]["world_location"] == "drawer", bf
assert bf["focal"]["false_belief"] is True, bf
assert bf["focal"]["believed_location"] == "mat", bf
bf = te._belief_files(
    "Meena placed the letter onto the tray. Arun moved "
    "the letter into the cabinet while Meena was out. "
    "Where will Meena look for the letter?")
assert bf["focal"]["world_location"] == "cabinet", bf
assert bf["focal"]["false_belief"] is True, bf
ea = te._epistemic_access(
    "The water tank is actually empty. The guard told "
    "the residents that the water tank is full. Who "
    "holds a false belief?")
assert "residents" in ea["false_believers"], ea
assert "guard" not in ea["false_believers"], ea
assert "guard" in ea["unstated"], ea
ea = te._epistemic_access(
    "Kiran told Meena that the train leaves at six. "
    "Later the station announced to everyone that the "
    "train leaves at seven. Who knows when the train "
    "leaves?")
assert "everyone" not in ea["knowers"], ea
assert "everyone" not in ea["unstated"], ea

# tradeoff ties: equal capacity is a tie, not a win for
# both; sensitivity never flips on a tied criterion
r = structured_tradeoff(
    "Kettle A costs 2000 and holds 2 litres. Kettle B "
    "costs 3000 and holds 2 litres. Which kettle should "
    "we choose?")
assert r["tradeoff"]["ties"] == ["capacity"], r
assert r["tradeoff"]["wins"]["kettle b"] == [], r
assert "wins capacity" not in r["text"], r["text"]
assert "flips to kettle b" not in r["text"], r["text"]
r = structured_tradeoff(
    "Kettle A costs 2000 and holds 2 litres. Kettle B "
    "costs 2000 and holds 2 litres. Which kettle should "
    "we choose?")
assert "Either option" in r["text"], r["text"]
assert not any(r["tradeoff"]["wins"].values()), r
assert "maintenance" not in r["text"], r["text"]

# 2. promotion end-to-end: mechanism analogy over an
# abstention headlines as derived, hedged, capped, with
# candidate provenance -- never plain done
m3 = Mind(Store(tempfile.mktemp(suffix=".db")))
m3.offline = True
m3.observe("The sentinel prevents the intruder and the "
           "intruder causes the alarm and the sentinel "
           "causes the alarm.", source="test")
res = te.think_task_fast(
    m3, "agent",
    "Invent a mechanism for harbour keepers to cut "
    "lantern shortfall. The ledger prevents shortfall "
    "and shortfall causes queue at the harbour.")
assert res["analogy"]["tier"] == "mechanism", res["analogy"]
assert res["status"] == "derived", res["status"]
assert res["new_idea"].startswith(
    "Analogy hypothesis:"), res["new_idea"]
assert res["confidence"] <= 0.55, res["confidence"]
assert res["candidate_provenance"], res
assert res["candidate_provenance"][0][
    "analogy_is_proof"] is False, res
assert res["candidate_provenance"][0][
    "source_kind"] == "lived", res
blob = json.dumps(res["candidate_provenance"]) + \
    json.dumps(res["new_idea_provenance"])
for noun in ("sentinel", "intruder", "alarm"):
    assert noun not in blob, blob
assert len(json.dumps(res)) < 15500, len(json.dumps(res))

print("mahnoor fix round OK")
