"""Round 20: imagine seed fidelity + FOK honesty.

Live defect 2026-12-27: /imagine anchored on the seed's
first token ("a"/"an"), chains drifted to unrelated graph
neighbours, idea empty after ~18s. Anchor must be seed
content words; seeded imagine abstains fast (2 attempts).
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store

fd, path = tempfile.mkstemp(suffix=".db"); os.close(fd)
m = Mind(Store(path))
r = m.imagine(seed="a quiet harbor lantern beside the river")
print("seed", r["seed"], r["seed_words"], "chain", r["chain"],
      "fidelity", r["seed_fidelity"], "silent", r["silent"])
assert r["seed"] not in ("a", "an", "the"), r
assert r["seed"] == "quiet", r
assert "harbor" in r["seed_words"] and "lantern" in r["seed_words"]
assert r["seed_fidelity"] is not None
# stopword-only seed: no anchor invented
r2 = m.imagine(seed="a an the")
assert r2["seed"] is None and r2["seed_words"] == [], r2
print("ALL OK")
