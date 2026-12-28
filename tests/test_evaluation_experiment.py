"""Stage 7 evaluation + experimentation (sections 11/12).
Fresh domain: fish-market cold room. Scorecard veto beats
novelty, duplicate candidates merge, critic slots name the
weakest assumption, failed experiment teaches procedure
memory and cannot repeat unchanged."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te

m = Mind(Store(tempfile.mktemp(suffix=".db"))); m.offline = True
for t in ["ice blocks keep fish cold in the market cold room",
          "shade cloth reduces heat on the harbour stalls",
          "night deliveries avoid the midday heat for fish"]:
    m.observe(t, source="test")
task = "Reduce spoilage in the fish market cold room"
memories = m.store.recall("fish cold room spoilage", limit=8)
assert memories, "no memories recalled"
cands = te.compose_candidates(m, task, memories)
assert len(cands) >= 3, cands
div = te.candidate_diversity(cands)
assert div["distinct_moves"] >= 3, div
assert div["mean_pairwise_distance"] > 0.2, div
for c in cands:
    assert c["assumptions"] and c["unknowns"], c
    assert c["source_memory_ids"], c
    assert c["bridge"]["bridge_path"], c
print("candidates OK", div)

# duplicate prevention: same composition, same signatures
again = te.compose_candidates(m, task, memories)
assert {c["candidate_id"] for c in again} == {
    c["candidate_id"] for c in cands}

ev = te.evaluate_candidates(m, cands, task, memories)
for card in ev["scorecards"]:
    for k in ("novelty", "usefulness", "feasibility",
              "complexity", "cost", "reliability",
              "evidence", "impact", "risks", "limitations"):
        assert k in card, (k, card)
    assert card["novelty_scope"] == "relative_to_jagmind_memory"
assert ev["winner"], ev
print("scorecards OK winner", ev["winner"][:8])

# feasibility veto: forbidden entity beats novelty
bad = dict(cands[0])
bad["entities"] = list(cands[0]["entities"]) + ["generator"]
bad["candidate_id"] = "badcand"
ev2 = te.evaluate_candidates(m, [bad] + cands, task,
                             memories,
                             forbidden=["generator"])
bad_card = [c for c in ev2["scorecards"]
            if c["candidate_id"] == "badcand"][0]
assert bad_card["veto"] and bad_card["veto_reason"] == "forbidden_entity"
assert ev2["ranking"][-1] == "badcand", ev2
print("veto OK")

winner = [c for c in cands
          if c["candidate_id"] == ev["winner"]][0]
card = [c for c in ev["scorecards"]
        if c["candidate_id"] == ev["winner"]][0]
critic = te.critic_slots(winner, card)
assert critic["weakest_assumption"], critic
assert critic["missing_evidence"], critic
assert critic["validation_experiment"], critic
improved = te.improve_candidate(m, winner, critic)
assert improved["version_of"] == winner["candidate_id"]
assert improved["candidate_id"] != winner["candidate_id"]
print("critic + preserved versions OK")

# experiment: consequential needs approval, not executable
exp = te.propose_experiment(m, winner, consequential=True)
assert exp["status"] == "awaiting_approval", exp
assert exp["executable"] is False
r = te.report_dispatch(m, exp["dispatch_id"], outcome="done",
                       worked=True, simulated=False)
assert r["refused"] == "awaiting_approval", r
m.store.approve_dispatch(exp["dispatch_id"])
r = te.report_dispatch(m, exp["dispatch_id"],
                       outcome="spoilage unchanged",
                       worked=False, simulated=False,
                       actual_outcome="spoilage unchanged")
assert r["ok"] and r["learning"]["procedure_updated"], r
procs = m.store.procedures_for(winner["entities"], limit=5)
assert any(p["failure_count"] >= 1 and p["failure_cases"]
           for p in procs), procs
print("failed experiment -> procedure memory OK")

# same failure not repeated unchanged
exp2 = te.propose_experiment(m, winner, consequential=True,
                             approved=True)
assert exp2.get("refused") == "repeat_unchanged", exp2
# changed approach (different move candidate) is allowed
other = [c for c in cands
         if c["candidate_id"] != winner["candidate_id"]][0]
exp3 = te.propose_experiment(m, other)
assert exp3.get("dispatch_id"), exp3
print("repeat-failure refusal OK")
print("ALL evaluation/experiment tests passed")
