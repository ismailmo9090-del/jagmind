"""Phase 2 latency bench (Stage 16): fixed task set,
cognitive_loop p95. Not a test (no asserts on timing);
run manually, record numbers in the research doc.
Baseline at 0831cf6 on the same set/machine:
median 4.2ms, p95 4.8ms, max 13.4ms (n=15, first run cold).
"""
import os, statistics, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te

TASKS = [
    "Develop a new application concept for habit tracking",
    "Research which approach is better for cold storage, "
    "compare sources",
    "What is the capital of France?",
    "Design a system with capacity 100 units and demand "
    "30 units per hour without network access",
    "Invent a concept combining a tide gauge with a "
    "ledger to track harbour fees"]
SPEC = {
    "entities": [
        {"id": "tank", "properties": {"level": {
            "value": 100, "source": "stated",
            "role": "capacity"}}},
        {"id": "demand", "properties": {"amount": {
            "value": 30, "source": "stated",
            "role": "demand"}}}],
    "actions": [{"id": "serve",
                 "preconditions": [{
                     "entity": "tank", "property": "level",
                     "op": ">=", "value": 30}],
                 "effects": [{
                     "entity": "tank", "property": "level",
                     "op": "sub", "value": 30}]}],
    "constraints": [{"id": "never_empty", "entity": "tank",
                     "property": "level", "op": ">=",
                     "value": 0}],
    "plan": [{"action": "serve", "repeat": 2}]}

times, sim_times = [], []
for rep in range(3):
    for task in TASKS:
        m = Mind(Store(tempfile.mktemp(suffix=".db")))
        m.offline = True
        m.observe("tide gauge rises with harbour water and "
                  "ledger tracks fees", source="test")
        m.observe("cold storage ice keeps fish cold in "
                  "market room", source="test")
        t0 = time.monotonic()
        loop = te.cognitive_loop(
            m, task,
            {"status": "low_confidence", "confidence": 0.2,
             "inner_state": {}})
        dt = (time.monotonic() - t0) * 1000
        times.append(dt)
        print(rep, loop["controller"]["task_class"],
              round(dt, 1), "sim_ms",
              loop["latency"]["simulation_ms"])
for rep in range(5):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    t0 = time.monotonic()
    out = te.simulate_world_spec(m, spec=SPEC)
    dt = (time.monotonic() - t0) * 1000
    sim_times.append(dt)
    print("world_simulate", rep, round(dt, 2), "ms",
          out["simulation"]["comparison"]["robustness"])
times.sort()
print("loop n", len(times), "median",
      round(statistics.median(times), 1), "p95",
      round(times[int(0.95 * len(times)) - 1], 1),
      "max", round(times[-1], 1))
print("world_simulate median",
      round(statistics.median(sim_times), 2), "ms")
