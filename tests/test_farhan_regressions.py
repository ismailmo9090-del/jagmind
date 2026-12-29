"""Farhan audit 2026-12-29 regression tests, fresh
wordings: tradeoff numeric parsing, roster cap/grammar,
epistemic span handling, dispatch deadline window."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind as d
import task_engine as te
from store import Store

# --- tradeoff: comma list must not eat the use criterion
r = d.structured_tradeoff(
    "Which heater should we choose? Heater A costs 9000, "
    "uses 3 units per hour, lasts 4 years. Heater B costs "
    "14000, uses 1 unit per hour, lasts 7 years. "
    "Electricity costs 8 per unit, running 1500 hours "
    "per year.")
assert r, r
crit = r["tradeoff"]["criteria"]
assert crit["use"] == {"heater a": 3.0, "heater b": 1.0}, crit
assert r["tradeoff"]["derived_annual_cost"], r["tradeoff"]
assert "uses" not in r["text"].split("cost:")[1][:40], r["text"]

# paired no-comma control: same criteria recovered
r2 = d.structured_tradeoff(
    "Which heater should we choose? Heater A costs 9000 "
    "and uses 3 units per hour and lasts 4 years. Heater "
    "B costs 14000 and uses 1 unit per hour and lasts 7 "
    "years.")
assert r2["tradeoff"]["criteria"]["use"] == {
    "heater a": 3.0, "heater b": 1.0}, r2
assert "9000 and" not in r2["text"], r2["text"]

# colon/labelled format
r3 = d.structured_tradeoff(
    "Which torch should we choose? Torch A: price 250, "
    "battery 6 hours, weight 1 kg; Torch B: price 400, "
    "battery 11 hours, weight 2 kg.")
assert r3, r3
assert r3["tradeoff"]["criteria"]["battery"] == {
    "torch a": 6.0, "torch b": 11.0}, r3

# for-price with mileage
r4 = d.structured_tradeoff(
    "Which cycle should we choose, Cycle A for 12000 "
    "with mileage 30 or Cycle B for 16000 with "
    "mileage 42?")
assert r4, r4
assert r4["tradeoff"]["criteria"]["cost"] == {
    "cycle a": 12000.0, "cycle b": 16000.0}, r4

# single-sided criterion surfaced, not silently dropped
r5 = d.structured_tradeoff(
    "Which fan should we choose? Fan A costs 2000 and "
    "uses 75 watts. Fan B costs 3500 and uses 35 watts "
    "and lasts 10 years.")
assert r5["tradeoff"]["single_sided_criteria"] == {
    "life": {"fan b": 10.0}}, r5
assert "one side only" in r5["text"], r5["text"]
assert any("life_for" in u
           for u in r5["tradeoff"]["unknowns"]), r5

# magnitude named in sensitivity
assert "differs" in r5["text"] and "x" in r5["text"], r5["text"]

# --- roster: stated cap of 2 is not overwritten to 1
ops = d.operator_candidates(
    "Make a roster: 6 guards, 5-day roster, 1 shift per "
    "day, at least 1 each shift, nobody works more than "
    "2 consecutive days.",
    d.problem_root("roster", ["guards"], []),
    ["guards", "roster"], [])
roster = [o for o in ops if "roster" in o["operator"]]
assert roster, ops
assert "cap of 2" in roster[0]["text"], roster[0]["text"]
assert "1 consecutive days" not in roster[0]["text"]
assert "1 shifts" not in roster[0]["text"]

# roster grammar: 1 seat / an evening
ops2 = d.operator_candidates(
    "Make a roster: 5 cooks, 4 evenings, exactly 1 each "
    "evening, each cook works at least once.",
    d.problem_root("roster", ["cooks"], []),
    ["cooks", "roster"], [])
roster2 = [o for o in ops2 if "roster" in o["operator"]]
assert roster2, ops2
assert "1 seat" in roster2[0]["text"], roster2[0]["text"]
assert "1 more seats" not in roster2[0]["text"]
assert "adding an evening" in roster2[0]["text"], \
    roster2[0]["text"]
assert "a evening" not in roster2[0]["text"]

# --- epistemic: time clause mints no physical move
bf = te._belief_files(
    "Kiran told Meena that the train leaves at six in "
    "the morning from platform two. Later the station "
    "announced to everyone that the train leaves at "
    "seven. Who knows when the train leaves?")
assert bf is None, bf
ea = te._epistemic_access(
    "Kiran told Meena that the train leaves at six in "
    "the morning from platform two. Later the station "
    "announced to everyone that the train leaves at "
    "seven. Who knows when the train leaves?")
assert ea and ea["superseded"], ea
assert ea["superseded"][0]["agent"] == "Meena", ea

# is-actually correction: residents + guard false belief,
# plural subject takes plural verb
ea2 = te._epistemic_access(
    "The water tank is actually empty. The guard told "
    "the residents that the water tank is full. Who "
    "holds a false belief?")
assert ea2 and "residents" in ea2["false_believers"], ea2
assert "the residents" in ea2["text"], ea2["text"]
assert "residents holds" not in ea2["text"], ea2["text"]
assert "empty" in ea2["fact"], ea2

# long location span kept; preposition preserved
bf2 = te._belief_files(
    "Priya put her blue notebook in the top shelf of "
    "the wooden cupboard near the window. Arun moved "
    "the blue notebook from the top shelf of the wooden "
    "cupboard to the study table beside the lamp while "
    "Priya was out. Where will Priya look for the "
    "notebook?")
assert bf2 and bf2["focal"]["false_belief"], bf2
assert "top shelf" in bf2["focal"]["believed_location"]
bf3 = te._belief_files(
    "Sara hid the spare key under the flower pot by "
    "the front steps. Tom moved the spare key inside "
    "the mailbox while Sara was away. Where will Sara "
    "look for the spare key?")
assert bf3 and bf3["focal"]["false_belief"], bf3
assert bf3["focal"]["believed_preposition"] == "under", bf3
assert bf3["focal"]["world_preposition"] == "in", bf3
head = te._belief_headline(bf3["focal"])
assert "under the flower pot" in head, head
assert "in inside" not in head, head
assert "in the mailbox" in bf3["focal"][
    "privileged_fact"], bf3

# --- dispatch: deadline_s=0 is a zero window
s = Store(tempfile.mktemp(suffix=".db"))
d0 = s.create_dispatch(
    {"signature": "zero-window", "kind": "research",
     "deadline_s": 0}, now=1000.0)
assert d0["deadline"] == 1000.0, d0

# approve after deadline re-applies the window
d1 = s.create_dispatch(
    {"signature": "late-approve", "kind": "research",
     "requires_approval": True, "deadline_s": 3600},
    now=1000.0)
assert d1["status"] == "awaiting_approval", d1
approved = s.approve_dispatch(d1["dispatch_id"],
                              now=1000.0 + 7200)
assert approved["status"] == "open", approved
assert approved["deadline"] == 1000.0 + 7200 + 3600, approved
_expired = s.expire_dispatches(now=1000.0 + 7201)
assert d1["dispatch_id"] not in _expired, \
    "approved dispatch expired immediately"

# approve before deadline still works
d2 = s.create_dispatch(
    {"signature": "early-approve", "kind": "research",
     "requires_approval": True, "deadline_s": 3600},
    now=2000.0)
approved2 = s.approve_dispatch(d2["dispatch_id"], now=2100.0)
assert approved2["status"] == "open", approved2
assert approved2["deadline"] == 2100.0 + 3600, approved2

print("farhan regressions OK")
