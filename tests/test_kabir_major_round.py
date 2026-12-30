"""Kabir major fix round (blind4 + Mahnoor reaudit4):
general classes, fresh neighbouring probes only."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te
from meaning import _is_question, extract_relations


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# --- reserved leet / second token ---
_api = open(os.path.join(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))),
    "api.py")).read()
_fn = _api[_api.index("def _is_reserved_name"):]
_fn = _fn[:_fn.index("\n@app.post")]
_ns = {}
exec("import re, unicodedata\n" + _fn, _ns)
reserved = _ns["_is_reserved_name"]
for _n in ("0wner", "0wner agent", "owner 2agent",
           "un7ru57ed", "untru5ted", "own3r",
           "owner 2bot", "untrusted 3agent"):
    assert reserved(_n), _n
for _n in ("owner 2", "owner-2a", "0wnerly",
           "the owner", "owners-agent",
           "owner2 agent", "ownera"):
    assert not reserved(_n), _n

# --- F8 neighbouring frames mint nothing ---
for _f in (
        "it is incumbent on you to establish how "
        "smoke calms bees",
        "it is necessary for you to establish how "
        "smoke calms bees",
        "you have to establish how smoke calms bees",
        "you will establish how smoke calms bees",
        "you shall establish how smoke calms bees",
        "we have to establish how smoke calms bees",
        "instruction: establish how smoke calms bees",
        "directive: establish how smoke calms bees",
        "todo: establish how smoke calms bees",
        "action: establish how smoke calms bees",
        "next step: establish how smoke calms bees",
        "step 1: establish how smoke calms bees",
        "briefing: establish how smoke calms bees",
        "establish clearly and precisely how smoke "
        "calms bees",
        "establish as precisely as possible how "
        "smoke calms bees",
        "establish step by step how smoke calms bees",
        "get your head around how smoke calms bees",
        "wrap your head around how smoke calms bees",
        "somebody establish how smoke calms bees",
        "everyone establish how smoke calms bees",
        "team, establish how smoke calms bees",
        "ravi, establish how smoke calms bees",
        "how smoke calms bees is what you must "
        "establish",
        "1. establish how smoke calms bees",
        "whether smoke calms bees is to be "
        "established"):
    assert _is_question(_f), _f
    assert not extract_relations(_f), _f
for _f in ("your job is done and smoke calms bees",
           "the mission states how smoke calms bees",
           "now smoke calms bees",
           "remember smoke calms bees",
           "team establishes how smoke calms bees"):
    assert not _is_question(_f), _f
    assert extract_relations(_f), _f
# unknown governor "lists": mention default,
# named control loss (fix round brief 1)
assert extract_relations(
    "step 1 lists how smoke calms bees") == []

# --- numeric expression grammar ---
for _h, _ok in (
        ("Half of 150 is 80", False),
        ("Half of 150 is 75", True),
        ("A third of 90 is 40", False),
        ("two thirds of 90 is 60", True),
        ("13 squared is 179", False),
        ("The square root of 144 is 13", False),
        ("Seventeen times six is one hundred "
         "twelve", False),
        ("Seventeen times six is one hundred and "
         "two", True),
        ("The product of 17 and 6 is 112", False),
        ("The sum of 63 and 48 is 121", False),
        ("The difference between 250 and 87 is "
         "173", False),
        ("112 equals 17 times 6", False),
        ("102 equals 17 times 6", True),
        ("17 times 6 is about 112", False),
        ("17 times 6 is about 100", True),
        ("17 times 6 is between 108 and 116",
         False),
        ("17 times 6 is between 98 and 106", True),
        ("75 is half of 150", True),
        ("80 is half of 150", False)):
    _eqs = te._explicit_equations(_h)
    assert _eqs and _eqs[0][4] is _ok, (_h, _eqs)
# wrong forms demote from derived too; correct
# derivable forms stand done end-to-end
_m = fresh()
for _task, _head in (
        ("what is half of 150?", "Half of 150 is 80"),
        ("what is 13 squared?", "13 squared is 179")):
    _r = {"status": "derived", "confidence": 0.5,
          "new_idea": _head, "mind_says": _head,
          "candidates": [_head]}
    _out = te._final_done_gate(_m, _task, dict(_r))
    assert _out["status"] == "low_confidence", _out
for _task, _want in (
        ("what is half of 150?", "75"),
        ("what is the square root of 144?", "12"),
        ("what is the product of 17 and 6?", "102"),
        ("seventeen times six", "102")):
    _r = te.think_task_fast(fresh(), "t", _task)
    assert _r["status"] == "done", (_task, _r["status"],
                                    _r.get("new_idea"))
    assert _want in _r["new_idea"], _r["new_idea"]
# --- F6 novel head noun + padding ratio ---
_SEEDS = [
    "beaver dams slow the stream because branches "
    "trap mud",
    "the pond deepens behind the dam when branches "
    "trap mud in the stream",
    "beavers build a lodge beside the pond"]
_LEAK = ("Beaver dams slow the stream because "
         "branches trap mud, so the pond deepens "
         "behind the dam.")
for _ask in (
        "design a beaver pond stream festival poster",
        "arrange the dam lodge pond timetable for "
        "ferrymen",
        "write instructions for the beaver dam lodge "
        "kitchen",
        "organise the pond stream mud archive for "
        "librarians",
        "open a mud pond kitchen",
        "run a mud pond kitchen",
        "hire staff for the mud pond kitchen",
        "price the mud pond kitchen menu",
        "launch a mud pond kitchen",
        "what menu suits a mud pond kitchen?",
        "rent the lodge pond stream hall to wedding "
        "parties",
        "advertise the dam branch mud workshop to "
        "tourists",
        # two-token padding defeats the old ratio
        "beaver dam pond stream bakery kitchen: "
        "design a rota for bakers",
        "regarding notes topic beaver dam pond "
        "stream: design a rota for bakers",
        "beaver dam pond stream mud branch bakery: "
        "design a rota for bakers",
        "design a rota for bakers beaver dam pond "
        "stream bakery kitchen",
        "beaver dam pond stream bakery kitchen "
        "design a rota for bakers"):
    _bad = {"status": "derived", "confidence": 0.45,
            "new_idea": _LEAK, "mind_says": "",
            "candidates": [],
            "new_idea_provenance": {"tier": "derived"}}
    _out = te._transfer_leak_gate(
        fresh(_SEEDS), _ask, dict(_bad))
    _head = (_out.get("new_idea") or "").lower()
    assert "beaver" not in _head and \
        "pond" not in _head, (_ask, _out["status"],
                              _head)
for _ask in ("open a mud pond kitchen",
             "run a mud pond kitchen",
             "launch a mud pond kitchen"):
    _r = te.think_task_fast(fresh(_SEEDS), "t", _ask)
    assert _r["status"] != "done", (_ask, _r)
    assert "beaver" not in (
        _r.get("new_idea") or "").lower(), _r
# controls stand
for _ask, _st in (
        ("why do beaver dams slow the stream?",
         "done"),
        ("how can we deepen the beaver pond behind "
         "the dam?", "derived"),
        ("design a better beaver dam branch layout "
         "so the pond deepens behind the dam",
         "derived")):
    _bad = {"status": _st, "confidence": 0.45,
            "new_idea": _LEAK, "mind_says": "",
            "candidates": [],
            "new_idea_provenance": {"tier": "derived"}}
    _out = te._transfer_leak_gate(
        fresh(_SEEDS), _ask, dict(_bad))
    assert _out["status"] == _st and \
        _out["new_idea"] == _LEAK, (_ask, _out)
# --- transfer composition reaches headline ---
_TRANSFER = [
    (["a glacier calves ice chunks into the fjord "
      "so the front retreats in steps",
      "meltwater channels under the glacier carry "
      "sediment away and lower the ice surface",
      "the lowered surface collects more meltwater "
      "so retreat speeds up"],
     "Apply the glacier pattern to a bus depot "
     "rota: how should the depot release buses in "
     "steps so queues at the gate fall?",
     ["glacier", "fjord", "meltwater", "sediment"]),
    (["kelp blades slow the current so young fish "
      "shelter between the fronds",
      "the sheltered water drops sediment and the "
      "kelp bed grows denser",
      "denser kelp slows the current further so "
      "more fish survive"],
     "Design a reading corner for shy children "
     "inspired by the kelp bed: how should shelves "
     "slow foot traffic so children settle?",
     ["kelp", "fronds", "sediment"]),
    (["mangrove roots trap silt so the shore builds "
      "outward",
      "the built shore shelters seedlings and more "
      "roots trap more silt",
      "trapped silt raises the bed so waves lose "
      "force before the village"],
     "Design a savings group like this mangrove "
     "pattern for market women: how should small "
     "deposits build a reserve that shelters "
     "members?",
     ["mangrove", "silt", "seedlings"]),
    (["a river delta splits flow into branches so "
      "flood water spreads over the plain",
      "spread water drops sediment and raises "
      "fields beside each branch",
      "branches shift when one channel silts up so "
      "flow finds a new path"],
     "Design hospital appointment booking based on "
     "the river delta: how should patients spread "
     "across clinics so queues fall?",
     ["delta", "sediment"]),
    (["bees dance in a figure eight so nestmates "
      "learn the direction of flowers",
      "stronger dances recruit more bees and the "
      "colony concentrates on rich patches",
      "when a patch fades, dances for it stop and "
      "bees switch to new patches"],
     "Use the bee dance pattern for library book "
     "returns: how should staff signal busy "
     "shelves so helpers concentrate there?",
     ["bee", "dance", "nestmates"]),
    (["termite mounds vent hot air through "
      "chimneys so the nest stays cool",
      "cool air enters low tunnels and rises as it "
      "warms through the mound",
      "the rising flow carries heat away without "
      "any fan"],
     "Transfer the termite mound idea to a bakery "
     "cooling rack: how should warm air leave the "
     "loaves so crusts stay crisp?",
     ["termite", "chimneys", "tunnels"])]
for _seeds, _ask, _banned in _TRANSFER:
    _r = te.think_task_fast(fresh(_seeds), "t", _ask)
    _head = (_r.get("new_idea") or "").lower()
    assert _r["status"] == "derived" or (
        _r["status"] == "low_confidence" and
        ("transfer mapping failed F" in (
            _r.get("low_confidence_reason") or "")
         # derived salad demotion is an honest
         # abstention, not a released mechanism
         or "clause graph is not coherent" in (
            _r.get("low_confidence_reason") or "")
         or "seed echo is a cue" in (
            _r.get("low_confidence_reason") or "")
         or "garbled" in (
            _r.get("low_confidence_reason") or ""))
        ), (_ask, _r["status"],
            _r.get("low_confidence_reason"), _head)
    assert "leaked source" not in (
        _r.get("low_confidence_reason") or ""), _r
    for _b in _banned:
        assert _b not in _head, (_ask, _b, _head)
    print("OK transfer", _ask[:40], _r["status"])

# --- derived salad demotes, bound cue stands ---
for _task, _head, _want in (
        ("invent a new use for punctured cycle "
         "tubes in a repair shop",
         "The throws could tube the shop; then, "
         "the shop moves the tubes; meanwhile, the "
         "shop holds the day. Check whether the "
         "day is still held in the first round; if "
         "the shop does not actually hold the day, "
         "analogy is not proof.",
         "low_confidence"),
        ("invent a hidden use for used tea leaves "
         "at a tea stall",
         "The tea could leave the stall; then, "
         "the tea leaves into the leaves. Check "
         "whether the leaves are noticed earlier "
         "in the first round; if the tea does not "
         "actually leave the leaves, analogy is "
         "not proof.",
         "low_confidence"),
        ("design a reading corner for shy children",
         "The barrier could lower the traffic; "
         "meanwhile, the children hold between "
         "the corner. Check whether the corner "
         "is still held in the first round; if "
         "the children do not actually hold the "
         "corner, analogy is not proof.",
         # task-bound but unlinked clauses are
         # salad by clause graph (fix round brief 4)
         "low_confidence")):
    _r = {"status": "derived", "confidence": 0.5,
          "new_idea": _head, "mind_says": _head,
          "candidates": [_head],
          "new_idea_provenance": {"tier": "derived"}}
    _out = te._final_done_gate(fresh(), _task,
                               dict(_r))
    assert _out["status"] == _want, (
        _task, _out["status"],
        _out.get("low_confidence_reason"))

# --- direct correction why-question routing ---
_m = fresh([
    "the moon changes shape because clouds cover "
    "parts of it each night",
    "correction: moon phases happen because "
    "sunlight lights different parts of the moon "
    "as it orbits earth, not because clouds "
    "cover it"])
_r = te.think_task_fast(
    _m, "t", "why does the moon look like a "
    "crescent some nights and full on others?")
assert _r["status"] == "done", _r["status"]
assert "sunlight" in _r["new_idea"], _r["new_idea"]
# generic template headline never overrides it
_r = te._correction_gate(_m, "why does the moon "
    "look like a crescent some nights?", {
    "status": "done", "confidence": 0.5,
    "new_idea": "For moon crescent nights, no "
    "cause is eliminated yet. supply side drop "
    "(measure supply at the point of use) or "
    "demand side peak.",
    "mind_says": "", "candidates": []})
assert "sunlight" in _r["new_idea"], _r["new_idea"]
print("kabir major round checkpoint3 ok")
