"""Episodic memory round (loop 99, round 4).

Recall must behave like episodic retrieval, not substring search:
a diagnostic cue (one that points to few episodes) outweighs
common cues; a cue that was encoded with the episode outweighs
one merely present in its text; near-identical lure episodes are
separated by their distinguishing details and flagged when the
cue cannot separate them; a partial cue completes the whole
episode with its source preserved; a substring of a longer word
is not a memory.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from store import Store


def fresh():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    return Store(path)


# 1. Cue diagnosticity: two common cues lose to one cue that
#    points at a single episode.
s = fresh()
for i in range(20):
    s.save_episode("sensed", "market stalls crowds noise vendor%d" % i,
                   ["market", "stalls", "crowds", "noise"])
s.save_episode("sensed", "lantern harbor quiet boats",
               ["lantern", "harbor", "quiet", "boats"])
hits = s.recall("market stalls lantern", limit=5)
assert hits and "lantern" in hits[0]["text"], hits
assert hits[0]["score_parts"]["cue_diagnosticity"] > \
    hits[1]["score_parts"]["cue_diagnosticity"], hits
print("diagnosticity OK", hits[0]["recall_score"],
      hits[1]["recall_score"])

# 2. Encoding specificity: the episode that encoded the cue with
#    the trace beats a newer episode whose text merely contains
#    the word outside its encoded words.
s = fresh()
s.save_episode("lived", "zebra grazes beside acacia shade",
               ["zebra", "grazes", "acacia", "shade"])
s.save_episode("sensed", "a poster mentions zebra in passing",
               ["poster", "mentions", "passing"])
hits = s.recall("zebra", limit=5)
assert hits and hits[0]["source"] == "lived", hits
assert hits[0]["score_parts"]["encoded_terms"] == ["zebra"]
assert hits[1]["score_parts"]["text_only_terms"] == ["zebra"]
print("encoding specificity OK", [h["recall_score"] for h in hits])

# 3. Pattern separation / lure discrimination: two near-identical
#    episodes from different sources. A distinguishing cue picks
#    the right one and names the distinguishing term; a shared
#    cue alone is flagged as lure-prone instead of confident.
s = fresh()
s.save_episode("harbor-watch",
               "red lantern hangs above harbor gate at dusk",
               ["red", "lantern", "hangs", "harbor", "gate", "dusk"])
s.save_episode("market-watch",
               "blue lantern hangs above market gate at dusk",
               ["blue", "lantern", "hangs", "market", "gate", "dusk"])
hits = s.recall("blue lantern gate", limit=5)
assert hits and hits[0]["source"] == "market-watch", hits
sp = hits[0]["score_parts"]
assert "blue" in sp["distinguishing_terms"], sp
assert sp["lure_risk"] == "low", sp
hits = s.recall("lantern gate dusk", limit=5)
assert hits and hits[0]["score_parts"]["lure_risk"] == "high", hits
assert hits[0]["score_parts"]["lure_similarity"] >= 0.5, hits
print("lure separation OK", sp["distinguishing_terms"],
      hits[0]["score_parts"]["lure_similarity"])

# 4. Pattern completion: a partial cue reinstates the rest of
#    the episode, with its source kept attached.
s = fresh()
s.save_episode("field-notes",
               "kelp thrives in cold brine pools beside harbor stones",
               ["kelp", "thrives", "cold", "brine", "pools",
                "harbor", "stones"])
hits = s.recall("brine", limit=3)
assert hits and hits[0]["source"] == "field-notes", hits
completed = hits[0]["score_parts"]["completed_words"]
assert "kelp" in completed and "brine" not in completed, completed
print("pattern completion OK", completed)

# 5. A substring is not a cue: "cat" must not recall "category".
s = fresh()
s.save_episode("sensed", "category theory lecture notes",
               ["category", "theory", "lecture", "notes"])
assert s.recall("cat", limit=3) == []
print("substring rejection OK")

print("episodic memory ALL OK")
