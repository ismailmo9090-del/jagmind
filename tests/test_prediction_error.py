"""Prediction / prediction-error round (loop 99, round 7).

Three mechanisms from the literature now change learning in
observe(), not just a reported number: probabilistic (Shannon)
surprise, so a seen-but-rare continuation surprises far more
than a seen common one; Pearce-Hall cue associability, so a
cue that just mispredicted is learned about faster next time
and a well-predicted cue loses that boost; and change-point
reading (Nassar et al. 2010), so a large error after a stable
run earns more learning than the same error amid noise.
Expected-but-absent continuations carry a signed omission
error beside the unsigned surprise.
"""
import os, sqlite3, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from predict import Predictor
from store import Store
from mind import Mind


def fresh_predictor():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    return Predictor(sqlite3.connect(path))


# --- probabilistic surprise: rare seen >> common seen ---
p = fresh_predictor()
for _ in range(49):
    p.learn_sequence(["river", "bank"])
p.learn_sequence(["river", "delta"])  # p(delta|river) ~ 0.02
s_common, _ = p.surprise("river bank")
d_common = dict(p.last_detail)
s_rare, _ = p.surprise("river delta")
d_rare = dict(p.last_detail)
print("surprise common/rare", s_common, s_rare,
      d_common["pair_probabilities"],
      d_rare["pair_probabilities"])
assert s_rare > s_common + 0.3, (s_common, s_rare)
# omission: bank was strongly expected, delta came instead
print("omission common/rare", d_common["omission_error"],
      d_rare["omission_error"])
assert d_common["omission_error"] == 0.0
assert d_rare["omission_error"] > 0.8

# --- Pearce-Hall associability: unsigned error raises alpha,
#     good prediction decays it ---
p2 = fresh_predictor()
a0 = p2.associability(["harbour"])
p2.update_associability(["harbour"], 0.95)
a1 = p2.associability(["harbour"])
for _ in range(4):
    p2.update_associability(["harbour"], 0.0)
a2 = p2.associability(["harbour"])
print("associability start/raised/decayed", a0, a1, a2)
assert a0 == 0.25 and a1 > 0.5 and a2 < a1 / 3

# --- change point: same large error, stable vs noisy history ---
def seeded_predictor(history):
    q = fresh_predictor()
    for _ in range(30):
        q.learn_sequence(["market", "opens"])
    import time
    with q.lock, q._db() as db:
        for i, h in enumerate(history):
            db.execute(
                "INSERT INTO predictions(ts,expected,actual,"
                "surprise) VALUES(?,?,?,?)",
                (time.time() + i, "opens", "market opens", h))
    return q

stable = seeded_predictor([0.05] * 12)
stable.surprise("market volcano")
cp_stable = stable.last_detail["change_point_probability"]
noisy = seeded_predictor([0.85] * 12)
noisy.surprise("market volcano")
cp_noisy = noisy.last_detail["change_point_probability"]
print("change-point stable/noisy", cp_stable, cp_noisy)
assert cp_stable > 0.5 > cp_noisy

# --- integrated: associability + change point move the
#     learning rate observe() actually uses ---
def fresh_mind():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    m = Mind(Store(path)); m.offline = True
    return m

m = fresh_mind()
r1 = m.observe("rain fills reservoir water supply village",
               source="agent")
assert "prediction_detail" in r1
assert r1["prediction_detail"]["pair_probabilities"]
r_rep = m.observe("rain fills reservoir water supply village",
                  source="agent")
print("learning new/repeat", r1["learning_rate"],
      r_rep["learning_rate"],
      "alpha before repeat",
      r_rep["prediction_detail"]["associability_before"])
assert r_rep["learning_rate"] < r1["learning_rate"]
# the first misprediction raised the cues' associability
assert r_rep["prediction_detail"]["associability_before"] > 0.25
# status exposes the last prediction detail for live checks
assert m.status()["prediction"] is not None

print("prediction-error mechanisms OK")
