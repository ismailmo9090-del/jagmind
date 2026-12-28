"""Semantic recall expansion (Stage 2, blueprint 4C/6).

Paraphrased cue sharing no content words with the stored
wording retrieves the episode through PPMI/graph neighbours,
labelled as expansion; paired control without the bridge
episodes that teach the neighbour structure does not retrieve
it. Direct verbatim recall still outranks expansion, and the
relevance/recency/importance components are exposed.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from store import Store
from mind import Mind

TARGET = "stall queue grows long during evening rush"
BRIDGE = [
    "counter line stretches far during evening rush",
    "stall queue blocks narrow lane near market",
    "counter line blocks narrow lane near market",
    "queue at the stall slows hungry customers",
    "line at the counter slows hungry customers",
]
QUERY = "line counter stretches"  # no content word in TARGET


def fresh():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return m


# --- with bridge episodes: paraphrase retrieves target ---
m = fresh()
m.observe(TARGET, source="test")
for t in BRIDGE:
    m.observe(t, source="test")
hits = m.store.recall(QUERY, limit=8)
texts = [h["text"] for h in hits]
assert TARGET in texts, texts
target_hit = hits[texts.index(TARGET)]
assert target_hit["matched_terms"] == [], target_hit
assert target_hit["expansion_matched_terms"], target_hit
comp = target_hit["score_parts"]["components"]
assert set(comp) == {"relevance", "recency", "importance"}, comp
assert comp["relevance"] > 0 and comp["recency"] > 0

# --- paired control: no bridge, paraphrase cannot retrieve ---
m2 = fresh()
m2.observe(TARGET, source="test")
m2.observe("ferry passengers wait on the dock in fog",
           source="test")
hits2 = m2.store.recall(QUERY, limit=8)
assert TARGET not in [h["text"] for h in hits2], hits2

# --- direct verbatim recall still wins over expansion ---
hits3 = m.store.recall("stall queue rush", limit=3)
assert hits3 and hits3[0]["text"] == TARGET, hits3
assert set(hits3[0]["matched_terms"]) >= {"stall", "queue"}

# --- expansion hits rank below direct hits for the same cue --
hits4 = m.store.recall(QUERY, limit=8)
direct_scores = [h["recall_score"] for h in hits4
                 if h["matched_terms"]]
exp_scores = [h["recall_score"] for h in hits4
              if not h["matched_terms"]
              and h["expansion_matched_terms"]]
assert direct_scores and exp_scores, hits4
assert min(direct_scores) > max(exp_scores), \
    (direct_scores, exp_scores)

print("semantic recall expansion OK",
      "target rank", texts.index(TARGET) + 1,
      "expansion", target_hit["expansion_matched_terms"])
