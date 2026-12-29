"""Seeded creative/transfer mechanism (Qazi blind classes;
fresh fixtures). Connected seeded systems project at the
derived tier, hedged; analogy slot-only stays cue."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te
from meaning import extract_relations


def fresh(seeds):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# extraction: affordance + copula property givens mint
# typed structure
rels = {(a, r, b) for a, r, b, _ in extract_relations(
    "bicycle inner tubes resist water")}
assert ("tubes", "prevents", "water") in rels, rels
rels = {(a, r, b) for a, r, b, _ in extract_relations(
    "glass jars are transparent")}
assert ("jars", "property", "transparent") in rels, rels

# source systems merge across seeded observations
m = fresh([
    "a lighthouse rotates its beam so every stretch of "
    "coast gets light in turn",
    "ships trust the lighthouse because the beam always "
    "returns on a predictable schedule"])
systems = m.store.relation_systems(limit=8)
assert systems and len(systems[0]["relations"]) >= 2, systems
assert len(systems[0]["memory_ids"]) == 2, systems

# transfer: seeded connected system projects, derived
r = te.think_task_fast(
    m, "t", "how should a single nurse on a night ward "
    "check on many patients, using the lighthouse "
    "principle?")
assert r["status"] == "derived", (r["status"], r["new_idea"])
# source nouns are evidence, not headline material
assert "lighthouse" not in r["new_idea"].lower()
assert "nurse" in r["new_idea"] or "patients" in r["new_idea"]
assert r["new_idea_provenance"].get("mapping")
assert r["confidence"] <= 0.5, r["confidence"]
assert r["new_idea_provenance"]["status_kind"] == \
    "seeded_composition"
assert len(json.dumps(r)) < 15500

# creative: seeded properties alone are attributes,
# not a mechanism -- honest F-abstention, no fragment
m = fresh([
    "old bicycle inner tubes are stretchy rubber rings "
    "that grip tightly",
    "bicycle inner tubes resist water and do not rot "
    "quickly"])
r = te.think_task_fast(
    m, "t", "invent a new use for old bicycle inner "
    "tubes in a vegetable garden")
assert r["status"] == "low_confidence", \
    (r["status"], r["new_idea"])
assert "transfer mapping failed F" in \
    r["low_confidence_reason"], r["low_confidence_reason"]
assert "leaning on" not in r["new_idea"]

# unseeded invent task: no composition from nothing
m = fresh([])
r = te.think_task_fast(
    m, "t", "invent a new use for old bicycle inner "
    "tubes in a vegetable garden")
assert r["status"] != "derived" or \
    r["new_idea_provenance"].get("status_kind") != \
    "seeded_composition", r["new_idea"]

# explicit target structure: analogy tier mechanism
m = fresh([
    "antibodies prevent pathogens from spreading because "
    "memory cells feed antibody production",
    "pathogens cause fever when they spread through "
    "the body"])
r = te.think_task_fast(
    m, "t", "design a way for clinic nurses to prevent "
    "medicine shortage without electricity, where "
    "shortage causes long queues")
assert r["analogy"]["tier"] == "mechanism", r["analogy"]
assert r["analogy"]["analogy_is_proof"] is False

print("seeded transfer/creative OK")
