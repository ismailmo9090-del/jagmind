"""Cross-domain transfer (fresh shapes): derived-transfer
headlines land on named target entities, source segment
excluded from target frame, fixation/analogy_is_proof
retained, mechanism bar not loosened."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te


def fresh(seeds):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# frame: source words are not target entities; stated
# target relations exist
f = te._analogy_target_frame(
    "apply the beehive pattern to a school library: how "
    "should librarians decide which book displays to keep?",
    "apply beehive pattern school library librarians "
    "decide book displays keep".split(), {})
ids = [e["id"] for e in f["entities"]]
assert "beehive" not in ids, ids
assert "librarians" in ids and "library" in ids, ids
assert f["relations"], f
assert f["source_words"] == ["beehive"]

# seeded transfer lands on target, derived, hedged
m = fresh([
    "in a beehive, scout bees mark a rich flower patch "
    "and more bees follow the marked route",
    "in a beehive, a route to a poor flower patch fades "
    "when scout bees stop marking it",
    "bees returning with nectar recruit nestmates, so "
    "effort concentrates where the reward is highest"])
r = te.think_task_fast(
    m, "t", "apply the beehive pattern to a school "
    "library: how should librarians decide which book "
    "displays to keep and which to drop?")
assert r["status"] == "derived", (r["status"], r["new_idea"])
head = r["new_idea"].lower()
assert "school library" in head and "librarians" in head
assert "apply pattern" not in head  # no garbled target
assert "analogy is not proof" in head
assert r["confidence"] <= 0.5
assert r["new_idea_provenance"]["analogy_is_proof"] is False
assert len(json.dumps(r)) < 15500

# teach-about phrasing also transfers at derived tier
m = fresh([
    "tree roots spread toward moist soil and grow "
    "thicker where water is plentiful",
    "tree roots stop growing into dry soil where no "
    "water is found",
    "a tree sends more roots where water is found, so "
    "supply follows the discovered resource"])
r = te.think_task_fast(
    m, "t", "what does the tree root pattern teach a "
    "vegetable seller about deciding where to place "
    "stalls in a town?")
assert r["status"] == "derived", (r["status"], r["new_idea"])
head = r["new_idea"].lower()
assert "seller" in head and "stalls" in head, head

# no seeded givens: no invented transfer
m = fresh([])
r = te.think_task_fast(
    m, "t", "apply the beehive pattern to a school "
    "library: how should librarians decide which book "
    "displays to keep?")
assert not (r["status"] == "derived" and
            r["new_idea_provenance"].get("status_kind")
            == "seeded_composition"), r["new_idea"]

print("transfer derived round OK")
