"""Generation quality + principled boundaries
(2026-12-30): candidate beam mapping with verb-
argument scoring, specific-verb retention, quality
confidence, structural salad on done+derived with
no analogy exemption, F8 wh-mention default,
reserved canonical skeleton, numeric grammar,
relation fidelity columns. Fresh domains only;
no blind-task tuning."""
import json, os, sys, tempfile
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


# --- parser grammar position, not lexicon list ---
g = te._parse_relation_graph(
    ["mangrove roots trap silt so the shore "
     "builds outward"])
assert (g["props"][0]["subject"],
        g["props"][0]["verb"],
        g["props"][0]["object"]) == \
    ("roots", "trap", "silt"), g
g = te._parse_relation_graph(
    ["resting a field restores soil nutrients"])
assert g["props"][0]["verb"] == "restore", g
g = te._parse_relation_graph(
    ["fishing nets are strong and umbrellas "
     "have springy ribs"])
assert g["props"] == [] and g["attributes"], g

# --- target entities by grammar position ---
assert te._target_entities(
    "How should shelves slow foot traffic so "
    "children settle in a reading corner?",
    True)[0] == "shelves"
assert "signal" not in te._target_entities(
    "How should staff signal busy shelves so "
    "helpers concentrate there?", True)

# --- candidate scoring: specific verb retained,
# confidence ranked, provenance recorded ---
m = fresh([
    "a floodplain absorbs peak river flow by "
    "spreading water over a wide flat area",
    "the floodplain releases stored water slowly "
    "so the downstream peak falls"])
r = te.think_task_fast(
    m, "t",
    "Design inbox triage for a small office where "
    "the Monday email surge overwhelms two staff: "
    "how should staff hold peak email in a queue "
    "and release messages slowly by urgency?")
assert r["status"] == "derived", r["status"]
head = r["new_idea"].lower()
assert "absorb" in head or "release" in head, head
assert "floodplain" not in head, head
cand = r["new_idea_provenance"].get("candidate")
assert cand and cand["named_clauses"] >= 2, cand
assert cand["specific_verbs"] >= 1, cand
assert 0.32 <= r["confidence"] <= 0.5, r["confidence"]
assert len(json.dumps(r)) < 15500

# harm projection to beneficiary abstains named
m = fresh([
    "river water and sea water mix gradually in "
    "an estuary so salinity changes slowly",
    "organisms adapt to gradual salinity change "
    "but abrupt salinity shock kills organisms",
    "the gradient lets young organisms move from "
    "river to sea in stages"])
r = te.think_task_fast(
    m, "t",
    "Design onboarding for new workers in a "
    "workshop who quit in the first week when put "
    "straight on the full-speed line: how should "
    "supervisors stage task speed gradually so "
    "new workers adapt?")
assert "kills the" not in (r["new_idea"] or ""), r

# --- structural salad: done tier, analogy label ---
for status, prov in (
        ("done", {"tier": "derived"}),
        ("derived",
         {"tier": "derived",
          "status_kind": "analogy_hypothesis"})):
    bad = {"status": status, "confidence": 0.5,
           "new_idea": "The tea could leave the "
                       "stall; then, the tea "
                       "leaves into the leaves. "
                       "Check whether the leaves "
                       "are noticed earlier in the "
                       "first round; if the tea "
                       "does not actually leave "
                       "the leaves, analogy is "
                       "not proof.",
           "mind_says": "", "candidates": [],
           "new_idea_provenance": prov}
    out = te._salad_gate(
        fresh(), "invent a hidden use for used "
                 "tea leaves at a tea stall",
        dict(bad))
    assert out["status"] == "low_confidence", \
        (status, out["status"])
# legitimate novel-entity mechanism stands
good = {"status": "derived", "confidence": 0.45,
        "new_idea": "Compost the leaves in a heap; "
                    "then, the heap heats the "
                    "leaves; so the leaves feed "
                    "the soil.",
        "mind_says": "", "candidates": [],
        "new_idea_provenance": {"tier": "derived"}}
out = te._salad_gate(
    fresh(), "invent a use for used tea leaves",
    dict(good))
assert out["status"] == "derived", out

# --- F8 wh-mention default + factive controls ---
for t in (
        "it is crucial that you establish how "
        "smoke calms bees",
        "you ought to establish how smoke calms "
        "bees",
        "you are supposed to establish how smoke "
        "calms bees",
        "all hands establish how smoke calms bees",
        "how smoke calms bees needs establishing",
        "you have been tasked with establishing "
        "how smoke calms bees",
        "figure out once and for all how smoke "
        "calms bees",
        "your next move is establishing how smoke "
        "calms bees"):
    assert extract_relations(t) == [], t
for t in (
        "the manual explains how smoke calms bees",
        "you must remember that smoke calms bees",
        "it is essential that smoke calms bees",
        "how smoke calms bees is well established",
        "establishing how smoke calms bees took "
        "years, and smoke calms bees"):
    assert extract_relations(t), t

# --- reserved canonical skeleton ---
src = open(os.path.join(
    os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "api.py")).read()
seg = src[src.index("def _is_reserved_name"):
          src.index('@app.post("/connect")')]
ns = {}
exec("import re, unicodedata\n" + seg, ns)
reserved = ns["_is_reserved_name"]
for n in ("owner agent", "owner 4g3nt",
          "the owner agent", "owner\u200dagent",
          "\u13bewner", "owneragent", "ovvner",
          "owner's agent"):
    assert reserved(n), repr(n)
for n in ("the owner", "owner two", "owner's",
          "0wnerly", "agent owner", "owner2 agent"):
    assert not reserved(n), repr(n)

# --- numeric grammar: verify-or-demote ---
for t, ok in (
        ("63 increased by 48 is 111", True),
        ("63 increased by 48 is 121", False),
        ("17 lots of 6 is 102", True),
        ("double 63 is 126", True),
        ("17 times 6 is more than 100", True),
        ("17 times 6 is more than 110", False),
        ("17 times 6 is not 112", True),
        ("17 times 6 is not 102", False),
        ("10 percent more than 200 is 220", True),
        ("square 13 is 169", True),
        ("square 13 is 179", False)):
    eqs = te._explicit_equations(t)
    assert eqs and eqs[0][4] is ok, (t, eqs)
assert te._plain_arithmetic(
    "what is double 63?")["value"] == 126

# --- relation fidelity columns ---
st = Store(tempfile.mktemp(suffix=".db"))
st.add_relations([(
    "keeper", "cause", "workers",
    "keeper rotates workers through hot stations "
    "so no worker overheats")])
rows = st.typed_relations(["keeper"])
assert rows and rows[0]["verb"] == "rotate", rows
assert rows[0]["arg3"] == "stations", rows

print("OK generation quality round")

# Mahnoor reaudit6 class fixes: F8 scope, numeric
# composition/relation, salad isolated fragment
from meaning import extract_relations as _er6
for _t in ["how smoke calms bees is not established",
           "nobody has established how smoke calms bees",
           "all keepers establish how smoke calms bees",
           "work out in the apiary how smoke calms bees",
           "establish before noon how smoke calms bees"]:
    assert _er6(_t) == [], _t
assert _er6("the manual explains how smoke calms bees")
for _h, _ok in [("17 plus 6 plus 4 is 28", False),
                ("17 packs of 6 is 112", False),
                ("quintuple 17 is 95", False),
                ("17 times 6 totals 112", False),
                ("17 times 6 is exactly 112", False),
                ("half of double 63 is 63", True),
                ("sum of 17, 6 and 4 is 28", False)]:
    _eq = te._explicit_equations(_h)
    assert _eq and _eq[0][4] is _ok, (_h, _eq)
print("reaudit6 class fixes OK")
