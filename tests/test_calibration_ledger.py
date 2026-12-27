"""Round 30: evidence-ledger confidence + imagine honesty.

Live defects: five abstentions identical 0.434 (cap then
bias shift, no re-cap); imagine seed_fidelity 1.0 by
insertion, simulation_present true with no fragments,
seed words past four silently dropped.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from task_engine import (_calibrated_confidence as cc,
                         _confidence_ledger as ledger,
                         _confidence_ceiling as ceiling)

# resolution: abstentions grade with partial structure
empty = cc({"known_ratio": 0.5, "relevant": [],
            "irrelevant": ["x", "y"]}, "low_confidence", False)
partial = cc({"cases": 1.5, "book": 1.0, "known_ratio": 1.0,
              "relevant": ["a"], "irrelevant": []},
             "low_confidence", False)
print("abstain empty/partial", empty, partial)
assert partial - empty >= 0.08, (empty, partial)
assert partial <= 0.42 and empty < 0.25
# identical ledgers honestly identical (no jitter)
assert cc({"cases": 1.0}, "low_confidence", False) == \
    cc({"cases": 1.0}, "low_confidence", False)
# familiarity earns nothing: associates/peak move nothing
base = {"cases": 1.0, "known_ratio": 1.0}
assert cc({**base, "associates": 9.0, "raw_peak": 9.0},
          "done", False) == cc(base, "done", False)
# irrelevant associates are counter-evidence
assert cc({**base, "relevant": ["a"],
           "irrelevant": ["x", "y", "z"]}, "done", False) \
    < cc({**base, "relevant": ["a", "b", "c"],
          "irrelevant": []}, "done", False)
# no floors: thin done reports thin, hypothesis ordered
assert cc({"known_ratio": 1.0}, "done", False,
          named=False) <= 0.35
lo = cc({"book": 0.0}, "done", True)
hi = cc({"book": 0.5}, "done", True)
assert 0.4 <= lo < hi <= 0.62, (lo, hi)
# ceiling-last: bias shift cannot breach abstention cap
assert min(0.35 + 0.084, ceiling("low_confidence")) <= 0.42
assert ceiling("done", sceptic=True) == 0.45
assert ceiling("done", grounded=0.0, book=0.0) == 0.45
# tier0 discriminates by derived count, capped 0.68
d1 = cc({"derived_n": 1, "known_ratio": 1.0}, "done", False,
        route="tier0-operator")
d4 = cc({"derived_n": 4, "known_ratio": 1.0}, "done", False,
        route="tier0-operator")
assert d1 < d4 <= 0.68, (d1, d4)
led = ledger({"cases": 2.0, "known_ratio": 1.0}, "done", False)
assert led["support_terms"]["lived"] == 2.0 and led["prior"]
print("ledger OK", led)

# imagine: schematic honesty, dropped seed named
from mind import Mind
from store import Store
fd, path = tempfile.mkstemp(suffix=".db"); os.close(fd)
s = Store(path)
for w in ("harbor lantern river boats keeper dawn garden "
          "music friends picnic").split():
    s.add_node(w, "place" if w in ("harbor", "river")
               else "general")
s.link("harbor", "river", 0.8); s.link("harbor", "boats", 0.7)
s.save_episode("lived", "garden music friends picnic",
               ["garden", "music", "friends", "picnic"],
               emotion="joy")
m = Mind(s)
r = m.imagine(seed="harbor keeper lantern dawn monsoon "
                   "wet earth different hours")
print("imagine", r["chain"], r["seed_fidelity"],
      r["simulation_present"], r["dropped_seed"],
      r["fidelity_detail"])
assert r["dropped_seed"], r
assert r["seed_fidelity"] <= 0.45, r
if not (r.get("simulation") or {}).get("fragments"):
    assert r["simulation_present"] is False, r
assert r["fidelity_detail"]["inserted_seed"] is not None
assert r["score"] == r["seed_fidelity"]
print("ALL OK")
