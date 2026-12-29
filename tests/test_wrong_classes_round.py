"""Wrong-answer classes (fresh shapes): probability
percent is not price arithmetic, imagination templates
demote, seeded imagination composes at derived tier."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te
import deep_mind as dm


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# probability percent: no percent-of-base misparse
r = dm.underdetermined_quantity(
    "the forecast says 60 percent chance of rain "
    "tomorrow, my friend says rain is certain, "
    "what should we do about the picnic?") \
    if hasattr(dm, "underdetermined_quantity") else None
if r:
    assert r.get("schema") != "percent-of-base", r

m = fresh([
    "a sixty percent chance of rain means about six "
    "in ten such days bring rain",
    "a forecast is a probability, not a promise"])
r = te.think_task_fast(
    m, "t", "the forecast says 60 percent chance of "
    "rain tomorrow and my friend says rain is certain "
    "so we must cancel the picnic, is he right?")
blob = json.dumps(r).lower()
assert "original price" not in blob, r.get(
    "low_confidence_reason")
assert r["status"] != "done" or "six in ten" in \
    r["new_idea"].lower(), r["new_idea"]

# price percent still recognised as price context
m = fresh([])
r = te.think_task_fast(
    m, "t", "a jacket is reduced by 30 percent in a "
    "sale, what is the sale price?")
assert r["status"] == "low_confidence", r["status"]

# seeded imagination composes derived, not template done
m = fresh([
    "shadows lengthen when the sun is low and shorten "
    "at noon",
    "people read time from shadow position on a "
    "sundial"])
r = te.think_task_fast(
    m, "t", "imagine a town where everyone's shadow "
    "points toward the thing they most need that day; "
    "describe a market morning there")
assert r["status"] in ("derived", "low_confidence"), r
assert "fixed hour" not in r["new_idea"].lower()

print("wrong classes round OK")
