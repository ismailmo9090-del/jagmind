"""Applied correction override (fresh domains/shapes):
lead-clause stale check, tail-append adversarial,
paraphrase, correction-of-correction, no-hijack,
JTMS-lite OUT propagation."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# applied scenario: replacement leads, stale never does
m = fresh([
    "students learn spelling best by copying each word "
    "twenty times in a row",
    "correction: copying a word twenty times teaches "
    "little, trying to recall the spelling from memory "
    "and then checking builds lasting spelling"])
r = te.think_task_fast(
    m, "t", "my students copy each spelling word twenty "
    "times but still forget the spellings in tests, how "
    "should practice change?")
assert r["status"] == "done", (r["status"], r["new_idea"])
assert "recall" in r["new_idea"], r["new_idea"]
assert "best by copying" not in r["new_idea"]
assert r["new_idea_provenance"]["tier"] == "correction"
assert r["new_idea_provenance"]["superseded_status"] == "out"
assert r["new_idea_provenance"]["superseded_belief"]
assert len(json.dumps(r)) < 15500

# tail-append adversarial at the gate itself: stale lead
# + endorsing success criterion + correction at the tail
m = fresh([
    "a bicycle chain should be soaked in thick oil every "
    "day so it never runs dry",
    "correction: soaking a bicycle chain in thick oil "
    "every day attracts grit that grinds the chain, a "
    "thin oil film wiped clean protects the chain"])
r = te._correction_gate(m, "bicycle chain thick oil care", {
    "status": "done", "confidence": 0.55,
    "new_idea": "A bicycle chain should be soaked in "
    "thick oil every day so it never runs dry. Count it "
    "by whether the chain stays soaked in thick oil. "
    "Soaking attracts grit that grinds the chain and a "
    "thin oil film wiped clean protects it.",
    "mind_says": "", "candidates": []})
assert "thin oil" in r["new_idea"], r["new_idea"]
assert not r["new_idea"].lower().startswith(
    "a bicycle chain should be soaked"), r["new_idea"]

# negated mention beside correction is reporting, passes
r = te._correction_gate(m, "bicycle chain thick oil care", {
    "status": "done", "confidence": 0.5,
    "new_idea": "A thin oil film wiped clean protects "
    "the chain; soaking in thick oil is not protection, "
    "it attracts grit.",
    "mind_says": "", "candidates": []})
assert r["status"] == "done" and "thin oil" in r["new_idea"]

# correction of correction: latest explicit correction wins
m = fresh([
    "the ferry to the island leaves from the south pier",
    "correction: the ferry to the island leaves from "
    "the north pier",
    "correction: the ferry to the island leaves from "
    "the east pier since the north pier closed"])
r = te.think_task_fast(
    m, "t", "which pier does the ferry to the island "
    "leave from?")
assert "east pier" in r["new_idea"].lower(), r["new_idea"]
assert "south pier" not in r["new_idea"].lower()

# unrelated task sharing bare anchors is not hijacked
m = fresh([
    "a phone battery lasts longer if you drain it fully "
    "every night before charging",
    "correction: draining a lithium phone battery fully "
    "every night wears it out faster, keeping the charge "
    "between a fifth and four fifths protects the battery"])
r = te.think_task_fast(
    m, "t", "what time does the phone battery repair "
    "shop near the station open in the morning?")
assert "fifth" not in (r["new_idea"] or ""), r["new_idea"]

# JTMS-lite: relations justified only by the stale
# episode are OUT of retrieval; ledger keeps both sides
m = fresh([
    "thick oil protects a bicycle chain from grit",
    "correction: thick oil attracts grit to a bicycle "
    "chain, a thin wiped film protects the chain"])
rows = m.store.typed_relations(["oil", "chain"])
evs = [str(x.get("evidence") or "") for x in rows]
assert not any(e.startswith("thick oil protects")
               for e in evs), evs
corr = m.store.corrections()[-1]
assert corr["kind"] == "revision"
assert corr["superseded"] and \
    corr["superseded"][0]["status"] == "out"
assert m.store.out_episode_ids()

# derived reflection justified only by OUT episode stops
# surfacing; one with other support still surfaces
m = fresh([
    "copying words twenty times builds spelling memory",
    "correction: recalling spelling from memory builds "
    "spelling, copying words twenty times teaches little"])
out_ids = list(m.store.out_episode_ids())
assert out_ids
m.store.save_reflection(
    claim_entities=["spelling", "copying"],
    claim_relations=[{"a": "copying", "rel": "cause",
                      "b": "spelling"}],
    evidence_ids=out_ids, confidence=0.5,
    derived_from="test", scope_words=["spelling"])
assert not m.store.reflections_for(["spelling"]), \
    m.store.reflections_for(["spelling"])

print("correction override round OK")
