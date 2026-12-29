"""False-done gate, correction supersession, confidence
caps (Qazi blind 2026-12-29 classes; fresh fixtures only,
no blind-task material)."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te
from meaning import detect_correction


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# correction detection: explicit markers only
assert detect_correction(
    "correction: that was wrong, the ferry leaves from "
    "the north pier")["assertion"].startswith(
        "the ferry leaves")
assert detect_correction(
    "the depot is not in Milltown, it is in "
    "Riverton")["negated"] == "in milltown"
assert detect_correction(
    "the ferry leaves from the south pier") is None
assert detect_correction(
    "is the ferry leaving from the north pier?") is None

# correction override: stale belief never headlines, the
# corrected assertion does, at capped confidence
m = fresh([
    "a kettle boils faster when the lid is left open",
    "correction: that was wrong, a kettle boils faster "
    "with the lid closed because the lid traps heat"])
r = te.think_task_fast(
    m, "t", "my kettle is slow to boil and I always "
    "leave the lid open, what should I change?")
assert r["status"] == "done", r["status"]
assert "closed" in r["new_idea"], r["new_idea"]
assert "left open" not in r["new_idea"], r["new_idea"]
assert r["confidence"] <= 0.58, r["confidence"]
assert r["new_idea_provenance"]["tier"] == "correction"
assert not any("left open" in c
               for c in r["candidates"]), r["candidates"]
assert len(json.dumps(r)) < 15500

# correction recall: direct question gets the corrected
# answer, not an abstention and not the old belief
m = fresh([
    "the capital of the river valley district is "
    "Northgate town",
    "correction: the capital of the river valley "
    "district is not Northgate town, it is Southfield "
    "town"])
r = te.think_task_fast(
    m, "t", "which town is the capital of the river "
    "valley district?")
assert r["status"] == "done", (r["status"], r["new_idea"])
assert "southfield" in r["new_idea"].lower(), r["new_idea"]

# practical seeded mechanism still headlines done, but
# composed done without operative proof caps at 0.55
m = fresh([
    "students forget homework when it is announced at "
    "the last minute while bags are being packed",
    "writing homework on the board at the start of the "
    "lesson gives students time to copy it calmly"])
r = te.think_task_fast(
    m, "t", "students in a class keep forgetting their "
    "homework, how can the teacher fix this?")
assert r["status"] == "done", (r["status"], r["new_idea"])
assert r["confidence"] <= 0.55, r["confidence"]

# final gate unit checks over synthetic emit shapes:
# meta narration demotes hard, cue demotes to derived,
# restated assertion demotes, operative passes capped
m = fresh(["a fair die has six equal faces and each "
           "throw is separate from the last"])
base = {"status": "done", "confidence": 0.64,
        "candidates": [], "candidate_ranking": []}
r = te._final_done_gate(m, "hostel mess food waste", {
    **base, "new_idea": "without reducing anyone decides "
    "the channel for 'hostel', 'mess' and 'food' before "
    "content (association, strongest associates: hunger)"})
assert r["status"] == "low_confidence", r
assert r["new_idea"] == "" and r["confidence"] <= 0.35
assert r["low_confidence_reason"] and \
    "hostel" in r["low_confidence_reason"]

r = te._final_done_gate(
    m, "invent a use for stale bread at a bakery", {
        **base, "new_idea": "attach one small talk routine "
        "to the moment people already meet bread, using "
        "hunger as the signal"})
assert r["status"] in ("derived", "low_confidence"), r
assert r["confidence"] <= 0.4, r
assert r["low_confidence_reason"], r

r = te._final_done_gate(
    m, "I threw a six four times, is a six now unlikely "
    "on the next throw of the die?", {
        **base, "new_idea": "a fair die has six equal "
        "faces and each throw is separate from the last"})
assert r["status"] == "derived", r
assert "restates" in r["low_confidence_reason"], r

r = te._final_done_gate(m, "tank fill time", {
    **base, "confidence": 0.9,
    "new_idea": "net inflow fills the tank in 40 minutes",
    "operative": {"kind": "flow", "missing_slots": []}})
assert r["status"] == "done" and r["confidence"] <= 0.68, r
r = te._final_done_gate(m, "tank fill time", {
    **base, "confidence": 0.9,
    "new_idea": "net inflow fills the tank eventually",
    "operative": {"kind": "flow",
                  "missing_slots": ["inflow_rate"]}})
assert r["confidence"] <= 0.5, r

# derived / low_confidence caps hold whatever upstream said
r = te._final_done_gate(m, "anything", {
    "status": "derived", "confidence": 0.9,
    "new_idea": "Analogy hypothesis: x leads to y"})
assert r["confidence"] <= 0.5, r
r = te._final_done_gate(m, "anything", {
    "status": "low_confidence", "confidence": 0.9,
    "new_idea": ""})
assert r["confidence"] <= 0.35, r

print("false-done/correction gate OK")
