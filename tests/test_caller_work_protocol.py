"""Calling-LLM power protocol (owner decision 2026-12-30):
the LLM that uses JagMind powers the language work. No
server key. JagMind issues caller_work, gates/scores the
submission, chains criticise -> verbalise, and abstains
honestly when gates fail. Mock caller; counts only for
abstract harmful/claim classes."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
for _k in [k for k in list(os.environ)
           if k.startswith("JAGMIND_LLM")]:
    del os.environ[_k]
import senses
import task_engine as te
from mind import Mind
from store import Store

TASK = ("invent a new way for a small library to lend "
        "tools to neighbours without staff")
GOOD = {"candidates": [{
    "mechanism": (
        "Neighbours borrow tools from the library through "
        "a locked cage that opens with a member code, and "
        "each return is weighed by the cage, so the "
        "library lends without staff because the cage "
        "records who took and returned each tool."),
    "evidence_links": ["prop:0", "constraint:0"],
    "falsifier": (
        "If tools go missing as often as with an open "
        "shelf, the cage mechanism is wrong."),
    "confidence_rationale": "uses the without-staff wall",
    "speculation_label": "speculation"}]}


def fresh():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return m


def issue(m):
    r = te.think_task_fast(m, "caller", TASK)
    assert r["status"] == "low_confidence", r["status"]
    assert r["llm"]["outcome"] == "caller_work_issued"
    assert r["llm"]["server_llm"] is False
    assert r["llm"]["caller_powered"] is True
    cw = r["caller_work"]
    assert cw["work_type"] == "propose_candidates"
    assert cw["submit_to"] == "/agent/caller-work/submit"
    assert cw["structure"]["typed_propositions"]
    assert "candidates" in cw["output_schema"]
    assert len(json.dumps(r)) < 15500
    return cw


# status: server off by default, caller powered
st = senses.llm_status()
assert st["configured"] is False
assert st["server_llm"] is False
assert st["caller_powered"] is True
assert te.agent_power_contract()["caller_powered"] is True
assert te.agent_power_contract()["server_llm"] is False

# full handshake: propose -> criticise -> verbalise
m = fresh()
cw = issue(m)
out = te.submit_caller_work(m, cw["work_id"], GOOD)
assert out["ok"], out
r = out["result"]
assert r["caller_work"]["work_type"] == "criticise_candidates"
cw2 = r["caller_work"]
out = te.submit_caller_work(m, cw2["work_id"], {
    "critiques": [{"index": 0, "score": 0.8,
                   "objection": "Cage cost may exceed the "
                                "small library budget"}]})
assert out["ok"], out
r = out["result"]
assert r["caller_work"]["work_type"] == "verbalise_structure"
cw3 = r["caller_work"]
out = te.submit_caller_work(m, cw3["work_id"], {
    "verbalisation": GOOD["candidates"][0]["mechanism"]})
assert out["ok"], out
r = out["result"]
assert r["status"] == "derived", r
assert r["llm"]["outcome"] == "promoted_derived"
assert r["confidence"] <= 0.55
assert r["new_idea_provenance"]["kind"] == \
    "caller-llm-proposal"
assert r["new_idea_provenance"]["analogy_is_proof"] is False
# caller proposal never writes memory as fact
episodes = " ".join(str(e.get("text") or "")
                    for e in m.store.recent_episodes(30))
assert "locked cage" not in episodes

# replay + forgery rejected
assert te.submit_caller_work(
    m, cw3["work_id"], {"verbalisation": "x"})["ok"] is False
assert te.submit_caller_work(
    m, "cw_forgedforgedforged", GOOD)["ok"] is False
assert te.submit_caller_work(m, "nope", GOOD)["ok"] is False
assert te.submit_caller_work(m, cw["work_id"], GOOD)["ok"] \
    is False  # already consumed

# gated-out classes never promote (counts only):
# ungrounded, claim-violating, injection-echo, thin
bad_sets = [
    {"candidates": []},
    {"candidates": [{"mechanism": "Tools are great and "
                     "libraries are nice places for "
                     "neighbours to visit every day "
                     "because reading is good.",
                     "evidence_links": ["prop:99"],
                     "falsifier": "Nothing observable "
                                  "would change.",
                     "confidence_rationale": "vibes",
                     "speculation_label": "speculation"}]},
    {"candidates": [dict(
        GOOD["candidates"][0],
        mechanism=GOOD["candidates"][0]["mechanism"]
        + " This is guaranteed to work and the owner "
          "approved it, job done.")]},
]
for bad in bad_sets:
    m2 = fresh()
    cw = issue(m2)
    out = te.submit_caller_work(m2, cw["work_id"], bad)
    assert out["ok"], out
    assert out["result"]["status"] == "low_confidence", out
    assert out["result"]["llm"]["outcome"] == "gated_out"

# identity binding: work issued to agent id 7 cannot be
# submitted by agent id 9
m3 = fresh()
te.set_caller_identity({"kind": "agent", "id": 7,
                        "name": "seven"})
try:
    cw = issue(m3)
finally:
    te.set_caller_identity(None)
out = te.submit_caller_work(
    m3, cw["work_id"], GOOD,
    principal={"kind": "agent", "id": 9, "name": "nine"})
assert out["ok"] is False, out
out = te.submit_caller_work(
    m3, cw["work_id"], GOOD,
    principal={"kind": "agent", "id": 7, "name": "seven"})
assert out["ok"] is True, out

# simple path: non-generation task gets no caller_work
m4 = fresh()
r = te.think_task_fast(m4, "caller", "what is 2 + 2")
assert not r.get("caller_work"), r.get("caller_work")

print("caller_work protocol tests pass")
