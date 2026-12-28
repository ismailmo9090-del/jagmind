"""Stage 8 controller (section 13) + observability (14) +
latency budgets. Fresh domain: bakery operations. Simple
recall pays retrieval only; creative gets candidates +
critique; research gets dispatch; tiny budget -> partial
incumbent with skipped stages named."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te

m = Mind(Store(tempfile.mktemp(suffix=".db"))); m.offline = True
for t in ["the bakery oven heats unevenly near the door",
          "morning dough rises faster beside the warm oven",
          "customers queue at the bakery counter at dawn"]:
    m.observe(t, source="test")

simple = te.classify_task("What is the bakery oven temperature?")
assert simple["task_class"] == "simple_recall", simple
assert simple["operation_plan"] == ["retrieve", "respond"]
creative = te.classify_task(
    "Design a new concept for the bakery morning queue")
assert creative["task_class"] == "creative", creative
assert "imagine_candidates" in creative["operation_plan"]
assert "critique" in creative["operation_plan"]
research = te.classify_task(
    "Research and compare oven insulation options")
assert research["task_class"] == "research", research
assert "explore_dispatch" in research["operation_plan"]
print("routing classes OK")

# simple loop: no candidates, no dispatch, cheap
loop = te.cognitive_loop(m, "What is the bakery oven heat?",
                         {"status": "done", "confidence": 0.8})
assert loop["candidates"] == [], loop["candidates"]
assert loop["dispatches"]["dispatches"] == []
assert loop["observability"]["task_class"] == "simple_recall"
print("simple retrieval-only OK")

# creative loop: candidates + evaluation + critic + dispatch
loop = te.cognitive_loop(
    m, "Design a new concept for the bakery morning queue",
    {"status": "low_confidence", "confidence": 0.2,
     "inner_state": {}})
assert len(loop["candidates"]) >= 3, loop["candidates"]
assert loop["evaluation"]["winner"], loop["evaluation"]
assert loop["critic"]["weakest_assumption"], loop["critic"]
obs = loop["observability"]
for k in ("memories_retrieved_ids",
          "why_connection_generated",
          "exploration_questions_selected",
          "candidate_evaluation",
          "controller_choice_reason",
          "what_changed_after_experiment", "stages_ms"):
    assert k in obs, (k, obs)
assert obs["memories_retrieved_ids"], obs
assert loop["latency"]["stages_ms"], loop["latency"]
print("creative loop + observability OK",
      loop["candidate_diversity"])

# tiny budget: incumbent-first partial, stages skipped named
loop = te.cognitive_loop(
    m, "Design a new concept for the bakery morning queue",
    {"status": "low_confidence", "confidence": 0.2,
     "inner_state": {}}, budget_s=0.001)
assert loop["partial"] is True, loop
assert loop["skipped_stages"], loop
print("partial incumbent OK", loop["skipped_stages"])

# _timed enforces: past-deadline work is not started
dl = te._Deadline(0.001)
time.sleep(0.01)
ran = []
out = te._timed(lambda: ran.append(1) or "ran", 1,
                default="skipped", deadline=dl)
assert out == "skipped" and ran == [], (out, ran)
dl2 = te._Deadline(5)
out = te._timed(lambda: "ran", 1, deadline=dl2)
assert out == "ran"
print("_timed budget enforcement OK")

# full task response carries controller + observability
r = te.think_task_fast(
    m, "test", "Design a new concept for the bakery queue")
assert r["controller"]["task_class"] == "creative", r.get("controller")
assert r["observability"]["operation_plan"], r.get("observability")
assert "dispatches" in r["agent_power"], r["agent_power"].keys()
assert r["latency"]["controller_stages_ms"] is not None
print("task response controller fields OK", r["status"])
print("ALL controller routing tests passed")
