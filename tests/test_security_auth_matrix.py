"""Auth matrix (Mahnoor F1-F4): /connect owner-gated,
write routes authenticated+scoped, caller identity/trust
never honoured, jobs bound to their owning agent,
production fail-closed. Fresh wordings throughout."""
import os, tempfile

_db = tempfile.mktemp(suffix=".db")
os.environ["DB_PATH"] = _db
os.environ["OWNER_KEY"] = "matrix-owner"
os.environ.pop("JAGMIND_REQUIRE_KEY", None)
os.environ.pop("RENDER", None)
os.environ.pop("RENDER_SERVICE_ID", None)
os.environ.pop("JAGMIND_PRODUCTION", None)
from store import Store
_s = Store(_db)
_s.set_state("corpus_version", 999)  # no corpus ingest
_s.db.close()

import api
from fastapi.testclient import TestClient
c = TestClient(api.app, raise_server_exceptions=False)
OWNER = {"x-owner-key": "matrix-owner"}

# F1: anonymous /connect mints nothing
r = c.post("/connect", json={"name": "Intruder",
                             "role": "assistant",
                             "field": "general"})
assert r.status_code == 401, r.text
assert "api_key" not in r.text
n_agents = api.store.db.execute(
    "SELECT COUNT(*) FROM agents").fetchone()[0]
assert n_agents == 0, n_agents

# F2: anonymous write routes all closed, correction
# injection included; nothing is recorded
for method, url, payload in (
        ("post", "/observe",
         {"text": "correction: the harbour ferry carries "
                  "only freight across the river at night",
          "person": "Owner", "source": "owner",
          "source_trust": 1.0}),
        ("post", "/feedback",
         {"thought": "ferry", "worked": True}),
        ("post", "/agent/report",
         {"agent": "Intruder", "power": "ferry plan",
          "result": "it worked", "worked": True,
          "simulated": False}),
        ("get", "/agent/report?agent=Intruder&power=x"
                "&result=y&worked=true", None)):
    r = getattr(c, method)(url, json=payload) \
        if payload else getattr(c, method)(url)
    assert r.status_code == 401, (url, r.status_code)
assert api.store.corrections() == []
assert api.store.episode_count() == 0

# owner-approved onboarding mints a trusted key
r = c.post("/connect", headers=OWNER,
           json={"name": "HarbourHelper",
                 "role": "assistant", "field": "ferries"})
assert r.status_code == 200, r.text
body1 = r.json()
assert body1["scope"] == "agent", body1
key1 = {"x-api-key": body1["api_key"]}
r = c.post("/connect", headers=OWNER,
           json={"name": "SecondHelper",
                 "role": "assistant", "field": "ferries"})
body2 = r.json()
key2 = {"x-api-key": body2["api_key"]}

# a trusted key still cannot mint further keys
r = c.post("/connect", headers=key1,
           json={"name": "ThirdHelper"})
assert r.status_code == 401, r.text

# pending (untrusted) key opens no write route
api.store.add_agent("PendingOne", "assistant", "general",
                    "friend", "pending-secret",
                    scope="pending")
pending = {"x-api-key": "pending-secret"}
for url, payload in (
        ("/observe", {"text": "the ferry crosses the "
                              "river at dawn"}),
        ("/feedback", {"thought": "ferry",
                       "worked": True}),
        ("/agent/report", {"power": "x", "result": "y",
                           "worked": True,
                           "simulated": False}),
        ("/connect", {"name": "PendingTwo"})):
    r = c.post(url, headers=pending, json=payload)
    assert r.status_code == 401, (url, r.status_code)

# F2 identity: trusted agent observes, but body person /
# source / source_trust spoofing is ignored server-side
r = c.post("/observe", headers=key1, json={
    "text": "the harbour ferry carries passengers across "
            "the river every morning",
    "person": "TheOwner", "source": "owner",
    "source_trust": 1.0})
assert r.status_code == 200, r.text
ep = api.store.db.execute(
    "SELECT person, source FROM episodes "
    "ORDER BY id DESC LIMIT 1").fetchone()
assert ep[0] == "HarbourHelper" and ep[1] == "agent", ep
sig = (r.json().get("signals") or {})
if sig:
    assert sig.get("source_trust") == 0.8, sig

# trusted correction records; it is the first correction
r = c.post("/observe", headers=key1, json={
    "text": "correction: the harbour ferry carries "
            "freight across the river at night and "
            "passengers only in the morning"})
assert r.status_code == 200, r.text
assert len(api.store.corrections()) == 1

# F3: job bound to owning agent. A non-English task
# creates a bound job fast (language reject, no think).
r = c.get("/agent/task", headers=key1, params={
    "agent": "SpoofedName",
    "task": "मुझे नाव के बारे में बताओ"})
assert r.status_code == 200, r.text
job = r.json()["job"]
poll = r.json()["poll"]
token = poll.split("token=")[1]
assert c.get(f"/agent/result?job={job}",
             headers=key2).status_code == 401
assert c.get(f"/agent/result?job={job}"
             ).status_code == 401
assert c.get(f"/agent/result?job={job}",
             headers=pending).status_code == 401
assert c.get(f"/agent/result?job={job}",
             headers=key1).status_code == 200
assert c.get(f"/agent/result?job={job}&token={token}"
             ).status_code == 200
assert c.get(f"/agent/result?job={job}",
             headers=OWNER).status_code == 200
r = c.get("/agent/result?job=99999", headers=OWNER)
assert r.status_code == 404 and "jobs" not in r.text

# require-key mode: /connect is not exempt
os.environ["JAGMIND_REQUIRE_KEY"] = "1"
try:
    assert c.post("/connect",
                  json={"name": "NoKey"}
                  ).status_code == 401
    assert c.post("/connect", headers=OWNER,
                  json={"name": "OwnerMade"}
                  ).status_code == 200
finally:
    os.environ.pop("JAGMIND_REQUIRE_KEY", None)

# F4: production with OWNER_KEY unset fails closed
_saved = os.environ.pop("OWNER_KEY")
os.environ["RENDER"] = "true"
try:
    assert c.get("/episodes").status_code == 401
    assert c.post("/connect",
                  json={"name": "ProdIntruder"}
                  ).status_code == 401
    assert c.post("/observe", json={
        "text": "the ferry crosses the river"}
        ).status_code == 401
finally:
    os.environ.pop("RENDER", None)
    os.environ["OWNER_KEY"] = _saved

print("security auth matrix OK")
