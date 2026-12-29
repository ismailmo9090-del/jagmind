"""Headline fix round 2 (Mahnoor F5/F6/F8, Daniyal
applied correction): no tail-frame filler on a done
headline, transfer headlines never quote source clauses
and unbound mappings abstain, applied/scenario correction
surfaces, question episodes are never superseded.
Fresh wordings throughout."""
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


# F5: tail-frame filler sentence dropped from a
# substantive headline; a frame-only headline is left
# for the false-done demotion to see
assert te._strip_tail_frame(
    "A thin wiped film shields the chain from grit. "
    "Chain moving while the rest stays put separates "
    "this from noise.") == \
    "A thin wiped film shields the chain from grit."
assert "stays put" in te._strip_tail_frame(
    "Chain moving while the rest stays put separates "
    "this from noise.")

# F5 end to end: correction headline carries no filler
m = fresh([
    "soaking a saw blade in thick grease every night "
    "keeps rust away from the teeth",
    "correction: thick grease on a saw blade traps grit "
    "against the teeth, a thin wiped oil film keeps "
    "rust off the blade"])
r = te.think_task_fast(
    m, "t", "my saw blade sits in thick grease every "
    "night but the teeth still dull, how should blade "
    "care change?")
assert r["status"] == "done", (r["status"], r["new_idea"])
assert "thin" in r["new_idea"], r["new_idea"]
assert "stays put" not in r["new_idea"]
assert "separates this from noise" not in r["new_idea"]

# Daniyal: applied/scenario phrasings surface the
# correction, provenance tier correction, never a
# garbled skeleton done
m = fresh([
    "watering tomato seedlings at noon in hot sun "
    "helps them grow faster",
    "correction: watering tomato seedlings at noon "
    "scorches their leaves, watering at dawn lets "
    "roots drink before the heat"])
for task in (
        "A gardener waters tomato seedlings at noon "
        "every hot day and the leaves look scorched. "
        "What should she change in her routine?",
        "Scenario: tomato seedlings in hot sun, "
        "watering at noon, leaves scorched. Plan the "
        "watering routine for the gardener."):
    r = te.think_task_fast(m, "t", task)
    assert r["status"] == "done", (task, r["status"],
                                   r["new_idea"])
    assert "dawn" in r["new_idea"], r["new_idea"]
    assert r["new_idea_provenance"]["tier"] == \
        "correction", r["new_idea_provenance"]
    assert "stays put" not in r["new_idea"]

# F6: transfer headline names target + moves, never
# quotes a source clause; source text is evidence only
m = fresh([
    "in a beehive, scout bees mark a rich flower patch "
    "and more bees follow the marked route",
    "in a beehive, a route to a poor flower patch "
    "fades when scout bees stop marking it",
    "bees returning with nectar recruit nestmates, so "
    "effort concentrates where the reward is highest"])
r = te.think_task_fast(
    m, "t", "apply the beehive pattern to a school "
    "library: how should librarians decide which book "
    "displays to keep and which to drop?")
assert r["status"] == "derived", (r["status"],
                                  r["new_idea"])
head = r["new_idea"].lower()
assert "school library" in head and "librarians" in head
assert "analogy is not proof" in head
for leak in ("flower patch", "nectar", "nestmates",
             "scout bees", "rich flower"):
    assert leak not in head, (leak, head)
ev = r.get("source_mechanism_evidence") or []
assert ev and any("beehive" in e for e in ev), ev
assert r["new_idea_provenance"]["analogy_is_proof"] \
    is False
assert len(json.dumps(r)) < 15500

# F6: unbound mapping (no person subject in the target)
# abstains instead of garbling a headline
m = fresh([
    "panic spreads through a crowd when exits narrow "
    "and people push toward one door",
    "a crowd calms when wardens open side gates and "
    "guide people in small groups"])
r = te.think_task_fast(
    m, "t", "apply the panic pattern to a group: how "
    "should the group decide?")
assert "panic runs" not in r["new_idea"].lower()
assert not (r["status"] == "derived"
            and r["new_idea_provenance"].get(
                "status_kind") == "seeded_composition"), \
    r["new_idea"]

# F8: a question episode is never marked superseded
m = fresh([
    "how often should the harbour ferry carry "
    "passengers across the river?",
    "the harbour ferry carries passengers across the "
    "river every morning",
    "correction: the harbour ferry carries freight "
    "across the river at night and passengers only in "
    "the morning"])
corr = m.store.corrections()[-1]
texts = [s["text"] for s in corr["superseded"]]
assert texts and not any(t.strip().endswith("?")
                         for t in texts), texts
assert 1 not in m.store.out_episode_ids()

print("headline fix round2 OK")
