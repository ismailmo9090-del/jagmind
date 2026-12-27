"""Curiosity / information-seeking round (loop99 round 17).

Learning-progress-gated specific curiosity: Kang et al. 2009
inverted-U (curiosity peaks at half-known, P(1-P), scarce
resources spent in proportion), Oudeyer/Kaplan/Hafner 2007
learning progress (rank by expected error decrease, not error
level -- flat-high error is noise), Berlyne/Litman specific vs
diversive modes, Gruber/Gelman/Ranganath 2014 curiosity-state
encoding boost, Loewenstein 1994 gap deprivation restored only
on evidence. Each probe pair flips behaviour on the
manipulated variable only.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from mind import Mind
from store import Store

def fresh():
    m = Mind(Store(tempfile.mktemp(suffix=".db")))
    m.offline = True
    m.observe("people talk and trust grows with care",
              source="test")
    m.observe("rain helps crops grow in fields", source="test")
    return m

def q(chain, gain=0.8, unc=0.5, tick=0, **kw):
    d = {"question": "what links " + " ".join(chain) + "?",
         "chain": chain, "prediction": chain[-2:],
         "opened_tick": tick, "verified": False,
         "info_gain": gain, "uncertainty": unc, "attempts": 0}
    d.update(kw)
    return d

# 1. noise vs learnable: equal gain, region A error flat-high,
#    region B error falling -> B outranks A; swap -> flips.
m = fresh()
for e in (0.9, 0.9, 0.9, 0.9):
    m._region_touch(["alpha", "beta"], e)
for e in (0.9, 0.7, 0.5, 0.3):
    m._region_touch(["gamma", "delta"], e)
m.open_questions = [q(["alpha", "beta"]),
                    q(["gamma", "delta"])]
pend = m._rank_open_questions()
assert pend[0]["chain"] == ["gamma", "delta"], pend
assert pend[0]["pursuit"] > pend[1]["pursuit"], pend
print("1 learnable>noise pursuit",
      pend[0]["pursuit"], pend[1]["pursuit"])

# 2. inverted-U: k=0.05/0.5/0.95 (unc .95/.5/.05), equal gain
m = fresh()
m.open_questions = [q(["aa", "bb"], unc=0.95),
                    q(["cc", "dd"], unc=0.5),
                    q(["ee", "ff"], unc=0.05)]
pend = m._rank_open_questions()
assert pend[0]["chain"] == ["cc", "dd"], pend
peak = pend[0]["pursuit"]
assert all(x["pursuit"] < 0.4 * peak for x in pend[1:]), pend
print("2 inverted-U peak", peak,
      [x["pursuit"] for x in pend[1:]])

# 3. no force-resolution: sensed words touching nothing leave
#    the question pending, seek unchanged, attempts+refractory;
#    covering evidence resolves and restores seek.
m = fresh()
m.open_questions = [q(["harbour", "tide"], gain=0.9)]
seek0 = m.homeo.v.get("seek")
r = m._resolve_curiosity({"zebra", "quilt"},
                         evidence="unrelated", force=True)
assert r is None
qq = m.open_questions[0]
assert not qq["verified"] and qq["attempts"] == 1, qq
assert qq["refractory_until"] > m.tick_count, qq
assert m.homeo.v.get("seek") == seek0
r = m._resolve_curiosity({"harbour", "tide"},
                         evidence="harbour tide table",
                         force=True)
assert r and r["verified"], r
print("3 no-force then gated resolve", r["hit"])

# 4. cap regression: 25 pending + 5 verified -> top-16 pending
#    by pursuit kept, verified capped at 4, best present.
m = fresh()
m.open_questions = (
    [q([f"w{i}", f"x{i}"], gain=0.1 + 0.03 * i)
     for i in range(25)]
    + [q([f"v{i}", f"y{i}"], verified=True,
         resolution={"tick": i}) for i in range(5)])
pend = m._rank_open_questions()
assert len(pend) == 16, len(pend)
assert pend[0]["info_gain"] == 0.1 + 0.03 * 24, pend[0]
done = [x for x in m.open_questions if x.get("verified")]
assert len(done) == 4, len(done)
print("4 cap top16+done4 best", pend[0]["info_gain"])

# 5. near-duplicate merge: Jaccard>=0.6 pending chain merges,
#    queue length unchanged; different chain opens.
m = fresh()
m._open_question({"text": "how does harbour silt move?",
                  "chain": ["harbour", "silt", "tide"],
                  "coherence": 0.4}, ["tide"])
n0 = len(m.open_questions)
m._open_question({"text": "harbour silt tide again?",
                  "chain": ["harbour", "silt", "tide", "moon"],
                  "coherence": 0.4}, ["moon"])
assert len(m.open_questions) == n0, m.open_questions
m._open_question({"text": "why do orchards need bees?",
                  "chain": ["orchard", "bees", "blossom"],
                  "coherence": 0.4}, ["bees"])
assert len(m.open_questions) == n0 + 1
print("5 near-duplicate merge, distinct opens")

# 6. specific vs diversive explore bid.
m = fresh()
m.open_questions = []
b = {x["name"]: x for x in m._bids([])}["explore"]
assert b["curiosity_mode"] == "diversive", b
m.open_questions = [q(["harbour", "tide"], gain=0.95)]
b2 = {x["name"]: x for x in m._bids([])}["explore"]
assert b2["curiosity_mode"] == "specific", b2
assert b2["curiosity_chain"] == ["harbour", "tide"], b2
print("6 diversive->specific", b2["curiosity_pursuit"])

# 7. Gruber encoding boost: same text, with vs without a
#    pending high-pursuit question touching its words.
txt = "the harbour tide shapes when boats can leave safely"
m1 = fresh()
r1 = m1.observe(txt, source="test")
m2 = fresh()
m2.open_questions = [q(["harbour", "tide"], gain=0.95)]
r2 = m2.observe(txt, source="test")
assert r1.get("curiosity_encoding") is None, r1
assert r2.get("curiosity_encoding"), r2
assert r2["learning_rate"] > r1["learning_rate"], (r1, r2)
print("7 encoding boost", r1["learning_rate"],
      "->", r2["learning_rate"],
      r2["curiosity_encoding"]["multiplier"])

# 8. cost gate: pursuit below sense cost -> verify skips with
#    logged reason, question stays pending unforced.
m = fresh()
m.tick_count = 25
m.open_questions = [q(["aa", "bb"], gain=0.2, unc=0.5)]
m._curiosity_verify("explore")
assert m.curiosity_log and "below sense cost" in \
    m.curiosity_log[-1]["reason"], m.curiosity_log
assert not m.open_questions[0]["verified"]
print("8 cost gate", m.curiosity_log[-1]["pursuit"])

# 9. defect-hunt regression: gazetteer definition is not a
#    mechanism candidate (false-done 0.793, 2026-12-27).
from task_engine import _candidate_clean
gaz = ("Sankt Ruprecht an der Raab is a market town with "
       "5,421 residents in the district of Weiz in Styria, "
       "Austria. At 200 kilograms, for farmers, is the scale "
       "it has to hold beside farmer")
assert not _candidate_clean(
    gaz, "farmer has 200 kg tomatoes rotting in two days, "
         "no cold storage, market 15 km, one bicycle")
assert _candidate_clean(
    "stage the tomatoes in shade and run two bicycle "
    "loads to market before noon",
    "farmer has tomatoes rotting, market far, one bicycle")
print("9 gazetteer definition rejected as candidate")

print("ALL OK")
