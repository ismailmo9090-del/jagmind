"""Template false-done monitor (fresh shapes):
endpoint anchoring, distinctive coverage, tail frames,
per-route Beta reliability, confidence discrimination."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


m = fresh()
base = {"status": "done", "confidence": 0.55,
        "candidates": [], "candidate_ranking": []}

# generic gathering template on a distinctive task:
# setting named, distinctive matter unaddressed
r = te._final_done_gate(
    m, "imagine a town where each person's mood shows "
    "as a colour above their head; describe a "
    "shopkeeper's good and bad day", {
        **base, "new_idea": "host one fixed hour at "
        "the town where shopkeepers can bring their "
        "shopkeeper questions"})
# blind5 own-promotion bar: generic template with
# no causal relation demotes to abstention with the
# headline kept as a cue, not a derived mechanism
assert r["status"] == "low_confidence", r
assert r["candidates"], r
assert r["confidence"] <= 0.4

# composer tail frame demotes even with anchors present
r = te._final_done_gate(
    m, "how can neighbours notice an elderly man is "
    "well each morning without a phone?", {
        **base, "new_idea": "neighbours notice a "
        "missing signal; neighbours noticing is "
        "the sign"})
assert r["status"] == "low_confidence", r
assert r["candidates"], r

# mechanism clause with foreign endpoints demotes
r = te._final_done_gate(
    m, "how should one nurse check many patients in "
    "a ward at night?", {
        **base, "new_idea": "a keeper checks each lamp "
        "in rotation so no lamp is neglected; at one "
        "nurse, for patients, is the scale beside "
        "mechanism"})
assert r["status"] == "derived", r

# anchored mechanism passes done, monitor logged,
# confidence discriminates by coverage
r = te._final_done_gate(
    m, "how can students remember homework announced "
    "at the last minute?", {
        **base, "new_idea": "writing homework on the "
        "board at the start helps students remember "
        "homework because students copy it calmly "
        "before the last minute rush"})
assert r["status"] == "done", r
prov = r["new_idea_provenance"]
assert prov["monitor"]["endpoint_anchored"] is True
assert prov["confidence_route"] == "composed"
assert prov["confidence_calibration"] == \
    "uncalibrated_small_n"
strong_conf = r["confidence"]

r2 = te._final_done_gate(
    m, "how can students remember homework announced "
    "at the last minute in a noisy corridor?", {
        **base, "new_idea": "students remember "
        "homework when the teacher announces it "
        "before the last minute"})
assert r2["status"] == "done", r2
assert r2["confidence"] <= strong_conf, (r2, strong_conf)

# per-route Beta reliability from judged report-back:
# a route with many failures caps confidence below cap
m2 = fresh()
for i in range(24):
    m2.store.save_feedback_record(
        "test", "thought", worked=(i < 4),
        provenance_id=None, confidence=0.55,
        features={"route": "composed"}, result="")
rel = m2.store.route_reliability("composed")
assert rel["n"] == 24 and rel["calibrated"] is True
assert rel["beta_mean"] < 0.25, rel
r = te._final_done_gate(
    m2, "how can students remember homework announced "
    "at the last minute?", {
        **base, "new_idea": "writing homework on the "
        "board at the start helps students remember "
        "homework because students copy it calmly "
        "before the last minute rush"})
assert r["confidence"] <= rel["beta_mean"], r
assert r["new_idea_provenance"][
    "confidence_calibration"] == "beta_route"

print("false-done monitor round OK")
