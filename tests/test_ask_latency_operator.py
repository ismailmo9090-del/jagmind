"""Loop99-46: ask-path stopping rule. A scoped ask decided
done by a gated operator must not re-run the full task loop
(live cost 13-20s, headline unchangeable); every other ask
still does. Paired controls both ways."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
_db = tempfile.mktemp(suffix=".db")
os.environ["DB_PATH"] = _db
os.environ["OWNER_KEY"] = "test-owner"
from store import Store
_s = Store(_db)
_s.set_state("corpus_version", 999)
_s.db.close()

import api
from fastapi.testclient import TestClient
c = TestClient(api.app, raise_server_exceptions=False)

_calls = []
_real = api.think_task_fast


def _counting(mind, agent, question, gateway=None):
    _calls.append(question)
    return {"inner_state": {"evidence": {}},
            "activated": [], "agent_power": None,
            "provenance_id": "sentinel",
            "feelings": "calm"}


api.think_task_fast = _counting
try:
    # operator-decided determined ask: task loop untouched
    q = ("A boat carries 11 passengers per trip. How many "
         "trips are needed to move 83 passengers, and how "
         "many seats are empty on the last trip?")
    t0 = time.time()
    j = c.post("/agent/ask",
               json={"agent": "t", "question": q}).json()
    dt = time.time() - t0
    assert j["status"] == "done", j
    assert j["decided_by"] == "operator", j
    assert _calls == [], _calls
    assert "8 trips" in j["mind_says"], j["mind_says"]
    # threshold unchanged; payload carries machine load
    # so a shared-CPU flake is diagnosable, not mysterious
    assert dt < 5, {"dt": dt,
                    "loadavg": os.getloadavg()}
    print("operator ask skips task loop OK", round(dt, 2),
          j["mind_says"][:90])

    # control: non-operator ask still runs the task loop
    j2 = c.post("/agent/ask", json={
        "agent": "t",
        "question": "Why do bees visit flowers?"}).json()
    assert _calls and "bees" in _calls[-1], _calls
    assert j2["decided_by"] == "scoped+task", j2
    assert j2["provenance_id"] == "sentinel", j2
    print("non-operator ask still runs task loop OK",
          j2["status"])
finally:
    api.think_task_fast = _real
print("ALL OK")
