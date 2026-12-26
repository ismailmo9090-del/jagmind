"""Night cycle 4A: headline specificity.

Stage5 defects under repair: generic used-for arrows
(water->drink) headlining with task nouns swapped into the
tail, proper-name visible-proof frames (moelfre/flygirls/
ipiranga), and a nonsense task done at 0.42 on a foreign
contrast. The mechanisms are general: endpoint class
(specific/generic/name-only) against this task's domain,
definitional-arrow demotion, a specificity axis in the
anchor gate (mechanism + concrete object + beneficiary/
wall/quantity), and an unknown-concept ratio that abstains
even when an arrow lit. No headline wording is generated
by any of this; it only filters/ranks held evidence.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
import deep_mind
from deep_mind import arrow_specificity, endpoint_class, _usable_rels
from predict import words_of
from task_engine import _idea_anchor_gate

# --- endpoint classes ---
assert endpoint_class("moelfre") == "name-only"
assert endpoint_class("flygirls") == "name-only"
assert endpoint_class("ipiranga") == "name-only"
assert endpoint_class("water") == "generic"
assert endpoint_class("drink") == "generic"
assert endpoint_class("level") == "generic"
assert endpoint_class("member") == "generic"
assert endpoint_class("pickle") == "specific"
# asker-named referent is anchored, not borrowed material
assert endpoint_class("moelfre", anchored=["moelfre"]) == "specific"

# --- arrow specificity vs domain ---
dom = ["pickle", "maker", "market", "jar"]
ok, dem = arrow_specificity(
    {"a": "water", "rel": "used-for", "b": "drink"}, dom)
assert not ok, "generic foreign used-for must not headline"
ok, _ = arrow_specificity(
    {"a": "moelfre", "rel": "property", "b": "village"},
    ["photocopy", "shop", "centre"])
assert not ok, "name-only property endpoint must not headline"
ok, _ = arrow_specificity(
    {"a": "dialect", "rel": "property", "b": "member"},
    ["friend", "study", "session"])
assert not ok, "generic role endpoint must not headline"
# domain-anchored generic endpoint is demoted, not banned:
# a water task may use its own water arrow
ok, dem = arrow_specificity(
    {"a": "water", "rel": "used-for", "b": "drink"},
    ["water", "tank", "household"])
assert ok and dem >= 1
# specific foreign definitional arrow survives but demotes
# below domain-anchored structure
ok, dem = arrow_specificity(
    {"a": "beehive", "rel": "used-for", "b": "honey"}, dom)
assert ok and dem == 2
ok, dem = arrow_specificity(
    {"a": "jar", "rel": "requires", "b": "seal"}, dom)
assert ok and dem == 0

# --- _usable_rels: filter + demotion ordering ---
rels = [
    {"a": "water", "rel": "used-for", "b": "drink",
     "evidence": "lived", "weight": 0.99},
    {"a": "water", "rel": "cause", "b": "pickle",
     "evidence": "lived", "weight": 0.5},
]
usable = _usable_rels("water", rels, ["pickle", "maker"],
                      domain=dom)
assert [(r["a"], r["rel"], r["b"]) for r in usable] == [
    ("water", "cause", "pickle")], usable
rels2 = [
    {"a": "village", "rel": "property", "b": "moelfre",
     "evidence": "lived", "weight": 0.99},
    {"a": "village", "rel": "cause", "b": "market",
     "evidence": "lived", "weight": 0.4},
]
usable = _usable_rels("village", rels2, ["market"],
                      domain=["market", "stall"])
assert [r["rel"] for r in usable] == ["cause"], usable

# --- anchor gate specificity axis ---
def gate(task, headline):
    words = [w[:-1] if w.endswith("s") and len(w) > 4 else w
             for w in words_of(task) if len(w) > 2]
    root = deep_mind.problem_root(task, words, [])
    return _idea_anchor_gate(headline, task, words, root)

task = ("A pickle maker sells well at one weekly haat but jars "
        "come back unsold from other markets. With no money "
        "for branding, how can she find which market fits?")
ok, miss = gate(task, "Put 'water' to work for 'drink' -- "
                "pickle, maker, market put to work for people: "
                "inside 'no money' (resource).")
assert not ok and any(m.startswith("generic-mechanism")
                      for m in miss), miss
ok, miss = gate(task, "Make 'moelfre' the visible proof of "
                "'village' on pickle, maker and market with "
                "people inside 'no money'; market watched "
                "while maker moves.")
assert not ok and any(m.startswith("name-only")
                      for m in miss), miss
# nonsense contrast: foreign generic pole, no mechanism here
task39 = ("The umbrella is jealous of the staircase because "
          "Thursday forgot its shoes, so how many clouds "
          "should I apologise to before breakfast?")
ok, miss = gate(task39, "Lived memory sets 'money' against "
                "'customers': stage that contrast around "
                "umbrella; umbrella, cloud is the ground "
                "people judge the poles.")
assert not ok and any(m.startswith("generic-mechanism")
                      for m in miss), miss
# both poles specific but foreign is still leakage: a prior
# shop task's contrast must not headline a nonsense task
task_purple = ("How can a purple Tuesday borrow an invisible "
               "bicycle from the moon?")
ok, miss = gate(task_purple,
                "Lived memory sets 'customers' against "
                "'internet': stage that contrast around "
                "purple; purple, tuesday is the ground "
                "people judge the poles")
assert not ok and any(m.startswith("foreign-mechanism")
                      for m in miss), miss
# geometry: a decrease verb followed by a pronoun names no
# measurable target ("fix them faster while...")
from task_engine import _task_geometry
_task_fix = ("Help a student remember Python errors and fix "
             "them faster while practising alone.")
_words_fix = [w[:-1] if w.endswith("s") and len(w) > 4 else w
              for w in words_of(_task_fix) if len(w) > 2]
_root_fix = deep_mind.problem_root(_task_fix, _words_fix, [])
_geom = _task_geometry(_task_fix, _root_fix, "students")
assert _geom["neg"] == "", _geom
# a real noun target still reads as the negative target
_task_waste = "How can farmers stop water waste in farming?"
_words_w = [w[:-1] if w.endswith("s") and len(w) > 4 else w
            for w in words_of(_task_waste) if len(w) > 2]
_geom_w = _task_geometry(
    _task_waste,
    deep_mind.problem_root(_task_waste, _words_w, []),
    "farmers")
assert _geom_w["neg"] == "water waste", _geom_w
# a specific headline naming mechanism+object+beneficiary passes
ok, miss = gate(task, "Close each market day with one named "
                "pickle jar bundle for repeat buyers at the "
                "haat, inside 'no money', and count jars "
                "returning unsold before changing markets.")
assert ok, miss

print("night4 specificity tests pass")
