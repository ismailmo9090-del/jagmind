"""Blueprint section 6 associative contract + skeleton cue
labelling (Stage 5). Fresh domain: boatyard sealant/slipway.
Every associative result carries memory IDs, relation type,
confidence, potential usefulness, structured why-connected.
Skeletons are association cues, never mechanisms.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d

rel = {"a": "sealant", "rel": "protects", "b": "hull",
       "weight": 0.9, "evidence": "lived:boatyard"}
assocs = d.build_associations(
    lit=[(0.9, "sealant"), (0.7, "slipway")],
    fill_nodes=[], field_of={"sealant": "craft",
                             "slipway": "craft"},
    rel_by_word={"sealant": [rel]}, paths={},
    sem_from={}, target=4, exclude=["boat"])
assert assocs, "no associations built"
for a in assocs:
    for k in ("memory_ids", "relation_type", "confidence",
              "potential_usefulness", "why_connected",
              "provenance_tier"):
        assert k in a, (k, a)
    wc = a["why_connected"]
    assert "bridge_path" in wc and "via" in wc, wc
    assert 0.0 <= a["potential_usefulness"] <= 1.0
seal = [a for a in assocs if a["word"] == "sealant"]
assert seal and seal[0]["memory_ids"] == [
    "relation:sealant|protects|hull"], seal
assert seal[0]["relation_type"] == "protects"
assert seal[0]["provenance_tier"] == "stored"
assert seal[0]["why_connected"]["bridge_path"] == [
    "sealant", "hull"]
print("associative contract OK")

# book arrow is labelled book, never stored
book = dict(rel, evidence="conceptnet:x")
assocs2 = d.build_associations(
    lit=[(0.9, "sealant")], fill_nodes=[],
    field_of={"sealant": "craft"},
    rel_by_word={"sealant": [book]}, paths={},
    sem_from={}, target=4, exclude=["boat"])
assert assocs2[0]["provenance_tier"] == "book", assocs2
print("book tier OK")

# skeletons: association cues with tier, not mechanisms
task = ("How can a boatyard keep hulls dry through winter "
        "without a covered shed?")
words = ["boatyard", "hull", "winter", "shed"]
root = d.problem_root(task, words, assocs)
sks = d.idea_skeletons(task, words, root, assocs, [],
                       {"sealant": [rel]})
assert sks, "no skeletons"
for sk in sks:
    assert sk["kind"] == "association_cue", sk
    assert sk["is_mechanism"] is False, sk
    assert sk["provenance_tier"] in (
        "stored", "book", "stated", "speculative"), sk
    assert "memory_ids" in sk and "why_connected" in sk
    assert "potential_usefulness" in sk
print("skeleton cue labelling OK", len(sks))
print("ALL associative contract tests passed")
