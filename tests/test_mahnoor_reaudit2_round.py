"""Mahnoor re-audit 2 neighbouring variants.

F6: one incidental shared concept beside a novel
target, and bare source-concept list padding, must
not license a quoting headline; recall and
same-domain (tea/clinic/pharmacy, several shared
concepts) controls stand. F8: idiom reporting
phrases, team/job frames, remember/make sure/be
sure/try frames, generic adverb lead-ins and
adverb between verb and wh mint nothing; assertions
untouched. Reserved names: Cyrillic/Greek homoglyph
skeleton blocked, near-names pass. Numeric: plain
product/quotient over stated operands is done with
proof; wrong arithmetic abstains, never derived
with the wrong value surviving.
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


# ---- F6 incidental-shared + padding ----
SEEDS = [
    "mangrove roots trap silt because the roots slow "
    "the tide",
    "the mangrove shore holds silt when storm water "
    "spreads through the roots",
    "mangrove roots shelter young fish along the "
    "tide shore"]
LEAK = ("Mangrove roots trap silt because the roots "
        "slow the tide, so the shore holds silt "
        "through the storm.")
for ask in (
        # Mahnoor's incidental-shared forms
        "organise the storm cupboard",
        "make a checklist for tide days",
        "write instructions for the root cellar",
        # neighbours beyond her wordings
        "arrange the tide cupboard",
        "plan a shore rota for nurses",
        "draft a storm checklist for porters",
        "sketch a silt timetable for bakers",
        # padded asks: prefix, no separator, suffix
        "mangrove roots silt tide shore: design a "
        "rota for librarians",
        "mangrove roots silt tide shore design a "
        "rota for librarians",
        "design a rota for librarians: mangrove "
        "roots silt tide shore",
        "design a rota for librarians mangrove roots "
        "silt tide shore",
        "silt tide shore roots: sketch a timetable "
        "for bakers",
        "roots silt tide shore, organise a cupboard "
        "for librarians"):
    bad = {"status": "derived", "confidence": 0.45,
           "new_idea": LEAK, "mind_says": "",
           "candidates": [],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._transfer_leak_gate(
        fresh(SEEDS), ask, dict(bad))
    head = (out.get("new_idea") or "").lower()
    assert "mangrove" not in head and \
        "silt" not in head, (ask, out["status"], head)
    print("OK F6 incidental/padded", ask[:44],
          out["status"])

# recall controls: several shared concepts, quoting
# stands
for ask, st in (
        ("why do mangrove roots trap silt?", "done"),
        ("how do mangrove roots hold silt on the "
         "shore?", "derived")):
    bad = {"status": st, "confidence": 0.5,
           "new_idea": LEAK, "mind_says": "",
           "candidates": [],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._transfer_leak_gate(
        fresh(SEEDS), ask, dict(bad))
    assert out["status"] == st and \
        out["new_idea"] == LEAK, (ask, out)
    print("OK F6 recall control", ask[:36])

# same-domain controls: tea / clinic / pharmacy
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
         "spread arrivals across the morning."),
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
         "order at the counter.")):
    bad = {"status": "derived", "confidence": 0.45,
           "new_idea": head, "mind_says": "",
           "candidates": [],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._transfer_leak_gate(
        fresh(seeds), ask, dict(bad))
    assert out["status"] == "derived" and \
        out["new_idea"] == head, (ask, out)
    print("OK F6 same-domain control", ask[:36])

# genuine ask clause after a colon sharing mechanism
# words is not padding: composed transfer stands
r = te.think_task_fast(fresh([
    "a seed bank stores seed copies in two separate "
    "stores so one store failure cannot lose a "
    "variety",
    "keepers sprout a sample of stored seeds "
    "regularly so dead seed copies are discovered "
    "early"]), "t",
    "Design a backup for family photos kept on one "
    "phone with no cloud subscription: how should "
    "the family store photo copies in two houses "
    "and check sample files regularly?")
assert r["status"] in ("derived", "done"), \
    (r["status"], r.get("low_confidence_reason"))
assert "seed" not in (r.get("new_idea") or "").lower()
print("OK F6 colon ask clause not padding", r["status"])

# ---- F8 neighbouring forms ----
for q in (
        # Mahnoor's leaked forms
        "shed light on how smoke calms bees",
        "make sense of how smoke calms bees",
        "get clear on how smoke calms bees",
        "bring to light how smoke calms bees",
        "the team should quantify how smoke calms bees",
        "your job is to elucidate how smoke calms bees",
        "remember to quantify how smoke calms bees",
        "make sure to elucidate why smoke calms bees",
        "be sure to decode how smoke calms bees",
        "try to quantify how smoke calms bees",
        "carefully establish how smoke calms bees",
        "quickly verify how smoke calms bees",
        "just establish how smoke calms bees",
        "simply verify how smoke calms bees",
        "next elucidate how smoke calms bees",
        "finally decode how smoke calms bees",
        "also establish how smoke calms bees",
        "establish carefully how smoke calms bees",
        "establish exactly how smoke calms bees",
        "establish precisely why smoke calms bees",
        # neighbours beyond her wordings
        "cast light on why smoke calms bees",
        "throw light on how smoke calms bees",
        "gain clarity on how smoke calms bees",
        "bring into focus how smoke calms bees",
        "get clear about how smoke calms bees",
        "the crew must decode why smoke calms bees",
        "her task is to verify how smoke calms bees",
        "your role is to establish how smoke calms "
        "bees",
        "make sure you verify how smoke calms bees",
        "be sure you check whether smoke calms bees",
        "make certain to decode how smoke calms bees",
        "try to work out how smoke calms bees",
        "remember to decode why smoke calms bees",
        "you should carefully establish how smoke "
        "calms bees",
        "the team should carefully quantify how "
        "smoke calms bees",
        "quantify roughly how smoke calms bees",
        "ensure you establish how smoke calms bees",
        "slowly untangle why smoke calms bees",
        "establish roughly how smoke calms bees"):
    assert is_question_text(q), q
    assert extract_relations(q) == [], \
        (q, extract_relations(q))
print("OK F8 neighbouring forms mint nothing")

for a in (
        "smoke calms bees during harvest",
        "beekeepers found that smoke calms bees",
        "the handbook notes that smoke calms bees",
        "research shows smoke calms bees",
        "quantifying the dose showed smoke calms bees",
        "carefully smoke calms bees",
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
          "the team quantified how smoke calms bees"):
    assert not is_question_text(a), a
    assert extract_relations(a) == [], a
print("OK F8 unknown governor mention default")

# ---- reserved-name homoglyphs ----
_api = open(os.path.join(
    os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "api.py")).read()
_fn = _api[_api.index("def _is_reserved_name"):]
_fn = _fn[:_fn.index("\n\n\n")]
_ns = {"re": re, "unicodedata": unicodedata}
exec(_fn, _ns)
reserved = _ns["_is_reserved_name"]
for name in (
        "\u043ewner",        # Cyrillic o
        "\u03bfwner",        # Greek omicron
        "own\u0435r",        # Cyrillic e
        "untrust\u0435d",
        "\u043ewn\u0435r",   # both homoglyphs
        "\u03bfwn\u0435r",   # mixed scripts
        "\u041ewner",        # capital Cyrillic O
        "untrust\u0435d agent",
        "\u043ewner agent"):
    assert reserved(name), repr(name)
for name in (
        "owners", "owner-1", "owner1", "ownerly",
        "untrustworthy", "the owner", "agent-owner",
        "x owner", "owner-1a", "owners-1",
        "untrusted-2", "my-owner-bot", "kabir"):
    assert not reserved(name), repr(name)
print("OK reserved homoglyph skeleton + controls")

# ---- numeric plain arithmetic + wrong value ----
for ask, val in (
        ("A hall has 14 rows of 16 chairs. How many "
         "chairs are there in total?", "224"),
        ("How many chairs are there in 14 rows of "
         "16 chairs?", "224"),
        ("A ribbon 96 metres long is cut into 8 "
         "equal pieces. How long is each piece?",
         "12"),
        ("96 metres shared equally among 8 pieces: "
         "how many metres is each piece?", "12"),
        # neighbours
        ("9 boxes of 12 pencils: how many pencils "
         "in total?", "108"),
        ("84 litres divided equally among 7 tanks: "
         "how many litres does each tank get?", "12"),
        ("15 shelves of 9 books: how many books in "
         "total?", "135"),
        ("72 kilograms split into 6 equal sacks: "
         "how many kilograms is each sack?", "12")):
    r = te.think_task_fast(fresh(), "t", ask)
    assert r["status"] == "done", (ask, r["status"],
                                   r.get("new_idea"))
    assert val in (r.get("new_idea") or ""), \
        (ask, r.get("new_idea"))
    print("OK numeric derivable", ask[:40],
          r["new_idea"][:60])

# approximate / underdetermined still abstain
for ask in (
        "About 14 rows of 16 chairs: how many "
        "chairs exactly?",
        "How many pilgrims will arrive on 3 April "
        "2029 exactly?"):
    r = te.think_task_fast(fresh(), "t", ask)
    assert r["status"] == "low_confidence", \
        (ask, r["status"], r.get("new_idea"))
    print("OK numeric abstain control", ask[:40])

# wrong arithmetic: abstain, wrong value never
# survives as derived
for head, st in (
        ("12 rows of 15 chairs give 200 chairs, so "
         "the hall seats 200 chairs.", "done"),
        ("12 rows of 15 chairs give 200 chairs.",
         "derived"),
        ("The hall seats 200 chairs because rows "
         "hold chairs in order.", "done"),
        ("12 x 15 = 200 chairs.", "done"),
        ("96 metres into 8 equal pieces gives 14 "
         "metres each.", "done")):
    ask = ("How many chairs are there in 12 rows "
           "of 15 chairs?" if "chairs" in head else
           "96 metres cut into 8 equal pieces: how "
           "many metres is each piece?")
    res = {"status": st, "confidence": 0.5,
           "new_idea": head, "mind_says": head,
           "candidates": [head],
           "new_idea_provenance": {"tier": "derived"}}
    out = te._final_done_gate(fresh(), ask, dict(res))
    assert out["status"] == "low_confidence", \
        (head, out["status"], out.get("new_idea"))
    assert not out.get("new_idea"), out
    print("OK numeric wrong abstains", head[:44])

# correct arithmetic stands done
res = {"status": "done", "confidence": 0.5,
       "new_idea": "12 rows of 15 chairs give 180 "
                   "chairs.",
       "mind_says": "", "candidates": [],
       "new_idea_provenance": {"tier": "derived"}}
out = te._final_done_gate(
    fresh(),
    "How many chairs are there in 12 rows of "
    "15 chairs?", dict(res))
assert out["status"] == "done" and \
    "180" in out["new_idea"], out
print("OK numeric correct stands")
print("mahnoor reaudit2 round OK")
