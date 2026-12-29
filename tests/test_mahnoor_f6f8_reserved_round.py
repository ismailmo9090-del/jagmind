"""Mahnoor F6/F8 + reserved-name neighbouring variants.

F6: sparse-target asks sharing no concept with the
source cannot quote it; recall/same-domain controls
stand. F8: reporting-verb indirect questions by
grammar (any verb lemma), assertions untouched.
Reserved names: normalisation variants blocked,
near-names pass, token policy documented in api.py.
"""
import os, re, sys, tempfile, unicodedata
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te
from meaning import is_question_text, extract_relations


def fresh(seeds):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# ---- F6 sparse-target leak gate ----
SEEDS = [
    "bamboo groves spread because underground rhizomes "
    "send up new shoots",
    "rhizomes store energy so bamboo shoots grow fast "
    "in spring"]
LEAK = ("Bamboo groves spread because underground "
        "rhizomes send up new shoots, so rhizomes store "
        "energy and shoots grow fast.")
for ask in (
        "design a rota", "invent a rota",
        "create a system", "give us a plan",
        "come up with a system for them",
        "arrange things so the shelves stay full",
        "what should the caretakers do each morning?",
        "outline a method for the wardens",
        "sort out the depot shelves"):
    bad = {"status": "derived", "confidence": 0.45,
           "new_idea": LEAK, "mind_says": "",
           "candidates": [],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._transfer_leak_gate(
        fresh(SEEDS), ask, dict(bad))
    head = (out.get("new_idea") or "").lower()
    assert "rhizome" not in head and \
        "bamboo" not in head, (ask, out["status"], head)
    print("OK F6 sparse", ask, out["status"])

# recall control: shared concepts, quoting stands
bad = {"status": "done", "confidence": 0.5,
       "new_idea": LEAK, "mind_says": "",
       "candidates": [],
       "new_idea_provenance": {"tier": "derived"}}
out = te._transfer_leak_gate(
    fresh(SEEDS), "why do bamboo groves spread?",
    dict(bad))
assert out["status"] == "done" and \
    "rhizomes" in out["new_idea"], out
print("OK F6 recall control stands")

# same-domain controls: tea shop / clinic mechanism
for seeds, ask, head in (
        (["tea shop customers return when the morning "
          "tea is strong and the queue moves fast",
          "the tea shop keeps regulars because the "
          "counter serves the queue in order"],
         "how can the tea shop keep customers coming "
         "back each morning?",
         "Tea shop customers return when the morning "
         "tea is strong and the queue moves fast, so "
         "serve the queue in order at the counter."),
        (["clinic patients wait less when the nurse "
          "calls names in token order",
          "the clinic queue shortens because tokens "
          "spread arrivals across the morning"],
         "how can the clinic shorten patient waiting?",
         "Clinic patients wait less when the nurse "
         "calls names in token order, because tokens "
         "spread arrivals across the morning.")):
    bad = {"status": "derived", "confidence": 0.45,
           "new_idea": head, "mind_says": "",
           "candidates": [],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._transfer_leak_gate(
        fresh(seeds), ask, dict(bad))
    assert out["status"] == "derived" and \
        out["new_idea"] == head, (ask, out)
    print("OK F6 same-domain control", ask[:30])

# ---- F8 reporting-verb indirect questions ----
for q in (
        "establish how smoke calms bees",
        "advise us on how smoke calms bees",
        "figure out why smoke calms bees",
        "inquire into how smoke calms bees",
        "ascertain whether smoke calms bees",
        "verify how smoke calms bees",
        "discover why smoke calms bees",
        "examine how smoke calms bees",
        "look into whether smoke calms bees",
        "work out how smoke calms bees",
        "sort out why smoke calms bees",
        "pinpoint where smoke calms bees",
        "identify which smoke calms bees",
        "establish for the record how smoke calms bees",
        "figure out for the team why smoke calms bees",
        "to establish how smoke calms bees is the "
        "first task",
        "you should establish how smoke calms bees",
        "we need you to establish how smoke calms bees",
        "help us establish how smoke calms bees",
        "kindly ascertain how smoke calms bees",
        "go and verify how smoke calms bees",
        "first establish how smoke calms bees",
        "now establish how smoke calms bees",
        "the task is to establish how smoke calms bees",
        "our job: establish how smoke calms bees",
        "before noon, establish how smoke calms bees",
        "establishing how smoke calms bees comes first",
        "they want to know how smoke calms bees",
        "she wants to know why smoke calms bees"):
    assert is_question_text(q), q
    assert extract_relations(q) == [], \
        (q, extract_relations(q))
print("OK F8 indirect questions mint nothing")

for a in (
        "smoke calms bees during harvest",
        "the manual establishes that smoke calms bees",
        "researchers discovered that smoke calms bees"):
    assert not is_question_text(a), a
    assert extract_relations(a), a
print("OK F8 assertions untouched")

# ---- reserved-name normalisation ----
_api = open(os.path.join(
    os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "api.py")).read()
_fn = _api[_api.index("def _is_reserved_name"):]
_fn = _fn[:_fn.index("\n\n\n")]
_ns = {"re": re, "unicodedata": unicodedata}
exec(_fn, _ns)
reserved = _ns["_is_reserved_name"]
for name in (
        "owner", "Owner", "owner.", "owner!", "(owner)",
        "[owner]", "owner:", "owner-", "-owner",
        "owner_", "_owner", "o.w.n.e.r", "own er",
        "own\u200ber", "\u200bowner", "\uff2fwner",
        "owner/", "owner#", "'owner'", '"owner"',
        "o\u0301wner", "untrusted", "untrusted.",
        "un-trusted", "un trusted", "un_trusted",
        "(untrusted)", "untrus\u200bted",
        "owner agent", "untrusted bot"):
    assert reserved(name), repr(name)
for name in (
        "owners", "ownerly", "owner-1", "untrustworthy",
        "the owner", "kabir", "owner2", ""):
    assert not reserved(name), repr(name)
print("OK reserved-name variants")
print("mahnoor f6f8 reserved round OK")
