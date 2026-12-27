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

# Round 25: seed ledger + construction pre-pass + fast
# schematic. Seed in graph but no lived fragment binds:
# labelled schematic scene naming seed, never silence,
# never lived. Seed absent from graph: fast honest silent
# naming missing piece. Wall token kept out of scene.
import time as _time
fd3, path3 = tempfile.mkstemp(suffix=".db"); os.close(fd3)
s3 = Store(path3)
for w in ("harbor lantern river boats keeper dawn "
          "garden music friends picnic").split():
    s3.add_node(w, "place" if w in ("harbor", "river")
                else "general")
s3.link("harbor", "river", 0.8); s3.link("harbor", "boats", 0.7)
s3.save_episode("lived", "garden music friends picnic",
                ["garden", "music", "friends", "picnic"],
                emotion="joy")
m3 = Mind(s3)
_t = _time.time()
r3 = m3.imagine(seed="harbor keeper lantern at dawn without boats")
print("schematic", r3["chain"], r3["silent"],
      r3["simulation"].get("schematic"),
      r3["seed_ledger"], round(_time.time() - _t, 2))
assert not r3["silent"] and r3["idea"]
assert r3["simulation"]["schematic"] is True
assert r3["simulation"]["lived"] is False
assert r3["simulation"]["fragments"] == []
assert "harbor" in r3["chain"] and "boats" not in r3["chain"]
assert r3["seed_ledger"]["place"] == "harbor"
assert "boats" in r3["seed_ledger"]["walls"]
assert r3["fidelity"]["seed_coverage"] >= 0.5
assert r3["thought_ms"] is not None
r4 = m3.imagine(seed="zxqwkj vbnmqw")
print("absent", r4["silent"], r4["chain"], r4["form"])
# round 39 supersedes round 25 silence: a novel seed
# stages its stated elements as an honest schematic
assert not r4["silent"] and r4["form"] == "schematic"
assert r4["simulation_present"] is False
assert "zxqwkj" in r4["chain"]
print("scene-binding OK")
