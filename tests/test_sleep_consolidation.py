"""Loop99 round 15: sleep / consolidation / forgetting.

Paired controls, each discriminating or the mechanism is
decoration:
- future-tagged vs neutral equal episodes: the tagged one
  consolidates stronger (small weight, contested effect);
- cued vs competitor vs control: targeted reactivation
  strengthens the cued episode, weakens competitor replay;
- refractory: a repeat consolidation with no wake learning
  and no elapsed time is a no-op, edges untouched;
- REM recombination: cross-episode gist pairs, distinct
  from gist links, and no edge is welded for them.
"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from store import Store

NOW = time.time()
DAY = 86400.0


def fresh():
    return Store(tempfile.mktemp(suffix=".db"))


def ep(s, text, words, age_days=20, stability=12.0):
    for w in words:
        s.add_node(w, "general")
    for a, b in zip(words, words[1:]):
        s.link(a, b, 0.8)
    eid = s.save_episode("agent", text, words)
    s.db.execute(
        "UPDATE episodes SET ts=?, stability=? WHERE id=?",
        (NOW - age_days * DAY, stability, eid))
    s.db.commit()
    return eid


def stab(s, eid):
    return s.db.execute(
        "SELECT stability FROM episodes WHERE id=?",
        (eid,)).fetchone()["stability"]


# --- future relevance: tagged beats neutral, all else equal
s = fresh()
fut = ep(s, "harbor boats tide schedule tomorrow exam remember",
         ["harbor", "boats", "tide", "schedule"])
neu = ep(s, "meadow grass wind clouds drifting slowly over",
         ["meadow", "grass", "wind", "clouds"])
# corroboration so both clear the replay utility bar equally
ep(s, "harbor boats tide schedule", ["harbor", "boats",
                                     "tide", "schedule"])
ep(s, "meadow grass wind clouds", ["meadow", "grass",
                                   "wind", "clouds"])
r = s.consolidate(30, now=NOW)
print("future/neutral stability", stab(s, fut), stab(s, neu),
      "future_tagged", r["future_tagged"],
      "mean_future", r["mean_future_relevance"])
assert r["future_tagged"] >= 1
assert stab(s, fut) > stab(s, neu)
row = s.db.execute(
    "SELECT future_relevance FROM episodes WHERE id=?",
    (fut,)).fetchone()
assert row["future_relevance"] >= 0.5

# --- refractory: immediate repeat is a no-op
w_before = s.edge_weight("harbor", "boats")["weight"]
r2 = s.consolidate(30, now=NOW)
print("refractory repeat", r2["refractory"],
      r2["sleep_pressure"])
assert r2["refractory"] is True
assert r2["replayed_links"] == 0 and r2["faded_edges"] == 0
assert s.edge_weight("harbor", "boats")["weight"] == w_before
# a day later, pressure is back even without new episodes
r3 = s.consolidate(30, now=NOW + DAY)
assert r3["refractory"] is False
assert r3["sleep_pressure"]["dose"] == 1.0

# --- targeted reactivation: cued > control > competitor
s = fresh()
cued = ep(s, "harbor boats tide anchor",
          ["harbor", "boats", "tide", "anchor"])
comp = ep(s, "boats nets fisherman dawn",
          ["boats", "nets", "fisherman", "dawn"])
ctrl = ep(s, "meadow grass wind clouds",
          ["meadow", "grass", "wind", "clouds"])
for text, ws in (("harbor boats tide anchor",
                  ["harbor", "boats", "tide", "anchor"]),
                 ("boats nets fisherman dawn",
                  ["boats", "nets", "fisherman", "dawn"]),
                 ("meadow grass wind clouds",
                  ["meadow", "grass", "wind", "clouds"])):
    ep(s, text, ws)
r = s.consolidate(30, now=NOW, cue_words=["harbor"])
print("cued/control/competitor stability",
      stab(s, cued), stab(s, ctrl), stab(s, comp),
      "cued_eps", r["cued_episodes"],
      "competitor_eps", r["competitor_episodes"])
assert r["cued_episodes"] >= 1
assert r["competitor_episodes"] >= 1
assert stab(s, cued) > stab(s, ctrl) > stab(s, comp)

# --- REM recombination: cross-episode, not gist, no weld
s = fresh()
for text, ws in (
        ("rain fills reservoir water village",
         ["rain", "fills", "reservoir", "water", "village"]),
        ("reservoir water helps village farmers",
         ["reservoir", "water", "helps", "village",
          "farmers"]),
        ("harbor boats tide anchor sailors",
         ["harbor", "boats", "tide", "anchor", "sailors"]),
        ("boats tide anchor nets harbor",
         ["boats", "tide", "anchor", "nets", "harbor"])):
    ep(s, text, ws)
r = s.consolidate(30, now=NOW)
print("gist", r["gist_links"][:4],
      "rem", r["rem_recombinations"])
assert r["rem_recombinations"], "no REM recombination"
gist_pairs = {tuple(sorted(x)) for x in r["gist_links"]}
for pair in r["rem_recombinations"]:
    assert tuple(sorted(pair)) not in gist_pairs
    # candidate only: sleep welded no edge for it
    assert s.edge_weight(pair[0], pair[1]) is None
for d in r["rem_detail"]:
    assert len(set(d["from_episodes"])) == 2

print("sleep consolidation round15 OK")
