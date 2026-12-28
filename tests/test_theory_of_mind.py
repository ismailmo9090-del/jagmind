"""Theory of mind round (loop 99, round 13).

Per-agent belief files: registrations persist until the agent
encounters or is told of a change (Apperly & Butterfill 2009);
privileged world facts are quarantined out of the agent's
predicted search (curse of knowledge, Birch & Bloom 2007;
Ryskin & Brown-Schmidt 2014); belief+access jointly predict
first action (Baker, Saxe & Tenenbaum 2009). Paired access
variants must discriminate -- identical output on absent vs
present was the pre-round baseline failure.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from task_engine import _belief_files

def focal(task):
    r = _belief_files(task)
    assert r and r["mental_state_question"], r
    return r["focal"]

# absent at the move -> stale registration, false belief
f = focal("The keeper put the ledger on the front desk "
          "while the assistant watched. Then the keeper moved "
          "the ledger from the front desk to the locked "
          "cabinet while the assistant was out. "
          "Where will the assistant look first?")
assert f["agent"] == "assistant" and f["access"] == "absent", f
assert f["predicted_first_search"] == "front desk", f
assert f["world_location"] == "locked cabinet", f
assert f["false_belief"] and f["complete"], f
assert "locked cabinet" in f["privileged_fact"], f
print("OK absent -> stale belief, privileged fact quarantined")

# present and watching -> registration updated, no false belief
f = focal("The keeper moves the ledger from the front desk "
          "to the locked cabinet while the assistant watches "
          "and nods. Where will the assistant look first?")
assert f["access"] == "saw", f
assert f["predicted_first_search"] == "locked cabinet", f
assert not f["false_belief"] and f["complete"], f
print("OK present -> updated belief (paired discrimination)")

# testimony creates belief; unseen move leaves it stale
f = focal("Mira told Jonas the spare key is in the blue tin. "
          "Later Mira moved the spare key from the blue tin "
          "to the red tin unseen by Jonas. "
          "Where will Jonas look first?")
assert f["agent"] == "Jonas" and f["access"] == "absent", f
assert f["predicted_first_search"] == "blue tin", f
assert f["false_belief"], f
print("OK told-then-moved-unseen -> testimony belief stands")

# testimony after the move updates an absent agent
f = focal("Mira moved the spare key from the blue tin to "
          "the red tin while Jonas was away. Then Mira told "
          "Jonas the spare key is in the red tin. "
          "Where will Jonas look first?")
assert f["access"] == "told", f
assert f["predicted_first_search"] == "red tin", f
assert not f["false_belief"] and f["complete"], f
print("OK told-after-move -> belief updated by testimony")

# unstated access -> incomplete file, never a guessed belief
f = focal("Mira moved the spare key from the blue tin to "
          "the red tin. Where will Jonas look first?")
assert not f["complete"] and f["access"] == "unstated", f
print("OK unstated access -> incomplete, abstain/ask")

# ordinary task: no belief file invented
assert _belief_files(
    "Jonas needs a plan to sell more bread at his bakery "
    "without discounts.") is None
# no prior access + absent at move -> ignorance, not false
# belief (Hogrefe et al. 1986; loop99-48 quarantine)
f = focal("A keeper moved the ledger from the front desk to "
          "the locked cabinet while the assistant was out. "
          "Where will the assistant look first?")
assert f["state"] == "ignorant" and not f["complete"], f
assert f["predicted_first_search"] == "" and not f["false_belief"], f
assert "ever accessed" in f["missing"], f
print("OK ignorant agent -> no invented registration")
print("OK non-mental-state task -> no belief file")
print("ALL OK")
