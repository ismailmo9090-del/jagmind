"""Mahnoor re-audit 3 neighbouring variants.

F6: two incidental shared concepts beside a foreign
target head noun under a creative verb, and one-token
padding, must not license a quoting headline; recall
and same-domain (tea/clinic/pharmacy/bakery: domain
entity + several mechanism concepts, or no novel
target) controls stand. F8: get to grips with, it is
your job to, you are to, let's, label prefixes, set
out to, begin/start by gerund, adverbial phrases
between verb and wh, meanwhile/afterwards lead-ins
mint nothing; assertions untouched. Reserved names:
small caps, Georgian, Coptic, IPA, enclosed/regional
indicator folds and alpha-led second token blocked,
near-names pass. Numeric: wrong unit-less arithmetic
abstains and clears from both statuses, correct bare
arithmetic stands done, tank answers in asked unit.
"""
import os, re, sys, tempfile, unicodedata
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store
import task_engine as te
from meaning import is_question_text, extract_relations


def fresh(seeds=()):
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    for s in seeds:
        m.observe(s, source="test")
    return m


# ---- F6 2-shared incidental + 1-token padding ----
SEEDS = [
    "beaver dams slow the stream because branches "
    "trap mud",
    "the pond deepens behind the dam when branches "
    "trap mud in the stream",
    "beavers build a lodge beside the pond"]
LEAK = ("Beaver dams slow the stream because "
        "branches trap mud, so the pond deepens "
        "behind the dam.")
for ask in (
        # Mahnoor's 2-shared incidental forms
        "organise the mud pond kitchen",
        "write instructions for the dam lodge kitchen",
        "design a pond stream festival poster",
        "arrange the stream dam timetable for ferrymen",
        "organise the beaver pond archive",
        # neighbours beyond her wordings
        "plan a mud stream bakery rota",
        "compose a lodge pond songbook",
        "prepare the dam stream festival menu",
        "make a branch mud checklist for porters",
        "sketch a beaver stream timetable for nurses",
        # 1-token padding, every separator position
        "Regarding beaver dam pond stream: design a "
        "rota for bakers",
        "notes beaver dam pond stream: design a rota "
        "for bakers",
        "beaver dam pond stream bakery: design a "
        "rota for bakers",
        "regarding beaver dam pond stream design a "
        "rota for bakers",
        "design a rota for bakers beaver dam pond "
        "stream bakery",
        "design a rota for bakers, beaver dam pond "
        "stream",
        "beaver dam pond stream, design a rota for "
        "bakers",
        "topic beaver dam pond: organise a kitchen "
        "rota",
        "design a rota for bakers; notes beaver dam "
        "pond stream"):
    bad = {"status": "derived", "confidence": 0.45,
           "new_idea": LEAK, "mind_says": "",
           "candidates": [],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._transfer_leak_gate(
        fresh(SEEDS), ask, dict(bad))
    head = (out.get("new_idea") or "").lower()
    assert "beaver" not in head and \
        "pond" not in head, (ask, out["status"], head)
    print("OK F6 2-shared/padded", ask[:44],
          out["status"])

# recall + same-domain controls stand: domain entity
# named with several mechanism concepts shared, or
# no novel target at all (clinic)
for seeds, ask, head, st in (
        (SEEDS, "why do beaver dams slow the stream?",
         LEAK, "done"),
        (SEEDS, "how does the beaver pond deepen "
         "behind the dam?", LEAK, "derived"),
        (["tea shop customers return when the morning "
          "tea is strong and the queue moves fast",
          "the tea shop keeps regulars because the "
          "counter serves the queue in order"],
         "how can the tea shop keep customers coming "
         "back each morning?",
         "Tea shop customers return when the morning "
         "tea is strong and the queue moves fast, so "
         "serve the queue in order at the counter.",
         "derived"),
        (["clinic patients wait less when the nurse "
          "calls names in token order",
          "the clinic queue shortens because tokens "
          "spread arrivals across the morning"],
         "how can the clinic shorten patient waiting?",
         "Clinic patients wait less when the nurse "
         "calls names in token order, because tokens "
         "spread arrivals across the morning.",
         "derived"),
        (["pharmacy counter queue moves faster when "
          "prescriptions are sorted before the "
          "morning rush",
          "the pharmacy serves patients in token "
          "order so the counter queue stays short"],
         "design a faster pharmacy counter layout "
         "for the morning queue",
         "Pharmacy counter queue moves faster when "
         "prescriptions are sorted before the "
         "morning rush, so serve patients in token "
         "order at the counter.", "derived"),
        (["bakery ovens bake morning trays while the "
          "counter queue moves in token order",
          "the bakery serves customers from trays "
          "sorted before the morning rush"],
         "design a faster bakery counter layout for "
         "the morning queue",
         "Bakery ovens bake morning trays while the "
         "counter queue moves in token order, so "
         "sort trays before the morning rush at the "
         "counter.", "derived")):
    bad = {"status": st, "confidence": 0.45,
           "new_idea": head, "mind_says": "",
           "candidates": [],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._transfer_leak_gate(
        fresh(seeds), ask, dict(bad))
    assert out["status"] == st and \
        out["new_idea"] == head, (ask, out)
    print("OK F6 control stands", ask[:40])

# ---- F8 neighbouring forms ----
for q in (
        # Mahnoor's leaked forms
        "get to grips with how smoke calms bees",
        "it is your job to establish how smoke calms "
        "bees",
        "you are to establish how smoke calms bees",
        "let's establish how smoke calms bees",
        "task: establish how smoke calms bees",
        "objective: establish how smoke calms bees",
        "note to self: establish how smoke calms bees",
        "set out to establish how smoke calms bees",
        "begin by establishing how smoke calms bees",
        "start by verifying how smoke calms bees",
        "establish once and for all how smoke calms "
        "bees",
        "establish in detail how smoke calms bees",
        "meanwhile establish how smoke calms bees",
        "afterwards establish how smoke calms bees",
        # neighbours beyond her wordings
        "come to terms with how smoke calms bees",
        "it is your duty to verify whether smoke "
        "calms bees",
        "you're to check how smoke calms bees",
        "let's now verify how smoke calms bees",
        "goal: verify how smoke calms bees",
        "aim: establish why smoke calms bees",
        "note: check whether smoke calms bees",
        "your objective: establish how smoke calms "
        "bees",
        "proceed by checking how smoke calms bees",
        "begin with establishing how smoke calms bees",
        "start off by verifying how smoke calms bees",
        "set about establishing how smoke calms bees",
        "go on to establish how smoke calms bees",
        "establish at length how smoke calms bees",
        "establish in full how smoke calms bees",
        "verify beyond doubt whether smoke calms bees",
        "subsequently establish how smoke calms bees",
        "thereafter verify how smoke calms bees",
        "in detail establish how smoke calms bees",
        "the aim is to establish how smoke calms bees",
        "it falls to you to establish how smoke "
        "calms bees",
        "it is up to you to establish how smoke "
        "calms bees",
        "the team should set out to establish how "
        "smoke calms bees",
        "you must begin by establishing how smoke "
        "calms bees",
        "meanwhile, carefully establish how smoke "
        "calms bees",
        "establish first and foremost how smoke "
        "calms bees"):
    assert is_question_text(q), q
    assert extract_relations(q) == [], \
        (q, extract_relations(q))
print("OK F8 neighbouring forms mint nothing")

for a in (
        "the manual explains how smoke calms bees",
        "she clarified how smoke calms bees",
        "researchers investigated how smoke calms "
        "bees and confirmed the effect",
        "carefully applied smoke calms bees",
        "please note smoke calms bees",
        "we should remember smoke calms bees",
        "the report establishes how smoke calms bees",
        "smoke calms bees during harvest",
        "in the morning smoke calms bees",
        "note smoke calms bees",
        "finally smoke calms bees"):
    assert not is_question_text(a), a
    assert extract_relations(a), a
print("OK F8 assertions untouched")
# unknown-governor default (fix round brief 1):
# elucidates / sheds light / quantified are not
# known assertion-transparent governors, so the
# complement is mentioned and mints nothing --
# a named control loss, not a question either
for a in ("the report elucidates how smoke calms bees",
          "the report sheds light on how smoke calms bees",
          "the team quantified how smoke calms bees",
          "task lists how smoke calms bees"):
    assert not is_question_text(a), a
    assert extract_relations(a) == [], a
print("OK F8 unknown governor mention default")

# ---- reserved-name folds ----
_api = open(os.path.join(
    os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "api.py")).read()
_fn = _api[_api.index("def _is_reserved_name"):]
_fn = _fn[:_fn.index("\n\n\n")]
_ns = {"re": re, "unicodedata": unicodedata}
exec(_fn, _ns)
reserved = _ns["_is_reserved_name"]
for name in (
        # small caps the old map half-covered
        "o\u1d21ner", "untru\ua731ted",
        "un\u1d1brusted", "untruste\u1d05",
        "o\u1d21\u0274\u1d07\u0280",
        # Georgian / Coptic / IPA
        "\u10ddwner", "own\u10d4r", "\u10e3ntrusted",
        "un\u10e2rusted", "owne\u10e0",
        "untru\u10e1ted", "ow\u10dcer",
        "\u2c9fwner", "own\u2c89r",
        "un\u2ca7rusted",
        "\u0254wner", "own\u0259r",
        "\u028cntrusted", "ow\u014ber",
        "\u0275wner", "\u00f8wner",
        # enclosed / regional indicator
        "\U0001f15ewner", "\U0001f164ntrusted",
        "\U0001f17ewner", "\U0001f184ntrusted",
        "\U0001f1fantrusted",
        # alpha-led second token
        "owner agent2", "owner bot2", "owner a1",
        "owner x9", "untrusted agent1",
        # neighbours
        "\u1d0f\u1d21\u0274\u1d07\u0280",
        "\u24dewner", "\u24e4ntrusted",
        "\u10adwner", "\u2c9ewner",
        "untruste\u2c87", "own\u025br",
        "\u028antrusted", "untrusted bot9"):
    assert reserved(name), repr(name)
for name in (
        "ownerly2", "untrustedx", "the-owner",
        "owners-agent", "trusted", "untrust",
        "ownerr", "owwner", "kabir", "mahnoor",
        "owner2 agent", "owner 2", "owner-2a",
        "owners", "owner-1", "owner1", "ownerly",
        "untrustworthy", "the owner", "agent-owner",
        "x owner", "owner-1a", "owners-1",
        "untrusted-2", "my-owner-bot"):
    assert not reserved(name), repr(name)
print("OK reserved folds + near-name controls")

# ---- numeric unit-less + tank unit ----
for head, st, ask in (
        ("17 times 6 is 112.", "done",
         "What is 17 times 6?"),
        ("17 times 6 is 112 chairs.", "derived",
         "What is 17 times 6?"),
        ("63 plus 48 is 121.", "derived", "63 plus 48"),
        ("96 divided by 8 is 14.", "done",
         "96 divided by 8"),
        ("20 percent of 150 is 35.", "derived",
         "20 percent of 150"),
        ("250 minus 87 is 173.", "done",
         "250 minus 87"),
        ("17 x 6 = 112", "derived", "17 x 6"),
        ("112 = 17 times 6", "done", "17 times 6"),
        ("48 plus 63 is 121.", "derived", "48 plus 63"),
        ("144 divided by 12 is 14.", "done",
         "144 divided by 12")):
    res = {"status": st, "confidence": 0.5,
           "new_idea": head, "mind_says": head,
           "candidates": [head],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._final_done_gate(fresh(), ask, dict(res))
    assert out["status"] == "low_confidence", \
        (head, out["status"], out.get("new_idea"))
    assert not out.get("new_idea"), out
    print("OK numeric wrong unit-less abstains",
          head[:36])

for head, ask in (
        ("17 times 6 is 102.", "What is 17 times 6?"),
        ("63 plus 48 is 111.", "63 plus 48")):
    res = {"status": "done", "confidence": 0.5,
           "new_idea": head, "mind_says": "",
           "candidates": [],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._final_done_gate(fresh(), ask, dict(res))
    assert out["status"] == "done" and \
        out["new_idea"] == head, out
    print("OK numeric correct unit-less stands", head)

# bare arithmetic + conversion derivable e2e
for ask, val in (
        ("What is 17 times 6?", "102"),
        ("63 plus 48", "111"),
        ("96 divided by 8", "12"),
        ("20 percent of 150", "30"),
        ("250 minus 87", "163"),
        ("63 + 48", "111"),
        ("How many minutes are there in 3 hours?",
         "180"),
        ("How many hours in 2 days?", "48"),
        ("How many metres in 2 kilometres?", "2000")):
    r = te.think_task_fast(fresh(), "t", ask)
    assert r["status"] == "done", (ask, r["status"],
                                   r.get("new_idea"))
    assert val in (r.get("new_idea") or ""), \
        (ask, r.get("new_idea"))
    print("OK numeric bare done", ask[:40],
          r["new_idea"][:50])

# tank answers in the asked unit
for ask, frag in (
        ("A tank holds 240 litres and drains at 12 "
         "litres per hour. How many hours does it "
         "last?", "20 hours"),
        ("A tank holds 500 litres and drains at 25 "
         "litres per day. How many hours does it "
         "last?", "480 hours"),
        ("A tank holds 100 litres and drains at 5 "
         "litres per hour. How many days does it "
         "last?", "0.83 days"),
        ("A tank holds 700 litres and drains at 100 "
         "litres per day. How many weeks does it "
         "last?", "1 weeks")):
    r = te.think_task_fast(fresh(), "t", ask)
    assert r["status"] == "done", (ask, r["status"],
                                   r.get("new_idea"))
    assert frag in (r.get("new_idea") or ""), \
        (ask, r.get("new_idea"))
    print("OK tank asked unit", frag)
print("mahnoor reaudit3 round OK")
