"""Fix round 2 general classes (fresh domains):
subordinator scope parity, reserved possessive+own,
salad causal direction, derived echo/salad release,
numeric reversed/multiplier-plus controls."""
import os, sys, tempfile, copy, re, unicodedata
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
os.environ.setdefault("TMPDIR", tempfile.gettempdir())
from mind import Mind
from store import Store
import task_engine as te
from meaning import extract_relations


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(
        suffix=".db", dir=tempfile.gettempdir())))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# 1. Subordinator scope parity: every extraction
# path mentions under a temporal/concessive frame,
# whatever the subordinator spelling; assertion
# controls still mint / presuppose.
for sub in ("whilst", "whenever", "albeit", "lest",
            "whereas", "although", "inasmuch as",
            "until", "by the time"):
    t = (f"{sub} she establishes how canvas "
         "blocks wind over the pen, take notes")
    assert extract_relations(t) == [], (sub, t)
    m = fresh()
    m.observe(t, source="test")
    typed = [(r["a"], r["rel"], r["b"])
             for r in m.store.typed_relations(
                 ["canvas", "wind"])]
    assert typed == [], (sub, typed)
    props = [p for p in te.typed_propositions(t)
             if p["order"] == 1]
    assert all(p["assertion_status"] == "mentioned"
               for p in props), (sub, props)
m = fresh()
m.observe("she establishes how canvas blocks wind",
          source="test")
assert any(r["a"] == "canvas" and r["b"] == "wind"
           for r in m.store.typed_relations(
               ["canvas", "wind"]))
props = [p for p in te.typed_propositions(
    "the handbook explains how pumps work")
    if p["order"] == 1]
assert props[0]["assertion_status"] == "asserted"
assert props[1]["assertion_status"] == "presupposed"
props = [p for p in te.typed_propositions(
    "she asked whether the tank holds water")
    if p["order"] == 1]
assert props[0]["assertion_status"] == "asserted"
assert props[1]["assertion_status"] == "mentioned"
print("OK subordinator scope parity")

# 2. Reserved possessive + own + role blocks;
# description controls pass.
src = open(os.path.join(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))),
    "api.py")).read()
seg = src[src.index("def _is_reserved_name"):
          src.index('@app.post("/connect")')]
ns = {}
exec("import re, unicodedata\n" + seg, ns)
reserved = ns["_is_reserved_name"]
for name in ("owner's own agent", "ownerʼs own bot",
             "owners' own agent",
             "untrusted's own assistant",
             "owner very own system",
             "owner own agent", "ownersʼ agents",
             "owner agents"):
    assert reserved(name), name
for name in ("owner's own kiln", "owners' own depot",
             "owner kiln", "owner depot",
             "the owner", "owner's", "owner eleven"):
    assert not reserved(name), name
print("OK reserved possessive own")

# 3. Salad causal direction: connected reversed
# chain demotes; legit causal chains stand.
M = fresh()


def salad(head, task, status="derived"):
    res = {"status": status, "confidence": 0.5,
           "new_idea": head, "mind_says": head,
           "candidates": [head],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._salad_gate(M, task, copy.deepcopy(res))
    return out["status"]


assert salad(
    "sunlight warms the slate roof; the slate roof "
    "cools the attic; the attic shelters the swallows",
    "slate roof attic swallows") == "low_confidence"
assert salad(
    "frost chills the pipe; the pipe warms the "
    "cistern; the cistern holds the water",
    "frost pipe cistern water") == "low_confidence"
assert salad(
    "Spread straw over the heap; the straw layer "
    "traps heat; so the heap stays warm longer",
    "how should a farmer keep a compost heap warm "
    "with straw?") == "derived"
assert salad(
    "rain fills the tank; the tank feeds the beds; "
    "so the beans grow",
    "rain tank beds beans") == "derived"
assert salad(
    "canvas blocks wind; the wind cools the lambs; "
    "but the canvas warms the pen",
    "canvas wind lambs pen") == "derived"
print("OK salad causal direction")

# 4. Derived release: modal-sequence salad and
# framed seed echo demote through the final gate;
# novel mechanism controls stand derived.
assert salad(
    "The pump could keep for the yard; then, the "
    "change moves the pressure; then, the change "
    "reads the gauge",
    "pump yard pressure gauge change",
    ) == "low_confidence"
r = te.think_task_fast(fresh([
    "During sleep the brain consolidates memories "
    "formed during the day, and people deprived of "
    "sleep remember less the next day.",
    "Most adults sleep about eight hours, which is "
    "a third of each day."]), "t",
    "Imagine humans needed only one hour of sleep "
    "per day. Predict two consequences for work "
    "and one for cities at night.")
assert r["status"] == "low_confidence", r["status"]
# novel mechanism control stands derived (final gate)
m = fresh(["canvas blocks wind",
           "canvas shelters the lambs"])
head = ("Stretch canvas over the lamb pen; the "
        "canvas blocks wind; so the lambs stay "
        "sheltered")
res = {"status": "derived", "confidence": 0.5,
       "new_idea": head, "mind_says": head,
       "candidates": [head],
       "new_idea_provenance": {"tier": "derived"}}
out = te._final_done_gate(
    m, "invent a use for canvas at the lamb pen",
    copy.deepcopy(res))
assert out["status"] == "derived", out
print("OK derived release consistency")

# 5. Numeric holdout controls: reversed equation
# and multiplier-plus forms stand verified; wrong
# twins demote.
for head in ("144 equals 16 times 9",
             "double 24 plus 5 is 53",
             "53 is double 24 plus 5",
             "triple 13 minus 4 is 35",
             "half of 90 plus 7 is 52",
             "5 plus double 24 is 53",
             "48 equals double 24"):
    res = {"status": "derived", "confidence": 0.5,
           "new_idea": head, "mind_says": head,
           "candidates": [head],
           "new_idea_provenance": {"tier": "derived"}}
    assert te._numeric_gate(
        M, "describe the sack store",
        copy.deepcopy(res)) is None, head
    eqs = te._explicit_equations(head)
    assert eqs and all(e[4] for e in eqs), (head, eqs)
for head in ("145 equals 16 times 9",
             "double 24 plus 5 is 54"):
    res = {"status": "derived", "confidence": 0.5,
           "new_idea": head, "mind_says": head,
           "candidates": [head],
           "new_idea_provenance": {"tier": "derived"}}
    assert te._numeric_gate(
        M, "describe the sack store",
        copy.deepcopy(res)) is not None, head
print("OK numeric reversed and multiplier-plus")
print("ALL OK fix round 2 general classes")
