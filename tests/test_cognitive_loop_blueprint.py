"""Blueprint section 16 deterministic cognitive-loop test.

Fixture observations live ONLY in this test harness (never
seed/code), paired with a fresh-domain twin of the same
structure so passing cannot be fixture memorisation.
Twelve expected behaviours asserted as measurable checks,
plus contradiction, duplicate prevention, curiosity loop
prevention, failed-experiment learning, budget and
permission enforcement."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te


def run_loop(observations, objective, direct_word,
             distant_word):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    # 1. store all three observations
    ids, originals = [], {}
    for text in observations:
        r = m.observe(text, source="test")
        assert r.get("episode_id"), r
        ids.append(r["episode_id"])
        originals[r["episode_id"]] = m.store.inspect_memory(
            "episode", r["episode_id"])["text"]
    assert len(set(ids)) == 3

    loop = te.cognitive_loop(
        m, objective,
        {"status": "low_confidence", "confidence": 0.2,
         "inner_state": {}})
    memories = loop["memories"]
    # 2. direct retrieval of the directly relevant memory
    direct = [x for x in memories
              if x.get("retrieval_mode") == "direct"]
    assert any(direct_word in (x.get("words") or [])
               for x in direct), memories
    # 3. less-obvious but defensible association
    assoc = loop["distant_association"]
    assert assoc, loop
    distant = [x for x in memories
               if x.get("id") == assoc["memory_id"]]
    assert distant and distant_word in (
        distant[0].get("words") or []), assoc
    assert assoc["memory_id"] != assoc["direct_memory_id"]
    # 4. connection explained, structured
    assert assoc["bridge_path"] and assoc["relation_type"]
    assert "shared_entities" in assoc["why_connected"]
    assert 0 < assoc["confidence"] <= 1
    assert 0 < assoc["potential_usefulness"] <= 1
    # 5. several different candidates
    cands = loop["candidates"]
    assert len(cands) >= 3, cands
    div = loop["candidate_diversity"]
    assert div["distinct_moves"] >= 3, div
    assert div["mean_pairwise_distance"] > 0.2, div
    # duplicate prevention: identical composition merges
    again = te.compose_candidates(m, objective, memories)
    assert {c["candidate_id"] for c in again} == {
        c["candidate_id"] for c in cands}
    # 6. assumptions and unknowns identified
    for c in cands:
        assert c["assumptions"] and c["unknowns"], c
        assert c["source_memory_ids"], c
    # 7. promising direction investigated via dispatch
    dispatches = loop["dispatches"]["dispatches"]
    assert dispatches, loop["dispatches"]
    d = dispatches[0]
    assert d["kind"] == "research"
    assert d["research_performed"] is False
    assert d["budget"] and d["stop_rules"]
    assert "requires_approval" in d
    # 8. candidates evaluated with scorecard
    ev = loop["evaluation"]
    assert ev and ev["winner"], ev
    assert len(ev["scorecards"]) == len(cands)
    for card in ev["scorecards"]:
        for k in ("novelty", "usefulness", "feasibility",
                  "complexity", "cost", "reliability",
                  "evidence", "impact", "risks",
                  "limitations", "veto"):
            assert k in card, (k, card)
    # 9. small experiment proposed
    exp = loop["experiment_dispatch"]
    assert exp and exp.get("dispatch_id"), exp
    assert exp["hypothesis"] and exp["predicted_outcome"]
    # 10. simulated outcome flagged simulated, not real
    r = te.report_dispatch(
        m, exp["dispatch_id"], outcome="simulated success",
        worked=True, simulated=True,
        actual_outcome="simulated success")
    assert r["ok"] and r["simulated"] is True, r
    assert r["learning"]["counted_as_real"] is False
    assert r["research_performed"] is False
    # 11. derived memory updated (reflection from report)
    assert r["reflection_ids"], r
    refl = m.store.inspect_memory(
        "reflection", r["reflection_ids"][0])
    assert refl["derived_from"] == "simulated_dispatch", refl
    # research report-back updates derived memory for real
    r2 = te.report_dispatch(
        m, d["dispatch_id"], outcome="findings reported",
        worked=True, simulated=False,
        new_observations=[
            "smooth expansion signals state change in "
            "interface cards"],
        evidence_refs=["test-ref-1"])
    assert r2["ok"] and r2["learning"]["counted_as_real"], r2
    assert r2["reflection_ids"], r2
    # 12. original observations preserved byte-identical
    for eid, text in originals.items():
        now = m.store.inspect_memory("episode", eid)
        assert now["text"] == text, (eid, now, text)
    return m, loop


# --- section 16 fixture (test harness only) ---
m, loop = run_loop(
    ["A laptop and charger are noticed together on a desk",
     "An interesting website animation expands a card "
     "smoothly when clicked",
     "Someone is observed using a mobile application to "
     "track daily habits"],
    "Develop an interesting interaction concept for a new "
    "application",
    direct_word="animation", distant_word="charger")
print("section 16 fixture: 12 behaviours OK",
      loop["candidate_diversity"])

# --- fresh-domain twin, same structure ---
m2, loop2 = run_loop(
    ["A beekeeper and smoker are noticed together beside "
     "the hive",
     "An interesting harbour tide gauge rises smoothly "
     "with the water",
     "Someone is observed using a paper ledger to track "
     "daily honey jars"],
    "Develop an interesting interaction concept for a new "
    "beekeeping tool",
    direct_word="gauge", distant_word="ledger")
print("fresh-domain twin: 12 behaviours OK",
      loop2["candidate_diversity"])

# --- also-test list ---
# contradiction detection: both claims preserved + gap
m3 = Mind(Store(tempfile.mktemp(suffix=".db")))
m3.offline = True
m3.observe("sealant protects the wooden hull from salt water",
           source="test")
m3.observe("sealant does not protect the wooden hull in "
           "winter", source="test")
gaps = te.detect_gaps(m3, "sealant hull winter",
                      {"status": "done", "confidence": 0.8})
assert any(g["gap_type"] == "contradiction" for g in gaps), gaps
assert len(m3.store.recent_episodes(10)) >= 2
print("contradiction detection OK")

# curiosity loop prevention: dispatched gap refractory,
# re-asking does not re-queue it
q = te.exploration_queue(m3, "sealant hull winter",
                         {"status": "low_confidence",
                          "confidence": 0.2,
                          "inner_state": {}})
res = te.dispatch_research(m3, q, max_dispatches=1)
assert res["dispatches"], res
q2 = te.exploration_queue(m3, "sealant hull winter",
                          {"status": "low_confidence",
                           "confidence": 0.2,
                           "inner_state": {}})
assert all(g["signature"] != res["dispatches"][0][
    "gap_signature"] for g in q2["queue"]), q2
print("curiosity loop prevention OK")

# learning from failed experiment + no unchanged repeat
cand = loop["candidates"][0]
exp = te.propose_experiment(m, cand)
assert exp.get("dispatch_id"), exp
r = te.report_dispatch(m, exp["dispatch_id"],
                       outcome="no improvement", worked=False,
                       simulated=False,
                       actual_outcome="no improvement")
assert r["learning"]["procedure_updated"], r
again = te.propose_experiment(m, cand)
assert again.get("refused") == "repeat_unchanged", again
print("failed-experiment learning OK")

# budget enforcement: open-dispatch budget refuses excess
m4 = Mind(Store(tempfile.mktemp(suffix=".db")))
m4.offline = True
refused = None
for i in range(12):
    payload = te.build_dispatch(
        "research", [f"entity{i}"], [], [],
        hypothesis={"i": i}, approach="agent_research",
        budget_units=3.0)
    created = m4.store.create_dispatch(payload)
    if created.get("refused"):
        refused = created
        break
assert refused and refused["refused"] == "budget_exhausted", refused
print("budget enforcement OK", refused)

# permission enforcement: ambient/no-permission not stored;
# consequential dispatch carries approval flag, inert
# until approved
before = len(m4.store.recent_episodes(50))
r = m4.observe("a private conversation overheard at home",
               source="ambient", ambient=True)
assert r["encoding"] == "skipped", r
r = m4.observe("a secret note", source="test",
               permission=False)
assert r["encoding"] == "skipped", r
assert len(m4.store.recent_episodes(50)) == before
exp = te.propose_experiment(m, loop["candidates"][1],
                            consequential=True)
assert exp["requires_approval"] is True
assert exp["status"] == "awaiting_approval"
assert exp["executable"] is False
r = te.report_dispatch(m, exp["dispatch_id"], outcome="x",
                       worked=True, simulated=False)
assert r["refused"] == "awaiting_approval", r
print("permission enforcement OK")

# memory inspection/correction: original preserved
corr = m.store.correct_memory(
    "episode", 2, claim_entities=["animation", "card"],
    note="expansion is state feedback, not decoration")
assert corr["original_preserved"] is True, corr
assert "animation" in m.store.inspect_memory(
    "episode", 2)["text"]
print("memory correction OK", corr["correction_id"])
print("ALL section 16 cognitive loop tests passed")
