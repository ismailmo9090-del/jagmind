"""Night cycle 3C: grounding/source-monitoring surface contract,
canonical counts, redaction, sense word-list honesty.
Run: python3 test_grounding_api.py (needs fastapi+httpx)."""
import os, tempfile

_db = tempfile.mktemp(suffix=".db")
os.environ["DB_PATH"] = _db
os.environ["OWNER_KEY"] = "test-owner"
from store import Store
_s = Store(_db)
_s.set_state("corpus_version", 999)  # no corpus ingest in tests
_s.db.close()

import api
from fastapi.testclient import TestClient
c = TestClient(api.app, raise_server_exceptions=False)
api.mind.observe("rain helps crops grow in wet fields",
                 source="test")

# --- canonical counts: status/graph/graph-full agree exactly
st = c.get("/status").json()
g = c.get("/graph?limit=5").json()
gf = c.get("/graph/full").json()
assert st["counts"]["nodes"] == g["total_nodes"] \
    == gf["total_nodes"], (st["counts"], g, gf["total_nodes"])
assert st["counts"]["edges"] == g["total_edges"] \
    == gf["total_edges"]
assert st["words"] == st["counts"]["nodes"]
assert gf["drawn_nodes"] == len(gf["names"])
assert gf["drawn_edges"] == len(gf["edges"]) // 3
assert "raw_nodes" in st["counts"]
# keyless graph node internals redacted, owner sees them
assert set(g["nodes"][0]) <= {"name", "field", "visits",
                              "connections"}, g["nodes"][0]
go = c.get("/graph?limit=5",
           headers={"x-owner-key": "test-owner"}).json()
assert "support" in go["nodes"][0], go["nodes"][0]
print("canonical counts OK", st["counts"]["nodes"],
      st["counts"]["edges"])

# --- silent gate-failed telemetry is withheld, reason present
_telemetry = ("Tea shows 5 neighbours scanned and budget "
              "shows 4, yet customers--budget at 1.23, "
              "support 37, 85 visits behind customers")
api.mind.imagine = lambda seed=None, **_kw: {
    "idea": _telemetry, "thought": _telemetry,
    "chain": ["tea", "budget"], "silent": True,
    "gate": {"ok": False, "reasons": ["ungrounded evidence"]},
    "silent_reason": None, "simulation": None,
    "person_model": None, "method": "imagine",
    "form": "question", "evidence": "[ungrounded] x",
    "consequence": None, "feelings": "calm"}
j = c.get("/imagine?seed=tea").json()
assert j["emitted"] is False and j["status"] == "silent", j
assert j["thought"] == "" and j["idea"] == "", j
assert "ungrounded evidence" in j["silent_reason"], j
assert j["withheld"]["telemetry"] is True
assert "withheld_thought" not in j  # keyless never ships it
jo = c.get("/imagine?seed=tea",
           headers={"x-owner-key": "test-owner"}).json()
assert jo["withheld_thought"] == _telemetry
assert j["simulation"]["label"] == "none"
assert j["person_model"]["person"] is None
assert j["source_monitoring"]["origin"] in (
    "book_only", "ungrounded", "recalled_lived")
assert j["grounding"]["words"], j["grounding"]
print("silent telemetry withheld OK", j["silent_reason"])

# --- emitted imagine: idea distinct from thought, sim surfaced
api.mind.imagine = lambda seed=None, **_kw: {
    "idea": "Rain reaches fields and crops answer.",
    "thought": "Rain reaches fields and crops answer.",
    "chain": ["rain", "crops"], "silent": False,
    "gate": {"ok": True, "reasons": []},
    "silent_reason": None,
    "simulation": {"label": "simulated", "lived": False,
                   "fragments": [{"words": ["rain"]}]},
    "person_model": None, "method": "imagine",
    "form": "scene", "evidence": "[simulated, not lived] rain",
    "consequence": "try watering before the rain and compare",
    "feelings": "curious"}
j = c.get("/imagine?seed=rain").json()
assert j["emitted"] is True and j["idea"] != j["thought"], j
assert j["idea_status"] == "consequence_of_thought"
assert j["simulation"]["label"] == "simulated"
assert j["source_monitoring"] == {
    "origin": "simulated", "lived": False,
    "evidence_tag": "[simulated, not lived]",
    "method": "imagine", "form": "scene", "emitted": True}
assert j["grounding"]["lived_words"] >= 1, j["grounding"]
print("emitted imagine OK", j["idea"])

# --- think steps capped and reported
api.mind.wander = lambda seed=None, steps=5: {
    "thought": "Rain reaches fields.", "chain": ["rain"],
    "silent": False, "gate": {"ok": True, "reasons": []},
    "silent_reason": None, "simulation": None,
    "person_model": None, "method": "walk", "form": "claim",
    "evidence": "[lived] rain", "feelings": "calm"}
j = c.get("/think?seed=rain&steps=99").json()
assert j["steps_requested"] == 99 and j["steps_capped"] == 12

# --- activation redaction keyless, full for owner
api._record_activation("some-agent", "secret task text",
                       {"activated": ["rain"],
                        "new_idea": "secret idea",
                        "inner_state": {}})
a = c.get("/activation").json()
assert a["task"] == a["idea"] == a["agent"] == "", a
assert a["activated"] == ["rain"] and a["redacted"]
ao = c.get("/activation",
           headers={"x-owner-key": "test-owner"}).json()
assert ao["agent"] == "some-agent" and ao["task"]
print("activation redaction OK")

# --- sense word lists match their counts
import senses
from mind import Mind
_m = Mind(Store(tempfile.mktemp(suffix=".db")))
_m.offline = True
_saved = senses.SENSES
try:
    senses.SENSES = [lambda: ("news", [
        "harbour festival lanterns visitors market gardens "
        "river bridges farmers harvest orchards meadows "
        "villages mountains forests oceans deserts islands "
        "valleys glaciers waterfalls canyons prairies"])]
    r = senses.run_sense(_m, 0)
finally:
    senses.SENSES = _saved
assert len(r["learned_words"]) == min(
    15, r["learned_words_total"]), r
assert r["learned_words_truncated"] == \
    (r["learned_words_total"] > 15)
assert len(r["learned_words"]) == \
    len(set(r["learned_words"]))
assert r["words"] and r["chain"]
print("sense word lists OK", r["learned_words_total"],
      "learned,", len(r["words"]), "sensed")
print("ALL GROUNDING API TESTS OK")
