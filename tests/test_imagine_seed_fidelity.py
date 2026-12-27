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


# Round 21: anchor contact. A seed whose words touch no
# lived fragment must not dress unrelated fragments as the
# scene: schematic seed scene (fragments empty,
# anchor_contact False). Touching fragment: contact True.
import random
from generation import Generator
fd2, path2 = tempfile.mkstemp(suffix=".db"); os.close(fd2)
s2 = Store(path2)
for w in ("harbor lantern river boats garden music friends "
          "picnic shade market vendor evening").split():
    s2.add_node(w, "general")
s2.save_episode("lived", "garden music friends picnic shade",
                ["garden", "music", "friends", "picnic",
                 "shade"], emotion="joy")
s2.link("harbor", "river", 0.8); s2.link("harbor", "boats", 0.7)
g2 = Generator(s2, rng=random.Random(3))
c = g2._imagine_cand({}, "play", ["harbor"], anchor="harbor",
                     anchor_words=["harbor", "lantern"])
print("schematic", c["chain"],
      c["simulation"].get("anchor_contact"),
      c["simulation"]["fragments"])
assert c["simulation"]["anchor_contact"] is False
assert c["simulation"]["fragments"] == []
assert "harbor" in c["chain"]
s2.save_episode("lived", "harbor lantern river boats morning",
                ["harbor", "lantern", "river", "boats"],
                emotion="calm")
c3 = g2._imagine_cand({}, "play", ["harbor"], anchor="harbor",
                      anchor_words=["harbor", "lantern"])
print("touching", c3["chain"],
      c3["simulation"].get("anchor_contact"))
assert c3["simulation"]["anchor_contact"] is True
assert c3["simulation"]["fragments"]
# seed not in graph at all: fast honest None
assert g2._imagine_cand({}, "play", ["harbor"], anchor=None,
                        anchor_words=["zxqwkj"]) is None
print("anchor-contact OK")
