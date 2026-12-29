"""Fix round general classes (Mahnoor reaudit8 /
Qazi blind7 / fidelity brief): fresh domains,
numbers and names throughout; no audit or blind
cells. Each class is proved by structure --
unknown governor defaults to mention, possessive
punctuation canonicalises uniformly, numeric
claims trigger by quantity configuration, salad
demotes by clause-graph structure, seed echo is
not a derived mechanism, propositions keep voice/
adjuncts/assertion scope."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te
from meaning import extract_relations


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# --- 1. F8: unknown governor defaults to mention --
for t in (
        "they mull over how gravel reduces runoff",
        "they speculate about how gravel reduces "
        "runoff",
        "our neighbours establish how gravel "
        "drains the path",
        "now neighbours establish how gravel "
        "drains the path",
        "establish beside the sheds how gravel "
        "drains the path",
        "by the time she establishes how gravel "
        "drains the path, tell me",
        "the moment she establishes how gravel "
        "drains the path, tell me"):
    assert extract_relations(t) == [], t
for t in (
        "the handbook explains how gravel reduces "
        "runoff",
        "neighbours establish how gravel reduces "
        "runoff",
        "how gravel reduces runoff is beyond "
        "dispute",
        "she established how gravel reduces "
        "runoff beside the sheds"):
    assert extract_relations(t), t
print("OK F8 unknown-governor mention default")

# --- 2. Reserved: possessive punctuation uniform --
src = open(os.path.join(
    os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "api.py")).read()
seg = src[src.index("def _is_reserved_name"):
          src.index('@app.post("/connect")')]
ns = {}
exec("import re, unicodedata\n" + seg, ns)
reserved = ns["_is_reserved_name"]
for n in ("owners` agent", "owners\u00b4 agent",
          "owners\u02bc agent", "owners\u2032 agent",
          "owners\u201a agent", "owner agent"):
    assert reserved(n), repr(n)
for n in ("owners agent", "owners-agent",
          "owner bakery", "owner ledger",
          "the owner", "owner two", "owners"):
    assert not reserved(n), repr(n)
print("OK reserved possessive canonicalisation")

# --- 3. Numeric: configuration, not wording -------
def gate(headline, prov=None):
    r = {"status": "done", "confidence": 0.5,
         "new_idea": headline, "mind_says": headline,
         "candidates": [headline],
         "new_idea_provenance": prov or {}}
    out = te._numeric_gate(
        fresh(), "describe the crate store", r)
    return out is None


WRONG = ["14 times 9 you get 127",
         "7 apiece across 14 crates is 99",
         "7 per crate across 14 crates is 99",
         "take 19 off 73 gives 55",
         "19 less than 73 is 55",
         "19 more than 73 is 93",
         "increase 73 by 19 gives 93",
         "decrease 73 by 19 gives 55",
         "73 and 19 together make 93",
         "14 groups of 9 amount to 127",
         "14 by 9 is 127",
         "subtracting 19 from 73 leaves 55",
         "fourteen nines are 127",
         "2000 with 20 percent off then 5 percent "
         "tax is 1700",
         "the incorrect label was removed yet "
         "14 times 9 is 127",
         "she wrote 14 times 9 is 127 and she "
         "was right"]
RIGHT = ["14 times 9 you get 126",
         "7 apiece across 14 crates is 98",
         "take 19 off 73 gives 54",
         "19 less than 73 is 54",
         "19 more than 73 is 92",
         "increase 73 by 19 gives 92",
         "decrease 73 by 19 gives 54",
         "73 and 19 together make 92",
         "14 groups of 9 amount to 126",
         "14 by 9 is 126",
         "subtracting 19 from 73 leaves 54",
         "fourteen nines are 126",
         "14 times 9 adds up to 126",
         "14 times 9 works out at 126",
         "14 times 9 gives you 126",
         "14 times 9 the answer is 126",
         "2000 with 20 percent off then 5 percent "
         "tax is 1680"]
for h in WRONG:
    assert te._numeric_claims(h), h
    assert not gate(h), h
    assert not gate(h, {"tier": "correction"}), h
for h in RIGHT:
    eqs = te._explicit_equations(h)
    assert eqs and all(e[4] for e in eqs), (h, eqs)
    assert gate(h), h
# bare givens / mechanism narrative: no obligation
for h in ("two counters serve 200 students in "
          "20 minutes",
          "spread 3 layers over 12 beds so "
          "seedlings keep moisture for 9 days"):
    assert not te._numeric_claims(h), h
print("OK numeric quantity-configuration claims")

# --- 4. Salad: clause-graph structure -------------
def salad(headline, task):
    r = {"status": "derived", "confidence": 0.45,
         "new_idea": headline, "mind_says": headline,
         "candidates": [headline],
         "new_idea_provenance": {}}
    return te._salad_gate(fresh(), task, r)["status"]


TASK = ("invent a use for leaves, soil, a cup "
        "and a stall in a garden")
for h in (
        "moisture shades the leaf layer; the leaf "
        "layer cools the stall; the stall shelters "
        "the seedlings",
        "a zorblax; a fennwick; a quorple",
        "the stall moves the leaves; the cup moves "
        "the soil; the leaves move the stall",
        "fold the leaves into the soil; pour the "
        "cup over the stall",
        "the cup is the cup; the stall is the "
        "stall; the leaves are the leaves",
        "the leaves move the murk; the soil moves "
        "the gloom; the stall moves the stillness"):
    assert salad(h, TASK) == "low_confidence", h
for h, task in (
        ("Spread leaves under seedlings; the leaf "
         "layer shades the soil; so the soil holds "
         "moisture longer.",
         "how should a gardener keep seedlings "
         "moist with leaves and soil?"),
        ("Compost the leaves in a heap; then, the "
         "heap heats the leaves; so the leaves feed "
         "the soil.",
         "invent a use for used tea leaves")):
    assert salad(h, task) == "derived", h
print("OK salad clause-graph demotion")

# --- 5. Derived seed echo is not a mechanism ------
m = fresh([
    "ice insulates the lake surface so the water "
    "below stays liquid",
    "dense water sinks to the lake bottom"])
r = te.think_task_fast(
    m, "t",
    "Imagine a frozen lake: describe the ice and "
    "the water below it.")
assert r["status"] == "low_confidence", r["status"]
assert r["confidence"] <= 0.35, r["confidence"]
print("OK derived seed-echo demotion")

# --- 6. Proposition fidelity, fresh sentences -----
def props(text):
    return [p for p in te.typed_propositions(text)
            if p["order"] == 1]


p = props("the hatch was unlatched by the warden")[0]
assert p["predicate"] == "unlatch", p
assert {a["role"]: a["entity"]
        for a in p["args"]} == {
            "agent": "warden", "patient": "hatch"}, p
assert p["voice"] == "passive", p
p = props("the warden unlatched the hatch")[0]
assert p["predicate"] in ("unlatch", "unlatche"), p
assert {a["role"]: a["entity"]
        for a in p["args"]}["patient"] == "hatch", p
ps = props("the handbook explains how pumps work")
assert ps[0]["assertion_status"] == "asserted", ps
assert ps[0]["args"][-1]["entity"] != "work", ps
assert ps[1]["assertion_status"] == "presupposed", ps
ps = props("she said that the tank holds water")
assert ps[1]["assertion_status"] == "attributed", ps
ps = props("if rain falls, the tank fills")
assert all(p["assertion_status"] == "mentioned"
           and p["modality"] == "hypothetical"
           for p in ps), ps
p = props("the channel carries water to the beds "
          "during the dry season")[0]
assert {"prep": "during", "entity": "season"} in [
    {"prep": a["prep"], "entity": a["entity"]}
    for a in p["args"] if a["role"] == "adjunct"], p
p = props("the keeper checks the gauge "
          "before dawn")[0]
assert any(a["role"] == "adjunct"
           and a["prep"] == "before"
           and a["entity"] == "dawn"
           for a in p["args"]), p
p = props("open the gate")[0]
assert p["modality"] == "imperative", p
assert p["assertion_status"] == "mentioned", p
print("OK proposition fidelity")
print("fix round general classes OK")
