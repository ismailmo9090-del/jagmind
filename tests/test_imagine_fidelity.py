"""Round 39: imagine scene construction.

Seed binding + simulation fragments: role-chosen anchors
beyond first-4, wall clauses with conditions, novel seed
staged schematic instead of silence, cue-driven fragment
recall, distinct ledger-role coverage, fragments
verbalised from episode evidence, simulation_present
only when bound coverage >0 with distinct lived episodes.
Assertions are structural, never exact wording.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store


def fresh():
    fd, path = tempfile.mkstemp(suffix=".db"); os.close(fd)
    return Store(path)


def harbor_store():
    s = fresh()
    for w in ("lantern river boats dawn gulls salt rope "
              "stones nets engines garden music friends "
              "picnic shade tide").split():
        s.add_node(w, "general")
    s.add_node("harbor", "place")
    s.add_node("keeper", "person")
    s.link("harbor", "river", 0.8)
    s.link("harbor", "boats", 0.7)
    s.link("keeper", "lantern", 0.8)
    return s


# T1 novel stated seed: nothing graph-held, wall clause +
# only-when condition. Staged schematic, not silence.
m1 = Mind(fresh())
r = m1.imagine(
    seed="beekeeper mending nets in cliffside workshop "
         "without electric light, only when tide is low")
print("T1", r["chain"], r["form"], r["seed_fidelity"],
      r["seed_ledger"]["wall_clauses"])
assert not r["silent"] and r["form"] == "schematic"
assert r["simulation_present"] is False
assert r["scene_present"] is True
assert "beekeeper" in r["chain"] and "workshop" in r["chain"]
assert r["seed_ledger"]["entity"] == "beekeeper"
assert r["seed_ledger"]["place"] == "workshop"
assert r["seed_fidelity"] <= 0.45
assert r["seed_ledger"]["provenance"]["beekeeper"] == \
    "stated-in-seed"
_wc = r["seed_ledger"]["wall_clauses"]
assert any(c["kind"] == "without" and c["head"] == "light"
           for c in _wc), _wc
assert any(c["condition"] and "tide" in c["condition"]
           for c in _wc), _wc
assert "light" not in r["chain"]
assert "only when tide is low" in r["idea"]
print("T1 novel staged OK")

# T5 truncation regression: entity/place at content
# positions 6-7 still anchor and reach the chain.
s5 = harbor_store()
m5 = Mind(s5)
r5 = m5.imagine(
    seed="quiet silver morning bells ringing keeper harbor")
print("T5", r5["seed_words"], r5["chain"],
      r5["dropped_seed"])
assert "keeper" in r5["seed_words"]
assert "harbor" in r5["seed_words"]
assert "keeper" in r5["chain"] and "harbor" in r5["chain"]
print("T5 role anchors OK")

# T2 two-role lived binding from distinct episodes.
s2 = harbor_store()
s2.save_episode(
    "lived", "keeper carried lantern across harbor stones "
             "at dawn",
    ["keeper", "lantern", "harbor", "stones", "dawn"],
    emotion="calm")
s2.save_episode(
    "lived", "harbor gulls circled beside salt rope "
             "and nets",
    ["harbor", "gulls", "salt", "rope", "nets"],
    emotion="joy")
m2 = Mind(s2)
r2 = m2.imagine(
    seed="keeper lantern in harbor without engines")
print("T2", r2["chain"], r2["simulation_present"],
      r2["seed_fidelity"], r2["fidelity_detail"])
_frags = r2["simulation"]["fragments"]
assert len(_frags) >= 2
assert len({f["episode_id"] for f in _frags}) >= 2
assert all(f["source_kind"] == "lived" for f in _frags)
assert r2["fidelity_detail"]["bound_coverage"] > 0
assert len(r2["fidelity_detail"]["roles_bound"]) >= 2
assert r2["simulation_present"] is True, r2["idea"]
_internal = [w for f in _frags
             for w in f["internal_words"]]
assert any(w in r2["idea"].lower() for w in _internal)
assert r2["seed_fidelity"] > 0.45
assert "engines" not in r2["chain"]
print("T2 bound simulation OK")

# T3 one role only: scene present, simulation not claimed,
# unbound elements named.
s3 = harbor_store()
s3.save_episode(
    "lived", "harbor gulls circled beside salt rope",
    ["harbor", "gulls", "salt", "rope"], emotion="joy")
s3.save_episode(
    "lived", "garden music friends picnic shade",
    ["garden", "music", "friends", "picnic", "shade"],
    emotion="joy")
m3 = Mind(s3)
r3 = m3.imagine(seed="keeper lantern in harbor")
print("T3", r3["chain"], r3["simulation_present"],
      r3["simulation_missing"], r3["idea"])
assert r3["scene_present"] is True
assert r3["simulation_present"] is False
assert r3["simulation_missing"]
assert "keeper" in r3["idea"] and "lantern" in r3["idea"]
print("T3 one-role honesty OK")

# T4 wall clause: every candidate fragment carries the
# wall head; none may be used. Conditional wall records
# its condition, not a stray verb as head.
s4 = harbor_store()
s4.save_episode(
    "lived", "harbor boats lantern rope beside stones",
    ["harbor", "boats", "lantern", "rope", "stones"])
s4.save_episode(
    "lived", "keeper boats harbor gulls salt",
    ["keeper", "boats", "harbor", "gulls", "salt"])
m4 = Mind(s4)
r4 = m4.imagine(seed="keeper lantern in harbor without boats")
print("T4", r4["chain"], r4["simulation"]["fragments"],
      r4["fidelity_detail"]["wall_clauses"])
assert all("boats" not in f["words"]
           for f in r4["simulation"]["fragments"])
assert "boats" not in r4["chain"]
assert r4["fidelity_detail"]["wall_violations"] == []
assert all(c["respected"]
           for c in r4["fidelity_detail"]["wall_clauses"])
r4b = m4.imagine(
    seed="keeper lantern in harbor only when tide is low")
_wcb = r4b["seed_ledger"]["wall_clauses"]
assert _wcb and _wcb[0]["condition"] \
    and "tide" in _wcb[0]["condition"], _wcb
print("T4 wall clause OK")

# T6 book-only material: scaffold labelled read, never
# claimed as lived simulation.
s6 = harbor_store()
s6.save_episode(
    "conceptnet", "keeper lantern harbor stones dawn",
    ["keeper", "lantern", "harbor", "stones", "dawn"])
s6.save_episode(
    "conceptnet", "harbor gulls salt rope nets",
    ["harbor", "gulls", "salt", "rope", "nets"])
m6 = Mind(s6)
r6 = m6.imagine(seed="keeper lantern in harbor")
print("T6", r6["simulation_present"],
      [(f["source_kind"]) for f in
       r6["simulation"]["fragments"]], r6["idea"])
assert r6["simulation_present"] is False
if r6["simulation"]["fragments"]:
    assert all(f["source_kind"] == "book"
               for f in r6["simulation"]["fragments"])
    assert "not lived" in r6["idea"]
print("T6 book scaffold OK")

# T7 flag honesty sweep across the cases above.
for _r in (r, r5, r2, r3, r4, r6):
    if _r["simulation_present"]:
        assert _r["fidelity_detail"]["bound_coverage"] > 0
        assert len({f["episode_id"] for f in
                    _r["simulation"]["fragments"]
                    if f["source_kind"] == "lived"}) >= 2
print("T7 flag honesty OK")

# T8 cue recall: lived material older than the 30 most
# recent episodes still binds via store.recall.
s8 = harbor_store()
s8.save_episode(
    "lived", "keeper carried lantern across harbor stones",
    ["keeper", "lantern", "harbor", "stones"])
s8.save_episode(
    "lived", "harbor gulls circled beside salt rope",
    ["harbor", "gulls", "salt", "rope"])
for _i in range(35):
    s8.save_episode(
        "lived", f"garden music friends picnic shade {_i}",
        ["garden", "music", "friends", "picnic", "shade"])
m8 = Mind(s8)
r8 = m8.imagine(seed="keeper lantern in harbor")
print("T8", r8["chain"], r8["construction"],
      r8["simulation_present"])
assert r8["construction"]["retrieval"] == "cue"
assert r8["simulation"]["fragments"]
assert r8["fidelity_detail"]["bound_coverage"] > 0
print("T8 cue recall OK")
print("ALL OK")
