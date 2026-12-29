"""Payload honesty round 2 (Farhan + Mahnoor F7):
language_sense_task contract text and honesty flags
survive compaction under the cap; dispatch survives a
tight budget deterministically. Fresh wordings."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te

# synthetic grown payload: contract text intact, cap held
contract = te.language_sense_task_text(
    "sceptic objection unaddressed for the ferry rota")
big = {
    "status": "derived", "confidence": 0.45,
    "new_idea": "Derived transfer hypothesis for the "
                "ferry rota: wardens apply the seeded "
                "lighthouse pattern to sailings.",
    "mind_says": "x " * 400,
    "low_confidence_reason": "analogy hypothesis, "
                             "not evidenced",
    "language_sense_task": contract,
    "agent_power": {
        **te.agent_power_contract(),
        "dispatches": [{"kind": "research",
                        "detail": "d " * 500}
                       for _ in range(20)]},
    "idea_development": {
        "developed_ideas": [{
            "candidate_id": "c1", "move": "combination",
            "speculation_is_fact": False,
            "analogy_is_proof": False,
            "components": ["c " * 300] * 10}],
        "speculation_is_fact": False,
        "analogy_is_proof": False},
    "analogy": {"tier": "mechanism",
                "analogy_is_proof": False,
                "headline": "h " * 300},
    "world": {"simulated": True,
              "is_measurement": False,
              "speculation_is_fact": False,
              "blob": "w " * 3000},
    "hypotheses": [{"cause": "c " * 200,
                    "simulated": True, "status": "open",
                    "confidence": 0.4}
                   for _ in range(50)],
    "inner_state": {
        "warnings": ["hypothesis only, not a lived "
                     "fact: the ferry pattern is "
                     "speculation, not evidence "
                     + "w " * 200],
        "associations": [{"word": f"w{i}",
                          "why": "y " * 200,
                          "memory_ids": [i]}
                         for i in range(200)],
        "idea_skeletons": [{"mechanism": "m " * 300,
                            "first_step": "f " * 300}
                           for _ in range(30)]},
    "candidates": ["cand " * 100]}
out = te._enforce_payload_cap(big)
assert len(json.dumps(out)) <= 15500, len(json.dumps(out))
assert out["language_sense_task"] == contract
assert "sceptic objection" in out["language_sense_task"]
blob = json.dumps(out)
assert '"speculation_is_fact": false' in blob, blob[-500:]
assert '"analogy_is_proof": false' in blob
warn = (out.get("inner_state") or {}).get("warnings") or []
assert warn and "not a lived fact" in warn[0], warn

# compact projections carry the flags directly
dev = te._compact_idea_development({
    "developed_ideas": [{
        "candidate_id": "c9", "move": "combination",
        "how_to_achieve": {"maturity": "idea",
                           "components": ["x"],
                           "cost": {"known": False}},
        "critical_evaluation": {"verdict": "revise"},
        "unknowns": [],
        "speculation_is_fact": False}],
    "discovery_record": None})
assert dev["speculation_is_fact"] is False
assert dev["developed_ideas"][0][
    "speculation_is_fact"] is False
assert dev["developed_ideas"][0][
    "analogy_is_proof"] is False

# dispatch under a 60ms budget, repeatedly: mandatory
# gap/dispatch stages are not afford-gated away
for trial in range(5):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    m.observe("the tram depot gate opens for night "
              "trams every evening", source="test")
    loop = te.cognitive_loop(
        m, "What is the tram depot signal rule?",
        {"status": "low_confidence", "confidence": 0.2,
         "inner_state": {}}, budget_s=0.06)
    assert loop["dispatches"]["dispatches"], (
        trial, loop["skipped_stages"])
    assert loop["curiosity"]["queue"], trial

print("payload honesty round2 OK")
