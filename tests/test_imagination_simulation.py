"""Imagination/episodic simulation round (loop 99, round 10).

Constructive episodic simulation (Schacter & Addis): a scene
recombines internal (episodic) detail from distinct lived
episodes; external (semantic) detail is accounted separately
(Autobiographical Interview; Madore & Schacter specificity
induction raises internal, not external, detail); temporal
distance schematises the scene (Trope & Liberman construal
level); the simulation's detail-weighted, likelihood-
discounted value prices candidate selection, with high
uncertainty flipping a positive prospect toward immediacy.
"""
import os, sys, tempfile, random
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from store import Store
from generation import Generator


def fresh_gen():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    s = Store(path)
    words = ("harbor lantern boats quiet morning market "
             "stalls crowds vendor evening garden music "
             "friends laughter picnic blanket shade river "
             "bridge stones current play joy curiosity")
    for w in words.split():
        s.add_node(w, "general")
    s.save_episode(
        "lived",
        "harbor lantern boats quiet morning beside the river",
        ["harbor", "lantern", "boats", "quiet", "morning",
         "river"], person="Asha", emotion="joy")
    s.save_episode(
        "lived",
        "garden music friends laughter picnic blanket shade",
        ["garden", "music", "friends", "laughter", "picnic",
         "blanket", "shade"], person="Asha", emotion="joy")
    s.save_episode(
        "lived",
        "market stalls crowds vendor evening bridge stones",
        ["market", "stalls", "crowds", "vendor", "evening",
         "bridge", "stones"], emotion="calm")
    for a, b in [("harbor", "river"), ("garden", "shade"),
                 ("music", "friends"), ("lantern", "morning"),
                 ("picnic", "blanket"), ("market", "vendor")]:
        s.link(a, b, 0.8)
    return Generator(s, rng=random.Random(7))


def imagine(g):
    c = g._imagine_cand({}, "play", ["garden"])
    assert c and c["simulation"]["fragments"], c
    return c["simulation"]


# 1. Default (no horizon, no carryover): old budget of 2,
#    internal/external accounting present and consistent.
g = fresh_gen()
sim = imagine(g)
d = sim["detail"]
print("default detail", d, "value", sim["value"])
assert d["budget_per_fragment"] == 2
assert d["internal_count"] + d["external_count"] >= 2
assert d["ratio"] == round(
    d["internal_count"]
    / (d["internal_count"] + d["external_count"]), 4)
assert sim["scene_slots"]["who"] == ["Asha"] or \
    "Asha" in sim["scene_slots"]["who"]
assert len(sim["scene_slots"]["when_episode_ids"]) >= 1
assert sim["label"] == "simulated" and sim["lived"] is False

# 2. Temporal distance schematises: far horizon shrinks the
#    per-fragment detail budget, near keeps it.
g.sim_horizon_days = 365
far = imagine(g)["detail"]
g.sim_horizon_days = 1
near = imagine(g)["detail"]
print("far budget", far["budget_per_fragment"],
      "near budget", near["budget_per_fragment"])
assert far["budget_per_fragment"] == 1
assert near["budget_per_fragment"] == 2
assert far["temporal_distance"] > near["temporal_distance"]

# 3. Specificity carryover: emitted detailed recall raises
#    it and the next near simulation's budget; other emitted
#    thoughts decay it; external detail is not what grows.
g2 = fresh_gen()
assert g2.specificity == 0.0
g2.note_emitted({"method": "recall",
                 "chain": ["harbor", "lantern", "boats",
                           "quiet", "morning"]})
print("specificity after recall", g2.specificity)
assert g2.specificity >= 0.49
g2.sim_horizon_days = 1
primed = imagine(g2)["detail"]
print("primed budget", primed["budget_per_fragment"],
      "carryover", primed["specificity_carryover"])
assert primed["budget_per_fragment"] == 3
before = g2.specificity
g2.note_emitted({"method": "walk", "chain": ["market"]})
assert g2.specificity < before

# 4. Simulation value: joyful lived fragments + need word
#    give a positive steering value; uncertainty is bounded
#    and likelihood reflects shared/bridge support.
g3 = fresh_gen()
sim3 = imagine(g3)
v = sim3["value"]
print("value", v)
assert 0.0 <= v["uncertainty"] <= 1.0
assert 0.3 <= v["likelihood"] <= 1.0
assert v["valence"] > 0

# 5. No lived episodes: honestly all-external, ratio 0,
#    no invented internal detail or value.
fd, path = tempfile.mkstemp(suffix=".db")
os.close(fd)
s = Store(path)
for w in "curiosity question learn play joy imagine".split():
    s.add_node(w, "general")
s.link("curiosity", "question", 0.8)
s.link("question", "learn", 0.8)
g4 = Generator(s, rng=random.Random(3))
c4 = g4._imagine_cand({}, "seek", ["curiosity"])
if c4:
    d4 = c4["simulation"]["detail"]
    print("empty detail", d4)
    assert d4["internal_count"] == 0 and d4["ratio"] == 0.0
    assert c4["simulation"]["value"]["steering_value"] == 0.0

print("ALL OK")
