"""Night cycle 3A: narrative identity + play/exploration.

Proofs required by the task:
- life story is grounded: every story line is a verbatim stored
  episode, chapters partition the lived episodes exactly once,
  identity claims carry episode provenance and only recur where
  episodes support them, contradictions name both sides, and
  request/ask episodes are never narrated as the mind's life;
- play increases novel node visits vs a no-play (greedy
  strongest-link) walk on a matched budget, emits nothing,
  saves no thought/episode, rewards novelty intrinsically and
  feeds discoveries into curiosity.
"""
import os, random, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from store import Store
from mind import Mind
from generation import compose_life_story

TEXTS = [
    "rain helps crops grow in green fields near the village",
    "farmers watch rain clouds over dry fields and crops",
    "water from wells helps farmers water crops in summer",
    "children play music and sing songs together at school",
    "music and songs help children learn words and rhythm",
    "music does not help children sleep at night",
    "dogs run in fields and birds sing in tall trees",
    "birds build nests in trees near rivers and lakes",
    "rivers carry water through villages toward the sea",
    "boats carry people across rivers to markets and towns",
    "markets sell fruit bread and vegetables to families",
    "families cook bread and vegetables for dinner together",
]


def build():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    m.rng = random.Random(7)
    for i, t in enumerate(TEXTS):
        m.observe(t, source="test" if i % 2 else "connect",
                  person="Asha" if i % 3 == 0 else None)
    return m


mind = build()
# an asker's words are not this mind's life
mind.observe("how do magnets attract iron filings in a lab",
             source="agent-ask")
story = mind.life_story()
print("chapters:", [(c["heading"], c["episode_ids"])
                     for c in story["chapters"]])
print("claims:", [(c["kind"], c["subject"], c["episode_ids"])
                   for c in story["identity_claims"]])
print("contradictions:", story["contradictions"])
print("turning:", [(t["episode_id"], t["score"])
                    for t in story["turning_points"]])
print("coherence:", story["coherence"])

lived = [e for e in mind.store.recent_episodes(50)
         if e["source"] not in ("agent-task", "agent-ask")]
lived_ids = sorted(e["id"] for e in lived)
lived_texts = {e["id"]: e["text"] for e in lived}
assert story["status"] == "ok"
assert story["excluded_request_episodes"] >= 1
# chapters partition lived episodes exactly once, in order
chapter_ids = [i for c in story["chapters"]
               for i in c["episode_ids"]]
assert chapter_ids == lived_ids, (chapter_ids, lived_ids)
assert len(story["chapters"]) >= 3
# no invented events: every story line is verbatim
for line in story["story_lines"]:
    if "line" in line:
        assert line["line"] == lived_texts[line["episode_id"]]
# headings are the cluster's own words, present in its episodes
for c in story["chapters"]:
    words = set()
    for eid in c["episode_ids"]:
        words |= set(lived_texts[eid].lower().split())
    assert set(c["theme_words"]) <= words, c
# identity claims: provenance only, recurrence real
assert story["identity_claims"]
for claim in story["identity_claims"]:
    assert len(claim["episode_ids"]) >= 3
    assert set(claim["episode_ids"]) <= set(lived_ids)
    if claim["kind"] == "recurring_theme":
        for eid in claim["episode_ids"]:
            assert claim["subject"] in lived_texts[eid].lower()
# turning points carry measured components, not labels
assert story["turning_points"]
for t in story["turning_points"]:
    assert t["score"] >= 0.62
    assert "lexical_surprise" in t["components"]
    assert "need_emotion_change" in t["components"]
# contradiction named with both sides (music/children negated)
assert any(c["kind"] == "negation"
           and len(c["episode_ids"]) == 2
           for c in story["contradictions"]), story["contradictions"]
# empty / thin life: honest low confidence, no claims invented
thin = compose_life_story([])
assert thin["status"] == "low_confidence"
assert thin["identity_claims"] == [] and thin["chapters"] == []
one = compose_life_story([{"id": 1, "ts": 0, "source": "test",
                           "text": "rain fell on fields",
                           "words": ["rain", "fields"]}])
assert one["identity_claims"] == []

# ---- play vs no-play, matched 12-step budget, same build ----
def thought_count(m):
    return m.store.db.execute(
        "SELECT COUNT(*) c FROM thoughts").fetchone()["c"]


player = build()
eps_before = player.store.episode_count()
thoughts_before = thought_count(player)
play_before = player.homeo.v["play"]
r = player.play_tick(steps=12, seed="rain")
print("play path:", r["path"], "novel:", r["novel_count"],
      "discoveries:", r["discoveries"],
      "reward:", r["reward"]["intrinsic_reward"])
assert r["emitted"] is False and r["mode"] == "play"
assert player.store.episode_count() == eps_before
assert thought_count(player) == thoughts_before
assert r["novel_count"] >= 8
assert r["reward"]["intrinsic_reward"] > 0
assert player.homeo.v["play"] > play_before
# discoveries feed curiosity as measured open gaps
assert r["curiosity_opened"]
assert any(not q["verified"] for q in player.open_questions)
# second play session: familiar nodes earn less / novel drops
r2 = player.play_tick(steps=12, seed="rain")
print("play2 path:", r2["path"], "novel:", r2["novel_count"])
assert r2["novel_count"] < r["novel_count"]

greedy = build()
cur, seen = "rain", []
for _ in range(12):
    seen.append(cur)
    greedy.store.visit(cur)
    nbs = greedy.store.neighbours(cur, limit=30)
    if not nbs:
        break
    cur = max(nbs, key=lambda n: n.get("weight") or 0)["name"]
print("greedy path:", seen, "distinct:", len(set(seen)),
      "play distinct:", len(set(r["path"])))
assert len(set(r["path"])) > len(set(seen)) + 3
assert r["novel_count"] > len(set(seen))

# play runs inside the loop on imagine ticks, no emit pressure
looper = build()
looper.homeo.v["play"] = 0.05
played = 0
for _ in range(8):
    t = looper.tick()
    if t.get("play"):
        played += 1
        assert "PLAY" in t["phases"]
        assert t["play"]["emitted"] is False
print("imagine ticks with play:", played, "/8",
      "play_log:", len(looper.play_log))
assert played >= 1 and looper.play_log
assert looper.status()["play"]["novel_nodes_visited"] > 0
print("night cycle 3A OK")
