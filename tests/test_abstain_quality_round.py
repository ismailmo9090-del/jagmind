"""Target 4: abstain reduction only where derivable.
Fragment headlines never stand from any route; composed
headlines bind actor/move/object to named target
entities with a check and a failure clause; where no
mapping is derivable the answer abstains naming the
missing mapping instead of forcing a headline."""
import os, re, sys, tempfile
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


SEEDS = [
    "a beaver dam slows the stream flow so the slowed "
    "water drops its sediment load",
    "the dropped sediment raises the stream bed and "
    "spreads water sideways into side channels",
    "side channels carry the spread water away instead "
    "of one fast stream flooding the bank"]
ASK = ("apply the beaver dam pattern to a monsoon "
       "lane: how should residents stop rain runoff "
       "flooding houses?")

# fragment shapes demote/reroute, never stand verbatim
for frag in (
        "Use the dam in the lane, leaning on how it "
        "can slow; spread -- and carry. Try it on one "
        "small lane case and check the first round.",
        "Derived idea for the lane: residents apply "
        "the seeded pattern to houses, whose moves "
        "are to slow; spread and carry."):
    bad = {"status": "derived", "confidence": 0.45,
           "new_idea": frag, "mind_says": "",
           "candidates": [],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._transfer_leak_gate(
        fresh(SEEDS), ASK, dict(bad))
    head = out.get("new_idea") or ""
    assert "leaning on" not in head and \
        "whose moves are to" not in head, (frag, head)
    print("OK fragment never stands", out["status"])

# derivable transfer composes a bound headline:
# named target entities, check clause, failure clause
r = te.think_task_fast(fresh(SEEDS), "t", ASK)
assert r["status"] == "derived", r
head = r["new_idea"]
assert "Check whether" in head, head
assert "analogy is not proof" in head, head
targets = [t for t in ("lane", "residents", "runoff",
                       "houses", "rain", "water")
           if re.search(r"\b" + t + r"\b", head.lower())]
assert len(targets) >= 2, (targets, head)
for leak in ("beaver", "dam", "sediment", "stream"):
    assert not re.search(r"\b" + leak, head.lower()), \
        (leak, head)
print("OK bound composed headline:", head[:90])

# not derivable: attribute-only seeds abstain naming
# the missing mapping, no forced headline
r = te.think_task_fast(
    fresh(["bamboo is light, hollow and strong for "
           "its weight",
           "bamboo grows tall and straight in warm "
           "climates"]),
    "t", "apply the bamboo pattern to a school: how "
         "should teachers organise the library?")
assert r["status"] == "low_confidence", r
assert not r["new_idea"]
assert "transfer mapping failed F" in \
    r["low_confidence_reason"], r["low_confidence_reason"]
print("OK underivable abstains named:",
      r["low_confidence_reason"][:70])
print("abstain quality round OK")
