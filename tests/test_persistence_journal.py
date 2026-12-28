"""Persistence hygiene: journal covers graph/fact learning.

Base snapshot copy + learning after base_ts -> journal ->
replay onto the base copy must restore nodes/edges/relations/
facts/provenance, not only thoughts/episodes/state. Old
journals without graph sections still replay. synchronous is
NORMAL under WAL. Temp DBs only, no network.
"""
import os, shutil, sqlite3, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import persistence as per
from store import Store
from mind import Mind

tmp = tempfile.mkdtemp(prefix="jagmind-journal-")
live = os.path.join(tmp, "live.db")
base = os.path.join(tmp, "base.db")

store = Store(live)
# synchronous=NORMAL (1) under WAL, not OFF (0)
mode = store.db.execute("PRAGMA synchronous").fetchone()[0]
assert mode == 1, mode
journal_mode = store.db.execute(
    "PRAGMA journal_mode").fetchone()[0]
assert str(journal_mode).lower() == "wal", journal_mode

mind = Mind(store)
mind.offline = True
mind.observe("rain helps crops grow in fields", source="test")
store.db.close()

# base snapshot = copy at this point; learning after base_ts
shutil.copy(live, base)
base_marker = per._marker(base)
assert base_marker
time.sleep(0.02)
base_ts = time.time()
time.sleep(0.02)

store = Store(live)
mind = Mind(store)
mind.offline = True
mind.observe("practice builds confidence for students",
             source="test")
store.save_fact("test", "seedlings need morning light",
                subject="seedlings", rel="requires",
                obj="light", words=["seedlings", "light"])
store.save_provenance("agent", "task text", "candidate text",
                      ["practice", "confidence"], [], [])
store.db.close()

journal = per._journal(live, base_marker, base_ts=base_ts)
assert journal and not journal.get("overflow"), journal
assert journal["episodes"], journal
graph = journal.get("graph") or {}
assert graph.get("nodes", {}).get("rows"), graph.keys()
assert graph.get("edges", {}).get("rows"), graph.keys()
assert graph.get("relations", {}).get("rows"), graph.keys()
records = journal.get("records") or {}
assert records.get("facts", {}).get("rows"), records.keys()
assert records.get("provenance", {}).get("rows"), \
    records.keys()

# replay onto the base copy: learning must land there
assert per._replay_journal(base, journal)
db = sqlite3.connect(base)
try:
    assert db.execute(
        "SELECT 1 FROM nodes WHERE name='confidence'"
    ).fetchone()
    assert db.execute(
        "SELECT 1 FROM relations WHERE a='practice' "
        "AND rel='cause' AND b='confidence'").fetchone()
    assert db.execute(
        "SELECT 1 FROM edges WHERE a='practice' "
        "AND b='builds'").fetchone() or db.execute(
        "SELECT 1 FROM edges WHERE a='confidence'").fetchone()
    assert db.execute(
        "SELECT 1 FROM facts WHERE subject='seedlings'"
    ).fetchone()
    assert db.execute(
        "SELECT 1 FROM provenance WHERE candidate="
        "'candidate text'").fetchone()
    assert db.execute(
        "SELECT COUNT(*) FROM episodes").fetchone()[0] >= 2
finally:
    db.close()

# replay must not rewind a local-ahead weight: bump the edge
# locally with a newer stamp, replay the same journal again
db = sqlite3.connect(base)
db.execute("UPDATE edges SET weight=99, updated_ts=? "
           "WHERE a='practice'", (time.time() + 100,))
db.commit(); db.close()
assert per._replay_journal(base, journal)
db = sqlite3.connect(base)
w = db.execute("SELECT MAX(weight) FROM edges "
               "WHERE a='practice'").fetchone()[0]
db.close()
assert w == 99, w

# old-format journal (no graph/records/base_ts) still replays
old = {"base": list(base_marker),
       "marker": list(base_marker),
       "thought_cols": [], "thoughts": [],
       "episode_cols": [], "episodes": [], "state": {}}
assert per._replay_journal(base, old)

# without base_ts, graph learning is not journaled (legacy
# snapshot) but thoughts/episodes/state still are
legacy = per._journal(live, base_marker)
assert legacy and "graph" not in legacy, legacy.keys()
assert legacy["episodes"]

print("persistence journal OK")
