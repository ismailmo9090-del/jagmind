"""Language / inner speech round (loop 99, round 14).

Verbatim rehearsal register: capacity priced by articulation
time (word-length effect, Baddeley, Thomson & Buchanan
1975), articulatory suppression blocks refresh and cuts
span while recall keeps a floor (Baddeley, Lewis & Vallar
1984), chunking by the task's own separators lowers
effective load, and rehearsal is gated down during insight
restructuring (Schooler, Ohlsson & Brooks 1993). Paired
controls must discriminate: quiet vs verbal load, short vs
long items, suppression vs free rehearsal.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from task_engine import _rehearsal_register

# gate code under customer-question load: held, but degraded
r = _rehearsal_register(
    "Remember the 7-digit gate code 4819206 while answering "
    "3 customer questions, then repeat it exactly and say "
    "how you kept it.")
assert r and r["item"] == "4819206", r
assert r["chunks"] == ["481", "920", "6"], r
assert r["intact"] and r["verbal_load"] > 0.5, r
print("OK gate code held under load", r["strength"])

# same code, quiet: strictly stronger (paired discrimination)
q = _rehearsal_register(
    "Remember the gate code 4819206 in quiet with no "
    "interruption, then repeat it exactly.")
assert q["intact"] and q["strength"] > r["strength"], (q, r)
print("OK quiet > verbal load", q["strength"], r["strength"])

# alphanumeric code chunked by its own hyphens
r = _rehearsal_register(
    "Hold the exact supplier code KR-4819-ZULU while "
    "planning restock, then repeat it exactly.")
assert r["item"] == "KR-4819-ZULU", r
assert r["chunks"] == ["KR", "4819", "ZULU"], r
assert r["intact"], r
print("OK supplier code chunked by hyphens", r["strength"])

# ordered instruction sequence chunked by steps
r = _rehearsal_register(
    'Hold this exact 3-step instruction: "first lock the '
    'blue gate, then count the sacks, then call the driver" '
    "while planning a busy grain-warehouse morning, then "
    "repeat it word for word.")
assert r["intact"] and len(r["chunks"]) == 3, r
print("OK instruction sequence held as 3 chunks",
      r["chunks"], r["strength"])

# articulatory suppression: short item still lost, floor kept
r = _rehearsal_register(
    "Remember the exact code 4819 while you repeat the "
    "word table aloud continuously, then repeat the code "
    "exactly.")
assert r["suppression"] and not r["intact"], r
assert r["strength"] >= 0.32, r
print("OK suppression blocks refresh, floor kept",
      r["strength"])

# word-length effect: long words under load decay out
r = _rehearsal_register(
    'Remember this exact list: "internationalization '
    'characteristics misunderstandings" while answering '
    "4 customer questions, then repeat it exactly.")
assert not r["intact"] and r["articulation_seconds"] > 2, r
print("OK long words exceed articulation span",
      r["articulation_seconds"], r["strength"])

# insight work gates rehearsal down
a = _rehearsal_register(
    "Remember the exact code 4819206, then repeat it "
    "exactly.")
b = _rehearsal_register(
    "Remember the exact code 4819206 while solving an "
    "insight puzzle, then repeat it exactly.")
assert b["verbalisation_gate"] == \
    "suppressed_during_insight", b
assert b["strength"] < a["strength"], (a, b)
print("OK verbalisation gated during insight",
      a["strength"], b["strength"])

# ordinary task: no register invented
assert _rehearsal_register(
    "Plan how a tea stall can keep selling during a "
    "power cut without a generator.") is None
print("OK ordinary task -> no rehearsal register")
print("ALL OK")
