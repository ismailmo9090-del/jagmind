"""Night cycle 4B: sleep consolidation, forgetting, prediction.

Proofs:
- before sleep, useful and junk recall score alike; after
  selective sleep the corroborated material is retrievable,
  the request junk has faded (provenance kept, not quoted),
  and no arbitrary REM pair was welded;
- retrievability follows exp(-age/stability), gist decays
  slower than verbatim, weak edges fade (flagged, revivable)
  and runaway weights renormalise;
- reconsolidation gain is an inverted-U over prediction
  error, and observe()'s learning rate is precision-weighted:
  expected repetition teaches little, grounded surprise most,
  low-precision noise opens curiosity instead of welding.
"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from store import Store
from mind import Mind
from generation import episode_gist

NOW = time.time()
DAY = 86400.0


def build():
    s = Store(tempfile.mktemp(suffix=".db"))
    def ep(src, text, age_days, w=0.8):
        ws = text.split()
        for x in ws:
            s.add_node(x, "general")
        for a, b in zip(ws, ws[1:]):
            s.link(a, b, w)
        s.save_episode(src, text, ws)
        s.db.execute(
            "UPDATE episodes SET ts=? WHERE id="
            "(SELECT MAX(id) FROM episodes)",
            (NOW - age_days * DAY,))
        s.db.commit()
    for t in ("rain fills reservoir water supply village",
              "reservoir water helps village farmers crops",
              "rain water reservoir prevents village drought"):
        ep("agent", t, 20)
    ep("agent-task",
       "farmer musician trumpet banana purple kettle", 20)
    ep("agent", "zebra kettle banana trumpet purple musician", 20)
    return s


s = build()
before_u = s.recall("reservoir water village", now=NOW)[0]
before_j = s.recall("kettle banana trumpet", now=NOW)[0]
print("before sleep recall useful/junk",
      before_u["recall_score"], before_j["recall_score"])
# cue diagnosticity / lure separation (episodic round) may
# separate these slightly; utility must not, before sleep
assert abs(before_u["recall_score"]
           - before_j["recall_score"]) < 0.03

# ten nights: sleep needs pressure (wake time between
# consolidations), an instant repeat is refractory
for _night in range(10):
    r = s.consolidate(30, now=NOW + _night * DAY)
after_u = s.recall("reservoir water village", now=NOW)[0]
junk_hits = s.recall("kettle banana trumpet", now=NOW)
after_j = junk_hits[0]
print("after 10 sleeps recall useful/junk",
      after_u["recall_score"], after_j["recall_score"],
      "gist", after_u["score_parts"]["gist_words"],
      "utility", after_u["score_parts"]["utility"])
# threshold lowered from 1.8 in the episodic round: the junk
# cue is genuinely rarer (more diagnostic) and its lure faded,
# both of which raise its recall score for episodic reasons
# unrelated to sleep utility; sleep must still separate them
# clearly and reverse the before-sleep ordering
assert after_u["recall_score"] > 1.4 * after_j["recall_score"]
assert after_u["recall_score"] > before_u["recall_score"]
assert {"reservoir", "water", "village"} <= set(
    after_u["score_parts"]["gist_words"])
# request junk faded out of recall; provenance row survives
assert all(h["source"] != "agent-task" for h in junk_hits)
faded = [h for h in s.recall("kettle banana trumpet", now=NOW,
                             include_faded=True) if h["faded"]]
assert faded and faded[0]["source"] == "agent-task"
assert faded[0]["text"]  # kept, not deleted
# faded verbatim is never quoted as remembered material
assert episode_gist(faded[0]) == ""
assert episode_gist(after_u) != ""
# no arbitrary REM weld (old dream linked rain--zebra)
assert s.edge_weight("rain", "zebra") is None
assert s.edge_weight("fills", "kettle") is None
# useful link beat equal-weight junk link; nothing ran away
wu = s.edge_weight("fills", "reservoir")["weight"]
wj = s.edge_weight("kettle", "banana")["weight"]
print("edge fills-reservoir vs kettle-banana", wu, wj)
assert wu > wj
for _night in range(40):
    s.consolidate(30, now=NOW + (10 + _night) * DAY)
assert s.edge_weight("reservoir", "water")["weight"] < 8.5
assert s.edge_weight("kettle", "banana")["weight"] < wj

# decay curves: exp(-age/stability), gist slower than verbatim
row = {"ts": NOW, "last_access": None, "stability": 12.0,
       "replays": 0}
curve = [round(Store.retrievability(row, NOW + d * DAY), 4)
         for d in (0, 7, 30, 90)]
junk_row = dict(row, stability=3.5)
junk_curve = [round(Store.retrievability(
    junk_row, NOW + d * DAY), 4) for d in (0, 7, 30, 90)]
gist_curve = [round(Store.retrievability(
    row, NOW + d * DAY, gist=True), 4) for d in (0, 7, 30, 90)]
print("decay useful S=12", curve)
print("decay junk   S=3.5", junk_curve)
print("decay gist   S=36", gist_curve)
assert curve[0] == 1.0 and curve[1] > curve[2] > curve[3]
assert junk_curve[2] < 0.01 < curve[2]
assert gist_curve[3] > curve[3]

# weak edge fades: flagged, out of neighbours, provenance
# kept, and relearning revives it
s.add_node("quill", "general"); s.add_node("anvil", "general")
s.link("quill", "anvil", 0.1)
for _night in range(30):
    s.consolidate(30, now=NOW + (50 + _night) * DAY)
assert s.edge_weight("quill", "anvil") is None
assert all(n["name"] != "anvil"
           for n in s.neighbours("quill", 10))
row = s.db.execute(
    "SELECT faded, previous_evidence FROM edges "
    "WHERE a='quill' AND b='anvil'").fetchone()
assert row["faded"] == 1 and "faded in sleep" in (
    row["previous_evidence"] or "")
s.link("quill", "anvil", 0.5)
assert s.edge_weight("quill", "anvil")["weight"] > 0.4
print("weak edge faded with provenance, revived by relearning")

# renormalisation: a runaway 96.0 link comes back to scale
s.link("reservoir", "water", 93.0)
for _night in range(12):
    s.consolidate(30, now=NOW + (80 + _night) * DAY)
w = s.edge_weight("reservoir", "water")["weight"]
print("renormalised reservoir-water", round(w, 3))
assert w < 9.0

# reconsolidation: inverted-U over prediction error
eid = after_u["id"]
# ninety nights saturated stability at the 365 cap; reset
# to a known value so reconsolidation gain is measurable
s.db.execute("UPDATE episodes SET stability=30 WHERE id=?",
             (eid,))
s.db.commit()
base = s.db.execute("SELECT stability FROM episodes WHERE id=?",
                    (eid,)).fetchone()["stability"]
r0 = s.reconsolidate(eid, 0.0, now=NOW)
r1 = s.reconsolidate(eid, 1.0, now=NOW)
rm = s.reconsolidate(eid, 0.5, now=NOW)
print("reconsolidation gains pe0/pe1/pe.5",
      r0["gain"], r1["gain"], rm["gain"],
      "stability", round(base, 2), "->", rm["stability_after"])
assert r0["gain"] == 0.0 and r1["gain"] == 0.0
assert rm["gain"] == 1.0
assert rm["stability_after"] > base

# prediction-error learning rate, precision-weighted
m = Mind(Store(tempfile.mktemp(suffix=".db")))
m.offline = True
r_new = m.observe("rain fills reservoir water supply village",
                  source="agent")
m.observe("reservoir water helps village farmers crops",
          source="agent")
r_rep = m.observe("rain fills reservoir water supply village",
                  source="agent")
r_junk = m.observe(
    "farmer musician trumpet banana purple kettle zebra",
    source="agent-task")
print("learning rates new/repeat/junk",
      r_new["learning_rate"], r_rep["learning_rate"],
      r_junk["learning_rate"],
      "junk precision", r_junk["precision"])
assert r_rep["learning_rate"] < 0.2 < r_new["learning_rate"]
assert r_junk["learning_rate"] < r_new["learning_rate"] / 2
assert r_junk["curiosity_open"]["words"]
# honest faded recall at the mind surface
for _ in range(3):
    m.dream(now=NOW + 120 * DAY)
ans = m.recall("kettle banana trumpet zebra")
print("faded recall answer:", ans["answer"][:90])
assert ans["found"] is False
assert ans.get("faded") or "No episode" in ans["answer"]
if ans.get("faded"):
    assert "no longer retrievable" in ans["answer"]
    assert "kettle" not in ans["answer"].split("carried")[0]

print("night4 sleep/forgetting/prediction OK")
