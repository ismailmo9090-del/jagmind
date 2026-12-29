"""Payload headroom + association slate preservation:
final bounding must not eat the association slate to fit
the cap; ordinary responses ride below cap-700 with
contract content intact."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
from task_engine import think_task_fast

m = Mind(Store(tempfile.mktemp(suffix=".db")))
m.offline = True
for t in ("students earn money from part time jobs",
          "a student wants to earn with online work",
          "customers return to a tea shop they trust",
          "tea shop customers like warm welcome"):
    m.observe(t, source="agent")
r = think_task_fast(
    m, "test", "help a small tea shop earn more customers")
aw = [a["word"] for a in r["inner_state"]["associations"]]
assert "earn" not in aw and "student" not in aw, aw
assert len(aw) == 8, aw
size = len(json.dumps(r))
assert size <= 14800, size
# contract content survives headroom compaction
assert r["agent_power"]["server_llm"] is False
assert "VERBALIZE FIRST" in r["language_sense_task"]
assert r["new_idea"] and r["candidates"]
assert r["inner_state"]["idea_skeletons"]
for sk in r["inner_state"]["idea_skeletons"]:
    assert sk.get("mechanism") and sk.get("first_step")

# grown state also keeps headroom
m2 = Mind(Store(tempfile.mktemp(suffix=".db")))
m2.offline = True
m2.observe("rain helps crops grow in fields", source="t")
m2.observe("people talk and trust grows with care",
           source="t")
for _ in range(100):
    m2.homeo.adjust(connection=-.45)
    m2.tick()
r2 = think_task_fast(
    m2, "test", "student is scared of exams, how to help")
assert len(json.dumps(r2)) <= 14800, len(json.dumps(r2))

print("payload headroom round OK", size,
      len(json.dumps(r2)))
