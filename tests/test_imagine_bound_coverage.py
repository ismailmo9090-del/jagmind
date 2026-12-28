"""Loop99-49 F1: imagine binding honesty + novel-seed rescue.

Paired controls: one provenance/contact fact differs, the
accounting must differ in the named field. Book scaffold is
not lived binding, neighbour contact is not role supply, a
stated place unbound by lived material blocks the simulation
claim, novel seed words inside lived episodes bind even with
no graph node, near-duplicate fragments are one fragment.
Fresh domains throughout; structural assertions only.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store


def fresh():
    fd, path = tempfile.mkstemp(suffix=".db"); os.close(fd)
    return Store(path)


def courtyard_store():
    s = fresh()
    for w in ("kiln clay shelves morning pigeons buckets "
              "glaze timber shade").split():
        s.add_node(w, "general")
    s.add_node("courtyard", "place")
    s.add_node("potter", "person")
    s.link("courtyard", "shelves", 0.8)
    s.link("potter", "kiln", 0.8)
    return s


EP_A = ("potter loaded kiln beside courtyard shelves",
        ["potter", "kiln", "courtyard", "shelves"])
EP_B = ("courtyard pigeons circled over clay buckets",
        ["courtyard", "pigeons", "clay", "buckets"])
SEED = "potter kiln in courtyard"

# 1. book-only vs lived, same seed and episode material:
# scaffold coverage high + bound 0 + schematic ceiling vs
# lived bound + simulation gate pass.
sb = courtyard_store()
sb.save_episode("conceptnet", EP_A[0], EP_A[1])
sb.save_episode("conceptnet", EP_B[0], EP_B[1])
rb = Mind(sb).imagine(seed=SEED)
print("book", rb["form"], rb["fidelity_detail"])
assert rb["fidelity_detail"]["bound_coverage"] == 0
assert rb["fidelity_detail"]["bound_lived"] == []
assert rb["fidelity_detail"]["scaffold_coverage"] > 0
assert rb["seed_fidelity"] <= 0.45
assert rb["simulation_present"] is False
assert rb["form"] == "schematic"

sl = courtyard_store()
sl.save_episode("lived", EP_A[0], EP_A[1], emotion="calm")
sl.save_episode("lived", EP_B[0], EP_B[1], emotion="joy")
rl = Mind(sl).imagine(seed=SEED)
print("lived", rl["form"], rl["fidelity_detail"])
assert rl["fidelity_detail"]["bound_coverage"] > 0
assert "courtyard" in rl["fidelity_detail"]["bound_lived"]
assert rl["fidelity_detail"]["scaffold_coverage"] == 0
assert rl["simulation_present"] is True, rl["idea"]
print("book-vs-lived provenance OK")

# 2. edge-only: nodes and edges, no episodes. Held beside
# the scene, never bound.
se = courtyard_store()
se.link("potter", "courtyard", 0.9)
se.link("kiln", "courtyard", 0.9)
re_ = Mind(se).imagine(seed=SEED)
print("edge", re_["chain"], re_["fidelity_detail"])
assert re_["fidelity_detail"]["bound_coverage"] == 0
assert re_["fidelity_detail"]["held_beside"], \
    re_["fidelity_detail"]
assert re_["simulation_present"] is False
print("edge-only held-beside OK")

# 3. novel seed: seed words in lived episodes, no graph
# nodes for them. Fragments bind; removing the episodes
# returns the honest schematic with bound 0.
def novel_store(with_eps=True, wall_ep=False):
    s = fresh()
    for w in ("windows pines morning shelves buckets "
              "timber").split():
        s.add_node(w, "general")
    if with_eps:
        s.save_episode(
            "lived",
            "glassblower heated furnace inside studio "
            "beside shelves",
            ["glassblower", "furnace", "studio",
             "shelves"], emotion="calm")
        s.save_episode(
            "lived",
            "studio windows faced hillside pines "
            "in morning",
            ["studio", "windows", "hillside", "pines",
             "morning"], emotion="joy")
    if wall_ep:
        s.save_episode(
            "lived",
            "glassblower furnace studio filled with smoke",
            ["glassblower", "furnace", "studio", "smoke"])
    return s


NSEED = ("glassblower furnace in hillside studio "
         "without smoke")
rn = Mind(novel_store()).imagine(seed=NSEED)
print("novel", rn["chain"], rn["form"],
      rn["fidelity_detail"], rn["idea"])
assert rn["simulation"]["fragments"], rn["idea"]
assert rn["fidelity_detail"]["bound_coverage"] > 0
assert "studio" in rn["fidelity_detail"]["bound_lived"]
assert rn["seed_ledger"]["provenance"]["studio"] == \
    "stated-in-seed"
assert "smoke" not in rn["chain"]
assert rn["form"] == "bound-scene", rn["idea"]
assert rn["simulation_present"] is True, rn["idea"]

r0 = Mind(novel_store(with_eps=False)).imagine(seed=NSEED)
print("novel-empty", r0["form"], r0["fidelity_detail"])
assert r0["form"] == "schematic"
assert r0["fidelity_detail"]["bound_coverage"] == 0
assert not r0["simulation"]["fragments"]
assert r0["simulation_present"] is False
print("novel-seed rescue pair OK")

# 4. neighbour-only place contact vs place supplied:
# touched, never supplied; frame gate names the place.
def neighbour_store(with_place=False):
    s = courtyard_store()
    s.link("courtyard", "pigeons", 0.9)
    s.save_episode(
        "lived", "potter loaded kiln beside pigeons",
        ["potter", "kiln", "pigeons", "shelves"],
        emotion="calm")
    s.save_episode(
        "lived", "kiln glaze cooled near pigeons buckets",
        ["kiln", "glaze", "pigeons", "buckets"],
        emotion="joy")
    if with_place:
        s.save_episode("lived", EP_B[0], EP_B[1],
                       emotion="calm")
    return s


rt = Mind(neighbour_store()).imagine(seed=SEED)
print("touched", rt["simulation_missing"],
      rt["fidelity_detail"],
      [(f["roles_supplied"], f["roles_touched"])
       for f in rt["simulation"]["fragments"]])
assert rt["simulation_present"] is False
assert "stated place not bound" in \
    (rt["simulation_missing"] or "")
assert "place" not in rt["fidelity_detail"]["roles_bound"]
assert all("place" not in f["roles_supplied"]
           for f in rt["simulation"]["fragments"])
assert any("place" in f["roles_touched"]
           for f in rt["simulation"]["fragments"])
assert "supplies place" not in rt["idea"]

rp = Mind(neighbour_store(with_place=True)).imagine(
    seed=SEED)
print("supplied", rp["simulation_present"],
      rp["fidelity_detail"]["roles_bound"])
assert "place" in rp["fidelity_detail"]["roles_bound"]
assert rp["simulation_present"] is True, rp["idea"]
print("neighbour-touch vs supplied pair OK")

# 5. sole place episode among many object episodes is
# retrieved and survives truncation/selection.
s5 = courtyard_store()
for i in range(15):
    s5.save_episode(
        "lived",
        f"potter kiln glaze timber shade batch{i}",
        ["potter", "kiln", "glaze", "timber", "shade"])
s5.save_episode("lived", EP_B[0], EP_B[1], emotion="joy")
r5 = Mind(s5).imagine(seed=SEED)
print("sole-place", r5["fidelity_detail"]["roles_bound"],
      [f["episode_id"]
       for f in r5["simulation"]["fragments"]])
assert "place" in r5["fidelity_detail"]["roles_bound"]
print("sole-place retrieval OK")

# 6. near-duplicate fragments: distinct-episode gate
# fails; a genuinely distinct second fragment passes.
s6 = courtyard_store()
s6.save_episode("lived", EP_A[0], EP_A[1], emotion="calm")
s6.save_episode(
    "lived", "potter loaded kiln beside courtyard shelves",
    ["potter", "kiln", "courtyard", "shelves"],
    emotion="calm")
r6 = Mind(s6).imagine(seed=SEED)
print("dup", r6["simulation_present"],
      r6["simulation_missing"],
      len(r6["simulation"]["fragments"]))
assert r6["simulation_present"] is False
assert "distinct" in (r6["simulation_missing"] or "")
s6b = courtyard_store()
s6b.save_episode("lived", EP_A[0], EP_A[1], emotion="calm")
s6b.save_episode("lived", EP_B[0], EP_B[1], emotion="joy")
r6b = Mind(s6b).imagine(seed=SEED)
assert r6b["simulation_present"] is True, r6b["idea"]
print("near-duplicate gate pair OK")

# 7. wall pair, novel and familiar: a fragment carrying
# the wall head is excluded in both paths.
rw = Mind(novel_store(wall_ep=True)).imagine(seed=NSEED)
assert all("smoke" not in f["words"]
           for f in rw["simulation"]["fragments"])
assert "smoke" not in rw["chain"]
assert rw["fidelity_detail"]["wall_violations"] == []

s7 = courtyard_store()
s7.save_episode(
    "lived", "potter kiln courtyard timber shelves",
    ["potter", "kiln", "courtyard", "timber", "shelves"])
s7.save_episode(
    "lived", "courtyard pigeons clay buckets timber",
    ["courtyard", "pigeons", "clay", "buckets", "timber"])
r7 = Mind(s7).imagine(
    seed="potter kiln in courtyard without timber")
assert all("timber" not in f["words"]
           for f in r7["simulation"]["fragments"])
assert "timber" not in r7["chain"]
assert r7["fidelity_detail"]["wall_violations"] == []
print("wall pair OK")
print("ALL OK")
