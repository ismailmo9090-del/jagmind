"""Decision-making round (loop 99, round 16).

Bounded evidence accumulation (Ratcliff 1978; Churchland
et al. 2008; Hanks et al. 2014 urgency/collapsing bound),
loss-asymmetric error pricing (lambda=1.5; Walasek et al.
2024 meta-analytic 1.31, Brown et al. 2024 ~1.96, not
2.25), regret/fictive learning from the stored runner-up
(Camille et al. 2004; Lohrenz et al. 2007), anticipated
regret on costly near-ties, directed exploration bonus
(Wilson et al. 2014). Each probe pair flips behaviour on
the manipulated variable only.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
from task_engine import _metacognitive_monitor

def fresh():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    m.observe("people talk and trust grows with care",
              source="test")
    m.observe("rain helps crops grow in fields", source="test")
    return m

def cand(chain, coh, ground, score, method="recall", ep=None):
    c = {"chain": chain, "coherence": coh,
         "groundedness": ground, "field_coherence": 1.0,
         "method": method, "score": score, "_bid": score,
         "repeat_similarity": 0.0, "_rival_score": 0.0}
    if ep: c["episode"] = {"text": ep}
    return c

m = fresh()
EP = "people talk and trust grows with care"
# 1. runaway margin commits at wave 1 (no second wave);
#    coin-flip slate with same leader does not cross.
run = m._metacognitive_control([
    cand(["people","trust","care"], .45, .2, .95, ep=EP),
    cand(["rain","crops"], .45, .2, .40, method="walk")],
    accumulator={}, stakes=0.0)
flip = m._metacognitive_control([
    cand(["people","trust","care"], .45, .2, .95, ep=EP),
    cand(["rain","crops"], .45, .2, .93, method="walk")],
    accumulator={}, stakes=0.0)
print("runaway", run["strategy"], run["decision"])
print("coinflip", flip["strategy"], flip["decision"])
assert run["decision"]["committed"] and \
    run["decision"]["committed_at_wave"] == 1, run
assert run["strategy"] == "proceed", run
assert not flip["decision"]["committed"], flip
assert flip["strategy"] == "search_more", flip

# accumulation across waves: same leader twice crosses
# where once did not; a leader flip leaks the accumulator.
acc = {}
w1 = m._metacognitive_control([
    cand(["people","trust","care"], .45, .2, .95, ep=EP),
    cand(["rain","crops"], .45, .2, .80, method="walk")],
    accumulator=acc, stakes=0.0)
w2 = m._metacognitive_control([
    cand(["people","trust","care"], .45, .2, .95, ep=EP),
    cand(["rain","crops"], .45, .2, .80, method="walk")],
    accumulator=acc, stakes=0.0)
print("waves", w1["decision"], w2["decision"])
assert w2["decision"]["evidence"] > \
    w1["decision"]["evidence"], (w1, w2)
assert w2["decision"]["wave"] == 2
acc2 = {"leader": ("walk", ("rain","crops")),
        "evidence": 0.5, "wave": 1}
flipped = m._metacognitive_control([
    cand(["people","trust","care"], .45, .2, .95, ep=EP),
    cand(["rain","crops"], .45, .2, .80, method="walk")],
    accumulator=acc2, stakes=0.0)
assert flipped["decision"]["evidence"] < \
    0.5 + flipped["decision"]["drift"], flipped

# 2/3. stakes raise the bound, urgency collapses it.
base = [cand(["people","trust","care"], .45, .2, .95, ep=EP),
        cand(["rain","crops"], .45, .2, .80, method="walk")]
lo = m._metacognitive_control(
    [dict(c) for c in base], accumulator={}, stakes=0.0)
hi = m._metacognitive_control(
    [dict(c) for c in base], accumulator={}, stakes=1.0)
urg = m._metacognitive_control(
    [dict(c) for c in base], accumulator={}, stakes=0.0,
    urgency=1.0)
print("bounds", lo["decision"]["bound"],
      hi["decision"]["bound"], urg["decision"]["bound"])
assert hi["decision"]["bound"] > lo["decision"]["bound"]
assert urg["decision"]["bound"] < lo["decision"]["bound"]

# anticipated regret: sure but near-tie under high stakes
# buys one more sample; same slate low stakes proceeds.
tie = [cand(["people","trust","care"], .95, .95, .90, ep=EP),
       cand(["rain","crops","fields"], .95, .95, .88,
            method="walk")]
tie_hi = m._metacognitive_control(
    [dict(c) for c in tie], accumulator={}, stakes=1.0)
tie_lo = m._metacognitive_control(
    [dict(c) for c in tie], accumulator={}, stakes=0.0)
print("tie", tie_hi["strategy"], tie_lo["strategy"])
assert tie_lo["strategy"] == "proceed", tie_lo
assert tie_hi["strategy"] == "search_more", tie_hi

# 4. task-path stakes pricing: same signals, high stakes
# abstains sooner; neutral commits no later than before.
BASE = dict(status="done", named=True, hypothesis=True,
            evidence=1.8, relevant=["shop","market"],
            irrelevant=["morning","village","food","waste"],
            grounded_ev=0.0, book=0.0, sceptic=False,
            known_ratio=1.0, constraint_terms=["generator"],
            addressed_terms=[], margin=0.1,
            calibration_summary={}, caution=0.0)
neutral = _metacognitive_monitor(**BASE, stakes=0.0)
costly = _metacognitive_monitor(**BASE, stakes=1.0)
print("stakes", neutral["abstain_at"], costly["abstain_at"],
      costly["decision_stakes"], costly["loss_ratio"])
assert costly["abstain_at"] < neutral["abstain_at"]
assert neutral["abstain_at"] >= 0.62  # no timidity shift
assert costly["control"] == "abstain", costly

# 5. loss aversion + regret: success then failure on the
# same links nets negative; failure with a near runner-up
# credits it, runaway runner-up and success do not.
def feedback_case(margin, worked):
    mm = fresh()
    mm.store.link("alpha", "beta", 1.0)
    mm.store.link("gamma", "delta", 1.0)
    pid = mm.store.save_provenance(
        "t", "task", "recall:alpha", ["alpha","beta"],
        [["alpha","beta"]], [], confidence=0.6,
        features={"runner_up": {
            "kind": "skeleton:bisociation", "score": 0.5,
            "margin": margin, "words": ["gamma","delta"]}})
    before = mm.store.edge_weight("alpha", "beta")["weight"]
    r = mm.feedback("alpha beta", worked,
                    provenance_id=pid, agent="t")
    return mm, before, r

mm, b, r = feedback_case(0.05, True)
gain = mm.store.edge_weight("alpha","beta")["weight"] - b
mm2, b2, r2 = feedback_case(0.05, False)
loss = b2 - mm2.store.edge_weight("alpha","beta")["weight"]
print("gain/loss", gain, loss, r2["regret"])
assert loss > gain > 0, (gain, loss)  # lambda > 1
assert r["regret"] is None, r
assert r2["regret"] and \
    r2["regret"]["runner_up"] == "skeleton:bisociation", r2
assert mm2.method_stats().get("bisociation", {}) \
    .get("tried", 0) >= 1, mm2.method_stats()
mm3, b3, r3 = feedback_case(0.40, False)
print("runaway regret", r3["regret"])
assert r3["regret"] is None, r3

# 6. directed exploration: idle horizon bonus beats
# seeded; equally-tried activities get equal bonus.
idle = {b["name"]: b["info_bonus"] for b in m._bids([])}
seeded = {b["name"]: b["info_bonus"]
          for b in m._bids(["people"])}
print("info_bonus", idle, seeded)
assert all(idle[k] > seeded[k] for k in idle)
assert len(set(idle.values())) == 1, idle

print("ALL OK")
