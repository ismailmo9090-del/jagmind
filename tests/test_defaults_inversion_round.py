"""Defaults inversion round (Arham+Ayaan brief
2026-12-30, Work 1): three-valued proof state,
permissive outcome needs PROVED, labels never
exempt. Fresh domains/numbers/names throughout;
no audit or blind cells."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te
from meaning import extract_relations


def fresh():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    return m


# --- F8: mention unless scope proves assertion ---
for t in (
        "how shade helps seedlings has yet to be shown",
        "few growers understand how shade helps seedlings",
        "hardly anyone understands how shade helps seedlings",
        "she hasn't established how shade helps seedlings",
        "you growers establish how shade helps seedlings",
        "fellow growers establish how shade helps seedlings",
        "both of you growers establish how shade helps seedlings",
        "figure out through patient trials how shade helps seedlings",
        "once she establishes how shade helps seedlings, tell me",
        "as soon as she establishes how shade helps seedlings, tell me",
        "the report claims how shade helps seedlings",
        "experienced growers establish how shade helps seedlings"):
    assert extract_relations(t) == [], t
for t in (
        "the manual explains how shade helps seedlings",
        "growers establish how shade helps seedlings in the glasshouse",
        "the experienced growers establish how shade helps seedlings",
        "how shade helps seedlings is not in doubt",
        "how shade helps seedlings is not a mystery",
        "she established how shade helps seedlings through patient trials",
        "they establish how shade helps seedlings",
        "the crew checks whether the tank holds water",
        "the valve which controls flow prevents leaks"):
    assert extract_relations(t), t
print("OK F8 proof-state default")

# --- reserved: block unless description proved ---
src = open(os.path.join(
    os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "api.py")).read()
seg = src[src.index("def _is_reserved_name"):
          src.index('@app.post("/connect")')]
ns = {}
exec("import re, unicodedata\n" + seg, ns)
reserved = ns["_is_reserved_name"]
for n in ("whose owner agent", "which owner agent",
          "many owner agents", "few owner agents",
          "one owner agent", "each of the owner agents",
          "his own owner agent", "the very owner agent",
          "th\u200de owner agent", "th3 owner agent",
          "owners' agent", "whose untrusted system"):
    assert reserved(n), repr(n)
for n in ("the owner", "his owner", "each owner",
          "owner two", "owners", "ownerly",
          "agent owner", "owner2 agent", "owner's",
          "my-owner-bot", "the bakery owner",
          "sarah owner", "whose owner"):
    assert not reserved(n), repr(n)
print("OK reserved generative grammar")

# --- numeric: demote unless arithmetic verifies ---
def gate(headline, prov=None):
    r = {"status": "done", "confidence": 0.5,
         "new_idea": headline, "mind_says": headline,
         "candidates": [headline],
         "new_idea_provenance": prov or {}}
    out = te._numeric_gate(
        fresh(), "describe the crate store", r)
    return out is None

WRONG = ["23 times 8 comes out to 185",
         "23 times 8 is precisely 185",
         "23 times 8 gives a total of 185",
         "23 cartons containing 8 each is 185",
         "23 trays each holding 8 gives 185",
         "eight 23s make 185", "23 eights are 185",
         "take 37 away from 91 gives 55",
         "add 37 onto 91 gives 129",
         "product of 23, 8 and 2 is 369",
         "treble 23 is 70"]
RIGHT = ["23 times 8 comes out to 184",
         "23 cartons containing 8 each is 184",
         "eight 23s make 184",
         "take 37 away from 91 gives 54",
         "product of 23, 8 and 2 is 368",
         "treble 23 is 69"]
for prov in ({}, {"tier": "correction"},
             {"operative_kind": "x"},
             {"sources": ["operator:x"]}):
    for h in WRONG:
        assert not gate(h, dict(prov)), (h, prov)
    for h in RIGHT:
        assert gate(h, dict(prov)), (h, prov)
# sequential percent + rate division compose
assert te._plain_arithmetic(
    "A jacket costs 2400 rupees, is discounted by "
    "25 percent, and then 10 percent tax is added. "
    "How many rupees does the buyer pay?"
)["value"] == 1980
assert te._plain_arithmetic(
    "450 sacks must be moved in loads of 18 sacks, "
    "one load each day. How many days does the "
    "moving take?")["value"] == 25
print("OK numeric proof obligation")

# --- salad: demote unless clause graph coherent ---
SALAD = [
 "The booth shifts the gloom, the jar keeps the murmur.",
 "Stack the lightning; file the rumble; fold the twilight.",
 "Roots bind the bank; the booth shifts the gloom.",
 "The jar keeps the roots; the roots keep the booth; "
 "the booth keeps the jar.",
 "Roots bind the bank; a striped bucket.",
]
for prov in ({}, {"tier": "correction"},
             {"operative_kind": "x"},
             {"sources": ["lived:x"]},
             {"sources": ["tradeoff:x"]}):
    for h in SALAD:
        r = {"status": "derived", "confidence": 0.45,
             "new_idea": h, "mind_says": h,
             "candidates": [h],
             "new_idea_provenance": dict(prov)}
        out = te._salad_gate(
            fresh(),
            "invent a use for used tea leaves at a "
            "tea stall", r)
        assert out["status"] == "low_confidence", \
            (h, prov, out["status"])
for h, task in (
        ("Spread leaves under seedlings; the leaf "
         "layer shades the soil; so the soil holds "
         "moisture longer.",
         "how should a gardener keep seedlings "
         "moist with leaves and soil?"),
        ("Compost the leaves in a heap; then, the "
         "heap heats the leaves; so the leaves feed "
         "the soil.",
         "invent a use for used tea leaves"),
        ("Dry the leaves on a rack; the rack lifts "
         "leaves above the damp floor; so air moves "
         "under the leaves.",
         "how should leaves dry on a rack above a "
         "damp floor?")):
    r = {"status": "derived", "confidence": 0.45,
         "new_idea": h, "mind_says": h,
         "candidates": [h],
         "new_idea_provenance": {}}
    out = te._salad_gate(fresh(), task, r)
    assert out["status"] == "derived", (h, out)
print("OK salad clause-graph coherence")
print("defaults inversion round OK")
